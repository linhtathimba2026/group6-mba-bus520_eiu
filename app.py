"""Main Streamlit entry point for the Group 6 MBA BUS520 Investment Portfolio Dashboard.

Displays the consistent top assignment title and sidebar navigation across all four sections:
- 01 – Client Profile
- 02 – Market & Company Analysis
- 03 – Portfolio Optimization
- 04 – Portfolio Monitoring
"""

import importlib
import importlib.util
from pathlib import Path
import sys
from typing import Dict, List
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from data_loader import (  # noqa: E402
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

OVERALL_ASSIGNMENT_TITLE = (
    "Portfolio Construction, Optimization & Performance Evaluation For An Individual Client"
)

st.set_page_config(
    page_title="Group 6 Portfolio Dashboard",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)
st.caption("VERSION TEST: 12 DECEMBER 2026")

def _inject_global_app_styles() -> None:
    """Configure sidebar, top title bar, and layout styling in the brand palette."""
    st.markdown(
        f"""
        <style>
        [data-testid="stSidebarNav"] {{
            display: none;
        }}
        .block-container {{
            padding-top: 1.0rem;
            padding-bottom: 2rem;
            max-width: 1380px;
        }}
        .global-assignment-header {{
            background: {COLOR_WHITE};
            border-left: 5px solid {COLOR_TERRACOTTA};
            border-bottom: 1px solid {COLOR_LIGHT_PINK};
            padding: 10px 18px;
            border-radius: 8px;
            margin-bottom: 12px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            box-shadow: 0 1px 3px rgba(60, 65, 91, 0.05);
        }}
        .global-assignment-title {{
            font-size: 16.5px;
            font-weight: 800;
            color: {COLOR_NAVY};
            letter-spacing: 0.2px;
            margin: 0;
            line-height: 1.3;
        }}
        .global-assignment-badge {{
            background: {COLOR_LIGHT_PINK};
            color: {COLOR_NAVY};
            font-size: 11px;
            font-weight: 700;
            padding: 3px 10px;
            border-radius: 999px;
            letter-spacing: 0.3px;
            white-space: nowrap;
        }}
        .sidebar-brand {{
            background: linear-gradient(135deg, {COLOR_TERRACOTTA} 0%, #D4694B 60%, {COLOR_NAVY} 100%);
            color: {COLOR_WHITE};
            padding: 14px 16px;
            border-radius: 10px;
            margin-bottom: 14px;
        }}
        .sidebar-brand-title {{
            font-size: 15px;
            font-weight: 800;
            letter-spacing: 0.3px;
            margin: 0;
            color: {COLOR_WHITE};
        }}
        .sidebar-brand-sub {{
            font-size: 11.5px;
            color: #FFF7F4;
            margin-top: 3px;
        }}
        .sidebar-mandate-card {{
            background: {COLOR_WHITE};
            border: 1px solid #ECE6E3;
            border-top: 3px solid {COLOR_TERRACOTTA};
            border-radius: 10px;
            padding: 12px 14px;
            margin-top: 14px;
            font-size: 12.5px;
            color: {COLOR_NAVY};
        }}
        .sidebar-mandate-title {{
            font-size: 10.5px;
            font-weight: 800;
            text-transform: uppercase;
            letter-spacing: 0.45px;
            color: {COLOR_TERRACOTTA};
            margin-bottom: 4px;
        }}
        .sidebar-mandate-total {{
            font-size: 15px;
            font-weight: 800;
            color: {COLOR_NAVY};
            margin-bottom: 8px;
        }}
        .sidebar-alloc-row {{
            display: flex;
            justify-content: space-between;
            padding: 5px 0;
            border-top: 1px solid #F3ECE9;
            font-size: 12px;
            color: {COLOR_NAVY};
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_section_module(candidate_modules: List[str]) -> None:
    """Import and render the target section module without masking real import errors."""
    existing_modules: List[str] = []
    for mod_name in candidate_modules:
        try:
            spec = importlib.util.find_spec(mod_name)
        except ModuleNotFoundError:
            spec = None
        if spec is not None:
            existing_modules.append(mod_name)

    if not existing_modules:
        st.error(
            f"Section module file not found. Expected one of: {', '.join(candidate_modules)}."
        )
        return

    target_mod_name = existing_modules[0]
    try:
        mod = importlib.import_module(target_mod_name)
    except Exception as exc:
        st.error(
            f"Error while importing `{target_mod_name}`: {type(exc).__name__}: {exc}"
        )
        st.exception(exc)
        return

    if hasattr(mod, "render_page") and callable(mod.render_page):
        mod.render_page()
    elif hasattr(mod, "main") and callable(mod.main):
        mod.main()
    else:
        importlib.reload(mod)


def main() -> None:
    """Render sidebar navigation, global assignment header, and active dashboard section."""
    _inject_global_app_styles()

    sections: Dict[str, List[str]] = {
        "01 – Client Profile": [
            "pages.page_01_client_profile",
            "pages.page_01_executive_summary",
        ],
        "02 – Market & Company Analysis": [
            "pages.page_02_market_company",
            "pages.page_02_industry_comparison",
        ],
        "03 – Portfolio Optimization": [
            "pages.page_03_portfolio_optimization",
        ],
        "04 – Portfolio Monitoring": [
            "pages.page_04_portfolio_monitoring",
            "pages.page_04_risk_monitoring",
        ],
    }

    with st.sidebar:
        st.markdown(
            '<div class="sidebar-brand">'
            '<div class="sidebar-brand-title">Group 6 Portfolio Dashboard</div>'
            '<div class="sidebar-brand-sub">Individual Client Investment Portfolio</div>'
            '</div>',
            unsafe_allow_html=True,
        )

        selected_section = st.radio(
            "Dashboard Navigation",
            options=list(sections.keys()),
            index=0,
            key="main_dashboard_navigation",
        )

        cap_bn = float(INITIAL_CAPITAL_VND) / 1e9
        horizon_yrs = int(HORIZON_YEARS)
        target_ret_pct = float(TARGET_ANNUAL_RETURN) * 100.0

        st.markdown(
            '<div class="sidebar-mandate-card">'
            '<div class="sidebar-mandate-title">Client Portfolio Summary</div>'
            f'<div class="sidebar-mandate-total">VND {cap_bn:,.0f} Billion Capital</div>'
            '<div class="sidebar-alloc-row"><span>Risk Profile</span><strong>Moderate Risk</strong></div>'
            f'<div class="sidebar-alloc-row"><span>Horizon</span><strong>{horizon_yrs} Years</strong></div>'
            f'<div class="sidebar-alloc-row"><span>Target Return</span><strong>{target_ret_pct:.0f}% (Provisional)</strong></div>'
            '<div class="sidebar-alloc-row"><span>Market</span><strong>Vietnam Equity</strong></div>'
            '</div>',
            unsafe_allow_html=True,
        )

    # Prominent, compact overall assignment title displayed across all four sections
    st.session_state["_assignment_title_rendered"] = True
    st.markdown(
        '<div class="global-assignment-header">'
        f'<div class="global-assignment-title">{OVERALL_ASSIGNMENT_TITLE}</div>'
        '<span class="global-assignment-badge">Group 6 Dashboard</span>'
        '</div>',
        unsafe_allow_html=True,
    )

    _render_section_module(sections[selected_section])


if __name__ == "__main__":
    main()
