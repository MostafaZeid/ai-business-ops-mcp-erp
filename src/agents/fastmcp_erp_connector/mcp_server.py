"""Agent #10: Custom FastMCP Enterprise Connector Server (`FastMCP v4` + Optional FastAPI Bridge).

Exposes a unified, audited Model Context Protocol (MCP) interface over:
1. ERP Multi-Tenant Database (`PostgreSQL 16 RLS` / `SQLite Sandbox`)
2. `Agent #7` (`4-Layer Zero-Trust Safe Text-to-SQL Business Analyst`)
3. `krayin/laravel-crm` Quote & Purchase Order synchronization gateway

Registered MCP Tools (5):
- `ask_financial_analyst_sql`: Natural-language CFO/Ops SQL analytics via 4-layer firewall.
- `check_sku_inventory_and_specs`: Bilingual SKU stock, pricing, and spec verification.
- `evaluate_vendor_credit_and_po_capacity`: Blacklist, tax ID, overdue balance & credit ceiling check.
- `create_krayin_crm_purchase_order_draft`: Idempotent, RBAC-gated ERP PO + Krayin Quote creation.
- `list_tenant_support_tickets`: Tenant-isolated customer support & billing escalation feed.

Registered MCP Resources (2):
- `erp://tenants/{tenant_id}/schema`: Whitelisted read-only SQL table metadata for LLM grounding.
- `erp://tenants/{tenant_id}/kpis`: Real-time executive KPI snapshot for the authenticated tenant.
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import FastAPI, HTTPException
from fastmcp import FastMCP
from sqlalchemy import Engine

from src.agents.fastmcp_erp_connector.erp_crm_gateway import (
    EnterpriseERPCRMGateway,
)
from src.agents.fastmcp_erp_connector.schemas import (
    PurchaseOrderDraftLineInput,
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResult,
    SKUInventoryCheckResult,
    SupportTicketListResult,
    VendorCreditEvaluationResult,
)
from src.agents.safe_text_to_sql.schemas import (
    AnalystQueryRequest,
    AnalystQueryResponse,
)
from src.agents.safe_text_to_sql.service import (
    ANALYST_SCHEMA_DDL_SUMMARY,
    SafeTextToSQLAnalystService,
)
from src.core.db.connection import get_engine


def build_enterprise_fastmcp_server(
    db_engine: Engine | None = None,
    analyst_service: SafeTextToSQLAnalystService | None = None,
    gateway: EnterpriseERPCRMGateway | None = None,
) -> FastMCP:
    """Construct the production `FastMCP` server instance for Agent #10."""
    eng = db_engine or get_engine()
    sql_svc = analyst_service or SafeTextToSQLAnalystService(db_engine=eng)
    erp_gw = gateway or EnterpriseERPCRMGateway(engine=eng)

    mcp = FastMCP(
        name="FDE-Enterprise-ERP-Krayin-Connector",
        instructions=(
            "Zero-Trust Enterprise MCP Server unifying safe read-only ERP SQL analytics (Agent #7) "
            "and RBAC/idempotency-guarded Krayin Laravel CRM procurement workflows (Agent #10). "
            "Every tool requires an explicit authenticated `tenant_id`."
        ),
    )

    @mcp.tool(
        name="ask_financial_analyst_sql",
        description=(
            "Answer Arabic or English CFO/Operations analytical questions (overdue invoices, PO vs invoice "
            "variances, supplier spend, stock valuation) using the 4-Layer Zero-Trust Text-to-SQL engine."
        ),
    )
    async def ask_financial_analyst_sql(
        tenant_id: str,
        question: str,
        requester_role: str = "FINANCE_ADMIN",
        max_rows: int = 50,
    ) -> dict[str, Any]:
        req = AnalystQueryRequest(
            tenant_id=tenant_id,
            question=question,
            requester_role=requester_role,
            max_rows=min(max(1, max_rows), 100),
        )
        resp: AnalystQueryResponse = await sql_svc.answer_analytical_question(req)
        return resp.model_dump()

    @mcp.tool(
        name="check_sku_inventory_and_specs",
        description=(
            "Check real-time warehouse stock quantity, unit price, and bilingual technical specs for a "
            "SKU code (e.g., SKU-NET-48P) or product keyword within the caller's isolated tenant catalog."
        ),
    )
    def check_sku_inventory_and_specs(
        tenant_id: str,
        sku_or_keyword: str,
        required_qty: int = 1,
    ) -> dict[str, Any]:
        res: SKUInventoryCheckResult = erp_gw.check_sku_inventory(
            tenant_id=tenant_id,
            sku_or_keyword=sku_or_keyword,
            required_qty=required_qty,
        )
        return res.model_dump()

    @mcp.tool(
        name="evaluate_vendor_credit_and_po_capacity",
        description=(
            "Verify whether a supplier is active, non-blacklisted, and within credit exposure limits "
            "before issuing a Purchase Order."
        ),
    )
    def evaluate_vendor_credit_and_po_capacity(
        tenant_id: str,
        vendor_id: str,
        proposed_order_amount: float = 0.0,
    ) -> dict[str, Any]:
        res: VendorCreditEvaluationResult = erp_gw.evaluate_vendor_credit(
            tenant_id=tenant_id,
            vendor_id=vendor_id,
            proposed_order_amount=proposed_order_amount,
        )
        return res.model_dump()

    @mcp.tool(
        name="create_krayin_crm_purchase_order_draft",
        description=(
            "Create a validated ERP Purchase Order and synchronize a Quote payload to Krayin Laravel CRM. "
            "Enforces RBAC, vendor blacklist check, live stock availability, deterministic VAT math, "
            "idempotency deduplication, and >25,000 HITL executive escalation."
        ),
    )
    def create_krayin_crm_purchase_order_draft(
        tenant_id: str,
        vendor_id: str,
        idempotency_key: str,
        items: list[dict[str, Any]],
        requester_role: str = "MANAGER",
        notes: str = "",
    ) -> dict[str, Any]:
        parsed_items = [PurchaseOrderDraftLineInput.model_validate(item) for item in items]
        req = PurchaseOrderDraftRequest(
            tenant_id=tenant_id,
            vendor_id=vendor_id,
            requester_role=requester_role,
            idempotency_key=idempotency_key,
            items=parsed_items,
            notes=notes,
        )
        res: PurchaseOrderDraftResult = erp_gw.create_krayin_purchase_order(req)
        return res.model_dump()

    @mcp.tool(
        name="list_tenant_support_tickets",
        description=(
            "List open or escalated customer support and billing tickets within the caller's tenant."
        ),
    )
    def list_tenant_support_tickets(
        tenant_id: str,
        priority_filter: str | None = None,
    ) -> dict[str, Any]:
        res: SupportTicketListResult = erp_gw.list_support_tickets(
            tenant_id=tenant_id,
            priority_filter=priority_filter,
        )
        return res.model_dump()

    @mcp.resource(
        "erp://tenants/{tenant_id}/schema",
        name="tenant_whitelisted_sql_schema",
        description="Read-only ERP SQL table definitions exposed to Agent #7 for the given tenant.",
        mime_type="application/json",
    )
    def read_tenant_schema_resource(tenant_id: str) -> str:
        profile = erp_gw.get_tenant_profile(tenant_id)
        return json.dumps(
            {
                "tenant_id": tenant_id,
                "currency": profile["currency"],
                "vat_rate": float(profile["vat_rate"]),
                "whitelisted_schema": ANALYST_SCHEMA_DDL_SUMMARY,
            },
            ensure_ascii=False,
        )

    @mcp.resource(
        "erp://tenants/{tenant_id}/kpis",
        name="tenant_live_erp_kpis",
        description="Live tenant-isolated financial & inventory KPI snapshot.",
        mime_type="application/json",
    )
    def read_tenant_kpis_resource(tenant_id: str) -> str:
        snapshot = erp_gw.get_tenant_kpi_snapshot(tenant_id)
        return json.dumps(snapshot, ensure_ascii=False)

    return mcp


def create_agent10_app(
    db_engine: Engine | None = None,
    analyst_service: SafeTextToSQLAnalystService | None = None,
    gateway: EnterpriseERPCRMGateway | None = None,
) -> FastAPI:
    """FastAPI Operational Sidecar exposing health, MCP tool manifest, and REST mirror for Laravel hosts."""
    eng = db_engine or get_engine()
    sql_svc = analyst_service or SafeTextToSQLAnalystService(db_engine=eng)
    erp_gw = gateway or EnterpriseERPCRMGateway(engine=eng)
    mcp_server = build_enterprise_fastmcp_server(
        db_engine=eng,
        analyst_service=sql_svc,
        gateway=erp_gw,
    )

    app = FastAPI(
        title="FDE Agent #10 - Custom FastMCP Enterprise ERP & Krayin Connector",
        version="1.0.0",
    )
    app.state.mcp_server = mcp_server
    app.state.erp_gateway = erp_gw
    app.state.analyst_service = sql_svc

    @app.get("/health")
    async def health() -> dict[str, Any]:
        tools = await mcp_server.list_tools()
        return {
            "status": "ok",
            "agent": "agent_10_fastmcp_erp_connector",
            "mcp_server_name": mcp_server.name,
            "registered_tools": [t.name for t in tools],
            "tool_count": len(tools),
        }

    @app.post("/api/v1/mcp/orders/draft", response_model=PurchaseOrderDraftResult)
    async def create_order_rest_bridge(payload: PurchaseOrderDraftRequest) -> PurchaseOrderDraftResult:
        try:
            return erp_gw.create_krayin_purchase_order(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


mcp = build_enterprise_fastmcp_server()
app = create_agent10_app()

if __name__ == "__main__":  # pragma: no cover
    mcp.run()
