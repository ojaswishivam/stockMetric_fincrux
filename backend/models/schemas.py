from pydantic import BaseModel
from typing import Optional, List


class AnalysisRequest(BaseModel):
    ticker: str


class FilterResult(BaseModel):
    name: str
    score: float          # 0, 0.5, or 1
    status: str           # "pass", "fail", "partial"
    values: List[float]   # raw data series (oldest first)
    years: List[str]
    direction: str        # "up", "down", "stable"


class ValuationFlags(BaseModel):
    ev_ebitda_ok: bool
    ev_ebitda_value: Optional[float] = None
    ev_ebitda_warning: bool = False
    pe_ok: bool
    pe_value: Optional[float] = None
    industry_pe_value: Optional[float] = None


class MarketInfo(BaseModel):
    market_cap: Optional[float] = None
    current_price: Optional[float] = None
    shares_outstanding: Optional[float] = None
    book_value: Optional[float] = None
    ma_20: Optional[float] = None
    ma_50: Optional[float] = None
    ma_100: Optional[float] = None
    rsi: Optional[float] = None


class ShareholderPattern(BaseModel):
    quarters: List[str] = []
    promoters: List[str] = []
    fiis: List[str] = []
    diis: List[str] = []
    public: List[str] = []
    num_shareholders: List[str] = []


class PBDataPoint(BaseModel):
    year: str
    pb_ratio: float


class PricePoint(BaseModel):
    date: str
    open: float
    high: float
    low: float
    close: float
    volume: int


class RsiDataPoint(BaseModel):
    date: str
    rsi: float
    volume: int


class ExplanationItem(BaseModel):
    category: str
    text: str


class FullAnalysisResponse(BaseModel):
    ticker: str
    company_name: Optional[str] = None
    industry: Optional[str] = None
    industry_group: Optional[str] = None
    valuation_status: str   # "Undervalued" | "Manual Check" | "Rejected"
    valuation_flags: ValuationFlags
    score: float
    max_score: float
    rating: str             # "Strong Buy" | "Moderate" | "Weak"
    filter_results: List[FilterResult]
    roe: float
    roe_score: float
    equity_capital_years_available: int
    market_info: MarketInfo
    shareholder_pattern: Optional[ShareholderPattern] = None
    pb_history: List[PBDataPoint]
    price_chart: dict[str, List[PricePoint]]  # keys: "1M", "3M", "6M", "1Y", "5Y"
    rsi_history: List[RsiDataPoint]
    explanation: List[ExplanationItem]
