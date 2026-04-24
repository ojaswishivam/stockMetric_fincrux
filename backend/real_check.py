"""
real_check.py — Fetch live financial data via yfinance and run the analysis pipeline.
Usage: python real_check.py TICKER.NS
"""
import sys
import os
import warnings
import pandas as pd

# Ensure UTF-8 output on Windows
if sys.stdout.encoding != 'utf-8':
    sys.stdout.reconfigure(encoding='utf-8')

warnings.filterwarnings("ignore")
os.chdir(os.path.dirname(os.path.abspath(__file__)))

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.analyzer import analyze_stock
from services.scorer import score_stock


def safe(val, default=0.0):
    try:
        if val is None or (isinstance(val, float) and pd.isna(val)):
            return default
        return float(val)
    except Exception:
        return default


def get_row(df: pd.DataFrame, keys: list, col) -> float:
    for k in keys:
        if k in df.index:
            return safe(df.loc[k, col])
    return 0.0


def build_cleaned(ticker_symbol: str) -> dict:
    import yfinance as yf

    print(f"\n{'='*55}")
    print(f"  Fetching: {ticker_symbol}")
    print(f"{'='*55}")

    t = yf.Ticker(ticker_symbol)
    info = t.info

    # ── Financial statements ──────────────────────────────
    try:
        fin = t.financials        # Income statement  (rows=items, cols=dates)
        bal = t.balance_sheet     # Balance sheet
    except Exception as e:
        raise ValueError(f"Could not fetch financials for {ticker_symbol}: {e}")

    if fin is None or fin.empty:
        raise ValueError(f"No income statement data found for {ticker_symbol}")
    if bal is None or bal.empty:
        raise ValueError(f"No balance sheet data found for {ticker_symbol}")

    fin_cols = fin.columns.tolist()   # most recent first
    bal_cols = bal.columns.tolist()

    history = []
    max_years = min(len(fin_cols), len(bal_cols), 5)

    for i in range(max_years):
        fc = fin_cols[i]
        bc = bal_cols[i] if i < len(bal_cols) else None

        year       = str(fc.year)
        sales      = get_row(fin, ["Total Revenue", "Revenue"], fc)
        mat_cost   = get_row(fin, ["Cost Of Revenue", "Cost of Goods Sold"], fc)
        emp_cost   = get_row(fin, ["Selling General Administrative", "Operating Expense",
                                   "Total Operating Expenses"], fc)
        interest   = abs(get_row(fin, ["Interest Expense", "Interest Expense Non Operating"], fc))
        net_profit = get_row(fin, ["Net Income", "Net Income Common Stockholders"], fc)

        if bc is not None:
            equity     = get_row(bal, ["Stockholders Equity", "Total Stockholder Equity",
                                       "Common Stock Equity"], bc)
            equity_cap = get_row(bal, ["Common Stock", "Ordinary Shares Number"], bc)
            reserves   = get_row(bal, ["Retained Earnings", "Retained Earnings Deficit"], bc)
            short_d    = get_row(bal, ["Current Debt", "Short Long Term Debt",
                                       "Short Term Debt And Current Portion Of Long Term Debt"], bc)
            long_d     = get_row(bal, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"], bc)
        else:
            equity = equity_cap = reserves = short_d = long_d = 0.0

        borrowings = short_d + long_d
        roe  = (net_profit / equity * 100) if equity > 0 else 0.0
        shares = safe(info.get("sharesOutstanding", 1)) or 1
        bvps   = equity / shares if shares > 0 else 0.0

        history.append({
            "year":          year,
            "sales":         sales,
            "material_cost": mat_cost,
            "emp_cost":      emp_cost,
            "interest":      interest,
            "net_profit":    net_profit,
            "equity_cap":    equity_cap,
            "reserves":      reserves,
            "borrowings":    borrowings,
            "roe":           roe,
            "bvps":          bvps,
        })

    history.reverse()  # oldest → newest

    # ── Valuation metrics from info ───────────────────────
    ev_ebitda   = safe(info.get("enterpriseToEbitda"), 0.0)
    pe_ratio    = safe(info.get("trailingPE"), 0.0)
    industry_pe = safe(info.get("forwardPE"), pe_ratio * 1.2)  # fwd PE as industry proxy

    print(f"  Years found:    {[h['year'] for h in history]}")
    print(f"  EV/EBITDA:      {ev_ebitda:.2f}")
    print(f"  PE (trailing):  {pe_ratio:.2f}")
    print(f"  Industry PE~:   {industry_pe:.2f}  (using forwardPE as proxy)")

    return {
        "history":     history,
        "ev_ebitda":   ev_ebitda,
        "pe_ratio":    pe_ratio,
        "industry_pe": industry_pe,
    }


def run_analysis(ticker_symbol: str):
    try:
        cleaned  = build_cleaned(ticker_symbol)
        analysis = analyze_stock(cleaned)
        scored   = score_stock(analysis)

        print(f"\n  {'─'*50}")
        print(f"  VALUATION STATUS : {analysis['valuation_status']}")
        flags = analysis["valuation_flags"]
        print(f"    EV/EBITDA ok?  {flags['ev_ebitda_ok']}  (value: {flags.get('ev_ebitda_value')})")
        print(f"    PE ok?         {flags['pe_ok']}  (co: {flags.get('pe_value')} vs ind: {flags.get('industry_pe_value')})")
        print(f"  RATING           : {scored['rating']}")
        print(f"  SCORE            : {scored['score']} / {scored['max_score']}")
        print(f"  ROE              : {analysis['roe']:.2f}%  (pass: {analysis['roe_score'] == 1})")

        if not analysis["rejected"]:
            print(f"\n  {'─'*50}")
            print(f"  FILTER BREAKDOWN:")
            for f in analysis["filter_results"]:
                icon = "✓" if f["status"] == "pass" else ("~" if f["status"] == "partial" else "✗")
                print(f"    {icon}  {f['name']:<20}  {f['status']:<8}  score={f['score']}")

        print(f"\n  EXPLANATION:")
        for line in scored["explanation"].split(". "):
            if line.strip():
                print(f"    • {line.strip()}.")

    except ValueError as e:
        print(f"\n  ERROR: {e}")
    except Exception as e:
        print(f"\n  UNEXPECTED ERROR: {e}")
        import traceback; traceback.print_exc()


# ── Run for both companies ─────────────────────────────────
TICKERS = [
    ("ETERNAL.NS",     "Eternal Ltd (Zomato rebranded)"),
    ("ADANIPOWER.NS",  "Adani Power"),
]

for sym, name in TICKERS:
    print(f"\n\n{'#'*55}")
    print(f"  {name} [{sym}]")
    print(f"{'#'*55}")
    run_analysis(sym)

print("\n\nDone.")
