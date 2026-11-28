"""Release Verification Suite: Agent #15 Sovereign Air-Gapped Router & Project 2 Brand Portal."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from src.agents.safe_text_to_sql.schemas import (
    AnalystQueryRequest,
    SQLVerdictStatus,
)
from src.agents.safe_text_to_sql.service import (
    SafeTextToSQLAnalystService,
)
from src.agents.sovereign_local_router.schemas import (
    DataResidencyClassification,
    QuantizationFormat,
    SovereignDeploymentMode,
    SovereignRouteInferenceRequest,
    VRAMHardwareSizingRequest,
)
from src.agents.sovereign_local_router.service import (
    SovereignLocalRouterService,
    create_agent15_app,
)
from src.gateway.app import app as project2_portal_app
from src.core.db.seed_erp import seed_database


@pytest.fixture(scope="module", autouse=True)
def _setup_sandbox() -> None:
    seed_database(reset=True)


def test_agent15_vram_sizing_math_across_quantization_tiers() -> None:
    svc = SovereignLocalRouterService()

    r_7b_int4 = svc.calculate_vram_sizing(
        VRAMHardwareSizingRequest(
            model_params_billions=7.0,
            quantization=QuantizationFormat.INT4_AWQ,
            context_window_tokens=8192,
            concurrent_users=4,
        )
    )
    assert r_7b_int4.weights_vram_gb == 3.85
    assert r_7b_int4.fits_single_24gb_gpu is True
    assert "24 GB" in r_7b_int4.recommended_gpu_sku_en

    r_70b_fp16 = svc.calculate_vram_sizing(
        VRAMHardwareSizingRequest(
            model_params_billions=70.0,
            quantization=QuantizationFormat.FP16,
            context_window_tokens=8192,
            concurrent_users=4,
        )
    )
    assert r_70b_fp16.weights_vram_gb == 140.0
    assert r_70b_fp16.fits_single_24gb_gpu is False
    assert r_70b_fp16.total_required_vram_gb > 160.0


@pytest.mark.anyio
async def test_agent15_air_gapped_zero_egress_and_local_ollama_override() -> None:
    # 1. Offline deterministic sovereign fallback when local daemon is not running
    svc_offline = SovereignLocalRouterService()
    res_airgap = await svc_offline.route_sovereign_request(
        SovereignRouteInferenceRequest(
            tenant_id="TENANT_KSA_01",
            prompt="Summarize overdue invoices for National ID 1045892314",
            deployment_mode=SovereignDeploymentMode.AIR_GAPPED_STRICT,
            data_classification=DataResidencyClassification.REGULATED_CONFIDENTIAL_SOVEREIGN,
            language="ar",
        )
    )
    assert res_airgap.external_egress_blocked is True
    assert res_airgap.pii_redacted_count >= 1
    assert "1045892314" not in res_airgap.sanitized_prompt
    assert res_airgap.selected_runtime == "SOVEREIGN_ON_PREM_DETERMINISTIC"
    assert res_airgap.live_local_daemon_detected is False

    # 2. Live local Ollama mock override
    async def mock_ollama(**kwargs) -> str:
        return f"Local Qwen answered safely for {kwargs['model_tag']}"

    svc_local = SovereignLocalRouterService(local_llm_override=mock_ollama)
    res_local = await svc_local.route_sovereign_request(
        SovereignRouteInferenceRequest(
            tenant_id="TENANT_UAE_02",
            prompt="Audit UAE PO total locally",
            deployment_mode=SovereignDeploymentMode.AIR_GAPPED_STRICT,
        )
    )
    assert res_local.external_egress_blocked is True
    assert res_local.live_local_daemon_detected is True
    assert res_local.selected_runtime == "OLLAMA_LOCAL_LIVE"
    assert "qwen2.5:7b-instruct-q4_K_M" in res_local.grounded_response_en


def test_agent15_microservice_and_project2_bilingual_brand_portal() -> None:
    a15_client = TestClient(create_agent15_app())
    assert a15_client.get("/health").status_code == 200
    vram_resp = a15_client.post(
        "/api/v1/sovereign/vram-sizing",
        json={"model_params_billions": 14, "quantization": "FP8"},
    )
    assert vram_resp.status_code == 200
    assert vram_resp.json()["weights_vram_gb"] == 14.0

    p2_client = TestClient(project2_portal_app)

    # Arabic RTL + El Messiri + Brand Colors (served from split frontend/static/css)
    ar_page = p2_client.get("/")
    assert ar_page.status_code == 200
    assert 'lang="ar" dir="rtl"' in ar_page.text
    assert "./static/css/mostafazaid-ops.css" in ar_page.text

    css_resp = p2_client.get("/static/css/mostafazaid-ops.css")
    assert css_resp.status_code == 200
    assert "El Messiri" in css_resp.text
    assert "Comfortaa" in css_resp.text
    assert "#0b353d" in css_resp.text
    assert "#16697a" in css_resp.text
    assert "#eb881f" in css_resp.text
    assert "#f5f0e8" in css_resp.text

    # English LTR + Comfortaa
    en_page = p2_client.get("/en")
    assert en_page.status_code == 200
    assert 'lang="en" dir="ltr"' in en_page.text
    assert "Comfortaa" in en_page.text

    # Runtime & MCP Manifest & Sovereign Portal Endpoints
    rt = p2_client.get("/api/v1/runtime/status")
    assert rt.status_code == 200
    assert rt.json()["mcp_tool_count"] == 5

    manifest = p2_client.get("/api/v1/mcp/manifest")
    assert manifest.status_code == 200
    assert len(manifest.json()["tools"]) == 5

    sov = p2_client.post(
        "/api/v1/sovereign/route",
        json={"tenant_id": "TENANT_KSA_01", "prompt": "Check overdue exposure", "language": "en"},
    )
    assert sov.status_code == 200
    assert sov.json()["external_egress_blocked"] is True


@pytest.mark.anyio
async def test_agent7_resilient_fallback_under_deterministic_mode() -> None:
    svc = SafeTextToSQLAnalystService()
    resp = await svc.answer_analytical_question(
        AnalystQueryRequest(tenant_id="TENANT_KSA_01", question="Show overdue invoices")
    )
    assert resp.verdict_status == SQLVerdictStatus.EXECUTED_SAFE
    assert resp.llm_provider_used == "DETERMINISTIC_SQL_COMPILER"
    assert resp.llm_fallback_triggered is False
