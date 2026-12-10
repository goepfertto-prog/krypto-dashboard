"""
BUFFETTFUND - Valuation Module
Deterministic DCF calculations with explicit assumptions.
"""

import json
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


@dataclass
class ValuationAssumptions:
    """Explicit assumptions for DCF valuation."""
    fcf: float                    # Free Cash Flow (most recent filing)
    growth_rate: float            # Years 1-5 growth (e.g., 0.08 = 8%)
    discount_rate: float          # WACC / required return (e.g., 0.10 = 10%)
    terminal_growth: float        # Perpetual growth after year 10 (e.g., 0.025 = 2.5%)
    projection_years: int = 10    # Explicit forecast horizon
    shares_outstanding: float = 1.0
    net_debt: float = 0.0         # Net debt (debt - cash)


@dataclass
class ValuationResult:
    """Result of DCF valuation."""
    intrinsic_value_per_share: float
    enterprise_value: float
    equity_value: float
    assumptions: ValuationAssumptions
    margin_of_safety: float       # (intrinsic - current_price) / intrinsic
    fcf_projections: list         # Year-by-year FCF projections
    pv_fcf: list                  # Present value of each year's FCF
    terminal_value: float
    pv_terminal_value: float


def calculate_fcf(snapshot: list[dict]) -> Optional[float]:
    """
    Extract Free Cash Flow from snapshot using filing dates.
    Returns the most recent FCF value (by filing_date) in base currency units.
    """
    fcf_items = [
        item for item in snapshot
        if item.get("line_item") == "Free Cash Flow"
        and item.get("value") is not None
    ]

    if not fcf_items:
        return None

    # Sort by filing_date descending, take most recent
    fcf_items.sort(key=lambda x: x.get("filing_date", ""), reverse=True)
    return float(fcf_items[0]["value"])


def dcf_valuation(assumptions: ValuationAssumptions) -> ValuationResult:
    """
    Deterministic DCF valuation.

    Formula:
    - Project FCF for projection_years at growth_rate
    - Discount each year's FCF at discount_rate
    - Terminal value = FCF_year_N * (1 + terminal_growth) / (discount_rate - terminal_growth)
    - Discount terminal value back to present
    - Enterprise value = sum(PV of FCF) + PV(terminal)
    - Equity value = Enterprise value - net_debt
    - Per share = Equity value / shares_outstanding
    """
    fcf = assumptions.fcf
    g = assumptions.growth_rate
    r = assumptions.discount_rate
    tg = assumptions.terminal_growth
    n = assumptions.projection_years

    if r <= tg:
        raise ValueError("Discount rate must be greater than terminal growth rate")

    # Project FCF and calculate PV
    fcf_projections = []
    pv_fcf = []

    for year in range(1, n + 1):
        year_fcf = fcf * (1 + g) ** year
        fcf_projections.append(year_fcf)
        pv = year_fcf / (1 + r) ** year
        pv_fcf.append(pv)

    # Terminal value (Gordon Growth Model)
    terminal_fcf = fcf_projections[-1] * (1 + tg)
    terminal_value = terminal_fcf / (r - tg)
    pv_terminal_value = terminal_value / (1 + r) ** n

    # Enterprise and equity value
    enterprise_value = sum(pv_fcf) + pv_terminal_value
    equity_value = enterprise_value - assumptions.net_debt
    intrinsic_value_per_share = equity_value / assumptions.shares_outstanding

    return ValuationResult(
        intrinsic_value_per_share=intrinsic_value_per_share,
        enterprise_value=enterprise_value,
        equity_value=equity_value,
        assumptions=assumptions,
        margin_of_safety=0.0,  # Set by caller with current price
        fcf_projections=fcf_projections,
        pv_fcf=pv_fcf,
        terminal_value=terminal_value,
        pv_terminal_value=pv_terminal_value
    )


def run_valuation(snapshot: list[dict],
                  growth_rate: float = 0.08,
                  discount_rate: float = 0.10,
                  terminal_growth: float = 0.025,
                  projection_years: int = 10,
                  shares_outstanding: float = 1.0,
                  net_debt: float = 0.0,
                  current_price: float = None) -> dict:
    """
    Run full valuation from snapshot with explicit assumptions.
    Returns dict with all results for agent consumption.
    """
    fcf = calculate_fcf(snapshot)

    if fcf is None:
        return {
            "error": "No Free Cash Flow data in snapshot",
            "intrinsic_value": None,
            "assumptions": {},
            "margin_of_safety": None,
            "missing_data": ["Free Cash Flow"]
        }

    assumptions = ValuationAssumptions(
        fcf=fcf,
        growth_rate=growth_rate,
        discount_rate=discount_rate,
        terminal_growth=terminal_growth,
        projection_years=projection_years,
        shares_outstanding=shares_outstanding,
        net_debt=net_debt
    )

    result = dcf_valuation(assumptions)

    margin_of_safety = None
    if current_price and current_price > 0:
        margin_of_safety = (result.intrinsic_value_per_share - current_price) / result.intrinsic_value_per_share

    return {
        "intrinsic_value": result.intrinsic_value_per_share,
        "enterprise_value": result.enterprise_value,
        "equity_value": result.equity_value,
        "assumptions": {
            "fcf": fcf,
            "growth_rate": growth_rate,
            "discount_rate": discount_rate,
            "terminal_growth": terminal_growth,
            "projection_years": projection_years,
            "shares_outstanding": shares_outstanding,
            "net_debt": net_debt
        },
        "margin_of_safety": margin_of_safety,
        "fcf_projections": result.fcf_projections,
        "pv_fcf": result.pv_fcf,
        "terminal_value": result.terminal_value,
        "pv_terminal_value": result.pv_terminal_value,
        "missing_data": [] if fcf is not None else ["Free Cash Flow"]
    }


def load_snapshot(path: str) -> list[dict]:
    """Load snapshot from JSONL file."""
    snapshot = []
    with open(path, 'r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                snapshot.append(json.loads(line))
    return snapshot


if __name__ == "__main__":
    import sys

    # Demo mode: python -m src.valuation
    if len(sys.argv) > 1 and sys.argv[1] == "--snapshot":
        snapshot_path = sys.argv[2]
    else:
        # Default to demo snapshot
        snapshot_path = Path(__file__).parent.parent / "data" / "snapshot_demo.jsonl"

    if not Path(snapshot_path).exists():
        print(f"Snapshot not found: {snapshot_path}")
        sys.exit(1)

    snapshot = load_snapshot(str(snapshot_path))
    result = run_valuation(snapshot)

    print("\n" + "="*60)
    print("BUFFETTFUND - DCF VALUATION")
    print("="*60)
    print(f"FCF (most recent):        ${result['assumptions'].get('fcf', 0):,.0f}")
    print(f"Growth Rate (1-5yr):      {result['assumptions'].get('growth_rate', 0)*100:.1f}%")
    print(f"Discount Rate (WACC):     {result['assumptions'].get('discount_rate', 0)*100:.1f}%")
    print(f"Terminal Growth:          {result['assumptions'].get('terminal_growth', 0)*100:.1f}%")
    print(f"Projection Years:         {result['assumptions'].get('projection_years', 10)}")
    print("-"*60)
    print(f"Enterprise Value:         ${result.get('enterprise_value', 0):,.0f}")
    print(f"Net Debt:                 ${result['assumptions'].get('net_debt', 0):,.0f}")
    print(f"Equity Value:             ${result.get('equity_value', 0):,.0f}")
    print(f"Shares Outstanding:       {result['assumptions'].get('shares_outstanding', 1):,.0f}")
    print(f"Intrinsic Value/Share:    ${result.get('intrinsic_value', 0):,.2f}")

    if result.get('margin_of_safety') is not None:
        print(f"Margin of Safety:         {result['margin_of_safety']*100:.1f}%")

    print("\nYear-by-Year FCF Projections:")
    for i, (fcf, pv) in enumerate(zip(result.get('fcf_projections', []), result.get('pv_fcf', [])), 1):
        print(f"  Year {i:2d}: FCF=${fcf:>14,.0f}  PV=${pv:>14,.0f}")

    print(f"\nTerminal Value:           ${result.get('terminal_value', 0):,.0f}")
    print(f"PV Terminal Value:        ${result.get('pv_terminal_value', 0):,.0f}")

    if result.get('missing_data'):
        print(f"\n⚠ Missing Data: {', '.join(result['missing_data'])}")