"""Section 01 – Client Profile & Investment Mandate.

Introduces the individual client, investment background and purpose, core objectives,
investment constraints and preferences, and guiding investment philosophy.
"""

import html
from typing import Dict, List, Tuple
import streamlit as st

try:
    import portfolio_config as _pc
except ImportError:
    _pc = None  # type: ignore[assignment]

from data_loader import (
    HORIZON_YEARS,
    INITIAL_CAPITAL_VND,
    TARGET_ANNUAL_RETURN,
)

# Brand Color Palette
COLOR_TERRACOTTA = "#E17B5E"  # Primary brand color & key highlights
COLOR_NAVY = "#3C415B"        # Main headings & supporting text
COLOR_LIGHT_PINK = "#F4D9CD"  # Secondary backgrounds & subtle highlights
COLOR_SAGE_GREEN = "#81AFA0"  # Positive indicators & supporting accents
COLOR_WHITE = "#FFFFFF"       # Main content background & KPI cards


def _inject_client_profile_styles() -> None:
    """Apply clean, editorial financial advisory styling in the brand palette."""
    st.markdown(
        f"""
        <style>
        .advisory-top-title {{
            background: {COLOR_WHITE};
            border-left: 5px solid {COLOR_TERRACOTTA};
            border-bottom: 1px solid {COLOR_LIGHT_PINK};
            padding: 10px 16px;
            border-radius: 8px;
            margin-bottom: 12px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
        }}
        .advisory-top-title-text {{
            font-size: 16.5px;
            font-weight: 800;
            color: {COLOR_NAVY};
            letter-spacing: 0.2px;
            margin: 0;
        }}
        .advisory-top-badge {{
            background: {COLOR_LIGHT_PINK};
            color: {COLOR_NAVY};
            font-size: 11px;
            font-weight: 700;
            padding: 3px 10px;
            border-radius: 999px;
            letter-spacing: 0.3px;
        }}
        .sec01-banner {{
            background: linear-gradient(95deg, {COLOR_TERRACOTTA} 0%, #D4694B 68%, {COLOR_NAVY} 100%);
            color: {COLOR_WHITE};
            padding: 16px 22px;
            border-radius: 10px;
            margin-bottom: 16px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            box-shadow: 0 2px 8px rgba(60, 65, 91, 0.10);
        }}
        .sec01-banner-title {{
            font-size: 19px;
            font-weight: 800;
            letter-spacing: 0.35px;
            color: {COLOR_WHITE};
            margin: 0;
        }}
        .sec01-banner-sub {{
            font-size: 12.5px;
            color: #FFF7F4;
            margin-top: 3px;
        }}
        .sec01-banner-tag {{
            background: rgba(255, 255, 255, 0.18);
            border: 1px solid rgba(255, 255, 255, 0.35);
            color: {COLOR_WHITE};
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 700;
            white-space: nowrap;
        }}
        .sec01-heading {{
            font-size: 13px;
            font-weight: 800;
            color: {COLOR_NAVY};
            text-transform: uppercase;
            letter-spacing: 0.5px;
            padding-left: 10px;
            border-left: 3.5px solid {COLOR_TERRACOTTA};
            margin: 6px 0 10px 0;
        }}
        .client-kpi-card {{
            background: {COLOR_WHITE};
            border: 1px solid #ECE6E3;
            border-radius: 10px;
            padding: 13px 15px;
            height: 100%;
            box-shadow: 0 1px 4px rgba(60, 65, 91, 0.05);
        }}
        .client-kpi-label {{
            font-size: 11px;
            font-weight: 700;
            color: {COLOR_NAVY};
            opacity: 0.78;
            text-transform: uppercase;
            letter-spacing: 0.4px;
            margin-bottom: 4px;
        }}
        .client-kpi-value {{
            font-size: 17px;
            font-weight: 800;
            color: {COLOR_NAVY};
            line-height: 1.25;
            margin-bottom: 5px;
        }}
        .client-kpi-desc {{
            font-size: 12px;
            color: #5A607A;
            line-height: 1.4;
        }}
        .advisory-panel {{
            background: {COLOR_WHITE};
            border: 1px solid #ECE6E3;
            border-radius: 10px;
            padding: 16px 18px;
            height: 100%;
            box-shadow: 0 1px 4px rgba(60, 65, 91, 0.05);
        }}
        .bg-highlight-strip {{
            background: #FDF6F3;
            border-left: 4px solid {COLOR_TERRACOTTA};
            border-radius: 6px;
            padding: 11px 14px;
            margin-top: 10px;
            font-size: 13px;
            color: {COLOR_NAVY};
            line-height: 1.55;
        }}
        .obj-card-row {{
            display: flex;
            align-items: flex-start;
            gap: 11px;
            padding: 9px 0;
            border-bottom: 1px solid #F3ECE9;
        }}
        .obj-card-row:last-child {{
            border-bottom: none;
            padding-bottom: 0;
        }}
        .obj-badge {{
            background: {COLOR_TERRACOTTA};
            color: {COLOR_WHITE};
            font-size: 11.5px;
            font-weight: 800;
            min-width: 24px;
            height: 24px;
            border-radius: 50%;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            margin-top: 1px;
            flex-shrink: 0;
        }}
        .obj-title {{
            font-size: 13.5px;
            font-weight: 700;
            color: {COLOR_NAVY};
            margin-bottom: 2px;
        }}
        .obj-desc {{
            font-size: 12.5px;
            color: #5A607A;
            line-height: 1.45;
        }}
        .constraints-table {{
            width: 100%;
            border-collapse: collapse;
            font-size: 13px;
            background: {COLOR_WHITE};
            border: 1px solid #ECE6E3;
            border-radius: 8px;
            overflow: hidden;
        }}
        .constraints-table th {{
            background: {COLOR_NAVY};
            color: {COLOR_WHITE};
            font-weight: 700;
            text-align: left;
            padding: 9px 14px;
            font-size: 12px;
            letter-spacing: 0.3px;
        }}
        .constraints-table td {{
            padding: 9px 14px;
            border-bottom: 1px solid #F3ECE9;
            color: {COLOR_NAVY};
        }}
        .constraints-table tr:nth-child(even) td {{
            background: #FCF9F8;
        }}
        .constraints-table tr:last-child td {{
            border-bottom: none;
        }}
        .philosophy-box {{
            background: linear-gradient(90deg, {COLOR_LIGHT_PINK} 0%, #FDF6F3 100%);
            border: 1px solid #EBC6B6;
            border-left: 5px solid {COLOR_TERRACOTTA};
            border-radius: 10px;
            padding: 16px 20px;
            box-shadow: 0 1px 4px rgba(60, 65, 91, 0.04);
        }}
        .philosophy-label {{
            font-size: 11px;
            font-weight: 800;
            color: {COLOR_TERRACOTTA};
            text-transform: uppercase;
            letter-spacing: 0.55px;
            margin-bottom: 5px;
        }}
        .philosophy-quote {{
            font-size: 14.5px;
            font-weight: 600;
            font-style: italic;
            color: {COLOR_NAVY};
            line-height: 1.55;
            margin: 0;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page() -> None:
    """Render Section 01 – Client Profile."""
    _inject_client_profile_styles()

    cap_vnd = float(INITIAL_CAPITAL_VND)
    cap_bn = cap_vnd / 1e9
    horizon_yrs = int(HORIZON_YEARS)
    target_ret_pct = float(TARGET_ANNUAL_RETURN) * 100.0

    client_age = int(getattr(_pc, "CLIENT_AGE", 55))
    risk_profile = str(getattr(_pc, "RISK_TOLERANCE", "Moderate Risk"))
    inv_purpose = str(
        getattr(
            _pc,
            "INVESTMENT_OBJECTIVE",
            "Retirement Preparation & Capital Appreciation",
        )
    )
    inv_market = str(getattr(_pc, "INVESTMENT_MARKET", "Vietnam Equity Market"))

    # Render overall assignment title if page is opened directly outside app.py
    if not st.session_state.get("_assignment_title_rendered", False):
        st.markdown(
            '<div class="advisory-top-title">'
            '<div class="advisory-top-title-text">'
            'Portfolio Construction, Optimization &amp; Performance Evaluation For An Individual Client'
            '</div>'
            '<span class="advisory-top-badge">Group 6 Investment Advisory</span>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Section 01 Header Banner
    st.markdown(
        '<div class="sec01-banner">'
        '<div>'
        '<div class="sec01-banner-title">SECTION 01 – CLIENT PROFILE</div>'
        '<div class="sec01-banner-sub">Individual Client Assessment, Investment Mandate, Objectives &amp; Constraints</div>'
        '</div>'
        '<span class="sec01-banner-tag">Client Mandate Overview</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    # A. Investor Profile (6 KPI Cards)
    st.markdown(
        '<div class="sec01-heading">A. Investor Profile</div>',
        unsafe_allow_html=True,
    )

    kpi_cards: List[Dict[str, str]] = [
        {
            "label": "Investor Age",
            "value": f"{client_age} Years Old",
            "desc": "Pre-retirement life stage requiring disciplined wealth preservation and steady growth.",
            "border": COLOR_TERRACOTTA,
            "val_color": COLOR_NAVY,
        },
        {
            "label": "Risk Profile",
            "value": risk_profile,
            "desc": "Balanced tolerance for market volatility in pursuit of medium-term returns.",
            "border": COLOR_SAGE_GREEN,
            "val_color": COLOR_NAVY,
        },
        {
            "label": "Initial Investment Capital",
            "value": f"VND {cap_bn:,.0f} Billion",
            "desc": f"VND {cap_vnd:,.0f} dedicated investable capital for the client mandate.",
            "border": COLOR_TERRACOTTA,
            "val_color": COLOR_TERRACOTTA,
        },
        {
            "label": "Investment Horizon",
            "value": f"{horizon_yrs} Years",
            "desc": "Five-year medium-to-long-term accumulation window ahead of retirement.",
            "border": COLOR_NAVY,
            "val_color": COLOR_NAVY,
        },
        {
            "label": "Expected Annualized Return",
            "value": f"{target_ret_pct:.0f}% (Provisional)",
            "desc": "Provisional annual return target guiding retirement wealth accumulation.",
            "border": COLOR_SAGE_GREEN,
            "val_color": "#4E8272",
        },
        {
            "label": "Investment Market",
            "value": inv_market,
            "desc": "Domestic listed equity market providing capital growth opportunities.",
            "border": COLOR_TERRACOTTA,
            "val_color": COLOR_NAVY,
        },
    ]

    row1 = st.columns(3, gap="medium")
    for col, card in zip(row1, kpi_cards[:3]):
        with col:
            st.markdown(
                f'<div class="client-kpi-card" style="border-top: 3.5px solid {card["border"]};">'
                f'<div class="client-kpi-label">{html.escape(card["label"])}</div>'
                f'<div class="client-kpi-value" style="color:{card["val_color"]};">{html.escape(card["value"])}</div>'
                f'<div class="client-kpi-desc">{html.escape(card["desc"])}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    row2 = st.columns(3, gap="medium")
    for col, card in zip(row2, kpi_cards[3:]):
        with col:
            st.markdown(
                f'<div class="client-kpi-card" style="border-top: 3.5px solid {card["border"]};">'
                f'<div class="client-kpi-label">{html.escape(card["label"])}</div>'
                f'<div class="client-kpi-value" style="color:{card["val_color"]};">{html.escape(card["value"])}</div>'
                f'<div class="client-kpi-desc">{html.escape(card["desc"])}</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    # B. Client Background & Investment Purpose + C. Investment Objectives
    col_bg, col_obj = st.columns([1.05, 1.0], gap="medium")

    with col_bg:
        st.markdown(
            '<div class="sec01-heading">B. Client Background &amp; Investment Purpose</div>',
            unsafe_allow_html=True,
        )
        bg_html = (
            '<div class="advisory-panel">'
            f'<div style="font-size:13.5px;color:{COLOR_NAVY};line-height:1.6;">'
            'The client is <strong>55 years old</strong> and approaching retirement, seeking to '
            'prepare sufficient financial resources for retirement while continuing to grow '
            'personal wealth over the medium-to-long term.'
            '</div>'
            '<div class="bg-highlight-strip">'
            'The investment mandate is designed to balance <strong>capital appreciation</strong> and '
            '<strong>risk control</strong>, taking into account the client&#39;s '
            '<strong>moderate risk tolerance</strong> and <strong>five-year investment horizon</strong> '
            f'with an initial commitment of <strong>VND {cap_bn:,.0f} billion</strong>.'
            '</div>'
            '<div style="margin-top:12px;display:flex;flex-wrap:wrap;gap:8px;">'
            f'<span style="background:{COLOR_LIGHT_PINK};color:{COLOR_NAVY};font-size:11.5px;font-weight:700;padding:4px 10px;border-radius:6px;">'
            'Stage: Pre-Retirement Planning'
            '</span>'
            f'<span style="background:#E6F0EC;color:#3B6658;font-size:11.5px;font-weight:700;padding:4px 10px;border-radius:6px;">'
            'Focus: Capital Growth &amp; Downside Control'
            '</span>'
            '</div>'
            '</div>'
        )
        st.markdown(bg_html, unsafe_allow_html=True)

    with col_obj:
        st.markdown(
            '<div class="sec01-heading">C. Investment Objectives</div>',
            unsafe_allow_html=True,
        )
        objectives: List[Tuple[str, str, str]] = [
            (
                "1",
                "Retirement Preparation",
                "Build sufficient financial resources to support the client's retirement and provide long-term financial security.",
            ),
            (
                "2",
                "Long-term Capital Appreciation",
                "Achieve sustainable wealth growth through a disciplined investment approach over a five-year period.",
            ),
            (
                "3",
                "Balanced Risk and Return",
                "Seek a reasonable balance between expected investment returns and potential downside risks, consistent with the client's moderate risk profile.",
            ),
        ]
        obj_parts = ['<div class="advisory-panel">']
        for idx_str, title_str, desc_str in objectives:
            obj_parts.append(
                '<div class="obj-card-row">'
                f'<span class="obj-badge">{html.escape(idx_str)}</span>'
                '<div>'
                f'<div class="obj-title">{html.escape(title_str)}</div>'
                f'<div class="obj-desc">{html.escape(desc_str)}</div>'
                '</div>'
                '</div>'
            )
        obj_parts.append("</div>")
        st.markdown("".join(obj_parts), unsafe_allow_html=True)

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    # D. Investment Constraints & Preferences
    st.markdown(
        '<div class="sec01-heading">D. Investment Constraints &amp; Preferences</div>',
        unsafe_allow_html=True,
    )

    constraint_rows: List[Tuple[str, str, str]] = [
        ("Risk Tolerance", "Moderate", COLOR_SAGE_GREEN),
        ("Investment Horizon", f"{horizon_yrs} Years", COLOR_NAVY),
        ("Initial Capital", f"VND {cap_bn:,.0f} Billion", COLOR_TERRACOTTA),
        ("Expected Annualized Return", f"{target_ret_pct:.0f}% (Provisional)", "#4E8272"),
        ("Investment Market", inv_market, COLOR_NAVY),
        ("Investment Purpose", inv_purpose, COLOR_NAVY),
    ]

    t_rows_html: List[str] = []
    for crit, req, accent in constraint_rows:
        t_rows_html.append(
            "<tr>"
            f"<td style='font-weight:700;width:36%;'>{html.escape(crit)}</td>"
            f"<td style='font-weight:700;color:{accent};'>{html.escape(req)}</td>"
            "</tr>"
        )

    st.markdown(
        '<table class="constraints-table">'
        "<thead><tr>"
        "<th>Criteria</th>"
        "<th>Client Requirement</th>"
        "</tr></thead>"
        f"<tbody>{''.join(t_rows_html)}</tbody>"
        "</table>",
        unsafe_allow_html=True,
    )

    st.markdown("<div style='height: 14px;'></div>", unsafe_allow_html=True)

    # E. Investment Philosophy
    st.markdown(
        '<div class="sec01-heading">E. Investment Philosophy</div>',
        unsafe_allow_html=True,
    )

    philosophy_statement = (
        "A balanced investment approach designed to support retirement preparation "
        "and long-term capital appreciation while maintaining a moderate level of risk "
        "over a five-year investment horizon."
    )

    st.markdown(
        '<div class="philosophy-box">'
        '<div class="philosophy-label">Client Advisory Mandate &amp; Philosophy</div>'
        f'<p class="philosophy-quote">&ldquo;{html.escape(philosophy_statement)}&rdquo;</p>'
        '</div>',
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    render_page()
