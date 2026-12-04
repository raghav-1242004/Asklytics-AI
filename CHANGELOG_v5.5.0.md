# Asklytics AI v5.5.0 — Fixes

## Data cleaning and field intelligence
- Preserve record identifiers such as `SNO` and `MRD No.` as text IDs instead of numeric measures.
- Detect 0/1 indicator fields as binary categories, not continuous measures.
- Recognize additional null markers such as `EMPTY`, `/`, and `\\`.
- Improve numeric inference when a column contains many missing values.
- Parse mixed day-first/month-first dates using a matching `month year` column as a contextual anchor.
- For discharge/end dates, use admission date and length of stay to choose a consistent valid date interpretation.
- Flag unparseable values instead of inventing replacement values.
- Add cross-column admission/discharge date checks.
- Keep missing values unchanged by default. Add explicit optional median/mode imputation for export; IDs, dates, free text, and names are never imputed.

## Analytics and charts
- Aggregate long date histories to monthly points for a readable chart when there are more than 90 unique dates.
- Limit line-chart axis labels to a small set of readable ticks while keeping every point hoverable.
- Add hover details to chart marks, bars, and donut legend items.
- Replace overlapping box-plot labels with a separate five-number summary strip.
- Add a line chart and tabular values for the forecast output.

## Forecasting
- Never silently turn missing calendar months into zero observations.
- Stop forecasting when the monthly history has calendar gaps and explain which months are missing.
- Use 12 monthly lags only when at least 36 months exist; use a shorter lag for smaller histories to preserve a useful chronological validation sample.
- Clearly label row-count forecasting as an admission/record-count proxy, not clinical outcomes, revenue, or unit demand.
- Show validation sample size and a limited-reliability note.

## Runtime and packaging
- Improve `run.js` diagnostics when the backend virtual environment or frontend dependencies are missing.
- Bump app version to 5.5.0.
