"""Unified Project 2 Control Center (`portal_app.py`) — 100% Pure Arabic (`El Messiri`) + 100% Pure English (`Comfortaa`).

Consolidates **Project 2 (AI Business Operations & Multi-Agent ERP Platform)** into a live interactive
`FastAPI + Vue 3` executive laboratory matching `mostafazaid.com` brand identity (`#F5F0E8` architectural
grid, `#0B353D` hero, `#16697A` teal actions, `#EB881F` accent) covering all 6 Project 2 agents:
- `Agent #13`: Server-Driven Generative UI (`SSE` streaming dynamic `Vue 3` Approval & Table Cards)
- `Agent #7`: 4-Layer Zero-Trust Safe Text-to-SQL Analyst + Red-Team Firewall
- `Agent #8`: Sandboxed Playwright Legacy Customs Portal Browser RPA (with Pre-Submit Screenshot HITL)
- `Agent #10`: Custom FastMCP v4 Enterprise ERP & Krayin Laravel CRM Connector
- `Agent #12`: LangGraph Market & Competitor Intelligence Multi-Agent (Loop & USD FinOps Caps)
- `Agent #15`: Sovereign Air-Gapped Local AI Router (`Ollama / vLLM` + GPU VRAM Sizing Profiler)
"""

from __future__ import annotations

import os
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from src.agents.safe_text_to_sql.schemas import (
    AnalystQueryRequest,
    AnalystQueryResponse,
)
from src.agents.safe_text_to_sql.service import (
    SafeTextToSQLAnalystService,
)
from src.agents.legacy_portal_browser_rpa.schemas import (
    BrowserRPAResumeRequest,
    BrowserRPAStageRequest,
    BrowserRPAThreadState,
)
from src.agents.legacy_portal_browser_rpa.service import (
    LegacyPortalBrowserRPAService,
)
from src.agents.fastmcp_erp_connector.erp_crm_gateway import (
    EnterpriseERPCRMGateway,
)
from src.agents.fastmcp_erp_connector.mcp_server import (
    build_enterprise_fastmcp_server,
)
from src.agents.fastmcp_erp_connector.schemas import (
    PurchaseOrderDraftRequest,
    PurchaseOrderDraftResult,
    SKUInventoryCheckResult,
    VendorCreditEvaluationResult,
)
from src.agents.market_competitor_intel.schemas import (
    MarketIntelBriefRequest,
    MarketIntelBriefResponse,
)
from src.agents.market_competitor_intel.service import (
    MarketCompetitorIntelligenceService,
)
from src.agents.generative_ui_assistant.schemas import (
    AllowedGenUIComponent,
    GenUIActionCallbackRequest,
    GenUIActionCallbackResponse,
    GenUIExecutiveStreamRequest,
)
from src.agents.generative_ui_assistant.service import (
    GenerativeUIExecutiveAssistantService,
)
from src.agents.sovereign_local_router.schemas import (
    SovereignRouteInferenceRequest,
    SovereignRouteInferenceResponse,
    VRAMHardwareSizingReport,
    VRAMHardwareSizingRequest,
)
from src.agents.sovereign_local_router.service import (
    SovereignLocalRouterService,
)
from src.core.data_generator.generate_invoices_and_contracts import (
    ARTIFACTS_DIR,
    generate_all_artifacts,
)
from src.core.db.connection import DEFAULT_SQLITE_PATH, get_engine, init_schema
from src.core.db.seed_erp import seed_database
from src.core.llm_gateway import get_runtime_llm_status

RATE_LIMIT_PER_MIN = 90
_ip_hits: dict[str, deque[float]] = defaultdict(deque)


class MCPVendorCreditRequest(BaseModel):
    tenant_id: str = Field(default="TENANT_KSA_01", min_length=3, max_length=64)
    vendor_id: str = Field(default="VND-KSA-101", min_length=3, max_length=64)
    proposed_order_amount: float = Field(default=18000.0, ge=0.0)


class MCPSKUCheckRequest(BaseModel):
    tenant_id: str = Field(default="TENANT_KSA_01", min_length=3, max_length=64)
    sku_or_keyword: str = Field(default="SKU-NET-48P", min_length=1, max_length=120)
    required_qty: int = Field(default=2, ge=1, le=10000)


def _ensure_sandbox_ready() -> None:
    ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    eng = get_engine()
    if not DEFAULT_SQLITE_PATH.exists():
        seed_database(engine=eng, reset=True)
    else:
        init_schema(eng)
        with eng.begin() as conn:
            cnt = conn.execute(text("SELECT COUNT(*) FROM tenants")).scalar_one()
        if cnt == 0:
            seed_database(engine=eng, reset=True)
    if not (ARTIFACTS_DIR / "CONTRACT-2026-MSA-01_high_risk.pdf").exists():
        generate_all_artifacts(ARTIFACTS_DIR)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_sandbox_ready()
    yield


db_engine = get_engine()
erp_gateway = EnterpriseERPCRMGateway(engine=db_engine)
agent7_service = SafeTextToSQLAnalystService(db_engine=db_engine)
agent8_service = LegacyPortalBrowserRPAService(db_engine=db_engine)
agent10_mcp = build_enterprise_fastmcp_server(
    db_engine=db_engine,
    analyst_service=agent7_service,
    gateway=erp_gateway,
)
agent12_service = MarketCompetitorIntelligenceService(
    db_engine=db_engine,
    erp_gateway=erp_gateway,
)
agent13_service = GenerativeUIExecutiveAssistantService(
    db_engine=db_engine,
    sql_service=agent7_service,
    rpa_service=agent8_service,
    erp_gateway=erp_gateway,
    market_service=agent12_service,
)
agent15_service = SovereignLocalRouterService(db_engine=db_engine)

app = FastAPI(
    title="AI Business Operations & Multi-Agent ERP Platform (Project 2)",
    version="2.0.0",
    description="Live Interactive Operations Lab (Agents #7, #8, #10, #12, #13, #15) — Architected by Mostafa Zeid.",
    root_path=os.getenv("FDE_ROOT_PATH", ""),
    lifespan=lifespan,
)


@app.middleware("http")
async def public_demo_rate_limiter(request: Request, call_next):
    client_ip = request.headers.get("x-real-ip") or (request.client.host if request.client else "local")
    if client_ip != "testclient" and ("/api/v1/" in request.url.path or request.url.path.endswith("/api/v1")):
        now = time.monotonic()
        bucket = _ip_hits[client_ip]
        while bucket and now - bucket[0] > 60.0:
            bucket.popleft()
        if len(bucket) >= RATE_LIMIT_PER_MIN:
            return JSONResponse(status_code=429, content={"detail": "Rate limit exceeded. Please wait a moment."})
        bucket.append(now)
    return await call_next(request)


@app.get("/health")
async def health() -> dict[str, Any]:
    tools = await agent10_mcp.list_tools()
    local_live, local_kind, local_models = await agent15_service.probe_local_inference_daemon()
    return {
        "status": "ok",
        "platform": "src",
        "version": "2.0.0",
        "active_agents": ["agent_7", "agent_8", "agent_10", "agent_12", "agent_13", "agent_15"],
        "mcp_tools_registered": [t.name for t in tools],
        "genui_vue3_components": [c.value for c in AllowedGenUIComponent],
        "local_sovereign_daemon": {
            "live": local_live,
            "kind": local_kind,
            "models": local_models,
        },
        "llm_runtime": get_runtime_llm_status(),
    }


@app.get("/api/v1/runtime/status")
async def runtime_status() -> dict[str, Any]:
    tools = await agent10_mcp.list_tools()
    local_live, local_kind, local_models = await agent15_service.probe_local_inference_daemon()
    status = get_runtime_llm_status()
    status["local_sovereign_live"] = local_live
    status["local_sovereign_kind"] = local_kind
    status["local_models"] = local_models
    status["mcp_tool_count"] = len(tools)
    return status


@app.get("/rpa-screenshots/{filename}")
async def serve_rpa_screenshot(filename: str) -> FileResponse:
    safe_name = Path(filename).name
    folder = (ARTIFACTS_DIR / "rpa_screenshots").resolve()
    target = (folder / safe_name).resolve()
    if target.exists() and target.is_file() and target.parent == folder:
        return FileResponse(target, media_type="image/png")
    raise HTTPException(status_code=404, detail=f"Screenshot '{safe_name}' not found.")


@app.get("/api/v1/erp/kpis")
async def get_kpis(tenant_id: str = Query(default="TENANT_KSA_01")) -> dict[str, Any]:
    _ensure_sandbox_ready()
    try:
        return erp_gateway.get_tenant_kpi_snapshot(tenant_id)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/v1/analytics/sql-query", response_model=AnalystQueryResponse)
async def sql_query_endpoint(payload: AnalystQueryRequest) -> AnalystQueryResponse:
    _ensure_sandbox_ready()
    return await agent7_service.answer_analytical_question(payload)


@app.post("/api/v1/market-intel/brief", response_model=MarketIntelBriefResponse)
async def market_brief_endpoint(payload: MarketIntelBriefRequest) -> MarketIntelBriefResponse:
    _ensure_sandbox_ready()
    try:
        return await agent12_service.generate_market_intelligence_brief(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/v1/rpa/customs/stage", response_model=BrowserRPAThreadState)
async def rpa_stage_endpoint(payload: BrowserRPAStageRequest) -> BrowserRPAThreadState:
    _ensure_sandbox_ready()
    try:
        return await agent8_service.stage_customs_clearance(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/v1/rpa/customs/threads/{thread_id}/decide", response_model=BrowserRPAThreadState)
async def rpa_decide_endpoint(thread_id: str, payload: BrowserRPAResumeRequest) -> BrowserRPAThreadState:
    try:
        return await agent8_service.decide_final_submit(thread_id, payload)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.get("/api/v1/mcp/manifest")
async def mcp_manifest_endpoint() -> dict[str, Any]:
    _ensure_sandbox_ready()
    tools = await agent10_mcp.list_tools()
    templates = await agent10_mcp.list_resource_templates()
    return {
        "server_name": agent10_mcp.name,
        "tools": [{"name": t.name, "description": t.description} for t in tools],
        "resource_templates": [
            {"uri_template": str(getattr(rt, "uri_template", None) or getattr(rt, "uriTemplate", "")), "name": rt.name}
            for rt in templates
        ],
        "synced_krayin_orders_count": len(erp_gateway.synced_krayin_orders),
    }


@app.post("/api/v1/mcp/vendor-credit", response_model=VendorCreditEvaluationResult)
async def mcp_vendor_credit_endpoint(payload: MCPVendorCreditRequest) -> VendorCreditEvaluationResult:
    _ensure_sandbox_ready()
    try:
        return erp_gateway.evaluate_vendor_credit(
            tenant_id=payload.tenant_id,
            vendor_id=payload.vendor_id,
            proposed_order_amount=payload.proposed_order_amount,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/v1/mcp/sku-check", response_model=SKUInventoryCheckResult)
async def mcp_sku_check_endpoint(payload: MCPSKUCheckRequest) -> SKUInventoryCheckResult:
    _ensure_sandbox_ready()
    try:
        return erp_gateway.check_sku_inventory(
            tenant_id=payload.tenant_id,
            sku_or_keyword=payload.sku_or_keyword,
            required_qty=payload.required_qty,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


@app.post("/api/v1/mcp/orders/draft", response_model=PurchaseOrderDraftResult)
async def mcp_order_draft_endpoint(payload: PurchaseOrderDraftRequest) -> PurchaseOrderDraftResult:
    _ensure_sandbox_ready()
    try:
        return erp_gateway.create_krayin_purchase_order(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/genui/stream")
async def genui_stream_endpoint(payload: GenUIExecutiveStreamRequest) -> StreamingResponse:
    _ensure_sandbox_ready()
    return StreamingResponse(
        agent13_service.stream_executive_response(payload),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@app.post("/api/v1/genui/actions/callback", response_model=GenUIActionCallbackResponse)
async def genui_callback_endpoint(payload: GenUIActionCallbackRequest) -> GenUIActionCallbackResponse:
    try:
        return await agent13_service.handle_ui_action_callback(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/v1/sovereign/vram-sizing", response_model=VRAMHardwareSizingReport)
async def sovereign_vram_sizing_endpoint(payload: VRAMHardwareSizingRequest) -> VRAMHardwareSizingReport:
    return agent15_service.calculate_vram_sizing(payload)


@app.post("/api/v1/sovereign/route", response_model=SovereignRouteInferenceResponse)
async def sovereign_route_endpoint(payload: SovereignRouteInferenceRequest) -> SovereignRouteInferenceResponse:
    _ensure_sandbox_ready()
    try:
        return await agent15_service.route_sovereign_request(payload)
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc


_REPO_ROOT = Path(__file__).resolve().parents[2]
from fastapi.staticfiles import StaticFiles
app.mount("/static", StaticFiles(directory=str(_REPO_ROOT / "frontend" / "static")), name="static")
VUE3_GENUI_PORTAL_HTML = (_REPO_ROOT / "frontend" / "templates" / "index.html").read_text(encoding="utf-8")



def _render_ops_portal(request: Request, initial_lang: str) -> HTMLResponse:
    lang_code = "en" if initial_lang.lower() == "en" else "ar"
    dir_code = "ltr" if lang_code == "en" else "rtl"
    title_str = (
        "AI Business Operations & Multi-Agent ERP Lab | Mostafa Zaid"
        if lang_code == "en"
        else "منصة عمليات الأعمال والوكلاء المتعددين | مصطفى زيد"
    )
    root_path = str(request.scope.get("root_path") or "").rstrip("/")
    html = (
        VUE3_GENUI_PORTAL_HTML
        .replace("__INITIAL_LANG__", lang_code)
        .replace("__INITIAL_DIR__", dir_code)
        .replace("__INITIAL_TITLE__", title_str)
        .replace("__ROOT_PATH__", root_path)
    )
    return HTMLResponse(html)


@app.get("/", response_class=HTMLResponse)
async def serve_vue3_genui_portal(request: Request, lang: str = Query(default="ar")) -> HTMLResponse:
    return _render_ops_portal(request, lang)


@app.get("/en", response_class=HTMLResponse)
async def serve_vue3_genui_portal_en(request: Request, lang: str = Query(default="en")) -> HTMLResponse:
    return _render_ops_portal(request, lang)
