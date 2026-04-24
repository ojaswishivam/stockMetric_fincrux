import logging
from fastapi import APIRouter, HTTPException
from models.schemas import (
    AnalysisRequest, FullAnalysisResponse,
    FilterResult, ValuationFlags, MarketInfo,
    ShareholderPattern, PBDataPoint, PricePoint, RsiDataPoint, ExplanationItem
)
import os
from dotenv import load_dotenv

load_dotenv(override=True)
USE_FINCRUX = os.getenv("USE_FINCRUX", "false").lower() == "true"

if USE_FINCRUX:
    from services.fincrux_fetcher import fetch_all_data, fetch_scoring_data
else:
    from services.yfinance_fetcher import fetch_all_data, fetch_scoring_data

from services.analyzer import analyze_stock
from services.scorer import score_stock

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/analyze", response_model=FullAnalysisResponse)
def analyze_endpoint(request: AnalysisRequest):
    ticker = request.ticker.strip().upper()
    if not ticker:
        raise HTTPException(status_code=400, detail="Ticker symbol is required.")

    try:
        # 1 & 2 — Fetch and Clean using the unified yfinance fetcher
        data = fetch_all_data(ticker)
        cleaned = data["cleaned"]
        shareholder = data["shareholder"]

        # 3 — Analyse
        analysis = analyze_stock(cleaned)

        # 4 — Score
        scored = score_stock(analysis)

        # 5 — Build response ------------------------------------------------

        # Filter results
        filter_results_out = [
            FilterResult(
                name=f["name"],
                score=f["score"],
                status=f["status"],
                values=f["values"],
                years=f["years"],
                direction=f["direction"],
            )
            for f in analysis.get("filter_results", [])
        ]

        # Valuation flags
        vf = analysis["valuation_flags"]
        val_flags = ValuationFlags(
            ev_ebitda_ok=vf["ev_ebitda_ok"],
            ev_ebitda_value=vf.get("ev_ebitda_value"),
            ev_ebitda_warning=vf.get("ev_ebitda_warning", False),
            pe_ok=vf["pe_ok"],
            pe_value=vf.get("pe_value"),
            industry_pe_value=vf.get("industry_pe_value"),
        )

        # Market info
        mi = cleaned["market_info"]
        market_info_out = MarketInfo(
            market_cap=mi.get("market_cap"),
            current_price=mi.get("current_price"),
            shares_outstanding=mi.get("shares_outstanding"),
            book_value=mi.get("book_value"),
            ma_20=mi.get("ma_20"),
            ma_50=mi.get("ma_50"),
            ma_100=mi.get("ma_100"),
            rsi=mi.get("rsi"),
        )

        # Shareholder pattern
        sh_out = ShareholderPattern(
            quarters=shareholder.get("quarters", []),
            promoters=shareholder.get("promoters", []),
            fiis=shareholder.get("fiis", []),
            diis=shareholder.get("diis", []),
            public=shareholder.get("public", []),
            num_shareholders=shareholder.get("num_shareholders", []),
        )

        # P/B history
        pb_out = [
            PBDataPoint(year=p["year"], pb_ratio=p["pb_ratio"])
            for p in cleaned["pb_history"]
        ]

        # Price Chart (assuming fetch_all_data adds this now)
        price_chart_out = {}
        for tf, pts in cleaned.get("price_chart", {}).items():
            price_chart_out[tf] = [
                PricePoint(
                    date=pt["date"], open=pt["open"],
                    high=pt["high"], low=pt["low"],
                    close=pt["close"], volume=pt["volume"]
                ) for pt in pts
            ]

        # RSI History (assuming fetch_all_data adds this now)
        rsi_hist_out = [
            RsiDataPoint(
                date=r["date"], rsi=r["rsi"], volume=r["volume"]
            ) for r in cleaned.get("rsi_history", [])
        ]

        # Explanation list
        exp_out = [ExplanationItem(category=e["category"], text=e["text"]) for e in scored["explanation"]]

        return FullAnalysisResponse(
            ticker=ticker,
            company_name=analysis.get("company_name"),
            industry=analysis.get("industry"),
            industry_group=analysis.get("industry_group"),
            valuation_status=analysis["valuation_status"],
            valuation_flags=val_flags,
            score=scored["score"],
            max_score=scored["max_score"],
            rating=scored["rating"],
            filter_results=filter_results_out,
            roe=analysis["roe"],
            roe_score=analysis["roe_score"],
            equity_capital_years_available=analysis["equity_capital_years_available"],
            market_info=market_info_out,
            shareholder_pattern=sh_out,
            pb_history=pb_out,
            price_chart=price_chart_out,
            rsi_history=rsi_hist_out,
            explanation=exp_out,
        )

    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.exception(f"Unhandled error analysing {ticker}")
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@router.post("/analyze-score")
def analyze_score_endpoint(request: AnalysisRequest):
    ticker = request.ticker.strip().upper()
    if not ticker:
        raise HTTPException(status_code=400, detail="Ticker symbol is required.")

    try:
        cleaned = fetch_scoring_data(ticker)
        analysis = analyze_stock(cleaned)
        scored = score_stock(analysis)

        return {
            "ticker": ticker,
            "score": scored["score"],
            "max_score": scored["max_score"],
            "rating": scored["rating"],
            "status": "ok",
        }
    except ValueError as e:
        msg = str(e)
        logger.debug(f"Score scan unavailable for {ticker}: {msg}")
        
        # If data is less than 4 years, we return a status that the frontend skips
        if "Insufficient historical data" in msg:
            return {
                "ticker": ticker,
                "status": "insufficient_data",
                "detail": msg
            }

        return {
            "ticker": ticker,
            "score": None,
            "max_score": 9.0,
            "rating": None,
            "status": "manual_check",
            "detail": msg,
        }
    except Exception as e:
        logger.debug(f"Score scan unavailable for {ticker}: {e}")
        return {
            "ticker": ticker,
            "score": None,
            "max_score": 9.0,
            "rating": None,
            "status": "manual_check",
            "detail": "Score scan failed for this ticker.",
        }
