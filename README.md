# AI Business Operations & Multi-Agent ERP Platform

[![CI & SQL Red-Team Gate](https://github.com/MostafaZeid/ai-business-ops-mcp-erp/actions/workflows/ci-security-redteam.yml/badge.svg)](https://github.com/MostafaZeid/ai-business-ops-mcp-erp/actions/workflows/ci-security-redteam.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-16697a?logo=python&logoColor=white)
![FastMCP v4](https://img.shields.io/badge/FastMCP-v4-0b353d)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)

Live sandbox: [English](https://mostafazaid.com/ops-ai/en) | [Arabic](https://mostafazaid.com/ops-ai/)  
Full portfolio lab: [mostafazaid.com/lab/?lang=en](https://mostafazaid.com/lab/?lang=en)

A multi-tenant Python sidecar for Krayin Laravel CRM and legacy enterprise portals. It combines a 4-layer read-only Text-to-SQL analyst, a FastMCP v4 ERP tool bridge, headless Playwright RPA with human approval checkpoints, bounded LangGraph multi-agent market research, a server-driven Vue 3 SSE cockpit, and an air-gapped local routing profile.

> **Project status:** open-source reference implementation built with synthetic data to demonstrate architecture and engineering practices. It is a personal portfolio project, not a deployed client system.

## Why a Python Sidecar

Enterprise operations teams often rely on a mix of Laravel CRMs, SQL databases, and legacy HTML portals that lack modern APIs. Isolating MCP tool servers, browser automation, and LLM orchestration in a Python sidecar lets you attach these capabilities to Krayin CRM via a lightweight Laravel service provider without risking the host application's stability or database permissions.

## Service Modules

| Module | Responsibilities | Live Sandbox (EN) | Live Sandbox (AR) |
| :--- | :--- | :---: | :---: |
| **Vue 3 SSE Cockpit** | Server-driven UI streaming 4 whitelisted Vue 3 card components over `text/event-stream` with bidirectional RBAC action callbacks | [Open](https://mostafazaid.com/ops-ai/en?tab=m13) | [Open](https://mostafazaid.com/ops-ai/?tab=m13) |
| **Safe Text-to-SQL Analyst** | Read-only DB authorizer, `sqlglot` AST table/column whitelist, mandatory `tenant_id` injection, and query timeout (`12/12` adversarial payloads blocked) | [Open](https://mostafazaid.com/ops-ai/en?tab=m7) | [Open](https://mostafazaid.com/ops-ai/?tab=m7) |
| **Playwright Portal RPA** | Headless Chromium automation for legacy HTML portals with vault-only credentials, SSRF host allowlist, pre-submit PNG capture, and HITL confirmation | [Open](https://mostafazaid.com/ops-ai/en?tab=m8) | [Open](https://mostafazaid.com/ops-ai/?tab=m8) |
| **FastMCP ERP & Krayin Bridge** | 5 audited MCP tools and 2 resources enforcing vendor blacklists, live stock checks, idempotency keys, and `> 25,000` HITL escalation | [Open](https://mostafazaid.com/ops-ai/en?tab=m10) | [Open](https://mostafazaid.com/ops-ai/?tab=m10) |
| **Market Intelligence Graph** | Bounded `Supervisor -> Researcher -> Analyst -> Synthesizer` LangGraph workflow with hard loop ceilings and USD budget circuit breakers | [Open](https://mostafazaid.com/ops-ai/en?tab=m12) | [Open](https://mostafazaid.com/ops-ai/?tab=m12) |
| **Sovereign Local Router** | Zero-egress routing for regulated prompts over local Ollama/vLLM plus a deterministic GPU VRAM sizing calculator | [Open](https://mostafazaid.com/ops-ai/en?tab=m15) | [Open](https://mostafazaid.com/ops-ai/?tab=m15) |

## Architecture

```mermaid
flowchart LR
    CRM["Krayin Laravel CRM<br/>(KrayinMcpBridgeServiceProvider.php)"] -->|"REST / FastMCP v4"| MCP["FastMCP ERP & Krayin Bridge<br/>(5 Tools, 2 Resources, Idempotency)"]
    UI["Vue 3 SSE Cockpit<br/>(frontend/static/js/ops-controller.js)"] <-->|"FastAPI SSE + Callbacks"| GEN["Server-Driven GenUI Stream"]
    GEN --> SQL["Safe Text-to-SQL Analyst"]
    GEN --> RPA["Playwright Portal RPA"]
    GEN --> MCP
    GEN --> MKT["Market Intelligence Graph"]
    UI --> SOV["Sovereign Local Router"]
    SQL & MCP & MKT & SOV --> DB[("PostgreSQL 16 RLS / SQLite ERP")]
    RPA --> LEG["Legacy Customs HTML Portal<br/>(src/legacy_customs_portal)"]
```

## Benchmarks & Security Suite

| Control | Test Coverage | Measured Result | Reference |
| :--- | :--- | :---: | :--- |
| SQL Injection & Schema Snooping | 12 adversarial payloads (`DROP`, `UNION`, `employees_hr`, `1=1`, `pg_sleep`, cross-tenant `OR`) | `12 / 12` blocked | [docs/02-zero-trust-sql-redteam-report.md](docs/02-zero-trust-sql-redteam-report.md) |
| Browser RPA SSRF & Secret Isolation | `file:///etc/passwd`, `169.254.169.254`, external domains, raw password leakage | `100%` blocked, `0` secrets exposed | [docs/04-browser-sandbox-and-genui-sse.md](docs/04-browser-sandbox-and-genui-sse.md) |
| Multi-Agent Loop & Budget Guard | Forced refinement loop + micro-budget USD cap | `HALTED_MAX_LOOPS`, `$0` overrun | [docs/03-langgraph-durable-multi-agent.md](docs/03-langgraph-durable-multi-agent.md) |
| FastMCP Idempotency & Compliance | Duplicate PO retry, blacklisted supplier (`VND-KSA-999`), `EMPLOYEE` RBAC | Single stock deduction, `100%` gated | [tests/test_sql_ast_firewall_and_fastmcp.py](tests/test_sql_ast_firewall_and_fastmcp.py) |
| Sovereign On-Prem VRAM Sizing | Weights + GQA KV-cache + CUDA overhead (`7B INT4` to `70B FP16`) | `7.27 GB` to `175.12 GB` | [docs/05-sovereign-on-prem-sizing-guide.md](docs/05-sovereign-on-prem-sizing-guide.md) |

## Repository Layout

```text
ai-business-ops-mcp-erp/
├── .github/workflows/ci-security-redteam.yml  # Ubuntu CI with Playwright Chromium + pytest
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── sovereign-airgapped.compose.yml        # internal: true zero-egress network profile
├── frontend/                                  # Decoupled Vue 3 template + static CSS/JS
├── src/
│   ├── core/                                  # DB/RLS, financial contracts, LLM gateway, telemetry
│   ├── legacy_customs_portal/                 # Self-contained HTML portal for Playwright RPA tests
│   ├── agents/                                # 6 modular service packages
│   └── gateway/app.py                         # FastAPI + SSE gateway
├── integrations/krayin_laravel_crm_adapter/   # Laravel ServiceProvider + repo integration notes
├── docs/                                      # Architecture, SQL Red-Team, LangGraph, RPA & VRAM docs
└── tests/                                     # 14 Red-Team, MCP, RPA, SSE & Sovereign tests
```

## Local Development

All SQL firewall checks, FastMCP tools, headless Chromium RPA sessions, LangGraph circuit breakers, and VRAM calculations run locally without paid API keys. Setting `GEMINI_API_KEY`, `OPENAI_API_KEY`, or `OLLAMA_BASE_URL` in `.env` enables live model inference.

```bash
git clone https://github.com/MostafaZeid/ai-business-ops-mcp-erp.git
cd ai-business-ops-mcp-erp

python -m venv .venv
# Linux/macOS: source .venv/bin/activate | Windows: .venv\Scripts\activate
pip install -e .
python -m playwright install --with-deps chromium

PYTHONPATH=. pytest -v
PYTHONPATH=. uvicorn src.gateway.app:app --host 127.0.0.1 --port 8012
```

Or run the air-gapped Docker Compose profile (no outbound internet):

```bash
docker compose -f docker/sovereign-airgapped.compose.yml up --build
```

## Design Tradeoffs & Limitations

- **SQLite Authorizer vs. PostgreSQL RLS:** Local tests use SQLite's `set_authorizer` callback plus `sqlglot` AST rewriting to enforce read-only access and `tenant_id` predicates. In production, pair the AST firewall with a dedicated PostgreSQL read-only role and native `FORCE ROW LEVEL SECURITY` policies.
- **Headless Chromium Resource Footprint:** Running Playwright Chromium inside the same container as FastAPI is convenient for single-node deployments and CI, but high-concurrency RPA workloads should offload browser workers to isolated MicroVMs or ephemeral containers with strict memory and egress limits.
- **SSE Buffering Behind Reverse Proxies:** The Vue 3 cockpit relies on `text/event-stream`. When deploying behind Nginx or a load balancer, `proxy_buffering off` must be enabled on the `/ops-ai/` location block or streamed UI cards will stall until the response closes.

## Documentation & Integrations

- [01 - Architecture & FastMCP Topology](docs/01-architecture-and-mcp-topology.md)
- [02 - Zero-Trust SQL Red-Team Report](docs/02-zero-trust-sql-redteam-report.md)
- [03 - LangGraph Durable Execution & Multi-Agent FinOps](docs/03-langgraph-durable-multi-agent.md)
- [04 - Browser RPA Sandbox Threat Model & GenUI SSE Contract](docs/04-browser-sandbox-and-genui-sse.md)
- [05 - Sovereign On-Premises GPU VRAM Sizing Guide](docs/05-sovereign-on-prem-sizing-guide.md)
- [Krayin Laravel CRM Adapter](integrations/krayin_laravel_crm_adapter/KrayinMcpBridgeServiceProvider.php)

## License

MIT License. See [LICENSE](LICENSE) for details.
