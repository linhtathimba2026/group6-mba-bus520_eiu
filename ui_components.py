"""Reusable UI components, CSS theme styling, and Plotly chart formatting."""

import plotly.graph_objects as go
import streamlit as st

from portfolio_config import (
    APPROVED_ALLOCATION_VND,
    APPROVED_WEIGHTS,
    COLORS,
    HORIZON_YEARS,
    INITIAL_CAPITAL_VND,
    MAIN_HEADER,
    RISK_PROFILE,
    SUBTITLE,
    TARGET_ANNUAL_RETURN,
    TICKERS,
    format_pct,
    format_vnd_bn,
)


def inject_custom_css() -> None:
    """Apply premium financial dashboard CSS with clean white canvas and terracotta sidebar."""
    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            color: {COLORS['navy_blue']};
        }}

        /* Main application canvas */
        .stApp {{
            background-color: {COLORS['white']};
        }}

        .block-container {{
            padding-top: 1.75rem;
            padding-bottom: 2.5rem;
            max-width: 1380px;
        }}

        /* Hide default Streamlit multipage nav to prevent duplicate navigation */
        [data-testid="stSidebarNav"] {{
            display: none;
        }}

        /* Terracotta Sidebar */
        section[data-testid="stSidebar"] {{
            background-color: {COLORS['terracotta']};
            border-right: 1px solid rgba(60, 65, 91, 0.12);
        }}

        section[data-testid="stSidebar"] * {{
            color: {COLORS['white']} !important;
        }}

        /* Sidebar Navigation Radio Buttons */
        section[data-testid="stSidebar"] div[role="radiogroup"] > label {{
            background-color: rgba(255, 255, 255, 0.12);
            border: 1px solid rgba(255, 255, 255, 0.22);
            border-radius: 10px;
            padding: 0.62rem 0.85rem;
            margin-bottom: 0.42rem;
            transition: all 0.18s ease;
            cursor: pointer;
        }}

        section[data-testid="stSidebar"] div[role="radiogroup"] > label:hover {{
            background-color: rgba(255, 255, 255, 0.24);
        }}

        section[data-testid="stSidebar"] div[role="radiogroup"] > label[data-checked="true"],
        section[data-testid="stSidebar"] div[role="radiogroup"] > label:has(input:checked) {{
            background-color: {COLORS['navy_blue']} !important;
            border-color: {COLORS['navy_blue']} !important;
            box-shadow: 0 4px 12px rgba(60, 65, 91, 0.25);
            font-weight: 600;
        }}

        /* Sidebar date input / select styling */
        section[data-testid="stSidebar"] input {{
            background-color: rgba(255, 255, 255, 0.18) !important;
            color: {COLORS['white']} !important;
            border: 1px solid rgba(255, 255, 255, 0.35) !important;
            border-radius: 8px !important;
        }}

        /* Dashboard Main Header Banner */
        .main-header-wrap {{
            background: linear-gradient(135deg, {COLORS['white']} 0%, {COLORS['soft_peach']}45 100%);
            border: 1px solid {COLORS['soft_peach']};
            border-left: 6px solid {COLORS['terracotta']};
            border-radius: 14px;
            padding: 1.25rem 1.5rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 14px rgba(60, 65, 91, 0.05);
        }}

        .main-header-title {{
            color: {COLORS['navy_blue']};
            font-size: 1.72rem;
            font-weight: 700;
            margin: 0 0 0.25rem 0;
            letter-spacing: -0.02em;
        }}

        .main-header-subtitle {{
            color: {COLORS['text_muted']};
            font-size: 0.98rem;
            font-weight: 500;
            margin: 0;
        }}

        /* Top-Level KPI Cards */
        .kpi-card {{
            background-color: {COLORS['white']};
            border: 1px solid {COLORS['border_subtle']};
            border-top: 4px solid {COLORS['terracotta']};
            border-radius: 14px;
            padding: 0.95rem 1.05rem;
            box-shadow: 0 4px 14px rgba(60, 65, 91, 0.06);
            height: 100%;
        }}

        .kpi-card.sage {{
            border-top-color: {COLORS['sage_green']};
        }}

        .kpi-card.navy {{
            border-top-color: {COLORS['navy_blue']};
        }}

        .kpi-label {{
            font-size: 0.74rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            color: {COLORS['text_muted']};
            margin-bottom: 0.35rem;
        }}

        .kpi-value {{
            font-size: 1.28rem;
            font-weight: 700;
            color: {COLORS['navy_blue']};
            line-height: 1.2;
            margin-bottom: 0.22rem;
        }}

        .kpi-sub {{
            font-size: 0.78rem;
            color: {COLORS['text_muted']};
        }}

        /* Section Subheader */
        .section-title {{
            font-size: 1.15rem;
            font-weight: 700;
            color: {COLORS['navy_blue']};
            padding-bottom: 0.4rem;
            border-bottom: 2px solid {COLORS['soft_peach']};
            margin: 1.1rem 0 0.9rem 0;
        }}

        /* Soft Peach Callout Box */
        .peach-callout {{
            background-color: {COLORS['soft_peach']}55;
            border: 1px solid {COLORS['soft_peach']};
            border-radius: 12px;
            padding: 0.95rem 1.15rem;
            color: {COLORS['navy_blue']};
            font-size: 0.9rem;
            margin-bottom: 1rem;
        }}

        /* Sidebar Capital Info Card */
        .sidebar-cap-box {{
            background-color: rgba(60, 65, 91, 0.22);
            border: 1px solid rgba(255, 255, 255, 0.25);
            border-radius: 12px;
            padding: 0.85rem 0.95rem;
            margin-top: 0.5rem;
            font-size: 0.83rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_top_header_and_kpis(include_universe: bool = True) -> None:
    """Render main dashboard header and top-level KPI cards.

    - Section 01 (include_universe=False): Renders 4 balanced full-width KPI cards.
    - Sections 02–04 (include_universe=True): Renders 5 KPI cards including Investment Universe.
    """
    st.markdown(
        f"""
        <div class="main-header-wrap">
            <div class="main-header-title">{MAIN_HEADER}</div>
            <div class="main-header-subtitle">{SUBTITLE}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    kpis = [
        (
            "Initial Investment Capital",
            "VND 5 Billion",
            f"VND {INITIAL_CAPITAL_VND:,.0f} Total Mandate",
            "",
        ),
        (
            "Investment Horizon",
            f"{HORIZON_YEARS} Years",
            "Medium-to-Long-Term Wealth Mandate",
            "navy",
        ),
        (
            "Target Annualized Return",
            f"{TARGET_ANNUAL_RETURN * 100:.0f}%",
            "Required Discount / Hurdle Rate",
            "sage",
        ),
        (
            "Risk Profile",
            RISK_PROFILE,
            "Balanced Growth & Downside Control",
            "",
        ),
    ]

    if include_universe:
        kpis.append(
            (
                "Investment Universe",
                ", ".join(TICKERS),
                "DHG 58.7% | BMP 23.2% | GMD 18.1%",
                "sage",
            )
        )

    cols = st.columns(len(kpis), gap="medium")
    for col, (label, val, sub, variant) in zip(cols, kpis):
        with col:
            st.markdown(
                f"""
                <div class="kpi-card {variant}">
                    <div class="kpi-label">{label}</div>
                    <div class="kpi-value">{val}</div>
                    <div class="kpi-sub">{sub}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_kpi_card(label: str, value: str, subtext: str = "", variant: str = "") -> None:
    """Render a single compact rounded KPI card."""
    st.markdown(
        f"""
        <div class="kpi-card {variant}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            <div class="kpi-sub">{subtext}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_section_header(title: str) -> None:
    """Render a consistent Navy Blue section header with Soft Peach underline."""
    st.markdown(f'<div class="section-title">{title}</div>', unsafe_allow_html=True)


def render_approved_allocation_strip() -> None:
    """Render a compact visual summary bar of the approved 58.7% / 23.2% / 18.1% allocation."""
    summary_parts = [
        f"<strong>{t}</strong>: {format_pct(APPROVED_WEIGHTS[t])} ({format_vnd_bn(APPROVED_ALLOCATION_VND[t])})"
        for t in TICKERS
    ]
    st.markdown(
        f"""
        <div class="peach-callout">
            <strong>Approved Standardized Allocation (100.0% | VND 5.000B):</strong>
            &nbsp;&nbsp;{" &nbsp;|&nbsp; ".join(summary_parts)}
        </div>
        """,
        unsafe_allow_html=True,
    )


def apply_plotly_theme(fig: go.Figure, title: str = "", height: int = 380) -> go.Figure:
    """Apply consistent typography, white background, and palette styling to Plotly charts."""
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(family="Inter, sans-serif", size=15, color=COLORS["navy_blue"]),
            x=0.01,
        ),
        font=dict(family="Inter, sans-serif", size=12, color=COLORS["navy_blue"]),
        paper_bgcolor=COLORS["white"],
        plot_bgcolor=COLORS["white"],
        height=height,
        margin=dict(l=42, r=24, t=48, b=40),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1.0,
            bgcolor="rgba(255,255,255,0.85)",
        ),
        hovermode="x unified",
    )
    fig.update_xaxes(
        showgrid=True,
        gridcolor="#F1ECE9",
        linecolor="#DCD5D0",
        zeroline=False,
    )
    fig.update_yaxes(
        showgrid=True,
        gridcolor="#F1ECE9",
        linecolor="#DCD5D0",
        zeroline=False,
    )
    return fig
