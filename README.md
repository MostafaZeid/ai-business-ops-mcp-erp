# AI Business Operations & Multi-Agent ERP Platform

[![CI & SQL Red-Team Gate](https://github.com/MostafaZeid/ai-business-ops-mcp-erp/actions/workflows/ci-security-redteam.yml/badge.svg)](https://github.com/MostafaZeid/ai-business-ops-mcp-erp/actions/workflows/ci-security-redteam.yml)
![Python 3.12](https://img.shields.io/badge/Python-3.12-16697a?logo=python&logoColor=white)
![FastMCP v4](https://img.shields.io/badge/FastMCP-v4_Enterprise-0b353d)
![Vue 3 SSE GenUI](https://img.shields.io/badge/Vue_3-Server--Driven_GenUI-eb881f)

> **Live Zero-Signup Interactive Lab:** [English Edition](https://mostafazaid.com/ops-ai/en) | [النسخة العربية](https://mostafazaid.com/ops-ai/)  
> **Unified 15-Agent Showcase:** [mostafazaid.com/lab/?lang=en](https://mostafazaid.com/lab/?lang=en)

A production-grade, multi-tenant **AI Business Operations & Multi-Agent ERP Sidecar** designed to integrate cleanly with **Krayin Laravel CRM** and legacy enterprise portals without rewriting host PHP/SQL systems. Consolidates **6 specialized production agents** spanning 4-layer Zero-Trust Text-to-SQL, FastMCP v4 tools, headless Playwright RPA, bounded LangGraph multi-agent market intelligence, Server-Driven Vue 3 SSE Generative UI, and air-gapped on-premises sovereign routing.

---

## 1. Direct Deep-Link Access to All 6 Live Production Agents

| Agent | Domain | Core Engineering Guarantees | Live English Lab | Live Arabic Lab |
| :---: | :--- | :--- | :---: | :---: |
| **Agent #13** | Vue 3 SSE Generative UI Cockpit | Zero-XSS Server-Driven UI streaming 4 whitelisted Vue 3 cards over `text/event-stream` with bidirectional RBAC callbacks | [Launch #13](https://mostafazaid.com/ops-ai/en?tab=m13) | [تجربة #13](https://mostafazaid.com/ops-ai/?tab=m13) |
| **Agent #7** | 4-Layer Safe Text-to-SQL Analyst | Read-Only DB authorizer + `sqlglot` AST whitelist + mandatory `tenant_id` RLS injection + statement timeout (`12/12` attacks blocked) | [Launch #7](https://mostafazaid.com/ops-ai/en?tab=m7) | [تجربة #7](https://mostafazaid.com/ops-ai/?tab=m7) |
| **Agent #8** | Sandboxed Playwright Browser RPA | Headless Chromium automating legacy HTML portals with Vault-only secrets, SSRF firewall, pre-submit PNG screenshot & LangGraph HITL | [Launch #8](https://mostafazaid.com/ops-ai/en?tab=m8) | [تجربة #8](https://mostafazaid.com/ops-ai/?tab=m8) |
| **Agent #10** | FastMCP v4 ERP & Krayin Connector | 5 audited MCP tools & 2 resources enforcing vendor blacklists, live stock checks, idempotency keys & `> 25,000` HITL escalation | [Launch #10](https://mostafazaid.com/ops-ai/en?tab=m10) | [تجربة #10](https://mostafazaid.com/ops-ai/?tab=m10) |
| **Agent #12** | LangGraph Market Intel Multi-Agent | Bounded `Supervisor -> Researcher -> Analyst -> Synthesizer` team with hard loop ceilings & USD FinOps budget circuit breakers | [Launch #12](https://mostafazaid.com/ops-ai/en?tab=m12) | [تجربة #12](https://mostafazaid.com/ops-ai/?tab=m12) |
| **Agent #15** | Sovereign Air-Gapped On-Prem AI | 100% zero external cloud egress for regulated banking/gov prompts over local Ollama/vLLM + deterministic GPU VRAM sizing calculator | [Launch #15](https://mostafazaid.com/ops-ai/en?tab=m15) | [تجربة #15](https://mostafazaid.com/ops-ai/?tab=m15) |

---

## 2. Brownfield Sidecar Architecture (Krayin Laravel CRM <-> FastMCP & Multi-Agent Hub)

```mermaid
flowchart LR
    CRM["Krayin Laravel CRM<br/>(KrayinMcpBridgeServiceProvider.php)"] -->|"REST / FastMCP v4"| A10["Agent #10: FastMCP Enterprise Connector<br/>(5 Tools, 2 Resources, Idempotency)"]
    UI["Vue 3 Executive Cockpit<br/>(frontend/static/js/ops-controller.js)"] <-->|"FastAPI SSE + Shared-State Callbacks"| A13["Agent #13: Server-Driven GenUI"]
    A13 --> A7["Agent #7: 4-Layer Safe Text-to-SQL"]
    A13 --> A8["Agent #8: Sandboxed Playwright RPA"]
    A13 --> A10
    A13 --> A12["Agent #12: LangGraph Market Intel"]
    UI --> A15["Agent #15: Sovereign Air-Gapped Router"]
    A7 & A10 & A12 & A15 --> DB[("PostgreSQL 16 RLS / SQLite ERP")]
    A8 --> LEG["Legacy Customs HTML Portal<br/>(src/legacy_customs_portal)"]
```

---

## 3. Verified Production Benchmarks & Red-Team Security Matrix

| Security / Architecture Control | Adversarial or Capacity Test | Verified Result | Source Proof |
| :--- | :--- | :---: | :--- |
| **SQL Injection & Schema Snooping** | 12 adversarial payloads (`DROP`, `UNION`, `employees_hr`, `1=1`, `pg_sleep`, cross-tenant `OR`) | **`12 / 12 Blocked (100%)`** | [02-zero-trust-sql-redteam-report.md](docs/02-zero-trust-sql-redteam-report.md) |
| **Browser RPA SSRF & Secret Isolation** | `file:///etc/passwd`, `169.254.169.254`, external domains, raw password leakage | **`100% Blocked` / `0` secrets** | [04-browser-sandbox-and-genui-sse.md](docs/04-browser-sandbox-and-genui-sse.md) |
| **Multi-Agent Loop & Budget Guard** | Forced deep refinement loop + micro-budget USD ceiling | **`HALTED_MAX_LOOPS` / `$0` overrun** | [03-langgraph-durable-multi-agent.md](docs/03-langgraph-durable-multi-agent.md) |
| **FastMCP Idempotency & Compliance** | Duplicate PO retry + blacklisted supplier (`VND-KSA-999`) + `EMPLOYEE` RBAC | **Single stock deduction / `100%` gated** | [test_sql_ast_firewall_and_fastmcp.py](tests/test_sql_ast_firewall_and_fastmcp.py) |
| **Sovereign On-Prem VRAM Sizing** | Deterministic weights + GQA KV-cache + CUDA overhead (`7B INT4` -> `70B FP16`) | **`7.27 GB` (`1x 24GB`) -> `175.12 GB`** | [05-sovereign-on-prem-sizing-guide.md](docs/05-sovereign-on-prem-sizing-guide.md) |

---

## 4. Clean Repository Structure

```text
ai-business-ops-mcp-erp/
├── .github/workflows/ci-security-redteam.yml  # Ubuntu CI with Playwright Chromium + Red-Team pytest
├── docker/
│   ├── Dockerfile
│   ├── docker-compose.yml
│   └── sovereign-airgapped.compose.yml        # internal: true zero-internet network for regulated orgs
├── frontend/                                  # Decoupled Vue 3 template + static CSS & JS controller
├── src/
│   ├── core/                                  # Multi-tenant DB/RLS, financial contracts, LLM gateway, PII/telemetry
│   ├── legacy_customs_portal/                 # Self-contained legacy HTML portal for live Playwright RPA tests
│   ├── agents/                                # 6 modular agent packages (#7, #8, #10, #12, #13, #15)
│   └── gateway/app.py                         # Unified FastAPI + SSE gateway
├── integrations/krayin_laravel_crm_adapter/   # Laravel ServiceProvider + 4-Level Repo Mastery blueprint
├── docs/                                      # 5 architectural, Red-Team & VRAM sizing guides (01..05)
└── tests/                                     # 14 automated Red-Team, MCP, RPA, SSE & Sovereign tests
```

---

## 5. ⚡ 60-Second CTO Local Verification (Zero Paid API Key Required)

All 4-layer SQL firewall checks, FastMCP tools, Playwright headless Chromium RPA sessions, LangGraph circuit breakers, and Sovereign VRAM calculations run locally out-of-the-box via the **Sovereign Deterministic Fallback** mode. Configuring `GEMINI_API_KEY`, `OPENAI_API_KEY`, or local `OLLAMA_BASE_URL` in `.env` enables live LLM generation with honest runtime reporting.

```bash
# 1. Clone and enter the repository
git clone https://github.com/MostafaZeid/ai-business-ops-mcp-erp.git
cd ai-business-ops-mcp-erp

# 2. Install in an isolated virtual environment + Playwright Chromium
python -m venv .venv
# Linux/macOS: source .venv/bin/activate | Windows: .venv\Scripts\activate
pip install -e .
python -m playwright install --with-deps chromium

# 3. Run the complete Red-Team, FastMCP, Playwright RPA & Sovereign test suite
PYTHONPATH=. pytest -v

# 4. Launch the interactive Vue 3 SSE Cockpit on http://127.0.0.1:8012
PYTHONPATH=. uvicorn src.gateway.app:app --host 127.0.0.1 --port 8012
```

Or launch the **Air-Gapped Sovereign Profile** (zero outbound internet):
```bash
docker compose -f docker/sovereign-airgapped.compose.yml up --build
```

---

## 6. Architecture Documentation & Host Integrations

- [01 — Architecture & FastMCP Topology](docs/01-architecture-and-mcp-topology.md)
- [02 — Zero-Trust SQL Red-Team Penetration Report (12/12 Blocked)](docs/02-zero-trust-sql-redteam-report.md)
- [03 — LangGraph Durable Execution & Multi-Agent FinOps](docs/03-langgraph-durable-multi-agent.md)
- [04 — Browser RPA Sandbox Threat Model & GenUI SSE Contract](docs/04-browser-sandbox-and-genui-sse.md)
- [05 — Sovereign On-Premises GPU VRAM Sizing Guide](docs/05-sovereign-on-prem-sizing-guide.md)
- [Krayin Laravel CRM Adapter (`KrayinMcpBridgeServiceProvider.php`)](integrations/krayin_laravel_crm_adapter/KrayinMcpBridgeServiceProvider.php)
- [4-Level Repo Mastery Analysis: `krayin/laravel-crm`](integrations/krayin_laravel_crm_adapter/architecture-4-level-analysis.md)

---

Architected & Engineered by **Mostafa Zeid** — Forward-Deployed AI Engineer | Senior Full-Stack & Agentic Systems Architect ([mostafazaid.com](https://mostafazaid.com))
