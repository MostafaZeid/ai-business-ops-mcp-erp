"""Strict Pydantic v2 Server-Driven UI Contracts for Agent #13 (`Generative UI Executive Assistant`).

Zero-XSS Server-Driven Component Registry:
- The LLM / Orchestrator NEVER emits raw HTML or executable `<script>` strings!
- Instead, FastAPI streams typed **Server-Sent Events (`SSE`)** where `event: ui_component` carries a
  Pydantic-validated `GenUIComponentEnvelope` restricted to 4 registered `Vue 3` components:
  1. `FinancialDataTableCard` (Agent #7 Safe Text-to-SQL relational tables + aggregate KPIs)
  2. `CompetitorVarianceMatrixCard` (Agent #12 Market & Competitor pricing variance matrix)
  3. `ProcurementApprovalCard` (Agent #10 High-Value `> 25,000 SAR/AED` PO interactive approval card)
  4. `CustomsClearanceHITLCard` (Agent #8 Staged Playwright RPA form + pre-submit screenshot approval card)
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class AllowedGenUIComponent(StrEnum):
    """Strict whitelist of Vue 3 components the frontend dynamic renderer is permitted to mount."""

    FINANCIAL_DATA_TABLE_CARD = "FinancialDataTableCard"
    COMPETITOR_VARIANCE_MATRIX_CARD = "CompetitorVarianceMatrixCard"
    PROCUREMENT_APPROVAL_CARD = "ProcurementApprovalCard"
    CUSTOMS_CLEARANCE_HITL_CARD = "CustomsClearanceHITLCard"


class GenUISSEEventType(StrEnum):
    AGENT_STATUS = "agent_status"
    TEXT_DELTA = "text_delta"
    UI_COMPONENT = "ui_component"
    DONE = "done"


class GenUIInteractiveActionSpec(BaseModel):
    """Declarative button specification rendered inside Vue 3 Approval Cards."""

    action_id: str
    label_en: str
    label_ar: str
    style_variant: str = Field(default="primary", description="primary | secondary | danger")
    callback_type: str = Field(description="'APPROVE_HIGH_VALUE_PO' | 'REJECT_HIGH_VALUE_PO' | 'DECIDE_CUSTOMS_RPA'")
    payload_template: dict[str, Any] = Field(default_factory=dict)


class GenUIComponentEnvelope(BaseModel):
    """Typed JSON contract mapping a backend tool invocation directly to a live Vue 3 component."""

    component_id: str
    component_name: AllowedGenUIComponent
    title_en: str
    title_ar: str
    badge_text: str
    props: dict[str, Any]
    actions: list[GenUIInteractiveActionSpec] = Field(default_factory=list)


class GenUIExecutiveStreamRequest(BaseModel):
    """Inbound executive natural-language command streamed over `text/event-stream` (SSE)."""

    tenant_id: str = Field(default="TENANT_KSA_01", min_length=3, max_length=64)
    employee_id: str = Field(default="EMP-KSA-02", description="Authenticated executive employee_id.")
    prompt: str = Field(
        ...,
        min_length=3,
        max_length=1500,
        description="Arabic or English executive request (SQL analytics, market intel, PO >25K, or customs RPA).",
    )
    language: str = Field(default="ar", description="'ar' or 'en' UI language.")
    # Optional explicit parameters when staging customs clearance or PO drafts from quick-presets
    po_number: str | None = None
    declaration_id: str | None = None
    port: str | None = None
    duty_amount: float | None = None
    vendor_id: str | None = None
    sku: str | None = None
    quantity: int | None = None


class GenUIActionCallbackRequest(BaseModel):
    """Shared-State callback emitted when the executive clicks Approve / Modify / Reject on a Vue 3 Card."""

    tenant_id: str = Field(..., min_length=3, max_length=64)
    reviewer_employee_id: str = Field(
        default="EMP-KSA-02",
        description="Must hold MANAGER, FINANCE_ADMIN, or CTO role in `employees_hr`.",
    )
    callback_type: str = Field(
        ...,
        description="'APPROVE_HIGH_VALUE_PO' | 'REJECT_HIGH_VALUE_PO' | 'DECIDE_CUSTOMS_RPA'",
    )
    thread_or_po_id: str = Field(..., min_length=3, max_length=128)
    decision: str = Field(default="APPROVE", description="APPROVE | MODIFY_QTY | REJECT | APPROVE_FINAL_SUBMIT | ABORT_SUBMISSION")
    modified_quantity: int | None = Field(default=None, ge=1, le=5000)
    reviewer_notes: str = Field(default="Approved directly from Vue 3 Generative UI Executive Card.")
    po_draft_context: dict[str, Any] | None = None


class GenUIActionCallbackResponse(BaseModel):
    """Updated shared state returned immediately to the Vue 3 component after executive interaction."""

    tenant_id: str
    callback_type: str
    thread_or_po_id: str
    updated_status: str
    verified_reviewer: str
    verified_role: str
    updated_component: GenUIComponentEnvelope
    audit_message: str
