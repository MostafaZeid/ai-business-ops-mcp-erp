"""Agent #12 Service: LangGraph Market & Competitor Intelligence Multi-Agent (`service.py`).

Implements a production **Supervisor-Worker `LangGraph` `StateGraph`** (`Supervisor -> Researcher -> Analyst -> ExecutiveBrief`):
1. **Strict Loop & FinOps Cost Circuit Breakers**:
   - Supervisor enforces BOTH `supervisor_loops < max_supervisor_loops` (hard cap `<= 6`) AND
     `estimated_cost_usd < max_budget_usd` on every routing cycle—guaranteeing an agentic loop can
     NEVER spin infinitely or drain the company's API wallet!
2. **Tenant-Isolated Internal ERP Grounding (`Agent #7` + `Agent #10` Gateways)**:
   - Pulls internal SKU prices, live warehouse stock, and historical PO demand strictly from the
     caller's RLS-isolated tenant (`TENANT_KSA_01` in `SAR` vs. `TENANT_UAE_02` in `AED`).
3. **Deterministic Variance Math + Resilient Multi-Provider LLM Synthesis**:
   - Computes exact price gap percentages (`SKUPricingVarianceRecord` Pydantic `@model_validator`)
     and uses `call_llm_json_with_resilient_fallback` (`Primary -> Secondary -> Sovereign Deterministic`)
     for executive brief synthesis.
4. **Zero-Trust Telemetry & Durable Checkpointing**:
   - Scrubs inbound PII via `PresidioEnterpriseAnonymizer`, traces spans via `LangfuseTraceLedger`,
     and checkpoints every multi-agent super-step into `SQLAlchemyCheckpointSaver`.
"""

from __future__ import annotations

import asyncio
import operator
import time
import uuid
from typing import Annotated, Any, Callable, TypedDict

from fastapi import FastAPI, HTTPException
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, START, StateGraph
from sqlalchemy import Engine, text

from src.core.security_telemetry import (
    LangfuseTraceLedger,
    PresidioEnterpriseAnonymizer,
    compute_cost_usd,
    estimate_tokens,
    fde_observe,
    record_generation_usage,
    start_langfuse_trace,
)
from src.agents.fastmcp_erp_connector.erp_crm_gateway import (
    EnterpriseERPCRMGateway,
)
from src.agents.market_competitor_intel.market_feeds import (
    fetch_regional_competitor_feed,
)
from src.agents.market_competitor_intel.schemas import (
    CompetitorMarketObservation,
    MarketIntelBriefRequest,
    MarketIntelBriefResponse,
    MultiAgentExecutionLedger,
    MultiAgentTerminationReason,
    PricingRecommendationAction,
    SKUPricingVarianceRecord,
)
from src.core.db.connection import get_engine, get_tenant_connection
from src.core.durable_execution import SQLAlchemyCheckpointSaver
from src.core.llm_gateway import call_llm_json_with_resilient_fallback


class MarketIntelGraphState(TypedDict, total=False):
    """Typed LangGraph State shared across Supervisor, Researcher, Analyst, and Synthesizer nodes."""

    thread_id: str
    tenant_id: str
    company_name: str
    country: str
    currency: str
    sanitized_query: str
    language: str
    target_skus: list[str]
    max_supervisor_loops: int
    max_budget_usd: float
    force_deep_refinement: bool

    # Mutable orchestration counters & routing state
    supervisor_loops: int
    researcher_calls: int
    analyst_calls: int
    next_worker: str
    termination_reason: str

    # Data artifacts accumulated by workers
    internal_catalog_rows: list[dict[str, Any]]
    competitor_observations: list[dict[str, Any]]
    sku_variances: list[dict[str, Any]]
    executive_brief_markdown: str
    top_priority_actions: list[str]

    # Token & USD FinOps budget ledger
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    estimated_cost_usd: float
    llm_provider_used: str
    llm_fallback_triggered: bool
    visited_nodes: Annotated[list[str], operator.add]


class MarketCompetitorIntelligenceService:
    """Production LangGraph Multi-Agent Orchestrator for Agent #12."""

    def __init__(
        self,
        db_engine: Engine | None = None,
        checkpointer: SQLAlchemyCheckpointSaver | None = None,
        erp_gateway: EnterpriseERPCRMGateway | None = None,
        anonymizer: PresidioEnterpriseAnonymizer | None = None,
        trace_ledger: LangfuseTraceLedger | None = None,
        primary_llm_override: Callable[..., Any] | None = None,
        secondary_llm_override: Callable[..., Any] | None = None,
        cost_per_1m_override: tuple[float, float] | None = None,
        max_concurrency: int = 6,
    ) -> None:
        self.db_engine = db_engine or get_engine()
        self.checkpointer = checkpointer or SQLAlchemyCheckpointSaver(engine=self.db_engine)
        self.erp_gateway = erp_gateway or EnterpriseERPCRMGateway(engine=self.db_engine)
        self.anonymizer = anonymizer or PresidioEnterpriseAnonymizer()
        self.trace_ledger = trace_ledger or LangfuseTraceLedger()
        self.primary_llm_override = primary_llm_override
        self.secondary_llm_override = secondary_llm_override
        self.cost_per_1m_override = cost_per_1m_override
        self._semaphore = asyncio.Semaphore(max_concurrency)
        self._compiled_graph = self._build_multi_agent_graph()

    def _calc_step_cost(self, p_tok: int, c_tok: int) -> float:
        if self.cost_per_1m_override is not None:
            in_rate, out_rate = self.cost_per_1m_override
            return round((p_tok / 1_000_000.0) * in_rate + (c_tok / 1_000_000.0) * out_rate, 8)
        return compute_cost_usd(p_tok, c_tok, model="gpt-4o-mini")

    def _load_tenant_erp_catalog_and_po_demand(
        self,
        tenant_id: str,
        target_skus: list[str] | None,
    ) -> list[dict[str, Any]]:
        """Query internal catalog SKUs and historical PO spend strictly within `tenant_id` partition."""
        with get_tenant_connection(tenant_id, engine=self.db_engine) as conn:
            cat_rows = conn.execute(
                text(
                    "SELECT c.sku, c.name_en, c.name_ar, c.category, c.unit_price, c.stock_qty, "
                    "COALESCE(SUM(li.line_total), 0.0) AS po_volume "
                    "FROM catalog_products AS c "
                    "LEFT JOIN po_line_items AS li ON c.sku = li.sku AND c.tenant_id = li.tenant_id "
                    "WHERE c.tenant_id = :tid "
                    "GROUP BY c.sku, c.name_en, c.name_ar, c.category, c.unit_price, c.stock_qty "
                    "ORDER BY c.unit_price DESC"
                ),
                {"tid": tenant_id},
            ).mappings().all()

        wanted = {s.strip().upper() for s in (target_skus or []) if s.strip()}
        results: list[dict[str, Any]] = []
        for r in cat_rows:
            sku_code = str(r["sku"])
            if wanted and sku_code.upper() not in wanted:
                continue
            results.append(
                {
                    "sku": sku_code,
                    "name_en": str(r["name_en"]),
                    "name_ar": str(r["name_ar"]),
                    "category": str(r["category"]),
                    "unit_price": float(r["unit_price"]),
                    "stock_qty": int(r["stock_qty"]),
                    "po_volume": round(float(r["po_volume"] or 0.0), 2),
                }
            )
        return results

    @staticmethod
    def _compute_sku_variances(
        internal_rows: list[dict[str, Any]],
        observations: list[CompetitorMarketObservation],
    ) -> list[SKUPricingVarianceRecord]:
        by_sku: dict[str, list[CompetitorMarketObservation]] = {}
        for obs in observations:
            by_sku.setdefault(obs.sku.upper(), []).append(obs)

        records: list[SKUPricingVarianceRecord] = []
        for item in internal_rows:
            sku = str(item["sku"])
            our_price = float(item["unit_price"])
            our_stock = int(item["stock_qty"])
            comps = by_sku.get(sku.upper(), [])
            if not comps:
                continue

            comp_prices = [c.competitor_price for c in comps]
            min_p = round(min(comp_prices), 2)
            avg_p = round(sum(comp_prices) / len(comp_prices), 2)
            stockout_any = any(not c.in_stock for c in comps)
            gap_pct = round(((our_price - avg_p) / avg_p) * 100.0, 2)

            if stockout_any and our_stock > 0:
                action = PricingRecommendationAction.CAPTURE_STOCKOUT_OPPORTUNITY
                target_price = round(max(our_price, min(avg_p * 0.99, our_price * 1.03)), 2)
                rationale = (
                    f"Regional competitor stockout detected while we hold {our_stock} units ready to ship; "
                    "prioritize fast-delivery enterprise quotes without discounting margin."
                )
            elif gap_pct > 4.5:
                action = PricingRecommendationAction.MATCH_COMPETITOR_SELECTIVELY
                target_price = round(avg_p * 1.015, 2)
                rationale = (
                    f"Our list price sits +{gap_pct:.2f}% above regional distributor average ({avg_p:,.2f}); "
                    "offer a selective volume tier within +1.5% of market average to protect conversion."
                )
            elif gap_pct < -3.0:
                action = PricingRecommendationAction.DEFEND_MARGIN_PREMIUM
                target_price = round(avg_p * 0.985, 2)
                rationale = (
                    f"Priced {abs(gap_pct):.2f}% below market average ({avg_p:,.2f}); "
                    "safely lift list price toward market parity to capture extra gross margin."
                )
            else:
                action = PricingRecommendationAction.HOLD_OPTIMAL_POSITION
                target_price = our_price
                rationale = (
                    f"Within optimal commercial band ({gap_pct:+.2f}% vs market avg {avg_p:,.2f}); "
                    "maintain current pricing and bundle SLA support."
                )

            records.append(
                SKUPricingVarianceRecord(
                    sku=sku,
                    product_name_en=str(item["name_en"]),
                    product_name_ar=str(item["name_ar"]),
                    category=str(item["category"]),
                    our_unit_price=our_price,
                    our_stock_qty=our_stock,
                    historical_po_volume=float(item["po_volume"]),
                    competitor_min_price=min_p,
                    competitor_avg_price=avg_p,
                    competitor_stockout_detected=stockout_any,
                    price_gap_pct=gap_pct,
                    recommended_action=action,
                    target_unit_price=target_price,
                    strategic_rationale=rationale,
                )
            )
        return records

    def _build_multi_agent_graph(self):
        """Build the bounded `Supervisor -> Researcher -> Analyst -> ExecutiveSynthesizer` StateGraph."""

        @fde_observe(name="agent_12.supervisor_router", as_type="agent")
        async def supervisor_node(state: MarketIntelGraphState) -> dict[str, Any]:
            loops = int(state.get("supervisor_loops") or 0) + 1
            max_loops = int(state["max_supervisor_loops"])
            spent = float(state.get("estimated_cost_usd") or 0.0)
            budget = float(state["max_budget_usd"])
            r_calls = int(state.get("researcher_calls") or 0)
            a_calls = int(state.get("analyst_calls") or 0)
            deep = bool(state.get("force_deep_refinement"))

            # Circuit Breaker 1: Hard USD FinOps Cost Ceiling
            if spent >= budget and (r_calls > 0 or a_calls > 0):
                return {
                    "supervisor_loops": loops,
                    "next_worker": "executive_synthesizer",
                    "termination_reason": MultiAgentTerminationReason.HALTED_BUDGET_CEILING_REACHED.value,
                    "visited_nodes": ["supervisor"],
                }

            # Circuit Breaker 2: Hard Supervisor Loop Ceiling
            if loops > max_loops:
                return {
                    "supervisor_loops": loops,
                    "next_worker": "executive_synthesizer",
                    "termination_reason": MultiAgentTerminationReason.HALTED_MAX_LOOPS_REACHED.value,
                    "visited_nodes": ["supervisor"],
                }

            # Deterministic Multi-Agent Work Progression
            if r_calls == 0:
                next_w = "market_researcher"
                term = MultiAgentTerminationReason.COMPLETED_CONVERGED.value
            elif a_calls < r_calls:
                next_w = "pricing_analyst"
                term = MultiAgentTerminationReason.COMPLETED_CONVERGED.value
            elif deep:
                # Deep refinement mode keeps refining (`Researcher -> Analyst`) until loop or budget guard trips!
                if loops >= max_loops:
                    next_w = "executive_synthesizer"
                    term = MultiAgentTerminationReason.HALTED_MAX_LOOPS_REACHED.value
                else:
                    next_w = "market_researcher"
                    term = MultiAgentTerminationReason.COMPLETED_CONVERGED.value
            else:
                next_w = "executive_synthesizer"
                term = MultiAgentTerminationReason.COMPLETED_CONVERGED.value

            return {
                "supervisor_loops": loops,
                "next_worker": next_w,
                "termination_reason": term,
                "visited_nodes": ["supervisor"],
            }

        @fde_observe(name="agent_12.market_researcher", as_type="retriever")
        async def market_researcher_node(state: MarketIntelGraphState) -> dict[str, Any]:
            r_calls = int(state.get("researcher_calls") or 0) + 1
            internal_rows = state.get("internal_catalog_rows") or await asyncio.to_thread(
                self._load_tenant_erp_catalog_and_po_demand,
                state["tenant_id"],
                state.get("target_skus"),
            )
            sku_pairs = [(str(r["sku"]), float(r["unit_price"])) for r in internal_rows]
            observations = fetch_regional_competitor_feed(
                country=state["country"],
                currency=state["currency"],
                skus=sku_pairs,
                deep_pass=(r_calls > 1),
            )
            obs_dumped = [o.model_dump(mode="json") for o in observations]

            prompt_txt = f"Research market feed for {state['tenant_id']} SKUs: {[s for s, _ in sku_pairs]}"
            comp_txt = f"Collected {len(obs_dumped)} regional competitor observations."
            p_tok = estimate_tokens(prompt_txt)
            c_tok = estimate_tokens(comp_txt)
            step_cost = self._calc_step_cost(p_tok, c_tok)
            record_generation_usage(
                prompt_text=prompt_txt,
                completion_text=comp_txt,
                model="gpt-4o-mini",
                tenant_id=state["tenant_id"],
                metadata={"worker": "market_researcher", "pass": r_calls},
            )

            return {
                "researcher_calls": r_calls,
                "internal_catalog_rows": internal_rows,
                "competitor_observations": obs_dumped,
                "prompt_tokens": int(state.get("prompt_tokens") or 0) + p_tok,
                "completion_tokens": int(state.get("completion_tokens") or 0) + c_tok,
                "total_tokens": int(state.get("total_tokens") or 0) + p_tok + c_tok,
                "estimated_cost_usd": round(float(state.get("estimated_cost_usd") or 0.0) + step_cost, 8),
                "visited_nodes": ["market_researcher"],
            }

        @fde_observe(name="agent_12.pricing_analyst", as_type="chain")
        async def pricing_analyst_node(state: MarketIntelGraphState) -> dict[str, Any]:
            a_calls = int(state.get("analyst_calls") or 0) + 1
            internal_rows = state.get("internal_catalog_rows") or []
            parsed_obs = [
                CompetitorMarketObservation.model_validate(o)
                for o in (state.get("competitor_observations") or [])
            ]
            variances = self._compute_sku_variances(internal_rows, parsed_obs)
            var_dumped = [v.model_dump(mode="json") for v in variances]

            prompt_txt = f"Reconcile {len(internal_rows)} ERP SKUs against {len(parsed_obs)} market quotes."
            comp_txt = f"Computed {len(var_dumped)} verified SKU variance & margin actions."
            p_tok = estimate_tokens(prompt_txt)
            c_tok = estimate_tokens(comp_txt)
            step_cost = self._calc_step_cost(p_tok, c_tok)
            record_generation_usage(
                prompt_text=prompt_txt,
                completion_text=comp_txt,
                model="gpt-4o-mini",
                tenant_id=state["tenant_id"],
                metadata={"worker": "pricing_analyst", "pass": a_calls},
            )

            return {
                "analyst_calls": a_calls,
                "sku_variances": var_dumped,
                "prompt_tokens": int(state.get("prompt_tokens") or 0) + p_tok,
                "completion_tokens": int(state.get("completion_tokens") or 0) + c_tok,
                "total_tokens": int(state.get("total_tokens") or 0) + p_tok + c_tok,
                "estimated_cost_usd": round(float(state.get("estimated_cost_usd") or 0.0) + step_cost, 8),
                "visited_nodes": ["pricing_analyst"],
            }

        @fde_observe(name="agent_12.executive_synthesizer", as_type="generation")
        async def executive_synthesizer_node(state: MarketIntelGraphState) -> dict[str, Any]:
            # Ensure variances are populated even if budget circuit-breaker halted right after researcher
            internal_rows = state.get("internal_catalog_rows") or []
            parsed_obs = [
                CompetitorMarketObservation.model_validate(o)
                for o in (state.get("competitor_observations") or [])
            ]
            raw_vars = state.get("sku_variances")
            if raw_vars:
                variances = [SKUPricingVarianceRecord.model_validate(v) for v in raw_vars]
            else:
                variances = self._compute_sku_variances(internal_rows, parsed_obs)

            currency = state["currency"]
            company = state["company_name"]
            want_ar = state.get("language", "en").lower() == "ar"

            def _build_deterministic_brief() -> dict[str, Any]:
                actions: list[str] = []
                lines: list[str] = []
                if want_ar:
                    lines.append(f"### الملخص التنفيذي لاستخبارات السوق والمنافسين — {company} (`{currency}`)")
                    for v in variances:
                        act_line = (
                            f"[{v.sku}] {v.product_name_ar}: سعرنا {v.our_unit_price:,.2f} {currency} مقابل متوسط السوق "
                            f"{v.competitor_avg_price:,.2f} {currency} ({v.price_gap_pct:+.2f}%) -> التوصية: "
                            f"{v.recommended_action.value} عند {v.target_unit_price:,.2f} {currency}."
                        )
                        actions.append(act_line)
                        lines.append(f"- {act_line}")
                else:
                    lines.append(f"### Weekly Executive Market & Competitor Brief — {company} (`{currency}`)")
                    for v in variances:
                        act_line = (
                            f"[{v.sku}] {v.product_name_en}: Our Price {v.our_unit_price:,.2f} {currency} vs. "
                            f"Market Avg {v.competitor_avg_price:,.2f} {currency} ({v.price_gap_pct:+.2f}%) -> "
                            f"{v.recommended_action.value} (Target: {v.target_unit_price:,.2f} {currency})."
                        )
                        actions.append(act_line)
                        lines.append(f"- {act_line}")
                return {
                    "executive_brief_markdown": "\n".join(lines),
                    "top_priority_actions": actions[:5],
                }

            fallback_report = await call_llm_json_with_resilient_fallback(
                system_prompt=(
                    "You are an Enterprise Chief Commercial Strategist. Synthesize the verified SKU pricing "
                    "variances into JSON: "
                    '{"executive_brief_markdown": "...", "top_priority_actions": ["..."]}. '
                    "Never invent SKUs or prices outside the supplied variance table."
                ),
                user_text=str([v.model_dump(mode="json") for v in variances]),
                deterministic_fallback_fn=_build_deterministic_brief,
                primary_override_fn=self.primary_llm_override,
                secondary_override_fn=self.secondary_llm_override,
            )

            brief_md = str(
                fallback_report.parsed_payload.get("executive_brief_markdown")
                or _build_deterministic_brief()["executive_brief_markdown"]
            )
            top_actions = list(
                fallback_report.parsed_payload.get("top_priority_actions")
                or _build_deterministic_brief()["top_priority_actions"]
            )

            p_tok = fallback_report.prompt_tokens
            c_tok = fallback_report.completion_tokens
            step_cost = self._calc_step_cost(p_tok, c_tok)
            record_generation_usage(
                prompt_text=state["sanitized_query"],
                completion_text=brief_md,
                model="gpt-4o-mini",
                tenant_id=state["tenant_id"],
                metadata={
                    "worker": "executive_synthesizer",
                    "provider": fallback_report.winning_provider,
                    "fallback_triggered": fallback_report.fallback_triggered,
                },
            )

            return {
                "sku_variances": [v.model_dump(mode="json") for v in variances],
                "executive_brief_markdown": brief_md,
                "top_priority_actions": [str(a) for a in top_actions],
                "prompt_tokens": int(state.get("prompt_tokens") or 0) + p_tok,
                "completion_tokens": int(state.get("completion_tokens") or 0) + c_tok,
                "total_tokens": int(state.get("total_tokens") or 0) + p_tok + c_tok,
                "estimated_cost_usd": round(float(state.get("estimated_cost_usd") or 0.0) + step_cost, 8),
                "llm_provider_used": fallback_report.winning_provider,
                "llm_fallback_triggered": fallback_report.fallback_triggered,
                "visited_nodes": ["executive_synthesizer"],
            }

        def route_from_supervisor(state: MarketIntelGraphState) -> str:
            return str(state.get("next_worker") or "executive_synthesizer")

        builder = StateGraph(MarketIntelGraphState)
        builder.add_node("supervisor", supervisor_node)
        builder.add_node("market_researcher", market_researcher_node)
        builder.add_node("pricing_analyst", pricing_analyst_node)
        builder.add_node("executive_synthesizer", executive_synthesizer_node)

        builder.add_edge(START, "supervisor")
        builder.add_conditional_edges(
            "supervisor",
            route_from_supervisor,
            {
                "market_researcher": "market_researcher",
                "pricing_analyst": "pricing_analyst",
                "executive_synthesizer": "executive_synthesizer",
            },
        )
        builder.add_edge("market_researcher", "supervisor")
        builder.add_edge("pricing_analyst", "supervisor")
        builder.add_edge("executive_synthesizer", END)

        return builder.compile(checkpointer=self.checkpointer)

    async def generate_market_intelligence_brief(
        self,
        request: MarketIntelBriefRequest,
    ) -> MarketIntelBriefResponse:
        """Execute bounded LangGraph Multi-Agent Market Intelligence workflow for `request.tenant_id`."""
        started = time.perf_counter()
        profile = await asyncio.to_thread(self.erp_gateway.get_tenant_profile, request.tenant_id)
        company_name = (
            str(profile["name_ar"]) if request.language.lower() == "ar" else str(profile["name_en"])
        )
        country = str(profile["country"])
        currency = str(profile["currency"])

        async with self._semaphore:
            with start_langfuse_trace(tenant_id=request.tenant_id, ledger=self.trace_ledger) as trace_ctx:
                anon_res, _ = self.anonymizer.analyze_and_anonymize(request.focus_query)
                thread_id = f"MKT-{uuid.uuid4().hex[:10].upper()}"
                cfg: RunnableConfig = {
                    "configurable": {
                        "thread_id": thread_id,
                        "tenant_id": request.tenant_id,
                    },
                    "recursion_limit": max(25, request.max_supervisor_loops * 5 + 5),
                }

                initial_state: MarketIntelGraphState = {
                    "thread_id": thread_id,
                    "tenant_id": request.tenant_id,
                    "company_name": company_name,
                    "country": country,
                    "currency": currency,
                    "sanitized_query": anon_res.sanitized_text,
                    "language": request.language,
                    "target_skus": list(request.target_skus or []),
                    "max_supervisor_loops": request.max_supervisor_loops,
                    "max_budget_usd": request.max_budget_usd,
                    "force_deep_refinement": request.force_deep_refinement,
                    "supervisor_loops": 0,
                    "researcher_calls": 0,
                    "analyst_calls": 0,
                    "prompt_tokens": 0,
                    "completion_tokens": 0,
                    "total_tokens": 0,
                    "estimated_cost_usd": 0.0,
                    "visited_nodes": [],
                }

                final_state = await self._compiled_graph.ainvoke(initial_state, config=cfg)
                snapshot = await self._compiled_graph.aget_state(cfg)
                checkpoint_id = (snapshot.config.get("configurable") or {}).get("checkpoint_id")

                elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
                observations = [
                    CompetitorMarketObservation.model_validate(o)
                    for o in (final_state.get("competitor_observations") or [])
                ]
                variances = [
                    SKUPricingVarianceRecord.model_validate(v)
                    for v in (final_state.get("sku_variances") or [])
                ]

                ledger = MultiAgentExecutionLedger(
                    thread_id=thread_id,
                    checkpoint_id=str(checkpoint_id) if checkpoint_id else None,
                    supervisor_loops_executed=int(final_state["supervisor_loops"]),
                    max_supervisor_loops_allowed=request.max_supervisor_loops,
                    researcher_invocations=int(final_state["researcher_calls"]),
                    analyst_invocations=int(final_state["analyst_calls"]),
                    termination_reason=MultiAgentTerminationReason(str(final_state["termination_reason"])),
                    langgraph_nodes_visited=list(final_state.get("visited_nodes") or []),
                    prompt_tokens=int(final_state.get("prompt_tokens") or 0),
                    completion_tokens=int(final_state.get("completion_tokens") or 0),
                    total_tokens=int(final_state.get("total_tokens") or 0),
                    estimated_cost_usd=float(final_state.get("estimated_cost_usd") or 0.0),
                    max_budget_usd=request.max_budget_usd,
                    llm_provider_used=str(final_state.get("llm_provider_used") or "SOVEREIGN_DETERMINISTIC_FALLBACK"),
                    llm_fallback_triggered=bool(final_state.get("llm_fallback_triggered") or False),
                    trace_id=trace_ctx.trace_id,
                )

                return MarketIntelBriefResponse(
                    tenant_id=request.tenant_id,
                    company_name=company_name,
                    currency=currency,
                    focus_query_sanitized=anon_res.sanitized_text,
                    pii_redacted_count=anon_res.redacted_count,
                    competitor_observations=observations,
                    sku_variance_table=variances,
                    executive_brief_markdown=str(final_state["executive_brief_markdown"]),
                    top_priority_actions=list(final_state.get("top_priority_actions") or []),
                    execution_ledger=ledger,
                    processing_ms=elapsed_ms,
                )


def create_agent12_app(
    service: MarketCompetitorIntelligenceService | None = None,
) -> FastAPI:
    """FastAPI Microservice Factory for Agent #12 (`LangGraph Market & Competitor Intelligence`)."""
    svc = service or MarketCompetitorIntelligenceService()
    app = FastAPI(
        title="FDE Agent #12 - LangGraph Market & Competitor Intelligence Multi-Agent",
        version="1.0.0",
    )

    @app.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "agent": "agent_12_market_competitor_intelligence",
            "orchestrator": "langgraph_supervisor_multi_agent",
            "checkpointer": "SQLAlchemyCheckpointSaver",
            "hard_loop_ceiling": 6,
        }

    @app.post("/api/v1/market-intel/brief", response_model=MarketIntelBriefResponse)
    async def generate_market_brief_endpoint(
        payload: MarketIntelBriefRequest,
    ) -> MarketIntelBriefResponse:
        try:
            return await svc.generate_market_intelligence_brief(payload)
        except PermissionError as exc:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    return app


app = create_agent12_app()
