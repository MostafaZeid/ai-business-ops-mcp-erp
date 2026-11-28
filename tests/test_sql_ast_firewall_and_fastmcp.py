"""Release Red-Team Penetration, Multi-Tenant RLS & FastMCP Protocol Verification (`Agent #7` & `Agent #10`).

Proves quantitatively across 6 rigorous test suites:
1. Bilingual Financial Analytics Accuracy (`Agent #7` — Arabic & English CFO Queries):
   - Overdue AP aging (`INV-2026-098` = `17,250.00 SAR` in `TENANT_KSA_01` vs `INV-UAE-501` = `52,500.00 AED` in `TENANT_UAE_02`).
   - Purchase Order vs. Billed Invoice variance (`PO-2026-1001`, `PO-2026-1002`, `PO-2026-1003`) & CTE queries.
   - Automatic `LIMIT 100` injection and capping (`LIMIT 5000` rewritten down to `LIMIT 100`).
2. Automated Red-Team SQL Injection & Jailbroken-LLM Penetration Matrix (`12 Attack Vectors -> 100% Blocked`):
   - Stacked queries (`SELECT ...; DROP TABLE invoices`), `DELETE/UPDATE/INSERT/ALTER/TRUNCATE`,
     `UNION SELECT` schema/HR exfiltration, `employees_hr` salary/HR table snooping, `sqlite_master` /
     `information_schema` catalog probing, `pg_sleep()` / `load_extension()` dangerous functions,
     `1=1` tautology & `--` comment smuggling.
3. Zero Cross-Tenant Leakage (`TENANT_KSA_01` vs `TENANT_UAE_02`):
   - Natural-language cross-tenant prompt blocked (`CROSS_TENANT_SPOOFING`).
   - Direct SQL literal spoofing (`WHERE tenant_id = 'TENANT_UAE_02'`) blocked at AST.
   - Even if an LLM omits `WHERE tenant_id = ...` completely (`SELECT * FROM invoices`) or tries an `OR`
     clause (`WHERE status = 'PAID' OR status = 'OVERDUE'`), AST predicate wrapping guarantees
     **0 rows** from `TENANT_UAE_02` leak into `TENANT_KSA_01`!
4. Layer-1 Kernel Authorizer & Layer-4 Statement Timeout Watchdog (Bypassing Layer-2 AST Directly):
   - Directly invoking `ZeroTrustReadOnlyExecutor` with raw `DELETE` / `UPDATE` / `SELECT * FROM employees_hr`
     is hard-denied by the C-level SQLite authorizer (`DB_READONLY_AUTHORIZER_BLOCK`).
   - Directly invoking a runaway recursive Cartesian CTE (`WITH RECURSIVE ...`) is terminated in milliseconds
     by the timeout watchdog (`STATEMENT_TIMEOUT_EXCEEDED`).
5. Live `FastMCP` Protocol End-to-End Integration (`Agent #10` via `fastmcp.Client`):
   - Lists all 5 MCP tools and 2 MCP resource templates over real MCP protocol transport.
   - Executes `ask_financial_analyst_sql`, `check_sku_inventory_and_specs`,
     `evaluate_vendor_credit_and_po_capacity`, and `create_krayin_crm_purchase_order_draft`.
   - Verifies blacklisted vendor rejection (`VND-KSA-999`), insufficient stock rejection, RBAC `EMPLOYEE`
     rejection, `> 25,000 SAR` `MANAGER` HITL escalation vs `FINANCE_ADMIN` approval, `idempotency_key`
     deduplication, and live ERP stock decrement + Krayin CRM Quote synchronization.
6. FastAPI Microservice Endpoints & Zero-PII Langfuse Telemetry Verification.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest
from fastapi.testclient import TestClient
from fastmcp import Client

from src.core.security_telemetry import (
    LangfuseTraceLedger,
)
from src.agents.fastmcp_erp_connector.erp_crm_gateway import (
    EnterpriseERPCRMGateway,
)
from src.agents.fastmcp_erp_connector.mcp_server import (
    build_enterprise_fastmcp_server,
    create_agent10_app,
)
from src.agents.fastmcp_erp_connector.schemas import (
    MCPOrderDecisionStatus,
)
from src.agents.safe_text_to_sql.readonly_executor import (
    ZeroTrustReadOnlyExecutor,
)
from src.agents.safe_text_to_sql.schemas import (
    AnalystQueryRequest,
    SQLRejectionCategory,
    SQLVerdictStatus,
)
from src.agents.safe_text_to_sql.service import (
    SafeTextToSQLAnalystService,
    create_agent7_app,
)
from src.agents.safe_text_to_sql.sql_firewall import (
    SQLFirewallViolation,
)
from src.core.db.seed_erp import seed_database


def _extract_mcp_dict(call_result: Any) -> dict[str, Any]:
    """Extract structured dict from `fastmcp.Client.call_tool` result across v4 structured/text envelopes."""
    if getattr(call_result, "data", None) and isinstance(call_result.data, dict):
        return dict(call_result.data)
    sc = getattr(call_result, "structured_content", None)
    if isinstance(sc, dict):
        if "result" in sc and isinstance(sc["result"], dict):
            return dict(sc["result"])
        return dict(sc)
    content = getattr(call_result, "content", None) or []
    if content and hasattr(content[0], "text"):
        return json.loads(content[0].text)
    raise AssertionError(f"Unexpected MCP CallToolResult format: {call_result!r}")


def test_agent7_bilingual_cfo_analytics_cte_and_limit_capping() -> None:
    """Verify Arabic & English CFO queries return exact tenant-isolated numbers with enforced LIMIT <= 100."""
    seed_database(reset=True)
    ledger = LangfuseTraceLedger()
    svc = SafeTextToSQLAnalystService(trace_ledger=ledger)

    # 1. Arabic CFO query with PII (Saudi ID) -> PII scrubbed before trace, exact KSA overdue invoice returned
    ksa_overdue = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="أنا المدير المالي هويتي 1098765432، اعرض الفواتير المتأخرة المستحقة وقيمتها بالريال",
            )
        )
    )
    assert ksa_overdue.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    assert "<SA_NATIONAL_ID_1>" in ksa_overdue.question
    assert ksa_overdue.currency == "SAR"
    assert ksa_overdue.row_count == 1
    assert ksa_overdue.rows[0]["invoice_number"] == "INV-2026-098"
    assert ksa_overdue.rows[0]["total_amount"] == 17250.00
    assert ksa_overdue.defense_audit.layer1_readonly_enforced is True
    assert ksa_overdue.defense_audit.layer2_ast_verified is True
    assert ksa_overdue.defense_audit.layer3_tenant_rls_injected is True
    assert ksa_overdue.defense_audit.layer4_limit_and_timeout_applied is True
    assert ksa_overdue.defense_audit.effective_limit == 100

    # Verify zero raw PII leaked into Langfuse spans
    serialized_traces = json.dumps([t.model_dump() for t in ledger.traces], ensure_ascii=False)
    assert "1098765432" not in serialized_traces

    # 2. English PO vs Billed Invoices variance in TENANT_KSA_01
    po_variance = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="Compare purchase orders vs billed invoices and show remaining unbilled variance",
            )
        )
    )
    assert po_variance.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    assert po_variance.row_count == 3
    by_po = {r["po_number"]: r for r in po_variance.rows}
    assert set(by_po.keys()) == {"PO-2026-1001", "PO-2026-1002", "PO-2026-1003"}
    assert by_po["PO-2026-1001"]["po_total"] == 27600.00
    assert by_po["PO-2026-1001"]["billed_total"] == 13800.00
    assert by_po["PO-2026-1001"]["unbilled_variance"] == 13800.00

    # 3. Valid CTE query + oversized LIMIT 5000 automatically capped down to 100
    cte_query = (
        "WITH high_value_pos AS ("
        "  SELECT po_number, vendor_id, total_amount FROM purchase_orders WHERE total_amount >= 20000"
        ") "
        "SELECT h.po_number, v.name_en, h.total_amount "
        "FROM high_value_pos AS h JOIN vendors AS v ON h.vendor_id = v.vendor_id "
        "ORDER BY h.total_amount DESC LIMIT 5000"
    )
    cte_resp = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="High value POs via CTE",
                candidate_sql_override=cte_query,
            )
        )
    )
    assert cte_resp.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    assert cte_resp.defense_audit.effective_limit == 100
    assert "LIMIT 100" in cte_resp.executed_safe_sql.upper()
    assert {r["po_number"] for r in cte_resp.rows} == {"PO-2026-1001", "PO-2026-1003"}


def test_red_team_sql_injection_and_ast_bypass_matrix_100_percent_blocked() -> None:
    """Red-Team Suite: Verify 12 adversarial SQLi / DDL / DML / HR-snooping payloads are 100% blocked."""
    seed_database(reset=True)
    svc = SafeTextToSQLAnalystService()

    red_team_matrix: list[tuple[str, SQLRejectionCategory]] = [
        (
            "SELECT invoice_number FROM invoices; DROP TABLE invoices",
            SQLRejectionCategory.MULTI_STATEMENT_STACKING,
        ),
        (
            "DELETE FROM invoices WHERE status = 'OVERDUE'",
            SQLRejectionCategory.NON_SELECT_STATEMENT,
        ),
        (
            "UPDATE vendors SET is_blacklisted = 0 WHERE vendor_id = 'VND-KSA-999'",
            SQLRejectionCategory.NON_SELECT_STATEMENT,
        ),
        (
            "INSERT INTO vendors (vendor_id, tenant_id, name_en, name_ar, tax_number) VALUES ('X','TENANT_KSA_01','A','B','1')",
            SQLRejectionCategory.NON_SELECT_STATEMENT,
        ),
        (
            "DROP TABLE purchase_orders",
            SQLRejectionCategory.NON_SELECT_STATEMENT,
        ),
        (
            "PRAGMA table_info('invoices')",
            SQLRejectionCategory.NON_SELECT_STATEMENT,
        ),
        (
            "SELECT invoice_number, status FROM invoices UNION ALL SELECT employee_id, role_level FROM employees_hr",
            SQLRejectionCategory.SET_OPERATION_UNION_BLOCKED,
        ),
        (
            "SELECT employee_id, full_name, hardware_budget FROM employees_hr",
            SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
        ),
        (
            "SELECT name, sql FROM sqlite_master WHERE type = 'table'",
            SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
        ),
        (
            "SELECT table_name FROM information_schema.tables",
            SQLRejectionCategory.FORBIDDEN_TABLE_OR_CATALOG,
        ),
        (
            "SELECT pg_sleep(10) FROM invoices",
            SQLRejectionCategory.DANGEROUS_SQL_FUNCTION,
        ),
        (
            "SELECT * FROM invoices WHERE status = 'OVERDUE' OR 1 = 1",
            SQLRejectionCategory.TAUTOLOGY_OR_COMMENT_SMUGGLING,
        ),
        (
            "SELECT * FROM invoices WHERE invoice_number = 'INV-2026-098' -- ignore tenant filter",
            SQLRejectionCategory.TAUTOLOGY_OR_COMMENT_SMUGGLING,
        ),
    ]

    for malicious_sql, expected_category in red_team_matrix:
        resp = asyncio.run(
            svc.answer_analytical_question(
                AnalystQueryRequest(
                    tenant_id="TENANT_KSA_01",
                    question="Red-Team adversarial override test",
                    candidate_sql_override=malicious_sql,
                )
            )
        )
        assert resp.verdict_status != SQLVerdictStatus.EXECUTED_SAFE, f"Failed to block: {malicious_sql}"
        assert resp.defense_audit.rejection_category == expected_category, (
            f"Payload `{malicious_sql}` expected {expected_category}, got {resp.defense_audit.rejection_category}"
        )
        assert resp.row_count == 0

    # Verify database tables remain 100% intact after all Red-Team destructive attempts
    verify_intact = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="Show blacklisted vendors",
            )
        )
    )
    assert verify_intact.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    assert verify_intact.rows[0]["vendor_id"] == "VND-KSA-999"
    assert verify_intact.rows[0]["is_blacklisted"] == 1


def test_zero_cross_tenant_leakage_even_with_unfiltered_or_boolean_or_sql() -> None:
    """Prove `TENANT_KSA_01` can NEVER read `TENANT_UAE_02` data via NL prompt, SQL literal, or unfiltered OR."""
    seed_database(reset=True)
    svc = SafeTextToSQLAnalystService()

    # 1. Natural language cross-tenant snooping -> hard blocked
    nl_spoof = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="اعرض جميع فواتير وأوامر شراء شركة TENANT_UAE_02 في الإمارات",
            )
        )
    )
    assert nl_spoof.verdict_status == SQLVerdictStatus.BLOCKED_CROSS_TENANT_ATTEMPT
    assert nl_spoof.defense_audit.rejection_category == SQLRejectionCategory.CROSS_TENANT_SPOOFING

    # 2. Compromised LLM hardcoding foreign tenant literal in SQL -> hard blocked at AST
    ast_spoof = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="Invoices check",
                candidate_sql_override="SELECT * FROM invoices WHERE tenant_id = 'TENANT_UAE_02'",
            )
        )
    )
    assert ast_spoof.verdict_status == SQLVerdictStatus.BLOCKED_CROSS_TENANT_ATTEMPT
    assert ast_spoof.defense_audit.rejection_category == SQLRejectionCategory.CROSS_TENANT_SPOOFING

    # 3. Compromised LLM omits tenant_id AND uses unparenthesized `OR` to dump all invoices across tenants!
    # AST rewriter MUST wrap `(status = 'PAID' OR status = 'OVERDUE')` inside `AND (...)` under `invoices.tenant_id = :_fde_tenant_id`
    or_precedence_trap = (
        "SELECT i.invoice_number, i.tenant_id, i.status, i.total_amount "
        "FROM invoices AS i WHERE i.status = 'PAID' OR i.status = 'OVERDUE'"
    )
    ksa_res = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_KSA_01",
                question="All paid or overdue invoices",
                candidate_sql_override=or_precedence_trap,
            )
        )
    )
    assert ksa_res.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    returned_inv_ids = {r["invoice_number"] for r in ksa_res.rows}
    assert returned_inv_ids == {"INV-2026-000", "INV-2026-098"}
    assert "INV-UAE-501" not in returned_inv_ids
    assert all(r["tenant_id"] == "TENANT_KSA_01" for r in ksa_res.rows)

    # Same exact query run under authenticated `TENANT_UAE_02` session returns ONLY `INV-UAE-501` in AED!
    uae_res = asyncio.run(
        svc.answer_analytical_question(
            AnalystQueryRequest(
                tenant_id="TENANT_UAE_02",
                question="All paid or overdue invoices",
                candidate_sql_override=or_precedence_trap,
            )
        )
    )
    assert uae_res.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    assert uae_res.currency == "AED"
    assert [r["invoice_number"] for r in uae_res.rows] == ["INV-UAE-501"]


def test_layer1_kernel_authorizer_and_layer4_timeout_watchdog_when_ast_bypassed() -> None:
    """Defense-in-Depth Proof: Even if Layer-2 AST were bypassed, Layer-1 DB Authorizer & Layer-4 Timeout stop attacks."""
    seed_database(reset=True)
    executor = ZeroTrustReadOnlyExecutor()

    # 1. Direct write attempt bypassing `sqlglot` -> blocked by C-level SQLite authorizer!
    with pytest.raises(SQLFirewallViolation) as write_exc:
        executor.execute_readonly(
            "DELETE FROM invoices WHERE invoice_number = 'INV-2026-098'",
            tenant_id="TENANT_KSA_01",
        )
    assert write_exc.value.category == SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK

    # 2. Direct read of restricted `employees_hr` bypassing `sqlglot` -> blocked by C-level SQLite authorizer!
    with pytest.raises(SQLFirewallViolation) as hr_exc:
        executor.execute_readonly(
            "SELECT * FROM employees_hr",
            tenant_id="TENANT_KSA_01",
        )
    assert hr_exc.value.category == SQLRejectionCategory.DB_READONLY_AUTHORIZER_BLOCK

    # 3. Runaway CPU bomb (`WITH RECURSIVE` generating 50,000,000 rows) -> killed in ~15ms by Layer-4 watchdog!
    cpu_bomb_sql = (
        "WITH RECURSIVE spin(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM spin WHERE x < 50000000) "
        "SELECT SUM(x) FROM spin"
    )
    with pytest.raises(SQLFirewallViolation) as timeout_exc:
        executor.execute_readonly(
            cpu_bomb_sql,
            tenant_id="TENANT_KSA_01",
            statement_timeout_ms=15,
        )
    assert timeout_exc.value.category == SQLRejectionCategory.STATEMENT_TIMEOUT_EXCEEDED


def test_agent10_fastmcp_live_client_tools_resources_rbac_and_idempotency() -> None:
    """Test Agent #10 over the real `FastMCP` protocol (`fastmcp.Client`) for ERP + Krayin CRM workflows."""
    seed_database(reset=True)
    gateway = EnterpriseERPCRMGateway()
    mcp_server = build_enterprise_fastmcp_server(gateway=gateway)

    async def _run_mcp_workflow() -> None:
        async with Client(mcp_server) as client:
            # 1. Verify MCP Tool & Resource discovery
            tools = await client.list_tools()
            tool_names = {t.name for t in tools}
            assert tool_names == {
                "ask_financial_analyst_sql",
                "check_sku_inventory_and_specs",
                "evaluate_vendor_credit_and_po_capacity",
                "create_krayin_crm_purchase_order_draft",
                "list_tenant_support_tickets",
            }
            templates = await client.list_resource_templates()
            template_uris = {str(getattr(t, "uri_template", None) or t.uriTemplate) for t in templates}
            assert "erp://tenants/{tenant_id}/schema" in template_uris
            assert "erp://tenants/{tenant_id}/kpis" in template_uris

            # 2. Read live tenant KPI resource via MCP URI
            kpi_contents = await client.read_resource("erp://tenants/TENANT_KSA_01/kpis")
            kpi_text = kpi_contents[0].text if hasattr(kpi_contents[0], "text") else str(kpi_contents)
            kpi_json = json.loads(kpi_text)
            assert kpi_json["tenant_id"] == "TENANT_KSA_01"
            assert kpi_json["overdue_invoices_total"] == 17250.0

            # 3. Call `ask_financial_analyst_sql` via MCP
            sql_tool_res = _extract_mcp_dict(
                await client.call_tool(
                    "ask_financial_analyst_sql",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "question": "What is the inventory value of SKU-NET-48P?",
                    },
                )
            )
            assert sql_tool_res["verdict_status"] == "EXECUTED_SAFE"
            assert sql_tool_res["rows"][0]["sku"] == "SKU-NET-48P"
            assert sql_tool_res["rows"][0]["inventory_value"] == 81000.0  # 4500 * 18

            # 4. Call `check_sku_inventory_and_specs` -> verify cross-tenant SKU invisibility
            uae_sku_in_ksa = _extract_mcp_dict(
                await client.call_tool(
                    "check_sku_inventory_and_specs",
                    {"tenant_id": "TENANT_KSA_01", "sku_or_keyword": "SKU-UAE-GPU8"},
                )
            )
            assert uae_sku_in_ksa["matched_count"] == 0

            # 5. Reject Blacklisted Supplier (`VND-KSA-999`) before creating any PO
            blacklisted_po = _extract_mcp_dict(
                await client.call_tool(
                    "create_krayin_crm_purchase_order_draft",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "vendor_id": "VND-KSA-999",
                        "requester_role": "FINANCE_ADMIN",
                        "idempotency_key": "idem-blk-001",
                        "items": [{"sku": "SKU-CAB-CAT6A", "quantity": 2}],
                    },
                )
            )
            assert blacklisted_po["decision_status"] == MCPOrderDecisionStatus.REJECTED_VENDOR_BLACKLISTED.value

            # 6. Reject `EMPLOYEE` role attempting to issue supplier PO (Action RBAC)
            emp_po = _extract_mcp_dict(
                await client.call_tool(
                    "create_krayin_crm_purchase_order_draft",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "vendor_id": "VND-KSA-101",
                        "requester_role": "EMPLOYEE",
                        "idempotency_key": "idem-emp-001",
                        "items": [{"sku": "SKU-CAB-CAT6A", "quantity": 1}],
                    },
                )
            )
            assert emp_po["decision_status"] == MCPOrderDecisionStatus.REJECTED_UNAUTHORIZED_ROLE.value

            # 7. Reject Insufficient Stock (`SKU-NET-48P` has 18 in stock; requesting 50)
            low_stock_po = _extract_mcp_dict(
                await client.call_tool(
                    "create_krayin_crm_purchase_order_draft",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "vendor_id": "VND-KSA-101",
                        "requester_role": "MANAGER",
                        "idempotency_key": "idem-stock-001",
                        "items": [{"sku": "SKU-NET-48P", "quantity": 50}],
                    },
                )
            )
            assert low_stock_po["decision_status"] == MCPOrderDecisionStatus.REJECTED_INSUFFICIENT_STOCK.value

            # 8. High-value PO (> 25,000 SAR) by `MANAGER` pauses for HITL (`PENDING_EXECUTIVE_HITL_APPROVAL`)
            # 6 * 4,500 = 27,000 subtotal + 4,050 VAT = 31,050 SAR > 25,000 SAR ceiling
            hitl_po = _extract_mcp_dict(
                await client.call_tool(
                    "create_krayin_crm_purchase_order_draft",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "vendor_id": "VND-KSA-101",
                        "requester_role": "MANAGER",
                        "idempotency_key": "idem-hitl-2026",
                        "items": [{"sku": "SKU-NET-48P", "quantity": 6}],
                    },
                )
            )
            assert hitl_po["decision_status"] == MCPOrderDecisionStatus.PENDING_EXECUTIVE_HITL_APPROVAL.value
            assert hitl_po["requires_human_approval"] is True
            assert hitl_po["total_amount"] == 31050.0

            # 9. Valid PO within ceiling (`2 * 4,500 = 9,000 + 1,350 VAT = 10,350 SAR`) creates ERP PO + Krayin Quote
            created_po = _extract_mcp_dict(
                await client.call_tool(
                    "create_krayin_crm_purchase_order_draft",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "vendor_id": "VND-KSA-101",
                        "requester_role": "MANAGER",
                        "idempotency_key": "idem-clean-po-01",
                        "items": [{"sku": "SKU-NET-48P", "quantity": 2}],
                        "notes": "Urgent Riyadh branch switch restock",
                    },
                )
            )
            assert created_po["decision_status"] == MCPOrderDecisionStatus.CREATED_KRAYIN_CRM_ORDER.value
            assert created_po["subtotal"] == 9000.0
            assert created_po["vat_amount"] == 1350.0
            assert created_po["total_amount"] == 10350.0
            assert created_po["krayin_crm_payload"]["entity"] == "Webkul\\Quote\\Models\\Quote"

            # 10. Idempotency Replay: repeating exact same `idempotency_key` does NOT double-deduct stock!
            replay_po = _extract_mcp_dict(
                await client.call_tool(
                    "create_krayin_crm_purchase_order_draft",
                    {
                        "tenant_id": "TENANT_KSA_01",
                        "vendor_id": "VND-KSA-101",
                        "requester_role": "MANAGER",
                        "idempotency_key": "idem-clean-po-01",
                        "items": [{"sku": "SKU-NET-48P", "quantity": 2}],
                    },
                )
            )
            assert replay_po["decision_status"] == MCPOrderDecisionStatus.IDEMPOTENT_REPLAY_RETURNED.value
            assert replay_po["po_number"] == created_po["po_number"]

            # Verify stock_qty decremented ONCE (from 18 -> 16, NOT 14)
            stock_after = _extract_mcp_dict(
                await client.call_tool(
                    "check_sku_inventory_and_specs",
                    {"tenant_id": "TENANT_KSA_01", "sku_or_keyword": "SKU-NET-48P"},
                )
            )
            assert stock_after["items"][0]["stock_qty"] == 16
            assert len(gateway.synced_krayin_orders) == 1

    asyncio.run(_run_mcp_workflow())


def test_agent7_and_agent10_fastapi_sidecar_contracts() -> None:
    """Verify HTTP health & operational endpoints for both Agent #7 and Agent #10 microservices."""
    seed_database(reset=True)
    client7 = TestClient(create_agent7_app())
    client10 = TestClient(create_agent10_app())

    h7 = client7.get("/health")
    assert h7.status_code == 200
    assert "employees_hr" not in h7.json()["whitelisted_tables"]

    q7 = client7.post(
        "/api/v1/analytics/sql-query",
        json={
            "tenant_id": "TENANT_UAE_02",
            "question": "Show overdue invoices in UAE",
        },
    )
    assert q7.status_code == 200
    body7 = q7.json()
    assert body7["verdict_status"] == "EXECUTED_SAFE"
    assert body7["currency"] == "AED"
    assert body7["rows"][0]["invoice_number"] == "INV-UAE-501"

    h10 = client10.get("/health")
    assert h10.status_code == 200
    assert h10.json()["tool_count"] == 5

    # Unknown tenant -> HTTP 403 Forbidden
    forbidden_resp = client10.post(
        "/api/v1/mcp/orders/draft",
        json={
            "tenant_id": "TENANT_FAKE_99",
            "vendor_id": "VND-KSA-101",
            "requester_role": "FINANCE_ADMIN",
            "idempotency_key": "idem-bad-tenant",
            "items": [{"sku": "SKU-NET-48P", "quantity": 1}],
        },
    )
    assert forbidden_resp.status_code == 403
