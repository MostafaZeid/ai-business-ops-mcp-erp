"""Regional Competitor B2B Market Feed Provider (`market_feeds.py`).

Provides realistic, tenant-region-scoped GCC market pricing benchmarks (`KSA / SAR` vs. `UAE / AED`)
for our enterprise networking, compute, power, and security SKUs—simulating scheduled B2B distributor
scrapes (Playwright / Distributor Portals) with deterministic reproducibility for CI & Evals.
"""

from __future__ import annotations

from src.agents.market_competitor_intel.schemas import (
    CompetitorMarketObservation,
)

# Regional market intelligence catalog indexed by `(country, sku)`
REGIONAL_COMPETITOR_BENCHMARKS: dict[str, dict[str, list[dict[str, object]]]] = {
    "KSA": {
        "SKU-NET-48P": [
            {
                "competitor_name": "Riyadh NetGrid Distributors",
                "market_region": "KSA-Central",
                "competitor_price": 4250.00,
                "in_stock": True,
                "lead_time_days": 2,
                "source_channel": "B2B Partner Portal",
            },
            {
                "competitor_name": "Dammam Enterprise Systems",
                "market_region": "KSA-Eastern",
                "competitor_price": 4330.00,
                "in_stock": True,
                "lead_time_days": 4,
                "source_channel": "Public Tender Price List",
            },
        ],
        "SKU-UPS-3KVA": [
            {
                "competitor_name": "Riyadh NetGrid Distributors",
                "market_region": "KSA-Central",
                "competitor_price": 3180.00,
                "in_stock": False,
                "lead_time_days": 21,
                "source_channel": "B2B Partner Portal",
            },
            {
                "competitor_name": "Jeddah PowerTech Supply",
                "market_region": "KSA-Western",
                "competitor_price": 3120.00,
                "in_stock": False,
                "lead_time_days": 18,
                "source_channel": "Distributor Weekly Feed",
            },
        ],
        "SKU-SRV-900": [
            {
                "competitor_name": "CloudRack Arabia",
                "market_region": "KSA-Central",
                "competitor_price": 4150.00,
                "in_stock": True,
                "lead_time_days": 5,
                "source_channel": "Enterprise Quote Index",
            },
            {
                "competitor_name": "Dammam Enterprise Systems",
                "market_region": "KSA-Eastern",
                "competitor_price": 4230.00,
                "in_stock": True,
                "lead_time_days": 3,
                "source_channel": "Public Tender Price List",
            },
        ],
        "SKU-CAB-CAT6A": [
            {
                "competitor_name": "Jeddah PowerTech Supply",
                "market_region": "KSA-Western",
                "competitor_price": 940.00,
                "in_stock": True,
                "lead_time_days": 1,
                "source_channel": "Distributor Weekly Feed",
            },
            {
                "competitor_name": "Riyadh NetGrid Distributors",
                "market_region": "KSA-Central",
                "competitor_price": 960.00,
                "in_stock": True,
                "lead_time_days": 2,
                "source_channel": "B2B Partner Portal",
            },
        ],
        "SKU-SEC-FW200": [
            {
                "competitor_name": "CyberShield Gulf KSA",
                "market_region": "KSA-Central",
                "competitor_price": 9450.00,
                "in_stock": False,
                "lead_time_days": 14,
                "source_channel": "Security Reseller Matrix",
            },
            {
                "competitor_name": "CloudRack Arabia",
                "market_region": "KSA-Central",
                "competitor_price": 9350.00,
                "in_stock": True,
                "lead_time_days": 7,
                "source_channel": "Enterprise Quote Index",
            },
        ],
    },
    "UAE": {
        "SKU-UAE-GPU8": [
            {
                "competitor_name": "Emirates AI Compute Hub",
                "market_region": "UAE-Dubai",
                "competitor_price": 10650.00,
                "in_stock": False,
                "lead_time_days": 25,
                "source_channel": "Jebel Ali Tech Exchange",
            },
            {
                "competitor_name": "Abu Dhabi Rack Systems",
                "market_region": "UAE-AbuDhabi",
                "competitor_price": 10450.00,
                "in_stock": True,
                "lead_time_days": 10,
                "source_channel": "GCC Cloud Hardware Index",
            },
        ],
    },
}


def fetch_regional_competitor_feed(
    *,
    country: str,
    currency: str,
    skus: list[tuple[str, float]],
    deep_pass: bool = False,
) -> list[CompetitorMarketObservation]:
    """Return regional competitor price & stock observations strictly scoped to the tenant's market."""
    region_map = REGIONAL_COMPETITOR_BENCHMARKS.get(country.upper(), {})
    observations: list[CompetitorMarketObservation] = []

    for sku_code, fallback_our_price in skus:
        entries = region_map.get(sku_code.upper())
        if entries:
            selected = entries if deep_pass else entries[:2]
            for raw in selected:
                observations.append(
                    CompetitorMarketObservation(
                        competitor_name=str(raw["competitor_name"]),
                        market_region=str(raw["market_region"]),
                        sku=sku_code,
                        competitor_price=float(raw["competitor_price"]),  # type: ignore[arg-type]
                        currency=currency,
                        in_stock=bool(raw["in_stock"]),
                        lead_time_days=int(raw["lead_time_days"]),  # type: ignore[arg-type]
                        source_channel=str(raw["source_channel"]),
                    )
                )
        else:
            # Deterministic synthetic benchmark for custom SKUs added dynamically to the catalog
            observations.append(
                CompetitorMarketObservation(
                    competitor_name=f"{country.upper()} Regional Tech Benchmark",
                    market_region=f"{country.upper()}-Primary",
                    sku=sku_code,
                    competitor_price=round(fallback_our_price * 0.97, 2),
                    currency=currency,
                    in_stock=True,
                    lead_time_days=4,
                    source_channel="GCC Regional Wholesale Index",
                )
            )

        if deep_pass:
            # Secondary deep-refinement pass adds spot-market tender intelligence
            observations.append(
                CompetitorMarketObservation(
                    competitor_name=f"{country.upper()} Enterprise Spot Tender Index",
                    market_region=f"{country.upper()}-Enterprise-Spot",
                    sku=sku_code,
                    competitor_price=round(fallback_our_price * 0.985, 2),
                    currency=currency,
                    in_stock=True,
                    lead_time_days=5,
                    source_channel="Spot Tender Intelligence Pass #2",
                )
            )

    return observations
