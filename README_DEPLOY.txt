# Group 6 Dashboard – STEP 4 FINAL integration

## Files
- `app.py`: existing Streamlit entry point (preserved).
- `data_loader.py`: Section 04 now reads all monitoring, benchmark, ratios, and scenario data from one workbook.
- `portfolio_config.py`: existing portfolio configuration (preserved).
- `ui_components.py`: existing shared UI components (preserved).
- `pages/page_04_portfolio_monitoring.py`: existing Section 04 layout retained; adds the 2026–2031 scenario selector and projections.
- `data/STEP 4 FINAL.xlsx`: consolidated workbook, renamed from the uploaded `STEP 4 FINAL(2).xlsx`.

## Deploy
Copy these files/folders into the root of the GitHub repository, replacing the corresponding files:
- `app.py`
- `data_loader.py`
- `portfolio_config.py`
- `ui_components.py`
- `pages/page_04_portfolio_monitoring.py`
- `data/STEP 4 FINAL.xlsx`

Do not delete other source workbooks used by Sections 01–03. The old Step 4-only workbooks are no longer required by the Section 04 loader.

## Validation performed
- Python syntax compilation passed for all updated Python modules.
- Data loader executed against the new workbook.
- 29 monitoring observations loaded (26/10/2026–04/12/2026).
- Actual-holdings valuation reconciles to VND 4,763,429,000; P&L -VND 236,571,000; return -4.73142%.
- Benchmark-relative series retains the workbook's -4.66362% portfolio return and -6.23742% VN-Index return. These are intentionally distinct from the actual-shares valuation return.
- Risk ratios are read from the cached final workbook outputs in 4.4B.
- Scenario projections are available for Worst Case, Base Case, and Best Case through 2031.

Note: Full Streamlit browser rendering could not be run in this environment because Streamlit is not installed here. Syntax, imports, and workbook data-loader execution were checked.
