# Durable LangGraph Orchestration, Kill-and-Restart HITL & Multi-Agent FinOps Report (`Release`)
*(Project 1 & Project 2 — Contract Risk & HITL Reviewer Legal Contract HITL + Market Intelligence Graph Market & Competitor Intelligence Multi-Agent)*

## 1. Executive Summary
Standard async background queues (`Celery` / `Redis` fire-and-forget jobs) and naive agent loops fail catastrophically in enterprise production for two opposite reasons:
1. **Long-Running Human-in-the-Loop (HITL) Fragility:** When a contract review workflow must wait **24–72 hours** for CFO or General Counsel sign-off, holding open HTTP workers or memory state dies on the next container deploy or pod restart—forcing expensive re-execution of upstream PDF/LLM steps.
2. **Unbounded Multi-Agent Token Bleed:** Autonomous `Supervisor <-> Worker` loops without deterministic step and USD cost circuit breakers routinely fall into infinite critique cycles, burning hundreds of dollars on a single stuck request.

In **Release**, we engineered and verified:
- **Shared Durable Execution Engine ([durable_execution.py](../src.core/durable_execution.py))**:
  - `SQLAlchemyCheckpointSaver(BaseCheckpointSaver)`: Production-grade relational LangGraph checkpointer supporting both **PostgreSQL 16 (with RLS)** and **SQLite**, persisting channel blobs, pending writes, and parent lineages across restarts.
  - `DurableWorkflowRunner`: Temporal / Inngest-style deterministic step memoization (`durable_workflow_steps`) with SHA-256 input hashing and exponential backoff retries.
  - `call_llm_json_with_resilient_fallback` ([llm_gateway.py](../src.core/llm_gateway.py)): Automatic 3-tier provider failover (`Primary Cloud -> Secondary Backup -> Sovereign Deterministic`).
- **Contract Risk & HITL Reviewer (`agent_6_contract_hitl`)**: Upgraded to a compiled **LangGraph `StateGraph`** using native `interrupt(...)` and `Command(resume=...)` with RBAC-verified sign-off (`MANAGER`, `FINANCE_ADMIN`, `CTO`).
- **Market Intelligence Graph (`agent_12_market_competitor_intelligence`)**: Bounded **Supervisor -> Market Researcher -> Pricing Analyst -> Executive Synthesizer** `StateGraph` combining tenant-isolated internal ERP SKU/PO margins with regional GCC competitor feeds (`SAR` / `AED`).

---

## 2. Verified Kill-and-Restart & Multi-Agent Governance Benchmarks (`test_release_agent6_and_portal.py`)

| Verification Scenario | Architectural Control | Measured Production Result |
| :--- | :--- | :---: |
| **48h Process Kill & Cold Restart (`Contract Risk & HITL Reviewer`)** | `interrupt()` -> `engine.dispose()` + `del svc` -> New `ContractReviewHITLService` + `Command(resume=...)` | **Resumed at exact `hitl_approval_gate` (`0` duplicate PDF/LLM tokens)** |
| **High-RiskMSA Clause Detection (`CONTRACT-2026-MSA-01`)** | Bilingual PDF Extraction + Deterministic/LLM Risk Scanner | **`3/3` Clauses Caught (`Unlimited Liability`, `30% Auto-Renewal`, `Unilateral Termination`)** |
| **Unauthorized HITL Sign-Off Attempt** | Server-side `employees_hr` RBAC Lookup (`EMP-KSA-01` = `EMPLOYEE`) | **`BLOCKED` (`PermissionError` / HTTP 403)** |
| **Cross-Tenant Thread Snooping / Resume** | `configurable.tenant_id` Checkpoint Partitioning (`TENANT_UAE_02` -> `TENANT_KSA_01`) | **`0` Threads Visible / Resume Rejected** |
| **Primary LLM Outage (`HTTP 503` Simulation)** | `call_llm_json_with_resilient_fallback` (`Primary -> Secondary -> Sovereign`) | **Zero-Downtime Failover (`SECONDARY_LITELLM_FAILOVER`)** |
| **Runaway Multi-Agent Critique Cycle (`Market Intelligence Graph`)** | Hard Supervisor Loop Guard (`max_supervisor_loops=2`) | **`HALTED_MAX_LOOPS_REACHED` (Graceful Synthesis)** |
| **Multi-Agent Token Spend Spike (`Market Intelligence Graph`)** | Pre-dispatch FinOps Budget Guard (`estimated_cost_usd >= max_budget_usd`) | **`HALTED_BUDGET_CEILING_REACHED` (`$0` Overrun)** |
| **Variance Arithmetic Integrity (`Market Intelligence Graph`)** | Pydantic `@model_validator` on `SKUPricingVarianceRecord` | **`100%` Exact Price-Gap % Reconciliation** |
