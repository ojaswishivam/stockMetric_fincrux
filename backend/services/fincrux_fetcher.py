import requests
import logging
import os
import time
import threading
from dotenv import load_dotenv
from utils.cache import global_cache

load_dotenv(override=True)
logger = logging.getLogger(__name__)

FINCRUX_API_KEY = os.getenv("FINCRUX_API_KEY")
BASE_URL = "https://api.fincrux.org/api"

_fincrux_lock = threading.Lock()
_last_request_time = 0.0

def _fincrux_request(endpoint: str, params: dict = None) -> dict:
    global _last_request_time
    if not FINCRUX_API_KEY:
        logger.error("FINCRUX_API_KEY not found in environment")
        return {}
    
    if params is None:
        params = {}
    params["api_key"] = FINCRUX_API_KEY
    
    # Ensure no double slashes except after https:
    endpoint = endpoint.lstrip('/')
    url = f"{BASE_URL}/{endpoint}"
    
    with _fincrux_lock:
        now = time.time()
        elapsed = now - _last_request_time
        # Premium Plus Plan limit: 10 requests per minute
        # We enforce a strict 6.1 second delay between any two requests globally
        if elapsed < 6.1:
            time.sleep(6.1 - elapsed)
            
        try:
            response = requests.get(url, params=params, timeout=15)
            _last_request_time = time.time()
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            if response.status_code == 429:
                err_msg = "Fincrux API Rate Limit Exceeded."
                try:
                    body = response.json()
                    if "message" in body:
                        err_msg += f" Details: {body['message']}"
                except:
                    pass
                logger.error(err_msg)
                raise ValueError(err_msg)
            logger.error(f"Fincrux API HTTP error ({endpoint}): {e}")
            return {}
        except Exception as e:
            logger.error(f"Fincrux API error ({endpoint}): {e}")
            return {}

def _clean_symbol(symbol: str) -> str:
    return symbol.split(".")[0].upper()

def fetch_company_details(symbol: str) -> dict:
    clean_sym = _clean_symbol(symbol)
    cache_key = f"fincrux_details_{clean_sym}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached
    
    data = _fincrux_request(f"search/{clean_sym}")
    if data:
        global_cache.set(cache_key, data)
    return data

def fetch_financials(symbol: str) -> dict:
    clean_sym = _clean_symbol(symbol)
    cache_key = f"fincrux_financials_{clean_sym}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached
    
    data = _fincrux_request(f"financials/{clean_sym}")
    if data:
        global_cache.set(cache_key, data)
    return data

def fetch_historicals(symbol: str) -> dict:
    clean_sym = _clean_symbol(symbol)
    cache_key = f"fincrux_historicals_{clean_sym}"
    cached = global_cache.get(cache_key)
    if cached:
        return cached
    
    data = _fincrux_request(f"historicals/{clean_sym}")
    if data:
        global_cache.set(cache_key, data)
    return data

import pandas as pd
from utils.technical import compute_sma, compute_rsi
from datetime import datetime, timedelta

def safe_float(val, default=0.0):
    try:
        if isinstance(val, str):
            val = val.replace(',', '').replace('%', '')
        return float(val) if val else default
    except (ValueError, TypeError):
        return default

def map_fincrux_to_stockmetric(symbol: str) -> dict:
    """
    Combines Fincrux data and maps it to the format expected by StockMetric.
    """
    try:
        from services.yfinance_fetcher import fetch_all_data as yf_fetch
        yf_data = yf_fetch(symbol)
        yf_cleaned = yf_data.get("cleaned", {})
        yf_market_info = yf_cleaned.get("market_info", {})
        yf_history = yf_cleaned.get("history", [])
    except Exception as e:
        logger.error(f"Failed to fetch yfinance data for {symbol}: {e}")
        yf_market_info = {}
        yf_history = []

    details_raw = fetch_company_details(symbol)
    financials_raw = fetch_financials(symbol)
    historicals_raw = fetch_historicals(symbol)
    
    # 1. Process Details ----------------------------------------------------
    details = details_raw.get("data", {}) if "data" in details_raw else details_raw
    
    company_name = details.get("company_name", symbol)
    industry = details.get("industry", "")
    sector = details.get("sector", "")
    
    market_info = {
        "market_cap": safe_float(details.get("market_cap")),
        "current_price": safe_float(details.get("current_price")),
        "shares_outstanding": safe_float(details.get("market_cap", 1)) / safe_float(details.get("current_price", 1)) if safe_float(details.get("current_price", 0)) > 0 else 0,
        "book_value": safe_float(details.get("book_value")),
        "ma_20": 0, "ma_50": 0, "ma_100": 0, "rsi": 50,
    }
    
    # 2. Process Historicals (for Charts & Technicals) -----------------------
    hist_list = historicals_raw.get("historicals", []) if isinstance(historicals_raw, dict) else []
    
    price_chart = {"1M": [], "3M": [], "6M": [], "1Y": [], "5Y": []}
    rsi_history = []
    daily_prices = []
    
    if hist_list:
        hist_list.sort(key=lambda x: x.get("time", ""))
        daily_prices = [safe_float(h.get("close")) for h in hist_list]
        
        market_info["ma_20"] = compute_sma(daily_prices, 20)
        market_info["ma_50"] = compute_sma(daily_prices, 50)
        market_info["ma_100"] = compute_sma(daily_prices, 100)
        market_info["rsi"] = compute_rsi(daily_prices)
        
    if yf_market_info:
        market_info.update(yf_market_info)
        
        now = datetime.now()
        for h in hist_list:
            try:
                date_str = h.get("time", "")
                date_dt = datetime.strptime(date_str, "%Y-%m-%d")
                price_point = {
                    "date": date_str,
                    "open": safe_float(h.get("open")),
                    "high": safe_float(h.get("high")),
                    "low": safe_float(h.get("low")),
                    "close": safe_float(h.get("close")),
                    "volume": safe_float(h.get("volume"))
                }
                
                days_diff = (now - date_dt).days
                if days_diff <= 30: price_chart["1M"].append(price_point)
                if days_diff <= 90: price_chart["3M"].append(price_point)
                if days_diff <= 180: price_chart["6M"].append(price_point)
                if days_diff <= 365: price_chart["1Y"].append(price_point)
                if days_diff <= 1825: price_chart["5Y"].append(price_point)
            except: continue

    # 3. Process Financials -------------------------------------------------
    fin_data = financials_raw.get("data", {}) if "data" in financials_raw else financials_raw
    
    pl_data = fin_data.get("profit_and_loss", [])
    bs_data = fin_data.get("balance_sheet", [])
    sh_data = fin_data.get("shareholding_quarterly", [])
    if not sh_data:
        sh_data = fin_data.get("shareholding_yearly", [])
    
    pl_map = {row[0]: row[1:] for row in pl_data if row}
    bs_map = {row[0]: row[1:] for row in bs_data if row}
    sh_map = {row[0]: row[1:] for row in sh_data if row}
    
    pl_years = pl_map.get("Category", [])
    bs_years = bs_map.get("Category", [])
    sh_quarters = sh_map.get("Category", [])
    
    history = []
    pb_history = []
    
    # Process P&L and Balance Sheet (match by year, taking last 5 if possible)
    # Filter out TTM
    valid_years = [y for y in pl_years if y != "TTM"]
    # Take up to last 5 valid years
    target_years = valid_years[-5:] if len(valid_years) >= 5 else valid_years
    
    for year in target_years:
        try:
            pl_idx = pl_years.index(year)
            
            # Find matching balance sheet year (e.g. "Mar 2023" might match "Mar 2023" or "Sep 2023")
            bs_idx = -1
            if year in bs_years:
                bs_idx = bs_years.index(year)
            
            sales = safe_float(pl_map.get("Sales", [])[pl_idx] if pl_idx < len(pl_map.get("Sales", [])) else 0)
            expenses = safe_float(pl_map.get("Expenses", [])[pl_idx] if pl_idx < len(pl_map.get("Expenses", [])) else 0)
            interest = safe_float(pl_map.get("Interest", [])[pl_idx] if pl_idx < len(pl_map.get("Interest", [])) else 0)
            net_profit = safe_float(pl_map.get("Net Profit", [])[pl_idx] if pl_idx < len(pl_map.get("Net Profit", [])) else 0)
            
            equity_cap = 0
            reserves = 0
            borrowings = 0
            
            if bs_idx != -1:
                equity_cap = safe_float(bs_map.get("Equity Capital", [])[bs_idx] if bs_idx < len(bs_map.get("Equity Capital", [])) else 0)
                reserves = safe_float(bs_map.get("Reserves", [])[bs_idx] if bs_idx < len(bs_map.get("Reserves", [])) else 0)
                borrowings = safe_float(bs_map.get("Borrowings", [])[bs_idx] if bs_idx < len(bs_map.get("Borrowings", [])) else 0)
                
            equity = equity_cap + reserves
            roe = (net_profit / equity * 100) if equity > 0 else 0
            shares = market_info.get("shares_outstanding", 0)
            bvps = (equity / shares) if shares > 0 else 0
            
            yf_mat = 0.0
            yf_emp = 0.0
            for yh in yf_history:
                if yh["year"] in year:
                    yf_mat = yh.get("material_cost", 0.0)
                    yf_emp = yh.get("emp_cost", 0.0)
                    break

            history.append({
                "year": year,
                "sales": sales,
                "material_cost": yf_mat if yf_mat > 0 else expenses, 
                "emp_cost": yf_emp,
                "interest": interest,
                "net_profit": net_profit,
                "equity_cap": equity_cap,
                "reserves": reserves,
                "borrowings": borrowings,
                "roe": roe,
                "bvps": bvps,
            })
            
            # Simplified PB logic
            if bvps > 0 and market_info["current_price"] > 0:
                 pb_history.append({"year": year, "pb_ratio": market_info["current_price"] / bvps}) # Very rough approximation

        except ValueError:
            continue
            
    # Process Shareholding
    shareholder = {
        "quarters": [], "promoters": [], "fiis": [], "diis": [], "public": []
    }
    
    if sh_quarters:
        target_sh_quarters = sh_quarters[-5:] if len(sh_quarters) >= 5 else sh_quarters
        for q in target_sh_quarters:
            try:
                q_idx = sh_quarters.index(q)
                shareholder["quarters"].append(str(q))
                shareholder["promoters"].append(str(safe_float(sh_map.get("Promoters", [])[q_idx] if q_idx < len(sh_map.get("Promoters", [])) else 0)))
                shareholder["fiis"].append(str(safe_float(sh_map.get("FIIs", [])[q_idx] if q_idx < len(sh_map.get("FIIs", [])) else 0)))
                shareholder["diis"].append(str(safe_float(sh_map.get("DIIs", [])[q_idx] if q_idx < len(sh_map.get("DIIs", [])) else 0)))
                shareholder["public"].append(str(safe_float(sh_map.get("Public", [])[q_idx] if q_idx < len(sh_map.get("Public", [])) else 0)))
            except ValueError:
                continue

    ev_ebitda = safe_float(details.get("ev_ebitda", details.get("pe_ratio", 15.0)))
    pe_ratio = safe_float(details.get("pe_ratio", 0))
    industry_pe = safe_float(details.get("industry_pe", 20.0))
    
    # Override from CSV
    try:
        csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "undervalued-and-discounted.csv")
        if os.path.exists(csv_path):
            df_csv = pd.read_csv(csv_path)
            base_ticker = symbol.split('.')[0].upper()
            match = None
            if 'NSE Code' in df_csv.columns:
                match = df_csv[df_csv['NSE Code'].astype(str).str.replace(r'\.0$', '', regex=True).str.upper() == base_ticker]
            if (match is None or match.empty) and 'BSE Code' in df_csv.columns:
                match = df_csv[df_csv['BSE Code'].astype(str).str.replace(r'\.0$', '', regex=True).str.upper() == base_ticker]
            if (match is None or match.empty) and 'Name' in df_csv.columns:
                match = df_csv[df_csv['Name'].astype(str).str.upper() == base_ticker]

            if match is not None and not match.empty:
                row = match.iloc[0]
                ev_ebitda = safe_float(row.get('EVEBITDA', ev_ebitda))
                industry_pe = safe_float(row.get('Industry PE', industry_pe))
                pe_ratio = safe_float(row.get('Price to Earning', pe_ratio))
                company_name = str(row.get('Name', company_name))
                industry = str(row.get('Industry', industry))
                sector = str(row.get('Industry Group', sector))
    except Exception as e:
        logger.warning(f"Failed to override from CSV in fincrux_fetcher: {e}")

    return {
        "cleaned": {
            "history": history,
            "ev_ebitda": ev_ebitda,
            "pe_ratio": pe_ratio,
            "industry_pe": industry_pe,
            "market_info": market_info,
            "pb_history": pb_history,
            "price_chart": price_chart,
            "rsi_history": rsi_history,
            "company_name": company_name,
            "industry": industry,
            "industry_group": sector,
        },
        "shareholder": shareholder
    }


def fetch_all_data(symbol: str) -> dict:
    """
    Unified entry point for StockMetric analysis.
    """
    return map_fincrux_to_stockmetric(symbol)

def fetch_scoring_data(symbol: str) -> dict:
    """
    Minimal data for scoring.
    """
    data = fetch_all_data(symbol)
    return data["cleaned"]
