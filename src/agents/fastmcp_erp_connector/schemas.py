"""Strict Pydantic Contracts for Agent #10 (`Custom FastMCP Enterprise Connector`).

Standardizes tool input/output schemas across:
1. Safe Text-to-SQL Financial Analytics delegation (`Agent #7`)
2. Real-time Tenant-Isolated SKU Inventory & Technical Specs lookup
3. Vendor Blacklist, Tax ID & Credit Exposure evaluation
4. Guarded Krayin Laravel CRM / ERP Purchase Order Draft submission (with Idempotency,
   `AuditedFinancialTotals` verification, Stock Reservation check, and HITL Approval threshold)
5. Tenant-Isolated Support Ticket inspection
"""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class MCPOrderDecisionStatus(StrEnum):
    CREATED_KRAYIN_CRM_ORDER = "CREATED_KRAYIN_CRM_ORDER"
    IDEMPOTENT_REPLAY_RETURNED = "IDEMPOTENT_REPLAY_RETURNED"
    PENDING_EXECUTIVE_HITL_APPROVAL = "PENDING_EXECUTIVE_HITL_APPROVAL"
    REJECTED_VENDOR_BLACKLISTED = "REJECTED_VENDOR_BLACKLISTED"
    REJECTED_VENDOR_NOT_FOUND = "REJECTED_VENDOR_NOT_FOUND"
    REJECTED_INSUFFICIENT_STOCK = "REJECTED_INSUFFICIENT_STOCK"
    REJECTED_PRICE_OR_SKU_MISMATCH = "REJECTED_PRICE_OR_SKU_MISMATCH"
    REJECTED_UNAUTHORIZED_ROLE = "REJECTED_UNAUTHORIZED_ROLE"


class SKUInventoryItem(BaseModel):
    sku: str
    name_en: str
    name_ar: str
    category: str
    technical_specs: str
    unit_price: float
    stock_qty: int
    inventory_value: float
    in_stock_for_request: bool


class SKUInventoryCheckResult(BaseModel):
    tenant_id: str
    currency: str
    matched_count: int
    items: list[SKUInventoryItem] = Field(default_factory=list)


class VendorCreditEvaluationResult(BaseModel):
    tenant_id: str
    vendor_id: str
    found_in_tenant: bool
    vendor_name_en: str | None = None
    vendor_name_ar: str | None = None
    tax_number: str | None = None
    is_blacklisted: bool = False
    payment_terms: str | None = None
    existing_po_exposure: float = 0.0
    overdue_invoice_balance: float = 0.0
    credit_ceiling_limit: float = 100_000.0
    remaining_credit_capacity: float = 0.0
    currency: str = "SAR"
    eligible_for_new_po: bool = False
    decision_reason: str


class PurchaseOrderDraftLineInput(BaseModel):
    sku: str = Field(min_length=3, max_length=64, description="Exact catalog SKU code.")
    quantity: int = Field(gt=0, le=10000, description="Strictly positive integer quantity.")


class PurchaseOrderDraftRequest(BaseModel):
    tenant_id: str = Field(
        min_length=3,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Authenticated tenant context.",
    )
    vendor_id: str = Field(min_length=3, max_length=64, description="Target ERP supplier ID.")
    requester_role: str = Field(
        default="MANAGER",
        description="Caller RBAC role: EMPLOYEE, MANAGER, FINANCE_ADMIN, or CTO.",
    )
    idempotency_key: str = Field(
        min_length=6,
        max_length=128,
        description="Deterministic client key preventing duplicate order creation on LLM/network retries.",
    )
    items: list[PurchaseOrderDraftLineInput] = Field(
        min_length=1,
        description="Requested SKU codes and quantities.",
    )
    notes: str = Field(default="", max_length=500)


class PurchaseOrderDraftResult(BaseModel):
    tenant_id: str
    decision_status: MCPOrderDecisionStatus
    po_number: str | None = None
    idempotency_key: str
    vendor_id: str
    currency: str
    subtotal: float = 0.0
    vat_rate: float = 0.0
    vat_amount: float = 0.0
    total_amount: float = 0.0
    requires_human_approval: bool = False
    krayin_crm_payload: dict[str, Any] | None = None
    audit_message: str


class SupportTicketListResult(BaseModel):
    tenant_id: str
    ticket_count: int
    tickets: list[dict[str, Any]] = Field(default_factory=list)
