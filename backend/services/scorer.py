"""
scorer.py — Compute final score, rating, and structured explanation.

Max possible score:
  - 8 filters (each 0–1)
  - 1 ROE bonus
  = max 9 points

Rating thresholds:
  7–9  → Strong Buy
  4–6  → Moderate
  0–3  → Weak
"""


MAX_SCORE = 9.0


def score_stock(analysis: dict) -> dict:
    if analysis["rejected"]:
        flags = analysis["valuation_flags"]
        ev_val = flags.get("ev_ebitda_value")
        pe_val = flags.get("pe_value")
        ind_pe = flags.get("industry_pe_value")

        explanation = [
            {"category": "Valuation", "text": f"REJECTED — EV/EBITDA: {ev_val if ev_val else 'N/A'} (range 5–12), PE: {pe_val if pe_val else 'N/A'} vs Industry {ind_pe if ind_pe else 'N/A'}"},
            {"category": "Verdict", "text": "Both valuation checks failed. No further analysis performed."},
        ]

        # Still compute filter scores even if rejected
        filter_results = analysis["filter_results"]
        roe_score = analysis["roe_score"]
        filter_total = sum(f["score"] for f in filter_results) if filter_results else 0
        total_score = filter_total + roe_score

        return {
            "score":       round(total_score, 1),
            "max_score":   MAX_SCORE,
            "rating":      "Weak",
            "explanation": explanation,
        }

    filter_results = analysis["filter_results"]
    roe_score      = analysis["roe_score"]
    filter_total   = sum(f["score"] for f in filter_results)
    total_score    = filter_total + roe_score

    if total_score >= 7:
        rating = "Strong Buy"
    elif total_score >= 4:
        rating = "Moderate"
    else:
        rating = "Weak"

    explanation = _build_explanation(
        analysis["valuation_status"],
        analysis["valuation_flags"],
        filter_results,
        analysis["roe"],
        roe_score,
        total_score,
        rating,
    )

    return {
        "score":       round(total_score, 1),
        "max_score":   MAX_SCORE,
        "rating":      rating,
        "explanation": explanation,
    }


def _build_explanation(
    valuation_status: str,
    flags: dict,
    filters: list,
    roe: float,
    roe_score: int,
    total: float,
    rating: str,
) -> list:
    items = []

    # Valuation
    ev_val = flags.get("ev_ebitda_value")
    pe_val = flags.get("pe_value")
    ind_pe = flags.get("industry_pe_value")
    ev_warning = flags.get("ev_ebitda_warning", False)

    if valuation_status == "Undervalued":
        val_text = f"Passes both checks — EV/EBITDA: {ev_val} (5–12 ✓), PE: {pe_val} < Industry {ind_pe} ✓"
    elif valuation_status == "Manual Check":
        passing = "EV/EBITDA" if flags.get("ev_ebitda_ok") else "PE ratio"
        failing = "PE ratio"  if flags.get("ev_ebitda_ok") else "EV/EBITDA"
        val_text = f"{passing} passes, {failing} fails — manual review recommended"
    else:
        val_text = f"EV/EBITDA: {ev_val if ev_val else 'N/A'} (outside 5–12), PE: {pe_val if pe_val else 'N/A'} vs Industry {ind_pe if ind_pe else 'N/A'}"

    items.append({"category": "Valuation", "text": val_text})

    if ev_warning:
        items.append({"category": "Warning", "text": f"EV/EBITDA of {ev_val} is in the borderline zone (5–6). Exercise caution."})

    # Trend results
    passed  = [f["name"] for f in filters if f["status"] == "pass"]
    failed  = [f["name"] for f in filters if f["status"] == "fail"]

    if passed:
        items.append({"category": "Strong Trends", "text": ", ".join(passed)})
    if failed:
        items.append({"category": "Weak Trends", "text": ", ".join(failed)})

    # ROE
    if roe_score:
        items.append({"category": "ROE", "text": f"{roe:.1f}% — above 15% threshold ✓"})
    else:
        items.append({"category": "ROE", "text": f"{roe:.1f}% — below 15% threshold ✗"})

    # Verdict
    items.append({"category": "Verdict", "text": f"Score: {total:.1f}/{MAX_SCORE:.0f} → {rating}"})

    return items
