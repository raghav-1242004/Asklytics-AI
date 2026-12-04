# Asklytics AI — Consolidated Accuracy & Visualization Repair

## Scope
The project was reviewed against the user's Online Food Delivery Preferences workbook (946 rows × 12 columns), the bundled 10,000-row Education problematic/reference datasets, and the Campus Events dataset. The existing FastAPI + React/Vite architecture was retained.

## Repairs
### Data quality and cleaning
- Missing cells, rows containing missing values, and fully empty columns are now separate metrics.
- Missing values are preserved by default; the cleaner no longer invents `Unknown` or median-filled values for blanks.
- The literal text label `Unknown` remains an observed category rather than being automatically converted to null.
- Unparseable non-empty numeric/date values are reported as parse issues rather than silently disappearing.
- Quality-score dimensions and formula are returned in the API payload and shown in the UI. Accuracy/representativeness are explicitly not claimed without reference data.

### Field intelligence
- Added evidence-based multi-select recognition for fields with suitable headers and repeated comma-separated selections.
- Added ordinal/Likert interpretation for satisfaction-style numeric scales.
- Empty columns receive an insufficient-evidence explanation and are not assigned fabricated meanings.
- Deterministic evidence for empty, multi-select and ordinal fields takes precedence over unsupported LLM classifications.
- Removed internal repeated-narrative debug text from user-facing explanations.
- Interpretation confidence is now a transparent evidence index using semantic prior, observed coverage, header evidence and sample availability; it is explicitly not a statistical probability. Empty fields receive 0 and very small samples are capped.
- Tightened date-field inference to avoid classifying fields such as `admission_source` as dates just because they contain the substring `admission`.
- Preserved literal `Unknown` category values.

### Deep analysis and patterns
- Correctly reports missing cells, missing rows and fully empty columns.
- Separates numeric measures from ordinal ratings.
- Provides ordinal rating distributions and avoids flagging bounded satisfaction ratings as continuous statistical outliers.
- Multi-select fields now report raw response combinations, order-insensitive normalized combinations and individual option frequencies.
- All chart percentages include explicit denominators; raw response combination percentages are calculated against all non-empty records.
- Date columns are treated as temporal data, with daily concentration signals and monthly trends only when sufficient dates exist.
- Correlation output explains when fewer than two suitable numeric measures are available.
- Business-rule status distinguishes no applicable rules from checks that ran with no violations.

### Ask Your Data (AI)
- Count-by-category questions work even when a dataset has no numeric columns.
- Aggregations no longer coerce text or missing numeric values to zero or silently replace legitimate zero totals with record counts.
- Numeric summaries/rankings require an observed numeric measure and return clear validation errors when none exists.
- Query-plan fields, operations, aggregations and filter operators are validated before execution.
- Sensitive sample fields and result columns are redacted before optional third-party LLM prompts.
- Added semantic aliases so plain-English questions such as “How many records by age group?” map to long survey-style column names such as `what_is_your_age_group`.
- Generic explanations no longer assume a campus/education use case.

### Data ingestion
- CSV delimiter sniffing supports comma, semicolon, tab and pipe-separated files in addition to encoding fallback.
- Existing Excel workbook support remains based on openpyxl.

### Forecasting
- Forecast unavailability includes the actual number of monthly observations and the required minimum.
- The app continues to distinguish explicit numeric targets from record-count proxies; record counts are not described as revenue or unit demand.

### Visualizations
- Added dynamic chart presentation for bar, donut, line, scatter, histogram and box-plot views.
- Deep Analysis and Analytics & Patterns use responsive chart cards, clear denominators, axis/legend labels and explanatory takeaways.
- Chart type is selected according to data semantics and sample size; unsupported charts are not fabricated.

## Validation
- Backend automated test suite: **38 passed**.
- Python backend modules compile successfully.
- Frontend JSX parsed successfully with the installed TypeScript JSX parser.
- FastAPI TestClient smoke test: `/api/health` and `/api/analyze` returned HTTP 200 for the uploaded Food Delivery workbook.
- Smoke tests succeeded on:
  - Online Food Delivery Preferences Excel: 946 × 12; 2,838 missing cells; 3 fully empty columns; 2 multi-select fields; 1 ordinal rating; 3 dates with 99.37% on 2026-10-02; forecasting correctly unavailable with 2 monthly observations.
  - Education problematic dataset: 10,000 × 21.
  - Education reference dataset: 10,000 × 21.
  - Campus Events dataset: 150 × 7.
- A full Vite production build could not be run in this environment because `npm ci` stalled while reaching the package registry. Run `npm ci` and `npm run build` on a connected Windows machine after extraction. Live OpenAI/Gemini calls were not tested because no API key was supplied.

## Windows setup
1. Extract the ZIP.
2. Run `setup_windows.bat` once (requires Python and Node.js/npm).
3. Run `start_windows.bat`.
4. Open `http://localhost:5173`.
5. API docs: `http://127.0.0.1:8000/docs`.
