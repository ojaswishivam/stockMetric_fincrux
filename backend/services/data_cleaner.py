"""
data_cleaner.py
Map raw API responses to a unified internal data structure.
"""
from utils.technical import compute_sma, compute_rsi


def safe_float(val, default=0.0) -> float:
    try:
        if val in (None, "None", ""):
            return default
        return float(val)
    except (ValueError, TypeError):
        return default


def clean_data(
    income_data: dict,
    balance_data: dict,
    overview_data: dict,
    price_data: dict,
) -> dict:
    """
    Returns a unified cleaned dict with:
      - history: list of per-year dicts (oldest first, up to 5 years)
      - ev_ebitda, pe_ratio, industry_pe
      - market_info: dict with market cap, book value, MAs, RSI, etc.
      - pb_history: list of {year, pb_ratio}
    """
    if "annualReports" not in income_data or "annualReports" not in balance_data:
        raise ValueError(
            "Invalid or missing annual reports. Check the ticker symbol or API limit."
        )

    income_reports = sorted(
        income_data["annualReports"],
        key=lambda x: x.get("fiscalDateEnding", ""),
        reverse=True,
    )
    balance_reports = sorted(
        balance_data["annualReports"],
        key=lambda x: x.get("fiscalDateEnding", ""),
        reverse=True,
    )

    # Build year-level history (chronological after reversal)
    max_years = min(10, len(income_reports), len(balance_reports))
    history = []

    for i in range(max_years):
        inc = income_reports[i]
        bal = balance_reports[i]

        year = inc.get("fiscalDateEnding", "N/A")[:4]

        sales        = safe_float(inc.get("totalRevenue"))
        material_cost = safe_float(inc.get("costOfRevenue"))
        emp_cost     = safe_float(inc.get("operatingExpenses"))
        interest     = safe_float(inc.get("interestExpense"))
        net_profit   = safe_float(inc.get("netIncome"))

        equity       = safe_float(bal.get("totalShareholderEquity"))
        equity_cap   = safe_float(bal.get("commonStock"))
        reserves     = safe_float(bal.get("retainedEarnings"))
        shares_out   = safe_float(bal.get("commonStockSharesOutstanding"), default=1)
        short_debt   = safe_float(bal.get("shortTermDebt"))
        long_debt    = safe_float(bal.get("longTermDebt"))
        borrowings   = short_debt + long_debt

        roe = (net_profit / equity * 100) if equity > 0 else 0.0
        book_value_per_share = (equity / shares_out) if shares_out > 0 else 0.0

        history.append({
            "year":          year,
            "sales":         sales,
            "material_cost": material_cost,
            "emp_cost":      emp_cost,
            "interest":      interest,
            "net_profit":    net_profit,
            "equity_cap":    equity_cap,
            "reserves":      reserves,
            "borrowings":    borrowings,
            "roe":           roe,
            "bvps":          book_value_per_share,
        })

    history.reverse()  # oldest first

    # --------------- valuation metrics ---------------
    ev_ebitda   = safe_float(overview_data.get("EVToEBITDA"))
    pe_ratio    = safe_float(overview_data.get("PERatio"))
    industry_pe = safe_float(overview_data.get("IndustryPERatio"), default=20.0)
    market_cap  = safe_float(overview_data.get("MarketCapitalization"))
    shares_out_ov = safe_float(overview_data.get("SharesOutstanding"))
    book_value  = safe_float(overview_data.get("BookValue"))

    # --------------- technical indicators ---------------
    daily_prices = price_data.get("daily", [])
    current_price = daily_prices[-1] if daily_prices else None

    ma_20  = compute_sma(daily_prices, 20)
    ma_50  = compute_sma(daily_prices, 50)
    ma_100 = compute_sma(daily_prices, 100)
    rsi    = compute_rsi(daily_prices)

    market_info = {
        "market_cap":        market_cap if market_cap else None,
        "current_price":     round(float(current_price), 2) if current_price else None,
        "shares_outstanding": shares_out_ov if shares_out_ov else None,
        "book_value":        book_value if book_value else None,
        "ma_20":             ma_20,
        "ma_50":             ma_50,
        "ma_100":            ma_100,
        "rsi":               rsi,
    }

    # --------------- Price-to-Book history ---------------
    annual_prices = price_data.get("annual", {})
    pb_history = []
    for h in history:
        yr = h["year"]
        price_yr = annual_prices.get(yr)
        if price_yr and h["bvps"] > 0:
            pb_history.append({
                "year": yr,
                "pb_ratio": round(price_yr / h["bvps"], 2),
            })

    return {
        "history":     history,
        "ev_ebitda":   ev_ebitda,
        "pe_ratio":    pe_ratio,
        "industry_pe": industry_pe,
        "market_info": market_info,
        "pb_history":  pb_history,
    }
