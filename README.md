<div align="center">

# 🧠 Asklytics AI

### AI Analytics & Data Intelligence Platform

**Upload any CSV or Excel file → Get instant data profiling, quality analysis, pattern detection & demand forecasting.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.3-61DAFB?style=flat-square&logo=react)](https://react.dev/)
[![Vite](https://img.shields.io/badge/Vite-6.1-646CFF?style=flat-square&logo=vite)](https://vitejs.dev/)
[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python)](https://python.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-1.6-F7931E?style=flat-square&logo=scikitlearn)](https://scikit-learn.org/)

</div>

---

## 📖 Overview

**Asklytics AI** is a full-stack, local-first analytics platform that transforms raw CSV/Excel data into actionable business intelligence — no SQL, no cloud subscriptions, no coding required.

Simply upload your data file and Asklytics AI will automatically:

- 🔍 **Profile & safely prepare** your data (nulls, encoding issues, parse failures, outliers, duplicates)
- 🎯 **Detect column roles** (dates, currencies, IDs, emails, demand metrics, etc.)
- 📊 **Identify patterns** across categorical distributions, numeric skew, outliers, correlations, and date fields
- 💬 **Ask Your Data** with validated, dataset-grounded filtering, grouping, ranking and aggregation
- 📈 **Forecast demand** using validated ML candidates and baseline comparisons when a valid monthly time series is detected
- 📥 **Export a clean CSV** with all quality issues resolved

---

## 🔧 Tech Stack

### Frontend

| Technology | Version | Purpose |
|---|---|---|
| **React** | 18.3.1 | UI component framework |
| **Vite** | 6.1.0 | Dev server & build bundler |
| **Axios** | 1.7.9 | HTTP client for API calls |
| **Vanilla CSS** | — | Custom styling & animations |

### Backend

| Technology | Version | Purpose |
|---|---|---|
| **FastAPI** | 0.115.6 | REST API framework |
| **pandas** | 2.2.3 | Data ingestion, cleaning & analysis |
| **NumPy** | 2.2.1 | Numerical computing |
| **scikit-learn** | 1.6.0 | ML forecasting (GBR, RandomForest) |
| **openpyxl** | 3.1.5 | Excel (.xlsx/.xlsm) file reading |
| **python-multipart** | 0.0.20 | File upload handling |

### Architecture

```
Asklytics AI
├── frontend/          ← React + Vite SPA (port 5173)
│   ├── src/
│   │   ├── main.jsx   ← App root, all pages & components
│   │   └── style.css  ← Global styles & design system
│   └── index.html
│
├── backend/           ← FastAPI Python API (port 8000)
│   └── app/
│       ├── main.py      ← API routes, data cleaning, forecasting
│       └── qa_engine.py ← Data quality analysis engine
│
└── sample_data/       ← Demo datasets for testing
```

---

## 🚀 Workflow

```
┌─────────────────────────────────────────────────────────────────┐
│                      ASKLYTICS AI PIPELINE                      │
└─────────────────────────────────────────────────────────────────┘

  1. UPLOAD        2. INGEST         3. CLEAN          4. PROFILE
  ─────────        ─────────         ─────────         ─────────
  User selects  →  pandas reads   →  Repair encoding →  Detect column
  CSV / Excel      CSV or Excel      Fix null values    roles & types
  via browser      file (≤75MB)      Remove dupes       (date, id,
  dashboard        Normalize         Handle outliers    currency, etc.)
                   headers           Coerce types

         │
         ▼

  5. ANALYZE       6. PATTERN        7. FORECAST       8. EXPORT
  ─────────        DETECT            ─────────         ─────────
  Quality report   ─────────         If demand +    →  Return JSON
  (missing vals,   Numeric stats     date column       results to
  outliers,        Category dist.    detected, run     frontend
  sensitive        Date seasonality  GBR / RF ML       + Clean CSV
  data, etc.)      Correlation       models for        download
                   analysis          demand forecast   available
```

### Step-by-Step Pipeline

1. **File Upload** — User selects a `.csv`, `.xlsx`, or `.xlsm` file from the React dashboard.
2. **Raw Dataset Understanding** — Before cleaning, the backend profiles the original upload: headers, observed data types, representative values, missingness, distinct values, value patterns and numeric relationships.
3. **AI Domain & Column Intelligence** — When Gemini or OpenAI is configured, the LLM explains the dataset domain, purpose and every field using the supplied evidence. Contact and personal sample values are redacted from external AI prompts.
4. **Evidence-Based Fallback** — If no LLM is configured or the provider is unavailable, a conservative fallback infers field types from headers and value patterns, marks ambiguous/Unnamed columns for review, and avoids claiming unsupported meanings.
5. **Data Cleaning** — The pipeline repairs common text-encoding issues, standardizes configured null markers, parses supported dates/numbers, flags unparseable values and removes exact duplicate rows. Missing values are preserved by default; an optional median/mode fill is available only when explicitly selected. IDs, dates and free text are never imputed.
6. **Column Role Inference** — The existing analytics role detection continues to run on the cleaned dataset.
5. **Quality Analysis** — The QA engine scores every column: completeness, uniqueness, format validity, sensitive data flags
6. **Pattern Detection** — Low-cardinality category distributions, numeric skew, IQR outliers, numeric correlations and monthly record trends are computed with evidence
7. **Forecasting & ML** — With at least 12 monthly observations, Gradient Boosting and Random Forest candidates are compared against last-value and seasonal-naive baselines using a chronological holdout. The lowest-error method is selected; the UI shows MAE, RMSE and whether a baseline was preferred.
8. **Results Delivery** — A structured JSON response with quality report, column profiles, 25-row preview, patterns, and forecast is returned to the frontend. Dedicated Analytics & Patterns and Forecasting & ML pages display the results.
9. **Clean Export** — Users can download a cleaned version of their dataset as a new CSV

---

## ⚙️ Setup & Installation

### Requirements

- **Python** 3.11+ recommended (3.12 may work; 3.13 is untested)
- **Node.js** 20 LTS or newer
- **npm** (bundled with Node.js)
- Internet access (first-time dependency install only)

---

### 🪟 Windows — Quick Start

```bat
:: Step 1: Install all dependencies
setup_windows.bat

:: Step 2: Launch backend + frontend
start_windows.bat
```

Then open **http://localhost:5173** in your browser.

---

### 🖥️ Manual Setup — Windows (Command Prompt)

**Terminal 1 — Backend:**

```bat
cd backend
py -3.11 -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend:**

```bat
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

---

### 🍎 Manual Setup — macOS / Linux

**Terminal 1 — Backend:**

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

**Terminal 2 — Frontend:**

```bash
cd frontend
npm install
npm run dev -- --host 127.0.0.1
```

---

## 🌐 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Health check & version info |
| `POST` | `/api/analyze` | Upload file → returns full analysis JSON |
| `POST` | `/api/download-clean` | Upload file → returns cleaned CSV |
| `GET` | `/docs` | Interactive OpenAPI (Swagger) docs |

**`POST /api/analyze` — multipart/form-data fields:**

| Field | Required | Description |
|---|---|---|
| `file` | ✅ Yes | CSV or Excel file (≤ 75 MB) |
| `dataset_name` | ❌ No | Optional custom label for the dataset |

**`POST /api/analyze` — Response shape:**

```json
{
  "summary":         { "rows": 0, "columns": 0, "... " },
  "quality_report":  { "column_scores": [ ... ] },
  "column_profiles": [ { "name": "...", "role": "...", "stats": { ... } } ],
  "patterns":        { "numeric": { ... }, "categorical": { ... }, "dates": { ... } },
  "forecast":        { "model": "...", "values": [ ... ], "mae": 0.0 },
  "preview":         [ { "col": "val", "...": "..." } ]
}
```

---

## 🧪 Running Tests

```bat
cd backend
python -m pip install pytest
python -m pytest -q
```

---

## 📦 Production Build

**1. Build the frontend:**

```bash
cd frontend
npm run build
# Outputs optimized static assets to: frontend/dist/
```

**2. Serve the API:**

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

---

## 📁 Project Structure

```
Asklytics/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py             # FastAPI routes, cleaning, forecasting
│   │   ├── domain_classifier.py # AI domain + field-level dataset intelligence
│   │   └── qa_engine.py        # Data quality and natural-language query engine
│   ├── tests/               # Pytest test suite
│   ├── requirements.txt     # Python dependencies
│   └── requirements-dev.txt # Dev-only dependencies
│
├── frontend/
│   ├── src/
│   │   ├── main.jsx         # Full React SPA (dashboard + analysis pages)
│   │   └── style.css        # Global stylesheet & design system
│   ├── index.html
│   └── package.json
│
├── sample_data/
│   ├── education_10k_problematic.csv  # Dataset with intentional quality issues
│   └── education_10k_reference.csv   # Clean reference dataset
│
├── setup_windows.bat        # One-click Windows dependency installer
├── start_windows.bat        # One-click Windows launcher
├── start.ps1                # PowerShell launcher
├── run.js                   # Node.js process manager
├── .env.example             # Environment variable template
└── pytest.ini               # Pytest configuration
```

---

## 📊 Analytics and data-quality behaviour

- CSV ingestion detects comma, semicolon, tab and pipe delimiters. Excel `.xlsx` and `.xlsm` files are read with openpyxl.
- Percentages show their denominator. Category charts use all non-empty records; multi-select option percentages use respondents and can sum above 100%.
- `Unknown` is preserved as an observed text label; blank cells and configured null markers are treated as missing.
- Multi-select source responses are preserved. Normalized option counts and order-insensitive combination counts are calculated separately.
- Ordinal/rating fields are separated from continuous numeric measures when the header and observed scale support that interpretation.
- Field interpretation confidence is a transparent heuristic evidence index, not a probability or guarantee.
- Numeric/date parse failures are reported rather than silently replaced. Missing values are not automatically imputed.
- Forecasting is withheld when the date history or target is insufficient. Row-count forecasts, when offered, are explicitly labelled as record-volume proxies.

## ⚠️ Limitations & Important Notes

> **Forecasting** is a statistical/ML baseline — not a guarantee of future demand. Validate outputs with domain knowledge before making business decisions.

> **AI dataset explanations** — Set `GEMINI_API_KEY` in the project-root `.env` or `backend/.env` to enable contextual Gemini explanations. `OPENAI_API_KEY` is optional. With provider mode `auto`, the backend uses a configured provider and falls back to evidence-based local inference if the API is unavailable. Free-tier limits and model availability depend on the provider.

> **Interpretation confidence** — Confidence is an estimate of how strongly the available header and value evidence supports a field meaning; it is not a statistical probability or a guarantee. Ambiguous fields remain explicitly marked for review.

> **Not production-ready out of the box** — There is no authentication, RBAC, database persistence, or tenant isolation. Do not expose publicly without adding security controls, HTTPS, and proper deployment configuration.

> **File size cap** — Maximum upload is **75 MB**. Split or sample larger files before uploading.

---

## 🛠️ Troubleshooting

| Problem | Solution |
|---|---|
| **Network Error / cannot connect** | Confirm backend is running: visit `http://127.0.0.1:8000/api/health` |
| **`npm` not recognized** | Install Node.js LTS, reopen terminal, run `node -v` to verify |
| **`python` / `py` not recognized** | Install Python 3.11, enable "Add to PATH", reopen terminal |
| **Port already in use** | Stop the old process or change port in both `uvicorn` command and `API` constant in `main.jsx` |
| **Excel read error** | Save as `.xlsx`, ensure file is not password-protected |
| **Slow / OOM on large files** | Use a smaller CSV sample; 75 MB is the hard cap |
| **Windows blocked script** | Open Command Prompt in the project folder and run the `.bat` file directly from there |

---

## 📄 License

This project is provided for local development and educational use. See repository for license details.

---

<div align="center">
Built with ❤️ using <strong>React</strong> · <strong>FastAPI</strong> · <strong>pandas</strong> · <strong>scikit-learn</strong>
</div>
