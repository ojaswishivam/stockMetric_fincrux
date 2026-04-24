"""
industry_pe.py — Industry/Sector PE averages for Indian stocks.

Based on NSE Nifty sectoral index PE ratios (trailing consolidated).
These are approximate median values and should be updated periodically.
Last updated: April 2025.

Lookup priority:
  1. Match on yfinance `industry` field (most specific)
  2. Fall back to yfinance `sector` field (broader)
  3. Fall back to Nifty 50 market-wide average
"""

# ── Industry-level PE averages ─────────────────────────────
# Keys must match yfinance's `info["industry"]` strings exactly.
INDUSTRY_PE = {
    # Technology
    "Information Technology Services":          25.0,
    "Software - Application":                   28.0,
    "Software - Infrastructure":                28.0,
    "Electronic Components":                    30.0,
    "Semiconductors":                           35.0,
    "Computer Hardware":                        25.0,

    # Financial Services
    "Banks - Regional":                         14.0,
    "Banks - Diversified":                      14.0,
    "Credit Services":                          18.0,
    "Insurance - Life":                         18.0,
    "Insurance - Diversified":                  18.0,
    "Asset Management":                         20.0,
    "Financial Data & Stock Exchanges":         25.0,
    "Capital Markets":                          20.0,

    # Energy
    "Oil & Gas Integrated":                     12.0,
    "Oil & Gas Refining & Marketing":           10.0,
    "Oil & Gas E&P":                            12.0,
    "Thermal Coal":                             10.0,
    "Solar":                                    30.0,

    # Utilities
    "Utilities - Regulated Electric":           18.0,
    "Utilities - Diversified":                  18.0,
    "Utilities - Independent Power Producers":  15.0,
    "Utilities - Renewable":                    25.0,

    # Consumer Defensive (FMCG)
    "Tobacco":                                  22.0,
    "Packaged Foods":                           40.0,
    "Household & Personal Products":            45.0,
    "Beverages - Non-Alcoholic":                45.0,
    "Beverages - Brewers":                      40.0,
    "Farm Products":                            20.0,
    "Food Distribution":                        30.0,

    # Consumer Cyclical
    "Internet Retail":                          80.0,
    "Auto Manufacturers":                       25.0,
    "Auto Parts":                               25.0,
    "Luxury Goods":                             55.0,
    "Specialty Retail":                         35.0,
    "Apparel Manufacturing":                    30.0,
    "Footwear & Accessories":                   40.0,
    "Home Improvement Retail":                  40.0,
    "Restaurants":                              50.0,
    "Furnishings Fixtures & Appliances":        35.0,
    "Textile Manufacturing":                    20.0,
    "Department Stores":                        30.0,

    # Healthcare / Pharma
    "Drug Manufacturers - General":             30.0,
    "Drug Manufacturers - Specialty & Generic": 25.0,
    "Diagnostics & Research":                   35.0,
    "Medical Instruments & Supplies":           35.0,
    "Biotechnology":                            30.0,
    "Health Information Services":              30.0,
    "Pharmaceutical Retailers":                 25.0,
    "Medical Care Facilities":                  35.0,

    # Industrials
    "Engineering & Construction":               25.0,
    "Conglomerates":                            25.0,
    "Specialty Industrial Machinery":           30.0,
    "Aerospace & Defense":                      30.0,
    "Integrated Freight & Logistics":           25.0,
    "Railroads":                                20.0,
    "Industrial Distribution":                  20.0,
    "Farm & Heavy Construction Machinery":      20.0,
    "Building Products & Equipment":            30.0,
    "Electrical Equipment & Parts":             30.0,
    "Pollution & Treatment Controls":           25.0,

    # Basic Materials
    "Other Industrial Metals & Mining":         12.0,
    "Specialty Chemicals":                      30.0,
    "Chemicals":                                20.0,
    "Steel":                                    12.0,
    "Aluminum":                                 12.0,
    "Copper":                                   12.0,
    "Gold":                                     15.0,
    "Building Materials":                       25.0,
    "Cement":                                   25.0,
    "Paper & Paper Products":                   15.0,

    # Communication Services
    "Telecom Services":                         40.0,
    "Entertainment":                            35.0,
    "Internet Content & Information":           40.0,
    "Broadcasting":                             25.0,
    "Advertising Agencies":                     25.0,
    "Publishing":                               20.0,

    # Real Estate
    "Real Estate - Development":                30.0,
    "Real Estate - Diversified":                25.0,
    "Real Estate Services":                     25.0,
    "REIT - Diversified":                       20.0,
}

# ── Sector-level PE averages (broader fallback) ────────────
# Keys must match yfinance's `info["sector"]` strings exactly.
SECTOR_PE = {
    "Technology":               25.0,
    "Financial Services":       16.0,
    "Energy":                   12.0,
    "Utilities":                18.0,
    "Consumer Defensive":       35.0,
    "Consumer Cyclical":        35.0,
    "Healthcare":               30.0,
    "Industrials":              25.0,
    "Basic Materials":          15.0,
    "Communication Services":   35.0,
    "Real Estate":              25.0,
}

# Nifty 50 market-wide trailing PE (ultimate fallback)
MARKET_PE = 22.0


def get_industry_pe(industry: str, sector: str) -> float:
    """
    Returns the industry PE average based on yfinance industry/sector strings.
    Priority: industry match > sector match > market average.
    """
    if industry and industry in INDUSTRY_PE:
        return INDUSTRY_PE[industry]
    if sector and sector in SECTOR_PE:
        return SECTOR_PE[sector]
    return MARKET_PE
