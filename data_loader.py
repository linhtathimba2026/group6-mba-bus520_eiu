"""Read-only Excel ingestion and standardized portfolio metric engine.

All Excel source files are opened strictly read-only and cached via @st.cache_data.
Portfolio calculations enforce the workbook's approved allocation
(DHG 58.7%, BMP 23.2%, GMD 18.1%) without modifying any source workbook.
Section 04 live monitoring is strictly bounded to 26 October 2026 - 04 December 2026.
"""

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Tuple
import unicodedata
import numpy as np
import openpyxl
import pandas as pd
import streamlit as st

try:
    import portfolio_config as _pc
except ImportError:
    _pc = None  # type: ignore[assignment]

TICKERS = getattr(_pc, "TICKERS", ["DHG", "BMP", "GMD"])
APPROVED_WEIGHTS = getattr(
    _pc, "APPROVED_WEIGHTS", {"DHG": 0.587, "BMP": 0.232, "GMD": 0.181}
)
INITIAL_CAPITAL_VND = getattr(_pc, "INITIAL_CAPITAL_VND", 5_000_000_000)
HORIZON_YEARS = getattr(_pc, "HORIZON_YEARS", 5)
TARGET_ANNUAL_RETURN = getattr(_pc, "TARGET_ANNUAL_RETURN", 0.11)
RISK_FREE_RATE_ANNUAL = getattr(_pc, "RISK_FREE_RATE_ANNUAL", 0.055)
TRADING_DAYS_PER_YEAR = getattr(_pc, "TRADING_DAYS_PER_YEAR", 252)
STOP_LOSS_THRESHOLDS = getattr(
    _pc, "STOP_LOSS_THRESHOLDS", {"DHG": -0.10, "BMP": -0.10, "GMD": -0.15}
)

# Strict Section 04 portfolio monitoring window (26/10/2026 - 04/12/2026)
MONITORING_START_DATE = pd.Timestamp("2026-10-26")
MONITORING_END_DATE = pd.Timestamp("2026-12-04")

INDUSTRY_REPORTING_PERIODS: List[str] = [
    "2021",
    "2022",
    "2023",
    "2024",
    "2025",
    "9M/2026",
]

INDUSTRY_COMPANIES: Dict[str, Dict[str, Any]] = {
    "Healthcare & Pharmaceuticals": {
        "sheet": "DHG-TRA-IMP",
        "tickers": ["DHG", "TRA", "IMP"],
        "company_names": {
            "DHG": "DHG Pharmaceutical JSC",
            "TRA": "Traphaco JSC",
            "IMP": "Imexpharm Corp.",
        },
        "colors": {
            "DHG": "#1B4F72",
            "TRA": "#2E86C1",
            "IMP": "#16A085",
        },
        "portfolio_holding": "DHG",
    },
    "Construction Materials": {
        "sheet": "BMP-HT1-VGC",
        "tickers": ["BMP", "HT1", "VGC"],
        "company_names": {
            "BMP": "Binh Minh Plastics JSC",
            "HT1": "Vicem Ha Tien Cement JSC",
            "VGC": "Viglacera Corp. - JSC",
        },
        "colors": {
            "BMP": "#1B4F72",
            "HT1": "#D68910",
            "VGC": "#117864",
        },
        "portfolio_holding": "BMP",
    },
    "Logistics & Port Operations": {
        "sheet": "GMD-VSC-PDN",
        "tickers": ["GMD", "VSC", "PDN"],
        "company_names": {
            "GMD": "Gemadept Corp.",
            "VSC": "Vietnam Container Shipping JSC",
            "PDN": "Dong Nai Port JSC",
        },
        "colors": {
            "GMD": "#1B4F72",
            "VSC": "#8E44AD",
            "PDN": "#1E8449",
        },
        "portfolio_holding": "GMD",
    },
}

INDUSTRY_METRIC_CATALOG: List[Dict[str, str]] = [
    {
        "group": "A. Financial Figures (VND billion)",
        "excel_metric": "Net revenue",
        "label": "Net Revenue",
        "unit": "VND bn",
        "direction": "higher",
    },
    {
        "group": "A. Financial Figures (VND billion)",
        "excel_metric": "Gross profit",
        "label": "Gross Profit",
        "unit": "VND bn",
        "direction": "higher",
    },
    {
        "group": "A. Financial Figures (VND billion)",
        "excel_metric": "Net profit after tax",
        "label": "Net Profit After Tax",
        "unit": "VND bn",
        "direction": "higher",
    },
    {
        "group": "A. Financial Figures (VND billion)",
        "excel_metric": "Total assets",
        "label": "Total Assets",
        "unit": "VND bn",
        "direction": "neutral",
    },
    {
        "group": "A. Financial Figures (VND billion)",
        "excel_metric": "Total liabilities",
        "label": "Total Liabilities",
        "unit": "VND bn",
        "direction": "neutral",
    },
    {
        "group": "A. Financial Figures (VND billion)",
        "excel_metric": "Owners' equity",
        "label": "Owners' Equity",
        "unit": "VND bn",
        "direction": "neutral",
    },
    {
        "group": "B. Profitability Ratios",
        "excel_metric": "1. Gross Profit Margin (GPM, %)",
        "label": "Gross Profit Margin (GPM, %)",
        "unit": "%",
        "direction": "higher",
    },
    {
        "group": "B. Profitability Ratios",
        "excel_metric": "2. Net Profit Margin (NPM, %)",
        "label": "Net Profit Margin (NPM, %)",
        "unit": "%",
        "direction": "higher",
    },
    {
        "group": "B. Profitability Ratios",
        "excel_metric": "3. Return on Average Equity (ROAE, %)",
        "label": "Return on Average Equity (ROAE, %)",
        "unit": "%",
        "direction": "higher",
    },
    {
        "group": "B. Profitability Ratios",
        "excel_metric": "4. Return on Average Assets (ROAA, %)",
        "label": "Return on Average Assets (ROAA, %)",
        "unit": "%",
        "direction": "higher",
    },
    {
        "group": "C. Liquidity Ratios",
        "excel_metric": "5. Current Ratio (CR, x)",
        "label": "Current Ratio (CR, x)",
        "unit": "x",
        "direction": "higher",
    },
    {
        "group": "D. Solvency Ratios",
        "excel_metric": "6. Interest Coverage Ratio (ICR, x)",
        "label": "Interest Coverage Ratio (ICR, x)",
        "unit": "x",
        "direction": "higher",
    },
    {
        "group": "D. Solvency Ratios",
        "excel_metric": "7. Debt-to-Total Assets Ratio (D/A, %)",
        "label": "Debt-to-Total Assets Ratio (D/A, %)",
        "unit": "%",
        "direction": "lower",
    },
    {
        "group": "D. Solvency Ratios",
        "excel_metric": "8. Debt-to-Equity Ratio (D/E, %)",
        "label": "Debt-to-Equity Ratio (D/E, %)",
        "unit": "%",
        "direction": "lower",
    },
    {
        "group": "E. Market Valuation & Per-Share Indicators",
        "excel_metric": "9. Price-to-Earnings Ratio (P/E, x)",
        "label": "Price-to-Earnings Ratio (P/E, x)",
        "unit": "x",
        "direction": "neutral",
    },
    {
        "group": "E. Market Valuation & Per-Share Indicators",
        "excel_metric": "10. Price-to-Book Value Ratio (P/B, x)",
        "label": "Price-to-Book Value Ratio (P/B, x)",
        "unit": "x",
        "direction": "neutral",
    },
    {
        "group": "E. Market Valuation & Per-Share Indicators",
        "excel_metric": "11. Earnings per Share (EPS, VND, trailing 4 quarters)",
        "label": "Earnings per Share (EPS, VND)",
        "unit": "VND",
        "direction": "higher",
    },
    {
        "group": "E. Market Valuation & Per-Share Indicators",
        "excel_metric": "12. Book Value per Share (BVPS, VND)",
        "label": "Book Value per Share (BVPS, VND)",
        "unit": "VND",
        "direction": "higher",
    },
]

WORKBOOK_STEP31_CANDIDATES: List[str] = [
    "Step 3.1 Main comparison.xlsx",
    "Step 3.1 Main comparison (1).xlsx",
    "Step 3.1 Main Comparison.xlsx",
]

WORKBOOK_44B_CANDIDATES: List[str] = ["STEP 4 FINAL.xlsx", "STEP 4 FINAL(2).xlsx", "STEP 4 FINAL(1).xlsx"]

WORKBOOK_LINH_CANDIDATES: List[str] = ["STEP 4 FINAL.xlsx", "STEP 4 FINAL(2).xlsx", "STEP 4 FINAL(1).xlsx"]

WORKBOOK_MARKOWITZ_CANDIDATES: List[str] = [
    "DHG_BMP_GMD_Markowitz_PV.xlsx",
    "DHG_BMP_GMD_Markowitz_PV (1).xlsx",
]


def format_industry_metric_value(val: Any, unit: str, pct_decimals: int = 1) -> str:
    """Format an Excel metric value cleanly according to its unit without altering raw data."""
    if val is None or pd.isna(val):
        return "N/A"
    num = float(val)
    if unit == "VND bn":
        return f"{num:,.0f}" if abs(num - round(num)) < 1e-6 else f"{num:,.1f}"
    if unit == "%":
        return f"{num:,.{pct_decimals}f}%"
    if unit == "x":
        return f"{num:,.2f}x"
    if unit == "VND":
        return f"{num:,.0f}" if abs(num - round(num)) < 1e-4 else f"{num:,.2f}"
    return f"{num:,.2f}"


def _resolve_workbook(candidates: List[str]) -> Path:
    """Locate an existing workbook matching NFC/NFD Unicode filenames across OS platforms."""
    normalized_candidates = [
        unicodedata.normalize("NFC", name).strip() for name in candidates
    ]
    search_dirs = [Path("."), Path(__file__).resolve().parent, Path(__file__).resolve().parent / "data", Path("/mnt/data")]
    for cand in normalized_candidates:
        for directory in search_dirs:
            if not directory.exists():
                continue
            for entry in directory.iterdir():
                if entry.is_file():
                    norm_name = unicodedata.normalize("NFC", entry.name).strip()
                    if norm_name == cand:
                        return entry
    raise FileNotFoundError(
        f"Could not find any of {candidates} in project directory."
    )


def _read_sheet_rows(ws: Any) -> List[Tuple[Any, ...]]:
    """Materialize all rows from a read-only or standard worksheet into a 0-based list."""
    return list(ws.iter_rows(values_only=True))


def _cell_val(rows: List[Tuple[Any, ...]], r_1based: int, c_1based: int) -> Any:
    """Safely read a 1-based (row, col) value from a materialized sheet row list."""
    if r_1based < 1 or r_1based > len(rows):
        return None
    row = rows[r_1based - 1]
    if c_1based < 1 or c_1based > len(row):
        return None
    return row[c_1based - 1]


def _parse_excel_date(raw_val: Any, dayfirst: bool = True) -> pd.Timestamp:
    """Safely parse Excel serial/datetime or Vietnamese dd/mm/yyyy date strings."""
    if raw_val is None or (isinstance(raw_val, float) and np.isnan(raw_val)):
        return pd.NaT
    if isinstance(raw_val, (pd.Timestamp, np.datetime64)):
        ts = pd.to_datetime(raw_val, errors="coerce")
        return ts.normalize() if pd.notna(ts) else pd.NaT
    if hasattr(raw_val, "year") and hasattr(raw_val, "month") and hasattr(raw_val, "day"):
        ts = pd.to_datetime(raw_val, errors="coerce")
        return ts.normalize() if pd.notna(ts) else pd.NaT
    if isinstance(raw_val, str):
        s = raw_val.strip()
        if not s:
            return pd.NaT
        # ISO yyyy-mm-dd should not use dayfirst=True
        use_dayfirst = dayfirst and not bool(re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}", s))
        ts = pd.to_datetime(s, dayfirst=use_dayfirst, errors="coerce")
        return ts.normalize() if pd.notna(ts) else pd.NaT
    ts = pd.to_datetime(raw_val, errors="coerce")
    return ts.normalize() if pd.notna(ts) else pd.NaT


def _find_row_containing(
    ws: Any, target_text: str, col_idx: int = 1, max_scan: int = 100
) -> int:
    """Dynamically locate the 1-based row index containing target_text in col_idx."""
    target_low = target_text.strip().lower()
    if isinstance(ws, list):
        for r in range(1, min(len(ws), max_scan) + 1):
            val = _cell_val(ws, r, col_idx)
            if val is not None and target_low in str(val).strip().lower():
                return r
        raise ValueError(
            f"Could not locate '{target_text}' in column {col_idx}."
        )
    for r in range(1, min(ws.max_row, max_scan) + 1):
        val = ws.cell(r, col_idx).value
        if val is not None and target_low in str(val).strip().lower():
            return r
    raise ValueError(
        f"Could not locate '{target_text}' in column {col_idx} of '{ws.title}'."
    )


def _require_sheet(wb: openpyxl.Workbook, sheet_name: str, workbook_name: str) -> Any:
    """Return worksheet by exact or case-insensitive name, raising clear error if missing."""
    if sheet_name in wb.sheetnames:
        return wb[sheet_name]
    norm_target = unicodedata.normalize("NFC", sheet_name).strip().lower()
    for actual in wb.sheetnames:
        if unicodedata.normalize("NFC", actual).strip().lower() == norm_target:
            return wb[actual]
    raise ValueError(
        f"Required worksheet '{sheet_name}' not found in workbook '{workbook_name}'. "
        f"Available sheets: {wb.sheetnames}"
    )


def _canonical_period(raw_val: Any) -> Optional[str]:
    """Normalize a cell header into one of INDUSTRY_REPORTING_PERIODS if applicable."""
    if raw_val is None:
        return None
    if isinstance(raw_val, (int, float)) and not isinstance(raw_val, bool):
        yr = int(round(float(raw_val)))
        if str(yr) in INDUSTRY_REPORTING_PERIODS:
            return str(yr)
        return None
    s = re.sub(r"\s+", "", str(raw_val).strip()).upper()
    s_no_fy = s.removeprefix("FY")
    if s_no_fy in {"2021", "2022", "2023", "2024", "2025"}:
        return s_no_fy
    if s in {"9M/2026", "9M2026", "9M-2026", "9M/26", "9M26"}:
        return "9M/2026"
    return None


def _norm_metric_key(text: str) -> str:
    """Normalize metric names for resilient matching across Excel formatting variations."""
    s = unicodedata.normalize("NFC", str(text)).strip().lower()
    s = re.sub(r"^\d+\.\s*", "", s)
    s = re.sub(r"\s+", " ", s)
    return s


def _match_catalog_item(cell_text: Any) -> Optional[Dict[str, str]]:
    """Match an Excel row label to its INDUSTRY_METRIC_CATALOG entry."""
    if cell_text is None or isinstance(cell_text, (int, float)):
        return None
    raw_str = unicodedata.normalize("NFC", str(cell_text)).strip()
    if not raw_str:
        return None
    norm_cell = _norm_metric_key(raw_str)
    norm_cell_no_paren = re.sub(r"\s*\([^)]*\)", "", norm_cell).strip()

    for item in INDUSTRY_METRIC_CATALOG:
        xl_norm = _norm_metric_key(item["excel_metric"])
        lbl_norm = _norm_metric_key(item["label"])
        xl_no_paren = re.sub(r"\s*\([^)]*\)", "", xl_norm).strip()
        if norm_cell in {xl_norm, lbl_norm} or (
            norm_cell_no_paren and norm_cell_no_paren == xl_no_paren
        ):
            return item
    return None


def _detect_ticker_in_text(
    cell_val: Any, tickers: List[str], company_names: Dict[str, str]
) -> Optional[str]:
    """Detect if a cell identifies one of the industry's companies by ticker or name."""
    if cell_val is None or isinstance(cell_val, (int, float)):
        return None
    s = unicodedata.normalize("NFC", str(cell_val)).strip()
    if not s:
        return None
    s_upper = s.upper()
    for t in tickers:
        if re.search(rf"\b{re.escape(t)}\b", s_upper):
            return t
    s_low = s.lower()
    for t, cname in company_names.items():
        if cname.lower() in s_low or (s_low in cname.lower() and len(s_low) >= 6):
            return t
    return None


def _parse_industry_sheet(
    ws: Any, tickers: List[str], company_names: Dict[str, str]
) -> pd.DataFrame:
    """Parse an industry sheet supporting horizontal, vertical, and sub-row Excel layouts."""
    max_r = ws.max_row
    max_c = ws.max_column
    grid: List[List[Any]] = [
        [ws.cell(r, c).value for c in range(1, max_c + 1)]
        for r in range(1, max_r + 1)
    ]

    header_blocks_by_row: Dict[int, List[Dict[str, Any]]] = {}
    for r_idx, row in enumerate(grid):
        period_cols: List[Tuple[int, str]] = []
        for c_idx, val in enumerate(row):
            cp = _canonical_period(val)
            if cp is not None:
                period_cols.append((c_idx, cp))
        if len(period_cols) >= 3:
            blocks: List[Dict[str, Any]] = []
            cur_map: Dict[str, int] = {}
            cur_cols: List[int] = []
            for c_idx, cp in period_cols:
                if cp in cur_map:
                    blocks.append(
                        {
                            "cols": cur_map,
                            "min_col": min(cur_cols),
                            "max_col": max(cur_cols),
                        }
                    )
                    cur_map = {}
                    cur_cols = []
                cur_map[cp] = c_idx
                cur_cols.append(c_idx)
            if cur_map:
                blocks.append(
                    {
                        "cols": cur_map,
                        "min_col": min(cur_cols),
                        "max_col": max(cur_cols),
                    }
                )
            header_blocks_by_row[r_idx] = blocks

    extracted: Dict[Tuple[str, str], Dict[str, float]] = {
        (t, item["label"]): {p: np.nan for p in INDUSTRY_REPORTING_PERIODS}
        for t in tickers
        for item in INDUSTRY_METRIC_CATALOG
    }

    sorted_header_rows = sorted(header_blocks_by_row.keys())
    if sorted_header_rows:
        wide_rows = [
            r for r in sorted_header_rows if len(header_blocks_by_row[r]) >= 2
        ]
        if wide_rows:
            h_row = wide_rows[0]
            blocks = header_blocks_by_row[h_row]
            block_tickers: List[str] = []
            for b_idx, blk in enumerate(blocks):
                found_t: Optional[str] = None
                for scan_r in range(max(0, h_row - 3), h_row + 1):
                    for scan_c in range(
                        max(0, blk["min_col"] - 1),
                        min(max_c, blk["max_col"] + 1),
                    ):
                        found_t = _detect_ticker_in_text(
                            grid[scan_r][scan_c], tickers, company_names
                        )
                        if found_t:
                            break
                    if found_t:
                        break
                if not found_t and b_idx < len(tickers):
                    found_t = tickers[b_idx]
                block_tickers.append(found_t or "")

            for r_idx in range(h_row + 1, max_r):
                row = grid[r_idx]
                for b_idx, blk in enumerate(blocks):
                    t = block_tickers[b_idx]
                    if t not in tickers:
                        continue
                    label_candidates = list(
                        range(max(0, blk["min_col"] - 2), blk["min_col"])
                    ) + [0, 1]
                    cat_item = None
                    for lc in label_candidates:
                        if lc < len(row):
                            cat_item = _match_catalog_item(row[lc])
                            if cat_item is not None:
                                break
                    if cat_item is None:
                        continue
                    for p, c_idx in blk["cols"].items():
                        num = pd.to_numeric(row[c_idx], errors="coerce")
                        if pd.notna(num):
                            extracted[(t, cat_item["label"])][p] = float(num)
        else:
            active_cols: Dict[str, int] = header_blocks_by_row[sorted_header_rows[0]][0][
                "cols"
            ]
            first_period_col = min(active_cols.values())
            current_ticker: Optional[str] = None
            pending_metric: Optional[Dict[str, str]] = None

            for r_idx in range(sorted_header_rows[0], max_r):
                if r_idx in header_blocks_by_row:
                    blk = header_blocks_by_row[r_idx][0]
                    active_cols = blk["cols"]
                    first_period_col = min(active_cols.values())
                    for back_r in range(max(0, r_idx - 2), r_idx + 1):
                        for c_idx in range(0, min(max_c, first_period_col + 2)):
                            det = _detect_ticker_in_text(
                                grid[back_r][c_idx], tickers, company_names
                            )
                            if det:
                                current_ticker = det
                                break
                    continue

                row = grid[r_idx]
                left_cells = row[:first_period_col]

                row_ticker: Optional[str] = None
                row_metric: Optional[Dict[str, str]] = None
                for cell in left_cells:
                    if row_metric is None:
                        m_hit = _match_catalog_item(cell)
                        if m_hit is not None:
                            row_metric = m_hit
                            continue
                    if row_ticker is None:
                        t_hit = _detect_ticker_in_text(cell, tickers, company_names)
                        if t_hit is not None:
                            row_ticker = t_hit

                has_numeric = any(
                    pd.notna(pd.to_numeric(row[c], errors="coerce"))
                    for c in active_cols.values()
                    if c < len(row)
                )

                if row_metric is not None and not has_numeric:
                    pending_metric = row_metric
                    continue

                if row_ticker is not None and not has_numeric and row_metric is None:
                    current_ticker = row_ticker
                    pending_metric = None
                    continue

                target_ticker = row_ticker or current_ticker
                target_metric = row_metric or (
                    pending_metric if row_ticker is not None else None
                )

                if target_ticker in tickers and target_metric is not None and has_numeric:
                    for p, c_idx in active_cols.items():
                        if c_idx < len(row):
                            num = pd.to_numeric(row[c_idx], errors="coerce")
                            if pd.notna(num):
                                extracted[(target_ticker, target_metric["label"])][p] = (
                                    float(num)
                                )

    records: List[Dict[str, Any]] = []
    for item in INDUSTRY_METRIC_CATALOG:
        for t in tickers:
            rec: Dict[str, Any] = {
                "Group": item["group"],
                "Metric": item["label"],
                "Excel_Metric": item["excel_metric"],
                "Unit": item["unit"],
                "Direction": item["direction"],
                "Ticker": t,
                "Company": company_names.get(t, t),
            }
            rec.update(extracted[(t, item["label"])])
            records.append(rec)

    return pd.DataFrame(records)


@st.cache_data(show_spinner=False)
def load_industry_comparison() -> Dict[str, Any]:
    """Load 'Step 3.1 Main comparison.xlsx' across all 3 industry peer sheets."""
    path = _resolve_workbook(WORKBOOK_STEP31_CANDIDATES)
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)

    by_industry: Dict[str, pd.DataFrame] = {}
    sheet_meta: Dict[str, Dict[str, str]] = {}

    for industry_name, cfg in INDUSTRY_COMPANIES.items():
        expected_sheet = cfg["sheet"]
        if expected_sheet in wb.sheetnames:
            actual_sheet = expected_sheet
        else:
            norm_target = expected_sheet.replace(" ", "").lower()
            matches = [
                s
                for s in wb.sheetnames
                if s.replace(" ", "").lower() == norm_target
            ]
            actual_sheet = matches[0] if matches else wb.sheetnames[0]

        ws = wb[actual_sheet]
        tickers = cfg["tickers"]
        company_names = cfg["company_names"]

        by_industry[industry_name] = _parse_industry_sheet(
            ws, tickers=tickers, company_names=company_names
        )
        sheet_meta[industry_name] = {
            "sheet": actual_sheet,
            "tickers": ", ".join(tickers),
        }

    wb.close()

    return {
        "source_file": path.name,
        "by_industry": by_industry,
        "sheet_meta": sheet_meta,
    }


@st.cache_data(show_spinner=False)
@st.cache_data(show_spinner=False)
def load_44b_ratios_and_periods() -> Dict[str, Any]:
    """Load risk ratios and return series from STEP 4 FINAL.xlsx / 4.4B."""
    path = _resolve_workbook(WORKBOOK_44B_CANDIDATES)
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        ws = _require_sheet(wb, "4.4B", path.name)
        rows = _read_sheet_rows(ws)
    finally:
        wb.close()

    # This worksheet deliberately stores the final ratio outputs in H18:H21.
    # Use cached Excel values to preserve the approved workbook methodology.
    def cell(r: int, c: int) -> Any:
        return _cell_val(rows, r, c)

    def number(r: int, c: int, default: float = np.nan) -> float:
        value = pd.to_numeric(cell(r, c), errors="coerce")
        return float(value) if pd.notna(value) else default

    rf_annual = number(20, 2, RISK_FREE_RATE_ANNUAL)
    trading_days = int(round(number(21, 2, TRADING_DAYS_PER_YEAR)))
    weights = {t: number(17 + i, 2, APPROVED_WEIGHTS[t]) for i, t in enumerate(TICKERS)}

    def extract_block(start_row: int, end_row: int) -> pd.DataFrame:
        records = []
        for r in range(start_row, end_row + 1):
            dt = _parse_excel_date(cell(r, 1))
            vals = [pd.to_numeric(cell(r, c), errors="coerce") for c in range(2, 6)]
            if pd.isna(dt) or any(pd.isna(v) for v in vals):
                continue
            vn, dhg, bmp, gmd = map(float, vals)
            records.append({"Date": dt, "VN-Index": vn, "DHG": dhg, "BMP": bmp, "GMD": gmd})
        df = pd.DataFrame(records)
        if df.empty:
            return df
        df = df.sort_values("Date").drop_duplicates("Date").reset_index(drop=True)
        df["r_VNIndex"] = df["VN-Index"].pct_change()
        for ticker in TICKERS:
            df[f"r_{ticker}"] = df[ticker].pct_change()
        df["r_Portfolio"] = sum(weights[t] * df[f"r_{t}"] for t in TICKERS)
        df["Active_Return"] = df["r_Portfolio"] - df["r_VNIndex"]
        df["Portfolio_100"] = 100 * (1 + df["r_Portfolio"].fillna(0)).cumprod()
        df["VNIndex_100"] = 100 * (1 + df["r_VNIndex"].fillna(0)).cumprod()
        return df

    # Simulation rows: 27–55; pre-investment rows: 60–1300.
    df_sim = extract_block(27, 55)
    df_pre = extract_block(60, len(rows))
    df_sim = df_sim[(df_sim["Date"] >= MONITORING_START_DATE) & (df_sim["Date"] <= MONITORING_END_DATE)].reset_index(drop=True)
    if df_sim.empty or df_pre.empty:
        raise ValueError(f"Missing simulation or pre-investment return data in {path.name}.")

    # Keep the workbook's published 4.4B values; do not recompute or substitute a different methodology.
    metrics = {
        "weights": weights, "rf_annual": rf_annual,
        "rf_daily": number(22, 2), "trading_days": trading_days,
        "sim_obs": int(number(5, 8, 28)), "pre_obs": int(number(6, 8, len(df_pre))),
        "sim_start_date": df_sim["Date"].min(), "sim_end_date": df_sim["Date"].max(),
        "pre_start_date": df_pre["Date"].min(), "pre_end_date": df_pre["Date"].max(),
        "avg_daily_rp": number(8, 8), "avg_daily_rm": number(8, 9),
        "ann_rp": number(9, 8), "ann_rm": number(9, 9),
        "daily_vol_p": number(11, 8), "daily_vol_m": number(11, 9),
        "ann_vol_p": number(12, 8), "ann_vol_m": number(12, 9),
        "beta_p": number(13, 8), "beta_p_pre": number(14, 8),
        "asset_betas_pre": {},
        "daily_te": number(15, 8), "ann_te": number(16, 8),
        "sharpe_p": number(18, 8), "sharpe_m": number(18, 9),
        "treynor_p": number(19, 8), "treynor_m": number(19, 9),
        "jensens_alpha": number(20, 8), "info_ratio": number(21, 8),
    }
    xl_cached = {
        "sim_obs": number(5, 8), "pre_obs": number(6, 8),
        "avg_daily_rp": number(8, 8), "avg_daily_rm": number(8, 9),
        "ann_rp": number(9, 8), "ann_rm": number(9, 9),
        "daily_vol_p": number(11, 8), "daily_vol_m": number(11, 9),
        "ann_vol_p": number(12, 8), "ann_vol_m": number(12, 9),
        "beta_p": number(13, 8), "beta_p_pre": number(14, 8),
        "daily_te": number(15, 8), "ann_te": number(16, 8),
        "sharpe_p": number(18, 8), "sharpe_m": number(18, 9),
        "treynor_p": number(19, 8), "treynor_m": number(19, 9),
        "jensens_alpha": number(20, 8), "info_ratio": number(21, 8),
    }
    return {"source_file": path.name, "sheet_name": "4.4B", "df_sim": df_sim,
            "df_pre": df_pre, "metrics": metrics, "xl_cached": xl_cached}


@st.cache_data(show_spinner=False)
def load_five_year_history() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Load 5-year pre-investment daily prices & returns for Sections 01 & 04 reference."""
    bundle = load_44b_ratios_and_periods()
    df_pre = bundle["df_pre"].copy()
    for t in TICKERS:
        df_pre[f"{t}_100"] = 100.0 * (1.0 + df_pre[f"r_{t}"].fillna(0.0)).cumprod()
    meta = {
        "source_file": bundle["source_file"],
        "sheet_name": bundle["sheet_name"],
        "start_date": df_pre["Date"].min(),
        "end_date": df_pre["Date"].max(),
        "obs_count": int(df_pre["r_Portfolio"].dropna().shape[0]),
    }
    return df_pre, meta


def compute_performance_ratios(
    df_slice: pd.DataFrame, beta_pre: Optional[float] = None
) -> Dict[str, float]:
    """Compute standardized annualized return, risk, and 4 performance ratios on any slice."""
    valid = df_slice.dropna(subset=["r_Portfolio", "r_VNIndex"]).copy()
    n_obs = len(valid)
    if n_obs < 2:
        return {}

    rp = valid["r_Portfolio"].to_numpy(dtype=float)
    rm = valid["r_VNIndex"].to_numpy(dtype=float)
    active = rp - rm

    avg_rp = float(np.mean(rp))
    avg_rm = float(np.mean(rm))

    ann_rp = (1.0 + avg_rp) ** TRADING_DAYS_PER_YEAR - 1.0
    ann_rm = (1.0 + avg_rm) ** TRADING_DAYS_PER_YEAR - 1.0

    daily_vol_p = float(np.std(rp, ddof=1))
    daily_vol_m = float(np.std(rm, ddof=1))
    ann_vol_p = daily_vol_p * np.sqrt(TRADING_DAYS_PER_YEAR)
    ann_vol_m = daily_vol_m * np.sqrt(TRADING_DAYS_PER_YEAR)

    cov_pm = float(np.cov(rp, rm, ddof=1)[0, 1])
    var_m = float(np.var(rm, ddof=1))
    beta_p = cov_pm / var_m if var_m > 0 else np.nan
    alpha_beta = float(beta_pre) if beta_pre is not None else beta_p

    daily_te = float(np.std(active, ddof=1))
    ann_te = daily_te * np.sqrt(TRADING_DAYS_PER_YEAR)

    sharpe_p = (ann_rp - RISK_FREE_RATE_ANNUAL) / ann_vol_p if ann_vol_p > 0 else np.nan
    sharpe_m = (ann_rm - RISK_FREE_RATE_ANNUAL) / ann_vol_m if ann_vol_m > 0 else np.nan
    treynor_p = (ann_rp - RISK_FREE_RATE_ANNUAL) / beta_p if beta_p != 0 else np.nan
    treynor_m = ann_rm - RISK_FREE_RATE_ANNUAL
    jensens_alpha = ann_rp - (
        RISK_FREE_RATE_ANNUAL + alpha_beta * (ann_rm - RISK_FREE_RATE_ANNUAL)
    )
    info_ratio = (ann_rp - ann_rm) / ann_te if ann_te > 0 else np.nan

    return {
        "obs_count": n_obs,
        "avg_daily_rp": avg_rp,
        "avg_daily_rm": avg_rm,
        "ann_rp": ann_rp,
        "ann_rm": ann_rm,
        "ann_vol_p": ann_vol_p,
        "ann_vol_m": ann_vol_m,
        "beta_p": beta_p,
        "beta_p_pre": alpha_beta,
        "ann_te": ann_te,
        "sharpe_p": sharpe_p,
        "sharpe_m": sharpe_m,
        "treynor_p": treynor_p,
        "treynor_m": treynor_m,
        "jensens_alpha": jensens_alpha,
        "info_ratio": info_ratio,
    }


@st.cache_data(show_spinner=False)
@st.cache_data(show_spinner=False)
def load_monitoring_and_scenarios() -> Dict[str, Any]:
    """Load all Section 04 inputs from the consolidated STEP 4 FINAL workbook."""
    path = _resolve_workbook(WORKBOOK_LINH_CANDIDATES)
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    try:
        ws_mon = _require_sheet(wb, "4.2-4.3", path.name)
        ws_bm = _require_sheet(wb, "4.4 Benchmark", path.name)
        ws_hist = _require_sheet(wb, "1 YEAR DATA", path.name)
        ws_scen = _require_sheet(wb, "Scenario Analysis", path.name)
        ws_cal = _require_sheet(wb, "4.4B", path.name)
        rows_mon, rows_bm = _read_sheet_rows(ws_mon), _read_sheet_rows(ws_bm)
        rows_hist, rows_scen, rows_cal = _read_sheet_rows(ws_hist), _read_sheet_rows(ws_scen), _read_sheet_rows(ws_cal)
    finally:
        wb.close()

    def cv(rows, r, c):
        return _cell_val(rows, r, c)

    # Initial allocation: O3:U7 (shares are actual share counts; prices are VND).
    exec_records = []
    for r in range(3, 8):
        stock = cv(rows_mon, r, 15)
        if stock is None:
            continue
        exec_records.append({
            "Stock": str(stock).strip(),
            "Weight": pd.to_numeric(cv(rows_mon, r, 16), errors="coerce"),
            "Capital": pd.to_numeric(cv(rows_mon, r, 17), errors="coerce"),
            "Price on 26/10": pd.to_numeric(cv(rows_mon, r, 18), errors="coerce"),
            "Quantity": pd.to_numeric(cv(rows_mon, r, 19), errors="coerce"),
            "Value": pd.to_numeric(cv(rows_mon, r, 20), errors="coerce"),
            "Actual Weight": pd.to_numeric(cv(rows_mon, r, 21), errors="coerce"),
        })
    df_exec = pd.DataFrame(exec_records)
    holdings = df_exec[df_exec["Stock"].isin(TICKERS)].set_index("Stock")
    if not set(TICKERS).issubset(holdings.index):
        raise ValueError(f"Initial allocation table in {path.name} is missing one or more holdings.")
    shares = {t: float(holdings.loc[t, "Quantity"]) for t in TICKERS}
    init_capital = float(pd.to_numeric(df_exec.loc[df_exec["Stock"] == "TOTAL", "Capital"], errors="coerce").iloc[0])
    invested_init = float(sum(holdings.loc[t, "Value"] for t in TICKERS))
    residual_cash = float(pd.to_numeric(df_exec.loc[df_exec["Stock"] == "Cash remain", "Value"], errors="coerce").iloc[0])
    weights = {t: float(holdings.loc[t, "Weight"]) for t in TICKERS}

    # Daily monitoring: A3:M31; retain workbook status labels and calculate position valuation.
    daily = []
    for r in range(3, len(rows_mon) + 1):
        dt = _parse_excel_date(cv(rows_mon, r, 1))
        prices = [pd.to_numeric(cv(rows_mon, r, c), errors="coerce") for c in (2, 3, 4)]
        if pd.isna(dt) or any(pd.isna(x) for x in prices):
            continue
        rec = {"DATE": dt, **dict(zip(TICKERS, map(float, prices)))}
        for ticker, col in zip(TICKERS, (5, 6, 7)):
            rec[f"daily return {ticker}"] = pd.to_numeric(cv(rows_mon, r, col), errors="coerce")
        for ticker, change_col, status_col in zip(TICKERS, (8, 10, 12), (9, 11, 13)):
            rec[f"{ticker} % Change"] = pd.to_numeric(cv(rows_mon, r, change_col), errors="coerce")
            rec[f"{ticker} Stop-Loss"] = cv(rows_mon, r, status_col)
        daily.append(rec)
    df_stop = pd.DataFrame(daily).sort_values("DATE").drop_duplicates("DATE").reset_index(drop=True)
    df_stop = df_stop[(df_stop["DATE"] >= MONITORING_START_DATE) & (df_stop["DATE"] <= MONITORING_END_DATE)].reset_index(drop=True)
    if len(df_stop) != 29:
        raise ValueError(f"Expected 29 daily monitoring observations; found {len(df_stop)} in {path.name}.")

    # Stop-loss calibration: A40:L42.
    calib_records = []
    for r in range(40, 43):
        ticker = cv(rows_mon, r, 1)
        if ticker not in TICKERS:
            continue
        calib_records.append({
            "Stock": ticker, "1Y Daily Stdev": cv(rows_mon, r, 2),
            "10D Vol (1σ)": cv(rows_mon, r, 3), "1.5σ": cv(rows_mon, r, 4),
            "2σ": cv(rows_mon, r, 5), "2.5σ": cv(rows_mon, r, 6),
            "Final Stop-Loss": cv(rows_mon, r, 7), "Entry Price": cv(rows_mon, r, 8),
            "Stop-Loss Price": cv(rows_mon, r, 9), "Actual Weight": cv(rows_mon, r, 10),
            "Max Loss (VND)": cv(rows_mon, r, 11), "Portfolio DD Contrib.": cv(rows_mon, r, 12),
        })
    df_calib = pd.DataFrame(calib_records)
    calib_by_ticker = df_calib.set_index("Stock").to_dict("index")
    stop_loss_thresholds = {t: -abs(float(calib_by_ticker[t]["Final Stop-Loss"])) for t in TICKERS}

    for t in TICKERS:
        entry = float(df_stop[t].iloc[0])
        threshold = stop_loss_thresholds[t]
        df_stop[f"{t}_daily_ret"] = df_stop[t].pct_change()
        df_stop[f"{t}_cum_chg"] = (df_stop[t] - entry) / entry
        df_stop[f"{t}_sl_thresh"] = threshold
        df_stop[f"{t}_sl_price"] = entry * (1 + threshold)
        raw_status = df_stop[f"{t} Stop-Loss"].fillna("").astype(str).str.strip()
        fallback = np.where(df_stop[f"{t}_cum_chg"] <= threshold, "TRIGGER STOP-LOSS (Sell)", "Safe - Hold")
        df_stop[f"{t}_xl_status"] = np.where(raw_status.ne(""), raw_status, fallback)
        df_stop[f"{t}_status"] = np.select(
            [df_stop[f"{t}_cum_chg"] <= threshold, df_stop[f"{t}_cum_chg"] <= threshold + 0.03],
            ["Stop-Loss Triggered", "Warning"], default="Safe – Hold")
        df_stop[f"{t}_val_VND"] = df_stop[t] * 1000.0 * shares[t]
        df_stop[f"{t}_pnl_VND"] = df_stop[f"{t}_val_VND"] - float(holdings.loc[t, "Value"])
    df_stop["Equity_Value_VND"] = sum(df_stop[f"{t}_val_VND"] for t in TICKERS)
    df_stop["Portfolio_Value_VND"] = df_stop["Equity_Value_VND"] + residual_cash
    df_stop["Portfolio_PnL_VND"] = df_stop["Portfolio_Value_VND"] - init_capital
    df_stop["Portfolio_Cum_Return"] = df_stop["Portfolio_PnL_VND"] / init_capital
    df_stop["Portfolio_Daily_Return"] = df_stop["Portfolio_Value_VND"].pct_change()
    for t in TICKERS:
        df_stop[f"{t}_actual_weight"] = df_stop[f"{t}_val_VND"] / df_stop["Equity_Value_VND"]

    # Weekly valuation snapshots from O11:R16.
    weekly = []
    for r in range(11, 17):
        dt = _parse_excel_date(cv(rows_mon, r, 15))
        value = pd.to_numeric(cv(rows_mon, r, 16), errors="coerce")
        if pd.notna(dt) and pd.notna(value):
            weekly.append({"Date": dt, "Portfolio Value (VND)": float(value),
                           "Cumulative Return": cv(rows_mon, r, 17),
                           "Loss (VND)": cv(rows_mon, r, 18)})
    df_weekly = pd.DataFrame(weekly)

    # Benchmark series from A3:L31; portfolio index is target-weighted (not actual-share valuation).
    bm = []
    for r in range(3, len(rows_bm) + 1):
        dt = _parse_excel_date(cv(rows_bm, r, 1))
        vals = [pd.to_numeric(cv(rows_bm, r, c), errors="coerce") for c in range(2, 6)]
        if pd.isna(dt) or any(pd.isna(x) for x in vals):
            continue
        vn, dhg, bmp, gmd = map(float, vals)
        bm.append({"Date": dt, "VN-INDEX": vn, "DHG": dhg, "BMP": bmp, "GMD": gmd,
                   "Index_100_xl": cv(rows_bm, r, 11), "Portfolio_100_xl": cv(rows_bm, r, 12)})
    df_bench = pd.DataFrame(bm).sort_values("Date").reset_index(drop=True)
    df_bench = df_bench[(df_bench["Date"] >= MONITORING_START_DATE) & (df_bench["Date"] <= MONITORING_END_DATE)].reset_index(drop=True)
    df_bench["r_VNIndex"] = df_bench["VN-INDEX"].pct_change()
    for t in TICKERS:
        df_bench[f"r_{t}"] = df_bench[t].pct_change()
    df_bench["r_Portfolio"] = sum(weights[t] * df_bench[f"r_{t}"] for t in TICKERS)
    df_bench["VNIndex_100"] = pd.to_numeric(df_bench["Index_100_xl"], errors="coerce")
    df_bench["Portfolio_100"] = pd.to_numeric(df_bench["Portfolio_100_xl"], errors="coerce")
    df_bench["VNIndex_Cum_Return"] = df_bench["VNIndex_100"] / 100 - 1
    df_bench["Portfolio_Cum_Return"] = df_bench["Portfolio_100"] / 100 - 1

    def n(rows, r, c):
        x = pd.to_numeric(cv(rows, r, c), errors="coerce")
        return float(x) if pd.notna(x) else np.nan
    benchmark_summary = {
        "beta_portfolio": n(rows_bm, 7, 16),
        "vol_portfolio_250": n(rows_bm, 7, 17),
        "vol_vnindex_250": n(rows_bm, 7, 18),
        "total_return_vnindex": n(rows_bm, 11, 16),
        "total_return_portfolio": n(rows_bm, 11, 17),
        "stock_total_returns": {t: n(rows_bm, 14, 16+i) for i, t in enumerate(TICKERS)},
        "stock_betas": {},
    }

    # 1-year data is retained as a reference dataset only; it is not rendered as a separate history section.
    hist = []
    for r in range(2, len(rows_hist) + 1):
        dt = _parse_excel_date(cv(rows_hist, r, 1))
        if pd.isna(dt):
            continue
        rec = {"Date": dt}
        for t, c in zip(["VN-INDEX", *TICKERS], range(2, 6)):
            rec[t] = pd.to_numeric(cv(rows_hist, r, c), errors="coerce")
        hist.append(rec)
    df_sheet1 = pd.DataFrame(hist)

    # Scenario CAGR table A1:F6 and pre-calculated projection table J10:N17.
    scen_records = []
    for r in range(2, 7):
        label = cv(rows_scen, r, 1)
        if label is None:
            continue
        scen_records.append({"Stock / Benchmark": str(label), "Weight": cv(rows_scen, r, 2),
            "Initial Capital (VND)": cv(rows_scen, r, 3), "Worst Case": cv(rows_scen, r, 4),
            "Base Case": cv(rows_scen, r, 5), "Best Case": cv(rows_scen, r, 6)})
    df_scen = pd.DataFrame(scen_records)
    cagr_map = {row["Stock / Benchmark"]: {case: float(row[case]) for case in ("Worst Case", "Base Case", "Best Case")}
                for _, row in df_scen.iterrows()}
    init_cap_map = {row["Stock / Benchmark"]: float(row["Initial Capital (VND)"]) for _, row in df_scen.iterrows()}
    portfolio_cagrs = cagr_map["TOTAL PORTFOLIO"]
    scenario_projections = {}
    for case in ("Worst Case", "Base Case", "Best Case"):
        recs = []
        for r in range(11, 16):  # 2026–2030 rows as supplied in the workbook
            year = cv(rows_scen, r, 9)
            if not isinstance(year, (int, float)):
                continue
            recs.append({"YEAR": int(year), "Portfolio (VND)": cv(rows_scen, r, 10),
                "VN-Index (VND)": cv(rows_scen, r, 11),
                **{f"{t} Value (VND)": cv(rows_scen, r, 12+i) for i, t in enumerate(TICKERS)}})
        # Scenario-specific projection values are calculated using the scenario CAGR table,
        # starting from the 2026 initial capital, through 2031.
        base = {"TOTAL PORTFOLIO": init_cap_map["TOTAL PORTFOLIO"], "VN-INDEX": init_cap_map["VN-INDEX"],
                **{t: init_cap_map[t] for t in TICKERS}}
        cagr = {"TOTAL PORTFOLIO": cagr_map["TOTAL PORTFOLIO"][case], "VN-INDEX": cagr_map["VN-INDEX"][case],
                **{t: cagr_map[t][case] for t in TICKERS}}
        scenario_projections[case] = pd.DataFrame([
            {"YEAR": year, "Portfolio (VND)": base["TOTAL PORTFOLIO"] * (1+cagr["TOTAL PORTFOLIO"])**(year-2026),
             "VN-Index (VND)": base["VN-INDEX"] * (1+cagr["VN-INDEX"])**(year-2026),
             **{f"{t} Value (VND)": base[t] * (1+cagr[t])**(year-2026) for t in TICKERS}}
            for year in range(2026, 2032)
        ])

    return {
        "source_file": path.name, "monitoring_start_date": df_stop["DATE"].min(),
        "monitoring_end_date": df_stop["DATE"].max(), "monitoring_obs_count": len(df_stop),
        "weights": weights, "initial_capital_vnd": init_capital, "df_stop": df_stop,
        "df_exec": df_exec, "df_weekly": df_weekly, "df_calib": df_calib,
        "calib_by_ticker": calib_by_ticker, "stop_loss_thresholds": stop_loss_thresholds,
        "shares": shares, "residual_cash": residual_cash, "df_bench": df_bench,
        "benchmark_summary": benchmark_summary, "df_sheet1": df_sheet1,
        "df_lich_su_gia": pd.DataFrame(columns=["Ticker", "Date", "Close", "Adjusted_Close"]),
        "df_scen": df_scen, "cagr_map": cagr_map, "init_cap_map": init_cap_map,
        "portfolio_cagrs": portfolio_cagrs, "scenario_projections": scenario_projections,
    }


@st.cache_data(show_spinner=False)
def load_section04_data() -> Dict[str, Any]:
    """Unified Section 04 data bundle combining 4.4B ratios and LINH monitoring/scenarios."""
    ratios_bundle = load_44b_ratios_and_periods()
    mon_bundle = load_monitoring_and_scenarios()
    return {
        "ratios": ratios_bundle,
        "monitoring": mon_bundle,
    }


def _solve_long_only_min_var_numpy(
    mu_vec: np.ndarray, cov_mat_annual: np.ndarray, target_r: Optional[float] = None
) -> np.ndarray:
    """Exact pure-NumPy active-set KKT solver for long-only min-variance QP."""
    n = len(mu_vec)
    best_w: Optional[np.ndarray] = None
    best_var = np.inf

    for mask in range(1, 1 << n):
        idx = [i for i in range(n) if (mask >> i) & 1]
        k = len(idx)
        c_sub = cov_mat_annual[np.ix_(idx, idx)]
        mu_sub = mu_vec[idx]
        ones = np.ones(k, dtype=float)

        if target_r is None:
            kkt = np.zeros((k + 1, k + 1), dtype=float)
            kkt[:k, :k] = c_sub
            kkt[:k, k] = ones
            kkt[k, :k] = ones
            rhs = np.zeros(k + 1, dtype=float)
            rhs[k] = 1.0
            try:
                sol = np.linalg.solve(kkt, rhs)
            except np.linalg.LinAlgError:
                continue
            w_sub = sol[:k]
        else:
            if k == 1:
                if abs(float(mu_sub[0]) - target_r) > 1e-8:
                    continue
                w_sub = np.array([1.0], dtype=float)
            else:
                kkt = np.zeros((k + 2, k + 2), dtype=float)
                kkt[:k, :k] = c_sub
                kkt[:k, k] = ones
                kkt[:k, k + 1] = mu_sub
                kkt[k, :k] = ones
                kkt[k + 1, :k] = mu_sub
                rhs = np.zeros(k + 2, dtype=float)
                rhs[k] = 1.0
                rhs[k + 1] = target_r
                try:
                    sol = np.linalg.solve(kkt, rhs)
                except np.linalg.LinAlgError:
                    continue
                w_sub = sol[:k]

        if np.all(w_sub >= -1e-11):
            w_full = np.zeros(n, dtype=float)
            w_full[idx] = np.clip(w_sub, 0.0, 1.0)
            s = float(np.sum(w_full))
            if s <= 0.0:
                continue
            w_full /= s
            if (
                target_r is not None
                and abs(float(np.dot(w_full, mu_vec)) - target_r) > 1e-6
            ):
                continue
            var = float(w_full.T @ cov_mat_annual @ w_full)
            if var < best_var:
                best_var = var
                best_w = w_full

    if best_w is None:
        ref = target_r if target_r is not None else float(np.mean(mu_vec))
        i_best = int(np.argmin(np.abs(mu_vec - ref)))
        best_w = np.zeros(n, dtype=float)
        best_w[i_best] = 1.0
    return best_w


def _compute_analytical_efficient_frontier(
    mu_vec: np.ndarray, cov_mat_annual: np.ndarray, n_points: int = 140
) -> pd.DataFrame:
    """Compute exact long-only (w >= 0, sum(w) = 1) Markowitz Efficient Frontier."""
    w_gmvp = _solve_long_only_min_var_numpy(mu_vec, cov_mat_annual, target_r=None)
    gmvp_ret = float(np.dot(w_gmvp, mu_vec))
    gmvp_vol = float(np.sqrt(max(float(w_gmvp.T @ cov_mat_annual @ w_gmvp), 0.0)))

    max_ret_idx = int(np.argmax(mu_vec))
    max_ret = float(mu_vec[max_ret_idx])

    if max_ret <= gmvp_ret + 1e-9:
        return pd.DataFrame(
            [
                {
                    "Expected_Return": gmvp_ret,
                    "Volatility": gmvp_vol,
                    "w_DHG": float(w_gmvp[0]),
                    "w_BMP": float(w_gmvp[1]),
                    "w_GMD": float(w_gmvp[2]),
                }
            ]
        )

    target_returns = np.linspace(gmvp_ret, max_ret, n_points)
    ef_points: List[Dict[str, float]] = [
        {
            "Expected_Return": gmvp_ret,
            "Volatility": gmvp_vol,
            "w_DHG": float(w_gmvp[0]),
            "w_BMP": float(w_gmvp[1]),
            "w_GMD": float(w_gmvp[2]),
        }
    ]

    for target_r in target_returns[1:]:
        w_opt = _solve_long_only_min_var_numpy(
            mu_vec, cov_mat_annual, target_r=float(target_r)
        )
        opt_ret = float(np.dot(w_opt, mu_vec))
        opt_vol = float(np.sqrt(max(float(w_opt.T @ cov_mat_annual @ w_opt), 0.0)))
        if opt_vol >= ef_points[-1]["Volatility"] - 1e-7:
            ef_points.append(
                {
                    "Expected_Return": opt_ret,
                    "Volatility": opt_vol,
                    "w_DHG": float(w_opt[0]),
                    "w_BMP": float(w_opt[1]),
                    "w_GMD": float(w_opt[2]),
                }
            )

    return pd.DataFrame(ef_points).drop_duplicates().reset_index(drop=True)


def _parse_markowitz_price_history(ws: Any, unit_multiplier: float) -> pd.DataFrame:
    """Parse chronological historical daily prices (VND/share) from 'Efficient Frontier'."""
    records: List[Dict[str, Any]] = []
    for r in range(3, ws.max_row + 1):
        raw_g_date = ws.cell(r, 7).value
        raw_a_date = ws.cell(r, 1).value
        p_dhg = ws.cell(r, 2).value
        p_bmp = ws.cell(r, 3).value
        p_gmd = ws.cell(r, 4).value

        if p_dhg is None and p_bmp is None and p_gmd is None:
            continue

        dt_val = pd.NaT
        if raw_g_date is not None:
            dt_val = pd.to_datetime(raw_g_date, errors="coerce")
        if pd.isna(dt_val) and raw_a_date is not None:
            if isinstance(raw_a_date, str):
                dt_val = pd.to_datetime(raw_a_date.strip(), dayfirst=True, errors="coerce")
            else:
                dt_val = pd.to_datetime(raw_a_date, errors="coerce")

        if pd.isna(dt_val):
            continue

        dhg_num = pd.to_numeric(p_dhg, errors="coerce")
        bmp_num = pd.to_numeric(p_bmp, errors="coerce")
        gmd_num = pd.to_numeric(p_gmd, errors="coerce")

        records.append(
            {
                "Date": pd.Timestamp(dt_val).normalize(),
                "DHG": float(dhg_num) * unit_multiplier if pd.notna(dhg_num) else np.nan,
                "BMP": float(bmp_num) * unit_multiplier if pd.notna(bmp_num) else np.nan,
                "GMD": float(gmd_num) * unit_multiplier if pd.notna(gmd_num) else np.nan,
            }
        )

    if not records:
        return pd.DataFrame(columns=["Date", "DHG", "BMP", "GMD"])

    df_prices = pd.DataFrame(records)
    df_prices = (
        df_prices.sort_values("Date", ascending=True)
        .drop_duplicates(subset=["Date"], keep="first")
        .reset_index(drop=True)
    )
    return df_prices


@st.cache_data(show_spinner=False)
def load_markowitz_frontier() -> Dict[str, Any]:
    """Load Monte Carlo efficient frontier portfolios, annualized covariance, and prices."""
    path = _resolve_workbook(WORKBOOK_MARKOWITZ_CANDIDATES)
    wb = openpyxl.load_workbook(path, data_only=True, read_only=False)
    sheet_name = (
        "Efficient Frontier"
        if "Efficient Frontier" in wb.sheetnames
        else wb.sheetnames[0]
    )
    ws = wb[sheet_name]

    raw_unit = ws["B1"].value
    unit_multiplier = (
        float(raw_unit)
        if isinstance(raw_unit, (int, float)) and float(raw_unit) > 0
        else 1000.0
    )

    # Row 3: Annualized expected returns (M3:O3)
    mu_vec = np.array(
        [ws["M3"].value, ws["N3"].value, ws["O3"].value], dtype=float
    )

    # Rows 7-9: Daily covariance matrix (M7:O9), annualized via * TRADING_DAYS_PER_YEAR (252)
    cov_daily = np.array(
        [
            [ws["M7"].value, ws["N7"].value, ws["O7"].value],
            [ws["M8"].value, ws["N8"].value, ws["O8"].value],
            [ws["M9"].value, ws["N9"].value, ws["O9"].value],
        ],
        dtype=float,
    )
    cov_mat = cov_daily * float(TRADING_DAYS_PER_YEAR)

    raw_cap = ws["W3"].value
    raw_hor = ws["W4"].value
    raw_disc = ws["W5"].value
    initial_capital_bn = (
        float(raw_cap)
        if isinstance(raw_cap, (int, float))
        else (INITIAL_CAPITAL_VND / 1e9)
    )
    horizon_years = (
        int(round(float(raw_hor)))
        if isinstance(raw_hor, (int, float))
        else HORIZON_YEARS
    )
    discount_rate = (
        float(raw_disc)
        if isinstance(raw_disc, (int, float))
        else TARGET_ANNUAL_RETURN
    )

    sim_records: List[Dict[str, float]] = []
    for row in ws.iter_rows(
        min_row=15, max_row=ws.max_row, min_col=12, max_col=21, values_only=True
    ):
        port_id = row[0]
        w_dhg, w_bmp, w_gmd = row[4], row[5], row[6]
        if w_dhg is None or w_bmp is None or w_gmd is None:
            continue
        try:
            w_arr = np.array([float(w_dhg), float(w_bmp), float(w_gmd)], dtype=float)
        except (TypeError, ValueError):
            continue

        volatility = (
            float(row[7])
            if isinstance(row[7], (int, float))
            else float(np.sqrt(max(float(w_arr.T @ cov_mat @ w_arr), 0.0)))
        )
        exp_ret = (
            float(row[8])
            if isinstance(row[8], (int, float))
            else float(np.dot(w_arr, mu_vec))
        )
        variance = float(volatility ** 2)
        fv_bn = float(initial_capital_bn * ((1.0 + exp_ret) ** horizon_years))
        pv_bn = (
            float(row[9])
            if isinstance(row[9], (int, float))
            else float(fv_bn / ((1.0 + discount_rate) ** horizon_years))
        )

        sim_records.append(
            {
                "Portfolio_ID": (
                    float(port_id) if isinstance(port_id, (int, float)) else 0.0
                ),
                "w_DHG": float(w_arr[0]),
                "w_BMP": float(w_arr[1]),
                "w_GMD": float(w_arr[2]),
                "Expected_Return": exp_ret,
                "Variance": variance,
                "Volatility": volatility,
                "Present_Value_Bn": pv_bn,
                "Projected_Value_Yr5_Bn": fv_bn,
            }
        )

    df_prices = _parse_markowitz_price_history(ws, unit_multiplier=unit_multiplier)
    wb.close()

    df_sim = pd.DataFrame(sim_records)
    df_ef = _compute_analytical_efficient_frontier(mu_vec, cov_mat)

    w_gmvp = _solve_long_only_min_var_numpy(mu_vec, cov_mat, target_r=None)
    gmvp_weights = {t: float(w_gmvp[i]) for i, t in enumerate(TICKERS)}

    price_meta: Dict[str, Any] = {
        "source_file": path.name,
        "sheet_name": sheet_name,
        "price_type": "Unadjusted Closing Price (VND/share)",
        "unit_multiplier": unit_multiplier,
        "start_date": df_prices["Date"].min() if not df_prices.empty else pd.NaT,
        "end_date": df_prices["Date"].max() if not df_prices.empty else pd.NaT,
        "trading_days": int(len(df_prices)),
    }

    return {
        "source_file": path.name,
        "sheet_name": sheet_name,
        "mu_vec": mu_vec,
        "cov_daily": cov_daily,
        "cov_mat": cov_mat,
        "asset_returns": {t: float(mu_vec[i]) for i, t in enumerate(TICKERS)},
        "df_sim": df_sim,
        "df_ef": df_ef,
        "gmvp_weights": gmvp_weights,
        "df_prices": df_prices,
        "price_meta": price_meta,
        "orig_weights": dict(APPROVED_WEIGHTS),
        "initial_capital_bn": initial_capital_bn,
        "horizon_years": horizon_years,
        "discount_rate": discount_rate,
    }


def load_markowitz_historical_prices() -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """Return historical daily closing prices (VND/share) and metadata from Markowitz workbook."""
    bundle = load_markowitz_frontier()
    return bundle["df_prices"].copy(), dict(bundle["price_meta"])


def compute_portfolio_markowitz_pv(
    weights: Dict[str, float],
    mu_vec: np.ndarray,
    cov_mat: np.ndarray,
    initial_capital_bn: float = INITIAL_CAPITAL_VND / 1e9,
    horizon_years: int = HORIZON_YEARS,
    discount_rate: float = TARGET_ANNUAL_RETURN,
) -> Dict[str, float]:
    """Compute Markowitz annualized return, variance, volatility, Year-5 FV, and PV (VND bn)."""
    w = np.array([float(weights[t]) for t in TICKERS], dtype=float)
    exp_ret = float(np.dot(w, mu_vec))
    variance = float(w.T @ cov_mat @ w)
    volatility = float(np.sqrt(max(variance, 0.0)))

    projected_yr5_bn = float(initial_capital_bn * ((1.0 + exp_ret) ** horizon_years))
    present_value_bn = float(
        projected_yr5_bn / ((1.0 + discount_rate) ** horizon_years)
    )

    return {
        "Expected_Return": exp_ret,
        "Variance": variance,
        "Volatility": volatility,
        "Projected_Value_Yr5_Bn": projected_yr5_bn,
        "Present_Value_Bn": present_value_bn,
    }
