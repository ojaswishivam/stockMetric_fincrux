import requests
from bs4 import BeautifulSoup
import logging

logger = logging.getLogger(__name__)

def scrape_screener_shareholding(ticker: str) -> dict:
    """
    Scrape Screener.in for historical quarterly shareholding pattern.
    Requires NSE/BSE ticker without the Yahoo Finance suffix (.NS / .BO).
    """
    clean_ticker = ticker.split(".")[0].upper()
    url = f"https://www.screener.in/company/{clean_ticker}/consolidated/"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    }

    empty_pattern = {
        "quarters": [], "promoters": [], "fiis": [], 
        "diis": [], "public": [], "num_shareholders": []
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        soup = BeautifulSoup(response.content, 'html.parser')

        shareholding_section = soup.find('section', id='shareholding')
        if not shareholding_section:
            # Fallback to standalone standalone if consolidated not found
            url = f"https://www.screener.in/company/{clean_ticker}/"
            response = requests.get(url, headers=headers, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')
            shareholding_section = soup.find('section', id='shareholding')
            
        if not shareholding_section:
            logger.warning(f"No shareholding section found for {ticker} on Screener.")
            return empty_pattern

        table = shareholding_section.find('table')
        if not table:
            return empty_pattern

        # Extract headers (Quarters)
        headers_row = table.find('thead').find_all('th')
        quarters = [th.text.strip() for th in headers_row[1:]]  # exclude empty first column

        # Extract rows
        rows = table.find('tbody').find_all('tr')
        
        promoters = []
        fiis = []
        diis = []
        public = []
        num_shareholders = []

        for row in rows:
            cols = row.find_all('td')
            if not cols:
                continue
            
            label = cols[0].text.strip().lower()
            values = [col.text.strip() for col in cols[1:]]

            if "promoters" in label:
                promoters = values
            elif "fiis" in label:
                fiis = values
            elif "diis" in label:
                diis = values
            elif "public" in label:
                public = values
            elif "no. of shareholders" in label:
                num_shareholders = values
        
        # Ensure array lengths match quarters length
        length = len(quarters)
        def pad(arr):
            return arr + ["-"] * (length - len(arr)) if len(arr) < length else arr

        return {
            "quarters": quarters,
            "promoters": pad(promoters),
            "fiis": pad(fiis),
            "diis": pad(diis),
            "public": pad(public),
            "num_shareholders": pad(num_shareholders)
        }

    except Exception as e:
        logger.error(f"Failed to scrape Screener.in for {ticker}: {str(e)}")
        return empty_pattern
