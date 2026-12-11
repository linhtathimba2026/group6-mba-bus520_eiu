"""Centralized portfolio configuration and visual theme constants.

All dashboard modules import approved portfolio weights, capital allocations,
risk parameters, and color tokens from this single source of truth.
"""

from typing import Dict, List

# ==============================================================================
# APPLICATION METADATA
# ==============================================================================
PROJECT_NAME: str = "Group 6 - Investment Portfolio Dashboard"
MAIN_HEADER: str = "Vietnam Equity Investment Portfolio Dashboard"
SUBTITLE: str = "A Data-Driven Investment Strategy for a Moderate-Risk Investor"

NAV_ITEMS: List[str] = [
    "01 – CLIENT PROFILE",
    "02 – MARKET & COMPANY ANALYSIS",
    "03 – PORTFOLIO OPTIMIZATION",
    "04 – PORTFOLIO MONITORING",
]

# ==============================================================================
# DESIGN PALETTE
# ==============================================================================
COLORS: Dict[str, str] = {
    "white": "#FFFFFF",
    "soft_peach": "#F4D9CD",
    "terracotta": "#E17B5E",
    "sage_green": "#81AFA0",
    "navy_blue": "#3C415B",
    "bg_tint": "#FAF8F7",
    "border_subtle": "#ECE6E3",
    "text_muted": "#6B7085",
}

ASSET_COLORS: Dict[str, str] = {
    "DHG": "#3C415B",       # Navy Blue
    "BMP": "#E17B5E",       # Terracotta
    "GMD": "#81AFA0",       # Sage Green
    "VN-INDEX": "#9AA0B4",  # Slate Neutral
}

# ==============================================================================
# APPROVED PORTFOLIO MANDATE & ALLOCATION (STANDARDIZED ACROSS ALL PAGES)
# ==============================================================================
TICKERS: List[str] = ["DHG", "BMP", "GMD"]

ASSET_METADATA: Dict[str, Dict[str, str]] = {
    "DHG": {
        "name": "DHG Pharmaceutical JSC",
        "sector": "Pharmaceuticals & Healthcare",
        "exchange": "HOSE",
        "role": "Core Defensive Anchor",
    },
    "BMP": {
        "name": "Binh Minh Plastics JSC",
        "sector": "Building Materials & Industrial Plastics",
        "exchange": "HOSE",
        "role": "High-Margin Cash Compounder",
    },
    "GMD": {
        "name": "Gemadept Corporation",
        "sector": "Port Operations & Logistics",
        "exchange": "HOSE",
        "role": "Cyclical Trade & Growth Satellite",
    },
}

# Full-precision approved weights summing to exactly 1.000 (100.0%)
APPROVED_WEIGHTS: Dict[str, float] = {
    "DHG": 0.587,
    "BMP": 0.232,
    "GMD": 0.181,
}

INITIAL_CAPITAL_VND: int = 5_000_000_000  # VND 5 Billion

APPROVED_ALLOCATION_VND: Dict[str, int] = {
    "DHG": 2_935_000_000,
    "BMP": 1_160_000_000,
    "GMD": 905_000_000,
}

# Mandate & Risk Parameters
HORIZON_YEARS: int = 5
TARGET_ANNUAL_RETURN: float = 0.11       # 11.0% required / target annualized return
RISK_PROFILE: str = "Moderate"
RISK_FREE_RATE_ANNUAL: float = 0.055     # 5.5% VietinBank deposit rate
TRADING_DAYS_PER_YEAR: int = 252

# Stop-loss drawdown thresholds from entry price (26/10/2026)
STOP_LOSS_THRESHOLDS: Dict[str, float] = {
    "DHG": -0.10,
    "BMP": -0.10,
    "GMD": -0.15,
}

# Integrity assertions executed at import time
assert round(sum(APPROVED_WEIGHTS.values()), 10) == 1.0, "Approved weights must equal 100%."
assert sum(APPROVED_ALLOCATION_VND.values()) == INITIAL_CAPITAL_VND, "Allocated capital must equal VND 5B."


def format_pct(value: float) -> str:
    """Display weights and percentages consistently to one decimal place."""
    return f"{value * 100:.1f}%"


def format_vnd(amount: float) -> str:
    """Format VND integer/float currency cleanly."""
    return f"VND {amount:,.0f}"


def format_vnd_bn(amount: float) -> str:
    """Format VND amount in billions to three decimal places."""
    return f"VND {amount / 1e9:,.3f}B"