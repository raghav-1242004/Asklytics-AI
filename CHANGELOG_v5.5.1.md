# Asklytics AI v5.5.1

## Focused reliability fixes
- Improved identifier detection for numeric serial and medical record identifiers such as `SNO`, `MRD No.`, `MRN`, `UHID`, serial numbers and patient/admission numbers.
- High-cardinality numeric identifier-like fields are excluded from default measure selection unless their names indicate a genuine measurement.
- Natural-language total-record questions now return an actual row count instead of selecting an arbitrary numeric column and grouping it.
- Summary aggregations no longer silently fall back to identifier columns as numeric measures.
- Added outcome and age semantic aliases to deterministic question parsing.
- Forecast UI now labels percentage movement as a **Projected change (scenario)**.
- Forecasts from a model that does not beat the last-value baseline receive an explicit low-confidence scenario warning.
- Added a forecast estimate disclaimer and practical future-monitoring recommendations.
- Startup runner now falls back to system Python if the virtual environment is missing and prints actionable setup errors instead of crashing with an unhandled ENOENT.

## Preserved
- Existing pages, navigation, project structure, and visual identity.
- Existing API-based and offline heuristic question-answering paths.
- Existing forecasting algorithms and data cleaning flow.

## Verification
- Backend automated tests: 44 passed.
- Frontend production build was not run because frontend dependencies are not installed in this environment; run `npm install` inside `frontend` before `npm run build`.
