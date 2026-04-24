# StockMetric: Professional Trading Terminal

StockMetric is a high-density, professional-grade stock analysis platform. It has evolved from a minimalist evaluation tool into a modular trading terminal that provides deep fundamental insights, strict trend-based analysis, and technical indicators.

## 🚀 Project Vision
To provide a "Screener.in" style analytical depth combined with a "Crypto Exchange" style high-density UI. The application is designed for serious fundamental investors who need to quickly filter through large CSV-based stock lists and perform deep dives into individual company health.

---

## 🛠 Tech Stack
- **Frontend**: Next.js 14+ (App Router), TypeScript, Tailwind CSS (Vanilla CSS for custom components).
- **Backend**: FastAPI (Python), uvicorn.
- **Charts**: Recharts (Interactive Price, RSI, Volume, and Shareholder patterns).
- **Data Integration**:
  - **Fincrux API**: Primary data source for historical P&L and Balance Sheet data.
  - **yfinance**: Supplemental source for Market Overview and granular expense breakdowns (Material/Employee Cost).
  - **Screener.in Web Scraper**: Built-in `html.parser` scraper for quarterly shareholding patterns.

---

## 🧠 Analysis Engine (Scorer Logic)
The core of StockMetric is its strict, rule-based analysis engine, which evaluates stocks across 8 critical financial metrics. It requires a **minimum of 3 completed financial years** (excluding TTM) to generate trend analysis.

### 1. Valuation States
- **Undervalued**: Strong margin of safety (EV/EBITDA and P/E ratios are within favorable ranges).
- **Manual Check**: Requires human qualitative assessment (triggered by partial data or borderline metrics).
- **Rejected**: Overvalued, high risk, or missing critical financial reports.

### 2. Metric Categories
- **Growth**: Multi-year revenue and profit trends.
- **Profitability**: Operating margins and ROE stability.
- **Debt Health**: Debt-to-Equity ratios and Interest Coverage.
- **Shareholding**: Analysis of promoter stakes and institutional changes.

---

## 🛡️ Resiliency & Fallback Architecture
To ensure maximum uptime and reliability, StockMetric implements a hybrid data fetching architecture:

1. **Primary (Fincrux API)**: Serves core historical financials. A global threading lock (`_fincrux_request`) enforces a strict 6.1s delay between calls to perfectly bypass the 10 requests/min rate limit.
2. **Supplemental (yfinance)**: Augments Fincrux data by injecting real-time market data (MAs, RSI, Market Cap) and resolving granular line-items (Material vs Employee costs) that Fincrux aggregates. 
3. **Graceful Degradation**: 
    - If `yfinance` has missing data or lacks naming information, the system safely ignores it and relies purely on Fincrux default values.
    - If Fincrux fails (e.g. timeout, unsupported SME stock), the analysis aborts gracefully with a 400 Bad Request instead of crashing the server.
    - *Note: Alpha Vantage fallback has been entirely removed to prioritize strict data consistency.*

---

## ⚡ Performance Optimizations
- **Global Caching**: Backend implements an in-memory `global_cache` for API and scrape responses to reduce rate-limit consumption and drastically speed up dashboard re-renders.

---

## 🖥 User Interface Evolution
### High-Density Dashboard
- **Panel-Based Layout**: A modular grid system that allows multiple charts and data tables to be visible simultaneously.
- **Global Search & Filter**: Instant filtering across thousands of stocks from the `undervalued-and-discounted.csv` data source.
- **Visual Feedback**: Color-coded performance cards (Green/Yellow/Red) based on the analysis engine's strict outputs.

### Interactive Components
- **Market Info Panel**: Quick stats (Market Cap, P/E, Shares Outstanding, Book Value).
- **Advanced Charts**: Price history overlaid with Moving Averages and separate RSI/Volume panes.
- **Screener Table**: A dense, searchable data grid for rapid stock discovery.

---

## 📁 Directory Structure
```text
StockMetric/
├── backend/            # FastAPI Service
│   ├── routes/         # API Endpoints (analyze, screener)
│   ├── services/       # Core Logic (scorer, analyzer, fincrux_fetcher, yfinance_fetcher, screener_scraper)
│   ├── utils/          # Shared Utilities (cache, technical indicators)
│   └── main.py         # Entry Point
├── frontend/           # Next.js Application
│   ├── app/            # Pages & Global Styles
│   ├── components/     # UI Components (Charts, Tables, Panels)
│   └── next.config.ts  # Performance configuration
└── undervalued-and-discounted.csv # Primary Local Data Source
```

---

## 🚧 Recent Milestones
1. **Fincrux Rate-Limit Handling**: Implemented a global threading lock to successfully pace outgoing requests (6.1s) and prevent 429 API errors.
2. **Hybrid Data Merging**: Successfully patched `fincrux_fetcher.py` to dynamically pull granular Material/Employee costs and live Market Info from `yfinance` seamlessly.
3. **Scraper Resilience**: Migrated `screener_scraper.py` to use Python's native `html.parser`, entirely eliminating C-library (`lxml`) dependency errors.
4. **Engine Calibration**: Lowered the strict analysis requirement from 4 years down to 3 completed years to accommodate Fincrux dropping the "TTM" trailing column.

---

## 📋 Running the Project
- **Backend**: `cd backend && python main.py` (Port 8000)
- **Frontend**: `cd frontend && npm run dev` (Port 3000)
- **Data Configuration**: Ensure your `.env` contains:
  ```env
  FINCRUX_API_KEY=your_key_here
  USE_FINCRUX=true
  USE_MOCK_DATA=false
  ```
