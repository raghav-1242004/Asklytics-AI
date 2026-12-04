# Asklytics AI v5.5.0 — Verification Report

## Automated tests
- Backend pytest suite: **41 passed**.
- Python source compilation: passed.
- React JSX/JavaScript syntax transpilation check: passed.
- FastAPI health endpoint: HTTP 200, version 5.5.0.
- FastAPI upload/analysis of the supplied HDHI Admission data CSV: HTTP 200.
- Clean CSV endpoint with default preserve mode: HTTP 200.
- Clean CSV endpoint with explicit median/mode imputation: HTTP 200.

## Supplied HDHI Admission dataset checks
The supplied source file was used for local testing only and is **not included** in this ZIP because it contains patient identifiers and medical information.

- Shape: 15,757 rows × 56 columns.
- `SNO` and `MRD No.` are classified as IDs.
- `D.O.A` and `D.O.D` are classified as date fields.
- `BNP` is classified as numeric after treating `EMPTY` as missing.
- 0/1 indicator fields such as `SMOKING` and `CHEST INFECTION` are classified as binary.
- Admission dates are reconciled against the `month year` field. The resulting monthly admission counts match that source month field exactly across 24 months and all 15,757 records.
- Four non-empty discharge-date values could not be safely reconciled and are flagged as parse issues; no replacement dates were invented.
- Forecast uses 24 monthly admission counts. The selected method is Last Value Baseline; holdout size is 4 months, MAE 75, RMSE 77.708. The forecast is a record-count proxy only and has limited validation reliability. It is not a clinical outcome or patient-risk prediction.

## Build limitation
A full Vite production build was **not** completed in this environment because npm package tarballs were not cached and the npm registry was unavailable in offline mode. The Windows setup script installs frontend dependencies when internet access is available. JSX syntax was independently checked successfully.
