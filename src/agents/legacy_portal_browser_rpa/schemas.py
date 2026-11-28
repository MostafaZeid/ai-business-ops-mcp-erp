"""Strict Pydantic v2 Contracts for Agent #8: Sandboxed Legacy Portal / Customs Browser RPA.

Enforces the 4 Zero-Trust Browser RPA Sandbox Guardrails:
1. Ephemeral Isolated Context (`Playwright` headless Chromium/Edge context per run; zero shared cookies).
2. Strict Egress & Scheme Firewall (`http`/`https` exclusively to whitelisted legacy portal hosts; blocks
   `file://`, `javascript:`, `data:`, cloud metadata IPs `169.254.169.254`, and external internet domains).
3. Zero-Prompt Vault Credential Injection (`credential_alias` resolved exclusively inside the browser login
   step—raw passwords NEVER enter prompts, state JSON, or Langfuse spans).
4. Pre-Submit Human-in-the-Loop (`LangGraph interrupt()`) with pre-submit screenshot / DOM verification
   before clicking the irreversible HTML `<button type="submit">Register Clearance</button>`.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field


class BrowserRPAWorkflowStatus(StrEnum):
    PAUSED_AWAITING_SUBMIT_HITL = "PAUSED_AWAITING_SUBMIT_HITL"
    SUBMITTED_AND_VERIFIED = "SUBMITTED_AND_VERIFIED"
    ABORTED_BY_HUMAN = "ABORTED_BY_HUMAN"
    BLOCKED_EGRESS_FIREWALL = "BLOCKED_EGRESS_FIREWALL"


class BrowserRPADecisionAction(StrEnum):
    APPROVE_FINAL_SUBMIT = "APPROVE_FINAL_SUBMIT"
    ABORT_SUBMISSION = "ABORT_SUBMISSION"


class RPAVaultCredentialAlias(StrEnum):
    LEGACY_CUSTOMS_PORTAL_KSA = "VAULT_LEGACY_CUSTOMS_KSA"
    LEGACY_CUSTOMS_PORTAL_UAE = "VAULT_LEGACY_CUSTOMS_UAE"


class CustomsShipmentRecord(BaseModel):
    """Structured row scraped from `#shipments-table` on the Legacy Customs HTML Portal."""

    declaration_id: str
    po_number: str
    port: str
    status: str
    duty_sar: str


class RPASandboxAuditReport(BaseModel):
    """Cryptographic & network isolation proof recorded for every Agent #8 browser session."""

    engine_used: str = Field(
        description="'playwright_chromium_headless' when Chromium/Edge binary is active, or 'asgi_html_dom_sandbox'."
    )
    ephemeral_context_isolated: bool = True
    egress_whitelist_enforced: bool = True
    blocked_requests_count: int = 0
    blocked_urls: list[str] = Field(default_factory=list)
    zero_raw_credentials_in_state: bool = True
    vault_alias_used: str
    pre_submit_screenshot_artifact: str | None = None
    post_submit_screenshot_artifact: str | None = None


class BrowserRPAStageRequest(BaseModel):
    """Inbound request to authenticate, scrape existing clearances, fill the HTML form, and pause before submit."""

    tenant_id: str = Field(..., min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    declaration_id: str = Field(
        ...,
        min_length=4,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Customs declaration number (e.g., DEC-KSA-7705).",
    )
    po_number: str = Field(..., min_length=4, max_length=64, description="Approved ERP Purchase Order reference.")
    port: str = Field(..., min_length=3, max_length=120, description="Port of entry (e.g., Jeddah Islamic Port).")
    duty_amount: float = Field(..., gt=0.0, le=5_000_000.0, description="Calculated customs duty in local currency.")
    submitted_by: str = Field(default="EMP-KSA-01", description="Employee initiating the clearance staging.")
    credential_alias: RPAVaultCredentialAlias = Field(
        default=RPAVaultCredentialAlias.LEGACY_CUSTOMS_PORTAL_KSA,
        description="Vault secret alias; raw password is NEVER passed by caller or LLM.",
    )
    target_portal_url: str | None = Field(
        default=None,
        description="Optional override URL tested against the strict Egress Domain Firewall.",
    )


class BrowserRPAResumeRequest(BaseModel):
    """RBAC-verified executive signal to click the final Submit button or abort the staged form."""

    tenant_id: str = Field(..., min_length=3, max_length=64)
    reviewer_employee_id: str = Field(
        default="EMP-KSA-02",
        description="Must hold MANAGER, FINANCE_ADMIN, or CTO role in `employees_hr`.",
    )
    decision: BrowserRPADecisionAction
    reviewer_notes: str = Field(
        default="Verified staged customs form fields and screenshot; authorized final portal submission.",
        min_length=3,
    )


class BrowserRPAThreadState(BaseModel):
    """Durable LangGraph-checkpointed state of a Legacy Portal Browser RPA session."""

    thread_id: str
    tenant_id: str
    workflow_status: BrowserRPAWorkflowStatus
    declaration_id: str
    po_number: str
    vendor_name: str = ""
    port: str
    duty_formatted: str
    currency: str = "SAR"
    portal_base_url: str
    existing_shipments_snapshot: list[CustomsShipmentRecord] = Field(default_factory=list)
    post_submit_shipments_snapshot: list[CustomsShipmentRecord] = Field(default_factory=list)
    declaration_verified_in_table: bool = False
    submitted_by: str
    reviewed_by: str | None = None
    reviewer_role: str | None = None
    reviewer_notes: str | None = None
    checkpoint_id: str | None = None
    langgraph_nodes_visited: list[str] = Field(default_factory=list)
    sandbox_audit: RPASandboxAuditReport
    audit_summary: str
    created_at: str
    updated_at: str
    processing_ms: float = 0.0
