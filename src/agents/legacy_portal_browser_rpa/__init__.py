"""Agent #8: Sandboxed Legacy Portal / Customs Browser RPA (`Playwright` + `LangGraph HITL`)."""

from src.agents.legacy_portal_browser_rpa.schemas import (
    BrowserRPADecisionAction,
    BrowserRPAStageRequest,
    BrowserRPAThreadState,
    BrowserRPAWorkflowStatus,
    CustomsShipmentRecord,
    RPASandboxAuditReport,
    RPAVaultCredentialAlias,
)
from src.agents.legacy_portal_browser_rpa.service import (
    LegacyPortalBrowserRPAService,
    app,
    create_agent8_app,
)

__all__ = [
    "BrowserRPADecisionAction",
    "BrowserRPAStageRequest",
    "BrowserRPAThreadState",
    "BrowserRPAWorkflowStatus",
    "CustomsShipmentRecord",
    "LegacyPortalBrowserRPAService",
    "RPASandboxAuditReport",
    "RPAVaultCredentialAlias",
    "app",
    "create_agent8_app",
]
