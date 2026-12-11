"""Section 03 – Interactive Markowitz Portfolio Optimization Dashboard.

Single source of truth: DHG_BMP_GMD_Markowitz_PV.xlsx ('Efficient Frontier' sheet).
Supports real-time portfolio weight rebalancing (DHG, BMP, GMD summing to 100%)
and dynamically updates Expected Return, Portfolio Variance, Standard Deviation,
Present Value (discounted at 11%), Projected Portfolio Value at Year 5,
Comparison & Allocation tables, a 2x2 visualization grid, and isolated
Historical Stock Price Comparison & Model Inputs tabs.
"""

from datetime import date
import html
from typing import Dict, List, Tuple
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from data_loader import (
    APPROVED_WEIGHTS,
    TICKERS,
    TRADING_DAYS_PER_YEAR,
    compute_portfolio_markowitz_pv,
    load_markowitz_frontier,
    load_markowitz_historical_prices,
)

# -----------------------------------------------------------------------------
# Domain Metadata & Institutional Palette
# -----------------------------------------------------------------------------
STOCK_UNIVERSE: List[Dict[str, str]] = [
    {
        "ticker": "DHG",
        "company": "DHG Pharmaceutical",
        "industry": "Healthcare & Pharmaceuticals",
        "color": "#1B4F72",  # Dark blue
    },
    {
        "ticker": "BMP",
        "company": "Binh Minh Plastics",
        "industry": "Construction Materials",
        "color": "#0D9488",  # Teal
    },
    {
        "ticker": "GMD",
        "company": "Gemadept Corp.",
        "industry": "Logistics",
        "color": "#D97706",  # Orange
    },
]

COLOR_MAP: Dict[str, str] = {item["ticker"]: item["color"] for item in STOCK_UNIVERSE}
ORIG_COLOR = "#1B4F72"      # Dark blue
USER_COLOR = "#D97706"      # Orange
FRONTIER_COLOR = "#0F766E"  # Dark teal
GMVP_COLOR = "#115E59"      # Deep teal-green

DEFAULT_PCT_WEIGHTS: Dict[str, float] = {
    "DHG": round(APPROVED_WEIGHTS["DHG"] * 100.0, 2),
    "BMP": round(APPROVED_WEIGHTS["BMP"] * 100.0, 2),
    "GMD": round(APPROVED_WEIGHTS["GMD"] * 100.0, 2),
}

STATE_KEYS: Dict[str, str] = {
    "DHG": "sec03_w_dhg",
    "BMP": "sec03_w_bmp",
    "GMD": "sec03_w_gmd",
}
PREV_KEY = "sec03_prev_weights"


# -----------------------------------------------------------------------------
# Controlled Session State & Automatic 100% Proportional Rebalancing Logic
# -----------------------------------------------------------------------------
def _init_weight_state() -> None:
    """Initialize interactive portfolio weights to the Original Markowitz benchmark."""
    if PREV_KEY not in st.session_state:
        st.session_state[PREV_KEY] = dict(DEFAULT_PCT_WEIGHTS)
    for ticker in TICKERS:
        key = STATE_KEYS[ticker]
        if key not in st.session_state:
            st.session_state[key] = DEFAULT_PCT_WEIGHTS[ticker]


def _on_weight_slider_change(changed_ticker: str) -> None:
    """Automatically rebalance the other two weights proportionally to 100.0%."""
    prev = st.session_state.get(PREV_KEY, dict(DEFAULT_PCT_WEIGHTS))
    raw_new = float(st.session_state[STATE_KEYS[changed_ticker]])
    new_val = round(min(max(raw_new, 0.0), 100.0), 2)
    remaining = round(100.0 - new_val, 2)

    others = [t for t in TICKERS if t != changed_ticker]
    t_a, t_b = others[0], others[1]

    if remaining <= 0.0:
        w_a, w_b = 0.0, 0.0
        new_val = 100.0
    else:
        prev_a = max(float(prev.get(t_a, 0.0)), 0.0)
        prev_b = max(float(prev.get(t_b, 0.0)), 0.0)
        prev_sum = prev_a + prev_b
        if prev_sum > 1e-6:
            w_a = round(remaining * (prev_a / prev_sum), 2)
            w_a = min(max(w_a, 0.0), remaining)
            w_b = round(remaining - w_a, 2)
        else:
            w_a = round(remaining / 2.0, 2)
            w_b = round(remaining - w_a, 2)

    updated = {
        changed_ticker: new_val,
        t_a: w_a,
        t_b: w_b,
    }
    for t in TICKERS:
        st.session_state[STATE_KEYS[t]] = updated[t]
    st.session_state[PREV_KEY] = dict(updated)


def _reset_to_original_weights() -> None:
    """Reset sliders to the fixed Original Markowitz Portfolio weights."""
    for ticker in TICKERS:
        st.session_state[STATE_KEYS[ticker]] = DEFAULT_PCT_WEIGHTS[ticker]
    st.session_state[PREV_KEY] = dict(DEFAULT_PCT_WEIGHTS)


def _get_current_weights_decimal() -> Dict[str, float]:
    """Return normalized decimal weights summing strictly to 1.0."""
    raw = {t: float(st.session_state[STATE_KEYS[t]]) for t in TICKERS}
    total = sum(raw.values())
    if total <= 0.0:
        return dict(APPROVED_WEIGHTS)
    return {t: raw[t] / total for t in TICKERS}


# -----------------------------------------------------------------------------
# Formatting Helpers
# -----------------------------------------------------------------------------
def _fmt_pct(val: float, decimals: int = 2, signed: bool = False) -> str:
    pct = val * 100.0
    if signed:
        if abs(pct) < 5e-4:
            return f"0.{'0' * decimals}%"
        return f"{pct:+.{decimals}f}%"
    return f"{pct:.{decimals}f}%"


def _fmt_pp(val: float, decimals: int = 2) -> str:
    pp = val * 100.0
    if abs(pp) < 5e-4:
        return f"0.{'0' * decimals} pp"
    return f"{pp:+.{decimals}f} pp"


def _fmt_vnd_bn(val_bn: float, decimals: int = 2, signed: bool = False) -> str:
    if signed:
        if abs(val_bn) < 5e-4:
            return f"VND 0.{'0' * decimals} bn"
        sign = "+" if val_bn > 0 else "-"
        return f"{sign}VND {abs(val_bn):,.{decimals}f} bn"
    return f"VND {val_bn:,.{decimals}f} bn"


def _fmt_full_vnd(val_vnd: float) -> str:
    return f"VND {val_vnd:,.0f}"


def _delta_badge_color(diff: float, higher_is_better: bool) -> str:
    if abs(diff) < 1e-6:
        return "#64748B"
    favorable = (diff > 0) if higher_is_better else (diff < 0)
    return "#15803D" if favorable else "#B91C1C"


# -----------------------------------------------------------------------------
# Scoped Dashboard & Date Input Styling
# -----------------------------------------------------------------------------
def _inject_dashboard_styles() -> None:
    """Apply institutional dashboard styles and scoped st.date_input styling."""
    st.markdown(
        """
        <style>
        .sec03-header {
            background: linear-gradient(90deg, #0F2942 0%, #1B4F72 100%);
            color: #FFFFFF;
            padding: 16px 22px;
            border-radius: 10px;
            margin-bottom: 14px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            box-shadow: 0 2px 6px rgba(15, 41, 66, 0.14);
        }
        .sec03-title {
            font-size: 20px;
            font-weight: 800;
            letter-spacing: 0.35px;
            margin: 0;
            color: #FFFFFF;
        }
        .sec03-sub {
            font-size: 13px;
            color: #DBEAFE;
            margin: 3px 0 0 0;
        }
        .sec03-pills {
            display: flex;
            flex-wrap: wrap;
            gap: 7px;
        }
        .sec03-pill {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.28);
            color: #F8FAFC;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 600;
            white-space: nowrap;
        }
        .sec03-panel {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 12px 14px;
            margin-bottom: 10px;
        }
        .univ-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            padding: 9px 12px;
            margin-bottom: 7px;
        }
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 12px 14px;
            height: 100%;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        .kpi-label {
            font-size: 11px;
            font-weight: 700;
            color: #475569;
            text-transform: uppercase;
            letter-spacing: 0.4px;
            margin-bottom: 5px;
        }
        .kpi-main {
            font-size: 22px;
            font-weight: 800;
            color: #0F172A;
            line-height: 1.15;
            margin-bottom: 7px;
        }
        .kpi-sub-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            font-size: 11.5px;
            color: #64748B;
            border-top: 1px solid #F1F5F9;
            padding-top: 5px;
            gap: 6px;
        }
        .sec03-section-label {
            font-size: 12.5px;
            font-weight: 700;
            color: #1E293B;
            text-transform: uppercase;
            letter-spacing: 0.45px;
            margin: 4px 0 8px 0;
        }
        .sec03-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 8px;
            overflow: hidden;
        }
        .sec03-table th {
            background: #F8FAFC;
            color: #1E293B;
            font-weight: 700;
            text-align: left;
            padding: 9px 12px;
            border-bottom: 1px solid #CBD5E1;
        }
        .sec03-table td {
            padding: 8px 12px;
            border-bottom: 1px solid #F1F5F9;
            color: #0F172A;
        }
        .sec03-table tr:last-child td {
            border-bottom: none;
        }

        /* Scoped st.date_input styling inside main dashboard only */
        [data-testid="stMain"] [data-testid="stDateInput"] [data-testid="stWidgetLabel"],
        [data-testid="stMain"] [data-testid="stDateInput"] [data-testid="stWidgetLabel"] p,
        [data-testid="stMain"] [data-testid="stDateInput"] label,
        [data-testid="stMain"] [data-testid="stDateInput"] label p {
            color: #1E293B !important;
            font-weight: 600 !important;
        }
        [data-testid="stMain"] [data-testid="stDateInput"] [data-baseweb="input"],
        [data-testid="stMain"] [data-testid="stDateInput"] [data-baseweb="base-input"],
        [data-testid="stMain"] [data-testid="stDateInput"] > div > div {
            background-color: #FFFFFF !important;
            border: 1px solid #D1D5DB !important;
            border-radius: 8px !important;
            box-shadow: none !important;
        }
        [data-testid="stMain"] [data-testid="stDateInput"] [data-baseweb="input"] input,
        [data-testid="stMain"] [data-testid="stDateInput"] [data-baseweb="base-input"] input,
        [data-testid="stMain"] [data-testid="stDateInput"] input {
            background-color: #FFFFFF !important;
            color: #252525 !important;
            -webkit-text-fill-color: #252525 !important;
            caret-color: #252525 !important;
            color-scheme: light !important;
            font-weight: 500 !important;
        }
        [data-testid="stMain"] [data-testid="stDateInput"] input::placeholder {
            color: #6B7280 !important;
            -webkit-text-fill-color: #6B7280 !important;
            opacity: 1 !important;
        }
        [data-testid="stMain"] [data-testid="stDateInput"] svg,
        [data-testid="stMain"] [data-testid="stDateInput"] svg path {
            color: #4B5563 !important;
            fill: #4B5563 !important;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


# -----------------------------------------------------------------------------
# Top Banner, Universe Cards & Weight Controls
# -----------------------------------------------------------------------------
def _render_top_banner(
    initial_capital_bn: float, horizon_years: int, discount_rate: float
) -> None:
    """Render dark navy/blue top banner with investor profile badges."""
    banner_html = (
        '<div class="sec03-header">'
        '<div>'
        '<div class="sec03-title">SECTION 03 – MARKOWITZ PORTFOLIO OPTIMIZATION</div>'
        '<div class="sec03-sub">Interactive Asset Allocation, Risk-Return Frontier &amp; Present Value Valuation</div>'
        '</div>'
        '<div class="sec03-pills">'
        f'<span class="sec03-pill">Initial Capital: VND {initial_capital_bn:,.0f} Billion</span>'
        f'<span class="sec03-pill">Investment Horizon: {horizon_years} Years</span>'
        '<span class="sec03-pill">Risk Tolerance: Moderate</span>'
        f'<span class="sec03-pill">Target / Discount Rate: {discount_rate * 100:.0f}%</span>'
        '</div>'
        '</div>'
    )
    st.markdown(banner_html, unsafe_allow_html=True)


def _render_compact_universe() -> None:
    """Render three compact stock cards for DHG, BMP, and GMD (without JSC suffix)."""
    st.markdown(
        '<div class="sec03-section-label">Selected Investment Universe</div>',
        unsafe_allow_html=True,
    )
    for item in STOCK_UNIVERSE:
        t = html.escape(item["ticker"])
        comp = html.escape(item["company"])
        ind = html.escape(item["industry"])
        col = item["color"]
        card_html = (
            f'<div class="univ-card" style="border-left: 4px solid {col};">'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;gap:6px;">'
            f'<span style="font-size:14.5px;font-weight:800;color:{col};">{t}</span>'
            f'<span style="font-size:11px;font-weight:600;color:#475569;background:#F1F5F9;'
            f'padding:2px 8px;border-radius:10px;">{ind}</span>'
            f'</div>'
            f'<div style="font-size:12.5px;font-weight:500;color:#334155;margin-top:3px;">{comp}</div>'
            f'</div>'
        )
        st.markdown(card_html, unsafe_allow_html=True)


def _render_weight_controls(orig_weights: Dict[str, float]) -> Dict[str, float]:
    """Render interactive weight sliders, visual stacked bar, and reset button."""
    header_col, btn_col = st.columns([2.4, 1.1], gap="small")
    with header_col:
        st.markdown(
            '<div class="sec03-section-label">Interactive Portfolio Weight Adjustment (Auto-Rebalanced to 100%)</div>',
            unsafe_allow_html=True,
        )
    with btn_col:
        st.button(
            "Reset to Original Markowitz",
            on_click=_reset_to_original_weights,
            use_container_width=True,
            type="secondary",
            key="sec03_reset_weights_btn",
        )

    slider_cols = st.columns(3, gap="medium")
    for idx, item in enumerate(STOCK_UNIVERSE):
        ticker = item["ticker"]
        orig_pct = orig_weights[ticker] * 100.0
        with slider_cols[idx]:
            st.slider(
                label=f"{ticker} Weight (%)  •  Orig: {orig_pct:.1f}%",
                min_value=0.0,
                max_value=100.0,
                step=0.1,
                format="%.1f%%",
                key=STATE_KEYS[ticker],
                on_change=_on_weight_slider_change,
                args=(ticker,),
            )

    w_dec = _get_current_weights_decimal()
    w_dhg_pct = w_dec["DHG"] * 100.0
    w_bmp_pct = w_dec["BMP"] * 100.0
    w_gmd_pct = w_dec["GMD"] * 100.0
    total_pct = w_dhg_pct + w_bmp_pct + w_gmd_pct

    bar_html = (
        '<div style="margin-top:6px;background:#FFFFFF;border:1px solid #E2E8F0;border-radius:8px;padding:10px 12px;">'
        '<div style="display:flex;justify-content:space-between;font-size:12px;font-weight:700;color:#334155;margin-bottom:5px;">'
        f'<span>'
        f'<span style="color:{COLOR_MAP["DHG"]};">DHG: {w_dhg_pct:.1f}%</span> &nbsp;|&nbsp; '
        f'<span style="color:{COLOR_MAP["BMP"]};">BMP: {w_bmp_pct:.1f}%</span> &nbsp;|&nbsp; '
        f'<span style="color:{COLOR_MAP["GMD"]};">GMD: {w_gmd_pct:.1f}%</span>'
        f'</span>'
        f'<span style="color:#15803D;">Total Allocation: {total_pct:.1f}%</span>'
        '</div>'
        '<div style="width:100%;height:14px;border-radius:7px;overflow:hidden;display:flex;background:#E2E8F0;">'
        f'<div style="width:{w_dhg_pct:.4f}%;background:{COLOR_MAP["DHG"]};" title="DHG: {w_dhg_pct:.2f}%"></div>'
        f'<div style="width:{w_bmp_pct:.4f}%;background:{COLOR_MAP["BMP"]};" title="BMP: {w_bmp_pct:.2f}%"></div>'
        f'<div style="width:{w_gmd_pct:.4f}%;background:{COLOR_MAP["GMD"]};" title="GMD: {w_gmd_pct:.2f}%"></div>'
        '</div>'
        '</div>'
    )
    st.markdown(bar_html, unsafe_allow_html=True)
    return w_dec


# -----------------------------------------------------------------------------
# Dynamic KPI Cards (No Sharpe Ratio)
# -----------------------------------------------------------------------------
def _render_kpi_cards(
    orig_metrics: Dict[str, float], user_metrics: Dict[str, float]
) -> None:
    """Render the four dynamic portfolio KPI cards directly below the controls."""
    kpi_specs = [
        {
            "title": "Expected Annualized Return",
            "user_str": _fmt_pct(user_metrics["Expected_Return"], 2),
            "orig_str": _fmt_pct(orig_metrics["Expected_Return"], 2),
            "diff": user_metrics["Expected_Return"] - orig_metrics["Expected_Return"],
            "diff_str": _fmt_pp(
                user_metrics["Expected_Return"] - orig_metrics["Expected_Return"], 2
            ),
            "higher_is_better": True,
            "accent": "#1B4F72",
        },
        {
            "title": "Standard Deviation (Annualized)",
            "user_str": _fmt_pct(user_metrics["Volatility"], 2),
            "orig_str": _fmt_pct(orig_metrics["Volatility"], 2),
            "diff": user_metrics["Volatility"] - orig_metrics["Volatility"],
            "diff_str": _fmt_pp(
                user_metrics["Volatility"] - orig_metrics["Volatility"], 2
            ),
            "higher_is_better": False,
            "accent": "#0D9488",
        },
        {
            "title": "Present Value (at 11% Discount)",
            "user_str": _fmt_vnd_bn(user_metrics["Present_Value_Bn"], 2),
            "orig_str": _fmt_vnd_bn(orig_metrics["Present_Value_Bn"], 2),
            "diff": user_metrics["Present_Value_Bn"] - orig_metrics["Present_Value_Bn"],
            "diff_str": _fmt_vnd_bn(
                user_metrics["Present_Value_Bn"] - orig_metrics["Present_Value_Bn"],
                2,
                signed=True,
            ),
            "higher_is_better": True,
            "accent": "#D97706",
        },
        {
            "title": "Projected Portfolio Value – Year 5",
            "user_str": _fmt_vnd_bn(user_metrics["Projected_Value_Yr5_Bn"], 2),
            "orig_str": _fmt_vnd_bn(orig_metrics["Projected_Value_Yr5_Bn"], 2),
            "diff": user_metrics["Projected_Value_Yr5_Bn"] - orig_metrics["Projected_Value_Yr5_Bn"],
            "diff_str": _fmt_vnd_bn(
                user_metrics["Projected_Value_Yr5_Bn"] - orig_metrics["Projected_Value_Yr5_Bn"],
                2,
                signed=True,
            ),
            "higher_is_better": True,
            "accent": "#0F766E",
        },
    ]

    cols = st.columns(4, gap="small")
    for col, spec in zip(cols, kpi_specs):
        d_color = _delta_badge_color(spec["diff"], spec["higher_is_better"])
        with col:
            card_html = (
                f'<div class="kpi-card" style="border-top:3px solid {spec["accent"]};">'
                f'<div class="kpi-label">{html.escape(spec["title"])}</div>'
                f'<div class="kpi-main">{html.escape(spec["user_str"])}</div>'
                f'<div class="kpi-sub-row">'
                f'<span>Original: <b>{html.escape(spec["orig_str"])}</b></span>'
                f'<span style="font-weight:700;color:{d_color};">{html.escape(spec["diff_str"])}</span>'
                f'</div>'
                f'</div>'
            )
            st.markdown(card_html, unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# 2x2 Portfolio Visualizations
# -----------------------------------------------------------------------------
def _build_chart_frontier(
    df_sim: pd.DataFrame,
    df_ef: pd.DataFrame,
    mu_vec: np.ndarray,
    cov_mat: np.ndarray,
    gmvp_metrics: Dict[str, float],
    orig_metrics: Dict[str, float],
    user_metrics: Dict[str, float],
    discount_rate: float,
) -> go.Figure:
    """Chart 1: Markowitz Efficient Frontier (Risk vs. Return) with full valid ranges."""
    fig = go.Figure()

    # 1. Simulated feasible portfolios from workbook (small light-grey background points)
    if not df_sim.empty:
        fig.add_trace(
            go.Scatter(
                x=df_sim["Volatility"] * 100.0,
                y=df_sim["Expected_Return"] * 100.0,
                mode="markers",
                name="Simulated Feasible Portfolios",
                marker=dict(size=5, color="#CBD5E1", opacity=0.55),
                customdata=np.stack(
                    [
                        df_sim["w_DHG"] * 100.0,
                        df_sim["w_BMP"] * 100.0,
                        df_sim["w_GMD"] * 100.0,
                    ],
                    axis=-1,
                ),
                hovertemplate=(
                    "<b>Workbook Simulated Portfolio</b><br>"
                    "Volatility (Std. Dev): %{x:.2f}%<br>"
                    "Expected Return: %{y:.2f}%<br>"
                    "Weights (DHG/BMP/GMD): %{customdata[0]:.1f}% / %{customdata[1]:.1f}% / %{customdata[2]:.1f}%<extra></extra>"
                ),
            )
        )

    # 2. Analytical Markowitz Efficient Frontier (prominent dark teal curve)
    if not df_ef.empty:
        fig.add_trace(
            go.Scatter(
                x=df_ef["Volatility"] * 100.0,
                y=df_ef["Expected_Return"] * 100.0,
                mode="lines",
                name="Efficient Frontier",
                line=dict(color=FRONTIER_COLOR, width=3.2),
                customdata=np.stack(
                    [
                        df_ef["w_DHG"] * 100.0,
                        df_ef["w_BMP"] * 100.0,
                        df_ef["w_GMD"] * 100.0,
                    ],
                    axis=-1,
                ),
                hovertemplate=(
                    "<b>Efficient Frontier</b><br>"
                    "Volatility (Std. Dev): %{x:.2f}%<br>"
                    "Expected Return: %{y:.2f}%<br>"
                    "Weights (DHG/BMP/GMD): %{customdata[0]:.1f}% / %{customdata[1]:.1f}% / %{customdata[2]:.1f}%<extra></extra>"
                ),
            )
        )

    # 3. Individual Stock Positions (DHG, BMP, GMD)
    stock_text_positions = {
        "DHG": "bottom center",
        "BMP": "top left",
        "GMD": "bottom right",
    }
    for idx, t in enumerate(TICKERS):
        s_vol = float(np.sqrt(cov_mat[idx, idx])) * 100.0
        s_ret = float(mu_vec[idx]) * 100.0
        fig.add_trace(
            go.Scatter(
                x=[s_vol],
                y=[s_ret],
                mode="markers+text",
                name=f"{t} (100%)",
                text=[t],
                textposition=stock_text_positions.get(t, "top center"),
                textfont=dict(size=11.5, color=COLOR_MAP[t], family="Arial"),
                marker=dict(
                    size=11,
                    color=COLOR_MAP[t],
                    symbol="triangle-up",
                    line=dict(color="#FFFFFF", width=1.2),
                ),
                hovertemplate=(
                    f"<b>{t} (100% Allocation)</b><br>"
                    f"Volatility (Std. Dev): {s_vol:.2f}%<br>"
                    f"Expected Return: {s_ret:.2f}%<extra></extra>"
                ),
            )
        )

    # 4. Global Minimum Variance Portfolio (GMVP)
    gmvp_x = gmvp_metrics["Volatility"] * 100.0
    gmvp_y = gmvp_metrics["Expected_Return"] * 100.0
    fig.add_trace(
        go.Scatter(
            x=[gmvp_x],
            y=[gmvp_y],
            mode="markers+text",
            name="Global Min Variance (GMVP)",
            text=["GMVP"],
            textposition="bottom left",
            textfont=dict(size=10.5, color=GMVP_COLOR, family="Arial"),
            marker=dict(
                size=11,
                color=GMVP_COLOR,
                symbol="square",
                line=dict(color="#FFFFFF", width=1.3),
            ),
            hovertemplate=(
                "<b>Global Minimum Variance Portfolio</b><br>"
                f"Volatility (Std. Dev): {gmvp_x:.2f}%<br>"
                f"Expected Return: {gmvp_y:.2f}%<extra></extra>"
            ),
        )
    )

    # 5. Original Markowitz Portfolio (dark blue diamond)
    orig_x = orig_metrics["Volatility"] * 100.0
    orig_y = orig_metrics["Expected_Return"] * 100.0
    fig.add_trace(
        go.Scatter(
            x=[orig_x],
            y=[orig_y],
            mode="markers+text",
            name="Original Markowitz",
            text=["Original"],
            textposition="middle right",
            textfont=dict(size=11.5, color=ORIG_COLOR, family="Arial"),
            marker=dict(
                size=14,
                color=ORIG_COLOR,
                symbol="diamond",
                line=dict(color="#FFFFFF", width=1.6),
            ),
            hovertemplate=(
                "<b>Original Markowitz Portfolio (Approved)</b><br>"
                "Weights: DHG 58.7% / BMP 23.2% / GMD 18.1%<br>"
                f"Volatility (Std. Dev): {orig_x:.2f}%<br>"
                f"Expected Return: {orig_y:.2f}%<extra></extra>"
            ),
        )
    )

    # 6. User-Adjusted Portfolio (orange circle)
    user_x = user_metrics["Volatility"] * 100.0
    user_y = user_metrics["Expected_Return"] * 100.0
    is_same_as_orig = abs(user_x - orig_x) < 0.05 and abs(user_y - orig_y) < 0.05
    fig.add_trace(
        go.Scatter(
            x=[user_x],
            y=[user_y],
            mode="markers+text",
            name="User-Adjusted",
            text=["" if is_same_as_orig else "User-Adjusted"],
            textposition="top left",
            textfont=dict(size=11.5, color="#B45309", family="Arial"),
            marker=dict(
                size=14,
                color=USER_COLOR,
                symbol="circle",
                line=dict(color="#FFFFFF", width=1.6),
            ),
            hovertemplate=(
                "<b>User-Adjusted Portfolio</b><br>"
                f"Volatility (Std. Dev): {user_x:.2f}%<br>"
                f"Expected Return: {user_y:.2f}%<extra></extra>"
            ),
        )
    )

    # 7. Target Annualized Return (11%) red dashed horizontal line
    target_pct = discount_rate * 100.0
    fig.add_hline(
        y=target_pct,
        line_dash="dash",
        line_color="#DC2626",
        line_width=1.6,
        annotation_text=f"Target Return ({target_pct:.0f}%)",
        annotation_position="bottom right",
        annotation_font=dict(size=11, color="#DC2626"),
    )

    # Compute genuine data-driven axis bounds (not forced to 0-100%)
    all_vols = [orig_x, user_x, gmvp_x] + [
        float(np.sqrt(cov_mat[i, i])) * 100.0 for i in range(len(TICKERS))
    ]
    all_rets = [orig_y, user_y, gmvp_y, target_pct] + [
        float(mu_vec[i]) * 100.0 for i in range(len(TICKERS))
    ]
    if not df_sim.empty:
        all_vols.extend((df_sim["Volatility"] * 100.0).tolist())
        all_rets.extend((df_sim["Expected_Return"] * 100.0).tolist())
    if not df_ef.empty:
        all_vols.extend((df_ef["Volatility"] * 100.0).tolist())
        all_rets.extend((df_ef["Expected_Return"] * 100.0).tolist())

    min_x, max_x = min(all_vols), max(all_vols)
    min_y, max_y = min(all_rets), max(all_rets)
    pad_x = max((max_x - min_x) * 0.12, 1.5)
    pad_y = max((max_y - min_y) * 0.12, 2.0)

    fig.update_layout(
        title=dict(
            text="Markowitz Efficient Frontier (Risk vs. Return)",
            font=dict(size=15, color="#0F172A"),
            x=0.0,
            xanchor="left",
        ),
        xaxis=dict(
            title="Annualized Volatility / Standard Deviation (%)",
            ticksuffix="%",
            range=[max(0.0, min_x - pad_x), max_x + pad_x],
            gridcolor="#F1F5F9",
            zeroline=False,
        ),
        yaxis=dict(
            title="Expected Annualized Return (%)",
            ticksuffix="%",
            range=[min_y - pad_y, max_y + pad_y],
            gridcolor="#F1F5F9",
            zeroline=False,
        ),
        template="plotly_white",
        height=580,
        margin=dict(l=48, r=24, t=92, b=48),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11),
            bgcolor="rgba(255,255,255,0.85)",
        ),
    )
    return fig


def _build_chart_donut(
    user_weights: Dict[str, float], initial_capital_bn: float
) -> go.Figure:
    """Chart 2: User-Adjusted Portfolio Allocation donut chart."""
    labels = list(TICKERS)
    pct_values = [user_weights[t] * 100.0 for t in labels]
    vnd_values = [user_weights[t] * initial_capital_bn for t in labels]
    colors = [COLOR_MAP[t] for t in labels]

    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=pct_values,
                hole=0.58,
                sort=False,
                marker=dict(colors=colors, line=dict(color="#FFFFFF", width=2.5)),
                customdata=vnd_values,
                textinfo="label+percent",
                textposition="outside",
                textfont=dict(size=12, color="#1E293B"),
                hovertemplate=(
                    "<b>%{label}</b><br>"
                    "Allocation: %{value:.2f}%<br>"
                    "Investment: VND %{customdata:.3f} bn<extra></extra>"
                ),
            )
        ]
    )

    fig.add_annotation(
        text=f"<b>VND {initial_capital_bn:,.2f} bn</b><br><span style='font-size:12px;color:#475569;'>100.0%</span>",
        x=0.5,
        y=0.5,
        font=dict(size=15, color="#0F172A"),
        showarrow=False,
    )

    fig.update_layout(
        title=dict(
            text="User-Adjusted Portfolio Allocation",
            font=dict(size=15, color="#0F172A"),
            x=0.0,
            xanchor="left",
        ),
        template="plotly_white",
        height=580,
        margin=dict(l=24, r=24, t=92, b=48),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11.5),
        ),
    )
    return fig


def _build_chart_weights_bar(
    orig_weights: Dict[str, float], user_weights: Dict[str, float]
) -> go.Figure:
    """Chart 3: Grouped horizontal bar chart comparing Original vs. User-Adjusted weights."""
    tickers_rev = list(reversed(TICKERS))
    orig_pcts = [orig_weights[t] * 100.0 for t in tickers_rev]
    user_pcts = [user_weights[t] * 100.0 for t in tickers_rev]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            y=tickers_rev,
            x=orig_pcts,
            name="Original Markowitz",
            orientation="h",
            marker=dict(color=ORIG_COLOR),
            text=[f"{v:.1f}%" for v in orig_pcts],
            textposition="outside",
            textfont=dict(size=11.5, color=ORIG_COLOR),
            hovertemplate="<b>%{y} (Original Markowitz)</b><br>Weight: %{x:.2f}%<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            y=tickers_rev,
            x=user_pcts,
            name="User-Adjusted",
            orientation="h",
            marker=dict(color=USER_COLOR),
            text=[f"{v:.1f}%" for v in user_pcts],
            textposition="outside",
            textfont=dict(size=11.5, color="#B45309"),
            hovertemplate="<b>%{y} (User-Adjusted)</b><br>Weight: %{x:.2f}%<extra></extra>",
        )
    )

    max_w = max(orig_pcts + user_pcts + [10.0])
    fig.update_layout(
        title=dict(
            text="Original vs. User-Adjusted Portfolio Weights",
            font=dict(size=14.5, color="#0F172A"),
            x=0.0,
            xanchor="left",
        ),
        barmode="group",
        xaxis=dict(
            title="Portfolio Weight (%)",
            ticksuffix="%",
            range=[0, min(115.0, max_w * 1.24)],
            gridcolor="#F1F5F9",
        ),
        yaxis=dict(title=""),
        template="plotly_white",
        height=400,
        margin=dict(l=40, r=36, t=72, b=42),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11.5),
        ),
    )
    return fig


def _build_chart_valuation_bar(
    orig_metrics: Dict[str, float],
    user_metrics: Dict[str, float],
    initial_capital_bn: float,
    horizon_years: int,
    discount_rate: float,
) -> go.Figure:
    """Chart 4: Grouped bar chart of Present Value & Year-5 Projected Value (VND bn)."""
    categories = [
        f"Present Value (at {discount_rate * 100:.0f}% Discount)",
        f"Projected Value – Year {horizon_years}",
    ]
    orig_vals = [
        orig_metrics["Present_Value_Bn"],
        orig_metrics["Projected_Value_Yr5_Bn"],
    ]
    user_vals = [
        user_metrics["Present_Value_Bn"],
        user_metrics["Projected_Value_Yr5_Bn"],
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=categories,
            y=orig_vals,
            name="Original Markowitz",
            marker=dict(color=ORIG_COLOR),
            text=[f"VND {v:,.2f} bn" for v in orig_vals],
            textposition="outside",
            textfont=dict(size=11.5, color=ORIG_COLOR),
            hovertemplate="<b>%{x}</b><br>Original Markowitz: VND %{y:,.2f} bn<extra></extra>",
        )
    )
    fig.add_trace(
        go.Bar(
            x=categories,
            y=user_vals,
            name="User-Adjusted",
            marker=dict(color=USER_COLOR),
            text=[f"VND {v:,.2f} bn" for v in user_vals],
            textposition="outside",
            textfont=dict(size=11.5, color="#B45309"),
            hovertemplate="<b>%{x}</b><br>User-Adjusted: VND %{y:,.2f} bn<extra></extra>",
        )
    )

    fig.add_hline(
        y=initial_capital_bn,
        line_dash="dash",
        line_color="#475569",
        line_width=1.5,
        annotation_text=f"Initial Capital (VND {initial_capital_bn:,.0f} bn)",
        annotation_position="top left",
        annotation_font=dict(size=11, color="#475569"),
    )

    max_v = max(orig_vals + user_vals + [initial_capital_bn])
    fig.update_layout(
        title=dict(
            text="Present Value & Projected Portfolio Value (Year 5)",
            font=dict(size=14.5, color="#0F172A"),
            x=0.0,
            xanchor="left",
        ),
        barmode="group",
        yaxis=dict(
            title="Portfolio Value (VND Billion)",
            range=[0, max_v * 1.24],
            gridcolor="#F1F5F9",
        ),
        xaxis=dict(title=""),
        template="plotly_white",
        height=400,
        margin=dict(l=48, r=24, t=72, b=42),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            font=dict(size=11.5),
        ),
    )
    return fig


# -----------------------------------------------------------------------------
# Tables Below the Four Visualizations
# -----------------------------------------------------------------------------
def _render_comparison_and_allocation_tables(
    orig_weights: Dict[str, float],
    user_weights: Dict[str, float],
    orig_metrics: Dict[str, float],
    user_metrics: Dict[str, float],
    initial_capital_bn: float,
    horizon_years: int,
    discount_rate: float,
) -> None:
    """Render Table A (Portfolio Comparison) and Table B (Investment Allocation)."""
    col_a, col_b = st.columns([1.25, 1.0], gap="medium")

    with col_a:
        st.markdown(
            '<div class="sec03-section-label">Table A – Portfolio Comparison (Original Markowitz vs. User-Adjusted)</div>',
            unsafe_allow_html=True,
        )

        # (Metric Label, Orig Str, User Str, Diff Str, Raw Diff, Favorability Mode: 'up'|'down'|'neutral')
        comp_rows = [
            (
                "DHG Weight",
                _fmt_pct(orig_weights["DHG"], 1),
                _fmt_pct(user_weights["DHG"], 1),
                _fmt_pp(user_weights["DHG"] - orig_weights["DHG"], 1),
                user_weights["DHG"] - orig_weights["DHG"],
                "neutral",
            ),
            (
                "BMP Weight",
                _fmt_pct(orig_weights["BMP"], 1),
                _fmt_pct(user_weights["BMP"], 1),
                _fmt_pp(user_weights["BMP"] - orig_weights["BMP"], 1),
                user_weights["BMP"] - orig_weights["BMP"],
                "neutral",
            ),
            (
                "GMD Weight",
                _fmt_pct(orig_weights["GMD"], 1),
                _fmt_pct(user_weights["GMD"], 1),
                _fmt_pp(user_weights["GMD"] - orig_weights["GMD"], 1),
                user_weights["GMD"] - orig_weights["GMD"],
                "neutral",
            ),
            (
                "Total Allocation",
                "100.0%",
                f"{sum(user_weights.values()) * 100.0:.1f}%",
                "0.0 pp",
                0.0,
                "neutral",
            ),
            (
                "Expected Annualized Return",
                _fmt_pct(orig_metrics["Expected_Return"], 2),
                _fmt_pct(user_metrics["Expected_Return"], 2),
                _fmt_pp(
                    user_metrics["Expected_Return"] - orig_metrics["Expected_Return"], 2
                ),
                user_metrics["Expected_Return"] - orig_metrics["Expected_Return"],
                "up",
            ),
            (
                "Portfolio Variance",
                f"{orig_metrics['Variance']:.6f}",
                f"{user_metrics['Variance']:.6f}",
                f"{user_metrics['Variance'] - orig_metrics['Variance']:+.6f}"
                if abs(user_metrics["Variance"] - orig_metrics["Variance"]) >= 1e-7
                else "0.000000",
                user_metrics["Variance"] - orig_metrics["Variance"],
                "down",
            ),
            (
                "Standard Deviation",
                _fmt_pct(orig_metrics["Volatility"], 2),
                _fmt_pct(user_metrics["Volatility"], 2),
                _fmt_pp(user_metrics["Volatility"] - orig_metrics["Volatility"], 2),
                user_metrics["Volatility"] - orig_metrics["Volatility"],
                "down",
            ),
            (
                f"Present Value (at {discount_rate * 100:.0f}% Discount)",
                _fmt_vnd_bn(orig_metrics["Present_Value_Bn"], 2),
                _fmt_vnd_bn(user_metrics["Present_Value_Bn"], 2),
                _fmt_vnd_bn(
                    user_metrics["Present_Value_Bn"] - orig_metrics["Present_Value_Bn"],
                    2,
                    signed=True,
                ),
                user_metrics["Present_Value_Bn"] - orig_metrics["Present_Value_Bn"],
                "up",
            ),
            (
                f"Projected Portfolio Value – Year {horizon_years}",
                _fmt_vnd_bn(orig_metrics["Projected_Value_Yr5_Bn"], 2),
                _fmt_vnd_bn(user_metrics["Projected_Value_Yr5_Bn"], 2),
                _fmt_vnd_bn(
                    user_metrics["Projected_Value_Yr5_Bn"]
                    - orig_metrics["Projected_Value_Yr5_Bn"],
                    2,
                    signed=True,
                ),
                user_metrics["Projected_Value_Yr5_Bn"]
                - orig_metrics["Projected_Value_Yr5_Bn"],
                "up",
            ),
        ]

        html_rows = []
        for label, o_str, u_str, d_str, raw_diff, mode in comp_rows:
            if abs(raw_diff) < 1e-6 or mode == "neutral":
                txt_col = "#64748B"
                bg_col = "transparent"
            else:
                favorable = (raw_diff > 0) if mode == "up" else (raw_diff < 0)
                txt_col = "#15803D" if favorable else "#B91C1C"
                bg_col = "#F0FDF4" if favorable else "#FEF2F2"

            html_rows.append(
                "<tr>"
                f"<td style='font-weight:600;'>{html.escape(label)}</td>"
                f"<td style='text-align:right;color:{ORIG_COLOR};font-weight:600;'>{html.escape(o_str)}</td>"
                f"<td style='text-align:right;font-weight:700;'>{html.escape(u_str)}</td>"
                f"<td style='text-align:right;font-weight:700;color:{txt_col};background:{bg_col};'>{html.escape(d_str)}</td>"
                "</tr>"
            )

        table_a_html = (
            '<table class="sec03-table">'
            "<thead><tr>"
            "<th>Metric</th>"
            "<th style='text-align:right;'>Original Markowitz</th>"
            "<th style='text-align:right;'>User-Adjusted</th>"
            "<th style='text-align:right;'>Difference</th>"
            "</tr></thead>"
            f"<tbody>{''.join(html_rows)}</tbody>"
            "</table>"
        )
        st.markdown(table_a_html, unsafe_allow_html=True)

    with col_b:
        st.markdown(
            f'<div class="sec03-section-label">Table B – Investment Allocation (VND {initial_capital_bn:,.0f} Billion Capital)</div>',
            unsafe_allow_html=True,
        )

        initial_capital_vnd = initial_capital_bn * 1e9
        alloc_rows = []
        for t in TICKERS:
            w = user_weights[t]
            amt_bn = w * initial_capital_bn
            amt_vnd = w * initial_capital_vnd
            col = COLOR_MAP[t]
            alloc_rows.append(
                "<tr>"
                f"<td style='font-weight:800;color:{col};'>{html.escape(t)}</td>"
                f"<td style='text-align:right;font-weight:600;'>{w * 100.0:.1f}%</td>"
                f"<td style='text-align:right;font-weight:600;'>VND {amt_bn:,.3f} bn</td>"
                f"<td style='text-align:right;font-family:monospace;'>{_fmt_full_vnd(amt_vnd)}</td>"
                "</tr>"
            )

        alloc_rows.append(
            "<tr style='background:#F8FAFC;border-top:2px solid #CBD5E1;'>"
            "<td style='font-weight:800;color:#0F172A;'>Total</td>"
            "<td style='text-align:right;font-weight:800;color:#15803D;'>100.0%</td>"
            f"<td style='text-align:right;font-weight:800;color:#0F172A;'>VND {initial_capital_bn:,.3f} bn</td>"
            f"<td style='text-align:right;font-weight:800;font-family:monospace;color:#0F172A;'>{_fmt_full_vnd(initial_capital_vnd)}</td>"
            "</tr>"
        )

        table_b_html = (
            '<table class="sec03-table">'
            "<thead><tr>"
            "<th>Stock</th>"
            "<th style='text-align:right;'>Weight</th>"
            "<th style='text-align:right;'>Investment Amount (VND bn)</th>"
            "<th style='text-align:right;'>Investment Amount (VND)</th>"
            "</tr></thead>"
            f"<tbody>{''.join(alloc_rows)}</tbody>"
            "</table>"
        )
        st.markdown(table_b_html, unsafe_allow_html=True)


# -----------------------------------------------------------------------------
# Tab 2: Historical Stock Price Comparison (Isolated from Markowitz Benchmark)
# -----------------------------------------------------------------------------
def _resolve_historical_window(
    df_prices: pd.DataFrame, period_choice: str
) -> Tuple[pd.Timestamp, pd.Timestamp]:
    """Resolve start and end dates for the Historical Stock Price Comparison tab only."""
    min_dt = pd.Timestamp(df_prices["Date"].min()).normalize()
    max_dt = pd.Timestamp(df_prices["Date"].max()).normalize()

    offset_map = {
        "5 Years": pd.DateOffset(years=5),
        "3 Years": pd.DateOffset(years=3),
        "1 Year": pd.DateOffset(years=1),
        "6 Months": pd.DateOffset(months=6),
        "1 Month": pd.DateOffset(months=1),
    }

    if period_choice in offset_map:
        start_dt = max(min_dt, max_dt - offset_map[period_choice])
        return start_dt, max_dt

    default_start = max(min_dt, max_dt - pd.DateOffset(years=1))
    picked = st.date_input(
        "Historical Date Range",
        value=(default_start.date(), max_dt.date()),
        min_value=min_dt.date(),
        max_value=max_dt.date(),
        key="sec03_custom_hist_date_range",
        help="Select start and end dates within the available workbook price history.",
    )

    if isinstance(picked, (tuple, list)):
        if len(picked) == 2:
            s_raw, e_raw = picked[0], picked[1]
        elif len(picked) == 1:
            s_raw = e_raw = picked[0]
        else:
            s_raw, e_raw = default_start.date(), max_dt.date()
    elif isinstance(picked, date):
        s_raw = e_raw = picked
    else:
        s_raw, e_raw = default_start.date(), max_dt.date()

    start_dt = max(min_dt, pd.Timestamp(s_raw).normalize())
    end_dt = min(max_dt, pd.Timestamp(e_raw).normalize())
    if start_dt > end_dt:
        start_dt, end_dt = end_dt, start_dt
    return start_dt, end_dt


def _compute_period_historical_stats(
    df_slice: pd.DataFrame, approved_weights: Dict[str, float]
) -> pd.DataFrame:
    """Compute realized return and volatility metrics for the selected historical sub-period."""
    rows = []
    returns_df = pd.DataFrame(index=df_slice.index)
    for t in TICKERS:
        returns_df[t] = df_slice[t].pct_change()

    valid_rets = returns_df.dropna().copy()
    valid_rets["Portfolio"] = sum(approved_weights[t] * valid_rets[t] for t in TICKERS)

    for name in TICKERS + ["Portfolio"]:
        r_ser = valid_rets[name]
        n_obs = int(len(r_ser))
        if n_obs >= 1:
            cum_ret = float((1.0 + r_ser).prod() - 1.0)
            avg_daily = float(r_ser.mean())
            ann_ret = float((1.0 + avg_daily) ** TRADING_DAYS_PER_YEAR - 1.0)
            daily_vol = float(r_ser.std(ddof=1)) if n_obs > 1 else 0.0
            ann_vol = float(daily_vol * np.sqrt(TRADING_DAYS_PER_YEAR))
        else:
            cum_ret = ann_ret = ann_vol = np.nan

        if name in TICKERS:
            start_px = float(df_slice[name].iloc[0])
            end_px = float(df_slice[name].iloc[-1])
            px_start_str = f"{start_px:,.0f}"
            px_end_str = f"{end_px:,.0f}"
            label = name
        else:
            px_start_str = "100.00 (Base)"
            px_end_str = f"{100.0 * (1.0 + cum_ret):.2f}" if pd.notna(cum_ret) else "N/A"
            label = "Approved Portfolio (58.7% DHG / 23.2% BMP / 18.1% GMD)"

        rows.append(
            {
                "Stock / Portfolio": label,
                "Starting Price (VND)": px_start_str,
                "Ending Price (VND)": px_end_str,
                "Cumulative Return": f"{cum_ret:+.2%}" if pd.notna(cum_ret) else "N/A",
                "Annualized Return (Selected Period)": (
                    f"{ann_ret:+.2%}" if pd.notna(ann_ret) else "N/A"
                ),
                "Annualized Volatility": f"{ann_vol:.2%}" if pd.notna(ann_vol) else "N/A",
                "Number of Trading Days": n_obs,
            }
        )

    return pd.DataFrame(rows)


def _render_historical_price_comparison_tab(mk_bundle: dict) -> None:
    """Render Historical Stock Price Comparison tab with isolated period selector."""
    df_prices, price_meta = load_markowitz_historical_prices()
    if df_prices.empty:
        st.warning("Historical closing price series could not be loaded from the Markowitz workbook.")
        return

    st.subheader("Historical Stock Price Comparison")
    st.caption(
        f"Source: `{price_meta['source_file']}` • {price_meta['price_type']} • "
        f"Available Workbook History: {price_meta['start_date'].strftime('%Y-%m-%d')} to "
        f"{price_meta['end_date'].strftime('%Y-%m-%d')}. "
        "Selecting a period below affects only this historical tab and never alters the Original Markowitz Benchmark."
    )

    period_options = [
        "5 Years",
        "3 Years",
        "1 Year",
        "6 Months",
        "1 Month",
        "Custom Date Range",
    ]
    selected_period = st.radio(
        "Historical Period",
        options=period_options,
        index=0,
        horizontal=True,
        key="sec03_hist_period_selector",
    )

    start_dt, end_dt = _resolve_historical_window(df_prices, selected_period)
    df_slice = df_prices[
        (df_prices["Date"] >= start_dt) & (df_prices["Date"] <= end_dt)
    ].copy()

    if len(df_slice) < 2:
        st.info("Please select a date range containing at least two trading days.")
        return

    df_slice = df_slice.reset_index(drop=True)
    orig_weights: Dict[str, float] = mk_bundle["orig_weights"]

    norm_df = pd.DataFrame({"Date": df_slice["Date"]})
    for t in TICKERS:
        base_px = float(df_slice[t].iloc[0])
        norm_df[t] = (df_slice[t] / base_px) * 100.0
    norm_df["Portfolio"] = sum(orig_weights[t] * norm_df[t] for t in TICKERS)

    st.caption(
        f"Actual Displayed Date Range: **{df_slice['Date'].min().strftime('%Y-%m-%d')}** to "
        f"**{df_slice['Date'].max().strftime('%Y-%m-%d')}** ({len(df_slice):,} trading days)"
    )

    chart_mode = st.radio(
        "Chart Mode",
        options=["Normalized Growth (Base = 100)", "Historical Closing Price (VND/share)"],
        index=0,
        horizontal=True,
        key="sec03_hist_chart_mode",
    )

    fig_hist = go.Figure()
    if chart_mode == "Normalized Growth (Base = 100)":
        for t in TICKERS:
            fig_hist.add_trace(
                go.Scatter(
                    x=norm_df["Date"],
                    y=norm_df[t],
                    mode="lines",
                    name=f"{t} (Base = 100)",
                    line=dict(color=COLOR_MAP[t], width=2.1),
                )
            )
        fig_hist.add_trace(
            go.Scatter(
                x=norm_df["Date"],
                y=norm_df["Portfolio"],
                mode="lines",
                name="Approved Portfolio (58.7% DHG / 23.2% BMP / 18.1% GMD)",
                line=dict(color="#6D28D9", width=2.8, dash="dot"),
            )
        )
        fig_hist.update_yaxes(title_text="Normalized Index (Start = 100)")
        chart_title = f"Normalized Growth (Base = 100) — {selected_period}"
    else:
        for t in TICKERS:
            fig_hist.add_trace(
                go.Scatter(
                    x=df_slice["Date"],
                    y=df_slice[t],
                    mode="lines",
                    name=f"{t} (VND/share)",
                    line=dict(color=COLOR_MAP[t], width=2.2),
                )
            )
        fig_hist.update_yaxes(title_text="Closing Price (VND/share)", tickformat=",.0f")
        chart_title = f"Historical Closing Price (VND/share) — {selected_period}"

    fig_hist.update_layout(
        title=chart_title,
        xaxis_title="Trading Date",
        template="plotly_white",
        hovermode="x unified",
        height=470,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0),
        margin=dict(l=48, r=24, t=78, b=42),
    )
    st.plotly_chart(fig_hist, use_container_width=True)

    st.markdown("#### Historical Performance Summary (Selected Period)")
    perf_table = _compute_period_historical_stats(df_slice, orig_weights)
    st.dataframe(perf_table, use_container_width=True, hide_index=True)


# -----------------------------------------------------------------------------
# Tab 3: Original Covariance & Model Inputs
# -----------------------------------------------------------------------------
def _render_workbook_parameters_tab(mk_bundle: dict) -> None:
    """Display transparent workbook inputs without altering the main interactive dashboard."""
    mu_vec: np.ndarray = mk_bundle["mu_vec"]
    cov_mat: np.ndarray = mk_bundle["cov_mat"]
    cov_daily: np.ndarray = mk_bundle["cov_daily"]
    orig_weights: Dict[str, float] = mk_bundle["orig_weights"]

    st.subheader("Original Covariance & Model Inputs")
    st.caption(
        f"Source: `{mk_bundle['source_file']}` • Sheet `{mk_bundle['sheet_name']}` • "
        f"Annualization Basis: **{TRADING_DAYS_PER_YEAR} Trading Days / Year**."
    )

    asset_rows = []
    for idx, t in enumerate(TICKERS):
        ann_ret = float(mu_vec[idx])
        daily_vol = float(np.sqrt(cov_daily[idx, idx]))
        ann_vol = float(np.sqrt(cov_mat[idx, idx]))
        asset_rows.append(
            {
                "Stock": t,
                "Original Approved Weight": f"{orig_weights[t] * 100.0:.1f}%",
                "Expected Annual Return": f"{ann_ret:.2%}",
                "Daily Volatility": f"{daily_vol:.2%}",
                "Annualized Volatility": f"{ann_vol:.2%}",
                "Trading Days / Year": TRADING_DAYS_PER_YEAR,
            }
        )
    st.dataframe(pd.DataFrame(asset_rows), use_container_width=True, hide_index=True)

    st.markdown("#### Annualized Covariance Matrix")
    cov_df = pd.DataFrame(
        [[f"{float(val):.6f}" for val in row] for row in cov_mat],
        index=[f"{t} (Annual)" for t in TICKERS],
        columns=TICKERS,
    )
    st.dataframe(cov_df, use_container_width=True)

    # Correlation is derived from the same annualized covariance matrix:
    # Corr(i,j) = Cov(i,j) / (Std(i) * Std(j)).
    # This keeps the visual consistent with the Markowitz model inputs.
    st.markdown("#### Stock Return Correlation Matrix")

    variances = np.diag(cov_mat).astype(float)
    if (
        cov_mat.shape != (len(TICKERS), len(TICKERS))
        or not np.isfinite(cov_mat).all()
        or np.any(variances <= 0)
    ):
        st.warning(
            "The correlation heatmap cannot be displayed because the covariance "
            "matrix contains invalid values or non-positive variances."
        )
    else:
        std_devs = np.sqrt(variances)
        corr_mat = cov_mat / np.outer(std_devs, std_devs)
        # Remove tiny floating-point drift and keep the theoretical range.
        corr_mat = np.clip((corr_mat + corr_mat.T) / 2.0, -1.0, 1.0)
        corr_df = pd.DataFrame(corr_mat, index=TICKERS, columns=TICKERS)

        fig_corr = go.Figure(
            data=go.Heatmap(
                z=corr_df.values,
                x=TICKERS,
                y=TICKERS,
                zmin=-1,
                zmax=1,
                zmid=0,
                colorscale=[
                    [0.0, "#B91C1C"],
                    [0.5, "#F8FAFC"],
                    [1.0, "#1D4ED8"],
                ],
                colorbar=dict(
                    title=dict(text="Correlation"),
                    tickvals=[-1, -0.5, 0, 0.5, 1],
                ),
                customdata=corr_df.values,
                hovertemplate=(
                    "<b>%{y} vs. %{x}</b><br>"
                    "Correlation: %{z:.3f}<extra></extra>"
                ),
            )
        )

        # Add readable coefficient labels to every heatmap cell.
        for row_idx, row_ticker in enumerate(TICKERS):
            for col_idx, col_ticker in enumerate(TICKERS):
                value = float(corr_mat[row_idx, col_idx])
                label_color = "#FFFFFF" if abs(value) >= 0.55 else "#1E293B"
                fig_corr.add_annotation(
                    x=col_ticker,
                    y=row_ticker,
                    text=f"{value:.2f}",
                    showarrow=False,
                    font=dict(size=15, color=label_color, family="Arial"),
                )

        fig_corr.update_layout(
            title=dict(
                text="DHG, BMP & GMD – Return Correlation",
                x=0,
                xanchor="left",
                font=dict(size=16, color="#0F172A"),
            ),
            template="plotly_white",
            height=390,
            margin=dict(l=55, r=35, t=65, b=45),
            xaxis=dict(title="Stock", side="bottom", fixedrange=True),
            yaxis=dict(title="Stock", autorange="reversed", fixedrange=True),
        )
        st.plotly_chart(
            fig_corr,
            use_container_width=True,
            config={"displayModeBar": False, "responsive": True},
        )
        st.caption(
            "Interpretation: +1 indicates perfectly positive co-movement, 0 indicates "
            "no linear relationship, and -1 indicates perfectly negative co-movement. "
            "The heatmap is calculated from the annualized covariance matrix above."
        )


# -----------------------------------------------------------------------------
# Main Section 03 Entrypoint
# -----------------------------------------------------------------------------
def render_page() -> None:
    """Render Section 03 – Interactive Markowitz Portfolio Optimization Dashboard."""
    _init_weight_state()
    _inject_dashboard_styles()

    mk_bundle = load_markowitz_frontier()
    mu_vec: np.ndarray = mk_bundle["mu_vec"]
    cov_mat: np.ndarray = mk_bundle["cov_mat"]
    df_sim: pd.DataFrame = mk_bundle["df_sim"]
    df_ef: pd.DataFrame = mk_bundle["df_ef"]
    orig_weights: Dict[str, float] = mk_bundle["orig_weights"]
    gmvp_weights: Dict[str, float] = mk_bundle["gmvp_weights"]
    initial_capital_bn: float = mk_bundle["initial_capital_bn"]
    horizon_years: int = mk_bundle["horizon_years"]
    discount_rate: float = mk_bundle["discount_rate"]

    # Fixed Original Markowitz Benchmark & GMVP metrics (never overwritten)
    orig_metrics = compute_portfolio_markowitz_pv(
        weights=orig_weights,
        mu_vec=mu_vec,
        cov_mat=cov_mat,
        initial_capital_bn=initial_capital_bn,
        horizon_years=horizon_years,
        discount_rate=discount_rate,
    )
    gmvp_metrics = compute_portfolio_markowitz_pv(
        weights=gmvp_weights,
        mu_vec=mu_vec,
        cov_mat=cov_mat,
        initial_capital_bn=initial_capital_bn,
        horizon_years=horizon_years,
        discount_rate=discount_rate,
    )

    # Task 1.1: Top Header Banner
    _render_top_banner(initial_capital_bn, horizon_years, discount_rate)

    tab_dashboard, tab_hist, tab_inputs = st.tabs(
        [
            "Interactive Portfolio Optimization Dashboard",
            "Historical Stock Price Comparison",
            "Original Covariance & Model Inputs",
        ]
    )

    with tab_dashboard:
        # Task 1.2: Two-column layout (Selected Investment Universe + Interactive Weight Adjustment)
        left_col, right_col = st.columns([1.0, 1.85], gap="medium")
        with left_col:
            _render_compact_universe()
        with right_col:
            user_weights = _render_weight_controls(orig_weights)

        # User-Adjusted Portfolio metrics computed directly from E(Rp)=w^T*mu and Var(Rp)=w^T*Sigma*w
        user_metrics = compute_portfolio_markowitz_pv(
            weights=user_weights,
            mu_vec=mu_vec,
            cov_mat=cov_mat,
            initial_capital_bn=initial_capital_bn,
            horizon_years=horizon_years,
            discount_rate=discount_rate,
        )

        st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

        # Task 2: Four Dynamic KPI Cards (No Sharpe Ratio)
        _render_kpi_cards(orig_metrics, user_metrics)

        st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

        # Task 3: Restored 2x2 Visualization Grid
        # Row 1: ~63% width for Efficient Frontier (height 580px), ~37% width for Donut Chart
        r1_c1, r1_c2 = st.columns([1.7, 1.0], gap="medium")
        with r1_c1:
            fig_ef = _build_chart_frontier(
                df_sim=df_sim,
                df_ef=df_ef,
                mu_vec=mu_vec,
                cov_mat=cov_mat,
                gmvp_metrics=gmvp_metrics,
                orig_metrics=orig_metrics,
                user_metrics=user_metrics,
                discount_rate=discount_rate,
            )
            st.plotly_chart(fig_ef, use_container_width=True)
        with r1_c2:
            fig_donut = _build_chart_donut(
                user_weights=user_weights,
                initial_capital_bn=initial_capital_bn,
            )
            st.plotly_chart(fig_donut, use_container_width=True)

        # Row 2: Original vs. User-Adjusted Weights + Present Value & Year-5 Projected Value
        r2_c1, r2_c2 = st.columns(2, gap="medium")
        with r2_c1:
            fig_w_bar = _build_chart_weights_bar(
                orig_weights=orig_weights,
                user_weights=user_weights,
            )
            st.plotly_chart(fig_w_bar, use_container_width=True)
        with r2_c2:
            fig_v_bar = _build_chart_valuation_bar(
                orig_metrics=orig_metrics,
                user_metrics=user_metrics,
                initial_capital_bn=initial_capital_bn,
                horizon_years=horizon_years,
                discount_rate=discount_rate,
            )
            st.plotly_chart(fig_v_bar, use_container_width=True)

        st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)

        # Task 4: Portfolio Comparison Table (Table A) & Investment Allocation Table (Table B)
        _render_comparison_and_allocation_tables(
            orig_weights=orig_weights,
            user_weights=user_weights,
            orig_metrics=orig_metrics,
            user_metrics=user_metrics,
            initial_capital_bn=initial_capital_bn,
            horizon_years=horizon_years,
            discount_rate=discount_rate,
        )

    with tab_hist:
        _render_historical_price_comparison_tab(mk_bundle)

    with tab_inputs:
        _render_workbook_parameters_tab(mk_bundle)


if __name__ == "__main__":
    render_page()
