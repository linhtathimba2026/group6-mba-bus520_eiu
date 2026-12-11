"""Section 02 – Market & Company Analysis.

Interactive fundamental and valuation comparison across the three portfolio industries
and nine peer companies from 'Step 3.1 Main comparison.xlsx' via load_industry_comparison().
"""

import html
import re
from typing import Any, Dict, List
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from data_loader import (
    INDUSTRY_COMPANIES,
    INDUSTRY_METRIC_CATALOG,
    INDUSTRY_REPORTING_PERIODS,
    format_industry_metric_value,
    load_industry_comparison,
)


def _clean_company_name(raw_name: str) -> str:
    """Remove trailing JSC suffix from company display names."""
    cleaned = re.sub(
        r"\s*-?\s*JSC\b\.?$", "", str(raw_name).strip(), flags=re.IGNORECASE
    )
    return cleaned.strip()


def _inject_sec02_styles() -> None:
    """Apply clean institutional styling matching the dashboard theme."""
    st.markdown(
        """
        <style>
        .sec02-header {
            background: linear-gradient(90deg, #0F2942 0%, #1B4F72 100%);
            color: #FFFFFF;
            padding: 18px 22px;
            border-radius: 10px;
            margin-bottom: 14px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 10px;
            box-shadow: 0 2px 6px rgba(15, 41, 66, 0.14);
        }
        .sec02-title {
            font-size: 20px;
            font-weight: 800;
            letter-spacing: 0.35px;
            margin: 0;
            color: #FFFFFF;
        }
        .sec02-sub {
            font-size: 13px;
            color: #DBEAFE;
            margin: 4px 0 0 0;
        }
        .sec02-pill {
            background: rgba(255, 255, 255, 0.14);
            border: 1px solid rgba(255, 255, 255, 0.28);
            color: #F8FAFC;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 600;
            white-space: nowrap;
        }
        .sec02-section-label {
            font-size: 13px;
            font-weight: 700;
            color: #1E293B;
            text-transform: uppercase;
            letter-spacing: 0.45px;
            margin: 12px 0 8px 0;
        }
        .comp-card {
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 14px 16px;
            height: 100%;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.05);
        }
        .comp-card-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 8px;
            margin-bottom: 6px;
        }
        .comp-ticker {
            font-size: 19px;
            font-weight: 800;
            letter-spacing: 0.3px;
        }
        .badge-holding {
            background: #DBEAFE;
            color: #1E40AF;
            border: 1px solid #93C5FD;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 700;
        }
        .badge-peer {
            background: #F1F5F9;
            color: #475569;
            border: 1px solid #CBD5E1;
            padding: 2px 9px;
            border-radius: 999px;
            font-size: 11px;
            font-weight: 600;
        }
        .comp-name {
            font-size: 14px;
            font-weight: 700;
            color: #0F172A;
            margin-bottom: 2px;
        }
        .comp-meta {
            font-size: 11.5px;
            color: #64748B;
            margin-bottom: 10px;
        }
        .comp-kv {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 5px 0;
            border-top: 1px solid #F1F5F9;
            font-size: 12.5px;
        }
        .comp-kv-label {
            color: #475569;
        }
        .comp-kv-val {
            font-weight: 700;
            color: #0F172A;
            font-variant-numeric: tabular-nums;
        }
        .period-note-banner {
            background: #FEF3C7;
            border-left: 4px solid #D97706;
            color: #78350F;
            padding: 9px 14px;
            border-radius: 6px;
            font-size: 12.5px;
            margin-bottom: 12px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _get_metric_val(
    df_ind: pd.DataFrame,
    metric_label: str,
    ticker: str,
    period: str,
) -> Any:
    """Safely look up a single raw Excel value without substituting estimates."""
    if period not in df_ind.columns:
        return None
    sub = df_ind[(df_ind["Metric"] == metric_label) & (df_ind["Ticker"] == ticker)]
    if sub.empty:
        return None
    val = sub.iloc[0][period]
    if pd.isna(val):
        return None
    return float(val)


def _latest_available_period(
    df_ind: pd.DataFrame,
    ticker: str,
    periods: List[str],
) -> str:
    """Return the latest reporting period with non-null data for the given ticker."""
    sub = df_ind[df_ind["Ticker"] == ticker]
    for p in reversed(periods):
        if p in sub.columns and sub[p].notna().any():
            return p
    return periods[-1] if periods else "N/A"


def render_page() -> None:
    """Render Section 02 – Market & Company Analysis."""
    _inject_sec02_styles()

    try:
        ind_bundle = load_industry_comparison()
    except Exception as exc:
        st.error(
            "Unable to load industry comparison data from 'Step 3.1 Main comparison.xlsx'."
        )
        st.exception(exc)
        return

    periods: List[str] = list(ind_bundle.get("periods", INDUSTRY_REPORTING_PERIODS))
    by_industry: Dict[str, pd.DataFrame] = ind_bundle["by_industry"]
    sheet_meta: Dict[str, Dict[str, str]] = ind_bundle.get("sheet_meta", {})
    source_file: str = ind_bundle.get("source_file", "Step 3.1 Main comparison.xlsx")

    # Keep the workbook/configuration keys as internal identifiers. The shorter
    # "Logistics & Port" wording is display-only and must not break dictionary lookups.
    industry_aliases = {
        "Logistics & Port": ("Logistics & Port", "Logistics & Port Operations"),
        "Logistics & Port Operations": ("Logistics & Port Operations", "Logistics & Port"),
    }

    def _matching_key(mapping: Dict[str, Any], preferred: str) -> str | None:
        candidates = industry_aliases.get(preferred, (preferred,))
        return next((candidate for candidate in candidates if candidate in mapping), None)

    raw_industries = list(
        ind_bundle.get("industries", list(INDUSTRY_COMPANIES.keys()))
    )
    # Radio options must be valid keys in by_industry. Resolve old/new label aliases
    # without changing the keys used by the data loader.
    industries: List[str] = []
    for raw_name in raw_industries:
        data_key = _matching_key(by_industry, raw_name)
        config_key = _matching_key(INDUSTRY_COMPANIES, raw_name)
        if data_key is not None and config_key is not None and data_key not in industries:
            industries.append(data_key)

    # Fallback to the actual loaded/configured keys if the loader's industries
    # list uses a display label that does not match its internal dictionary key.
    if not industries:
        industries = [
            key for key in by_industry
            if _matching_key(INDUSTRY_COMPANIES, key) is not None
        ]

    # Header Banner
    st.markdown(
        '<div class="sec02-header">'
        '<div>'
        '<div class="sec02-title">SECTION 02 – MARKET &amp; COMPANY ANALYSIS</div>'
        '<div class="sec02-sub">Sector Benchmarking &amp; Peer Fundamental Comparison (2021 – 9M/2026)</div>'
        '</div>'
        '<div style="display:flex;flex-wrap:wrap;gap:7px;">'
        '<span class="sec02-pill">3 Industries &bull; 9 Companies</span>'
        f'<span class="sec02-pill">Source: {html.escape(source_file)}</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    # A. Industry Selection & D. Reporting Period Selection
    st.markdown(
        '<div class="sec02-section-label">A. Industry &amp; Reporting Period Selection</div>',
        unsafe_allow_html=True,
    )

    ctrl_col1, ctrl_col2 = st.columns([2.2, 1.0], gap="medium")
    with ctrl_col1:
        selected_industry = st.radio(
            "Select Industry Sector",
            options=industries,
            index=0,
            horizontal=True,
            format_func=lambda key: (
                "Logistics & Port"
                if key in ("Logistics & Port", "Logistics & Port Operations")
                else key
            ),
            key="sec02_selected_industry",
        )
    with ctrl_col2:
        default_period_idx = (
            periods.index("2025") if "2025" in periods else len(periods) - 1
        )
        selected_period = st.selectbox(
            "Select Reporting Period",
            options=periods,
            index=default_period_idx,
            key="sec02_selected_period",
        )

    if selected_period == "9M/2026":
        st.markdown(
            '<div class="period-note-banner">'
            '<strong>Reporting Period Notice (9M/2026):</strong> Values shown for <strong>9M/2026</strong> '
            'represent 9-month cumulative figures as reported in the source workbook and are '
            '<strong>not annualized</strong>. Missing figures are displayed as <strong>N/A</strong>.'
            '</div>',
            unsafe_allow_html=True,
        )
    else:
        config_key = _matching_key(INDUSTRY_COMPANIES, selected_industry)
        if config_key is None:
            st.error(
                f"Industry configuration not found for '{selected_industry}'. "
                "Please check INDUSTRY_COMPANIES in data_loader.py."
            )
            return
        st.caption(
            f"Displaying full-year {selected_period} data for "
            f"{'Logistics & Port' if selected_industry in ('Logistics & Port', 'Logistics & Port Operations') else selected_industry} "
            f"(Worksheet: {INDUSTRY_COMPANIES[config_key]['sheet']}). Missing figures display as N/A."
        )

    config_key = _matching_key(INDUSTRY_COMPANIES, selected_industry)
    if config_key is None:
        st.error(
            f"Industry configuration not found for '{selected_industry}'. "
            "Please check INDUSTRY_COMPANIES in data_loader.py."
        )
        return
    if selected_industry not in by_industry:
        st.error(
            f"Industry data not found for '{selected_industry}'. "
            "Available data keys: " + ", ".join(by_industry.keys())
        )
        return

    cfg = INDUSTRY_COMPANIES[config_key]
    tickers: List[str] = list(cfg["tickers"])
    company_names: Dict[str, str] = cfg["company_names"]
    colors: Dict[str, str] = cfg["colors"]
    holding_ticker: str = cfg["portfolio_holding"]

    # Strictly filter to ONLY the three companies belonging to the selected industry
    df_ind = by_industry[selected_industry].copy()
    df_ind = df_ind[df_ind["Ticker"].isin(tickers)].copy()

    # B. Company Overview Cards
    st.markdown(
        '<div class="sec02-section-label">B. Company Overview Cards</div>',
        unsafe_allow_html=True,
    )

    card_metrics = [
        ("Net Revenue", "VND bn"),
        ("Net Profit After Tax", "VND bn"),
        ("Net Profit Margin (NPM, %)", "%"),
        ("Return on Average Equity (ROAE, %)", "%"),
        ("Price-to-Earnings Ratio (P/E, x)", "x"),
    ]

    card_cols = st.columns(3, gap="medium")
    for col, t in zip(card_cols, tickers):
        is_holding = t == holding_ticker
        badge_cls = "badge-holding" if is_holding else "badge-peer"
        badge_txt = "Portfolio Holding" if is_holding else "Industry Peer"
        t_color = colors.get(t, "#1B4F72")
        clean_name = _clean_company_name(company_names.get(t, t))
        latest_p = _latest_available_period(df_ind, t, periods)
        latest_p_label = (
            f"{latest_p} (9M Cumulative)" if latest_p == "9M/2026" else latest_p
        )

        kv_rows_html: List[str] = []
        for m_label, m_unit in card_metrics:
            raw_v = _get_metric_val(df_ind, m_label, t, selected_period)
            fmt_v = format_industry_metric_value(raw_v, m_unit)
            short_label = m_label.split(" (")[0]
            kv_rows_html.append(
                '<div class="comp-kv">'
                f'<span class="comp-kv-label">{html.escape(short_label)} ({html.escape(selected_period)})</span>'
                f'<span class="comp-kv-val">{html.escape(fmt_v)}</span>'
                '</div>'
            )

        card_html = (
            f'<div class="comp-card" style="border-top:4px solid {t_color};">'
            '<div class="comp-card-top">'
            f'<span class="comp-ticker" style="color:{t_color};">{html.escape(t)}</span>'
            f'<span class="{badge_cls}">{html.escape(badge_txt)}</span>'
            '</div>'
            f'<div class="comp-name">{html.escape(clean_name)}</div>'
            f'<div class="comp-meta">{html.escape(selected_industry)} &bull; Latest Data: <strong>{html.escape(latest_p_label)}</strong></div>'
            f'{"".join(kv_rows_html)}'
            '</div>'
        )
        with col:
            st.markdown(card_html, unsafe_allow_html=True)

    st.markdown("<div style='height: 12px;'></div>", unsafe_allow_html=True)

    # C & E. Financial Comparison Table (All 5 Indicator Groups)
    st.markdown(
        '<div class="sec02-section-label">C. Financial Indicators &amp; Peer Comparison Table</div>',
        unsafe_allow_html=True,
    )

    all_groups = list(dict.fromkeys(item["group"] for item in INDUSTRY_METRIC_CATALOG))
    selected_groups = st.multiselect(
        "Filter Indicator Groups",
        options=all_groups,
        default=all_groups,
        key="sec02_indicator_groups",
    )

    if not selected_groups:
        st.info("Select at least one indicator group above to view the comparison table.")
    else:
        table_records: List[Dict[str, str]] = []
        for item in INDUSTRY_METRIC_CATALOG:
            if item["group"] not in selected_groups:
                continue
            m_label = item["label"]
            m_unit = item["unit"]
            row_dict: Dict[str, str] = {
                "Indicator Group": item["group"],
                "Financial Metric": m_label,
                "Unit": m_unit,
            }
            for t in tickers:
                role_tag = "Holding" if t == holding_ticker else "Peer"
                col_header = (
                    f"{t} ({_clean_company_name(company_names[t])} – {role_tag})"
                )
                raw_v = _get_metric_val(df_ind, m_label, t, selected_period)
                row_dict[col_header] = format_industry_metric_value(raw_v, m_unit)
            table_records.append(row_dict)

        df_display_table = pd.DataFrame(table_records)
        st.dataframe(
            df_display_table,
            use_container_width=True,
            hide_index=True,
        )

    meta_info = sheet_meta.get(selected_industry, sheet_meta.get(config_key, {}))
    if meta_info.get("note"):
        st.caption(f"Workbook note ({meta_info.get('sheet', '')}): {meta_info['note']}")

    st.markdown("<div style='height: 10px;'></div>", unsafe_allow_html=True)

    # E. Comparison Charts
    st.markdown(
        '<div class="sec02-section-label">E. Visual Peer Comparison Charts</div>',
        unsafe_allow_html=True,
    )

    chart_tab1, chart_tab2, chart_tab3, chart_tab4, chart_tab5 = st.tabs(
        [
            "1. Revenue & Net Profit",
            "2. Profitability Ratios",
            "3. Liquidity & Solvency",
            "4. Valuation Ratios",
            "5. Custom Metric Explorer",
        ]
    )

    # Tab 1: Revenue and Net Profit Comparison Charts
    with chart_tab1:
        fig_rev = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=(
                f"Net Revenue ({selected_period}, VND bn)",
                f"Net Profit After Tax ({selected_period}, VND bn)",
            ),
            horizontal_spacing=0.12,
        )
        rev_vals = [
            _get_metric_val(df_ind, "Net Revenue", t, selected_period) for t in tickers
        ]
        npat_vals = [
            _get_metric_val(df_ind, "Net Profit After Tax", t, selected_period)
            for t in tickers
        ]
        bar_colors = [colors[t] for t in tickers]
        x_labels = [
            f"{t}<br>({'Holding' if t == holding_ticker else 'Peer'})" for t in tickers
        ]

        fig_rev.add_trace(
            go.Bar(
                x=x_labels,
                y=rev_vals,
                marker_color=bar_colors,
                text=[format_industry_metric_value(v, "VND bn") for v in rev_vals],
                textposition="outside",
                name="Net Revenue",
                showlegend=False,
            ),
            row=1,
            col=1,
        )
        fig_rev.add_trace(
            go.Bar(
                x=x_labels,
                y=npat_vals,
                marker_color=bar_colors,
                text=[format_industry_metric_value(v, "VND bn") for v in npat_vals],
                textposition="outside",
                name="Net Profit After Tax",
                showlegend=False,
            ),
            row=1,
            col=2,
        )
        fig_rev.update_yaxes(title_text="VND billion", row=1, col=1)
        fig_rev.update_yaxes(title_text="VND billion", row=1, col=2)
        fig_rev.update_layout(
            height=390,
            margin=dict(t=45, b=30, l=45, r=25),
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_rev, use_container_width=True)

        fig_rev_ts = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=(
                "Net Revenue Trajectory (2021 – 9M/2026*)",
                "Net Profit After Tax Trajectory (2021 – 9M/2026*)",
            ),
            horizontal_spacing=0.12,
        )
        for t in tickers:
            t_label = f"{t} ({'Holding' if t == holding_ticker else 'Peer'})"
            y_rev_ts = [
                _get_metric_val(df_ind, "Net Revenue", t, p) for p in periods
            ]
            y_npat_ts = [
                _get_metric_val(df_ind, "Net Profit After Tax", t, p) for p in periods
            ]
            fig_rev_ts.add_trace(
                go.Scatter(
                    x=periods,
                    y=y_rev_ts,
                    mode="lines+markers",
                    name=t_label,
                    line=dict(color=colors[t], width=2.6),
                    marker=dict(size=7),
                    connectgaps=False,
                ),
                row=1,
                col=1,
            )
            fig_rev_ts.add_trace(
                go.Scatter(
                    x=periods,
                    y=y_npat_ts,
                    mode="lines+markers",
                    name=t_label,
                    line=dict(color=colors[t], width=2.6),
                    marker=dict(size=7),
                    connectgaps=False,
                    showlegend=False,
                ),
                row=1,
                col=2,
            )
        fig_rev_ts.update_yaxes(title_text="VND billion", row=1, col=1)
        fig_rev_ts.update_yaxes(title_text="VND billion", row=1, col=2)
        fig_rev_ts.update_layout(
            height=370,
            margin=dict(t=45, b=35, l=45, r=25),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.08, xanchor="right", x=1.0
            ),
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_rev_ts, use_container_width=True)
        st.caption(
            "*Note: 9M/2026 reflects 9-month cumulative figures as reported in the source workbook (not annualized)."
        )

    # Tab 2: Profitability Ratio Comparison Chart
    with chart_tab2:
        prof_metrics = [
            ("Gross Profit Margin (GPM, %)", "GPM (%)"),
            ("Net Profit Margin (NPM, %)", "NPM (%)"),
            ("Return on Average Equity (ROAE, %)", "ROAE (%)"),
            ("Return on Average Assets (ROAA, %)", "ROAA (%)"),
        ]
        fig_prof = go.Figure()
        for t in tickers:
            t_label = f"{t} – {_clean_company_name(company_names[t])} ({'Holding' if t == holding_ticker else 'Peer'})"
            vals = [
                _get_metric_val(df_ind, m_full, t, selected_period)
                for m_full, _ in prof_metrics
            ]
            fig_prof.add_trace(
                go.Bar(
                    x=[m_short for _, m_short in prof_metrics],
                    y=vals,
                    name=t_label,
                    marker_color=colors[t],
                    text=[format_industry_metric_value(v, "%") for v in vals],
                    textposition="outside",
                )
            )
        fig_prof.update_layout(
            title=f"Profitability Ratios Comparison – {selected_industry} ({selected_period})",
            barmode="group",
            yaxis_title="Percentage (%)",
            height=420,
            margin=dict(t=55, b=35, l=45, r=25),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0
            ),
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_prof, use_container_width=True)

    # Tab 3: Liquidity and Solvency Comparison
    with chart_tab3:
        fig_liq_sol = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=(
                f"Liquidity & Interest Coverage ({selected_period}, x)",
                f"Leverage & Solvency Ratios ({selected_period}, %)",
            ),
            horizontal_spacing=0.12,
        )
        liq_metrics = [
            ("Current Ratio (CR, x)", "Current Ratio (x)"),
            ("Interest Coverage Ratio (ICR, x)", "Interest Coverage (x)"),
        ]
        sol_metrics = [
            ("Debt-to-Total Assets Ratio (D/A, %)", "Debt / Assets (%)"),
            ("Debt-to-Equity Ratio (D/E, %)", "Debt / Equity (%)"),
        ]
        for t in tickers:
            t_label = f"{t} ({'Holding' if t == holding_ticker else 'Peer'})"
            y_liq = [
                _get_metric_val(df_ind, m_f, t, selected_period)
                for m_f, _ in liq_metrics
            ]
            y_sol = [
                _get_metric_val(df_ind, m_f, t, selected_period)
                for m_f, _ in sol_metrics
            ]
            fig_liq_sol.add_trace(
                go.Bar(
                    x=[m_s for _, m_s in liq_metrics],
                    y=y_liq,
                    name=t_label,
                    marker_color=colors[t],
                    text=[format_industry_metric_value(v, "x") for v in y_liq],
                    textposition="outside",
                ),
                row=1,
                col=1,
            )
            fig_liq_sol.add_trace(
                go.Bar(
                    x=[m_s for _, m_s in sol_metrics],
                    y=y_sol,
                    name=t_label,
                    marker_color=colors[t],
                    text=[format_industry_metric_value(v, "%") for v in y_sol],
                    textposition="outside",
                    showlegend=False,
                ),
                row=1,
                col=2,
            )
        fig_liq_sol.update_yaxes(title_text="Multiple (x)", row=1, col=1)
        fig_liq_sol.update_yaxes(title_text="Percentage (%)", row=1, col=2)
        fig_liq_sol.update_layout(
            barmode="group",
            height=410,
            margin=dict(t=55, b=35, l=45, r=25),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.08, xanchor="right", x=1.0
            ),
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_liq_sol, use_container_width=True)

    # Tab 4: Valuation Ratio Comparison
    with chart_tab4:
        fig_val = make_subplots(
            rows=1,
            cols=2,
            subplot_titles=(
                f"Valuation Multiples – P/E & P/B ({selected_period}, x)",
                f"Per-Share Indicators – EPS & BVPS ({selected_period}, VND)",
            ),
            horizontal_spacing=0.12,
        )
        mult_metrics = [
            ("Price-to-Earnings Ratio (P/E, x)", "P/E (x)"),
            ("Price-to-Book Value Ratio (P/B, x)", "P/B (x)"),
        ]
        ps_metrics = [
            ("Earnings per Share (EPS, VND)", "EPS (VND)"),
            ("Book Value per Share (BVPS, VND)", "BVPS (VND)"),
        ]
        for t in tickers:
            t_label = f"{t} ({'Holding' if t == holding_ticker else 'Peer'})"
            y_mult = [
                _get_metric_val(df_ind, m_f, t, selected_period)
                for m_f, _ in mult_metrics
            ]
            y_ps = [
                _get_metric_val(df_ind, m_f, t, selected_period)
                for m_f, _ in ps_metrics
            ]
            fig_val.add_trace(
                go.Bar(
                    x=[m_s for _, m_s in mult_metrics],
                    y=y_mult,
                    name=t_label,
                    marker_color=colors[t],
                    text=[format_industry_metric_value(v, "x") for v in y_mult],
                    textposition="outside",
                ),
                row=1,
                col=1,
            )
            fig_val.add_trace(
                go.Bar(
                    x=[m_s for _, m_s in ps_metrics],
                    y=y_ps,
                    name=t_label,
                    marker_color=colors[t],
                    text=[format_industry_metric_value(v, "VND") for v in y_ps],
                    textposition="outside",
                    showlegend=False,
                ),
                row=1,
                col=2,
            )
        fig_val.update_yaxes(title_text="Multiple (x)", row=1, col=1)
        fig_val.update_yaxes(title_text="VND / Share", row=1, col=2)
        fig_val.update_layout(
            barmode="group",
            height=410,
            margin=dict(t=55, b=35, l=45, r=25),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.08, xanchor="right", x=1.0
            ),
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_val, use_container_width=True)

    # Tab 5: Custom Metric Explorer
    with chart_tab5:
        metric_options = [item["label"] for item in INDUSTRY_METRIC_CATALOG]
        metric_meta_map = {item["label"]: item for item in INDUSTRY_METRIC_CATALOG}
        chosen_metric = st.selectbox(
            "Choose Financial Indicator to Inspect Across Periods",
            options=metric_options,
            index=0,
            key="sec02_custom_metric",
        )
        chosen_meta = metric_meta_map[chosen_metric]
        chosen_unit = chosen_meta["unit"]

        fig_custom = go.Figure()
        for t in tickers:
            t_label = f"{t} – {_clean_company_name(company_names[t])} ({'Holding' if t == holding_ticker else 'Peer'})"
            y_series = [
                _get_metric_val(df_ind, chosen_metric, t, p) for p in periods
            ]
            fig_custom.add_trace(
                go.Scatter(
                    x=periods,
                    y=y_series,
                    mode="lines+markers+text",
                    name=t_label,
                    line=dict(color=colors[t], width=3.0),
                    marker=dict(size=8),
                    text=[
                        format_industry_metric_value(v, chosen_unit)
                        if v is not None
                        else ""
                        for v in y_series
                    ],
                    textposition="top center",
                    connectgaps=False,
                )
            )
        fig_custom.update_layout(
            title=f"{chosen_metric} – {selected_industry} (2021 – 9M/2026)",
            yaxis_title=chosen_unit,
            xaxis_title="Reporting Period",
            height=410,
            margin=dict(t=55, b=35, l=45, r=25),
            legend=dict(
                orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0.0
            ),
            plot_bgcolor="#FFFFFF",
            paper_bgcolor="#FFFFFF",
        )
        st.plotly_chart(fig_custom, use_container_width=True)


if __name__ == "__main__":
    render_page()
