# Architecture & FastMCP Topology — AI Business Operations & Multi-Agent ERP

## 1. System Context (C4 Level 1 — Multi-Agent ERP & Krayin CRM Sidecar)

```mermaid
flowchart LR
    CRM["Krayin Laravel CRM<br/>(KrayinMcpBridgeServiceProvider)"] -->|"REST / FastMCP v4"| A10["FastMCP ERP & Krayin Bridge: FastMCP ERP Connector<br/>(5 Tools, 2 Resources, Idempotency)"]
    UI["Vue 3 Generative UI Cockpit<br/>(frontend/static/js/ops-controller.js)"] <-->|"FastAPI SSE + Action Callbacks"| A13["Vue 3 SSE Cockpit: Server-Driven GenUI"]
    A13 --> A7["Safe Text-to-SQL Analyst: 4-Layer Safe Text-to-SQL<br/>(Read-Only + sqlglot AST + RLS + Timeout)"]
    A13 --> A8["Playwright Portal RPA: Sandboxed Playwright RPA<br/>(Vault Secrets + SSRF Guard + Pre-Submit PNG)"]
    A13 --> A10
    A13 --> A12["Market Intelligence Graph: LangGraph Market Intel<br/>(Supervisor -> Researcher -> Analyst)"]
    UI --> A15["Sovereign Local Router: Sovereign On-Prem Router<br/>(Air-Gapped Ollama/vLLM + VRAM Profiler)"]
    A7 & A10 & A12 & A15 --> DB[("PostgreSQL 16 RLS / SQLite ERP")]
    A8 --> LEG["Legacy Customs Portal<br/>(src/legacy_customs_portal)"]
```

## 2. Server-Driven Generative UI (`SSE`) & Shared-State Approval Sequence

```mermaid
sequenceDiagram
    participant CFO as Executive (Vue 3 Cockpit)
    participant A13 as Vue 3 SSE Cockpit (FastAPI SSE)
    participant A8 as Playwright Portal RPA (Playwright + LangGraph)
    participant LEG as Legacy Customs Portal

    CFO->>A13: POST /api/v1/genui/stream ("Stage Jeddah customs clearance")
    A13-->>CFO: event: agent_status (ROUTING)
    A13->>A8: stage_customs_clearance()
    A8->>LEG: Login via Vault Alias + Fill HTML Form (STOP before Submit)
    A8-->>A13: PAUSED_AWAITING_SUBMIT_HITL + Pre-Submit PNG
    A13-->>CFO: event: ui_component (CustomsClearanceHITLCard + PNG + Approve/Abort)
    CFO->>A13: POST /api/v1/genui/actions/callback (FINANCE_ADMIN Approve)
    A13->>A8: Command(resume=APPROVE_FINAL_SUBMIT)
    A8->>LEG: Click Final Submit + Verify #shipments-table DOM
    A13-->>CFO: Updated Card (SUBMITTED_AND_VERIFIED + Post-Submit PNG)
```
