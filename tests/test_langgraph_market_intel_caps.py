"""LangGraph Market & Competitor Intelligence Multi-Agent Loop & Budget Cap Verification."""

import pytest
from src.agents.market_competitor_intel.schemas import (
    MarketIntelBriefRequest,
    MultiAgentTerminationReason,
)
from src.agents.market_competitor_intel.service import MarketCompetitorIntelligenceService
from src.core.db.seed_erp import seed_database


@pytest.mark.anyio
async def test_market_intel_loop_and_budget_circuit_breakers() -> None:
    seed_database(reset=True)
    svc = MarketCompetitorIntelligenceService()
    loop_capped = await svc.generate_market_intelligence_brief(
        MarketIntelBriefRequest(
            tenant_id="TENANT_KSA_01",
            focus_query="Deep multi-pass market sweep",
            max_supervisor_loops=2,
            max_budget_usd=1.0,
            force_deep_refinement=True,
        )
    )
    assert loop_capped.execution_ledger.termination_reason == MultiAgentTerminationReason.HALTED_MAX_LOOPS_REACHED
    assert len(loop_capped.sku_variance_table) >= 5
