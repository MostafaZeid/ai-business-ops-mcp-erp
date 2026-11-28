"""Strict Pydantic v2 Contracts for Agent #12: Market & Competitor Intelligence Multi-Agent.

Orchestrates a bounded `LangGraph` `Supervisor -> Researcher -> Analyst -> Supervisor` team with:
- Hard Supervisor Loop Ceiling (`max_supervisor_loops <= 6`, default `3`) to prevent runaway cycles.
- Hard USD FinOps Budget Ceiling (`max_budget_usd`) checked before every worker dispatch.
- Tenant-isolated ERP SKU & PO margin grounding (`TENANT_KSA_01` in `SAR` vs. `TENANT_UAE_02` in `AED`).
- Durable `SQLAlchemyCheckpointSaver` persistence + Multi-Provider LLM Fallback.
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class PricingRecommendationAction(StrEnum):
    DEFEND_MARGIN_PREMIUM = "DEFEND_MARGIN_PREMIUM"
    MATCH_COMPETITOR_SELECTIVELY = "MATCH_COMPETITOR_SELECTIVELY"
    CAPTURE_STOCKOUT_OPPORTUNITY = "CAPTURE_STOCKOUT_OPPORTUNITY"
    HOLD_OPTIMAL_POSITION = "HOLD_OPTIMAL_POSITION"


class MultiAgentTerminationReason(StrEnum):
    COMPLETED_CONVERGED = "COMPLETED_CONVERGED"
    HALTED_MAX_LOOPS_REACHED = "HALTED_MAX_LOOPS_REACHED"
    HALTED_BUDGET_CEILING_REACHED = "HALTED_BUDGET_CEILING_REACHED"


class CompetitorMarketObservation(BaseModel):
    """Single competitor pricing & stock availability observation collected by the Researcher agent."""

    competitor_name: str
    market_region: str
    sku: str
    competitor_price: float = Field(..., gt=0)
    currency: str
    in_stock: bool
    lead_time_days: int = Field(default=3, ge=0)
    source_channel: str = Field(default="GCC B2B Distributor Feed")


class SKUPricingVarianceRecord(BaseModel):
    """Deterministic variance & margin recommendation computed by the Analyst agent."""

    sku: str
    product_name_en: str
    product_name_ar: str
    category: str
    our_unit_price: float = Field(..., gt=0)
    our_stock_qty: int = Field(..., ge=0)
    historical_po_volume: float = Field(default=0.0, ge=0.0)
    competitor_min_price: float = Field(..., gt=0)
    competitor_avg_price: float = Field(..., gt=0)
    competitor_stockout_detected: bool = False
    price_gap_pct: float = Field(
        description="Percentage difference: ((our_unit_price - competitor_avg_price) / competitor_avg_price) * 100"
    )
    recommended_action: PricingRecommendationAction
    target_unit_price: float = Field(..., gt=0)
    strategic_rationale: str

    @model_validator(mode="after")
    def _verify_variance_math(self) -> "SKUPricingVarianceRecord":
        expected_gap = round(
            ((self.our_unit_price - self.competitor_avg_price) / self.competitor_avg_price) * 100.0,
            2,
        )
        if abs(self.price_gap_pct - expected_gap) > 0.05:
            raise ValueError(
                f"Variance math mismatch for {self.sku}: expected {expected_gap}%, got {self.price_gap_pct}%."
            )
        return self


class MultiAgentExecutionLedger(BaseModel):
    """FinOps, Loop-Guard & LangGraph Checkpoint telemetry for the multi-agent run."""

    thread_id: str
    checkpoint_id: str | None = None
    supervisor_loops_executed: int = Field(..., ge=1)
    max_supervisor_loops_allowed: int = Field(..., ge=1, le=6)
    researcher_invocations: int = Field(..., ge=0)
    analyst_invocations: int = Field(..., ge=0)
    termination_reason: MultiAgentTerminationReason
    langgraph_nodes_visited: list[str] = Field(default_factory=list)
    prompt_tokens: int = Field(default=0, ge=0)
    completion_tokens: int = Field(default=0, ge=0)
    total_tokens: int = Field(default=0, ge=0)
    estimated_cost_usd: float = Field(default=0.0, ge=0.0)
    max_budget_usd: float = Field(..., gt=0.0)
    llm_provider_used: str = Field(default="SOVEREIGN_DETERMINISTIC_FALLBACK")
    llm_fallback_triggered: bool = Field(default=False)
    trace_id: str = Field(default="")


class MarketIntelBriefRequest(BaseModel):
    """Inbound request for Agent #12 Weekly Executive Market & Competitor Intelligence."""

    tenant_id: str = Field(..., min_length=3, description="Mandatory tenant isolation ID.")
    focus_query: str = Field(
        default="Analyze Q4 competitor pricing vs our ERP catalog and recommend margin actions.",
        min_length=5,
    )
    target_skus: list[str] | None = Field(
        default=None,
        description="Optional subset of SKUs to benchmark; defaults to all active SKUs in the tenant catalog.",
    )
    max_supervisor_loops: int = Field(
        default=3,
        ge=1,
        le=6,
        description="Hard ceiling on Supervisor -> Worker cycles to prevent infinite agent loops.",
    )
    max_budget_usd: float = Field(
        default=0.05,
        gt=0.0,
        le=5.0,
        description="Hard USD token cost cap for the entire multi-agent workflow.",
    )
    force_deep_refinement: bool = Field(
        default=False,
        description="When True, simulates multi-round Supervisor critique to test loop & budget circuit breakers.",
    )
    language: str = Field(default="en", description="'ar' or 'en' executive brief output language.")


class MarketIntelBriefResponse(BaseModel):
    """Structured Weekly Competitor & Margin Strategy Report produced by Agent #12."""

    tenant_id: str
    company_name: str
    currency: str
    focus_query_sanitized: str
    pii_redacted_count: int = 0
    competitor_observations: list[CompetitorMarketObservation]
    sku_variance_table: list[SKUPricingVarianceRecord]
    executive_brief_markdown: str
    top_priority_actions: list[str]
    execution_ledger: MultiAgentExecutionLedger
    processing_ms: float = 0.0
