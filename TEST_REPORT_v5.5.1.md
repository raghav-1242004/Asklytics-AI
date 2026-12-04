# Test Report – Asklytics AI v5.5.1

- Backend pytest suite: **44 passed**.
- Added regression coverage for numeric `SNO` and `MRD No.` identifier recognition.
- Added regression coverage for total-record natural-language questions.
- Added regression coverage ensuring average-age-by-outcome selects Age and Outcome rather than identifiers.
- Existing data-quality, cleaning, profiling, download, and forecasting regression tests remain passing.
- Frontend build not executed: `frontend/node_modules` is absent and npm registry access is not available in this environment.
- External Gemini/OpenAI API calls are not verified; set the relevant API key in `.env` to enable provider-backed explanations. Deterministic analytics continue to work without an LLM API.
