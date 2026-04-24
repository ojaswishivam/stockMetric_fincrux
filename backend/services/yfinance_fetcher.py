import pandas as pd
import yfinance as yf
import logging
import os
import requests
from dotenv import load_dotenv
from utils.cache import global_cache
from utils.technical import compute_sma, compute_rsi
from services.industry_pe import get_industry_pe
from services.screener_scraper import scrape_screener_shareholding

import random
import time

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env"))
logger = logging.getLogger(__name__)
ALPHA_VANTAGE_API_KEY = os.getenv("ALPHA_VANTAGE_API_KEY", "demo")

# --- STEALTH CONFIGURATION ---
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/121.0",
]

def get_stealth_session():
    session = requests.Session()
    session.headers.update({
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
    })
    return session

def jitter():
    """Add a small random delay to avoid burst detection."""
    time.sleep(random.uniform(0.5, 1.5))
# -----------------------------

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


def _ticker_base(ticker_symbol: str) -> str:
    return ticker_symbol.split(".")[0].upper()



def fetch_all_data(ticker_symbol: str) -> dict:
    """
    Fetches all data via yfinance and returns a dictionary combining
    `cleaned` stats and `shareholder_pattern`.
    """
    cache_key = f"yf_full_data_{ticker_symbol}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached

    try:
        jitter()
        t = yf.Ticker(ticker_symbol)
        info = t.info

        if not info or ('longName' not in info and 'shortName' not in info):
            raise ValueError(f"yfinance returned empty info for {ticker_symbol}")

        # 1. Financials
        fin = t.financials
        bal = t.balance_sheet
        
        if fin is None or fin.empty or bal is None or bal.empty:
            raise ValueError(f"Invalid or missing annual reports for {ticker_symbol}")

        fin_cols = fin.columns.tolist()
        bal_cols = bal.columns.tolist()
        max_years = min(len(fin_cols), len(bal_cols), 5)
        history = []

        for i in range(max_years):
            fc = fin_cols[i]
            bc = bal_cols[i] if i < len(bal_cols) else None
            
            year = str(fc.year)
            sales      = get_row(fin, ["Total Revenue", "Revenue"], fc)
            mat_cost   = get_row(fin, ["Cost Of Revenue", "Cost of Goods Sold"], fc)
            emp_cost   = get_row(fin, ["Selling General Administrative", "Operating Expense", "Total Operating Expenses"], fc)
            interest   = abs(get_row(fin, ["Interest Expense", "Interest Expense Non Operating"], fc))
            net_profit = get_row(fin, ["Net Income", "Net Income Common Stockholders"], fc)

            if bc is not None:
                equity     = get_row(bal, ["Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"], bc)
                equity_cap = get_row(bal, ["Common Stock", "Ordinary Shares Number"], bc)
                reserves   = get_row(bal, ["Retained Earnings", "Retained Earnings Deficit"], bc)
                short_d    = get_row(bal, ["Current Debt", "Short Long Term Debt", "Short Term Debt And Current Portion Of Long Term Debt"], bc)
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
        history.reverse()

        # 2. Valuation metrics
        ev_ebitda   = safe(info.get("enterpriseToEbitda"), 0.0)
        pe_ratio    = safe(info.get("trailingPE"), 0.0)
        stock_industry = info.get("industry", "")
        stock_sector   = info.get("sector", "")
        industry_pe    = get_industry_pe(stock_industry, stock_sector)
        
        company_name = info.get("longName") or info.get("shortName", "")
        industry_name = stock_industry
        industry_group_name = stock_sector

        # Override from CSV
        try:
            csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "undervalued-and-discounted.csv")
            if os.path.exists(csv_path):
                df_csv = pd.read_csv(csv_path)
                base_ticker = ticker_symbol.split('.')[0].upper()
                match = None
                if 'NSE Code' in df_csv.columns:
                    match = df_csv[df_csv['NSE Code'].astype(str).str.replace(r'\.0$', '', regex=True).str.upper() == base_ticker]
                if (match is None or match.empty) and 'BSE Code' in df_csv.columns:
                    match = df_csv[df_csv['BSE Code'].astype(str).str.replace(r'\.0$', '', regex=True).str.upper() == base_ticker]
                if (match is None or match.empty) and 'Name' in df_csv.columns:
                    match = df_csv[df_csv['Name'].astype(str).str.upper() == base_ticker]

                if match is not None and not match.empty:
                    row = match.iloc[0]
                    ev_ebitda = safe(row.get('EVEBITDA'), ev_ebitda)
                    industry_pe = safe(row.get('Industry PE'), industry_pe)
                    pe_ratio = safe(row.get('Price to Earning'), pe_ratio)
                    company_name = str(row.get('Name', company_name))
                    industry_name = str(row.get('Industry', industry_name))
                    industry_group_name = str(row.get('Industry Group', industry_group_name))
        except: pass

        market_cap  = safe(info.get("marketCap"))
        shares_out  = safe(info.get("sharesOutstanding"))
        book_value  = safe(info.get("bookValue"))

        # 3. Market Info & Charts
        hist_5y = t.history(period="5y")
        daily_prices = []
        price_chart = {"1M": [], "3M": [], "6M": [], "1Y": [], "5Y": []}
        rsi_history = []
        
        if not hist_5y.empty:
            hist_5y.index = hist_5y.index.tz_localize(None) if hist_5y.index.tzinfo else hist_5y.index
            from datetime import datetime, timedelta
            now = datetime.now()
            for p in ["1M", "3M", "6M", "1Y", "5Y"]:
                days_back = {"1M": 30, "3M": 90, "6M": 180, "1Y": 365, "5Y": 1825}[p]
                cutoff = now - timedelta(days=days_back)
                slice_df = hist_5y.loc[hist_5y.index >= cutoff]
                for date, row in slice_df.iterrows():
                    if pd.isna(row["Close"]): continue
                    price_chart[p].append({
                        "date": date.strftime("%Y-%m-%d"),
                        "open": round(safe(row["Open"]), 2),
                        "high": round(safe(row["High"]), 2),
                        "low": round(safe(row["Low"]), 2),
                        "close": round(safe(row["Close"]), 2),
                        "volume": int(safe(row["Volume"]))
                    })
            
            cutoff_6mo = now - timedelta(days=180)
            hist_6mo = hist_5y.loc[hist_5y.index >= cutoff_6mo]
            daily_prices = [float(p) for p in hist_6mo["Close"].tolist() if pd.notna(p)]
            
            monthly = hist_5y.resample("ME").agg({"Close": "last", "Volume": "sum"}).dropna()
            m_closes = monthly["Close"].tolist()
            m_dates = monthly.index.tolist()
            m_vols = monthly["Volume"].tolist()
            if len(m_closes) > 15:
                for i in range(14, len(m_closes)):
                    slice_closes = m_closes[i-14:i+1]
                    rsi_val = compute_rsi(slice_closes)
                    rsi_history.append({
                        "date": m_dates[i].strftime("%Y-%m-%d"),
                        "rsi": round(rsi_val, 1) if rsi_val else 50.0,
                        "volume": int(m_vols[i])
                    })

        current_price = safe(info.get("currentPrice", info.get("regularMarketPrice", info.get("previousClose"))))
        if not current_price and daily_prices: current_price = daily_prices[-1]
        market_info = {
            "market_cap": market_cap, "current_price": round(float(current_price), 2) if current_price else None,
            "shares_outstanding": shares_out, "book_value": book_value,
            "ma_20": compute_sma(daily_prices, 20), "ma_50": compute_sma(daily_prices, 50),
            "ma_100": compute_sma(daily_prices, 100), "rsi": compute_rsi(daily_prices),
        }

        # 4. PB History
        annual_hist = t.history(period="10y")
        annual_prices = {}
        if not annual_hist.empty:
            annual_hist.index = annual_hist.index.tz_localize(None) if annual_hist.index.tzinfo else annual_hist.index
            yearly = annual_hist["Close"].resample("YE").last()
            for ts, price in yearly.items():
                annual_prices[str(ts.year)] = round(float(price), 2)
        pb_history = []
        for h in history:
            yr = h["year"]
            price_yr = annual_prices.get(yr)
            if price_yr and h["bvps"] > 0:
                pb_history.append({"year": yr, "pb_ratio": round(price_yr / h["bvps"], 2)})

        shareholder = scrape_screener_shareholding(ticker_symbol)

        result = {
            "cleaned": {
                "history": history, "ev_ebitda": ev_ebitda, "pe_ratio": pe_ratio, "industry_pe": industry_pe,
                "market_info": market_info, "pb_history": pb_history, "price_chart": price_chart,
                "rsi_history": rsi_history, "company_name": company_name, "industry": industry_name,
                "industry_group": industry_group_name,
            },
            "shareholder": shareholder
        }
        global_cache.set(cache_key, result)
        return result

    except Exception as e:
        logger.error(f"yfinance full data fetch failed for {ticker_symbol}: {e}")
        raise ValueError(f"Failed to fetch yfinance data for {ticker_symbol}: {e}")


def fetch_scoring_data(ticker_symbol: str) -> dict:
    """
    Fetch only the financial and valuation fields required for scoring.
    """
    cache_key = f"yf_score_data_{ticker_symbol}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached

    ev_ebitda = 0.0
    pe_ratio = 0.0
    industry_pe = 0.0
    company_name = ""
    industry_name = ""
    industry_group_name = ""

    try:
        csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "undervalued-and-discounted.csv")
        if os.path.exists(csv_path):
            df_csv = pd.read_csv(csv_path)
            base_ticker = ticker_symbol.split('.')[0].upper()

            match = None
            if 'NSE Code' in df_csv.columns:
                match = df_csv[df_csv['NSE Code'].astype(str).str.replace(r'\.0$', '', regex=True).str.upper() == base_ticker]
            if (match is None or match.empty) and 'BSE Code' in df_csv.columns:
                match = df_csv[df_csv['BSE Code'].astype(str).str.replace(r'\.0$', '', regex=True).str.upper() == base_ticker]
            if (match is None or match.empty) and 'Name' in df_csv.columns:
                match = df_csv[df_csv['Name'].astype(str).str.upper() == base_ticker]

            if match is not None and not match.empty:
                row = match.iloc[0]
                ev_ebitda = safe(row.get('EVEBITDA'), ev_ebitda)
                industry_pe = safe(row.get('Industry PE'), industry_pe)
                pe_ratio = safe(row.get('Price to Earning'), pe_ratio)
                company_name = str(row.get('Name', company_name))
                industry_name = str(row.get('Industry', industry_name))
                industry_group_name = str(row.get('Industry Group', industry_group_name))
    except: pass

    overrides = {
        "ev_ebitda": ev_ebitda, "pe_ratio": pe_ratio, "industry_pe": industry_pe,
        "company_name": company_name, "industry": industry_name, "industry_group": industry_group_name,
    }

    try:
        jitter()
        t = yf.Ticker(ticker_symbol)
        info = t.info 
        
        fin = t.financials
        bal = t.balance_sheet

        if fin is None or fin.empty or bal is None or bal.empty:
            raise ValueError(f"Missing yfinance reports for {ticker_symbol}")

        fin_cols = fin.columns.tolist()
        bal_cols = bal.columns.tolist()
        max_years = min(len(fin_cols), len(bal_cols), 5)
        history = []

        for i in range(max_years):
            fc = fin_cols[i]
            bc = bal_cols[i] if i < len(bal_cols) else None
            year = str(fc.year)
            sales      = get_row(fin, ["Total Revenue", "Revenue"], fc)
            mat_cost   = get_row(fin, ["Cost Of Revenue", "Cost of Goods Sold"], fc)
            emp_cost   = get_row(fin, ["Selling General Administrative", "Operating Expense", "Total Operating Expenses"], fc)
            interest   = abs(get_row(fin, ["Interest Expense", "Interest Expense Non Operating"], fc))
            net_profit = get_row(fin, ["Net Income", "Net Income Common Stockholders"], fc)

            if bc is not None:
                equity     = get_row(bal, ["Stockholders Equity", "Total Stockholder Equity", "Common Stock Equity"], bc)
                equity_cap = get_row(bal, ["Common Stock", "Ordinary Shares Number"], bc)
                reserves   = get_row(bal, ["Retained Earnings", "Retained Earnings Deficit"], bc)
                short_d    = get_row(bal, ["Current Debt", "Short Long Term Debt", "Short Term Debt And Current Portion Of Long Term Debt"], bc)
                long_d     = get_row(bal, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"], bc)
            else:
                equity = equity_cap = reserves = short_d = long_d = 0.0

            borrowings = short_d + long_d
            roe = (net_profit / equity * 100) if equity > 0 else 0.0

            history.append({
                "year": year, "sales": sales, "material_cost": mat_cost, "emp_cost": emp_cost,
                "interest": interest, "net_profit": net_profit, "equity_cap": equity_cap,
                "reserves": reserves, "borrowings": borrowings, "roe": roe, "bvps": 0.0,
            })

        history.reverse()

        result = {
            "history": history, "ev_ebitda": ev_ebitda, "pe_ratio": pe_ratio, "industry_pe": industry_pe,
            "company_name": company_name, "industry": industry_name, "industry_group": industry_group_name,
        }
        global_cache.set(cache_key, result)
        return result

    except Exception as e:
        logger.error(f"yfinance scoring fetch failed for {ticker_symbol}: {e}")
        raise ValueError(f"yfinance scoring fetch failed for {ticker_symbol}: {e}")
