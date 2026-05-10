"""Domain constants — tickers, sector map, simulator profiles, benchmark."""
from __future__ import annotations

TICKERS: tuple[str, ...] = (
    "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA",
    "META", "TSLA", "JPM", "GS", "SPY",
)

SECTOR_MAP: dict[str, str] = {
    "AAPL": "Technology",
    "MSFT": "Technology",
    "GOOGL": "Technology",
    "AMZN": "Consumer",
    "NVDA": "Semiconductors",
    "META": "Technology",
    "TSLA": "Auto",
    "JPM": "Financials",
    "GS": "Financials",
    "SPY": "ETF",
}

# SPY is the broad-market benchmark for Beta calculations.
BENCHMARK: str = "SPY"

# Per-symbol starting price + drift (μ) and annualized vol (σ) used by
# the local market simulator. Calibrated against rough historical
# averages so SPY ≠ TSLA — interview-defensible without being claimed
# as "real" data. The simulator is bypassed entirely when
# INGESTION_MODE=alpaca.
SYMBOL_PROFILE: dict[str, dict[str, float]] = {
    "AAPL":  {"price": 195.0, "drift": 0.10, "vol": 0.25},
    "MSFT":  {"price": 410.0, "drift": 0.12, "vol": 0.22},
    "GOOGL": {"price": 175.0, "drift": 0.10, "vol": 0.27},
    "AMZN":  {"price": 185.0, "drift": 0.10, "vol": 0.30},
    "NVDA":  {"price": 880.0, "drift": 0.30, "vol": 0.55},
    "META":  {"price": 510.0, "drift": 0.15, "vol": 0.32},
    "TSLA":  {"price": 240.0, "drift": 0.05, "vol": 0.60},
    "JPM":   {"price": 200.0, "drift": 0.08, "vol": 0.20},
    "GS":    {"price": 470.0, "drift": 0.08, "vol": 0.22},
    "SPY":   {"price": 535.0, "drift": 0.07, "vol": 0.15},
}
