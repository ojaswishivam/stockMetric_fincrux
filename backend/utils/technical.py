"""
Technical indicator calculations: Simple Moving Average (SMA) and RSI.
All functions accept a plain list of floats (chronological, oldest first).
"""
from typing import Optional


def compute_sma(prices: list, window: int) -> Optional[float]:
    """Compute Simple Moving Average over the last `window` prices."""
    if not prices or len(prices) < window:
        return None
    return round(sum(prices[-window:]) / window, 2)


def compute_rsi(prices: list, period: int = 14) -> Optional[float]:
    """
    Compute the Wilder's Smoothed RSI for the given price series.
    Returns None if there isn't enough data.
    """
    if not prices or len(prices) < period + 1:
        return None

    changes = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    gains = [max(c, 0.0) for c in changes]
    losses = [max(-c, 0.0) for c in changes]

    # Seed averages with simple mean over first `period` values
    avg_gain = sum(gains[:period]) / period
    avg_loss = sum(losses[:period]) / period

    # Wilder smoothing for remaining periods
    for i in range(period, len(gains)):
        avg_gain = (avg_gain * (period - 1) + gains[i]) / period
        avg_loss = (avg_loss * (period - 1) + losses[i]) / period

    if avg_loss == 0:
        return 100.0

    rs = avg_gain / avg_loss
    return round(100 - (100 / (1 + rs)), 2)
