"""Agent #8 Service: Sandboxed Legacy Customs Portal Browser RPA (`Playwright` + `LangGraph HITL`).

Workflow Topology (`StateGraph` backed by `SQLAlchemyCheckpointSaver`):
1. `verify_erp_po_and_egress`:
   - Enforces tenant isolation (`get_tenant_connection`) to verify the referenced Purchase Order belongs
     to `tenant_id` and its supplier is NOT blacklisted (`is_blacklisted == 0`).
   - Enforces the Zero-Trust Egress Firewall (`validate_portal_egress_url`) before launching any browser.
2. `stage_browser_form_and_capture`:
   - Launches an ephemeral headless `Playwright` Chromium browser, injects credentials from
     `SecretVaultCredentialInjector` (zero raw secrets in prompts/state), scrapes `#shipments-table`,
     fills the customs clearance HTML form, captures a pre-submit PNG screenshot, and stops BEFORE submit.
3. `await_final_submit_hitl`:
   - Calls `langgraph.types.interrupt(...)` so an authorized `MANAGER`, `FINANCE_ADMIN`, or `CTO` can
     inspect the pre-submit screenshot & staged fields (including directly inside `Agent #13` GenUI!).
4. `execute_or_abort_portal_submit`:
   - On `APPROVE_FINAL_SUBMIT`, clicks `Register Clearance`, captures the post-submit PNG screenshot,
     and verifies the new `declaration_id` row is live inside `#shipments-table`.
"""

from __future__ import annotations

import asyncio
import operator
import time
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any, TypedDict

from fastapi import FastAPI, HTTPException, Query
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy import Engine, text

from src.core.security_telemetry import fde_observe
from src.agents.legacy_portal_browser_rpa.sandbox_driver import (
    BrowserSandboxSecurityViolation,
    SandboxedLegacyBrowserDriver,
    validate_portal_egress_url,
)
from src.agents.legacy_portal_browser_rpa.schemas import (
    BrowserRPADecisionAction,
    BrowserRPAResumeRequest,
    BrowserRPAStageRequest,
    BrowserRPAThreadState,
    BrowserRPAWorkflowStatus,
    CustomsShipmentRecord,
    RPASandboxAuditReport,
    RPAVaultCredentialAlias,
)
from src.core.db.connection import get_engine, get_tenant_connection
from src.core.durable_execution import (
    DurableWorkflowRunner,
    SQLAlchemyCheckpointSaver,
)

RPA_THREAD_INDEX_DDL = """
CREATE TABLE IF NOT EXISTS browser_rpa_threads (
    thread_id        TEXT PRIMARY KEY,
    tenant_id        TEXT NOT NULL,
    declaration_id   TEXT NOT NULL,
    workflow_status  TEXT NOT NULL,
    state_json       TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL
)
"""


class BrowserRPAGraphState(TypedDict, total=False):
    thread_id: str
    tenant_id: str
    declaration_id: str
    po_number: str
    vendor_name: str
    port: str
    duty_formatted: str
    currency: str
    credential_alias: str
    target_portal_url: str | None
    portal_base_url: str
    submitted_by: str
    workflow_status: str
    existing_shipments: list[dict[str, Any]]
    post_submit_shipments: list[dict[str, Any]]
    declaration_verified_in_table: bool
    sandbox_audit: dict[str, Any]
    reviewed_by: str | None
    reviewer_role: str | None
    reviewer_notes: str | None
    audit_summary: str
    created_at: str
    updated_at: str
    visited_nodes: Annotated[list[str], operator.add]


class LegacyPortalBrowserRPAService:
    """Production LangGraph + Playwright Orchestrator for Agent #8."""

    def __init__(
        self,
        db_engine: Engine | None = None,
        checkpointer: SQLAlchemyCheckpointSaver | None = None,
        durable_runner: DurableWorkflowRunner | None = None,
        browser_driver: SandboxedLegacyBrowserDriver | None = None,
        max_concurrency: int = 4,
    ) -> None:
        self.db_engine = db_engine or get_engine()
        self.checkpointer = checkpointer or SQLAlchemyCheckpointSaver(engine=self.db_engine)
        self.durable_runner = durable_runner or DurableWorkflowRunner(engine=self.db_engine)
        self.browser_driver = browser_driver or SandboxedLegacyBrowserDriver()
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._ensure_index_table()
        self._compiled_graph = self._build_rpa_graph()

    def _ensure_index_table(self) -> None:
        with self.db_engine.begin() as conn:
            conn.execute(text(RPA_THREAD_INDEX_DDL))

    def _verify_po_in_tenant_erp(self, tenant_id: str, po_number: str) -> tuple[str, str]:
        """Ensure PO exists inside `tenant_id` partition and supplier is non-blacklisted."""
        with get_tenant_connection(tenant_id, engine=self.db_engine) as conn:
            row = conn.execute(
                text(
                    "SELECT po.po_number, po.currency, v.name_en, v.is_blacklisted "
                    "FROM purchase_orders AS po "
                    "JOIN vendors AS v ON po.vendor_id = v.vendor_id AND po.tenant_id = v.tenant_id "
                    "WHERE po.tenant_id = :ten AND po.po_number = :po"
                ),
                {"ten": tenant_id, "po": po_number},
            ).mappings().first()

        if row is None:
            raise PermissionError(
                f"ERP PO Verification Failed: '{po_number}' does not exist inside tenant '{tenant_id}'."
            )
        if bool(row["is_blacklisted"]):
            raise PermissionError(
                f"Compliance Block: Supplier '{row['name_en']}' on PO '{po_number}' is blacklisted."
            )
        return str(row["name_en"]), str(row["currency"])

    def _build_rpa_graph(self):
        async def stage_browser_form_node(state: BrowserRPAGraphState) -> dict[str, Any]:
            alias = RPAVaultCredentialAlias(state["credential_alias"])

            async def _stage_activity() -> dict[str, Any]:
                base_url, rows, audit = await self.browser_driver.stage_clearance_without_submitting(
                    thread_id=state["thread_id"],
                    credential_alias=alias,
                    declaration_id=state["declaration_id"],
                    po_number=state["po_number"],
                    port=state["port"],
                    duty_formatted=state["duty_formatted"],
                    target_portal_url=state.get("target_portal_url"),
                )
                return {
                    "portal_base_url": base_url,
                    "existing_shipments": [r.model_dump(mode="json") for r in rows],
                    "sandbox_audit": audit.model_dump(mode="json"),
                }

            step_out, _ = await self.durable_runner.run_durable_step(
                workflow_id=state["thread_id"],
                tenant_id=state["tenant_id"],
                step_key="rpa_step_1_stage_form_and_screenshot",
                input_payload={
                    "declaration_id": state["declaration_id"],
                    "po_number": state["po_number"],
                    "port": state["port"],
                },
                fn=_stage_activity,
            )

            summary = (
                f"Staged customs clearance '{state['declaration_id']}' for PO '{state['po_number']}' "
                f"({state['vendor_name']}) at '{state['port']}' (Duty: {state['duty_formatted']} {state['currency']}). "
                f"Captured pre-submit screenshot '{step_out['sandbox_audit']['pre_submit_screenshot_artifact']}' "
                "and PAUSED before clicking final HTML Submit."
            )
            return {
                "portal_base_url": str(step_out["portal_base_url"]),
                "existing_shipments": list(step_out["existing_shipments"]),
                "sandbox_audit": dict(step_out["sandbox_audit"]),
                "workflow_status": BrowserRPAWorkflowStatus.PAUSED_AWAITING_SUBMIT_HITL.value,
                "audit_summary": summary,
                "visited_nodes": ["stage_browser_form"],
            }

        def await_final_submit_hitl_node(state: BrowserRPAGraphState) -> dict[str, Any]:
            human_signal: dict[str, Any] = interrupt(
                {
                    "thread_id": state["thread_id"],
                    "tenant_id": state["tenant_id"],
                    "declaration_id": state["declaration_id"],
                    "po_number": state["po_number"],
                    "port": state["port"],
                    "duty_formatted": state["duty_formatted"],
                    "pre_submit_screenshot": state["sandbox_audit"].get("pre_submit_screenshot_artifact"),
                    "required_roles": ["MANAGER", "FINANCE_ADMIN", "CTO"],
                }
            )
            return {
                "reviewed_by": str(human_signal["reviewed_by"]),
                "reviewer_role": str(human_signal["reviewer_role"]),
                "reviewer_notes": str(human_signal["reviewer_notes"]),
                "workflow_status": str(human_signal["decision"]),
                "visited_nodes": ["await_final_submit_hitl"],
            }

        async def execute_or_abort_submit_node(state: BrowserRPAGraphState) -> dict[str, Any]:
            now_iso = datetime.now(timezone.utc).isoformat()
            decision = state.get("workflow_status")

            if decision != BrowserRPADecisionAction.APPROVE_FINAL_SUBMIT.value:
                return {
                    "workflow_status": BrowserRPAWorkflowStatus.ABORTED_BY_HUMAN.value,
                    "declaration_verified_in_table": False,
                    "updated_at": now_iso,
                    "audit_summary": (
                        f"[ABORTED_BY_HUMAN] Staged clearance '{state['declaration_id']}' cancelled by "
                        f"{state.get('reviewed_by')} ({state.get('reviewer_role')}): {state.get('reviewer_notes')}"
                    ),
                    "visited_nodes": ["execute_or_abort_submit"],
                }

            prior_audit = RPASandboxAuditReport.model_validate(state["sandbox_audit"])
            alias = RPAVaultCredentialAlias(state["credential_alias"])

            async def _submit_activity() -> dict[str, Any]:
                post_rows, verified, updated_audit = await self.browser_driver.execute_approved_final_submit(
                    thread_id=state["thread_id"],
                    credential_alias=alias,
                    declaration_id=state["declaration_id"],
                    po_number=state["po_number"],
                    port=state["port"],
                    duty_formatted=state["duty_formatted"],
                    prior_audit=prior_audit,
                )
                return {
                    "post_submit_shipments": [r.model_dump(mode="json") for r in post_rows],
                    "declaration_verified_in_table": verified,
                    "sandbox_audit": updated_audit.model_dump(mode="json"),
                }

            step_out, _ = await self.durable_runner.run_durable_step(
                workflow_id=state["thread_id"],
                tenant_id=state["tenant_id"],
                step_key="rpa_step_2_final_portal_submit",
                input_payload={"declaration_id": state["declaration_id"]},
                fn=_submit_activity,
            )

            return {
                "workflow_status": BrowserRPAWorkflowStatus.SUBMITTED_AND_VERIFIED.value,
                "post_submit_shipments": list(step_out["post_submit_shipments"]),
                "declaration_verified_in_table": bool(step_out["declaration_verified_in_table"]),
                "sandbox_audit": dict(step_out["sandbox_audit"]),
                "updated_at": now_iso,
                "audit_summary": (
                    f"[SUBMITTED_AND_VERIFIED] Approved by {state.get('reviewed_by')} ({state.get('reviewer_role')}). "
                    f"Clicked final HTML submit and verified '{state['declaration_id']}' live inside `#shipments-table`."
                ),
                "visited_nodes": ["execute_or_abort_submit"],
            }

        builder = StateGraph(BrowserRPAGraphState)
        builder.add_node("stage_browser_form", stage_browser_form_node)
        builder.add_node("await_final_submit_hitl", await_final_submit_hitl_node)
        builder.add_node("execute_or_abort_submit", execute_or_abort_submit_node)

        builder.add_edge(START, "stage_browser_form")
        builder.add_edge("stage_browser_form", "await_final_submit_hitl")
        builder.add_edge("await_final_submit_hitl", "execute_or_abort_submit")
        builder.add_edge("execute_or_abort_submit", END)

        return builder.compile(checkpointer=self.checkpointer)

    def _save_thread_index(self, thread: BrowserRPAThreadState) -> None:
        payload = thread.model_dump_json()
        with get_tenant_connection(thread.tenant_id, engine=self.db_engine) as conn:
            conn.execute(
                text("DELETE FROM browser_rpa_threads WHERE thread_id = :tid AND tenant_id = :ten"),
                {"tid": thread.thread_id, "ten": thread.tenant_id},
            )
            conn.execute(
                text(
                    "INSERT INTO browser_rpa_threads "
                    "(thread_id, tenant_id, declaration_id, workflow_status, state_json, created_at, updated_at) "
                    "VALUES (:tid, :ten, :dec, :st, :sjson, :cat, :uat)"
                ),
                {
                    "tid": thread.thread_id,
                    "ten": thread.tenant_id,
                    "dec": thread.declaration_id,
                    "st": thread.workflow_status.value,
                    "sjson": payload,
                    "cat": thread.created_at,
                    "uat": thread.updated_at,
                },
            )

    @staticmethod
    def _values_to_thread_model(
        values: dict[str, Any],
        checkpoint_id: str | None,
        processing_ms: float,
    ) -> BrowserRPAThreadState:
        dedup_nodes: list[str] = []
        for n in values.get("visited_nodes", []):
            if not dedup_nodes or dedup_nodes[-1] != n:
                dedup_nodes.append(n)

        return BrowserRPAThreadState(
            thread_id=str(values["thread_id"]),
            tenant_id=str(values["tenant_id"]),
            workflow_status=BrowserRPAWorkflowStatus(str(values["workflow_status"])),
            declaration_id=str(values["declaration_id"]),
            po_number=str(values["po_number"]),
            vendor_name=str(values.get("vendor_name") or ""),
            port=str(values["port"]),
            duty_formatted=str(values["duty_formatted"]),
            currency=str(values.get("currency") or "SAR"),
            portal_base_url=str(values.get("portal_base_url") or ""),
            existing_shipments_snapshot=[
                CustomsShipmentRecord.model_validate(r) for r in (values.get("existing_shipments") or [])
            ],
            post_submit_shipments_snapshot=[
                CustomsShipmentRecord.model_validate(r) for r in (values.get("post_submit_shipments") or [])
            ],
            declaration_verified_in_table=bool(values.get("declaration_verified_in_table") or False),
            submitted_by=str(values["submitted_by"]),
            reviewed_by=values.get("reviewed_by"),
            reviewer_role=values.get("reviewer_role"),
            reviewer_notes=values.get("reviewer_notes"),
            checkpoint_id=checkpoint_id,
            langgraph_nodes_visited=dedup_nodes,
            sandbox_audit=RPASandboxAuditReport.model_validate(values["sandbox_audit"]),
            audit_summary=str(values["audit_summary"]),
            created_at=str(values["created_at"]),
            updated_at=str(values["updated_at"]),
            processing_ms=processing_ms,
        )

    @fde_observe(name="agent_8.stage_customs_clearance", as_type="agent")
    async def stage_customs_clearance(self, request: BrowserRPAStageRequest) -> BrowserRPAThreadState:
        """Validate egress & ERP PO, fill Legacy Portal form via Playwright, and pause before final submit."""
        started = time.perf_counter()
        now_iso = datetime.now(timezone.utc).isoformat()
        thread_id = f"RPA-{uuid.uuid4().hex[:10].upper()}"
        duty_str = f"{request.duty_amount:,.2f}"

        # 1. Pre-flight Egress Firewall check BEFORE any browser process spawns
        if request.target_portal_url is not None:
            try:
                validate_portal_egress_url(request.target_portal_url)
            except BrowserSandboxSecurityViolation as exc:
                blocked_thread = BrowserRPAThreadState(
                    thread_id=thread_id,
                    tenant_id=request.tenant_id,
                    workflow_status=BrowserRPAWorkflowStatus.BLOCKED_EGRESS_FIREWALL,
                    declaration_id=request.declaration_id,
                    po_number=request.po_number,
                    port=request.port,
                    duty_formatted=duty_str,
                    portal_base_url=request.target_portal_url,
                    submitted_by=request.submitted_by,
                    sandbox_audit=RPASandboxAuditReport(
                        engine_used="egress_firewall_precheck",
                        ephemeral_context_isolated=True,
                        egress_whitelist_enforced=True,
                        blocked_requests_count=1,
                        blocked_urls=[request.target_portal_url],
                        zero_raw_credentials_in_state=True,
                        vault_alias_used=request.credential_alias.value,
                    ),
                    audit_summary=str(exc),
                    created_at=now_iso,
                    updated_at=now_iso,
                    processing_ms=round((time.perf_counter() - started) * 1000.0, 2),
                )
                await asyncio.to_thread(self._save_thread_index, blocked_thread)
                return blocked_thread

        # 2. Verify ERP PO belongs to caller's isolated tenant & vendor is clean
        vendor_name, currency = await asyncio.to_thread(
            self._verify_po_in_tenant_erp,
            request.tenant_id,
            request.po_number,
        )

        cfg: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "tenant_id": request.tenant_id,
            }
        }
        initial_state: BrowserRPAGraphState = {
            "thread_id": thread_id,
            "tenant_id": request.tenant_id,
            "declaration_id": request.declaration_id,
            "po_number": request.po_number,
            "vendor_name": vendor_name,
            "port": request.port,
            "duty_formatted": duty_str,
            "currency": currency,
            "credential_alias": request.credential_alias.value,
            "target_portal_url": request.target_portal_url,
            "submitted_by": request.submitted_by,
            "post_submit_shipments": [],
            "declaration_verified_in_table": False,
            "reviewed_by": None,
            "reviewer_role": None,
            "reviewer_notes": None,
            "created_at": now_iso,
            "updated_at": now_iso,
            "visited_nodes": [],
        }

        async with self._semaphore:
            await self._compiled_graph.ainvoke(initial_state, config=cfg)
            snapshot = await self._compiled_graph.aget_state(cfg)

        checkpoint_id = (snapshot.config.get("configurable") or {}).get("checkpoint_id")
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        thread_model = self._values_to_thread_model(
            values=dict(snapshot.values),
            checkpoint_id=str(checkpoint_id) if checkpoint_id else None,
            processing_ms=elapsed_ms,
        )
        await asyncio.to_thread(self._save_thread_index, thread_model)
        return thread_model

    def list_threads(self, tenant_id: str) -> list[BrowserRPAThreadState]:
        with get_tenant_connection(tenant_id, engine=self.db_engine) as conn:
            rows = conn.execute(
                text(
                    "SELECT state_json FROM browser_rpa_threads "
                    "WHERE tenant_id = :ten ORDER BY updated_at DESC"
                ),
                {"ten": tenant_id},
            ).fetchall()
        return [BrowserRPAThreadState.model_validate_json(r[0]) for r in rows]

    def get_thread(self, tenant_id: str, thread_id: str) -> BrowserRPAThreadState:
        with get_tenant_connection(tenant_id, engine=self.db_engine) as conn:
            row = conn.execute(
                text(
                    "SELECT state_json FROM browser_rpa_threads "
                    "WHERE tenant_id = :ten AND thread_id = :tid"
                ),
                {"ten": tenant_id, "tid": thread_id},
            ).first()
        if row is None:
            raise KeyError(f"Browser RPA thread '{thread_id}' not found inside tenant '{tenant_id}'.")
        return BrowserRPAThreadState.model_validate_json(row[0])

    @fde_observe(name="agent_8.decide_final_submit", as_type="agent")
    async def decide_final_submit(
        self,
        thread_id: str,
        request: BrowserRPAResumeRequest,
    ) -> BrowserRPAThreadState:
        """Verify reviewer RBAC in `employees_hr`, then resume LangGraph to click final HTML Submit."""
        started = time.perf_counter()
        with get_tenant_connection(request.tenant_id, engine=self.db_engine) as conn:
            emp = conn.execute(
                text(
                    "SELECT employee_id, full_name, role_level FROM employees_hr "
                    "WHERE tenant_id = :ten AND employee_id = :eid"
                ),
                {"ten": request.tenant_id, "eid": request.reviewer_employee_id},
            ).mappings().first()

        if emp is None:
            raise PermissionError(
                f"Reviewer '{request.reviewer_employee_id}' does not exist in tenant '{request.tenant_id}'."
            )
        role = str(emp["role_level"]).upper()
        if role not in {"MANAGER", "FINANCE_ADMIN", "CTO"}:
            raise PermissionError(
                f"RBAC Denied: Role '{role}' cannot authorize external customs portal submissions "
                "(requires MANAGER, FINANCE_ADMIN, or CTO)."
            )

        existing = await asyncio.to_thread(self.get_thread, request.tenant_id, thread_id)
        cfg: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "tenant_id": request.tenant_id,
            }
        }
        resume_signal = {
            "decision": request.decision.value,
            "reviewed_by": f"{emp['full_name']} ({emp['employee_id']})",
            "reviewer_role": role,
            "reviewer_notes": request.reviewer_notes,
        }

        async with self._semaphore:
            await self._compiled_graph.ainvoke(Command(resume=resume_signal), config=cfg)
            snapshot = await self._compiled_graph.aget_state(cfg)

        checkpoint_id = (snapshot.config.get("configurable") or {}).get("checkpoint_id") or existing.checkpoint_id
        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        updated = self._values_to_thread_model(
            values=dict(snapshot.values),
            checkpoint_id=str(checkpoint_id) if checkpoint_id else None,
            processing_ms=elapsed_ms,
        )
        await asyncio.to_thread(self._save_thread_index, updated)
        return updated


def create_agent8_app(service: LegacyPortalBrowserRPAService | None = None) -> FastAPI:
    """FastAPI Microservice Factory for Agent #8 (`Sandboxed Legacy Portal Browser RPA`)."""
    svc = service or LegacyPortalBrowserRPAService()
    app = FastAPI(
        title="FDE Agent #8 - Sandboxed Legacy Portal Playwright RPA Service",
        version="1.0.0",
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "agent": "agent_8_legacy_portal_browser_rpa",
            "egress_whitelist": ["127.0.0.1", "localhost", "legacy-customs.internal"],
            "pre_submit_hitl_enforced": True,
        }

    @app.post("/api/v1/rpa/customs/stage", response_model=BrowserRPAThreadState)
    async def stage_clearance_endpoint(payload: BrowserRPAStageRequest) -> BrowserRPAThreadState:
        try:
            return await svc.stage_customs_clearance(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    @app.get("/api/v1/rpa/customs/threads", response_model=list[BrowserRPAThreadState])
    async def list_rpa_threads_endpoint(
        tenant_id: str = Query(default="TENANT_KSA_01"),
    ) -> list[BrowserRPAThreadState]:
        return svc.list_threads(tenant_id)

    @app.post("/api/v1/rpa/customs/threads/{thread_id}/decide", response_model=BrowserRPAThreadState)
    async def decide_rpa_thread_endpoint(
        thread_id: str,
        payload: BrowserRPAResumeRequest,
    ) -> BrowserRPAThreadState:
        try:
            return await svc.decide_final_submit(thread_id, payload)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc

    return app


app = create_agent8_app()
