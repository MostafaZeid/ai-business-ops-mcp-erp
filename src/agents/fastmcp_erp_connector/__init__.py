"""Agent #10: Custom FastMCP Enterprise Connector (ERP + Krayin Laravel CRM Bridge)."""

from src.agents.fastmcp_erp_connector.erp_crm_gateway import (
    EnterpriseERPCRMGateway,
)
from src.agents.fastmcp_erp_connector.mcp_server import (
    build_enterprise_fastmcp_server,
    create_agent10_app,
)
from src.agents.fastmcp_erp_connector.schemas import (
    MCPOrderDecisionStatus,
    PurchaseOrderDraftLineInput,
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResult,
    SKUInventoryCheckResult,
    SupportTicketListResult,
    VendorCreditEvaluationResult,
)

__all__ = [
    "EnterpriseERPCRMGateway",
    "MCPOrderDecisionStatus",
    "PurchaseOrderDraftLineInput",
    "PurchaseOrderDraftRequest",
    "PurchaseOrderDraftResult",
    "SKUInventoryCheckResult",
    "SupportTicketListResult",
    "VendorCreditEvaluationResult",
    "build_enterprise_fastmcp_server",
    "create_agent10_app",
]
