"""
analyzer.py — Core financial analysis engine.

Trend Rule (applied per metric):
  - Any year-over-year DECLINE in the required direction → FAIL (score 0)
  - All years flat with NO change at all → FAIL (score 0)
  - At least one step in the correct direction + no step against it → PASS (score 1)

This covers all specified cases:
  - "First year up, rest stagnant" → at least one gain, no loss → PASS ✓
  - "First year up, any later year down" → has a loss → FAIL ✓
  - "All stagnant" → no gain → FAIL ✓
  - "Always increasing" → all gains, no loss → PASS ✓

Valuation Filter (3-state):
  - Both EV/EBITDA and PE pass → "Undervalued"
  - Only one passes         → "Manual Check"  (continue analysis with flag)
  - Neither passes          → "Rejected"       (stop, score = 0)
"""
from typing import Tuple


# ---------------------------------------------------------------------------
# Trend helpers
# ---------------------------------------------------------------------------

def _evaluate_trend(series: list, direction: str = "up") -> int:
    """
    Returns 1 (pass) or 0 (fail) for a given data series.
    direction="down" internally flips the series to reuse the same logic.
    """
    if len(series) < 2:
        return 0

    s = series if direction == "up" else [-x for x in series]

    # Any step against the required direction → fail
    if any(s[i] < s[i - 1] for i in range(1, len(s))):
        return 0

    # All completely flat (no movement at all) → fail
    if all(s[i] == s[i - 1] for i in range(1, len(s))):
        return 0

    # At least one correct move, zero wrong moves → pass
    return 1


def _evaluate_stagnant(series: list, tolerance: float = 0.02) -> int:
    """
    Equity capital must stay flat (within `tolerance` of the first value).
    Returns 1 if stagnant, 0 if it changed.
    """
    if len(series) < 2:
        return 1  # can't determine; give benefit of doubt
    base = series[0]
    if base == 0:
        return 0
    return 1 if all(abs(x - base) / abs(base) <= tolerance for x in series) else 0


def _evaluate_borrowings(borrowings: list, reserves: list) -> Tuple[float, str]:
    """
    Returns (score, status):
      1.0 / "pass"    — borrowings strictly trending down, OR reserves are growing
      0.0 / "fail"    — borrowings not improving and reserves not compensating
    """
    if len(borrowings) < 2:
        return (0.0, "fail")

    # "Down" trend using same rule: no step the wrong way + at least one decline
    score = _evaluate_trend(borrowings, direction="down")
    if score == 1:
        return (1.0, "pass")

    # Full marks if reserves are growing — compensates for stagnant/bumpy/rising borrowings
    if _evaluate_trend(reserves, direction="up") == 1:
        return (1.0, "pass")

    return (0.0, "fail")


def _make_filter(name: str, series: list, years: list,
                 direction: str, score: float, status: str) -> dict:
    return {
        "name":      name,
        "score":     score,
        "status":    status,
        "values":    [round(v, 2) for v in series],
        "years":     years,
        "direction": direction,
    }


# ---------------------------------------------------------------------------
# Valuation filter
# ---------------------------------------------------------------------------

def _valuation_check(ev_ebitda: float, pe_ratio: float, industry_pe: float) -> Tuple[str, dict]:
    ev_available = ev_ebitda > 0
    pe_available = pe_ratio > 0 and industry_pe > 0

    ev_ok = (5 <= ev_ebitda <= 12) if ev_available else False
    pe_ok = (0 < pe_ratio < industry_pe) if pe_available else False
    ev_warning = (5 <= ev_ebitda < 6) if ev_available else False  # borderline zone

    flags = {
        "ev_ebitda_ok":      ev_ok,
        "ev_ebitda_value":   round(ev_ebitda, 2) if ev_available else None,
        "ev_ebitda_warning": ev_warning,
        "pe_ok":             pe_ok,
        "pe_value":          round(pe_ratio, 2) if pe_available else None,
        "industry_pe_value": round(industry_pe, 2) if pe_available else None,
    }

    if ev_ok and pe_ok:
        return "Undervalued", flags
    elif ev_ok or pe_ok:
        return "Manual Check", flags
    elif not ev_available and not pe_available:
        return "Manual Check", flags
    else:
        return "Rejected", flags


# ---------------------------------------------------------------------------
# Main analysis entry point
# ---------------------------------------------------------------------------

def analyze_stock(cleaned_data: dict) -> dict:
    history = cleaned_data["history"]
    if len(history) < 3:
        raise ValueError("Insufficient historical data to run analysis (Minimum 3 years required).")

    years  = [h["year"] for h in history]

    # Metric series (oldest first)
    sales         = [h["sales"]         for h in history]
    material_cost = [h["material_cost"] for h in history]
    emp_cost      = [h["emp_cost"]      for h in history]
    interest      = [h["interest"]      for h in history]
    net_profit    = [h["net_profit"]    for h in history]
    equity_cap    = [h["equity_cap"]    for h in history]
    reserves      = [h["reserves"]      for h in history]
    borrowings    = [h["borrowings"]    for h in history]
    roe_latest    = history[-1]["roe"]

    # ----- Valuation -----
    valuation_status, valuation_flags = _valuation_check(
        cleaned_data["ev_ebitda"],
        cleaned_data["pe_ratio"],
        cleaned_data["industry_pe"],
    )

    # ----- 8 individual filters -----
    filters = []

    # 1. Sales — up
    s = _evaluate_trend(sales, "up")
    filters.append(_make_filter("Sales", sales, years, "up", s, "pass" if s else "fail"))

    # 2. Material Cost — up (business growing = more raw material spend)
    s = _evaluate_trend(material_cost, "up")
    filters.append(_make_filter("Material Cost", material_cost, years, "up", s, "pass" if s else "fail"))

    # 3. Employee Cost — up
    s = _evaluate_trend(emp_cost, "up")
    filters.append(_make_filter("Employee Cost", emp_cost, years, "up", s, "pass" if s else "fail"))

    # 4. Interest — down
    s = _evaluate_trend(interest, "down")
    filters.append(_make_filter("Interest Expense", interest, years, "down", s, "pass" if s else "fail"))

    # 5. Net Profit — up
    s = _evaluate_trend(net_profit, "up")
    filters.append(_make_filter("Net Profit", net_profit, years, "up", s, "pass" if s else "fail"))

    # 6. Equity Capital — stagnant
    s = _evaluate_stagnant(equity_cap)
    filters.append(_make_filter("Equity Capital", equity_cap, years, "stable", s, "pass" if s else "fail"))

    # 7. Reserves — up
    s = _evaluate_trend(reserves, "up")
    filters.append(_make_filter("Reserves", reserves, years, "up", s, "pass" if s else "fail"))

    # 8. Borrowings — down (with partial credit if reserves growing)
    borrow_score, borrow_status = _evaluate_borrowings(borrowings, reserves)
    filters.append(_make_filter("Borrowings", borrowings, years, "down", borrow_score, borrow_status))

    # ----- ROE -----
    roe_score = 1 if roe_latest > 15 else 0

    return {
        "valuation_status": valuation_status,
        "valuation_flags":  valuation_flags,
        "filter_results":   filters,
        "roe":              round(roe_latest, 2),
        "roe_score":        roe_score,
        "equity_capital_years_available": len(equity_cap),
        "history":          history,
        "rejected":         valuation_status == "Rejected",
        "company_name":     cleaned_data.get("company_name"),
        "industry":         cleaned_data.get("industry"),
        "industry_group":   cleaned_data.get("industry_group"),
    }
