import os
import requests
import logging
from dotenv import load_dotenv
from utils.cache import global_cache

load_dotenv()
logger = logging.getLogger(__name__)

ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "demo")
USE_MOCK_DATA = os.getenv("USE_MOCK_DATA", "true").lower() == "true"

# ---------------------------------------------------------------------------
# Public fetch functions
# ---------------------------------------------------------------------------

def fetch_income_statement(ticker: str) -> dict:
    if USE_MOCK_DATA:
        return _mock_income_statement(ticker)
    return _av_fetch(ticker, "INCOME_STATEMENT", f"income_{ticker}")


def fetch_balance_sheet(ticker: str) -> dict:
    if USE_MOCK_DATA:
        return _mock_balance_sheet(ticker)
    return _av_fetch(ticker, "BALANCE_SHEET", f"balance_{ticker}")


def fetch_company_overview(ticker: str) -> dict:
    if USE_MOCK_DATA:
        return _mock_overview(ticker)
    return _av_fetch(ticker, "OVERVIEW", f"overview_{ticker}")


def fetch_price_data(ticker: str) -> dict:
    """Returns {'daily': [...], 'annual': {'2020': price, ...}}"""
    if USE_MOCK_DATA:
        return _mock_price_data(ticker)

    cache_key = f"price_{ticker}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached

    try:
        import yfinance as yf
        t = yf.Ticker(ticker)

        # Daily prices — last 6 months for MA/RSI
        daily_hist = t.history(period="6mo")
        daily_prices = daily_hist["Close"].tolist() if not daily_hist.empty else []

        # Annual year-end close for P/B history
        annual_hist = t.history(period="10y")
        annual_prices = {}
        if not annual_hist.empty:
            annual_hist.index = annual_hist.index.tz_localize(None) if annual_hist.index.tzinfo else annual_hist.index
            yearly = annual_hist["Close"].resample("YE").last()
            for ts, price in yearly.items():
                annual_prices[str(ts.year)] = round(float(price), 2)

        result = {"daily": daily_prices, "annual": annual_prices}
        global_cache.set(cache_key, result)
        return result

    except Exception as e:
        logger.warning(f"yfinance price fetch failed for {ticker}: {e}")
        return {"daily": [], "annual": {}}


def fetch_shareholder_pattern(ticker: str) -> dict:
    if USE_MOCK_DATA:
        return _mock_shareholder(ticker)

    cache_key = f"shareholder_{ticker}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached

    try:
        import yfinance as yf
        t = yf.Ticker(ticker)
        info = t.info

        promoter_pct = round(float(info.get("heldPercentInsiders", 0)) * 100, 2)
        inst_pct = round(float(info.get("heldPercentInstitutions", 0)) * 100, 2)
        # Treat institutional as FII+DII proxy; split 60/40 when breakdown not available
        fii_pct = round(inst_pct * 0.6, 2)
        dii_pct = round(inst_pct * 0.4, 2)
        public_pct = round(max(0, 100 - promoter_pct - fii_pct - dii_pct), 2)

        result = {
            "promoter_pct": promoter_pct,
            "fii_pct": fii_pct,
            "dii_pct": dii_pct,
            "public_pct": public_pct,
        }
        global_cache.set(cache_key, result)
        return result

    except Exception as e:
        logger.warning(f"Shareholder fetch failed for {ticker}: {e}")
        return {"promoter_pct": 0, "fii_pct": 0, "dii_pct": 0, "public_pct": 100}


# ---------------------------------------------------------------------------
# Alpha Vantage helper
# ---------------------------------------------------------------------------

def _av_fetch(ticker: str, function: str, cache_key: str) -> dict:
    cached = global_cache.get(cache_key)
    if cached:
        return cached
    url = (
        f"https://www.alphavantage.co/query"
        f"?function={function}&symbol={ticker}&apikey={ALPHA_VANTAGE_API_KEY}"
    )
    try:
        resp = requests.get(url, timeout=15)
        data = resp.json()
        global_cache.set(cache_key, data)
        return data
    except Exception as e:
        logger.error(f"Alpha Vantage fetch error ({function}, {ticker}): {e}")
        return {}


# ---------------------------------------------------------------------------
# Mock data — covers all new fields
# ---------------------------------------------------------------------------

# 150 daily closing prices trending from ~98 → ~134 (realistic up-trend)
_MOCK_DAILY_PRICES = [
    98.5, 99.2, 98.8, 100.1, 101.5, 100.8, 102.3, 103.1, 102.7, 104.0,
    105.2, 104.6, 106.1, 107.3, 106.8, 108.2, 109.0, 108.5, 110.3, 111.0,
    110.4, 112.1, 113.2, 112.7, 114.0, 115.1, 114.5, 116.2, 117.0, 116.5,
    115.3, 116.8, 117.9, 117.2, 118.5, 119.6, 118.8, 120.1, 121.2, 120.6,
    119.4, 120.7, 121.9, 121.1, 122.4, 123.5, 122.8, 124.1, 125.2, 124.4,
    123.2, 124.5, 125.7, 124.9, 126.2, 127.3, 126.5, 118.0, 119.3, 120.4,
    119.7, 121.0, 122.2, 121.4, 122.7, 123.8, 123.1, 124.4, 125.5, 124.8,
    123.5, 124.8, 126.0, 125.2, 126.5, 127.6, 126.8, 122.0, 123.3, 124.4,
    123.7, 125.0, 126.2, 125.4, 126.7, 127.8, 127.1, 123.5, 124.8, 125.9,
    125.2, 126.5, 127.6, 126.9, 128.2, 129.3, 128.5, 124.9, 126.2, 127.3,
    126.5, 127.8, 128.9, 128.1, 129.4, 130.5, 129.7, 126.1, 127.4, 128.5,
    127.8, 129.1, 130.2, 129.4, 130.7, 131.8, 131.0, 127.4, 128.7, 129.8,
    129.0, 130.3, 131.4, 130.7, 132.0, 133.1, 132.3, 128.7, 130.0, 131.1,
    130.4, 131.7, 132.8, 132.0, 133.3, 134.4, 133.6, 130.0, 131.3, 132.4,
    131.6, 132.9, 134.0, 133.2, 134.5, 135.6, 134.8, 131.2, 132.5, 133.6,
]


def _mock_income_statement(ticker: str) -> dict:
    # Data chronological: 2019 → 2023 (oldest first in list, sorted desc by AV convention)
    return {
        "symbol": ticker,
        "annualReports": [
            {
                "fiscalDateEnding": "2023-03-31",
                "totalRevenue":        "120000",
                "costOfRevenue":       "52000",   # material cost — going up
                "operatingExpenses":   "21000",   # employee cost — going up
                "interestExpense":     "1400",    # interest — going down
                "netIncome":           "41000",   # net profit — going up
            },
            {
                "fiscalDateEnding": "2022-03-31",
                "totalRevenue":        "108000",
                "costOfRevenue":       "47500",
                "operatingExpenses":   "19200",
                "interestExpense":     "1600",
                "netIncome":           "35500",
            },
            {
                "fiscalDateEnding": "2021-03-31",
                "totalRevenue":        "97000",
                "costOfRevenue":       "42800",
                "operatingExpenses":   "17400",
                "interestExpense":     "1750",
                "netIncome":           "30000",
            },
            {
                "fiscalDateEnding": "2020-03-31",
                "totalRevenue":        "88000",
                "costOfRevenue":       "38500",
                "operatingExpenses":   "15600",
                "interestExpense":     "1900",
                "netIncome":           "25000",
            },
            {
                "fiscalDateEnding": "2019-03-31",
                "totalRevenue":        "79000",
                "costOfRevenue":       "34700",
                "operatingExpenses":   "14100",
                "interestExpense":     "2100",
                "netIncome":           "20000",
            },
        ],
    }


def _mock_balance_sheet(ticker: str) -> dict:
    # commonStock stagnant at 10000 (equity capital — must not change)
    # retainedEarnings going up (reserves)
    # shortTermDebt + longTermDebt going down (borrowings)
    return {
        "symbol": ticker,
        "annualReports": [
            {
                "fiscalDateEnding": "2023-03-31",
                "commonStock":                   "10000",
                "retainedEarnings":              "190000",
                "totalShareholderEquity":        "200000",
                "commonStockSharesOutstanding":  "10000",
                "shortTermDebt":                 "3000",
                "longTermDebt":                  "7500",
            },
            {
                "fiscalDateEnding": "2022-03-31",
                "commonStock":                   "10000",
                "retainedEarnings":              "162000",
                "totalShareholderEquity":        "172000",
                "commonStockSharesOutstanding":  "10000",
                "shortTermDebt":                 "3500",
                "longTermDebt":                  "9000",
            },
            {
                "fiscalDateEnding": "2021-03-31",
                "commonStock":                   "10000",
                "retainedEarnings":              "135000",
                "totalShareholderEquity":        "145000",
                "commonStockSharesOutstanding":  "10000",
                "shortTermDebt":                 "4000",
                "longTermDebt":                  "11000",
            },
            {
                "fiscalDateEnding": "2020-03-31",
                "commonStock":                   "10000",
                "retainedEarnings":              "110000",
                "totalShareholderEquity":        "120000",
                "commonStockSharesOutstanding":  "10000",
                "shortTermDebt":                 "5000",
                "longTermDebt":                  "13000",
            },
            {
                "fiscalDateEnding": "2019-03-31",
                "commonStock":                   "10000",
                "retainedEarnings":              "87000",
                "totalShareholderEquity":        "97000",
                "commonStockSharesOutstanding":  "10000",
                "shortTermDebt":                 "5500",
                "longTermDebt":                  "15500",
            },
        ],
    }


def _mock_overview(ticker: str) -> dict:
    return {
        "Symbol": ticker,
        "MarketCapitalization": "1340000000",
        "SharesOutstanding":    "10000",
        "BookValue":            "20.0",
        "PERatio":              "14.8",
        "EVToEBITDA":           "10.2",
        "IndustryPERatio":      "18.5",
    }


def _mock_price_data(ticker: str) -> dict:
    # Annual year-end prices for P/B ratio (2019-2023)
    annual = {
        "2019": 87.0,
        "2020": 100.0,
        "2021": 114.0,
        "2022": 122.0,
        "2023": 133.6,
    }
    return {"daily": _MOCK_DAILY_PRICES, "annual": annual}


def _mock_shareholder(ticker: str) -> dict:
    return {
        "promoter_pct": 52.4,
        "fii_pct":      18.3,
        "dii_pct":       9.1,
        "public_pct":   20.2,
    }
