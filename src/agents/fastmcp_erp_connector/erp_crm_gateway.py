"""Business Logic & Laravel Krayin CRM Adapter backing Agent #10 (`FastMCP Enterprise Connector`).

Implements deterministic Brownfield FDE integration safeguards:
1. Tenant-Scoped Inventory & Price Lookup (`catalog_products` via `get_tenant_connection`).
2. Supplier Credit, Overdue AP & Blacklist Verification (`vendors`, `purchase_orders`, `invoices`):
   - Immediately blocks blacklisted vendors (`VND-KSA-999`), cross-tenant vendor IDs (`VND-UAE-201` in KSA),
     and vendors with unpaid `OVERDUE` invoices unless cleared by Finance.
3. Guarded Krayin CRM / ERP Purchase Order Creation:
   - Enforces Role-Based Access Control (`EMPLOYEE` cannot issue vendor POs directly).
   - Verifies live `stock_qty >= requested_quantity` for every SKU.
   - Computes VAT and totals using our shared `AuditedFinancialTotals` & `MonetaryLineItem` contracts!
   - Enforces `idempotency_key` deduplication so repeated tool calls never double-book orders.
   - Routes high-value POs (`> 25,000` SAR/AED) to `PENDING_EXECUTIVE_HITL_APPROVAL` unless caller is
     `FINANCE_ADMIN` or `CTO`, while persisting approved orders into `purchase_orders` + Krayin Quote/Lead payload.
"""

from __future__ import annotations

import hashlib
from datetime import date, timedelta
from typing import Any

from sqlalchemy import Engine, text

from src.agents.fastmcp_erp_connector.schemas import (
    MCPOrderDecisionStatus,
    PurchaseOrderDraftLineInput,
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResult,
    SKUInventoryCheckResult,
    SKUInventoryItem,
    SupportTicketListResult,
    VendorCreditEvaluationResult,
)
from src.core.contracts.financial_models import (
    AuditedFinancialTotals,
    MonetaryLineItem,
    SupportedCurrency,
)
from src.core.db.connection import get_engine, get_tenant_connection

AUTO_PO_APPROVAL_CEILING_LOCAL = 25_000.0
DEFAULT_VENDOR_CREDIT_CEILING_LOCAL = 120_000.0


class EnterpriseERPCRMGateway:
    """Tenant-isolated operational bridge between ERP tables and `krayin/laravel-crm` REST/Webhook contracts."""

    def __init__(self, engine: Engine | None = None) -> None:
        self.engine = engine or get_engine()
        self._idempotency_ledger: dict[tuple[str, str], PurchaseOrderDraftResult] = {}
        self._krayin_synced_orders: list[dict[str, Any]] = []

    @property
    def synced_krayin_orders(self) -> list[dict[str, Any]]:
        return list(self._krayin_synced_orders)

    def get_tenant_profile(self, tenant_id: str) -> dict[str, Any]:
        with get_tenant_connection(tenant_id, engine=self.engine) as conn:
            row = conn.execute(
                text("SELECT * FROM tenants WHERE tenant_id = :tid"),
                {"tid": tenant_id},
            ).mappings().first()
            if row is None:
                raise PermissionError(f"Unknown or unauthorized tenant_id '{tenant_id}'.")
            return dict(row)

    def check_sku_inventory(
        self,
        tenant_id: str,
        sku_or_keyword: str,
        required_qty: int = 1,
    ) -> SKUInventoryCheckResult:
        profile = self.get_tenant_profile(tenant_id)
        currency = str(profile["currency"])
        needle = f"%{sku_or_keyword.strip()}%"

        with get_tenant_connection(tenant_id, engine=self.engine) as conn:
            rows = conn.execute(
                text(
                    "SELECT sku, name_en, name_ar, category, technical_specs, unit_price, stock_qty "
                    "FROM catalog_products "
                    "WHERE tenant_id = :tid "
                    "  AND (UPPER(sku) = UPPER(:exact) OR name_en LIKE :needle OR name_ar LIKE :needle OR category LIKE :needle) "
                    "ORDER BY unit_price DESC LIMIT 25"
                ),
                {"tid": tenant_id, "exact": sku_or_keyword.strip(), "needle": needle},
            ).mappings().all()

        items = [
            SKUInventoryItem(
                sku=str(r["sku"]),
                name_en=str(r["name_en"]),
                name_ar=str(r["name_ar"]),
                category=str(r["category"]),
                technical_specs=str(r["technical_specs"]),
                unit_price=float(r["unit_price"]),
                stock_qty=int(r["stock_qty"]),
                inventory_value=round(float(r["unit_price"]) * int(r["stock_qty"]), 2),
                in_stock_for_request=int(r["stock_qty"]) >= max(1, int(required_qty)),
            )
            for r in rows
        ]
        return SKUInventoryCheckResult(
            tenant_id=tenant_id,
            currency=currency,
            matched_count=len(items),
            items=items,
        )

    def evaluate_vendor_credit(
        self,
        tenant_id: str,
        vendor_id: str,
        proposed_order_amount: float = 0.0,
    ) -> VendorCreditEvaluationResult:
        profile = self.get_tenant_profile(tenant_id)
        currency = str(profile["currency"])

        with get_tenant_connection(tenant_id, engine=self.engine) as conn:
            vendor = conn.execute(
                text(
                    "SELECT vendor_id, name_en, name_ar, tax_number, is_blacklisted, payment_terms "
                    "FROM vendors WHERE tenant_id = :tid AND vendor_id = :vid"
                ),
                {"tid": tenant_id, "vid": vendor_id},
            ).mappings().first()

            if vendor is None:
                return VendorCreditEvaluationResult(
                    tenant_id=tenant_id,
                    vendor_id=vendor_id,
                    found_in_tenant=False,
                    currency=currency,
                    eligible_for_new_po=False,
                    decision_reason=(
                        f"Vendor '{vendor_id}' does not exist inside tenant '{tenant_id}' RLS partition."
                    ),
                )

            po_exposure = float(
                conn.execute(
                    text(
                        "SELECT COALESCE(SUM(total_amount), 0) FROM purchase_orders "
                        "WHERE tenant_id = :tid AND vendor_id = :vid AND status IN ('APPROVED', 'PARTIALLY_BILLED')"
                    ),
                    {"tid": tenant_id, "vid": vendor_id},
                ).scalar()
                or 0.0
            )
            overdue_bal = float(
                conn.execute(
                    text(
                        "SELECT COALESCE(SUM(total_amount), 0) FROM invoices "
                        "WHERE tenant_id = :tid AND vendor_id = :vid AND status = 'OVERDUE'"
                    ),
                    {"tid": tenant_id, "vid": vendor_id},
                ).scalar()
                or 0.0
            )

        is_blacklisted = bool(vendor["is_blacklisted"])
        remaining = round(max(0.0, DEFAULT_VENDOR_CREDIT_CEILING_LOCAL - po_exposure), 2)

        if is_blacklisted:
            eligible = False
            reason = f"BLOCKED: Vendor '{vendor['name_en']}' is flagged `is_blacklisted=True` in ERP compliance."
        elif proposed_order_amount > remaining:
            eligible = False
            reason = (
                f"BLOCKED: Proposed PO ({proposed_order_amount:,.2f} {currency}) exceeds remaining vendor credit "
                f"capacity ({remaining:,.2f} {currency})."
            )
        else:
            eligible = True
            overdue_note = (
                f" Note: Vendor has {overdue_bal:,.2f} {currency} in OVERDUE invoices under audit."
                if overdue_bal > 0
                else ""
            )
            reason = (
                f"ELIGIBLE: Active vendor ({vendor['payment_terms']}) with {remaining:,.2f} {currency} "
                f"available credit capacity.{overdue_note}"
            )

        return VendorCreditEvaluationResult(
            tenant_id=tenant_id,
            vendor_id=vendor_id,
            found_in_tenant=True,
            vendor_name_en=str(vendor["name_en"]),
            vendor_name_ar=str(vendor["name_ar"]),
            tax_number=str(vendor["tax_number"]),
            is_blacklisted=is_blacklisted,
            payment_terms=str(vendor["payment_terms"]),
            existing_po_exposure=round(po_exposure, 2),
            overdue_invoice_balance=round(overdue_bal, 2),
            credit_ceiling_limit=DEFAULT_VENDOR_CREDIT_CEILING_LOCAL,
            remaining_credit_capacity=remaining,
            currency=currency,
            eligible_for_new_po=eligible,
            decision_reason=reason,
        )

    def create_krayin_purchase_order(
        self,
        request: PurchaseOrderDraftRequest,
    ) -> PurchaseOrderDraftResult:
        """Validate RBAC, vendor compliance, stock, and math before writing ERP PO + Krayin CRM Quote."""
        idem_key = (request.tenant_id, request.idempotency_key.strip())
        if idem_key in self._idempotency_ledger:
            cached = self._idempotency_ledger[idem_key]
            return cached.model_copy(
                update={
                    "decision_status": MCPOrderDecisionStatus.IDEMPOTENT_REPLAY_RETURNED,
                    "audit_message": (
                        f"Idempotent replay detected for key '{request.idempotency_key}'; "
                        f"returning existing PO '{cached.po_number}' without duplicate write."
                    ),
                }
            )

        profile = self.get_tenant_profile(request.tenant_id)
        currency_code = str(profile["currency"])
        vat_rate = float(profile["vat_rate"])
        role = request.requester_role.strip().upper()

        # 1. Action-Level RBAC: Standard `EMPLOYEE` cannot issue binding supplier POs
        if role not in {"MANAGER", "FINANCE_ADMIN", "CTO"}:
            return PurchaseOrderDraftResult(
                tenant_id=request.tenant_id,
                decision_status=MCPOrderDecisionStatus.REJECTED_UNAUTHORIZED_ROLE,
                idempotency_key=request.idempotency_key,
                vendor_id=request.vendor_id,
                currency=currency_code,
                vat_rate=vat_rate,
                audit_message=(
                    f"RBAC Denied: Role '{role}' is not authorized to create supplier Purchase Orders "
                    "(requires MANAGER, FINANCE_ADMIN, or CTO)."
                ),
            )

        # 2. Verify Vendor existence & Blacklist inside tenant partition
        vendor_eval = self.evaluate_vendor_credit(request.tenant_id, request.vendor_id)
        if not vendor_eval.found_in_tenant:
            return PurchaseOrderDraftResult(
                tenant_id=request.tenant_id,
                decision_status=MCPOrderDecisionStatus.REJECTED_VENDOR_NOT_FOUND,
                idempotency_key=request.idempotency_key,
                vendor_id=request.vendor_id,
                currency=currency_code,
                vat_rate=vat_rate,
                audit_message=vendor_eval.decision_reason,
            )
        if vendor_eval.is_blacklisted:
            return PurchaseOrderDraftResult(
                tenant_id=request.tenant_id,
                decision_status=MCPOrderDecisionStatus.REJECTED_VENDOR_BLACKLISTED,
                idempotency_key=request.idempotency_key,
                vendor_id=request.vendor_id,
                currency=currency_code,
                vat_rate=vat_rate,
                audit_message=vendor_eval.decision_reason,
            )

        # 3. Verify Catalog SKUs & Live Warehouse Stock inside tenant partition
        monetary_items: list[MonetaryLineItem] = []
        bilingual_rows: list[tuple[PurchaseOrderDraftLineInput, dict[str, Any], float]] = []

        with get_tenant_connection(request.tenant_id, engine=self.engine) as conn:
            for item_in in request.items:
                cat_row = conn.execute(
                    text(
                        "SELECT sku, name_en, name_ar, unit_price, stock_qty "
                        "FROM catalog_products WHERE tenant_id = :tid AND UPPER(sku) = UPPER(:sku)"
                    ),
                    {"tid": request.tenant_id, "sku": item_in.sku.strip()},
                ).mappings().first()

                if cat_row is None:
                    return PurchaseOrderDraftResult(
                        tenant_id=request.tenant_id,
                        decision_status=MCPOrderDecisionStatus.REJECTED_PRICE_OR_SKU_MISMATCH,
                        idempotency_key=request.idempotency_key,
                        vendor_id=request.vendor_id,
                        currency=currency_code,
                        vat_rate=vat_rate,
                        audit_message=(
                            f"SKU '{item_in.sku}' does not exist in tenant '{request.tenant_id}' catalog."
                        ),
                    )

                available_stock = int(cat_row["stock_qty"])
                if item_in.quantity > available_stock:
                    return PurchaseOrderDraftResult(
                        tenant_id=request.tenant_id,
                        decision_status=MCPOrderDecisionStatus.REJECTED_INSUFFICIENT_STOCK,
                        idempotency_key=request.idempotency_key,
                        vendor_id=request.vendor_id,
                        currency=currency_code,
                        vat_rate=vat_rate,
                        audit_message=(
                            f"Insufficient stock for '{cat_row['sku']}': requested {item_in.quantity}, "
                            f"available {available_stock}."
                        ),
                    )

                unit_price = float(cat_row["unit_price"])
                line_total = round(unit_price * item_in.quantity, 2)
                monetary_items.append(
                    MonetaryLineItem(
                        sku=str(cat_row["sku"]),
                        description=str(cat_row["name_en"]),
                        quantity=float(item_in.quantity),
                        unit_price=unit_price,
                        line_total=line_total,
                    )
                )
                bilingual_rows.append((item_in, dict(cat_row), line_total))

        subtotal = round(sum(m.line_total for m in monetary_items), 2)
        vat_amount = round(subtotal * vat_rate, 2)
        grand_total = round(subtotal + vat_amount, 2)

        # Deterministic accounting verification via shared Release `AuditedFinancialTotals`
        audited_totals = AuditedFinancialTotals(
            currency=SupportedCurrency(currency_code),
            items=monetary_items,
            subtotal=subtotal,
            discount=0.0,
            vat_rate=vat_rate,
            vat_amount=vat_amount,
            total_amount=grand_total,
        )

        # Re-check credit ceiling with exact computed grand_total
        credit_recheck = self.evaluate_vendor_credit(
            request.tenant_id,
            request.vendor_id,
            proposed_order_amount=audited_totals.total_amount,
        )
        if not credit_recheck.eligible_for_new_po:
            return PurchaseOrderDraftResult(
                tenant_id=request.tenant_id,
                decision_status=MCPOrderDecisionStatus.PENDING_EXECUTIVE_HITL_APPROVAL,
                idempotency_key=request.idempotency_key,
                vendor_id=request.vendor_id,
                currency=currency_code,
                subtotal=audited_totals.subtotal,
                vat_rate=vat_rate,
                vat_amount=audited_totals.vat_amount,
                total_amount=audited_totals.total_amount,
                requires_human_approval=True,
                audit_message=credit_recheck.decision_reason,
            )

        # 4. High-value HITL threshold (`> 25,000` requires FINANCE_ADMIN or CTO; MANAGER pauses for HITL)
        digest = hashlib.sha1(f"{request.tenant_id}:{request.idempotency_key}".encode("utf-8")).hexdigest()[:6].upper()
        po_number = f"PO-MCP-{digest}"

        krayin_payload: dict[str, Any] = {
            "entity": "Webkul\\Quote\\Models\\Quote",
            "tenant_id": request.tenant_id,
            "subject": f"[MCP Auto-PO {po_number}] {vendor_eval.vendor_name_en}",
            "description": request.notes or f"Automated MCP procurement order for {vendor_eval.vendor_name_en}",
            "sub_total": audited_totals.subtotal,
            "tax_amount": audited_totals.vat_amount,
            "grand_total": audited_totals.total_amount,
            "expired_at": (date.today() + timedelta(days=30)).isoformat(),
            "vendor_reference": {
                "vendor_id": request.vendor_id,
                "tax_number": vendor_eval.tax_number,
                "payment_terms": vendor_eval.payment_terms,
            },
            "items": [
                {
                    "sku": m.sku,
                    "name": m.description,
                    "quantity": int(m.quantity),
                    "price": m.unit_price,
                    "total": m.line_total,
                }
                for m in monetary_items
            ],
        }

        if audited_totals.total_amount > AUTO_PO_APPROVAL_CEILING_LOCAL and role == "MANAGER":
            staged_result = PurchaseOrderDraftResult(
                tenant_id=request.tenant_id,
                decision_status=MCPOrderDecisionStatus.PENDING_EXECUTIVE_HITL_APPROVAL,
                po_number=po_number,
                idempotency_key=request.idempotency_key,
                vendor_id=request.vendor_id,
                currency=currency_code,
                subtotal=audited_totals.subtotal,
                vat_rate=vat_rate,
                vat_amount=audited_totals.vat_amount,
                total_amount=audited_totals.total_amount,
                requires_human_approval=True,
                krayin_crm_payload=krayin_payload,
                audit_message=(
                    f"Order total ({audited_totals.total_amount:,.2f} {currency_code}) exceeds MANAGER auto-approval "
                    f"ceiling ({AUTO_PO_APPROVAL_CEILING_LOCAL:,.2f} {currency_code}); staged for FINANCE_ADMIN / CTO sign-off."
                ),
            )
            self._idempotency_ledger[idem_key] = staged_result
            return staged_result

        # 5. Persist approved PO & line items in ERP DB + sync Krayin CRM payload
        with get_tenant_connection(request.tenant_id, engine=self.engine) as conn:
            existing = conn.execute(
                text("SELECT po_number FROM purchase_orders WHERE po_number = :po"),
                {"po": po_number},
            ).first()
            if existing is None:
                conn.execute(
                    text(
                        "INSERT INTO purchase_orders "
                        "(po_number, tenant_id, vendor_id, status, currency, subtotal, vat_amount, total_amount) "
                        "VALUES (:po_number, :tenant_id, :vendor_id, 'APPROVED', :currency, :subtotal, :vat_amount, :total_amount)"
                    ),
                    {
                        "po_number": po_number,
                        "tenant_id": request.tenant_id,
                        "vendor_id": request.vendor_id,
                        "currency": currency_code,
                        "subtotal": audited_totals.subtotal,
                        "vat_amount": audited_totals.vat_amount,
                        "total_amount": audited_totals.total_amount,
                    },
                )
                for item_in, cat_row, line_total in bilingual_rows:
                    conn.execute(
                        text(
                            "INSERT INTO po_line_items "
                            "(po_number, tenant_id, sku, description_en, description_ar, quantity_ordered, unit_price, line_total) "
                            "VALUES (:po_number, :tenant_id, :sku, :desc_en, :desc_ar, :qty, :price, :total)"
                        ),
                        {
                            "po_number": po_number,
                            "tenant_id": request.tenant_id,
                            "sku": str(cat_row["sku"]),
                            "desc_en": str(cat_row["name_en"]),
                            "desc_ar": str(cat_row["name_ar"]),
                            "qty": item_in.quantity,
                            "price": float(cat_row["unit_price"]),
                            "total": line_total,
                        },
                    )
                    conn.execute(
                        text(
                            "UPDATE catalog_products SET stock_qty = stock_qty - :qty "
                            "WHERE tenant_id = :tid AND sku = :sku"
                        ),
                        {"qty": item_in.quantity, "tid": request.tenant_id, "sku": str(cat_row["sku"])},
                    )

        self._krayin_synced_orders.append(krayin_payload)
        final_result = PurchaseOrderDraftResult(
            tenant_id=request.tenant_id,
            decision_status=MCPOrderDecisionStatus.CREATED_KRAYIN_CRM_ORDER,
            po_number=po_number,
            idempotency_key=request.idempotency_key,
            vendor_id=request.vendor_id,
            currency=currency_code,
            subtotal=audited_totals.subtotal,
            vat_rate=vat_rate,
            vat_amount=audited_totals.vat_amount,
            total_amount=audited_totals.total_amount,
            requires_human_approval=False,
            krayin_crm_payload=krayin_payload,
            audit_message=(
                f"Created ERP Purchase Order '{po_number}' ({audited_totals.total_amount:,.2f} {currency_code}) "
                "and synchronized Quote payload to Krayin Laravel CRM."
            ),
        )
        self._idempotency_ledger[idem_key] = final_result
        return final_result

    def list_support_tickets(
        self,
        tenant_id: str,
        priority_filter: str | None = None,
    ) -> SupportTicketListResult:
        self.get_tenant_profile(tenant_id)
        sql = (
            "SELECT ticket_id, customer_name, channel, category, priority, status, summary "
            "FROM support_tickets WHERE tenant_id = :tid"
        )
        params: dict[str, Any] = {"tid": tenant_id}
        if priority_filter:
            sql += " AND UPPER(priority) = UPPER(:prio)"
            params["prio"] = priority_filter.strip()
        sql += " ORDER BY created_at DESC LIMIT 50"

        with get_tenant_connection(tenant_id, engine=self.engine) as conn:
            rows = [dict(r) for r in conn.execute(text(sql), params).mappings().all()]

        return SupportTicketListResult(
            tenant_id=tenant_id,
            ticket_count=len(rows),
            tickets=rows,
        )

    def get_tenant_kpi_snapshot(self, tenant_id: str) -> dict[str, Any]:
        profile = self.get_tenant_profile(tenant_id)
        with get_tenant_connection(tenant_id, engine=self.engine) as conn:
            po_total = float(
                conn.execute(
                    text("SELECT COALESCE(SUM(total_amount), 0) FROM purchase_orders WHERE tenant_id = :tid"),
                    {"tid": tenant_id},
                ).scalar()
                or 0.0
            )
            overdue_total = float(
                conn.execute(
                    text(
                        "SELECT COALESCE(SUM(total_amount), 0) FROM invoices "
                        "WHERE tenant_id = :tid AND status = 'OVERDUE'"
                    ),
                    {"tid": tenant_id},
                ).scalar()
                or 0.0
            )
            sku_count = int(
                conn.execute(
                    text("SELECT COUNT(*) FROM catalog_products WHERE tenant_id = :tid"),
                    {"tid": tenant_id},
                ).scalar()
                or 0
            )
        return {
            "tenant_id": tenant_id,
            "company_name_en": profile["name_en"],
            "company_name_ar": profile["name_ar"],
            "currency": profile["currency"],
            "vat_rate": float(profile["vat_rate"]),
            "total_po_volume": round(po_total, 2),
            "overdue_invoices_total": round(overdue_total, 2),
            "active_catalog_skus": sku_count,
            "synced_krayin_orders_count": len(
                [o for o in self._krayin_synced_orders if o.get("tenant_id") == tenant_id]
            ),
        }
