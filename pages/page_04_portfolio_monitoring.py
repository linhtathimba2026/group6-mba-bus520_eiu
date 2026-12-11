"""
Section 04 – Portfolio Monitoring & Risk-Adjusted Performance
Group 6 Portfolio Advisory Dashboard | MBA BUS520
Approach: Summary First – Interactive Details (Monitoring Period: 26/10/2026 – 04/12/2026)
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import streamlit as st

try:
    import plotly.graph_objects as go

    HAS_PLOTLY = True
except ImportError:
    HAS_PLOTLY = False

# Ensure repository root is on sys.path so `data_loader.py` resolves cleanly
_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import data_loader  # noqa: E402


# ==============================================================================
# 1. BRAND PALETTE & SEMANTIC CONDITIONAL COLORS
# ==============================================================================
COLOR_TERRACOTTA = "#E17B5E"
COLOR_NAVY = "#3C415B"
COLOR_NAVY_DARK = "#2B2F44"
COLOR_LIGHT_PINK = "#F4D9CD"
COLOR_LIGHT_PINK_SOFT = "#FBF3EF"
COLOR_SAGE = "#81AFA0"
COLOR_SAGE_SOFT = "#EEF6F3"
COLOR_WHITE = "#FFFFFF"

BG_SUBTLE = "#F8F9FB"
BORDER_SUBTLE = "#E2E6EE"
TEXT_DARK = "#1E2233"
TEXT_MUTED = "#64748B"

# Semantic Performance Colors (< 0 Red, > 0 Green, = 0 Neutral Gray)
COLOR_POS = "#1B7A56"
BG_POS = "#ECF7F2"
COLOR_NEG = "#C93B3B"
BG_NEG = "#FDF2F2"
COLOR_WARN = "#D97706"
BG_WARN = "#FFF7ED"
COLOR_ZERO = "#64748B"
BG_ZERO = "#F1F5F9"

ZERO_TOL = 1e-12

# Approved Portfolio Mandate & Monitoring Window Constants
APPROVED_STOCKS: list[str] = ["DHG", "BMP", "GMD"]
APPROVED_WEIGHTS: dict[str, float] = {"DHG": 0.587, "BMP": 0.232, "GMD": 0.181}
INITIAL_CAPITAL_VND: float = 5_000_000_000.0
MONITOR_START_TS = pd.Timestamp("2026-10-26")
MONITOR_END_TS = pd.Timestamp("2026-12-04")

RATIO_METADATA: dict[str, dict[str, str]] = {
    "Sharpe Ratio": {
        "short": "Return earned per unit of total portfolio volatility.",
        "tooltip": (
            "Sharpe Ratio = (Annualized Portfolio Return − Risk-Free Rate) / Annualized Portfolio Volatility. "
            "Positive values indicate excess return above the risk-free rate; negative values reflect drawdown over the window."
        ),
    },
    "Jensen's Alpha": {
        "short": "Excess return relative to CAPM market-risk expectation.",
        "tooltip": (
            "Jensen's Alpha = Rp − [Rf + Beta(5Y pre-investment) × (Rm − Rf)]. "
            "Measures active outperformance (green) or underperformance (red) after adjusting for market beta."
        ),
    },
    "Information Ratio": {
        "short": "Consistency of active return vs. VN-Index tracking error.",
        "tooltip": (
            "Information Ratio = (Portfolio Return − VN-Index Return) / Tracking Error. "
            "Quantifies benchmark-relative return consistency per unit of active risk."
        ),
    },
    "Treynor Ratio": {
        "short": "Excess return earned per unit of systematic market beta.",
        "tooltip": (
            "Treynor Ratio = (Annualized Portfolio Return − Risk-Free Rate) / Portfolio Beta. "
            "Evaluates return compensation relative to systematic market exposure."
        ),
    },
}


# ==============================================================================
# 2. DATA_LOADER BRIDGE (PRESERVES ORIGINAL DATA FLOW & CALCULATIONS)
# ==============================================================================




def load_section04_context() -> dict[str, Any]:
    """Read Section 04 data using the exact keys returned by `data_loader.py` (no guessing)."""
    return {
        "mon": data_loader.load_monitoring_and_scenarios(),
        "ratios": data_loader.load_44b_ratios_and_periods(),
    }


# ==============================================================================
# 3. GLOBAL STYLES, SANITIZATION & UI HELPERS
# ==============================================================================
def inject_section04_styles() -> None:
    st.markdown(
        f"""
        <style>
        /* Hero Header */
        .s04-hero {{
            background: {COLOR_NAVY};
            border-bottom: 4px solid {COLOR_TERRACOTTA};
            border-radius: 12px;
            padding: 20px 24px;
            margin-bottom: 1.25rem;
            color: {COLOR_WHITE};
            box-shadow: 0 2px 8px rgba(60, 65, 91, 0.12);
        }}
        .s04-hero-badge {{
            display: inline-block;
            background: rgba(225, 123, 94, 0.22);
            border: 1px solid {COLOR_TERRACOTTA};
            color: {COLOR_LIGHT_PINK};
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding: 3px 11px;
            border-radius: 999px;
            margin-bottom: 8px;
        }}
        .s04-hero h1 {{
            color: {COLOR_WHITE};
            font-size: 1.52rem;
            font-weight: 700;
            margin: 0 0 6px 0;
            line-height: 1.25;
        }}
        .s04-hero-meta {{
            color: #D8DCE8;
            font-size: 0.84rem;
            margin: 0;
        }}
        .s04-pill-row {{
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 12px;
        }}
        .s04-pill {{
            background: rgba(255, 255, 255, 0.10);
            border: 1px solid rgba(244, 217, 205, 0.35);
            color: {COLOR_WHITE};
            border-radius: 6px;
            padding: 3px 10px;
            font-size: 0.78rem;
            font-weight: 500;
        }}

        /* Section Headers */
        .s04-sec-hdr {{
            border-left: 4px solid {COLOR_TERRACOTTA};
            padding: 2px 0 2px 14px;
            margin: 1.65rem 0 0.85rem 0;
        }}
        .s04-sec-hdr h3 {{
            color: {COLOR_NAVY};
            font-size: 1.15rem;
            font-weight: 700;
            margin: 0;
        }}
        .s04-sec-cap {{
            color: {TEXT_MUTED};
            font-size: 0.82rem;
            margin-top: 3px;
        }}

        /* Interactive KPI Cards */
        .s04-kpi-card {{
            position: relative;
            background: {COLOR_WHITE};
            border: 1px solid {BORDER_SUBTLE};
            border-top: 3px solid {COLOR_NAVY};
            border-radius: 10px;
            padding: 14px 16px;
            height: 100%;
            box-shadow: 0 1px 4px rgba(60, 65, 91, 0.06);
            transition: transform 0.15s ease, box-shadow 0.15s ease, border-color 0.15s ease;
            cursor: default;
        }}
        .s04-kpi-card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 6px 16px rgba(60, 65, 91, 0.11);
            border-color: {COLOR_TERRACOTTA};
        }}
        .s04-kpi-top {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 6px;
            margin-bottom: 5px;
        }}
        .s04-kpi-label {{
            color: {COLOR_NAVY};
            font-size: 0.82rem;
            font-weight: 600;
        }}
        .s04-info-dot {{
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 17px;
            height: 17px;
            border-radius: 50%;
            background: {COLOR_LIGHT_PINK_SOFT};
            border: 1px solid {COLOR_LIGHT_PINK};
            color: {COLOR_TERRACOTTA};
            font-size: 0.69rem;
            font-weight: 700;
            flex-shrink: 0;
        }}
        .s04-kpi-val {{
            font-size: 1.48rem;
            font-weight: 700;
            line-height: 1.2;
            margin-bottom: 5px;
        }}
        .s04-kpi-date {{
            display: inline-block;
            font-size: 0.72rem;
            font-weight: 600;
            color: {COLOR_NAVY};
            background: {BG_SUBTLE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 4px;
            padding: 1px 7px;
            margin-bottom: 5px;
        }}
        .s04-kpi-sub {{
            color: {TEXT_MUTED};
            font-size: 0.79rem;
            line-height: 1.38;
        }}
        .s04-kpi-tooltip {{
            visibility: hidden;
            opacity: 0;
            position: absolute;
            left: 10px;
            right: 10px;
            bottom: calc(100% + 8px);
            background: {COLOR_NAVY_DARK};
            color: {COLOR_WHITE};
            font-size: 0.76rem;
            line-height: 1.4;
            padding: 9px 11px;
            border-radius: 8px;
            border-left: 3px solid {COLOR_TERRACOTTA};
            box-shadow: 0 8px 20px rgba(30, 34, 51, 0.24);
            z-index: 999;
            pointer-events: none;
            transition: opacity 0.15s ease;
        }}
        .s04-kpi-card:hover .s04-kpi-tooltip {{
            visibility: visible;
            opacity: 1;
        }}

        /* Callout Banner */
        .s04-callout {{
            background: {BG_SUBTLE};
            border: 1px solid {BORDER_SUBTLE};
            border-left: 4px solid {COLOR_NAVY};
            border-radius: 8px;
            padding: 10px 15px;
            color: {TEXT_DARK};
            font-size: 0.86rem;
            line-height: 1.45;
            margin: 8px 0 12px 0;
        }}

        /* Interactive Stock Monitoring Cards & Visual Price Gauge */
        .s04-stock-panel {{
            background: {COLOR_WHITE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 12px;
            padding: 16px 18px;
            margin: 8px 0 12px 0;
            box-shadow: 0 2px 6px rgba(60, 65, 91, 0.05);
            transition: border-color 0.15s ease, box-shadow 0.15s ease;
        }}
        .s04-stock-panel:hover {{
            border-color: {COLOR_TERRACOTTA};
            box-shadow: 0 5px 14px rgba(60, 65, 91, 0.09);
        }}
        .s04-stock-panel-active {{
            border: 2px solid {COLOR_TERRACOTTA};
            background: linear-gradient(180deg, {COLOR_LIGHT_PINK_SOFT} 0%, {COLOR_WHITE} 28%);
        }}
        .s04-stock-hdr {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 12px;
            padding-bottom: 8px;
            border-bottom: 1px solid {BORDER_SUBTLE};
        }}
        .s04-stock-title {{
            font-size: 1.05rem;
            font-weight: 700;
            color: {COLOR_NAVY};
        }}
        .s04-stock-weight-pill {{
            font-size: 0.78rem;
            font-weight: 600;
            color: {COLOR_NAVY};
            background: {BG_SUBTLE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 999px;
            padding: 2px 10px;
            margin-left: 8px;
        }}
        .s04-status-badge {{
            font-size: 0.78rem;
            font-weight: 700;
            padding: 3px 11px;
            border-radius: 999px;
        }}
        .s04-metric-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
            gap: 10px 14px;
            margin-bottom: 14px;
        }}
        .s04-metric-box {{
            background: {BG_SUBTLE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 8px;
            padding: 8px 11px;
        }}
        .s04-metric-lbl {{
            color: {TEXT_MUTED};
            font-size: 0.74rem;
            font-weight: 600;
            margin-bottom: 2px;
        }}
        .s04-metric-val {{
            color: {TEXT_DARK};
            font-size: 0.96rem;
            font-weight: 700;
        }}

        /* Visual Stop-Loss Price Scale */
        .s04-gauge-wrap {{
            background: {BG_SUBTLE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 9px;
            padding: 10px 14px;
        }}
        .s04-gauge-labels {{
            display: flex;
            justify-content: space-between;
            font-size: 0.77rem;
            color: {TEXT_DARK};
            margin-bottom: 6px;
        }}
        .s04-gauge-track {{
            position: relative;
            height: 12px;
            background: #E2E8F0;
            border-radius: 999px;
            overflow: visible;
            margin: 6px 0;
        }}
        .s04-gauge-fill {{
            height: 100%;
            border-radius: 999px;
        }}
        .s04-gauge-marker {{
            position: absolute;
            top: -4px;
            width: 4px;
            height: 20px;
            background: {COLOR_NAVY_DARK};
            border-radius: 2px;
            transform: translateX(-50%);
        }}
        .s04-gauge-foot {{
            display: flex;
            justify-content: space-between;
            font-size: 0.73rem;
            color: {TEXT_MUTED};
            margin-top: 4px;
        }}

        /* Supporting Metrics Strip */
        .s04-support-strip {{
            background: {BG_SUBTLE};
            border: 1px solid {BORDER_SUBTLE};
            border-radius: 10px;
            padding: 11px 15px;
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(165px, 1fr));
            gap: 10px 16px;
        }}
        .s04-support-item {{
            font-size: 0.83rem;
            color: {TEXT_DARK};
        }}
        .s04-support-item span {{
            display: block;
            color: {TEXT_MUTED};
            font-size: 0.74rem;
            font-weight: 500;
            margin-bottom: 2px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def sanitize_ui_text(text: Any, fallback: str = "") -> str:
    """
    Strip Excel workbook filenames (.xlsx/.xls/.csv) and internal worksheet labels
    from any text displayed in the user-facing dashboard.
    """
    if text is None:
        return fallback
    cleaned = str(text)
    cleaned = re.sub(
        r"[\w\s\-\.\(\)\[\]\u00C0-\u024F]+\.(?:xlsx|xls|csv)\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(
        r"\b(?:4\.4\s*Benchmark|4\.4\s*Ratios|4\.4B|4\.2\s*-\s*4\.3|4\.2-4\.3|Sheet\s*\d+|Tab\s*\d+|xl_cached|df_sim|df_pre)\b",
        "",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" |:-–—•_")
    return cleaned if cleaned else fallback


def sanitize_dataframe_labels(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out.columns = [sanitize_ui_text(c, str(c)) for c in out.columns]
    return out


def render_section_header(title: str, caption: str = "") -> None:
    safe_title = html.escape(sanitize_ui_text(title, title))
    safe_caption = html.escape(sanitize_ui_text(caption, caption))
    st.markdown(
        f"""
        <div class="s04-sec-hdr">
            <h3>{safe_title}</h3>
            <div class="s04-sec-cap">{safe_caption}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _nested_toggle(label: str, key: str) -> bool:
    """Provide a collapsible nested section inside a Streamlit expander without nesting `st.expander`."""
    if hasattr(st, "toggle"):
        return st.toggle(label, value=False, key=key)
    return st.checkbox(label, value=False, key=key)


# ==============================================================================
# 4. CONDITIONAL FORMATTING, DATE PARSING & DATA EXTRACTION HELPERS
# ==============================================================================
def _to_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float, np.number)):
        f = float(val)
        return None if (np.isnan(f) or np.isinf(f)) else f
    try:
        s = str(val).strip().replace(",", "").replace("$", "").replace("VND", "").strip()
        is_pct = s.endswith("%")
        s = s.rstrip("%").strip()
        if not s or s.lower() in {"-", "—", "n/a", "nan", "none", "null"}:
            return None
        num = float(s)
        if np.isnan(num) or np.isinf(num):
            return None
        return num / 100.0 if is_pct else num
    except ValueError:
        return None


def _to_pct_decimal(val: Any, pct_point_threshold: float = 1.5) -> float | None:
    """
    Convert a percentage-like value into decimal form (e.g., 58.7% -> 0.587).
    If a numeric value exceeds `pct_point_threshold` in magnitude (e.g. 58.7 instead of 0.587),
    normalize by dividing by 100.
    """
    num = _to_float(val)
    if num is None:
        return None
    if abs(num) > pct_point_threshold:
        return num / 100.0
    return num


def _parse_dates_chronological(series: pd.Series) -> pd.Series:
    """Reliably parse ISO (YYYY-MM-DD), DD/MM/YYYY, and datetime64 series into pd.Timestamp."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return pd.to_datetime(series, errors="coerce")

    s_str = series.astype(str).str.strip().str.replace(" 00:00:00", "", regex=False)
    iso_mask = s_str.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}$")
    out = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")

    if iso_mask.any():
        out.loc[iso_mask] = pd.to_datetime(s_str.loc[iso_mask], errors="coerce", format="mixed")
    if (~iso_mask).any():
        try:
            out.loc[~iso_mask] = pd.to_datetime(s_str.loc[~iso_mask], errors="coerce", dayfirst=True, format="mixed")
        except TypeError:
            out.loc[~iso_mask] = pd.to_datetime(s_str.loc[~iso_mask], errors="coerce", dayfirst=True)
    return out


def _format_date_display(series: pd.Series) -> pd.Series:
    """Format timestamps cleanly as DD/MM/YYYY without 00:00:00 clutter."""
    parsed = _parse_dates_chronological(series)
    if parsed.notna().sum() >= max(1, int(len(series) * 0.5)):
        return parsed.dt.strftime("%d/%m/%Y").fillna(series.astype(str))
    return series.astype(str).str.replace(" 00:00:00", "", regex=False).str.strip()


def get_sign_color(val: Any) -> str:
    """Strict conditional formatting: < 0 Red, > 0 Green, == 0 or missing Neutral Gray."""
    num = _to_float(val)
    if num is None or abs(num) <= ZERO_TOL:
        return COLOR_ZERO
    return COLOR_POS if num > 0 else COLOR_NEG


def style_signed_cell(val: Any) -> str:
    color = get_sign_color(val)
    weight = "600" if color != COLOR_ZERO else "400"
    return f"color: {color}; font-weight: {weight};"


def _apply_cell_map(styler: Any, fn: Any, subset: list[str]) -> Any:
    if hasattr(styler, "map"):
        return styler.map(fn, subset=subset)
    return styler.applymap(fn, subset=subset)


def style_financial_dataframe(
    df: pd.DataFrame,
    signed_cols: list[str] | None = None,
    format_map: dict[str, str] | None = None,
    extra_col_stylers: dict[str, Any] | None = None,
    highlight_col: str | None = None,
    highlight_value: str | None = None,
):
    """Apply consistent conditional formatting and optional stock row highlighting."""
    clean_df = sanitize_dataframe_labels(df)
    clean_df = clean_df.replace({None: np.nan, "None": np.nan, "nan": np.nan})
    styler = clean_df.style

    if (
        highlight_col
        and highlight_value
        and highlight_value not in {"All", "All Holdings"}
        and highlight_col in clean_df.columns
    ):
        target_upper = str(highlight_value).strip().upper()

        def _row_hl(row: pd.Series) -> list[str]:
            cell_str = str(row[highlight_col]).strip().upper()
            if target_upper in cell_str:
                return [f"background-color: {COLOR_LIGHT_PINK_SOFT}; font-weight: 700;"] * len(row)
            return [""] * len(row)

        styler = styler.apply(_row_hl, axis=1)

    if signed_cols:
        valid_signed = [c for c in signed_cols if c in clean_df.columns]
        if valid_signed:
            styler = _apply_cell_map(styler, style_signed_cell, valid_signed)

    if extra_col_stylers:
        for col_name, fn in extra_col_stylers.items():
            if col_name in clean_df.columns:
                styler = _apply_cell_map(styler, fn, [col_name])

    if format_map:
        valid_fmt = {k: v for k, v in format_map.items() if k in clean_df.columns}
        if valid_fmt:
            styler = styler.format(valid_fmt, na_rep="—")

    return styler


def render_kpi_card(
    label: str,
    value: Any,
    fmt: str = "{:+.2%}",
    date_tag: str = "",
    subtitle: str = "",
    tooltip: str = "",
    conditional: bool = True,
    accent_color: str | None = None,
) -> None:
    """Render an interactive KPI card with conditional color, date tag, and hover tooltip."""
    num = _to_float(value)
    if num is None:
        display_val = "—"
        val_color = COLOR_ZERO
    else:
        clean_num = 0.0 if abs(num) <= ZERO_TOL else num
        display_val = fmt.format(clean_num)
        val_color = get_sign_color(clean_num) if conditional else (accent_color or COLOR_NAVY)

    border_top = accent_color or (
        val_color if conditional and num is not None and abs(num) > ZERO_TOL else COLOR_NAVY
    )
    tip_text = tooltip or subtitle or label
    date_html = f'<div class="s04-kpi-date">{html.escape(date_tag)}</div>' if date_tag else ""
    sub_html = (
        f'<div class="s04-kpi-sub">{html.escape(sanitize_ui_text(subtitle, subtitle))}</div>'
        if subtitle
        else ""
    )

    st.markdown(
        f"""
        <div class="s04-kpi-card" style="border-top-color: {border_top};" title="{html.escape(tip_text)}">
            <div class="s04-kpi-tooltip">{html.escape(tip_text)}</div>
            <div class="s04-kpi-top">
                <div class="s04-kpi-label">{html.escape(label)}</div>
                <span class="s04-info-dot">i</span>
            </div>
            <div class="s04-kpi-val" style="color: {val_color};">{html.escape(display_val)}</div>
            {date_html}
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _norm_token(s: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())




def _pick_col(df: pd.DataFrame, candidates: list[str]) -> str | None:
    if df is None or df.empty:
        return None
    lower_cols = {str(c).strip().lower(): c for c in df.columns}
    norm_cols = {_norm_token(c): c for c in df.columns}

    for cand in candidates:
        if cand in df.columns:
            return cand
        lc = cand.strip().lower()
        if lc in lower_cols:
            return lower_cols[lc]
        nc = _norm_token(cand)
        if nc in norm_cols:
            return norm_cols[nc]

    for cand in candidates:
        nc = _norm_token(cand)
        if len(nc) < 3:
            continue
        for ncol, orig_col in norm_cols.items():
            if nc in ncol:
                return orig_col
    return None








def _detect_signed_columns(df: pd.DataFrame, exclude: set[str] | None = None) -> list[str]:
    exclude = exclude or set()
    keywords = (
        "return",
        "pnl",
        "p&l",
        "profit",
        "loss",
        "gain",
        "diff",
        "excess",
        "active",
        "alpha",
        "outperform",
        "relative",
        "change",
        "spread",
        "buffer",
        "r_",
    )
    signed = []
    for col in df.columns:
        if col in exclude:
            continue
        col_l = str(col).lower()
        if any(kw in col_l for kw in keywords):
            s_num = pd.to_numeric(df[col], errors="coerce")
            if s_num.notna().any():
                signed.append(col)
    return signed


def _infer_format_map(df: pd.DataFrame) -> dict[str, str]:
    fmt_map: dict[str, str] = {}
    for col in df.columns:
        s_num = pd.to_numeric(df[col], errors="coerce").dropna()
        if s_num.empty:
            continue
        col_l = str(col).lower()
        if any(k in col_l for k in ("return", "weight", "alloc", "pct", "%", "alpha", "vol", "error", "rate", "r_", "buffer")):
            is_signed = any(s in col_l for s in ("return", "alpha", "excess", "diff", "gain", "active", "outperform", "r_", "buffer"))
            if s_num.abs().max() > 1.5:
                fmt_map[col] = "{:+.2f}%" if is_signed else "{:.2f}%"
            else:
                fmt_map[col] = "{:+.2%}" if is_signed else "{:.2%}"
        elif any(k in col_l for k in ("pnl", "p&l", "profit", "loss", "gain", "value", "capital", "price", "cash", "dividend")):
            is_signed = any(s in col_l for s in ("pnl", "p&l", "profit", "loss", "gain"))
            fmt_map[col] = "{:+,.0f}" if is_signed else "{:,.2f}"
        elif any(k in col_l for k in ("qty", "quantity", "shares", "units")):
            fmt_map[col] = "{:,.0f}"
        else:
            fmt_map[col] = "{:,.2f}"
    return fmt_map


# ==============================================================================
# 5. SECTION 1 & 2 – PORTFOLIO OVERVIEW & BENCHMARK COMPARISON (BASE = 100)
# ==============================================================================
def _filter_to_monitoring_window(df: pd.DataFrame, date_col: str) -> pd.DataFrame:
    """
    Slice `df` to the monitoring window (26/10/2026 – 04/12/2026) and sort chronologically ascending,
    preserving any explicit initial/start baseline row.
    """
    work = df.copy()
    raw_str = work[date_col].astype(str).str.strip()
    is_init_label = raw_str.str.lower().str.contains(r"\b(?:init|initial|start|base|week\s*0)\b", regex=True, na=False)

    work["_ts"] = _parse_dates_chronological(work[date_col])
    if is_init_label.any():
        work.loc[is_init_label & work["_ts"].isna(), "_ts"] = MONITOR_START_TS

    valid_ts = work["_ts"].notna()
    if valid_ts.any():
        work = work.loc[valid_ts].sort_values("_ts", ascending=True).reset_index(drop=True)
        in_window = work[(work["_ts"] >= MONITOR_START_TS) & (work["_ts"] <= MONITOR_END_TS)]
        if len(in_window) >= 2:
            work = in_window.reset_index(drop=True)
    return work


def _locate_performance_df(context: dict[str, Any]) -> pd.DataFrame:
    """Portfolio vs. VN-Index series from sheet '4.4 Benchmark'."""
    cols = ["Date", "VN-INDEX", "r_Portfolio", "r_VNIndex", "Portfolio_100", "VNIndex_100"]
    return context["mon"]["df_bench"][cols].copy()


def _build_clean_performance_series(raw_df: pd.DataFrame) -> pd.DataFrame:
    out = pd.DataFrame(
        {
            "Date": raw_df["Date"].dt.strftime("%d/%m/%Y"),
            "Portfolio Index": raw_df["Portfolio_100"],
            "VN-Index Index": raw_df["VNIndex_100"],
        }
    )
    out["Performance Difference"] = out["Portfolio Index"] - out["VN-Index Index"]
    return out


def _compute_authoritative_portfolio_valuation(context: dict[str, Any]) -> dict[str, float]:
    """Mark-to-market value on the last monitoring date: shares x latest price + remaining cash."""
    mon = context["mon"]
    last = mon["df_stop"].iloc[-1]
    return {
        "initial_capital": float(mon["initial_capital_vnd"]),
        "stock_market_value": float(last["Equity_Value_VND"]),
        "remaining_cash": float(mon["residual_cash"]),
        "portfolio_value": float(last["Portfolio_Value_VND"]),
        "portfolio_pnl": float(last["Portfolio_PnL_VND"]),
        "portfolio_return": float(last["Portfolio_Cum_Return"]),
    }


def _compute_independent_vnindex_return(raw_perf_df: pd.DataFrame) -> float:
    level = raw_perf_df["VN-INDEX"]
    return float(level.iloc[-1] / level.iloc[0] - 1.0)


def render_overview_and_benchmark(context: dict[str, Any], raw_perf_df: pd.DataFrame) -> None:
    """
    Render:
      1. Portfolio Overview (4 compact KPI cards reconciled directly to the Excel valuation table)
      2. Portfolio Performance & Benchmark Comparison (Interactive Base = 100 chart + collapsed detail expanders)
    """
    render_section_header(
        "1. Portfolio Overview",
        "Actual Monitoring Period: 26/10/2026 – 04/12/2026 | Data as of: 04/12/2026",
    )

    valuation = _compute_authoritative_portfolio_valuation(context)
    initial_val = valuation["initial_capital"] or INITIAL_CAPITAL_VND
    latest_val = valuation["portfolio_value"]
    total_pnl = valuation["portfolio_pnl"]
    cum_return = valuation["portfolio_return"]

    # 2. Calculate VN-Index Benchmark Return independently over 26/10/2026 – 04/12/2026
    bench_return = _compute_independent_vnindex_return(raw_perf_df)

    clean_perf = _build_clean_performance_series(raw_perf_df)

    c1, c2, c3, c4 = st.columns(4, gap="medium")
    with c1:
        render_kpi_card(
            label="Latest Portfolio Value",
            value=latest_val,
            fmt="VND {:,.0f}",
            date_tag="As of 04/12/2026",
            subtitle=f"Initial Capital: VND {initial_val:,.0f}",
            tooltip=(
                "Latest Portfolio Value as of 04/12/2026 = DHG Market Value + BMP Market Value + "
                "GMD Market Value + Remaining Cash."
            ),
            conditional=False,
            accent_color=COLOR_NAVY,
        )
    with c2:
        render_kpi_card(
            label="Total Profit / Loss (VND)",
            value=total_pnl,
            fmt="VND {:+,.0f}",
            date_tag="26/10/2026 – 04/12/2026",
            subtitle="Net monetary gain / loss vs. initial capital",
            tooltip="Total Profit / Loss (VND) = Latest Portfolio Value − Initial Capital (VND 5,000,000,000).",
            conditional=True,
        )
    with c3:
        render_kpi_card(
            label="Portfolio Cumulative Return (%)",
            value=cum_return,
            fmt="{:+.2%}",
            date_tag="26/10/2026 – 04/12/2026",
            subtitle="Approved portfolio total cumulative return",
            tooltip="Portfolio Cumulative Return (%) = (Portfolio P/L / Initial Capital) × 100.",
            conditional=True,
        )
    with c4:
        render_kpi_card(
            label="VN-Index Benchmark Return (%)",
            value=bench_return,
            fmt="{:+.2%}",
            date_tag="26/10/2026 – 04/12/2026",
            subtitle="Market benchmark return over same period",
            tooltip="Cumulative percentage return of the VN-Index benchmark across 26/10/2026 – 04/12/2026.",
            conditional=True,
        )

    # --------------------------------------------------------------------------
    # Section 2: Portfolio Performance & Benchmark Comparison
    # --------------------------------------------------------------------------
    render_section_header(
        "2. Portfolio Performance & Benchmark Comparison",
        "Normalized Base = 100 Trajectory | Monitoring Period: 26/10/2026 – 04/12/2026",
    )

    if not clean_perf.empty:
        ctrl_col1, ctrl_col2 = st.columns([1.15, 1.35], gap="large")
        with ctrl_col1:
            series_focus = st.radio(
                "Highlight Series",
                options=["Compare Both Series", "Approved Portfolio", "VN-Index Benchmark"],
                index=0,
                horizontal=True,
                key="s04_series_focus_selector",
            )
        with ctrl_col2:
            obs_dates = clean_perf["Date"].tolist()
            if len(obs_dates) >= 2:
                d_start, d_end = st.select_slider(
                    "Observation Date Window (26/10/2026 – 04/12/2026)",
                    options=obs_dates,
                    value=(obs_dates[0], obs_dates[-1]),
                    key="s04_chart_obs_window",
                )
                i0, i1 = obs_dates.index(d_start), obs_dates.index(d_end)
                if i0 > i1:
                    i0, i1 = i1, i0
                df_chart = clean_perf.iloc[i0 : i1 + 1].copy()
            else:
                df_chart = clean_perf.copy()

        p_base = float(df_chart["Portfolio Index"].iloc[0])
        b_base = float(df_chart["VN-Index Index"].iloc[0])
        df_chart["Chart_Port"] = 100.0 * (df_chart["Portfolio Index"] / p_base)
        df_chart["Chart_Bench"] = 100.0 * (df_chart["VN-Index Index"] / b_base)
        df_chart["Chart_Diff"] = df_chart["Chart_Port"] - df_chart["Chart_Bench"]

        end_diff = float(df_chart["Chart_Diff"].iloc[-1])
        win_port_ret = (float(df_chart["Chart_Port"].iloc[-1]) / 100.0) - 1.0
        win_bench_ret = (float(df_chart["Chart_Bench"].iloc[-1]) / 100.0) - 1.0
        rel_word = (
            "Outperformed VN-Index"
            if end_diff > ZERO_TOL
            else ("Underperformed VN-Index" if end_diff < -ZERO_TOL else "Matched VN-Index")
        )
        diff_color = get_sign_color(end_diff)

        st.markdown(
            f"""
            <div class="s04-callout" style="border-left-color: {diff_color};">
                <strong>Relative Benchmark Performance ({html.escape(df_chart['Date'].iloc[0])} → {html.escape(df_chart['Date'].iloc[-1])}):</strong>
                Approved Portfolio <strong style="color: {diff_color};">{rel_word} by {end_diff:+.2f} pts ({(win_port_ret - win_bench_ret):+.2%})</strong>
                &nbsp;|&nbsp; Portfolio: <strong style="color: {get_sign_color(win_port_ret)};">{win_port_ret:+.2%}</strong>
                &nbsp;vs.&nbsp; VN-Index: <strong style="color: {get_sign_color(win_bench_ret)};">{win_bench_ret:+.2%}</strong>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if HAS_PLOTLY:
            port_opacity = 0.28 if series_focus == "VN-Index Benchmark" else 1.0
            bench_opacity = 0.28 if series_focus == "Approved Portfolio" else 1.0
            port_width = 4.0 if series_focus == "Approved Portfolio" else 3.0
            bench_width = 4.0 if series_focus == "VN-Index Benchmark" else 2.5

            fig = go.Figure()
            fig.add_trace(
                go.Scatter(
                    x=df_chart["Date"],
                    y=df_chart["Chart_Port"],
                    mode="lines+markers",
                    name="Approved Portfolio (Base = 100)",
                    opacity=port_opacity,
                    line=dict(color=COLOR_TERRACOTTA, width=port_width),
                    marker=dict(size=7, color=COLOR_TERRACOTTA, line=dict(width=1.4, color=COLOR_WHITE)),
                    customdata=np.stack([df_chart["Chart_Bench"], df_chart["Chart_Diff"]], axis=-1),
                    hovertemplate=(
                        "<b>Date:</b> %{x}<br>"
                        "<b>Approved Portfolio (Base = 100):</b> %{y:.2f}<br>"
                        "<b>VN-Index Benchmark (Base = 100):</b> %{customdata[0]:.2f}<br>"
                        "<b>Performance Difference:</b> %{customdata[1]:+.2f} pts"
                        "<extra></extra>"
                    ),
                )
            )
            fig.add_trace(
                go.Scatter(
                    x=df_chart["Date"],
                    y=df_chart["Chart_Bench"],
                    mode="lines+markers",
                    name="VN-Index Benchmark (Base = 100)",
                    opacity=bench_opacity,
                    line=dict(color=COLOR_NAVY, width=bench_width, dash="dash"),
                    marker=dict(size=6, color=COLOR_NAVY),
                    hovertemplate="<b>VN-Index Benchmark (Base = 100):</b> %{y:.2f}<extra></extra>",
                )
            )
            fig.add_hline(y=100.0, line_width=1, line_dash="dot", line_color=TEXT_MUTED, opacity=0.7)
            fig.update_layout(
                title=dict(
                    text="Approved Portfolio vs. VN-Index Benchmark (Normalized Base = 100 | 26/10/2026 – 04/12/2026)",
                    font=dict(size=14, color=COLOR_NAVY),
                    x=0.0,
                ),
                height=360,
                margin=dict(l=16, r=16, t=44, b=18),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor=COLOR_WHITE,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                yaxis=dict(
                    title="Normalized Index Level (Base = 100)",
                    gridcolor=BORDER_SUBTLE,
                    zeroline=False,
                ),
                xaxis=dict(
                    title="Monitoring Date",
                    gridcolor=BORDER_SUBTLE,
                    showspikes=True,
                    spikemode="across",
                    spikesnap="cursor",
                    spikecolor=COLOR_TERRACOTTA,
                    spikethickness=1,
                ),
                hovermode="x unified",
            )
            st.plotly_chart(fig, use_container_width=True)

        with st.expander("View Detailed Performance Data", expanded=False):
            st.caption("Simplified Normalized Performance Comparison (Monitoring Period: 26/10/2026 – 04/12/2026)")
            summary_perf_df = clean_perf[
                ["Date", "Portfolio Index", "VN-Index Index", "Performance Difference"]
            ].copy()
            st.dataframe(
                style_financial_dataframe(
                    summary_perf_df,
                    signed_cols=["Performance Difference"],
                    format_map={
                        "Portfolio Index": "{:,.2f}",
                        "VN-Index Index": "{:,.2f}",
                        "Performance Difference": "{:+,.2f}",
                    },
                ),
                use_container_width=True,
                hide_index=True,
            )

            if not raw_perf_df.empty and _nested_toggle(
                "View Technical Calculation Data", key="s04_toggle_tech_perf_data"
            ):
                st.caption(
                    "Full daily/weekly return and normalized index series for academic verification (26/10/2026 – 04/12/2026)."
                )
                date_c = _pick_col(raw_perf_df, ["Date", "date", "Trading Date", "Week", "Period"])
                tech_df = _filter_to_monitoring_window(raw_perf_df, date_c) if date_c else raw_perf_df.copy()
                if date_c:
                    tech_df[date_c] = _format_date_display(tech_df[date_c])
                tech_df = tech_df.drop(columns=["_ts"], errors="ignore")
                tech_signed = _detect_signed_columns(tech_df)
                tech_fmt = _infer_format_map(tech_df)
                st.dataframe(
                    style_financial_dataframe(tech_df, signed_cols=tech_signed, format_map=tech_fmt),
                    use_container_width=True,
                    hide_index=True,
                )
    else:
        st.warning("Normalized benchmark comparison series was not available in the loaded dataset.")


# ==============================================================================
# 6. SECTION 3 – INTERACTIVE HOLDINGS & STOP-LOSS MONITORING
# ==============================================================================




def _status_colors(status_label: str) -> tuple[str, str]:
    if status_label == "Triggered":
        return COLOR_NEG, BG_NEG
    if status_label == "Approaching Stop-Loss":
        return COLOR_WARN, BG_WARN
    return COLOR_POS, BG_POS


def _style_sl_status_cell(val: str) -> str:
    fg, bg = _status_colors(str(val))
    return f"color: {fg}; background-color: {bg}; font-weight: 700;"




def _build_stock_snapshots(context: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], pd.DataFrame]:
    """Latest snapshot and daily stop-loss log. Prices are in VND thousand, as in the workbook."""
    mon = context["mon"]
    df = mon["df_stop"]
    status_map = {"Stop-Loss Triggered": "Triggered", "Warning": "Approaching Stop-Loss"}
    snapshots: dict[str, dict[str, Any]] = {}
    rows: list[dict[str, Any]] = []
    for t in APPROVED_STOCKS:
        entry = float(df[t].iloc[0])
        stop = float(df[f"{t}_sl_price"].iloc[0])
        for _, r in df.iterrows():
            price = float(r[t])
            rows.append(
                {
                    "Date": r["DATE"].strftime("%d/%m/%Y"),
                    "Stock": t,
                    "Entry Price": entry,
                    "Current Price": price,
                    "Daily Return": r[f"{t}_daily_ret"],
                    "Current Return": r[f"{t}_cum_chg"],
                    "Stop-Loss Price": stop,
                    "Remaining Buffer (%)": (price - stop) / price,
                    "Status": status_map.get(r[f"{t}_status"], "Safe"),
                }
            )
        last = rows[-1]
        snapshots[t] = {
            "Stock": t,
            "Portfolio Weight": APPROVED_WEIGHTS[t],
            "Entry Price": entry,
            "Latest Price": last["Current Price"],
            "Current Return": last["Current Return"],
            "Stop-Loss Price": stop,
            "Remaining Buffer (VND)": last["Current Price"] - stop,
            "Remaining Buffer (%)": last["Remaining Buffer (%)"],
            "Status": last["Status"],
            "As of Date": last["Date"],
        }
    return snapshots, pd.DataFrame(rows)


def _build_holdings_df(context: dict[str, Any]) -> pd.DataFrame:
    """Shares and purchase cost from the execution table, valued at the latest price."""
    mon = context["mon"]
    lots = mon["df_exec"].set_index("Stock")
    last = mon["df_stop"].iloc[-1]
    rows = []
    for t in APPROVED_STOCKS:
        value = float(last[f"{t}_val_VND"])
        invested = float(lots.loc[t, "Value"])
        rows.append(
            {
                "Stock": t,
                "Approved Weight": APPROVED_WEIGHTS[t],
                "Quantity": float(lots.loc[t, "Quantity"]),
                "Entry Price": float(lots.loc[t, "Price on 26/10"]) / 1000.0,
                "Invested Capital": invested,
                "Latest Price": float(last[t]),
                "Market Value": value,
                "Unrealized P/L": value - invested,
                "Actual Weight": value / float(last["Portfolio_Value_VND"]),
            }
        )
    return pd.DataFrame(rows)


def _render_stock_monitor_card(snap: dict[str, Any], highlighted: bool = False) -> None:
    """Render an interactive stock position & visual stop-loss gauge card with the 7 core metrics."""
    tkr = snap["Stock"]
    w_pct = _to_pct_decimal(snap.get("Portfolio Weight"), pct_point_threshold=1.5) or APPROVED_WEIGHTS.get(tkr, 0.0)
    e_p = _to_float(snap.get("Entry Price"))
    c_p = _to_float(snap.get("Latest Price"))
    ret_v = _to_pct_decimal(snap.get("Current Return"), pct_point_threshold=1.5)
    s_p = _to_float(snap.get("Stop-Loss Price"))
    buf_vnd = _to_float(snap.get("Remaining Buffer (VND)"))
    buf_pct = _to_pct_decimal(snap.get("Remaining Buffer (%)"), pct_point_threshold=1.5)
    status_lbl = str(snap.get("Status") or "Safe")

    st_fg, st_bg = _status_colors(status_lbl)
    ret_color = get_sign_color(ret_v)
    buf_color = get_sign_color(buf_pct if buf_pct is not None else buf_vnd)

    entry_str = f"{e_p:,.2f}" if e_p is not None else "—"
    curr_str = f"{c_p:,.2f}" if c_p is not None else "—"
    sl_str = f"{s_p:,.2f}" if s_p is not None else "—"
    ret_str = f"{ret_v:+.2%}" if ret_v is not None else "—"

    if buf_pct is not None and buf_vnd is not None:
        buf_str = f"{buf_pct:+.2%} ({buf_vnd:+,.2f})"
    elif buf_pct is not None:
        buf_str = f"{buf_pct:+.2%}"
    elif buf_vnd is not None:
        buf_str = f"{buf_vnd:+,.2f}"
    else:
        buf_str = "—"

    if e_p is not None and c_p is not None and s_p is not None and e_p > s_p:
        upper_bound = max(e_p * 1.03, c_p * 1.02)
        span = max(upper_bound - s_p, 1.0)
        fill_pct = float(np.clip(((c_p - s_p) / span) * 100.0, 4.0, 100.0))
        entry_marker_pct = float(np.clip(((e_p - s_p) / span) * 100.0, 6.0, 96.0))
    else:
        fill_pct = 65.0 if status_lbl == "Safe" else (25.0 if status_lbl == "Approaching Stop-Loss" else 4.0)
        entry_marker_pct = 75.0

    panel_cls = "s04-stock-panel s04-stock-panel-active" if highlighted else "s04-stock-panel"
    gauge_tip = (
        f"{tkr} Stop-Loss Scale | Stop-Loss: {sl_str} | Current: {curr_str} | "
        f"Entry: {entry_str} | Buffer: {buf_str}"
    )

    st.markdown(
        f"""
        <div class="{panel_cls}">
            <div class="s04-stock-hdr">
                <div>
                    <span class="s04-stock-title">{html.escape(tkr)}</span>
                    <span class="s04-stock-weight-pill">Approved Weight: {w_pct:.1%}</span>
                </div>
                <span class="s04-status-badge" style="color: {st_fg}; background: {st_bg};">{html.escape(status_lbl)}</span>
            </div>
            <div class="s04-metric-grid">
                <div class="s04-metric-box">
                    <div class="s04-metric-lbl">Portfolio Weight</div>
                    <div class="s04-metric-val">{w_pct:.1%}</div>
                </div>
                <div class="s04-metric-box">
                    <div class="s04-metric-lbl">Entry Price</div>
                    <div class="s04-metric-val">{entry_str}</div>
                </div>
                <div class="s04-metric-box">
                    <div class="s04-metric-lbl">Latest Price (04/12/2026)</div>
                    <div class="s04-metric-val">{curr_str}</div>
                </div>
                <div class="s04-metric-box">
                    <div class="s04-metric-lbl">Current Return (%)</div>
                    <div class="s04-metric-val" style="color: {ret_color};">{ret_str}</div>
                </div>
                <div class="s04-metric-box">
                    <div class="s04-metric-lbl">Stop-Loss Price</div>
                    <div class="s04-metric-val">{sl_str}</div>
                </div>
                <div class="s04-metric-box">
                    <div class="s04-metric-lbl">Remaining Buffer to SL</div>
                    <div class="s04-metric-val" style="color: {buf_color};">{buf_str}</div>
                </div>
            </div>
            <div class="s04-gauge-wrap" title="{html.escape(gauge_tip)}">
                <div class="s04-gauge-labels">
                    <span>Stop-Loss: <strong>{sl_str}</strong></span>
                    <span>Current Price: <strong style="color: {st_fg};">{curr_str}</strong></span>
                    <span>Entry Price: <strong>{entry_str}</strong></span>
                </div>
                <div class="s04-gauge-track">
                    <div class="s04-gauge-fill" style="width: {fill_pct:.1f}%; background: {st_fg};"></div>
                    <div class="s04-gauge-marker" style="left: {entry_marker_pct:.1f}%;" title="Entry Price: {entry_str}"></div>
                </div>
                <div class="s04-gauge-foot">
                    <span>Stop-Loss Threshold</span>
                    <span>Vertical bar marks Entry Price</span>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _build_concise_attribution_df(
    df_holdings: pd.DataFrame,
    snapshots: dict[str, dict[str, Any]],
    valuation: dict[str, float | None],
) -> pd.DataFrame:
    """
    Build the concise 6-column Portfolio Attribution Summary Table reconciled with the
    Excel valuation table:
      Stock | Approved Weight | Invested Capital | Latest Price | Current Position Value | Actual Weight
    """
    rows: list[dict[str, Any]] = []
    if df_holdings is not None and not df_holdings.empty:
        work_h = df_holdings.copy()
        s_col = _pick_col(work_h, ["Stock", "Ticker", "Component", "Symbol", "Asset", "Item"])
        if s_col is None:
            work_h = work_h.reset_index()
            s_col = work_h.columns[0]

        w_col = _pick_col(work_h, ["Approved Weight", "Target Weight", "Weight"])
        inv_col = _pick_col(work_h, ["Initial Value (VND)", "Initial Value", "Invested Capital", "Cost Basis", "Purchase Value"])
        cur_val_col = _pick_col(
            work_h,
            [
                "Market Value (VND)",
                "Market Value",
                "Ending Value",
                "Current Value",
                "Position Value",
                "Adjusted Value",
            ],
        )
        act_w_col = _pick_col(work_h, ["Actual Weight", "Current Weight", "Ending Weight"])
        px_col = _pick_col(work_h, ["Latest Price", "Current Price", "Ending Price", "Close Price"])
        epx_col = _pick_col(work_h, ["Entry Price", "Purchase Price", "Buy Price", "Cost Price"])
        qty_col = _pick_col(work_h, ["Quantity", "Shares", "Units", "Volume"])

        for _, r in work_h.iterrows():
            raw_t = str(r.get(s_col, "")).strip().upper()
            if "TOTAL" in raw_t:
                continue
            tkr = next((t for t in APPROVED_STOCKS if re.search(rf"\b{t}\b", raw_t)), None)
            if tkr is None:
                continue

            snap = snapshots.get(tkr, {})
            app_w = _to_pct_decimal(r.get(w_col), pct_point_threshold=1.5) if w_col else None
            if app_w is None:
                app_w = APPROVED_WEIGHTS[tkr]

            qty_v = _to_float(r.get(qty_col)) if qty_col else None
            entry_px = (_to_float(r.get(epx_col)) if epx_col else None) or _to_float(snap.get("Entry Price"))
            latest_px = (_to_float(r.get(px_col)) if px_col else None) or _to_float(snap.get("Latest Price"))

            inv_cap = _to_float(r.get(inv_col)) if inv_col else None
            if inv_cap is None and qty_v and entry_px:
                inv_cap = qty_v * entry_px

            cur_val = _to_float(r.get(cur_val_col)) if cur_val_col else None
            if cur_val is None and qty_v and latest_px:
                cur_val = qty_v * latest_px
            elif cur_val is None and inv_cap is not None and snap.get("Current Return") is not None:
                cur_val = inv_cap * (1.0 + float(snap["Current Return"]))

            act_w = _to_pct_decimal(r.get(act_w_col), pct_point_threshold=1.5) if act_w_col else None

            rows.append(
                {
                    "Stock": tkr,
                    "Approved Weight": app_w,
                    "Invested Capital": inv_cap,
                    "Latest Price": latest_px,
                    "Current Position Value": cur_val,
                    "Actual Weight": act_w,
                }
            )

    if not rows and snapshots:
        init_cap = valuation.get("initial_capital") or INITIAL_CAPITAL_VND
        for tkr in APPROVED_STOCKS:
            snap = snapshots.get(tkr, {})
            app_w = APPROVED_WEIGHTS[tkr]
            inv_cap = init_cap * app_w
            ret_v = _to_pct_decimal(snap.get("Current Return"), pct_point_threshold=1.5)
            cur_val = inv_cap * (1.0 + ret_v) if ret_v is not None else None
            rows.append(
                {
                    "Stock": tkr,
                    "Approved Weight": app_w,
                    "Invested Capital": inv_cap,
                    "Latest Price": _to_float(snap.get("Latest Price")),
                    "Current Position Value": cur_val,
                    "Actual Weight": None,
                }
            )

    summary_df = pd.DataFrame(rows)
    if summary_df.empty:
        return summary_df

    tot_cur_stocks = pd.to_numeric(summary_df["Current Position Value"], errors="coerce").sum()
    rem_cash = valuation.get("remaining_cash")
    tot_portfolio_val = valuation.get("portfolio_value") or (
        (tot_cur_stocks + (rem_cash or 0.0)) if pd.notna(tot_cur_stocks) else np.nan
    )

    if summary_df["Actual Weight"].isna().all() and pd.notna(tot_portfolio_val) and tot_portfolio_val > ZERO_TOL:
        summary_df["Actual Weight"] = (
            pd.to_numeric(summary_df["Current Position Value"], errors="coerce") / tot_portfolio_val
        )

    if rem_cash is not None and rem_cash > 0 and pd.notna(tot_portfolio_val) and tot_portfolio_val > ZERO_TOL:
        cash_row = pd.DataFrame(
            [
                {
                    "Stock": "Remaining Cash",
                    "Approved Weight": 0.0,
                    "Invested Capital": rem_cash,
                    "Latest Price": np.nan,
                    "Current Position Value": rem_cash,
                    "Actual Weight": rem_cash / tot_portfolio_val,
                }
            ]
        )
        summary_df = pd.concat([summary_df, cash_row], ignore_index=True)

    return summary_df


def render_section_holdings_and_stoploss(context: dict[str, Any]) -> None:
    render_section_header(
        "3. Approved Portfolio Holdings & Stop-Loss Monitoring",
        "Approved Allocation: DHG 58.7% | BMP 23.2% | GMD 18.1% | Latest Status as of: 04/12/2026",
    )

    mon = context["mon"]
    df_holdings = _build_holdings_df(context)
    df_sl = mon["df_stop"][["DATE", *APPROVED_STOCKS, *[f"{t}_xl_status" for t in APPROVED_STOCKS]]]
    df_sl_calib = mon["df_calib"]
    valuation = _compute_authoritative_portfolio_valuation(context)
    snapshots, daily_history_df = _build_stock_snapshots(context)

    if "s04_active_stock" not in st.session_state:
        st.session_state["s04_active_stock"] = "All Holdings"

    sel_options = ["All Holdings", "DHG", "BMP", "GMD"]
    btn_cols = st.columns(4, gap="small")
    for idx, opt in enumerate(sel_options):
        is_active = st.session_state["s04_active_stock"] == opt
        btn_label = (
            "All Holdings (Overview)"
            if opt == "All Holdings"
            else f"{opt}  •  {APPROVED_WEIGHTS[opt]:.1%}"
        )
        with btn_cols[idx]:
            if st.button(
                btn_label,
                key=f"s04_stock_btn_{opt}",
                use_container_width=True,
                type="primary" if is_active else "secondary",
            ):
                st.session_state["s04_active_stock"] = opt
                st.rerun()

    active_stock = st.session_state["s04_active_stock"]

    if snapshots:
        if active_stock == "All Holdings":
            card_cols = st.columns(len(APPROVED_STOCKS), gap="medium")
            for c_col, tkr in zip(card_cols, APPROVED_STOCKS):
                with c_col:
                    _render_stock_monitor_card(snapshots[tkr], highlighted=False)
        else:
            if active_stock in snapshots:
                _render_stock_monitor_card(snapshots[active_stock], highlighted=True)

    st.markdown(
        """
        <div class="s04-callout">
            Stop-loss is a predefined price level used to limit potential investment losses.
            If a stock reaches or falls below this level, the investor should review the position
            and consider the appropriate action.
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.expander("View Daily Stop-Loss Monitoring History", expanded=False):
        st.caption("Daily Stop-Loss Monitoring Log (Actual Monitoring Period: 26/10/2026 – 04/12/2026)")
        default_hist_idx = (
            APPROVED_STOCKS.index(active_stock) if active_stock in APPROVED_STOCKS else 0
        )
        hist_stock = st.radio(
            "Select Stock for Daily Stop-Loss History",
            options=APPROVED_STOCKS,
            index=default_hist_idx,
            horizontal=True,
            key="s04_daily_sl_stock_filter",
        )

        if not daily_history_df.empty:
            stock_hist_df = daily_history_df[daily_history_df["Stock"] == hist_stock].copy()
            signed_hist = [
                c for c in ("Daily Return", "Current Return", "Remaining Buffer (%)") if c in stock_hist_df.columns
            ]
            st.dataframe(
                style_financial_dataframe(
                    stock_hist_df,
                    signed_cols=signed_hist,
                    format_map={
                        "Entry Price": "{:,.2f}",
                        "Current Price": "{:,.2f}",
                        "Daily Return": "{:+.2%}",
                        "Current Return": "{:+.2%}",
                        "Stop-Loss Price": "{:,.2f}",
                        "Remaining Buffer (%)": "{:+.2%}",
                    },
                    extra_col_stylers={"Status": _style_sl_status_cell},
                ),
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("Daily stop-loss log rows were not found in the active dataset.")

        if not df_sl.empty and _nested_toggle(
            "View Raw Daily Stop-Loss & Calibration Fields", key="s04_toggle_raw_sl_fields"
        ):
            st.caption("Complete daily monitoring records and volatility calibration parameters for academic verification.")
            st.dataframe(
                style_financial_dataframe(
                    df_sl,
                    signed_cols=_detect_signed_columns(df_sl),
                    format_map=_infer_format_map(df_sl),
                ),
                use_container_width=True,
                hide_index=True,
            )
            if not df_sl_calib.empty:
                st.markdown("**Stop-Loss Volatility & Risk Budget Calibration**")
                st.dataframe(
                    style_financial_dataframe(
                        df_sl_calib,
                        signed_cols=_detect_signed_columns(df_sl_calib),
                        format_map=_infer_format_map(df_sl_calib),
                    ),
                    use_container_width=True,
                    hide_index=True,
                )

    summary_attr_df = _build_concise_attribution_df(df_holdings, snapshots, valuation)
    if not summary_attr_df.empty:
        st.markdown("**Portfolio Position Attribution Summary**")
        st.dataframe(
            style_financial_dataframe(
                summary_attr_df,
                signed_cols=[],
                format_map={
                    "Approved Weight": "{:.1%}",
                    "Invested Capital": "VND {:,.0f}",
                    "Latest Price": "{:,.2f}",
                    "Current Position Value": "VND {:,.0f}",
                    "Actual Weight": "{:.2%}",
                },
                highlight_col="Stock",
                highlight_value=active_stock,
            ),
            use_container_width=True,
            hide_index=True,
        )

    with st.expander("View Portfolio Execution Details", expanded=False):
        st.caption(
            "Detailed share quantities, initial purchase prices, dividends receivable, and remaining cash balance."
        )
        rem_cash = valuation.get("remaining_cash")
        if rem_cash is not None:
            st.markdown(
                f"""
                <div class="s04-callout" style="border-left-color: {COLOR_SAGE};">
                    <strong>Uninvested / Remaining Cash Balance:</strong> VND {rem_cash:,.0f}
                </div>
                """,
                unsafe_allow_html=True,
            )

        if not df_holdings.empty:
            h_stock_col = _pick_col(df_holdings, ["Stock", "Ticker", "Component", "Symbol", "Asset", "Item"])
            st.dataframe(
                style_financial_dataframe(
                    df_holdings,
                    signed_cols=_detect_signed_columns(df_holdings),
                    format_map=_infer_format_map(df_holdings),
                    highlight_col=h_stock_col,
                    highlight_value=active_stock,
                ),
                use_container_width=True,
                hide_index=True,
            )


# ==============================================================================
# 7. SECTION 4 – RISK-ADJUSTED PERFORMANCE (MONITORING PERIOD: 26/10–04/12/2026)
# ==============================================================================




def _compute_monitoring_risk_ratios(context: dict[str, Any]) -> dict[str, Any]:
    """The four ratios exactly as `data_loader.py` computes them (matches sheet '4.4B')."""
    m = context["ratios"]["metrics"]
    return {
        "Sharpe Ratio": m["sharpe_p"],
        "Jensen's Alpha": m["jensens_alpha"],
        "Information Ratio": m["info_ratio"],
        "Treynor Ratio": m["treynor_p"],
        "Annualized Return": m["ann_rp"],
        "Benchmark Annualized Return": m["ann_rm"],
        "Annualized Volatility": m["ann_vol_p"],
        "Portfolio Beta": m["beta_p"],
        "Pre-investment Beta": m["beta_p_pre"],
        "Tracking Error": m["ann_te"],
        "Risk-Free Rate": m["rf_annual"],
        "Observations": m["sim_obs"],
        "df_sim": context["ratios"]["df_sim"],
    }


def _extract_multi_period_ratios_table(context: dict[str, Any]) -> pd.DataFrame:
    """Portfolio vs. VN-Index over the monitoring window."""
    m = context["ratios"]["metrics"]
    col_p, col_m = "Portfolio (26/10–04/12/2026)", "VN-Index (26/10–04/12/2026)"
    return pd.DataFrame(
        [
            {"Metric": "Sharpe Ratio", col_p: m["sharpe_p"], col_m: m["sharpe_m"]},
            {"Metric": "Treynor Ratio", col_p: m["treynor_p"], col_m: m["treynor_m"]},
        ]
    )


def render_section_risk_adjusted_performance(context: dict[str, Any]) -> None:
    render_section_header(
        "4. Risk-Adjusted Performance",
        "Actual Monitoring Period: 26/10/2026 – 04/12/2026 | Benchmark: VN-Index",
    )

    mon_ratios = _compute_monitoring_risk_ratios(context)

    r1, r2, r3, r4 = st.columns(4, gap="medium")
    ratio_specs = [
        (r1, "Sharpe Ratio", "{:+.2f}"),
        (r2, "Jensen's Alpha", "{:+.2%}"),
        (r3, "Information Ratio", "{:+.2f}"),
        (r4, "Treynor Ratio", "{:+.2f}"),
    ]
    for col_obj, metric_name, fmt_str in ratio_specs:
        meta = RATIO_METADATA[metric_name]
        with col_obj:
            render_kpi_card(
                label=metric_name,
                value=mon_ratios.get(metric_name),
                fmt=fmt_str,
                date_tag="26/10/2026 – 04/12/2026",
                subtitle=meta["short"],
                tooltip=meta["tooltip"],
                conditional=True,
            )

    ann_ret = mon_ratios.get("Annualized Return")
    bench_ret = mon_ratios.get("Benchmark Annualized Return")
    ann_vol = mon_ratios.get("Annualized Volatility")
    beta = mon_ratios.get("Portfolio Beta")
    te = mon_ratios.get("Tracking Error")
    rf = mon_ratios.get("Risk-Free Rate")
    obs_n = mon_ratios.get("Observations")

    ann_ret_str = f"{ann_ret:+.2%}" if ann_ret is not None else "—"
    bench_ret_str = f"{bench_ret:+.2%}" if bench_ret is not None else "—"
    ann_vol_str = f"{ann_vol:.2%}" if ann_vol is not None else "—"
    beta_str = f"{beta:.2f}" if beta is not None else "—"
    te_str = f"{te:.2%}" if te is not None else "—"
    rf_str = f"{rf:.2%}" if rf is not None else "—"
    obs_str = f"{obs_n} trading days" if obs_n is not None else "26/10 – 04/12/2026"

    st.markdown(
        f"""
        <div style="margin-top: 12px;" class="s04-support-strip">
            <div class="s04-support-item">
                <span>Annualized Portfolio Return</span>
                <strong style="color: {get_sign_color(ann_ret)};">{ann_ret_str}</strong>
            </div>
            <div class="s04-support-item">
                <span>VN-Index Annualized Return</span>
                <strong style="color: {get_sign_color(bench_ret)};">{bench_ret_str}</strong>
            </div>
            <div class="s04-support-item">
                <span>Annualized Volatility</span>
                <strong>{ann_vol_str}</strong>
            </div>
            <div class="s04-support-item">
                <span>Beta (monitoring) – used in Treynor</span>
                <strong>{beta_str}</strong>
            </div>
            <div class="s04-support-item">
                <span>Beta (5Y pre-investment) – used in Jensen</span>
                <strong>{mon_ratios["Pre-investment Beta"]:.2f}</strong>
            </div>
            <div class="s04-support-item">
                <span>Annualized Tracking Error</span>
                <strong>{te_str}</strong>
            </div>
            <div class="s04-support-item">
                <span>Risk-Free Rate (Annualized)</span>
                <strong>{rf_str}</strong>
            </div>
            <div class="s04-support-item">
                <span>Monitoring Sample Window</span>
                <strong>{html.escape(obs_str)}</strong>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    ratio_names = ["Sharpe Ratio", "Jensen's Alpha (%)", "Information Ratio", "Treynor Ratio"]
    raw_vals = [
        mon_ratios.get("Sharpe Ratio"),
        (mon_ratios.get("Jensen's Alpha") * 100.0) if mon_ratios.get("Jensen's Alpha") is not None else None,
        mon_ratios.get("Information Ratio"),
        mon_ratios.get("Treynor Ratio"),
    ]
    if HAS_PLOTLY and any(v is not None for v in raw_vals):
        plot_names = [n for n, v in zip(ratio_names, raw_vals) if v is not None]
        plot_vals = [float(v) for v in raw_vals if v is not None]
        bar_colors = [get_sign_color(v) for v in plot_vals]
        text_labels = [
            f"{v:+.2f}%" if "Alpha" in n else f"{v:+.2f}"
            for n, v in zip(plot_names, plot_vals)
        ]

        fig_ratios = go.Figure(
            data=[
                go.Bar(
                    x=plot_names,
                    y=plot_vals,
                    marker_color=bar_colors,
                    text=text_labels,
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="<b>%{x}</b><br>Value: %{text}<extra></extra>",
                )
            ]
        )
        fig_ratios.add_hline(y=0.0, line_width=1.2, line_color=COLOR_NAVY)
        fig_ratios.update_layout(
            title=dict(
                text="Risk-Adjusted Performance Summary (26/10/2026 – 04/12/2026)",
                font=dict(size=14, color=COLOR_NAVY),
                x=0.0,
            ),
            height=290,
            margin=dict(l=16, r=16, t=42, b=16),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor=COLOR_WHITE,
            yaxis=dict(title="Ratio / Percentage Points", gridcolor=BORDER_SUBTLE, zeroline=False),
            xaxis=dict(title="", gridcolor=BORDER_SUBTLE),
            showlegend=False,
        )
        st.plotly_chart(fig_ratios, use_container_width=True)

    with st.expander("View Multi-Period Ratio Comparison & Underlying Inputs", expanded=False):
        st.caption(
            "Risk-adjusted performance metrics evaluated across the actual monitoring period (26/10/2026 – 04/12/2026) "
            "and the VN-Index benchmark."
        )
        comp_df = _extract_multi_period_ratios_table(context)
        if not comp_df.empty:
            signed_comp = _detect_signed_columns(comp_df)
            for col in comp_df.columns:
                if any(k in col.lower() for k in ("portfolio (", "vn-index (")):
                    if col not in signed_comp:
                        signed_comp.append(col)
            st.dataframe(
                style_financial_dataframe(
                    comp_df,
                    signed_cols=signed_comp,
                    format_map=_infer_format_map(comp_df),
                ),
                use_container_width=True,
                hide_index=True,
            )

        df_sim = mon_ratios.get("df_sim")
        if isinstance(df_sim, pd.DataFrame) and not df_sim.empty and _nested_toggle(
            "View Daily Return Series Used for Ratios (26/10/2026 – 04/12/2026)",
            key="s04_toggle_ratio_daily_returns",
        ):
            date_c = _pick_col(df_sim, ["Date", "date", "Trading Date", "Week", "Period"])
            sim_disp = _filter_to_monitoring_window(df_sim, date_c) if date_c else df_sim.copy()
            if date_c:
                sim_disp[date_c] = _format_date_display(sim_disp[date_c])
            sim_disp = sim_disp.drop(columns=["_ts"], errors="ignore")
            st.dataframe(
                style_financial_dataframe(
                    sim_disp,
                    signed_cols=_detect_signed_columns(sim_disp),
                    format_map=_infer_format_map(sim_disp),
                ),
                use_container_width=True,
                hide_index=True,
            )




def render_section_scenario_analysis(context: dict[str, Any]) -> None:
    """Render workbook-based scenario projections for 2026–2030 only."""
    mon = context["mon"]
    cagr_map = mon.get("cagr_map", {})
    projections = mon.get("scenario_projections", {})

    if not cagr_map or not projections:
        st.warning("Scenario projection data is unavailable in the approved workbook.")
        return

    render_section_header("Scenario Analysis (2026–2030)")
    st.caption(
        "Forward-looking projections for 2026–2030 based on the CAGR assumptions "
        "in the approved workbook."
    )

    scenario_options = ["Worst Case", "Base Case", "Best Case"]
    available_scenarios = [name for name in scenario_options if name in projections]
    if not available_scenarios:
        st.warning("No recognized scenario projection is available.")
        return

    scenario = st.selectbox(
        "Select Scenario",
        options=available_scenarios,
        index=available_scenarios.index("Base Case") if "Base Case" in available_scenarios else 0,
        key="s04_scenario_selector",
    )

    selected = projections[scenario].copy()
    if "YEAR" not in selected.columns:
        st.error("Scenario projection data is missing the YEAR column. Please check data_loader.py.")
        return

    selected["YEAR"] = pd.to_numeric(selected["YEAR"], errors="coerce")
    selected = selected.loc[
        selected["YEAR"].between(2026, 2030, inclusive="both")
    ].copy()
    selected = selected.dropna(subset=["YEAR"]).sort_values("YEAR").reset_index(drop=True)
    selected["YEAR"] = selected["YEAR"].astype(int)

    required_value_cols = ["Portfolio (VND)", "VN-Index (VND)"]
    missing_cols = [col for col in required_value_cols if col not in selected.columns]
    if missing_cols:
        st.error(
            "Scenario projection data is missing required column(s): "
            + ", ".join(missing_cols)
            + ". Please verify the worksheet-to-dataframe mapping in data_loader.py."
        )
        return

    if 2030 not in selected["YEAR"].values:
        st.error(
            "The 2030 projection row was not found in the loaded scenario data. "
            "Please verify that data_loader.py reads the latest STEP 4 FINAL.xlsx workbook."
        )
        return

    cagr = cagr_map.get("TOTAL PORTFOLIO", {}).get(scenario)
    vn_cagr = cagr_map.get("VN-INDEX", {}).get(scenario)
    if cagr is None or vn_cagr is None:
        st.error("Portfolio or VN-Index CAGR assumption is missing for the selected scenario.")
        return

    final_row = selected.loc[selected["YEAR"] == 2030].iloc[-1]
    final_portfolio_value = _to_float(final_row["Portfolio (VND)"])
    final_benchmark_value = _to_float(final_row["VN-Index (VND)"])

    if final_portfolio_value is None or final_benchmark_value is None:
        st.error("The 2030 portfolio or VN-Index projection value is missing or invalid.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        render_kpi_card(
            label="Portfolio CAGR",
            value=cagr,
            fmt="{:.2%}",
            date_tag=scenario,
            subtitle="Annualized portfolio growth assumption",
            conditional=False,
            accent_color=COLOR_NAVY,
        )
    with col2:
        render_kpi_card(
            label="VN-Index CAGR",
            value=vn_cagr,
            fmt="{:.2%}",
            date_tag=scenario,
            subtitle="Annualized benchmark growth assumption",
            conditional=False,
            accent_color=COLOR_NAVY,
        )
    with col3:
        render_kpi_card(
            label="Portfolio Value in 2030",
            value=final_portfolio_value / 1e9,
            fmt="VND {:,.2f}B",
            date_tag="End of projection period",
            subtitle=f"{scenario} scenario | VN-Index value in 2030: VND {final_benchmark_value / 1e9:,.2f}B",
            tooltip=(
                "Projected portfolio value at the end of 2030, read from the selected "
                "scenario projection in the approved workbook."
            ),
            conditional=False,
            accent_color=COLOR_NAVY,
        )

    if HAS_PLOTLY:
        fig = go.Figure()
        fig.add_trace(
            go.Scatter(
                x=selected["YEAR"],
                y=pd.to_numeric(selected["Portfolio (VND)"], errors="coerce") / 1e9,
                mode="lines+markers",
                name="Portfolio",
                line=dict(color=COLOR_TERRACOTTA, width=3),
                hovertemplate="Year %{x}<br>Portfolio: VND %{y:,.2f}B<extra></extra>",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=selected["YEAR"],
                y=pd.to_numeric(selected["VN-Index (VND)"], errors="coerce") / 1e9,
                mode="lines+markers",
                name="VN-Index",
                line=dict(color=COLOR_NAVY, width=2, dash="dash"),
                hovertemplate="Year %{x}<br>VN-Index: VND %{y:,.2f}B<extra></extra>",
            )
        )
        fig.update_layout(
            title=f"{scenario}: Portfolio vs. VN-Index (2026–2030)",
            height=360,
            paper_bgcolor=COLOR_WHITE,
            plot_bgcolor=COLOR_WHITE,
            yaxis_title="Projected Value (VND Billion)",
            xaxis_title="Year",
            margin=dict(l=18, r=18, t=48, b=20),
            hovermode="x unified",
            legend=dict(orientation="h", y=1.12, x=1, xanchor="right"),
        )
        fig.update_xaxes(
            tickmode="array",
            tickvals=[2026, 2027, 2028, 2029, 2030],
            ticktext=["2026", "2027", "2028", "2029", "2030"],
            range=[2025.8, 2030.2],
        )
        fig.update_yaxes(gridcolor=BORDER_SUBTLE)
        st.plotly_chart(fig, use_container_width=True)

    with st.expander("View Detailed Scenario Projection (2026–2030)", expanded=False):
        display = selected.copy()
        for col in display.columns:
            if col != "YEAR":
                display[col] = display[col].map(
                    lambda x: f"{float(x):,.0f}" if pd.notna(_to_float(x)) else "—"
                )
        st.dataframe(display, use_container_width=True, hide_index=True)

    weight_map = mon.get("init_cap_map", {})
    initial_capital = _to_float(mon.get("initial_capital_vnd")) or INITIAL_CAPITAL_VND
    assumptions_rows = []
    for asset in [*APPROVED_STOCKS, "TOTAL PORTFOLIO", "VN-INDEX"]:
        asset_scenarios = cagr_map.get(asset, {})
        asset_cagr = asset_scenarios.get(scenario) if isinstance(asset_scenarios, dict) else None
        if asset_cagr is None:
            continue
        weight = (
            _to_float(weight_map.get(asset)) / initial_capital
            if asset in APPROVED_STOCKS and _to_float(weight_map.get(asset)) is not None
            else (None if asset not in APPROVED_STOCKS else APPROVED_WEIGHTS.get(asset))
        )
        assumptions_rows.append(
            {"Asset": asset, "Weight": weight, "Scenario CAGR": _to_float(asset_cagr)}
        )

    assumptions = pd.DataFrame(assumptions_rows)
    if not assumptions.empty:
        assumptions["Weight"] = assumptions["Weight"].map(
            lambda x: f"{x:.1%}" if x is not None and pd.notna(x) else "—"
        )
        assumptions["Scenario CAGR"] = assumptions["Scenario CAGR"].map(
            lambda x: f"{x:.2%}" if x is not None and pd.notna(x) else "—"
        )
        with st.expander("View Scenario CAGR Assumptions", expanded=False):
            st.dataframe(assumptions, use_container_width=True, hide_index=True)


# ==============================================================================
# 8. HERO BANNER & PAGE ENTRY POINT
# ==============================================================================
def render_hero_banner() -> None:
    st.markdown(
        """
        <div class="s04-hero">
            <div class="s04-hero-badge">Section 04 &bull; Portfolio Monitoring &amp; Risk-Adjusted Performance</div>
            <h1>Group 6 Portfolio Advisory Dashboard</h1>
            <p class="s04-hero-meta">
                MBA BUS520 &nbsp;|&nbsp; Actual Monitoring Period: 26/10/2026 – 04/12/2026 &nbsp;|&nbsp; Data as of: 04/12/2026
            </p>
            <div class="s04-pill-row">
                <span class="s04-pill">Initial Capital: VND 5,000,000,000</span>
                <span class="s04-pill">Approved Mandate: DHG 58.7% &bull; BMP 23.2% &bull; GMD 18.1%</span>
                <span class="s04-pill">Benchmark: VN-Index</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section04_page() -> None:
    """Main entry point for Section 04 – Portfolio Monitoring & Risk-Adjusted Performance."""
    inject_section04_styles()
    render_hero_banner()

    context = load_section04_context()
    raw_perf_df = _locate_performance_df(context)

    render_overview_and_benchmark(context, raw_perf_df)
    render_section_holdings_and_stoploss(context)
    render_section_risk_adjusted_performance(context)
    render_section_scenario_analysis(context)


main = render_section04_page
render = render_section04_page
render_page = render_section04_page
render_section = render_section04_page
show = render_section04_page


if __name__ == "__main__":
    render_section04_page()
