import os
import pandas as pd
from fastapi import APIRouter
from pydantic import BaseModel
from typing import List, Optional

router = APIRouter()

class ScreenerRow(BaseModel):
    ticker: str
    name: str
    current_price: Optional[float]
    ev_ebitda: Optional[float]
    pe: Optional[float]
    industry_pe: Optional[float]
    market_cap: Optional[float]

@router.get("/screener-list", response_model=List[ScreenerRow])
def get_screener_list():
    csv_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "undervalued-and-discounted.csv")
    if not os.path.exists(csv_path):
        return []
    
    try:
        df = pd.read_csv(csv_path)
        # Handle nan values cleanly for JSON
        df = df.where(pd.notnull(df), None)
        
        results = []
        for _, row in df.iterrows():
            nse = str(row['NSE Code']).strip() if pd.notna(row.get('NSE Code')) else None
            bse = str(row['BSE Code']).replace('.0', '').strip() if pd.notna(row.get('BSE Code')) else None
            name = str(row.get('Name', ''))
            
            if nse and nse.lower() not in ['none', 'nan', '']:
                ticker = f"{nse}.NS"
            elif bse and bse.lower() not in ['none', 'nan', '']:
                ticker = f"{bse}.BO"
            else:
                ticker = name # Fallback, unlikely given csv structure
                
            try:
                cp = float(row['Current Price']) if row.get('Current Price') is not None else None
            except: cp = None
            
            try:
                ev = float(row['EVEBITDA']) if row.get('EVEBITDA') is not None else None
            except: ev = None
            
            try:
                pe = float(row['Price to Earning']) if row.get('Price to Earning') is not None else None
            except: pe = None
                
            try:
                ipe = float(row['Industry PE']) if row.get('Industry PE') is not None else None
            except: ipe = None
            
            try:
                mc = float(row['Market Capitalization']) if row.get('Market Capitalization') is not None else None
            except: mc = None
            
            results.append(ScreenerRow(
                ticker=ticker,
                name=name,
                current_price=cp,
                ev_ebitda=ev,
                pe=pe,
                industry_pe=ipe,
                market_cap=mc
            ))
            
        return results
    except Exception as e:
        print(f"Error reading screener list: {e}")
        return []

