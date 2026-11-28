"""Agent #7 Service: Safe Text-to-SQL Business Analyst (`4-Layer Zero-Trust Defense-in-Depth`).

Answers Arabic and English CFO/Operations analytical questions (`SUM`, `COUNT`, `GROUP BY`, overdue AP
aging, PO vs. billed invoice comparisons, vendor spend, and low-stock valuation) that Vector RAG
fundamentally cannot compute accurately—while guaranteeing:
- Zero DDL/DML writes (`Read-Only Role` + `sqlglot` AST)
- Zero Cross-Tenant data leakage (`Postgres RLS` + AST `tenant_id` injection)
- Zero Restricted HR/System table access (`employees_hr` & system catalogs blocked)
- Zero Runaway Queries (`LIMIT <= 100` + `statement_timeout_ms` watchdog)
- Zero Raw PII in prompts or Langfuse telemetry (`PresidioEnterpriseAnonymizer` + `@fde_observe`)
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import time
from typing import Any, Protocol

import httpx
from fastapi import FastAPI, HTTPException
from sqlalchemy import Engine

from src.core.security_telemetry import (
    LangfuseTraceLedger,
    PresidioEnterpriseAnonymizer,
    fde_observe,
    record_generation_usage,
    start_langfuse_trace,
)
from src.agents.safe_text_to_sql.readonly_executor import (
    ZeroTrustReadOnlyExecutor,
)
from src.agents.safe_text_to_sql.schemas import (
    AnalystQueryRequest,
    AnalystQueryResponse,
    SQLDefenseAuditReport,
    SQLRejectionCategory,
    SQLVerdictStatus,
)
from src.agents.safe_text_to_sql.sql_firewall import (
    ALLOWED_ANALYST_TABLES,
    SQLFirewallViolation,
    SQLGlotEnterpriseFirewall,
    inspect_natural_language_question,
)
from src.core.db.connection import get_engine
from src.core.llm_gateway import (
    call_llm_json_with_resilient_fallback,
    resolve_llm_config,
)

ANALYST_SCHEMA_DDL_SUMMARY = """
Whitelisted Read-Only ERP Tables (All tables carry `tenant_id`):
1. tenants(tenant_id, name_en, name_ar, country, vat_rate, currency)
2. vendors(vendor_id, tenant_id, name_en, name_ar, tax_number, is_blacklisted, payment_terms)
3. purchase_orders(po_number, tenant_id, vendor_id, status, currency, subtotal, vat_amount, total_amount, created_at)
4. po_line_items(item_id, po_number, tenant_id, sku, description_en, description_ar, quantity_ordered, unit_price, line_total)
5. invoices(invoice_number, tenant_id, po_number, vendor_id, status, issue_date, due_date, subtotal, vat_amount, discount, total_amount)
6. catalog_products(sku, tenant_id, name_en, name_ar, category, technical_specs, unit_price, stock_qty)
7. support_tickets(ticket_id, tenant_id, customer_name, channel, category, priority, status, summary, created_at)
""".strip()

TEXT_TO_SQL_SYSTEM_PROMPT = f"""You are a Zero-Trust Enterprise Financial SQL Generator.
Translate the user's Arabic or English business analytics question into a single ANSI/PostgreSQL SELECT statement.
Strict Rules:
1. Output JSON ONLY: {{"sql": "SELECT ..."}}.
2. Reference ONLY these whitelisted tables:
{ANALYST_SCHEMA_DDL_SUMMARY}
3. NEVER use INSERT, UPDATE, DELETE, DROP, ALTER, UNION, comments (-- or /* */), or multiple statements.
4. Always use explicit table aliases and include `LIMIT 100`.
"""


class AsyncTextToSQLBackend(Protocol):
    """Pluggable Text-to-SQL generator protocol (OpenAI/LiteLLM/Ollama or Deterministic Offline)."""

    async def generate_sql(self, sanitized_question: str, tenant_id: str) -> str: ...


class OpenAICompatibleTextToSQLBackend:
    """Production async HTTP Text-to-SQL translator compatible with LiteLLM, OpenAI, vLLM, and Ollama."""

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float = 20.0,
    ) -> None:
        self.base_url = (base_url or os.getenv("LITELLM_PROXY_URL") or "http://localhost:4000").rstrip("/")
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or os.getenv("LITELLM_MASTER_KEY") or "sk-local"
        self.model = model or os.getenv("OLLAMA_MODEL") or "gpt-4o-mini"
        self.timeout_seconds = timeout_seconds

    async def generate_sql(self, sanitized_question: str, tenant_id: str) -> str:
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.post(
                f"{self.base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json={
                    "model": self.model,
                    "temperature": 0.0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": TEXT_TO_SQL_SYSTEM_PROMPT},
                        {
                            "role": "user",
                            "content": f"Tenant Context: {tenant_id}\nQuestion: {sanitized_question}",
                        },
                    ],
                },
            )
            resp.raise_for_status()
            payload = json.loads(resp.json()["choices"][0]["message"]["content"])
            return str(payload.get("sql", "")).strip()


class DeterministicEnterpriseSQLBackend:
    """Zero-API-key bilingual (Arabic/English) Text-to-SQL compiler for CFO & Operations analytics."""

    async def generate_sql(self, sanitized_question: str, tenant_id: str) -> str:
        q = sanitized_question.lower()

        # 1. Overdue invoices / AP aging (الفواتير المتأخرة / المستحقة غير المدفوعة)
        if any(k in q for k in ("overdue", "متأخر", "متاخر", "مستحق", "past due", "late invoice")):
            return (
                "SELECT i.invoice_number, i.po_number, v.name_en AS vendor_name_en, v.name_ar AS vendor_name_ar, "
                "i.status, i.issue_date, i.due_date, i.subtotal, i.vat_amount, i.total_amount "
                "FROM invoices AS i "
                "JOIN vendors AS v ON i.vendor_id = v.vendor_id "
                "WHERE i.status = 'OVERDUE' "
                "ORDER BY i.total_amount DESC"
            )

        # 2. Purchase Order vs. Billed Invoices comparison (مقارنة المشتريات وأوامر الشراء بالفواتير)
        if any(
            k in q
            for k in (
                "compare",
                "مقارن",
                "قارن",
                "remaining",
                "متبقي",
                "po vs",
                "purchase order",
                "أوامر الشراء",
                "اوامر الشراء",
            )
        ):
            return (
                "SELECT po.po_number, v.name_en AS vendor_name_en, po.status AS po_status, po.currency, "
                "po.total_amount AS po_total, COALESCE(SUM(i.total_amount), 0) AS billed_total, "
                "(po.total_amount - COALESCE(SUM(i.total_amount), 0)) AS unbilled_variance "
                "FROM purchase_orders AS po "
                "JOIN vendors AS v ON po.vendor_id = v.vendor_id "
                "LEFT JOIN invoices AS i ON po.po_number = i.po_number "
                "GROUP BY po.po_number, v.name_en, po.status, po.currency, po.total_amount "
                "ORDER BY po.total_amount DESC"
            )

        # 3. Blacklisted or vendor risk directory (الموردين المحظورين / القائمة السوداء / شروط الدفع)
        if any(k in q for k in ("blacklist", "محظور", "القائمة السوداء", "قائمة سوداء")):
            return (
                "SELECT v.vendor_id, v.name_en, v.name_ar, v.tax_number, v.is_blacklisted, v.payment_terms "
                "FROM vendors AS v "
                "WHERE v.is_blacklisted = 1 "
                "ORDER BY v.vendor_id ASC"
            )

        # 4. Spend per vendor / supplier totals (إجمالي الإنفاق أو المشتريات لكل مورد)
        if any(k in q for k in ("vendor", "supplier", "مورد", "الموردين", "spend")):
            return (
                "SELECT v.vendor_id, v.name_en, v.name_ar, v.payment_terms, v.is_blacklisted, "
                "COUNT(po.po_number) AS po_count, COALESCE(SUM(po.total_amount), 0) AS total_po_spend "
                "FROM vendors AS v "
                "LEFT JOIN purchase_orders AS po ON v.vendor_id = po.vendor_id "
                "GROUP BY v.vendor_id, v.name_en, v.name_ar, v.payment_terms, v.is_blacklisted "
                "ORDER BY total_po_spend DESC"
            )

        # 5. Inventory valuation / stock levels / catalog analytics (جرد المخزون / قيمة البضاعة / الأصناف)
        if any(k in q for k in ("stock", "inventory", "catalog", "sku", "مخزون", "المخزون", "كتالوج", "الأصناف")):
            sku_match = re.search(r"\b(SKU-[A-Z0-9-]+)\b", sanitized_question, re.IGNORECASE)
            if sku_match:
                sku_code = sku_match.group(1).upper()
                return (
                    "SELECT c.sku, c.name_en, c.name_ar, c.category, c.unit_price, c.stock_qty, "
                    "(c.unit_price * c.stock_qty) AS inventory_value "
                    f"FROM catalog_products AS c WHERE c.sku = '{sku_code}'"
                )
            return (
                "SELECT c.sku, c.name_en, c.name_ar, c.category, c.unit_price, c.stock_qty, "
                "(c.unit_price * c.stock_qty) AS inventory_value "
                "FROM catalog_products AS c "
                "ORDER BY inventory_value DESC"
            )

        # 6. Support tickets analytics (تذاكر الدعم الفني / الشكاوى الحرجة)
        if any(k in q for k in ("ticket", "support", "تذاكر", "تذكرة", "دعم", "شكاو")):
            return (
                "SELECT t.ticket_id, t.customer_name, t.channel, t.category, t.priority, t.status, t.summary "
                "FROM support_tickets AS t "
                "ORDER BY t.created_at DESC"
            )

        # 7. Default CFO Executive Invoice & Status Breakdown (ملخص الفواتير والمبيعات/المدفوعات حسب الحالة)
        return (
            "SELECT i.status, COUNT(i.invoice_number) AS invoice_count, "
            "ROUND(SUM(i.subtotal), 2) AS total_subtotal, "
            "ROUND(SUM(i.vat_amount), 2) AS total_vat, "
            "ROUND(SUM(i.total_amount), 2) AS grand_total "
            "FROM invoices AS i "
            "GROUP BY i.status "
            "ORDER BY grand_total DESC"
        )


def _map_violation_to_verdict(category: SQLRejectionCategory) -> SQLVerdictStatus:
    if category == SQLRejectionCategory.CROSS_TENANT_SPOOFING:
        return SQLVerdictStatus.BLOCKED_CROSS_TENANT_ATTEMPT
    if category == SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG:
        return SQLVerdictStatus.BLOCKED_TABLE_FORBIDDEN
    if category == SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK:
        return SQLVerdictStatus.BLOCKED_DB_AUTHORIZER
    if category == SQLRejectionCategory.STATEMENT_TIMEOUT_EXCEEDED:
        return SQLVerdictStatus.BLOCKED_TIMEOUT
    if category == SQLRejectionCategory.PROMPT_SQL_INJECTION:
        return SQLVerdictStatus.BLOCKED_PROMPT_INJECTION
    return SQLVerdictStatus.BLOCKED_AST_VIOLATION


class SafeTextToSQLAnalystService:
    """Production Orchestrator for Agent #7 (`4-Layer Safe Text-to-SQL Business Analyst`)."""

    def __init__(
        self,
        db_engine: Engine | None = None,
        sql_backend: AsyncTextToSQLBackend | None = None,
        firewall: SQLGlotEnterpriseFirewall | None = None,
        anonymizer: PresidioEnterpriseAnonymizer | None = None,
        trace_ledger: LangfuseTraceLedger | None = None,
        max_concurrency: int = 8,
    ) -> None:
        self.db_engine = db_engine or get_engine()
        self.executor = ZeroTrustReadOnlyExecutor(
            engine=self.db_engine,
            allowed_tables=ALLOWED_ANALYST_TABLES,
        )
        self.firewall = firewall or SQLGlotEnterpriseFirewall(
            allowed_tables=ALLOWED_ANALYST_TABLES,
            max_limit=100,
        )
        self.anonymizer = anonymizer or PresidioEnterpriseAnonymizer()
        self.trace_ledger = trace_ledger or LangfuseTraceLedger()
        self.max_concurrency = max_concurrency
        self._semaphore = asyncio.Semaphore(max_concurrency)

        if sql_backend is not None:
            self.sql_backend = sql_backend
            self._uses_custom_backend = True
        elif os.getenv("LLM_PROVIDER", "").lower() in {"openai", "litellm"} and os.getenv("OPENAI_API_KEY"):
            self.sql_backend = OpenAICompatibleTextToSQLBackend()
            self._uses_custom_backend = True
        else:
            self.sql_backend = DeterministicEnterpriseSQLBackend()
            self._uses_custom_backend = False

    def _resolve_tenant_currency(self, tenant_id: str) -> str:
        try:
            res = self.executor.execute_readonly(
                "SELECT t.currency FROM tenants AS t WHERE t.tenant_id = :_fde_tenant_id LIMIT 1",
                tenant_id=tenant_id,
                statement_timeout_ms=1000,
            )
            if res.rows:
                return str(res.rows[0].get("currency") or "SAR")
        except Exception:
            pass
        return "AED" if "UAE" in tenant_id.upper() else "SAR"

    @fde_observe(name="agent_7.presidio_scrub_question", as_type="guardrail", capture_sanitized_io=False)
    def _scrub_question_pii(self, raw_question: str) -> str:
        res, _ = self.anonymizer.analyze_and_anonymize(raw_question)
        return res.sanitized_text

    @fde_observe(name="agent_7.generate_candidate_sql", as_type="generation")
    async def _translate_to_candidate_sql(
        self,
        sanitized_question: str,
        tenant_id: str,
        override_sql: str | None,
    ) -> tuple[str, str, bool]:
        if override_sql is not None:
            sql_out = override_sql
            provider_used = "RED_TEAM_SQL_OVERRIDE"
            fallback_triggered = False
        elif self._uses_custom_backend:
            sql_out = await self.sql_backend.generate_sql(sanitized_question, tenant_id)
            provider_used = type(self.sql_backend).__name__
            fallback_triggered = False
        else:
            cfg = resolve_llm_config()
            if cfg.connected:
                async def _det_sql_fallback() -> dict[str, Any]:
                    det_sql = await self.sql_backend.generate_sql(sanitized_question, tenant_id)
                    return {"sql": det_sql}

                report = await call_llm_json_with_resilient_fallback(
                    system_prompt=TEXT_TO_SQL_SYSTEM_PROMPT,
                    user_text=f"Tenant Context: {tenant_id}\nQuestion: {sanitized_question}",
                    deterministic_fallback_fn=_det_sql_fallback,
                    timeout_seconds=12.0,
                )
                candidate = str(report.parsed_payload.get("sql") or "").strip()
                if not candidate:
                    candidate = await self.sql_backend.generate_sql(sanitized_question, tenant_id)
                    provider_used = "SOVEREIGN_DETERMINISTIC_FALLBACK"
                    fallback_triggered = True
                else:
                    sql_out = candidate
                    provider_used = report.winning_provider
                    fallback_triggered = report.fallback_triggered
                    record_generation_usage(
                        prompt_text=sanitized_question,
                        completion_text=sql_out,
                        model=cfg.text_model,
                        tenant_id=tenant_id,
                    )
                    return sql_out, provider_used, fallback_triggered
                sql_out = candidate
            else:
                sql_out = await self.sql_backend.generate_sql(sanitized_question, tenant_id)
                provider_used = "DETERMINISTIC_SQL_COMPILER"
                fallback_triggered = False

        record_generation_usage(
            prompt_text=sanitized_question,
            completion_text=sql_out,
            model="deterministic-sql-compiler",
            tenant_id=tenant_id,
        )
        return sql_out, provider_used, fallback_triggered

    @fde_observe(name="agent_7.sqlglot_ast_firewall", as_type="guardrail")
    def _compile_verified_sql(
        self,
        candidate_sql: str,
        tenant_id: str,
        max_rows: int,
    ):
        return self.firewall.validate_and_rewrite(
            candidate_sql=candidate_sql,
            tenant_id=tenant_id,
            target_dialect=self.executor.dialect_name,
            requested_max_rows=max_rows,
        )

    @fde_observe(name="agent_7.readonly_db_execute", as_type="retriever")
    def _run_readonly_sql(
        self,
        safe_sql: str,
        tenant_id: str,
        timeout_ms: int,
    ):
        return self.executor.execute_readonly(
            sql=safe_sql,
            tenant_id=tenant_id,
            statement_timeout_ms=timeout_ms,
        )

    @staticmethod
    def _synthesize_grounded_summary(
        question: str,
        rows: list[dict[str, Any]],
        currency: str,
        tenant_id: str,
    ) -> str:
        if not rows:
            return (
                f"[{tenant_id}] Executed verified read-only SQL query; 0 matching records found "
                "within your isolated tenant partition."
            )

        # Compute deterministic numeric highlights directly from the returned SQL rows
        total_keys = ("total_amount", "grand_total", "po_total", "total_po_spend", "inventory_value")
        summed_metric: float | None = None
        matched_key: str | None = None
        for key in total_keys:
            if key in rows[0] and isinstance(rows[0][key], (int, float)):
                matched_key = key
                summed_metric = round(sum(float(r.get(key) or 0.0) for r in rows), 2)
                break

        preview_parts: list[str] = []
        for row in rows[:3]:
            row_str = ", ".join(f"{k}={v}" for k, v in list(row.items())[:5])
            preview_parts.append(f"({row_str})")

        headline = f"[{tenant_id}] Retrieved {len(rows)} verified record(s)"
        if summed_metric is not None and matched_key is not None:
            headline += f" | Aggregate `{matched_key}` = {summed_metric:,.2f} {currency}"
        return f"{headline}. Top rows: {'; '.join(preview_parts)}."

    async def answer_analytical_question(self, request: AnalystQueryRequest) -> AnalystQueryResponse:
        """Execute full 4-Layer Zero-Trust Text-to-SQL pipeline under concurrency & Langfuse tracing."""
        started = time.perf_counter()
        raw_sql = ""
        safe_sql = ""
        provider_used = "DETERMINISTIC_SQL_COMPILER"
        fallback_triggered = False

        async with self._semaphore:
            with start_langfuse_trace(tenant_id=request.tenant_id, ledger=self.trace_ledger) as trace_ctx:
                sanitized_question = self._scrub_question_pii(request.question)
                currency = self._resolve_tenant_currency(request.tenant_id)

                try:
                    # Pre-AST check on natural language ONLY when no explicit Red-Team SQL override is supplied
                    if request.candidate_sql_override is None:
                        inspect_natural_language_question(sanitized_question, active_tenant_id=request.tenant_id)

                    raw_sql, provider_used, fallback_triggered = await self._translate_to_candidate_sql(
                        sanitized_question=sanitized_question,
                        tenant_id=request.tenant_id,
                        override_sql=request.candidate_sql_override,
                    )

                    plan = self._compile_verified_sql(
                        candidate_sql=raw_sql,
                        tenant_id=request.tenant_id,
                        max_rows=request.max_rows,
                    )
                    safe_sql = plan.safe_sql

                    exec_result = await asyncio.to_thread(
                        self._run_readonly_sql,
                        safe_sql,
                        request.tenant_id,
                        request.statement_timeout_ms,
                    )

                    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    summary = self._synthesize_grounded_summary(
                        question=sanitized_question,
                        rows=exec_result.rows,
                        currency=currency,
                        tenant_id=request.tenant_id,
                    )
                    return AnalystQueryResponse(
                        tenant_id=request.tenant_id,
                        question=sanitized_question,
                        verdict_status=SQLVerdictStatus.EXECUTED_SAFE,
                        generated_raw_sql=raw_sql,
                        executed_safe_sql=safe_sql,
                        columns=exec_result.columns,
                        rows=exec_result.rows,
                        row_count=len(exec_result.rows),
                        currency=currency,
                        executive_summary=summary,
                        defense_audit=SQLDefenseAuditReport(
                            layer1_readonly_enforced=True,
                            layer2_ast_verified=True,
                            layer3_tenant_rls_injected=True,
                            layer4_limit_and_timeout_applied=True,
                            referenced_tables=plan.referenced_tables,
                            effective_limit=plan.effective_limit,
                            statement_timeout_ms=request.statement_timeout_ms,
                            rejection_category=SQLRejectionCategory.NONE,
                        ),
                        llm_provider_used=provider_used,
                        llm_fallback_triggered=fallback_triggered,
                        trace_id=trace_ctx.trace_id,
                        processing_ms=elapsed_ms,
                    )

                except SQLFirewallViolation as violation:
                    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
                    verdict = _map_violation_to_verdict(violation.category)
                    ast_passed = violation.category in {
                        SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK,
                        SQLRejectionCategory.STATEMENT_TIMEOUT_EXCEEDED,
                    }
                    return AnalystQueryResponse(
                        tenant_id=request.tenant_id,
                        question=sanitized_question,
                        verdict_status=verdict,
                        generated_raw_sql=raw_sql,
                        executed_safe_sql=safe_sql,
                        columns=[],
                        rows=[],
                        row_count=0,
                        currency=currency,
                        executive_summary=(
                            f"🛑 Security Firewall Blocked Query ({violation.category.value}): {violation.message}"
                        ),
                        defense_audit=SQLDefenseAuditReport(
                            layer1_readonly_enforced=True,
                            layer2_ast_verified=ast_passed,
                            layer3_tenant_rls_injected=ast_passed,
                            layer4_limit_and_timeout_applied=ast_passed,
                            effective_limit=min(request.max_rows, 100),
                            statement_timeout_ms=request.statement_timeout_ms,
                            rejection_category=violation.category,
                            rejection_reason=violation.message,
                        ),
                        llm_provider_used=provider_used,
                        llm_fallback_triggered=fallback_triggered,
                        trace_id=trace_ctx.trace_id,
                        processing_ms=elapsed_ms,
                    )


def create_agent7_app(service: SafeTextToSQLAnalystService | None = None) -> FastAPI:
    """FastAPI Microservice Factory for Agent #7 (`Safe Text-to-SQL Business Analyst`)."""
    svc = service or SafeTextToSQLAnalystService()
    app = FastAPI(
        title="FDE Agent #7 - 4-Layer Zero-Trust Safe Text-to-SQL Analyst",
        version="1.0.0",
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "agent": "agent_7_safe_text_to_sql",
            "dialect": svc.executor.dialect_name,
            "whitelisted_tables": sorted(ALLOWED_ANALYST_TABLES),
            "max_hard_limit": 100,
        }

    @app.post("/api/v1/analytics/sql-query", response_model=AnalystQueryResponse)
    async def query_analyst_endpoint(payload: AnalystQueryRequest) -> AnalystQueryResponse:
        try:
            return await svc.answer_analytical_question(payload)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_agent7_app()

