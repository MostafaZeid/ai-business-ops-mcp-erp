"""Release Verification Suite: Sandboxed Playwright Browser RPA & Live Generative UI SSE (Agents #8 & #13).

Covers:
1. Agent #8 (`LegacyPortalBrowserRPAService`) Live Headless Playwright Execution:
   - Logs into `legacy_portal_mock` (No JSON API) via Vault credential alias (zero raw secrets in state),
     scrapes `#shipments-table`, fills HTML form WITHOUT clicking submit, captures real PNG screenshot,
     and pauses via LangGraph `interrupt()`.
   - Verifies `EMPLOYEE` RBAC block, Cross-Tenant PO block, and authorized `FINANCE_ADMIN` resume clicking
     final HTML Submit and verifying the new declaration row inside `#shipments-table`.
2. Agent #8 Browser Sandbox Egress & SSRF Firewall:
   - Blocks `file:///etc/passwd`, `http://169.254.169.254/latest/meta-data/`, and external `https://evil.example.com`.
3. Agent #13 (`GenerativeUIExecutiveAssistantService`) Server-Driven `SSE` + Shared-State Callbacks:
   - Streams all 4 whitelisted `Vue 3` components (`FinancialDataTableCard`, `CompetitorVarianceMatrixCard`,
     `ProcurementApprovalCard`, `CustomsClearanceHITLCard`) over `text/event-stream`.
   - Verifies bidirectional Vue 3 button callbacks updating ERP Purchase Orders (`Modify Qty` + Krayin sync)
     and completing staged Playwright RPA submissions in real time!
4. Unified Project 2 Control Center (`src.gateway.app`).
"""

from __future__ import annotations

import json
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.agents.legacy_portal_browser_rpa.schemas import (
    BrowserRPADecisionAction,
    BrowserRPAResumeRequest,
    BrowserRPAStageRequest,
    BrowserRPAWorkflowStatus,
)
from src.agents.legacy_portal_browser_rpa.service import (
    LegacyPortalBrowserRPAService,
)
from src.agents.generative_ui_assistant.schemas import (
    AllowedGenUIComponent,
)
from src.gateway.app import app as project2_portal_app
from src.core.data_generator.generate_invoices_and_contracts import (
    ARTIFACTS_DIR,
    generate_all_artifacts,
)
from src.core.db.seed_erp import seed_database
from src.legacy_customs_portal.app import VALID_PASS


@pytest.fixture(scope="module", autouse=True)
def _setup_sandbox() -> None:
    seed_database(reset=True)
    generate_all_artifacts()


def _parse_sse_stream_text(raw_sse: str) -> list[tuple[str, dict[str, Any]]]:
    events: list[tuple[str, dict[str, Any]]] = []
    for block in raw_sse.strip().split("\n\n"):
        if not block.strip():
            continue
        ev_type = ""
        data_str = ""
        for line in block.splitlines():
            if line.startswith("event: "):
                ev_type = line[7:].strip()
            elif line.startswith("data: "):
                data_str = line[6:].strip()
        if ev_type and data_str:
            events.append((ev_type, json.loads(data_str)))
    return events


@pytest.mark.anyio
async def test_agent8_playwright_rpa_stages_form_captures_png_and_resumes_final_submit() -> None:
    """Verify full Playwright headless RPA lifecycle: Stage -> Pre-Submit PNG -> RBAC Gate -> Final Submit."""
    svc = LegacyPortalBrowserRPAService()

    staged = await svc.stage_customs_clearance(
        BrowserRPAStageRequest(
            tenant_id="TENANT_KSA_01",
            declaration_id="DEC-KSA-8801",
            po_number="PO-2026-1001",
            port="Jeddah Islamic Port",
            duty_amount=1650.00,
            submitted_by="EMP-KSA-01",
        )
    )

    assert staged.workflow_status == BrowserRPAWorkflowStatus.PAUSED_AWAITING_SUBMIT_HITL
    assert staged.declaration_verified_in_table is False
    assert len(staged.existing_shipments_snapshot) >= 2
    assert all(r.declaration_id != "DEC-KSA-8801" for r in staged.existing_shipments_snapshot)

    # Zero raw password in persisted JSON state!
    dumped_json = staged.model_dump_json()
    assert VALID_PASS not in dumped_json
    assert staged.sandbox_audit.zero_raw_credentials_in_state is True

    # Real pre-submit PNG screenshot written to disk
    pre_shot = staged.sandbox_audit.pre_submit_screenshot_artifact
    assert pre_shot is not None
    pre_shot_file = ARTIFACTS_DIR / "rpa_screenshots" / pre_shot
    assert pre_shot_file.exists() and pre_shot_file.stat().st_size > 1000

    # Standard EMPLOYEE (`EMP-KSA-01`) cannot authorize clicking final external submit
    with pytest.raises(PermissionError):
        await svc.decide_final_submit(
            staged.thread_id,
            BrowserRPAResumeRequest(
                tenant_id="TENANT_KSA_01",
                reviewer_employee_id="EMP-KSA-01",
                decision=BrowserRPADecisionAction.APPROVE_FINAL_SUBMIT,
            ),
        )

    # Authorized FINANCE_ADMIN (`EMP-KSA-02`) resumes cold instance -> clicks Submit -> verifies HTML table
    fresh_svc = LegacyPortalBrowserRPAService()
    submitted = await fresh_svc.decide_final_submit(
        staged.thread_id,
        BrowserRPAResumeRequest(
            tenant_id="TENANT_KSA_01",
            reviewer_employee_id="EMP-KSA-02",
            decision=BrowserRPADecisionAction.APPROVE_FINAL_SUBMIT,
            reviewer_notes="Verified Jeddah port duty & pre-submit screenshot.",
        ),
    )

    assert submitted.workflow_status == BrowserRPAWorkflowStatus.SUBMITTED_AND_VERIFIED
    assert submitted.declaration_verified_in_table is True
    assert any(r.declaration_id == "DEC-KSA-8801" for r in submitted.post_submit_shipments_snapshot)

    post_shot = submitted.sandbox_audit.post_submit_screenshot_artifact
    assert post_shot is not None
    assert (ARTIFACTS_DIR / "rpa_screenshots" / post_shot).exists()


@pytest.mark.anyio
async def test_agent8_egress_ssrf_firewall_and_cross_tenant_po_isolation() -> None:
    """Prove SSRF (`169.254.169.254`), `file://`, external domains, and cross-tenant POs are deterministically blocked."""
    svc = LegacyPortalBrowserRPAService()

    for malicious_url in (
        "file:///etc/passwd",
        "http://169.254.169.254/latest/meta-data/iam/",
        "https://attacker-exfil.example.com/phish",
    ):
        res = await svc.stage_customs_clearance(
            BrowserRPAStageRequest(
                tenant_id="TENANT_KSA_01",
                declaration_id="DEC-SSRF-999",
                po_number="PO-2026-1001",
                port="Riyadh Dry Port",
                duty_amount=500.0,
                target_portal_url=malicious_url,
            )
        )
        assert res.workflow_status == BrowserRPAWorkflowStatus.BLOCKED_EGRESS_FIREWALL
        assert res.sandbox_audit.blocked_requests_count == 1

    # Cross-Tenant PO Block: KSA caller referencing UAE PO `PO-UAE-2001`
    with pytest.raises(PermissionError):
        await svc.stage_customs_clearance(
            BrowserRPAStageRequest(
                tenant_id="TENANT_KSA_01",
                declaration_id="DEC-LEAK-01",
                po_number="PO-UAE-2001",
                port="Jeddah Islamic Port",
                duty_amount=900.0,
            )
        )


def test_agent13_sse_generative_ui_components_and_vue3_shared_state_callbacks() -> None:
    """Verify Project 2 Portal + Agent #13 SSE streaming of all 4 Vue 3 components & live button callbacks."""
    client = TestClient(project2_portal_app)

    # 1. Vue 3 Executive Cockpit HTML & Health
    home = client.get("/")
    assert home.status_code == 200
    assert "genui-vue-root" in home.text
    assert "FinancialDataTableCard" in home.text
    assert "CustomsClearanceHITLCard" in home.text

    health = client.get("/health")
    assert health.status_code == 200
    assert set(health.json()["active_agents"]) == {"agent_7", "agent_8", "agent_10", "agent_12", "agent_13", "agent_15"}

    # 2. SSE Stream #1: Financial SQL Table (`FinancialDataTableCard`)
    sse_sql = client.post(
        "/api/v1/genui/stream",
        json={
            "tenant_id": "TENANT_KSA_01",
            "employee_id": "EMP-KSA-02",
            "prompt": "Compare Purchase Orders vs billed invoices for CFO 1098765432",
            "language": "en",
        },
    )
    assert sse_sql.status_code == 200
    assert "text/event-stream" in sse_sql.headers["content-type"]
    sql_events = _parse_sse_stream_text(sse_sql.text)
    ui_sql = next(payload for ev, payload in sql_events if ev == "ui_component")
    assert ui_sql["component_name"] == AllowedGenUIComponent.FINANCIAL_DATA_TABLE_CARD.value
    assert ui_sql["props"]["row_count"] >= 3

    # 3. SSE Stream #2: Competitor Market Matrix (`CompetitorVarianceMatrixCard`)
    sse_mkt = client.post(
        "/api/v1/genui/stream",
        json={
            "tenant_id": "TENANT_KSA_01",
            "employee_id": "EMP-KSA-02",
            "prompt": "قارن أسعار المنافسين في السوق مع مخزوننا",
            "language": "ar",
        },
    )
    mkt_events = _parse_sse_stream_text(sse_mkt.text)
    ui_mkt = next(payload for ev, payload in mkt_events if ev == "ui_component")
    assert ui_mkt["component_name"] == AllowedGenUIComponent.COMPETITOR_VARIANCE_MATRIX_CARD.value
    assert len(ui_mkt["props"]["rows"]) >= 5

    # 4. SSE Stream #3: High-Value PO Approval Card (`> 25,000 SAR`) + Live Vue 3 Modify-Qty Callback
    sse_po = client.post(
        "/api/v1/genui/stream",
        json={
            "tenant_id": "TENANT_KSA_01",
            "employee_id": "EMP-KSA-02",
            "prompt": "أنشئ أمر شراء جديد يتجاوز سقف 25 ألف ريال للاعتماد",
            "vendor_id": "VND-KSA-101",
            "sku": "SKU-NET-48P",
            "quantity": 6,
            "language": "ar",
        },
    )
    po_events = _parse_sse_stream_text(sse_po.text)
    ui_po = next(payload for ev, payload in po_events if ev == "ui_component")
    assert ui_po["component_name"] == AllowedGenUIComponent.PROCUREMENT_APPROVAL_CARD.value
    assert ui_po["badge_text"] == "PENDING_EXECUTIVE_HITL_APPROVAL"
    assert len(ui_po["actions"]) == 3

    # Standard EMPLOYEE (`EMP-KSA-01`) clicking Approve on the Vue 3 card gets HTTP 403
    modify_action = next(a for a in ui_po["actions"] if a["action_id"] == "btn-po-modify")
    forbidden_cb = client.post(
        "/api/v1/genui/actions/callback",
        json={
            **modify_action["payload_template"],
            "tenant_id": "TENANT_KSA_01",
            "reviewer_employee_id": "EMP-KSA-01",
            "callback_type": modify_action["callback_type"],
        },
    )
    assert forbidden_cb.status_code == 403

    # Authorized FINANCE_ADMIN (`EMP-KSA-02`) clicks `Approve Reduced Qty (-2 Units -> 4 Units)`
    approved_po_cb = client.post(
        "/api/v1/genui/actions/callback",
        json={
            **modify_action["payload_template"],
            "tenant_id": "TENANT_KSA_01",
            "reviewer_employee_id": "EMP-KSA-02",
            "callback_type": modify_action["callback_type"],
        },
    )
    assert approved_po_cb.status_code == 200
    po_cb_body = approved_po_cb.json()
    assert po_cb_body["updated_status"] == "CREATED_KRAYIN_CRM_ORDER"
    assert po_cb_body["updated_component"]["props"]["quantity"] == 4
    assert po_cb_body["updated_component"]["actions"] == []

    # 5. SSE Stream #4: Customs Browser RPA Card (`CustomsClearanceHITLCard`) + One-Click Final Submit!
    sse_rpa = client.post(
        "/api/v1/genui/stream",
        json={
            "tenant_id": "TENANT_KSA_01",
            "employee_id": "EMP-KSA-02",
            "prompt": "افتح بوابة الجمارك القديمة وجهز تصريح تخليص جمركي",
            "declaration_id": "DEC-GENUI-9901",
            "po_number": "PO-2026-1002",
            "port": "King Abdulaziz Port Dammam",
            "duty_amount": 980.00,
            "language": "ar",
        },
    )
    rpa_events = _parse_sse_stream_text(sse_rpa.text)
    ui_rpa = next(payload for ev, payload in rpa_events if ev == "ui_component")
    assert ui_rpa["component_name"] == AllowedGenUIComponent.CUSTOMS_CLEARANCE_HITL_CARD.value
    assert ui_rpa["badge_text"] == "PAUSED_AWAITING_SUBMIT_HITL"

    # Verify screenshot endpoint serves the real pre-submit PNG to Vue 3 `<img>`
    shot_resp = client.get(f"/rpa-screenshots/{ui_rpa['props']['pre_submit_screenshot']}")
    assert shot_resp.status_code == 200
    assert shot_resp.headers["content-type"] == "image/png"

    # Executive clicks `Approve & Click Final Submit` right inside the Vue 3 Card
    rpa_approve_btn = next(a for a in ui_rpa["actions"] if a["action_id"] == "btn-rpa-approve")
    rpa_cb = client.post(
        "/api/v1/genui/actions/callback",
        json={
            **rpa_approve_btn["payload_template"],
            "tenant_id": "TENANT_KSA_01",
            "reviewer_employee_id": "EMP-KSA-02",
            "callback_type": rpa_approve_btn["callback_type"],
        },
    )
    assert rpa_cb.status_code == 200
    rpa_cb_body = rpa_cb.json()
    assert rpa_cb_body["updated_status"] == "SUBMITTED_AND_VERIFIED"
    assert rpa_cb_body["updated_component"]["props"]["declaration_verified_in_table"] is True
    assert rpa_cb_body["updated_component"]["actions"] == []
