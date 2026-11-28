"""Agent #13 Service: Server-Driven Generative UI Executive Assistant (`FastAPI SSE` + Shared State).

Connects all **Project 2** enterprise capabilities into a real-time **Server-Sent Events (`SSE`)**
stream consumed by dynamic `Vue 3` components:
1. **Financial SQL Analytics (`Agent #7`)** -> emits `FinancialDataTableCard`.
2. **Competitor & Margin Intelligence (`Agent #12`)** -> emits `CompetitorVarianceMatrixCard`.
3. **High-Value Procurement (`> 25,000 SAR/AED` via `Agent #10`)** -> stages PO draft & emits interactive
   `ProcurementApprovalCard` with live **Approve / Modify Quantity / Reject** buttons!
4. **Legacy Customs Portal RPA (`Agent #8` Playwright)** -> stages HTML form + captures pre-submit PNG
   screenshot & emits interactive `CustomsClearanceHITLCard` with **Approve Final Submit / Abort** buttons!

When the executive clicks an action button in Vue 3, `handle_ui_action_callback(...)` verifies RBAC in
`employees_hr`, resumes the underlying `Agent #8` LangGraph checkpointer or commits the `Agent #10` ERP
Purchase Order + Krayin CRM Quote, and returns the updated `GenUIComponentEnvelope` for instant UI sync!
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import AsyncIterator
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import Engine, text

from src.core.security_telemetry import PresidioEnterpriseAnonymizer
from src.agents.safe_text_to_sql.schemas import AnalystQueryRequest
from src.agents.safe_text_to_sql.service import (
    SafeTextToSQLAnalystService,
)
from src.agents.legacy_portal_browser_rpa.schemas import (
    BrowserRPADecisionAction,
    BrowserRPAResumeRequest,
    BrowserRPAStageRequest,
)
from src.agents.legacy_portal_browser_rpa.service import (
    LegacyPortalBrowserRPAService,
)
from src.agents.fastmcp_erp_connector.erp_crm_gateway import (
    EnterpriseERPCRMGateway,
)
from src.agents.fastmcp_erp_connector.schemas import (
    PurchaseOrderDraftLineInput,
    PurchaseOrderDraftRequest,
)
from src.agents.market_competitor_intel.schemas import (
    MarketIntelBriefRequest,
)
from src.agents.market_competitor_intel.service import (
    MarketCompetitorIntelligenceService,
)
from src.agents.generative_ui_assistant.schemas import (
    AllowedGenUIComponent,
    GenUIActionCallbackRequest,
    GenUIActionCallbackResponse,
    GenUIComponentEnvelope,
    GenUIExecutiveStreamRequest,
    GenUIInteractiveActionSpec,
    GenUISSEEventType,
)
from src.core.db.connection import get_engine, get_tenant_connection
from src.core.llm_gateway import call_llm_json_with_resilient_fallback, resolve_llm_config


def format_sse_frame(event_type: GenUISSEEventType, data: dict[str, Any]) -> str:
    """Serialize a typed SSE frame (`event: <type>\\ndata: <json>\\n\\n`)."""
    payload_str = json.dumps(data, ensure_ascii=False, default=str)
    return f"event: {event_type.value}\ndata: {payload_str}\n\n"


class GenerativeUIExecutiveAssistantService:
    """Orchestrates SSE Generative UI streaming and bidirectional Shared-State callbacks for Project 2."""

    def __init__(
        self,
        db_engine: Engine | None = None,
        sql_service: SafeTextToSQLAnalystService | None = None,
        rpa_service: LegacyPortalBrowserRPAService | None = None,
        erp_gateway: EnterpriseERPCRMGateway | None = None,
        market_service: MarketCompetitorIntelligenceService | None = None,
        anonymizer: PresidioEnterpriseAnonymizer | None = None,
    ) -> None:
        self.db_engine = db_engine or get_engine()
        self.sql_service = sql_service or SafeTextToSQLAnalystService(db_engine=self.db_engine)
        self.rpa_service = rpa_service or LegacyPortalBrowserRPAService(db_engine=self.db_engine)
        self.erp_gateway = erp_gateway or EnterpriseERPCRMGateway(engine=self.db_engine)
        self.market_service = market_service or MarketCompetitorIntelligenceService(
            db_engine=self.db_engine,
            erp_gateway=self.erp_gateway,
        )
        self.anonymizer = anonymizer or PresidioEnterpriseAnonymizer()

    def _resolve_employee(self, tenant_id: str, employee_id: str) -> dict[str, Any]:
        with get_tenant_connection(tenant_id, engine=self.db_engine) as conn:
            row = conn.execute(
                text(
                    "SELECT employee_id, full_name, role_level FROM employees_hr "
                    "WHERE tenant_id = :ten AND employee_id = :eid"
                ),
                {"ten": tenant_id, "eid": employee_id},
            ).mappings().first()
        if row is None:
            raise PermissionError(
                f"Employee '{employee_id}' does not belong to tenant '{tenant_id}'."
            )
        return dict(row)

    @staticmethod
    def _detect_intent(sanitized_prompt: str, req: GenUIExecutiveStreamRequest) -> str:
        p = sanitized_prompt.lower()
        if req.declaration_id or any(
            k in p for k in ("customs", "clearance", "port", "جمارك", "تخليص", "ميناء", "جمرك", "بوابة")
        ):
            return "CUSTOMS_RPA_HITL"
        if req.vendor_id or any(
            k in p
            for k in (
                "approve pending po",
                "create po",
                "issue po",
                "draft po",
                "أنشئ أمر شراء",
                "اصدار امر شراء",
                "اعتمد أمر شراء",
                "موافقة شراء",
                "طلب شراء جديد",
            )
        ):
            return "PROCUREMENT_PO_APPROVAL"
        if any(
            k in p
            for k in (
                "competitor",
                "market",
                "margin",
                "variance",
                "منافس",
                "المنافسين",
                "استخبارات السوق",
                "تسعير السوق",
            )
        ):
            return "COMPETITOR_MARKET_MATRIX"
        return "FINANCIAL_SQL_TABLE"

    @staticmethod
    async def _classify_intent_resilient(
        sanitized_prompt: str,
        req: GenUIExecutiveStreamRequest,
    ) -> tuple[str, str]:
        """Classify executive prompt into one of 4 registered GenUI workflows via live LLM or deterministic rules."""
        if req.declaration_id:
            return "CUSTOMS_RPA_HITL", "EXPLICIT_PARAM"
        if req.vendor_id:
            return "PROCUREMENT_PO_APPROVAL", "EXPLICIT_PARAM"

        det_intent = GenerativeUIExecutiveAssistantService._detect_intent(sanitized_prompt, req)
        cfg = resolve_llm_config()
        if not cfg.connected:
            return det_intent, "DETERMINISTIC_INTENT_ROUTER"

        valid_intents = {
            "CUSTOMS_RPA_HITL",
            "PROCUREMENT_PO_APPROVAL",
            "COMPETITOR_MARKET_MATRIX",
            "FINANCIAL_SQL_TABLE",
        }
        report = await call_llm_json_with_resilient_fallback(
            system_prompt=(
                "Classify the enterprise executive request into JSON {\"intent\": \"...\"} using ONLY one of: "
                "FINANCIAL_SQL_TABLE, COMPETITOR_MARKET_MATRIX, PROCUREMENT_PO_APPROVAL, CUSTOMS_RPA_HITL."
            ),
            user_text=sanitized_prompt,
            deterministic_fallback_fn=lambda: {"intent": det_intent},
            timeout_seconds=8.0,
        )
        chosen = str(report.parsed_payload.get("intent") or det_intent).strip().upper()
        if chosen not in valid_intents:
            chosen = det_intent
        return chosen, report.winning_provider

    async def stream_executive_response(
        self,
        request: GenUIExecutiveStreamRequest,
    ) -> AsyncIterator[str]:
        """Yield live `SSE` frames (`agent_status`, `text_delta`, `ui_component`, `done`)."""
        anon_res, _ = self.anonymizer.analyze_and_anonymize(request.prompt)
        clean_prompt = anon_res.sanitized_text
        want_ar = request.language.lower() == "ar"
        intent, intent_provider = await self._classify_intent_resilient(clean_prompt, request)

        yield format_sse_frame(
            GenUISSEEventType.AGENT_STATUS,
            {
                "phase": "ROUTING",
                "intent": intent,
                "provider_mode": intent_provider,
                "pii_redacted_count": anon_res.redacted_count,
                "message": (
                    "جارٍ فحص الصلاحيات وتوجيه الطلب إلى الوكيل المختص..."
                    if want_ar
                    else f"Routing sanitized executive request to `{intent}`..."
                ),
            },
        )

        if intent == "CUSTOMS_RPA_HITL":
            default_po = "PO-UAE-2001" if "UAE" in request.tenant_id.upper() else "PO-2026-1001"
            po_match = re.search(r"\b(PO-[A-Z0-9-]+)\b", clean_prompt, re.IGNORECASE)
            po_num = request.po_number or (po_match.group(1).upper() if po_match else default_po)
            dec_id = request.declaration_id or f"DEC-{uuid.uuid4().hex[:6].upper()}"
            port_name = request.port or (
                "Jebel Ali Port" if "UAE" in request.tenant_id.upper() else "Jeddah Islamic Port"
            )
            duty_amt = request.duty_amount or 1450.00

            rpa_thread = await self.rpa_service.stage_customs_clearance(
                BrowserRPAStageRequest(
                    tenant_id=request.tenant_id,
                    declaration_id=dec_id,
                    po_number=po_num,
                    port=port_name,
                    duty_amount=duty_amt,
                    submitted_by=request.employee_id,
                )
            )

            lead_text = (
                f"تم فتح بوابة الجمارك القديمة داخل متصفح معزول (`{rpa_thread.sandbox_audit.engine_used}`)، "
                f"وملء نموذج التصريح `{rpa_thread.declaration_id}` لأمر الشراء `{rpa_thread.po_number}`، "
                "وإيقاف التنفيذ قبل الضغط على زر الإرسال النهائي بانتظار اعتمادك:"
                if want_ar
                else f"Opened Legacy Customs Portal inside isolated browser (`{rpa_thread.sandbox_audit.engine_used}`), "
                f"staged declaration `{rpa_thread.declaration_id}` for `{rpa_thread.po_number}`, and paused before final submit:"
            )
            yield format_sse_frame(GenUISSEEventType.TEXT_DELTA, {"text": lead_text})

            comp = self._build_customs_rpa_component(rpa_thread)
            yield format_sse_frame(GenUISSEEventType.UI_COMPONENT, comp.model_dump(mode="json"))
            yield format_sse_frame(
                GenUISSEEventType.DONE,
                {"intent": intent, "thread_id": rpa_thread.thread_id, "status": rpa_thread.workflow_status.value},
            )
            return

        if intent == "PROCUREMENT_PO_APPROVAL":
            is_uae = "UAE" in request.tenant_id.upper()
            vendor_id = request.vendor_id or ("VND-UAE-201" if is_uae else "VND-KSA-101")
            sku_code = request.sku or ("SKU-UAE-GPU8" if is_uae else "SKU-NET-48P")
            qty = request.quantity or (3 if is_uae else 6)  # 6 * 4,500 + 15% VAT = 31,050 SAR (> 25,000 HITL cap!)
            idem_key = f"genui-po-{uuid.uuid4().hex[:8]}"

            draft_res = self.erp_gateway.create_krayin_purchase_order(
                PurchaseOrderDraftRequest(
                    tenant_id=request.tenant_id,
                    vendor_id=vendor_id,
                    requester_role="MANAGER",
                    idempotency_key=idem_key,
                    items=[PurchaseOrderDraftLineInput(sku=sku_code, quantity=qty)],
                    notes="Staged via Agent #13 Generative UI Executive Stream",
                )
            )

            lead_text = (
                f"تم إعداد مسودة أمر الشراء `{draft_res.po_number}` بقيمة إجمالية `{draft_res.total_amount:,.2f} {draft_res.currency}` "
                "(شاملة الضريبة). نظراً لتجاوز السقف التلقائي (`25,000`)، يمكنك الاعتماد أو تعديل الكمية مباشرة من البطاقة التفاعلية:"
                if want_ar
                else f"Prepared Purchase Order draft `{draft_res.po_number}` totaling `{draft_res.total_amount:,.2f} {draft_res.currency}`. "
                "Because it exceeds the `25,000` auto-approval ceiling, review and approve or adjust quantity below:"
            )
            yield format_sse_frame(GenUISSEEventType.TEXT_DELTA, {"text": lead_text})

            comp = self._build_po_approval_component(
                draft_res=draft_res,
                vendor_id=vendor_id,
                sku_code=sku_code,
                quantity=qty,
            )
            yield format_sse_frame(GenUISSEEventType.UI_COMPONENT, comp.model_dump(mode="json"))
            yield format_sse_frame(
                GenUISSEEventType.DONE,
                {"intent": intent, "po_number": draft_res.po_number, "status": draft_res.decision_status.value},
            )
            return

        if intent == "COMPETITOR_MARKET_MATRIX":
            brief = await self.market_service.generate_market_intelligence_brief(
                MarketIntelBriefRequest(
                    tenant_id=request.tenant_id,
                    focus_query=clean_prompt,
                    language=request.language,
                )
            )
            lead_text = (
                f"أنجز فريق الوكلاء المتعددين (`Agent #12`) مقارنة أسعار ومخزون `{len(brief.sku_variance_table)}` أصناف "
                f"مقابل موزعي السوق الإقليميين بعملة `{brief.currency}`:"
                if want_ar
                else f"Multi-Agent team (`Agent #12`) reconciled `{len(brief.sku_variance_table)}` internal SKUs "
                f"against regional distributor benchmarks in `{brief.currency}`:"
            )
            yield format_sse_frame(GenUISSEEventType.TEXT_DELTA, {"text": lead_text})

            comp = GenUIComponentEnvelope(
                component_id=f"ui-mkt-{uuid.uuid4().hex[:8]}",
                component_name=AllowedGenUIComponent.COMPETITOR_VARIANCE_MATRIX_CARD,
                title_en=f"Market & Competitor Margin Matrix ({brief.currency})",
                title_ar=f"مصفوفة مقارنة أسعار المنافسين وتوصيات الهامش ({brief.currency})",
                badge_text=brief.execution_ledger.termination_reason.value,
                props={
                    "tenant_id": brief.tenant_id,
                    "company_name": brief.company_name,
                    "currency": brief.currency,
                    "rows": [r.model_dump(mode="json") for r in brief.sku_variance_table],
                    "top_priority_actions": brief.top_priority_actions,
                    "supervisor_loops": brief.execution_ledger.supervisor_loops_executed,
                    "estimated_cost_usd": brief.execution_ledger.estimated_cost_usd,
                },
            )
            yield format_sse_frame(GenUISSEEventType.UI_COMPONENT, comp.model_dump(mode="json"))
            yield format_sse_frame(
                GenUISSEEventType.DONE,
                {"intent": intent, "thread_id": brief.execution_ledger.thread_id},
            )
            return

        # Default: Financial Safe Text-to-SQL (`Agent #7`) -> `FinancialDataTableCard`
        sql_resp = await self.sql_service.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id=request.tenant_id,
                question=clean_prompt,
            )
        )
        lead_text = (
            f"تم تنفيذ استعلام القراءة الآمن عبر جدار الحماية الرباعي (`{sql_resp.verdict_status.value}`) "
            f"واسترجاع `{sql_resp.row_count}` سجل معزول:"
            if want_ar
            else f"Executed 4-Layer Safe Text-to-SQL query (`{sql_resp.verdict_status.value}`), "
            f"returning `{sql_resp.row_count}` tenant-isolated row(s):"
        )
        yield format_sse_frame(GenUISSEEventType.TEXT_DELTA, {"text": lead_text})

        comp = GenUIComponentEnvelope(
            component_id=f"ui-sql-{uuid.uuid4().hex[:8]}",
            component_name=AllowedGenUIComponent.FINANCIAL_DATA_TABLE_CARD,
            title_en="Live ERP Financial Analytics Table",
            title_ar="جدول التحليلات المالية الحي من قاعدة بيانات الـ ERP",
            badge_text=sql_resp.verdict_status.value,
            props={
                "tenant_id": sql_resp.tenant_id,
                "currency": sql_resp.currency,
                "verdict_status": sql_resp.verdict_status.value,
                "executed_safe_sql": sql_resp.executed_safe_sql,
                "columns": sql_resp.columns,
                "rows": sql_resp.rows,
                "row_count": sql_resp.row_count,
                "executive_summary": sql_resp.executive_summary,
                "llm_provider_used": sql_resp.llm_provider_used,
                "llm_fallback_triggered": sql_resp.llm_fallback_triggered,
                "defense_audit": sql_resp.defense_audit.model_dump(mode="json"),
            },
        )
        yield format_sse_frame(GenUISSEEventType.UI_COMPONENT, comp.model_dump(mode="json"))
        yield format_sse_frame(
            GenUISSEEventType.DONE,
            {"intent": intent, "verdict_status": sql_resp.verdict_status.value, "row_count": sql_resp.row_count},
        )

    @staticmethod
    def _build_customs_rpa_component(rpa_thread: Any) -> GenUIComponentEnvelope:
        is_paused = rpa_thread.workflow_status.value == "PAUSED_AWAITING_SUBMIT_HITL"
        actions: list[GenUIInteractiveActionSpec] = []
        if is_paused:
            actions = [
                GenUIInteractiveActionSpec(
                    action_id="btn-rpa-approve",
                    label_en="Approve & Click Final Submit",
                    label_ar="اعتماد والضغط على زر الإرسال النهائي",
                    style_variant="primary",
                    callback_type="DECIDE_CUSTOMS_RPA",
                    payload_template={
                        "thread_or_po_id": rpa_thread.thread_id,
                        "decision": "APPROVE_FINAL_SUBMIT",
                    },
                ),
                GenUIInteractiveActionSpec(
                    action_id="btn-rpa-abort",
                    label_en="Abort Staged Submission",
                    label_ar="إلغاء التصريح وإغلاق الجلسة",
                    style_variant="danger",
                    callback_type="DECIDE_CUSTOMS_RPA",
                    payload_template={
                        "thread_or_po_id": rpa_thread.thread_id,
                        "decision": "ABORT_SUBMISSION",
                    },
                ),
            ]
        return GenUIComponentEnvelope(
            component_id=f"ui-rpa-{rpa_thread.thread_id}",
            component_name=AllowedGenUIComponent.CUSTOMS_CLEARANCE_HITL_CARD,
            title_en=f"Legacy Customs Portal Clearance — {rpa_thread.declaration_id}",
            title_ar=f"بطاقة اعتماد تصريح التخليص الجمركي — {rpa_thread.declaration_id}",
            badge_text=rpa_thread.workflow_status.value,
            props={
                "thread_id": rpa_thread.thread_id,
                "declaration_id": rpa_thread.declaration_id,
                "po_number": rpa_thread.po_number,
                "vendor_name": rpa_thread.vendor_name,
                "port": rpa_thread.port,
                "duty_formatted": rpa_thread.duty_formatted,
                "currency": rpa_thread.currency,
                "workflow_status": rpa_thread.workflow_status.value,
                "declaration_verified_in_table": rpa_thread.declaration_verified_in_table,
                "engine_used": rpa_thread.sandbox_audit.engine_used,
                "vault_alias_used": rpa_thread.sandbox_audit.vault_alias_used,
                "pre_submit_screenshot": rpa_thread.sandbox_audit.pre_submit_screenshot_artifact,
                "post_submit_screenshot": rpa_thread.sandbox_audit.post_submit_screenshot_artifact,
                "shipments_table": [
                    s.model_dump(mode="json")
                    for s in (
                        rpa_thread.post_submit_shipments_snapshot
                        if rpa_thread.post_submit_shipments_snapshot
                        else rpa_thread.existing_shipments_snapshot
                    )
                ],
                "reviewed_by": rpa_thread.reviewed_by,
                "audit_summary": rpa_thread.audit_summary,
            },
            actions=actions,
        )

    @staticmethod
    def _build_po_approval_component(
        *,
        draft_res: Any,
        vendor_id: str,
        sku_code: str,
        quantity: int,
    ) -> GenUIComponentEnvelope:
        pending = draft_res.requires_human_approval
        po_id = draft_res.po_number or f"PO-DRAFT-{uuid.uuid4().hex[:6].upper()}"
        ctx = {"vendor_id": vendor_id, "sku": sku_code, "quantity": quantity}
        actions: list[GenUIInteractiveActionSpec] = []
        if pending:
            actions = [
                GenUIInteractiveActionSpec(
                    action_id="btn-po-approve",
                    label_en="Executive Approve & Sync Krayin CRM",
                    label_ar="اعتماد تنفيذي وتسجيل الطلب في ERP و Krayin",
                    style_variant="primary",
                    callback_type="APPROVE_HIGH_VALUE_PO",
                    payload_template={
                        "thread_or_po_id": po_id,
                        "decision": "APPROVE",
                        "po_draft_context": ctx,
                    },
                ),
                GenUIInteractiveActionSpec(
                    action_id="btn-po-modify",
                    label_en="Approve Reduced Qty (-2 Units)",
                    label_ar="تعديل الكمية (-2 وحدة) واعتماد الطلب",
                    style_variant="secondary",
                    callback_type="APPROVE_HIGH_VALUE_PO",
                    payload_template={
                        "thread_or_po_id": po_id,
                        "decision": "MODIFY_QTY",
                        "modified_quantity": max(1, quantity - 2),
                        "po_draft_context": ctx,
                    },
                ),
                GenUIInteractiveActionSpec(
                    action_id="btn-po-reject",
                    label_en="Reject Purchase Order",
                    label_ar="رفض أمر الشراء",
                    style_variant="danger",
                    callback_type="REJECT_HIGH_VALUE_PO",
                    payload_template={
                        "thread_or_po_id": po_id,
                        "decision": "REJECT",
                        "po_draft_context": ctx,
                    },
                ),
            ]
        return GenUIComponentEnvelope(
            component_id=f"ui-po-{po_id}",
            component_name=AllowedGenUIComponent.PROCUREMENT_APPROVAL_CARD,
            title_en=f"Executive Procurement Approval — {po_id}",
            title_ar=f"بطاقة الاعتماد المالي لأمر الشراء — {po_id}",
            badge_text=draft_res.decision_status.value,
            props={
                "po_number": po_id,
                "vendor_id": vendor_id,
                "sku": sku_code,
                "quantity": quantity,
                "subtotal": draft_res.subtotal,
                "vat_amount": draft_res.vat_amount,
                "total_amount": draft_res.total_amount,
                "currency": draft_res.currency,
                "decision_status": draft_res.decision_status.value,
                "requires_human_approval": draft_res.requires_human_approval,
                "audit_message": draft_res.audit_message,
                "krayin_crm_payload": draft_res.krayin_crm_payload,
            },
            actions=actions,
        )

    async def handle_ui_action_callback(
        self,
        request: GenUIActionCallbackRequest,
    ) -> GenUIActionCallbackResponse:
        """Process live Vue 3 button click, verify RBAC, mutate ERP / resume RPA, and return synced UI state."""
        emp = self._resolve_employee(request.tenant_id, request.reviewer_employee_id)
        role = str(emp["role_level"]).upper()
        reviewer_label = f"{emp['full_name']} ({emp['employee_id']})"

        if request.callback_type == "DECIDE_CUSTOMS_RPA":
            action_enum = (
                BrowserRPADecisionAction.APPROVE_FINAL_SUBMIT
                if request.decision == "APPROVE_FINAL_SUBMIT"
                else BrowserRPADecisionAction.ABORT_SUBMISSION
            )
            updated_thread = await self.rpa_service.decide_final_submit(
                request.thread_or_po_id,
                BrowserRPAResumeRequest(
                    tenant_id=request.tenant_id,
                    reviewer_employee_id=request.reviewer_employee_id,
                    decision=action_enum,
                    reviewer_notes=request.reviewer_notes,
                ),
            )
            updated_comp = self._build_customs_rpa_component(updated_thread)
            return GenUIActionCallbackResponse(
                tenant_id=request.tenant_id,
                callback_type=request.callback_type,
                thread_or_po_id=updated_thread.thread_id,
                updated_status=updated_thread.workflow_status.value,
                verified_reviewer=reviewer_label,
                verified_role=role,
                updated_component=updated_comp,
                audit_message=updated_thread.audit_summary,
            )

        if request.callback_type in {"APPROVE_HIGH_VALUE_PO", "REJECT_HIGH_VALUE_PO"}:
            if role not in {"FINANCE_ADMIN", "CTO"}:
                raise PermissionError(
                    f"RBAC Block: High-value PO sign-off (>25,000) requires FINANCE_ADMIN or CTO; caller has '{role}'."
                )

            ctx = request.po_draft_context or {}
            vendor_id = str(ctx.get("vendor_id") or "VND-KSA-101")
            sku_code = str(ctx.get("sku") or "SKU-NET-48P")
            final_qty = int(request.modified_quantity or ctx.get("quantity") or 6)

            if request.callback_type == "REJECT_HIGH_VALUE_PO" or request.decision == "REJECT":
                rejected_comp = GenUIComponentEnvelope(
                    component_id=f"ui-po-{request.thread_or_po_id}",
                    component_name=AllowedGenUIComponent.PROCUREMENT_APPROVAL_CARD,
                    title_en=f"Executive Procurement Approval — {request.thread_or_po_id}",
                    title_ar=f"بطاقة الاعتماد المالي لأمر الشراء — {request.thread_or_po_id}",
                    badge_text="REJECTED_BY_EXECUTIVE",
                    props={
                        "po_number": request.thread_or_po_id,
                        "vendor_id": vendor_id,
                        "sku": sku_code,
                        "quantity": final_qty,
                        "decision_status": "REJECTED_BY_EXECUTIVE",
                        "requires_human_approval": False,
                        "audit_message": f"Rejected by {reviewer_label} ({role}): {request.reviewer_notes}",
                    },
                    actions=[],
                )
                return GenUIActionCallbackResponse(
                    tenant_id=request.tenant_id,
                    callback_type=request.callback_type,
                    thread_or_po_id=request.thread_or_po_id,
                    updated_status="REJECTED_BY_EXECUTIVE",
                    verified_reviewer=reviewer_label,
                    verified_role=role,
                    updated_component=rejected_comp,
                    audit_message=f"Purchase order '{request.thread_or_po_id}' rejected by {reviewer_label}.",
                )

            committed = self.erp_gateway.create_krayin_purchase_order(
                PurchaseOrderDraftRequest(
                    tenant_id=request.tenant_id,
                    vendor_id=vendor_id,
                    requester_role=role,
                    idempotency_key=f"exec-approved-{request.thread_or_po_id}-q{final_qty}",
                    items=[PurchaseOrderDraftLineInput(sku=sku_code, quantity=final_qty)],
                    notes=f"Executive GenUI Approval by {reviewer_label}: {request.reviewer_notes}",
                )
            )
            updated_comp = self._build_po_approval_component(
                draft_res=committed,
                vendor_id=vendor_id,
                sku_code=sku_code,
                quantity=final_qty,
            )
            return GenUIActionCallbackResponse(
                tenant_id=request.tenant_id,
                callback_type=request.callback_type,
                thread_or_po_id=committed.po_number or request.thread_or_po_id,
                updated_status=committed.decision_status.value,
                verified_reviewer=reviewer_label,
                verified_role=role,
                updated_component=updated_comp,
                audit_message=committed.audit_message,
            )

        raise ValueError(f"Unsupported GenUI callback_type: '{request.callback_type}'.")


def create_agent13_app(
    service: GenerativeUIExecutiveAssistantService | None = None,
) -> FastAPI:
    """FastAPI Microservice Factory for Agent #13 (`Server-Driven Generative UI SSE`)."""
    svc = service or GenerativeUIExecutiveAssistantService()
    app = FastAPI(
        title="FDE Agent #13 - Server-Driven Generative UI Executive Assistant (SSE + Vue 3)",
        version="1.0.0",
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "agent": "agent_13_generative_ui_assistant",
            "transport": "text/event-stream (SSE)",
            "registered_vue_components": [c.value for c in AllowedGenUIComponent],
        }

    @app.post("/api/v1/genui/stream")
    async def stream_genui_endpoint(payload: GenUIExecutiveStreamRequest) -> StreamingResponse:
        return StreamingResponse(
            svc.stream_executive_response(payload),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
            },
        )

    @app.post("/api/v1/genui/actions/callback", response_model=GenUIActionCallbackResponse)
    async def genui_callback_endpoint(
        payload: GenUIActionCallbackRequest,
    ) -> GenUIActionCallbackResponse:
        try:
            return await svc.handle_ui_action_callback(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_agent13_app()
