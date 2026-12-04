"""
AI Domain Classification and Dataset Explanation Engine for Asklytics AI.
Supports OpenAI API, Google Gemini API, and a robust offline heuristic fallback.
Designed specifically for non-technical users to understand any dataset, its domain,
confidence score, purpose, practical applications, and plain-English column dictionary.
"""

import os
import json
import re
import urllib.request
import urllib.error
import pandas as pd
import numpy as np
from typing import Dict, Any, List, Optional, Tuple
from collections import Counter

# Configuration state (can be updated at runtime via API)
AI_CONFIG = {
    "provider": "auto",  # 'auto', 'openai', 'gemini', 'heuristic'
    "openai_api_key": "",
    "openai_model": "gpt-4o-mini",
    "gemini_api_key": "",
    "gemini_model": "models/gemini-2.0-flash",
}


def _load_env_keys():
    """Load API keys from environment or .env files."""
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    env_paths = [
        os.path.join(root_dir, ".env"),
        os.path.join(root_dir, "backend", ".env"),
        os.path.join(root_dir, ".streamlit", "secrets.toml"),
        ".env"
    ]
    openai_key = os.environ.get("OPENAI_API_KEY", "")
    gemini_key = os.environ.get("GEMINI_API_KEY", "")

    for p in env_paths:
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not openai_key and (line.startswith("OPENAI_API_KEY=") or line.startswith("OPENAI_API_KEY =")):
                            val = line.split("=", 1)[1].strip().strip('"').strip("'")
                            if val and not val.startswith("your_"):
                                openai_key = val
                        if not gemini_key and (line.startswith("GEMINI_API_KEY=") or line.startswith("GEMINI_API_KEY =")):
                            val = line.split("=", 1)[1].strip().strip('"').strip("'")
                            if val and not val.startswith("your_"):
                                gemini_key = val
            except Exception:
                pass

    if openai_key and not AI_CONFIG["openai_api_key"]:
        AI_CONFIG["openai_api_key"] = openai_key
    if gemini_key and not AI_CONFIG["gemini_api_key"]:
        AI_CONFIG["gemini_api_key"] = gemini_key


_load_env_keys()


def is_valid_gemini_key(key: str) -> bool:
    if not key or len(key) < 20:
        return False
    # Valid Google AI Studio keys typically start with AIzaSy...
    # Token prefixes like AQ. are internal Google session cookies/tokens, not valid API keys
    if key.startswith("AQ."):
        return False
    return True

def is_valid_openai_key(key: str) -> bool:
    if not key or len(key) < 20:
        return False
    return key.startswith("sk-") or len(key) >= 30

def get_ai_config() -> Dict[str, Any]:
    """Return the current public AI configuration state (with masked keys)."""
    openai_key = AI_CONFIG["openai_api_key"]
    gemini_key = AI_CONFIG["gemini_api_key"]
    
    return {
        "provider": AI_CONFIG["provider"],
        "has_openai_key": is_valid_openai_key(openai_key),
        "has_gemini_key": is_valid_gemini_key(gemini_key),
        "openai_key_preview": f"{openai_key[:4]}...{openai_key[-4:]}" if len(openai_key) > 8 else ("Set" if openai_key else ""),
        "gemini_key_preview": f"{gemini_key[:4]}...{gemini_key[-4:]}" if len(gemini_key) > 8 else ("Set" if gemini_key else ""),
        "openai_model": AI_CONFIG["openai_model"],
        "gemini_model": AI_CONFIG["gemini_model"],
        "active_provider": get_active_provider()
    }


def update_ai_config(provider: Optional[str] = None,
                     openai_key: Optional[str] = None,
                     openai_model: Optional[str] = None,
                     gemini_key: Optional[str] = None,
                     gemini_model: Optional[str] = None) -> Dict[str, Any]:
    """Update runtime AI configuration."""
    if provider is not None and provider in {"auto", "openai", "gemini", "heuristic"}:
        AI_CONFIG["provider"] = provider
    if openai_key is not None:
        AI_CONFIG["openai_api_key"] = openai_key.strip()
    if openai_model is not None and openai_model.strip():
        AI_CONFIG["openai_model"] = openai_model.strip()
    if gemini_key is not None:
        AI_CONFIG["gemini_api_key"] = gemini_key.strip()
    if gemini_model is not None and gemini_model.strip():
        AI_CONFIG["gemini_model"] = gemini_model.strip()
    return get_ai_config()


def get_active_provider() -> str:
    """Determine which provider is effectively active."""
    mode = AI_CONFIG["provider"]
    has_openai = is_valid_openai_key(AI_CONFIG["openai_api_key"])
    has_gemini = is_valid_gemini_key(AI_CONFIG["gemini_api_key"])

    if mode == "heuristic":
        return "heuristic"
    if mode == "openai" and has_openai:
        return "openai"
    if mode == "gemini" and has_gemini:
        return "gemini"
    # Auto mode: prioritize OpenAI if key available, else Gemini if key available, else heuristic
    if has_openai:
        return "openai"
    if has_gemini:
        return "gemini"
    return "heuristic"


def call_openai_api(prompt: str, system_prompt: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
    """Call OpenAI Chat Completions API with JSON mode."""
    api_key = AI_CONFIG["openai_api_key"]
    if not api_key:
        return None

    model = AI_CONFIG["openai_model"] or "gpt-4o-mini"
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": prompt}
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.2
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)
    except Exception as exc:
        print(f"OpenAI API call failed: {exc}")
        return None


def call_gemini_api(prompt: str, system_prompt: str, timeout: int = 10) -> Optional[Dict[str, Any]]:
    """Call Google Gemini API and parse JSON response."""
    api_key = AI_CONFIG["gemini_api_key"]
    if not api_key:
        return None

    model = AI_CONFIG["gemini_model"] or "models/gemini-2.0-flash"
    # Ensure model has correct prefix
    if not model.startswith("models/"):
        model = f"models/{model}"

    url = f"https://generativelanguage.googleapis.com/v1beta/{model}:generateContent?key={api_key}"
    full_prompt = f"{system_prompt}\n\nIMPORTANT: Respond ONLY with a valid JSON object matching the requested schema.\n\n{prompt}"
    
    payload = {
        "contents": [{"parts": [{"text": full_prompt}]}],
        "generationConfig": {
            "temperature": 0.2,
            "responseMimeType": "application/json"
        }
    }

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"}
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            # Clean possible markdown fencing
            text = re.sub(r"^```(?:json)?\s*", "", text.strip())
            text = re.sub(r"\s*```$", "", text.strip())
            return json.loads(text)
    except Exception as exc:
        print(f"Gemini API call failed: {exc}")
        return None


def summarize_dataframe_for_ai(df: pd.DataFrame, filename: str = "", max_cols: Optional[int] = None) -> Dict[str, Any]:
    """
    Extract a rich, compact, and privacy-safe structural summary of the dataset
    to provide to the AI model or heuristic engine.
    """
    total_rows = len(df)
    total_cols = len(df.columns)
    cols_to_analyze = list(df.columns) if max_cols is None else list(df.columns)[:max_cols]

    column_summaries = []
    for c in cols_to_analyze:
        s = df[c]
        non_null_count = int(s.notna().sum())
        missing_count = int(s.isna().sum())
        missing_pct = round(float(missing_count / max(total_rows, 1) * 100), 1)
        unique_count = int(s.nunique(dropna=True))

        # Sample values (up to 5 distinct non-null values, truncated for safety)
        sample_vals = []
        for v in s.dropna().astype(str).unique()[:5]:
            v_clean = str(v).strip()
            if len(v_clean) > 80:
                v_clean = v_clean[:77] + "..."
            sample_vals.append(v_clean)

        # Detect raw simplified type
        numeric_candidate = pd.to_numeric(s, errors="coerce") if non_null_count else pd.Series(dtype=float)
        numeric_text_ratio = float(numeric_candidate.notna().sum() / max(non_null_count, 1))
        if pd.api.types.is_numeric_dtype(s) or (non_null_count and numeric_text_ratio >= 0.90):
            raw_type = "numeric"
            numeric_values = numeric_candidate.dropna()
            stats = {
                "min": round(float(numeric_values.min()), 2) if len(numeric_values) else None,
                "max": round(float(numeric_values.max()), 2) if len(numeric_values) else None,
                "mean": round(float(numeric_values.mean()), 2) if len(numeric_values) else None,
            }
        elif pd.api.types.is_datetime64_any_dtype(s):
            raw_type = "datetime"
            stats = None
        else:
            raw_type = "text/category"
            stats = None

        # Value-shape signals help distinguish fields whose headers are poor or missing.
        non_null = s.dropna()
        text_samples = [str(v).strip() for v in non_null.astype(str).head(100)]
        value_signals = {
            "looks_like_email": bool(text_samples) and sum(bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v)) for v in text_samples) / len(text_samples) >= 0.7,
            "looks_like_phone": (not pd.api.types.is_numeric_dtype(s)) and bool(text_samples) and sum(bool(re.fullmatch(r"[+()\d .-]{7,}", v)) for v in text_samples) / len(text_samples) >= 0.7,
            "looks_like_date": bool(text_samples) and sum(bool(re.search(r"\b(?:19|20)\d{2}[-/]\d{1,2}[-/]\d{1,2}\b", v)) for v in text_samples) / len(text_samples) >= 0.5,
            "looks_like_url": bool(text_samples) and sum(v.startswith(("http://", "https://", "www.")) for v in text_samples) / len(text_samples) >= 0.7,
        }
        text_values = s.dropna().astype(str).head(1000)
        comma_ratio = float(text_values.str.contains(r"\s*,\s*", regex=True).mean()) if len(text_values) else 0.0
        name_low = str(c).lower()
        multi_select_signal = bool(len(text_values) and comma_ratio >= 0.10 and any(k in name_low for k in ("food_type", "type_of_food", "restaurant_factor", "factor", "interest", "skill", "preference", "option", "tag", "service", "amenit", "specializ", "cuisine", "category")))
        value_counts = s.dropna().astype(str).value_counts().head(5).to_dict() if raw_type != "numeric" else {}
        column_summaries.append({
            "name": str(c),
            "raw_type": raw_type,
            "pandas_dtype": str(s.dtype),
            "unique_count": unique_count,
            "missing_count": missing_count,
            "missing_pct": missing_pct,
            "non_null_count": non_null_count,
            "sample_values": sample_vals,
            "numeric_stats": stats,
            "top_values": value_counts,
            "multi_select_signal": multi_select_signal,
            "value_signals": value_signals,
        })

    # Numeric relationships are descriptive evidence only, not proof of causation.
    numeric_df = df.select_dtypes(include=[np.number])
    correlations = []
    if numeric_df.shape[1] >= 2:
        corr = numeric_df.corr(numeric_only=True)
        for i, left in enumerate(corr.columns):
            for right in corr.columns[i + 1:]:
                value = corr.loc[left, right]
                if pd.notna(value) and abs(float(value)) >= 0.5:
                    correlations.append({"column_a": str(left), "column_b": str(right), "correlation": round(float(value), 3)})
        correlations = sorted(correlations, key=lambda x: abs(x["correlation"]), reverse=True)[:20]

    return {
        "filename": filename or "dataset.csv",
        "total_rows": total_rows,
        "total_columns": total_cols,
        "analyzed_columns": len(column_summaries),
        "duplicate_row_count": int(df.duplicated().sum()),
        "numeric_relationships": correlations,
        "columns": column_summaries
    }


# ==============================================================================
# DETERMINISTIC HEURISTIC ENGINE (OFFLINE & FALLBACK)
# ==============================================================================

def _tokenize_text(text: str) -> List[str]:
    """Split identifier by camelCase, underscores, dashes, spaces, and punctuation."""
    s = re.sub(r'([a-z])([A-Z])', r'\1_\2', str(text))
    tokens = re.split(r'[^a-zA-Z0-9]+', s.lower())
    return [t for t in tokens if len(t) >= 2]


DOMAIN_KNOWLEDGE_BASE = {
    "Sales & Retail": {
        "icon": "🛒",
        "description": "Sales Transactions, E-Commerce, Retail Store Operations & Commercial Catalog",
        "keywords": [
            "product", "products", "item", "items", "price", "prices", "cost", "costs",
            "quantity", "qty", "sale", "sales", "order", "orders", "cart", "discount",
            "discounts", "sku", "bill", "billing", "revenue", "total", "subtotal", "mrp",
            "store", "stores", "merchant", "customer", "customers", "pos", "purchase",
            "purchases", "buy", "buyer", "buyers", "checkout", "shipping", "unit_price",
            "units_sold", "gross", "net", "margin", "margins", "catalog", "inventory",
            "stock", "vendor", "vendors", "deal", "deals", "merchandise", "retail",
            "wholesale", "invoice", "receipt", "seller", "order_id", "product_name"
        ],
        "sub_domains": ["E-Commerce Transactions & Catalog", "Retail Point-of-Sale (POS)", "Product Pricing & Profit Margins", "Commercial Sales Orders"],
        "purposes": [
            "Track commercial sales, product pricing, and inventory movement.",
            "Analyze order volumes, unit revenues, and customer purchase patterns.",
            "Optimize pricing tiers and discount structures to maximize margins."
        ],
        "applications": [
            "Identify top-performing products and revenue-driving catalog items.",
            "Monitor product pricing sensitivity and discount margin impacts.",
            "Forecast upcoming sales demand and inventory restock requirements.",
            "Segment high-value customers based on purchase order sizes."
        ]
    },
    "Education": {
        "icon": "🎓",
        "description": "Schools, Universities, Student Performance & Academic Operations",
        "keywords": [
            "student", "students", "roll", "roll_no", "roll_number", "registration_no",
            "marks", "score", "scores", "grade", "grades", "exam", "exams", "examination",
            "gpa", "cgpa", "result", "results", "subject", "subjects", "course", "courses",
            "semester", "semesters", "class", "classes", "school", "schools", "college",
            "colleges", "university", "universities", "attendance", "syllabus", "assignment",
            "assignments", "teacher", "teachers", "faculty", "professor", "professors",
            "degree", "tuition", "scholarship", "lecture", "curriculum", "campus", "academic",
            "test_score", "passing_marks", "credits", "learner", "pupil", "educator"
        ],
        "sub_domains": ["Student Academic Performance & Grades", "Higher Education Administration", "Course & Curriculum Management", "Student Attendance & Engagement"],
        "purposes": [
            "Track student learning progression, grades, and attendance metrics.",
            "Analyze academic department performance and course completion rates.",
            "Support academic advisors in identifying students who need assistance."
        ],
        "applications": [
            "Identify students with declining marks before final examinations.",
            "Compare subject performance and passing rates across semesters.",
            "Analyze attendance correlation with overall academic outcomes.",
            "Optimize classroom scheduling and course credit allocations."
        ]
    },
    "Healthcare": {
        "icon": "🏥",
        "description": "Healthcare, Clinical Medicine, Patient Care & Medical Diagnostics",
        "keywords": [
            "patient", "patients", "doctor", "doctors", "physician", "nurse", "nurses",
            "hospital", "hospitals", "clinic", "clinics", "diagnosis", "diagnoses",
            "disease", "diseases", "treatment", "treatments", "symptom", "symptoms",
            "medicine", "medicines", "drug", "drugs", "dosage", "blood", "bp", "vitals",
            "pulse", "glucose", "sugar", "heart", "heart_rate", "admit", "admission",
            "discharge", "ward", "icu", "health", "lab", "lab_test", "systolic", "diastolic",
            "medical", "triage", "prescription", "pathology", "radiology", "surgery",
            "bmi", "cholesterol", "vaccine", "clinical", "patient_id", "admission_date"
        ],
        "sub_domains": ["Clinical Patient Care & Vitals", "Hospital Ward Admissions", "Medical Diagnostic Pathology", "Pharmaceutical Treatment Tracking"],
        "purposes": [
            "Track patient health vitals and clinical outcomes over time.",
            "Assist medical teams in identifying abnormal diagnostic indicators.",
            "Optimize hospital resource allocation and patient admission management."
        ],
        "applications": [
            "Monitor vital sign anomalies and flag patients at risk of deterioration.",
            "Analyze patient recovery rates across diagnosis categories.",
            "Track medication dosage adherence and treatment outcomes.",
            "Manage hospital bed occupancy and clinical department capacity."
        ]
    },
    "Finance": {
        "icon": "💰",
        "description": "Banking, Loans, Financial Markets, Accounting & Investments",
        "keywords": [
            "loan", "loans", "bank", "banking", "borrower", "credit", "credit_score", "fico",
            "interest", "interest_rate", "apr", "principal", "balance", "balances", "debt",
            "collateral", "mortgage", "account", "account_number", "transaction", "transactions",
            "deposit", "deposits", "withdrawal", "withdrawals", "investment", "investments",
            "portfolio", "stock", "stocks", "ticker", "dividend", "yield", "revenue", "equity",
            "liability", "liabilities", "asset", "assets", "expenditure", "profit", "loss",
            "tax", "taxes", "fraud", "risk_score", "default_rate", "capital", "cash_flow",
            "payment", "payments", "fee", "fees", "audit", "budget", "ledger", "accounting"
        ],
        "sub_domains": ["Consumer & Commercial Lending", "Investment Portfolio Analysis", "Fraud Detection & Risk Management", "Corporate Accounting & Cash Flow"],
        "purposes": [
            "Manage loan portfolio risk and evaluate borrower creditworthiness.",
            "Track financial transaction flows and monitor capital balances.",
            "Identify anomalous financial activity and evaluate default probabilities."
        ],
        "applications": [
            "Assess credit risk and determine interest rate pricing tiers.",
            "Forecast portfolio default rates and loan repayment timelines.",
            "Detect fraudulent transaction spikes and unusual withdrawals.",
            "Track quarterly cash flow, interest income, and capital margins."
        ]
    },
    "Human Resources (HR)": {
        "icon": "💼",
        "description": "Workforce Analytics, Employee Performance, Talent & Payroll",
        "keywords": [
            "employee", "employees", "emp", "emp_id", "staff", "worker", "workers",
            "salary", "salaries", "wage", "wages", "payroll", "hire", "hiring", "joining",
            "designation", "role", "roles", "department", "dept", "manager", "managers",
            "tenure", "experience", "leave", "attendance", "appraisal", "performance",
            "bonus", "overtime", "resignation", "job", "job_title", "turnover", "attrition",
            "headcount", "promotion", "promotions", "recruitment", "interview", "workforce",
            "compensation", "hourly_rate", "years_at_company", "supervisor"
        ],
        "sub_domains": ["Employee Retention & Attrition", "Compensation & Payroll Planning", "Performance Management", "Talent Acquisition & Headcount"],
        "purposes": [
            "Track workforce demographics, retention rates, and job satisfaction.",
            "Analyze the drivers behind employee turnover and tenure.",
            "Ensure equitable compensation and plan departmental staffing requirements."
        ],
        "applications": [
            "Predict employee flight risk based on overtime and tenure patterns.",
            "Benchmark salary bands across job titles and departments.",
            "Identify high-performing team members eligible for leadership promotions.",
            "Monitor company-wide leave utilization and workforce productivity."
        ]
    },
    "Demographics & Population": {
        "icon": "👥",
        "description": "Demographic Surveys, Population Census, Civil Registry & User Profiles",
        "keywords": [
            "name", "names", "age", "ages", "gender", "sex", "occupation", "profession",
            "income", "marital_status", "married", "single", "religion", "caste", "ethnicity",
            "city", "cities", "state", "states", "country", "countries", "district", "address",
            "pin", "pincode", "zip", "zipcode", "household", "family", "citizen", "citizens",
            "population", "census", "voter", "voters", "person", "persons", "resident", "residents",
            "dob", "birth_date", "nationality", "education_level", "socioeconomic"
        ],
        "sub_domains": ["Population Census & Civic Records", "Demographic Survey Analysis", "Socio-Economic Profiles", "Regional Community Mapping"],
        "purposes": [
            "Analyze population age distributions, regional concentrations, and gender ratios.",
            "Understand community socioeconomic backgrounds and demographic trends.",
            "Support public policy, civic planning, and targeted service delivery."
        ],
        "applications": [
            "Segment populations into key age and income brackets.",
            "Map community geographic dispersion across cities and states.",
            "Forecast infrastructure and civic requirements based on demographic trends.",
            "Evaluate representation and equity across civic programs."
        ]
    },
    "Marketing & Advertising": {
        "icon": "📢",
        "description": "Digital Marketing, Ad Campaigns, Audience Engagement & Conversions",
        "keywords": [
            "campaign", "campaigns", "ad", "ads", "click", "clicks", "impression", "impressions",
            "ctr", "cpc", "cpm", "roas", "spend", "ad_spend", "conversion", "conversions",
            "conversion_rate", "cpa", "bounce", "bounce_rate", "lead", "leads", "audience",
            "reach", "channel", "channels", "utm", "utm_source", "utm_medium", "utm_campaign",
            "traffic", "views", "followers", "subscriber", "subscribers", "newsletter",
            "funnel", "landing_page", "engagement", "social_media", "open_rate"
        ],
        "sub_domains": ["Paid Digital Advertising (PPC/Display)", "Content & Social Media Analytics", "Email Marketing & Lead Funnels", "Website Acquisition & Conversion"],
        "purposes": [
            "Measure return on ad spend (ROAS) across paid advertising channels.",
            "Analyze visitor conversion rates and optimize sales funnels.",
            "Track audience engagement across email, social, and web touchpoints."
        ],
        "applications": [
            "Reallocate advertising budgets to high-converting channels.",
            "A/B test landing page copy and ad creative variants.",
            "Identify top acquisition sources driving long-term customer engagement.",
            "Optimize email subject lines and broadcast schedules based on open rates."
        ]
    },
    "Customer Support & CRM": {
        "icon": "🎧",
        "description": "Customer Service, Support Tickets, Helpdesk & Feedback Management",
        "keywords": [
            "ticket", "tickets", "ticket_id", "query", "queries", "issue", "issues",
            "feedback", "rating", "ratings", "review", "reviews", "satisfaction", "csat",
            "support", "agent", "agents", "complaint", "complaints", "priority", "resolution",
            "resolution_time", "nps", "churn", "contact", "inquiry", "case", "sla",
            "response_time", "escalation", "survey", "helpdesk", "sentiment"
        ],
        "sub_domains": ["Helpdesk Support Ticketing", "Customer Satisfaction (CSAT/NPS)", "Service Level Agreement (SLA) Tracking", "Churn Risk & Feedback Analytics"],
        "purposes": [
            "Monitor helpdesk response times, ticket resolution velocity, and agent backlog.",
            "Analyze customer feedback scores and pinpoint recurring product complaints.",
            "Proactively identify dissatisfied accounts to prevent churn."
        ],
        "applications": [
            "Detect spikes in ticket categories to alert engineering teams of bugs.",
            "Evaluate agent resolution times and balance ticket queues.",
            "Correlate CSAT ratings with response times to improve customer service.",
            "Automate ticket prioritization based on severity tags."
        ]
    },
    "Technology & IT Systems": {
        "icon": "💻",
        "description": "Server Telemetry, DevOps, Network Monitoring & Software Operations",
        "keywords": [
            "ip", "ip_address", "host", "server", "server_id", "port", "latency", "latency_ms",
            "response_time", "error", "error_log", "status_code", "http_status", "cpu", "cpu_usage",
            "ram", "memory", "memory_usage", "disk", "disk_io", "network", "log", "logs",
            "endpoint", "url", "api", "api_key", "request", "bug", "git", "deploy", "commit",
            "version", "build", "bandwidth", "uptime", "downtime", "firewall", "packet", "ping",
            "cluster", "node", "microservice", "stack_trace", "incident"
        ],
        "sub_domains": ["Cloud Infrastructure Telemetry", "Web API Performance & Latency", "DevOps Deployment & Build Logs", "System Outage & Incident Tracking"],
        "purposes": [
            "Monitor server uptime, resource saturation, and network bandwidth.",
            "Detect abnormal latency spikes and HTTP error response surges.",
            "Support engineering and DevOps teams in maintaining high availability."
        ],
        "applications": [
            "Configure automatic alerts when server CPU utilization exceeds 85%.",
            "Trace slow API endpoints causing customer response bottlenecks.",
            "Audit security access logs for unauthorized IP addresses or failed logins.",
            "Plan infrastructure auto-scaling capacity ahead of peak traffic hours."
        ]
    },
    "Real Estate & Housing": {
        "icon": "🏢",
        "description": "Property Listings, Housing Valuation, Leasing & Urban Architecture",
        "keywords": [
            "property", "property_id", "flat", "flats", "house", "houses", "apartment", "apartments",
            "plot", "plots", "rent", "rental", "tenant", "tenants", "landlord", "sqft", "square_feet",
            "area", "bhk", "bedroom", "bedrooms", "bathroom", "bathrooms", "locality", "builder",
            "listing", "listing_price", "sold_price", "lease", "lease_term", "commercial", "floor",
            "zoning", "amenities", "property_tax", "appraisal", "neighborhood", "realtor"
        ],
        "sub_domains": ["Residential Housing Valuations", "Commercial Leasing & Portfolios", "Property Rental Yields", "Urban Neighborhood Real Estate"],
        "purposes": [
            "Assess property market values based on physical specifications and location.",
            "Track occupancy rates, rental yields, and lease expiration dates.",
            "Analyze regional price-per-square-foot market trends."
        ],
        "applications": [
            "Price homes competitively by benchmarking against nearby comps.",
            "Forecast monthly rental yields across an investment portfolio.",
            "Identify emerging neighborhoods with accelerating price growth.",
            "Manage tenant renewal notices and property maintenance budgets."
        ]
    },
    "Agriculture & Farming": {
        "icon": "🌱",
        "description": "Agronomy, Crop Science, Soil Health, Harvest & Precision Farming",
        "keywords": [
            "crop", "crops", "harvest", "yield", "yield_tons", "farm", "farmer", "farmers",
            "soil", "soil_type", "soil_ph", "rainfall", "rain", "fertilizer", "pesticide",
            "irrigation", "acre", "acreage", "hectare", "hectares", "seed", "seeds",
            "sowing", "season", "monsoon", "wheat", "rice", "cotton", "produce", "pasture",
            "livestock", "cattle", "agronomy", "plot_id", "moisture", "nitrogen"
        ],
        "sub_domains": ["Precision Crop Yield Management", "Soil Nutrition & Chemistry", "Irrigation & Weather Impact", "Farm Logistics & Acreage"],
        "purposes": [
            "Track harvest output and crop yield per acre across planting seasons.",
            "Monitor soil fertility metrics (pH, moisture, nutrients) to optimize fertilizer usage.",
            "Analyze weather and rainfall impact on agricultural productivity."
        ],
        "applications": [
            "Predict harvest yields before harvesting based on rainfall and soil pH.",
            "Optimize fertilizer application amounts to reduce costs and soil acidity.",
            "Identify high-performing seed varieties and resilient crop strains.",
            "Schedule automated irrigation based on monitored soil moisture levels."
        ]
    },
    "Supply Chain & Logistics": {
        "icon": "🚚",
        "description": "Shipments, Freight, Warehousing, Inventory & Delivery Operations",
        "keywords": [
            "shipment", "shipments", "dispatch", "delivery", "tracking", "tracking_number",
            "carrier", "freight", "cargo", "courier", "vehicle", "fleet", "driver", "route",
            "origin", "destination", "warehouse", "warehouse_id", "inventory", "stock",
            "package", "packages", "parcel", "transit", "transit_days", "consignment",
            "container", "bol", "customs", "fulfillment", "supply_chain", "damaged_goods"
        ],
        "sub_domains": ["Warehouse Inventory Management", "Fleet Logistics & Dispatch", "Freight Carrier Performance", "Last-Mile Delivery"],
        "purposes": [
            "Track physical shipments from origin warehouse to end customer.",
            "Prevent stockouts through automated inventory level monitoring.",
            "Analyze carrier delivery speeds, transit delays, and freight expenses."
        ],
        "applications": [
            "Identify delivery bottleneck routes causing transit delays.",
            "Trigger automated stock reorders when inventory hits minimum safety buffers.",
            "Compare freight carrier shipping rates and on-time delivery percentages.",
            "Optimize warehouse bin placement for high-frequency dispatch items."
        ]
    },
    "Hospitality, Travel & Tourism": {
        "icon": "✈️",
        "description": "Hotels, Airlines, Travel Bookings, Tourism & Guest Experiences",
        "keywords": [
            "hotel", "hotels", "room", "rooms", "room_type", "guest", "guests", "booking",
            "bookings", "checkin", "checkout", "reservation", "resort", "flight", "flights",
            "airline", "passenger", "passengers", "trip", "ticket", "travel", "tour",
            "destination", "stay", "night", "nights", "fare", "boarding", "visa", "lodging",
            "departure", "arrival", "pnr", "seat_number", "baggage"
        ],
        "sub_domains": ["Hotel Room Reservations & Occupancy", "Airline Flight Bookings", "Travel Tourism Packages", "Guest Experience & Hospitality"],
        "purposes": [
            "Track room booking volumes, flight reservations, and guest arrivals.",
            "Optimize seasonal lodging rates and peak holiday occupancy.",
            "Analyze passenger routes, cancellation rates, and travel spending."
        ],
        "applications": [
            "Forecast hotel occupancy rates to dynamically adjust room pricing.",
            "Identify peak flight booking windows and popular travel destinations.",
            "Reduce reservation cancellations through automated reminders.",
            "Personalize guest experiences based on previous booking history."
        ]
    },
    "Food, Dining & Restaurants": {
        "icon": "🍽️",
        "description": "Restaurants, Menus, Food Delivery, Recipes & Culinary Analytics",
        "keywords": [
            "food", "dish", "dishes", "cuisine", "menu", "item", "restaurant", "restaurants",
            "chef", "recipe", "meal", "dinner", "lunch", "breakfast", "beverage", "beverages",
            "drink", "drinks", "calories", "kitchen", "table", "dining", "snack", "dessert",
            "nutrition", "ingredient", "ingredients", "diet", "flavor", "order_time",
            "thali", "roti", "paneer", "pizza", "noodles", "biryani", "burger", "dosa",
            "idli", "paratha", "naan", "tandoori", "cloud_kitchen", "menu_item"
        ],
        "sub_domains": ["Restaurant Menu & Dish Performance", "Food Delivery Orders", "Nutritional Analysis", "Kitchen Kitchen Order Tickets (KOT)"],
        "purposes": [
            "Track popular menu items, order frequency, and dish profitability.",
            "Monitor kitchen preparation times and food delivery speeds.",
            "Analyze nutritional content, calorie metrics, and culinary preferences."
        ],
        "applications": [
            "Highlight high-margin signature dishes on physical and digital menus.",
            "Streamline kitchen prep operations during peak lunch and dinner rushes.",
            "Adjust food order inventory to minimize ingredient spoilage.",
            "Curate dietary offerings (vegetarian, gluten-free, low-calorie)."
        ]
    },
    "Media, Books & Entertainment": {
        "icon": "🎬",
        "description": "Movies, Music, Books, Video Streaming & Creative Content",
        "keywords": [
            "movie", "movies", "film", "films", "song", "songs", "music", "artist", "artists",
            "album", "book", "books", "author", "authors", "title", "publisher", "genre",
            "release_year", "duration", "views", "streams", "likes", "director", "actor",
            "actors", "cast", "episode", "season", "track", "box_office", "isbn", "imdb_rating"
        ],
        "sub_domains": ["Film & Cinema Box Office", "Music Streaming Analytics", "Book Publishing & Literature", "Digital Video Entertainment"],
        "purposes": [
            "Track viewership, play counts, box office revenues, and reader reviews.",
            "Analyze audience content preferences across genres and release eras.",
            "Support creative producers in greenlighting commercial entertainment projects."
        ],
        "applications": [
            "Recommend books or movies to users based on genre affinities.",
            "Analyze box office returns across opening weekend release dates.",
            "Identify breakthrough artists and high-streaming music tracks.",
            "Forecast publishing print runs based on author backlist sales."
        ]
    },
    "Sports, Fitness & Athletics": {
        "icon": "⚽",
        "description": "Athletic Performance, Match Scores, Fitness Tracking & Tournaments",
        "keywords": [
            "player", "players", "team", "teams", "match", "matches", "score", "runs",
            "wickets", "goals", "points", "tournament", "league", "athlete", "athletes",
            "workout", "gym", "weight", "exercise", "calories", "win", "loss", "rank",
            "ranking", "coach", "stadium", "game", "games", "pace", "distance_km", "heart_rate"
        ],
        "sub_domains": ["Team Tournament Match Results", "Individual Athlete Performance", "Fitness & Workout Tracking", "Sports League Standings"],
        "purposes": [
            "Record match scores, tournament standings, and player contributions.",
            "Track athlete physical conditioning, training workloads, and recovery.",
            "Provide sports analysts with performance metrics across competitive seasons."
        ],
        "applications": [
            "Identify standout players and optimize starting team lineups.",
            "Monitor athlete conditioning to prevent sports fatigue and injury.",
            "Benchmark player statistics against historical league averages.",
            "Analyze team win/loss records across home versus away venues."
        ]
    },
    "General Business Operations": {
        "icon": "📊",
        "description": "Operational Records, Multi-Purpose Logs & Structured Data Analytics",
        "keywords": [
            "id", "record_id", "date", "status", "category", "type", "description",
            "value", "amount", "count", "remarks", "notes", "flag", "created_at",
            "updated_at", "record", "code", "metric", "summary", "data_point"
        ],
        "sub_domains": ["Core Operational Activity Logs", "Multi-Variable Performance Tracking", "Structured Entity Management", "General Business Operations"],
        "purposes": [
            "Track ongoing operational records and activity history over time.",
            "Provide quantitative transparency across key business and project metrics.",
            "Support decision-makers with organized, standardized data records."
        ],
        "applications": [
            "Monitor record creation frequency and status distribution over time.",
            "Filter anomalies and prioritize operational records requiring review.",
            "Generate structured summary dashboards for executive reporting.",
            "Track ongoing KPIs and progress toward organizational milestones."
        ]
    }
}


def heuristic_classify_dataset(summary: Dict[str, Any]) -> Dict[str, Any]:
    """
    Intelligent deterministic classifier that inspects column names,
    tokens, and sample values to accurately identify the dataset's real industry/field,
    confidence score, purpose, practical use cases, and plain-English column explanations.
    NEVER overrides results with generic 'Uncommon Dataset' cop-out titles.
    """
    columns = summary.get("columns", [])
    col_names = [c["name"].lower() for c in columns]
    all_sample_text = []
    for c in columns:
        for val in c.get("sample_values", []):
            if val is not None and str(val).strip():
                all_sample_text.append(str(val).lower())

    # Score each domain
    domain_scores = {}
    matched_keywords_by_domain = {}

    generic_tokens = {"name", "address", "city", "district", "state", "country", "phone", "mobile", "email", "id", "number"}
    for domain_name, domain_data in DOMAIN_KNOWLEDGE_BASE.items():
        score = 0.0
        matched = []
        kw_set = {k.lower() for k in domain_data["keywords"]}

        # 1. Column name & token matching
        for c in columns:
            c_name = c["name"].lower()
            tokens = _tokenize_text(c_name)

            # Exact whole column name match
            if c_name in kw_set and c_name not in generic_tokens:
                score += 5.0
                matched.append(c_name)
                continue

            # Exact token match (e.g. 'product' in 'product_price' or 'marks' in 'student_marks')
            token_hit = False
            for t in tokens:
                if t in generic_tokens:
                    continue
                if t in kw_set:
                    score += 4.0
                    matched.append(t)
                    token_hit = True
                    break
                # Stem / prefix match for length >= 4
                for kw in kw_set:
                    if len(kw) >= 4 and len(t) >= 4:
                        if t.startswith(kw) or kw.startswith(t):
                            score += 2.8
                            matched.append(kw)
                            token_hit = True
                            break
                        elif kw in t or t in kw:
                            score += 2.0
                            matched.append(kw)
                            token_hit = True
                            break
                if token_hit:
                    break

            # Substring match in full column name
            if not token_hit:
                for kw in kw_set:
                    if kw in generic_tokens:
                        continue
                    if len(kw) >= 4 and kw in c_name:
                        score += 2.0
                        matched.append(kw)
                        break

        # 2. Sample values matching
        for s_val in all_sample_text:
            s_tokens = _tokenize_text(s_val)
            for st in s_tokens:
                if st not in generic_tokens and st in kw_set and st not in matched:
                    score += 2.5
                    matched.append(st)
                    break

        domain_scores[domain_name] = score
        matched_keywords_by_domain[domain_name] = list(set(matched))

    # Exclude General Business Operations from winning if any specific domain scored >= 2.0
    sorted_domains = sorted(domain_scores.items(), key=lambda x: x[1], reverse=True)
    top_domain, top_score = sorted_domains[0]
    
    # If top_domain is General Business Operations but a specific domain has points, favor the specific domain
    if top_domain == "General Business Operations" and len(sorted_domains) > 1 and sorted_domains[1][1] >= 2.0:
        top_domain, top_score = sorted_domains[1]

    second_domain, second_score = sorted_domains[1] if len(sorted_domains) > 1 else ("General Business Operations", 0)
    third_domain, third_score = sorted_domains[2] if len(sorted_domains) > 2 else ("General Business Operations", 0)

    # Calculate confidence score
    if top_score == 0:
        top_domain = "General Business Operations"
        top_score = 1.0
        confidence = 52
        confidence_level = "Structural Inference"
        is_uncertain = True
    elif top_score >= 8:
        confidence = min(96, int(82 + min(14, top_score * 1.5)))
        confidence_level = "High"
        is_uncertain = False
    elif top_score >= 3.5:
        confidence = min(88, int(72 + min(16, top_score * 2.0)))
        confidence_level = "Solid"
        is_uncertain = False
    else:
        confidence = min(58, int(42 + top_score * 4))
        confidence_level = "Moderate"
        is_uncertain = True

    # Build candidate categories
    candidate_categories = []
    top_domains_to_list = [d for d, s in sorted_domains[:4] if s > 0 and d != "General Business Operations"]
    if not top_domains_to_list:
        top_domains_to_list = [top_domain, second_domain, third_domain]

    total_top_score = sum(domain_scores[d] for d in top_domains_to_list) or 1
    for d in top_domains_to_list[:4]:
        s = domain_scores[d]
        pct = max(15, min(85, int((s / total_top_score) * 100)))
        kb = DOMAIN_KNOWLEDGE_BASE.get(d, {})
        candidate_categories.append({
            "category": d,
            "icon": kb.get("icon", "📁"),
            "probability_percent": pct,
            "evidence": f"Signals detected: {', '.join(matched_keywords_by_domain.get(d, [])[:4]) or 'Structural patterns'}"
        })

    # Set primary domain to the matched field (NEVER generic cop-out)
    primary_domain = top_domain
    kb = DOMAIN_KNOWLEDGE_BASE.get(primary_domain, DOMAIN_KNOWLEDGE_BASE["General Business Operations"])
    domain_icon = kb.get("icon", "📊")
    sub_domain = kb.get("sub_domains", ["General Operations"])[0]

    signals = matched_keywords_by_domain.get(primary_domain, [])
    if signals:
        explanation = (
            f"The uploaded dataset strongly aligns with the **{primary_domain}** industry ({sub_domain}). "
            f"Key matching signals identified in your dataset include: **{', '.join(signals[:5])}**."
        )
    else:
        explanation = (
            f"The uploaded dataset has been categorized under **{primary_domain}** ({sub_domain}) based on "
            f"its record layout, column types, and data structure. Alternative interpretations are listed below in candidate categories."
        )

    # Dataset purpose & applications
    purposes = kb.get("purposes", [
        "Track operational activity and record-keeping.",
        "Provide visibility into key metrics and historical changes.",
        "Support decision-making through structured performance analysis."
    ])
    applications = kb.get("applications", [
        "Monitor recurring trends and seasonal variations over time.",
        "Identify high-performing categories and anomalous outlier records.",
        "Generate summary reports for leadership and operational planning.",
        "Clean and validate records to ensure ongoing data integrity."
    ])

    # Build plain-English column dictionary
    column_dictionary = []
    for col in columns:
        col_dict = generate_plain_english_column_card(col, primary_domain)
        column_dictionary.append(col_dict)

    # Executive Summary in plain language
    total_records = summary.get("total_rows", 0)
    total_fields = summary.get("total_columns", 0)
    filename_clean = summary.get("filename", "uploaded dataset")
    
    executive_summary = (
        f"You uploaded **{filename_clean}**, which contains **{total_records:,} records** organized across "
        f"**{total_fields} columns**. Our intelligence engine identified this as a **{primary_domain}** dataset "
        f"with **{confidence}% confidence** ({confidence_level}). "
        f"The data is structured to help teams {purposes[0].lower()} "
        f"Every column has been translated below into plain everyday English so anyone can make sense of this data immediately."
    )

    return {
        "primary_domain": primary_domain,
        "domain_icon": domain_icon,
        "sub_domain": sub_domain,
        "confidence_score": confidence,
        "confidence_level": confidence_level,
        "is_uncertain": is_uncertain,
        "domain_explanation": explanation,
        "candidate_categories": candidate_categories,
        "dataset_purpose": {
            "summary": purposes[0],
            "details": purposes,
            "target_audience": f"{primary_domain} specialists, managers, analysts, and decision-makers."
        },
        "practical_applications": applications,
        "executive_summary": executive_summary,
        "column_dictionary": column_dictionary,
        "provider_used": "Asklytics Deterministic Heuristic Engine",
        "data_readiness": {
            "score": 92 if summary.get("total_rows", 0) > 10 else 70,
            "status": "Ready for Analysis" if summary.get("total_rows", 0) > 10 else "Limited Sample",
            "recommendation": "Data structure is solid. Proceed to explore patterns, cross-tabulations, and predictive insights."
        }
    }


def _infer_field_semantics(col: Dict[str, Any], domain: str) -> Dict[str, str]:
    """Infer a conservative field meaning from header, dtype and observed value patterns."""
    name = str(col.get("name", "column"))
    low = re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")
    samples = [str(v).strip() for v in col.get("sample_values", []) if str(v).strip()]
    raw_type = col.get("raw_type", "text/category")
    signals = col.get("value_signals", {}) or {}
    tokens = set(_tokenize_text(name))

    classification = "Text / Description" if raw_type != "numeric" else "Numeric Measure"
    simple_type = "Text / Description" if raw_type != "numeric" else "Number"
    suggested = name if not (not name.strip() or name.lower().startswith("unnamed")) else ""
    confidence = 35
    meaning = "The field contains values recorded for each row. Its exact business meaning cannot be established confidently from the available header and sample values alone."
    purpose = "Preserves information associated with each record; confirm its definition with the dataset owner before using it for decisions."
    usage = "Review representative records and the source-system documentation before filtering, grouping or calculating with this field."
    evidence = "Meaning is uncertain because the header and observed values do not provide enough context."

    def set_field(cls, msg, why, how, conf, evidence_text, suggestion=None):
        nonlocal classification, simple_type, meaning, purpose, usage, confidence, evidence, suggested
        classification, meaning, purpose, usage, confidence, evidence = cls, msg, why, how, conf, evidence_text
        simple_type = {
            "Date / Time": "Calendar Date",
            "Financial Measure": "Money / Currency",
            "Identifier / Code": "Unique Code / ID",
            "Performance Metric": "Measurement / Metric",
            "Count / Volume Metric": "Number",
            "Entity Name": "Text / Description",
            "Geographic / Location": "Category / Group",
            "Contact Information": "Text / Description",
            "Web Link": "Text / Description",
            "Unclassified / Ambiguous": "Text / Description",
            "Business Type / Category": "Category / Group",
            "Menu Items / Food Content": "Text / Description",
            "Numeric Measure": "Number",
            "Status / State": "Category / Group",
            "Demographic Category": "Category / Group",
            "Duration / Elapsed Time": "Measurement / Metric",
            "Year / Reporting Period": "Category / Group",
            "Age Measure": "Measurement / Metric",
            "Age Measure — Constant / Review": "Measurement / Metric",
            "Academic / Reporting Period": "Category / Group",
            "Academic Performance Metric": "Measurement / Metric",
            "Date of Birth": "Calendar Date",
            "Empty / No Observed Values": "Unknown",
            "Category / Group": "Category / Group",
            "Multi-select Category / Group": "Category / Group",
            "Ordinal Rating / Likert Scale": "Measurement / Metric",
            "Free-text Description": "Text / Description",
        }.get(cls, "Text / Description")
        if suggestion:
            suggested = suggestion

    if int(col.get("non_null_count", 0) or 0) == 0:
        set_field("Empty / No Observed Values", f"This column contains no observed values across {int(col.get('missing_count', 0) or 0):,} records. Its meaning and data type cannot be reliably inferred from this extract.", "It may be reserved for future data or missing because of an incomplete source export.", "Check the source export or data dictionary. Do not impute values until the intended meaning and missingness mechanism are confirmed.", 0, "Zero non-null observations are available; semantic interpretation is not supported.")
    elif col.get("multi_select_signal") or (tokens.intersection({"factor", "preference", "interests", "skills", "cuisine"}) and any("," in x for x in samples)):
        vals = ", ".join(samples[:3]) or "comma-separated selections"
        set_field("Multi-select Category / Group", f"Stores multiple selected options in one response for '{name.replace('_', ' ')}'. Observed examples include {vals}. Different option orders may represent the same selection set.", "Captures more than one preference or factor for a record, so one response can contribute to several option-level counts.", "Preserve the original response, split selections into normalized option tokens for analysis, and report the denominator clearly. Do not count reordered equivalent combinations as different option sets.", 88, "The column header and repeated delimiter-separated values indicate multiple selections stored in one cell.")
    elif tokens.intersection({"satisfaction", "satisfied", "likert"}) and raw_type == "numeric":
        st = col.get("numeric_stats") or {}
        set_field("Ordinal Rating / Likert Scale", f"Stores an ordered rating for '{name.replace('_', ' ')}'. The observed values range from {st.get('min', 'unknown')} to {st.get('max', 'unknown')}; confirm the scale labels from the survey definition.", "Supports rating distributions and comparisons of ordered response levels.", "Show the frequency of each rating. Treat values as ordered categories; use averages cautiously and do not assume equal intervals without a scale definition.", 90, "The header indicates satisfaction or a Likert-style response and the observed values are numeric with a small bounded scale.")
    elif signals.get("looks_like_email") or "email" in tokens:
        set_field("Contact Information", "Stores an email address used to contact or identify a person or organisation.", "Supports communication, account matching and customer or employee correspondence.", "Use for controlled contact workflows and deduplication; mask it in shared reports.", 94, "Observed values follow an email-address pattern or the header explicitly identifies email.")
    elif (signals.get("looks_like_phone") and not signals.get("looks_like_date")) or tokens.intersection({"phone", "mobile", "telephone", "contact"}):
        set_field("Contact Information", "Stores a telephone or mobile contact number. The values should be treated as personal or business contact information.", "Enables calls, messages and record matching where contact is authorised.", "Preserve as text to avoid losing leading zeros or country codes; mask in reports and restrict access.", 91, "The header or observed values indicate a phone-number pattern.")
    elif tokens.intersection({"status", "state", "stage", "flag", "is_active", "active", "approved", "cancelled", "completed"}):
        vals = ", ".join(samples[:4]) or "the observed labels"
        set_field("Status / State", f"Shows the current state or outcome recorded for each {domain.lower()} record (for example: {vals}).", "Separates records by their workflow outcome, availability or current condition.", "Standardise equivalent labels and compare counts or rates by status; do not treat labels as numeric measures.", 88, "The header contains a status/state indicator and the observed values are categorical labels.")
    elif tokens.intersection({"gender", "sex"}):
        vals = ", ".join(samples[:4]) or "categorical values"
        set_field("Demographic Category", f"Stores the gender/sex category recorded for each person (observed examples: {vals}). The source definition should clarify which concept is represented.", "Supports aggregate demographic summaries and representation checks.", "Use grouped counts or percentages, protect privacy, and avoid drawing conclusions about individuals.", 86, "The header explicitly indicates gender/sex and sample values are category-like.")
    elif tokens.intersection({"duration", "minutes", "minute", "hours", "hour", "time_spent", "response_time", "delivery_time"}):
        set_field("Duration / Elapsed Time", f"Records a duration or elapsed-time value for each record. Observed examples: {', '.join(samples[:3]) or 'not available'}. The unit should be confirmed from the source.", "Measures how long an activity, service or process takes.", "Confirm the unit (seconds, minutes or hours), then compare median and percentile values across groups.", 82, "The header indicates elapsed time/duration or sample values resemble time intervals.")
    elif tokens.intersection({"year", "academic_year", "fiscal_year", "financial_year"}):
        set_field("Year / Reporting Period", f"Identifies the year or reporting period associated with each record (examples: {', '.join(samples[:4]) or 'not available'}).", "Allows records to be grouped and compared across academic, calendar or financial years.", "Confirm whether the year is calendar, academic or fiscal before interpreting trends.", 84, "The header explicitly identifies a year or reporting period.")
    elif tokens.intersection({"age"}) and raw_type == "numeric":
        st = col.get("numeric_stats") or {}
        if int(col.get("unique_count", 0) or 0) <= 1:
            set_field("Age Measure — Constant / Review", f"The header indicates age, but this column has no variation in the supplied data (observed range {st.get('min', 'unknown')} to {st.get('max', 'unknown')}). It cannot currently support meaningful age analysis.", "The field may be unpopulated, incorrectly defaulted or constant in this extract.", "Check the source export and correct the values before using this field for segmentation or reporting.", 55, "Header indicates age, but only one distinct value is present.")
        else:
            set_field("Age Measure", f"Records an age value for the person or subject in each row. The observed range is {st.get('min', 'unknown')} to {st.get('max', 'unknown')}; confirm that the unit is years.", "Supports age-band summaries and cohort comparisons.", "Validate plausible ranges and use grouped age bands for aggregate analysis.", 87, "The header contains 'age' and the values are numeric.")
    elif tokens.intersection({"date", "datetime", "timestamp", "time", "created", "updated", "joined", "hire", "orderdate", "bookingdate", "dob", "birth"}) or raw_type == "datetime":
        if tokens.intersection({"dob", "birth"}):
            set_field("Date of Birth", "Records the date of birth associated with the person in the row.", "Can support age-band calculations and demographic summaries when legally and appropriately used.", "Treat as sensitive personal data; derive age only when needed and avoid exposing full birth dates in reports.", 91, "The header contains DOB/birth terminology or the date field is explicitly named date_of_birth.")
        else:
            set_field("Date / Time", "Records when the event or activity represented by this field occurred.", "Provides the time dimension needed to order events and examine changes over days, months or years.", "Validate date formats and use it for chronological filtering, trend analysis and time-series grouping.", 88, "The header contains a complete date/time token or the column is parsed as a date.", "Event Date" if not suggested else None)
    elif tokens.intersection({"id", "uuid", "key", "code", "sku", "reference", "ref", "number"}) and ("id" in tokens or "uuid" in tokens or "sku" in tokens or "code" in tokens):
        set_field("Identifier / Code", "Acts as a reference code for distinguishing or linking a record, product or entity.", "Helps locate records and connect related information without treating the code as a measurement.", "Use for lookup and joins; check uniqueness and do not sum or average it.", 90, "The field name explicitly indicates an identifier or code.")
    elif tokens.intersection({"name", "business", "restaurant", "company", "vendor", "supplier", "customer", "student", "employee", "patient", "product", "item", "dish"}) and raw_type != "numeric":
        subject = next((t for t in ["business", "restaurant", "company", "vendor", "supplier", "customer", "student", "employee", "patient", "product", "item", "dish"] if t in tokens), "entity")
        set_field("Entity Name", f"Identifies the {subject} associated with each row. The sample values are labels or names rather than quantities.", "Allows users to recognise, search for and compare records belonging to different entities.", "Use for lookup and grouping where appropriate; check for spelling variations and duplicate names.", 86, f"The header includes '{subject}' or 'name', and the observed values are text labels.")
    elif tokens.intersection({"address", "city", "district", "state", "country", "postcode", "zipcode", "pincode", "latitude", "longitude", "location"}):
        set_field("Geographic / Location", "Describes a geographic place or location associated with the record.", "Supports regional grouping, service-area analysis and location-based planning.", "Standardise spelling and geographic levels before mapping or comparing locations.", 88, "The header explicitly identifies a geographic attribute.")
    elif tokens.intersection({"semester", "term", "academic_year", "fiscal_year", "financial_year"}):
        set_field("Academic / Reporting Period", f"Identifies the academic or reporting period assigned to the record (observed examples: {', '.join(samples[:4]) or 'not available'}).", "Allows comparisons by semester, term or year rather than treating the period label as a measurement.", "Confirm the institution's period naming convention and compare grouped results across periods.", 85, "The header explicitly identifies a semester, term or academic/reporting year.")
    elif tokens.intersection({"attendance", "attendance_percentage", "marks", "grade", "gpa", "cgpa"}) and raw_type == "numeric":
        st = col.get("numeric_stats") or {}
        set_field("Academic Performance Metric", f"Measures {name.replace('_', ' ')} for the student record. Observed range: {st.get('min', 'unknown')} to {st.get('max', 'unknown')}; confirm the expected scale and whether values are percentages or marks.", "Supports academic monitoring and comparisons across students, courses or periods.", "Validate the scale (for example 0–100 for percentages) before comparing or setting thresholds.", 88, "The header identifies an attendance or academic performance measure and the values are numeric.")
    elif tokens.intersection({"rating", "score", "marks", "grade", "gpa", "percentage", "rate", "index", "rank"}) and raw_type == "numeric":
        set_field("Performance Metric", "Represents a numeric score, rating or performance measure. Its scale and unit should be confirmed from the source definition.", "Enables comparisons of performance or quality across records and groups.", "Inspect the minimum, maximum and scale before interpreting high or low values.", 84, "The header suggests a score or rating and the values are numeric.")
    elif tokens.intersection({"review", "reviews", "count", "quantity", "qty", "units", "orders", "visits", "customers"}) and raw_type == "numeric":
        set_field("Count / Volume Metric", "Represents a numeric count or volume associated with each record. Confirm the counting unit from the source system.", "Measures activity volume and supports totals, averages and comparisons.", "Check whether values are whole counts and whether each row represents a unique entity or a time period.", 82, "The header suggests a count or volume and the values are numeric.")
    elif tokens.intersection({"price", "cost", "amount", "revenue", "sales", "salary", "wage", "fee", "fees", "paid", "profit", "balance", "payment", "expense", "budget", "loan"}) and raw_type == "numeric":
        set_field("Financial Measure", "Represents a monetary amount associated with the record. The currency and whether it is gross, net or per-unit are not known unless specified in the data.", "Supports financial reporting, cost tracking and revenue or expense analysis.", "Confirm currency and unit (per item, per transaction or total) before aggregating.", 88, "The header contains a financial term and the values are numeric.")
    elif tokens.intersection({"category", "type", "segment", "class", "group", "department", "course", "subject", "city", "district", "country", "region", "channel", "source", "method", "plan", "tier"}):
        vals = ", ".join(samples[:4]) or "categorical labels"
        set_field("Category / Group", f"Groups each record into a {name.replace('_', ' ')} category. The observed values include {vals}.", "Provides a dimension for comparing counts, averages and outcomes between groups.", "Standardise spelling and combine only genuinely equivalent labels before grouping or charting.", 82, "The header indicates a grouping attribute and the observed values are labels rather than continuous measurements.")
    elif tokens.intersection({"description", "comment", "comments", "review_text", "feedback", "notes", "remarks", "message"}):
        set_field("Free-text Description", f"Contains written descriptive content associated with each record. Sample excerpts: {', '.join(samples[:2]) or 'not available'}.", "Captures context or feedback that may not fit into predefined categories.", "Treat as text, remove sensitive details before sharing, and use text analysis rather than numeric aggregation.", 84, "The header indicates narrative/commentary content and values are free text.")
    elif raw_type == "numeric":
        st = col.get("numeric_stats") or {}
        set_field("Numeric Measure", f"Contains numeric values for '{name}'. Observed minimum: {st.get('min', 'unknown')}; maximum: {st.get('max', 'unknown')}; mean: {st.get('mean', 'unknown')}. The unit and business definition are not established by the data alone.", "Can support statistical summaries and comparisons once its meaning and unit are confirmed.", "Review its range, distribution and relationship with other fields before selecting sum, average or forecasting operations.", 60, "The values are numeric; the header and observed range do not establish a specific measurement or unit.")
    elif signals.get("looks_like_url"):
        set_field("Web Link", "Contains a website or resource URL associated with the record.", "Provides a link to an external page or digital resource.", "Validate links and avoid opening untrusted URLs automatically.", 92, "Observed values match common URL formats.")
    elif not suggested:
        # A blank/Unnamed header is inferred only when the observed values are strongly distinctive.
        likely = " ".join(samples).lower()
        food_terms = ["pizza", "thali", "roti", "paneer", "noodles", "burger", "biryani", "dosa", "idli", "paratha"]
        if sum(term in likely for term in food_terms) >= 2:
            set_field("Menu Items / Food Content", "Contains names of dishes or food items associated with the records. The header is missing, so confirm whether these are menu items, ordered products or free-text descriptions.", "Can help describe the products or dishes linked to a restaurant or food-service record.", "After confirming the source, rename this field clearly and use it to group or search menu items.", 72, "Multiple observed sample values match recognisable dish names, but the original header is blank.", "Menu Items")
        elif any(term in likely for term in ["cloud kitchen", "restaurant", "cafe", "hotel", "takeaway"]):
            set_field("Business Type / Category", "Contains labels that appear to describe the type of food-service business, such as a restaurant or cloud kitchen. Confirm the category definitions with the data owner.", "Distinguishes business formats and supports category-level comparison.", "Standardise category labels before grouping, filtering or reporting.", 78, "Observed values include business-format labels such as restaurant or cloud kitchen, while the original header is blank.", "Business Type")
        else:
            set_field("Unclassified / Ambiguous", "This column has a missing or non-informative header. Its exact meaning is not confirmed.", "A clear definition is needed before the field can be interpreted reliably.", "Inspect the original spreadsheet header row and nearby columns; rename only after confirming its meaning.", 25, "The column has no meaningful header and its observed values do not establish a reliable field definition.", "Unnamed Field – Review Required")
    elif raw_type != "numeric" and int(col.get("unique_count", 0) or 0) in range(2, 31):
        vals = ", ".join(samples[:4]) or "categorical labels"
        set_field("Category / Group", f"Contains {int(col.get('unique_count', 0))} distinct labels for '{name.replace('_', ' ')}'. Examples include {vals}.", "Allows records to be grouped and compared by this field's observed labels.", "Review category definitions, standardise spelling and compare group-level counts or outcome rates.", 70, "The column is non-numeric and has a small number of repeated distinct values, consistent with a category field.")

    return {
        "field_classification": classification,
        "simple_type": simple_type,
        "suggested_field_name": suggested or "Unnamed Field – Review Required",
        "description": meaning,
        "business_value": purpose,
        "how_to_use": usage,
        "ai_confidence": confidence,
        "reasoning_evidence": evidence,
    }


def generate_plain_english_column_card(col: Dict[str, Any], domain: str) -> Dict[str, Any]:
    """Build a conservative, evidence-based column card for fallback or AI enrichment."""
    name = str(col.get("name", "column"))
    semantic = _infer_field_semantics(col, domain)
    raw_type = col.get("raw_type", "text/category")
    missing_pct = float(col.get("missing_pct", 0) or 0)
    unique_count = int(col.get("unique_count", 0) or 0)
    total_non_null = int(col.get("non_null_count", 0) or 0)
    display = semantic.get("suggested_field_name") or " ".join(w.capitalize() for w in name.replace("_", " ").split())
    stats = col.get("numeric_stats") or {}
    quality = {
        "missing_count": int(col.get("missing_count", 0) or 0),
        "missing_pct": round(missing_pct, 1),
        "non_null_count": total_non_null,
        "unique_count": unique_count,
        "duplicate_values_count": max(0, total_non_null - unique_count),
        "numeric_range": {"min": stats.get("min"), "max": stats.get("max"), "mean": stats.get("mean")} if raw_type == "numeric" else None,
    }
    samples = col.get("sample_values", [])[:5]
    return {
        "column_name": name,
        "display_name": " ".join(w.capitalize() for w in name.replace("_", " ").split()) if not name.lower().startswith("unnamed") else display,
        "suggested_field_name": semantic["suggested_field_name"],
        "field_classification": semantic["field_classification"],
        "simple_type": semantic["simple_type"],
        "type_icon": "📅" if semantic["simple_type"] == "Calendar Date" else "🔢" if raw_type == "numeric" else "📝",
        "description": semantic["description"],
        "business_value": semantic["business_value"],
        "business_purpose": semantic["business_value"],
        "how_to_use": semantic["how_to_use"],
        "data_type": col.get("pandas_dtype", raw_type),
        "sample_values": samples,
        "completeness_pct": round(100.0 - missing_pct, 1),
        "unique_values": unique_count,
        "quality": quality,
        "relationships": [],
        "ai_confidence": semantic["ai_confidence"],
        "reasoning_evidence": semantic["reasoning_evidence"],
        "status_badge": "100% Filled" if missing_pct == 0 else f"{missing_pct}% Missing",
    }

def _craft_column_narrative(raw_name: str, c_low: str, simple_type: str, domain: str, samples: List[str]) -> Tuple[str, str, str]:
    """Craft non-technical plain English text for a column."""
    # Universal demographic fields
    if any(k in c_low for k in ["age", "patient_age", "employee_age", "applicant_age"]):
        return (
            "The chronological age of the individual in years.",
            "Crucial demographic dimension for cohort analysis, risk stratification, and service planning.",
            "Group records into age brackets (e.g., 18-35, 36-50, 50+) to spot generational or health trends."
        )
    if any(k in c_low for k in ["gender", "sex"]):
        return (
            "The recorded biological sex or gender identity of the individual.",
            "Ensures demographic representation and enables fair treatment audits across groups.",
            "Compare metrics between groups to ensure equitable outcomes and detect disparities."
        )
    if any(k in c_low for k in ["name", "full_name", "first_name", "last_name", "borrower_name", "student_name", "farmer_name", "customer_name"]):
        return (
            f"The registered name of the {domain.lower()} record holder or participant.",
            "Provides clear human identification for operational lookup and individual report generation.",
            "Use for search and lookup; never group or aggregate by individual personal names."
        )
    if "email" in c_low:
        return (
            "The official electronic mail address for contact and account verification.",
            "Primary communication channel for alerts, receipts, confirmations, and newsletters.",
            "Keep confidential and never share or export in public reports."
        )
    if any(k in c_low for k in ["phone", "mobile", "contact_no"]):
        return (
            "The telephone or mobile number for direct communication and verification.",
            "Used for high-priority operational SMS alerts and account verification.",
            "Treat as private personally identifiable information (PII) under privacy standards."
        )

    # Healthcare specifics
    if any(k in c_low for k in ["systolic", "diastolic", "blood_pressure", "bp"]):
        return (
            "Measures the patient's blood pressure level in mmHg during clinical checkup.",
            "Crucial health indicator for detecting hypertension, hypotension, or cardiac strain.",
            "Group by age brackets to see which patient segments experience elevated pressure."
        )
    if "heart_rate" in c_low or "pulse" in c_low:
        return (
            "The number of heart beats per minute (BPM) recorded for the patient.",
            "Direct indicator of cardiovascular response, stress, or underlying conditions.",
            "Flag values outside the normal resting range (60-100 BPM) for medical review."
        )
    if "glucose" in c_low:
        return (
            "Blood sugar concentration level recorded during laboratory testing.",
            "Primary biomarker for diabetes management and metabolic monitoring.",
            "Compare fasting vs post-meal glucose to identify pre-diabetic thresholds."
        )
    if any(k in c_low for k in ["diagnosis", "symptom", "disease"]):
        return (
            "The specific medical condition, diagnosis, or illness identified by the physician.",
            "Defines the patient treatment pathway, required medications, and hospital stay.",
            "Count total patients per diagnosis to allocate staff and specialized equipment."
        )

    # Finance specifics
    if any(k in c_low for k in ["credit_score", "fico"]):
        return (
            "A numerical score rating the applicant's credit reliability and borrowing history.",
            "The primary criteria used by banks to approve loans and determine interest rates.",
            "Segment borrowers into Prime (720+) vs Subprime (<620) to manage default risk."
        )
    if "loan_amount" in c_low or "principal" in c_low:
        return (
            "The total sum of money requested or borrowed by the customer.",
            "Directly represents capital outlay and determines periodic repayment amounts.",
            "Calculate total portfolio exposure and average loan size per customer segment."
        )
    if "interest_rate" in c_low or "apr" in c_low:
        return (
            "The percentage fee charged annually on the borrowed principal amount.",
            "Determines loan profitability for the lender and monthly payment cost for the borrower.",
            "Plot interest rate versus credit score to verify risk-based pricing consistency."
        )

    # Education specifics
    if any(k in c_low for k in ["attendance", "present"]):
        return (
            "Measures how regularly the student attended scheduled classes or sessions.",
            "Strongest early predictor of academic success, engagement, and dropout prevention.",
            "Set alerts for students whose attendance drops below 75% for early counseling."
        )
    if any(k in c_low for k in ["marks", "score", "grade", "gpa", "percentage"]):
        return (
            "Academic test score or grade achieved in coursework and examinations.",
            "Evaluates student mastery of learning objectives and subject matter.",
            "Calculate class averages and identify topics where students struggle most."
        )

    # HR specifics
    if "attrition" in c_low or "turnover" in c_low or "resignation" in c_low:
        return (
            "Indicates whether an employee left the company (Yes/No or Resigned/Active).",
            "The vital metric for employee retention, team stability, and hiring replacement costs.",
            "Cross-tabulate attrition against department and tenure to uncover turnover hotspots."
        )
    if "salary" in c_low or "compensation" in c_low or "hourly_rate" in c_low:
        return (
            "The financial compensation paid to the employee for their work.",
            "The largest operational expense for most organizations; impacts talent attraction.",
            "Check salary equity across departments, seniority levels, and genders."
        )

    # Agriculture specifics
    if "yield" in c_low or "harvest" in c_low:
        return (
            "The total weight or volume of crops harvested from the agricultural plot.",
            "The definitive measure of farming productivity, farm revenue, and food security.",
            "Compare yield across different seed varieties and fertilizer application rates."
        )
    if "soil_ph" in c_low or "soil" in c_low:
        return (
            "The chemical acidity or alkalinity level of the farm soil (scale 0-14).",
            "Determines nutrient availability; most crops thrive in neutral pH (6.0 - 7.5).",
            "Adjust lime or sulfur treatments for plots where pH deviates from optimal ranges."
        )

    # Generic fallback based on simple type
    if simple_type == "Calendar Date":
        return (
            f"The specific calendar date recorded for {raw_name.replace('_', ' ')}.",
            "Enables time-series tracking, trend analysis, seasonality, and timelines.",
            "Sort chronologically to observe how activity rises or drops across months."
        )
    if simple_type == "Money / Currency":
        return (
            f"The monetary figure representing {raw_name.replace('_', ' ')}.",
            "Financial metric directly affecting budgets, pricing, profits, or expenditures.",
            "Sum to calculate total financial volume, and take the average per record."
        )
    if simple_type == "Unique Code / ID":
        return (
            f"A unique code or identification number assigned to distinguish each {raw_name.replace('_', ' ')}.",
            "Prevents duplicate records and connects data across multiple reports.",
            "Use as a distinct counter; do not calculate averages or sums on this column."
        )
    if simple_type == "Measurement / Metric":
        return (
            f"A measured numeric rating or quantity for {raw_name.replace('_', ' ')}.",
            "Provides an objective performance benchmark to measure success or quality.",
            "Find the average, lowest, and highest scores to see performance distribution."
        )
    if simple_type == "Category / Group":
        return (
            f"A classification label grouping records by {raw_name.replace('_', ' ')}.",
            "Enables comparison between different segments, departments, or categories.",
            "Create a bar chart to see which category represents the majority of your records."
        )

    return (
        f"Contains text information and descriptions regarding {raw_name.replace('_', ' ')}.",
        "Provides descriptive qualitative context for each individual record.",
        "Search or filter by specific keywords to find relevant records."
    )


# ==============================================================================
# MAIN AI ORCHESTRATOR
# ==============================================================================

def analyze_dataset_domain_and_explain(df: pd.DataFrame,
                                      filename: str = "",
                                      force_provider: Optional[str] = None) -> Dict[str, Any]:
    """Analyse raw dataset context and explain every field with evidence and conservative confidence."""
    summary = summarize_dataframe_for_ai(df, filename)
    provider = force_provider or get_active_provider()
    fallback = heuristic_classify_dataset(summary)

    # Keep sensitive sample values out of external AI prompts while retaining pattern evidence.
    safe_summary = json.loads(json.dumps(summary, default=str))
    for column in safe_summary.get("columns", []):
        name = str(column.get("name", "")).lower()
        sensitive = any(token in name for token in ("phone", "mobile", "email", "address", "name", "patient", "employee", "student", "customer", "account", "ssn", "passport"))
        if sensitive:
            column["sample_values"] = ["[REDACTED SENSITIVE SAMPLE]"] if column.get("sample_values") else []

    system_prompt = """You are a senior data analyst and data dictionary specialist. Analyse the ACTUAL dataset evidence, not assumptions. Return valid JSON only.

Rules:
- Infer meanings from header + observed value patterns + data types + distributions + relationships together.
- Do not infer a field meaning solely from its name. Do not hallucinate units, currencies, identities, medical meaning or business processes.
- For ambiguous or Unnamed columns, say Unknown / Ambiguous, explain the evidence and suggest a name only when sample values strongly support it.
- Explain every field individually in professional, plain English suitable for a non-technical business user.
- Distinguish a numeric count from a free-text review, and a rating from a review count using the actual dtype and values.
- Treat contact and personal fields as sensitive. Never reproduce redacted values.
- Confidence must reflect evidence quality. Use low confidence when evidence is weak.
- Domain may be uncertain or mixed; do not force a specific industry.
- Do not invent relationships. Only describe relationships supported by the supplied numeric correlation or clear shared identifiers/context.
- Output one column_dictionary item for EVERY supplied column, preserving exact original column_name.
- The system will independently overwrite statistical values with measured values; do not invent statistics."""

    user_prompt = f"""Analyse this dataset profile:
{json.dumps(safe_summary, ensure_ascii=False, indent=2, default=str)}

Return JSON with this exact overall structure:
{{
 "primary_domain": "specific industry/domain or Uncertain / Mixed Dataset",
 "domain_icon": "one emoji",
 "sub_domain": "specific dataset type",
 "confidence_score": 0,
 "confidence_level": "High|Moderate|Low",
 "is_uncertain": true,
 "domain_explanation": "evidence-based reasoning",
 "candidate_categories": [{{"category":"...","icon":"...","probability_percent":0,"evidence":"..."}}],
 "dataset_purpose": {{"summary":"...","details":["..."],"target_audience":"..."}},
 "practical_applications": ["..."],
 "executive_summary": "professional plain-English overview",
 "column_dictionary": [{{
   "column_name":"EXACT original header",
   "display_name":"Readable title",
   "suggested_field_name":"Suggested name or same as original",
   "field_classification":"Identifier|Category|Metric|Date|Financial|Location|Contact|Text|Other|Unclassified / Ambiguous",
   "simple_type":"Calendar Date|Money / Currency|Number|Category / Group|Unique Code / ID|Measurement / Metric|Text / Description|Contact Information|Location|Unknown",
   "type_icon":"emoji",
   "description":"What this field actually means, in easy professional English",
   "business_purpose":"Why this information is collected and what it represents",
   "business_value":"Why this field matters",
   "how_to_use":"Practical, safe way to use this field",
   "data_type":"Observed pandas dtype if provided",
   "sample_values":[],
   "completeness_pct":0,
   "unique_values":0,
   "relationships":["Only evidence-supported relationships"],
   "ai_confidence":0,
   "reasoning_evidence":"Which header/value/statistical evidence supports this interpretation",
   "status_badge":"..."
 }}],
 "data_readiness": {{"score":0,"status":"Ready for Analysis|Needs Minor Cleaning|Requires Review","recommendation":"..."}}
}}

Every supplied column must appear exactly once. Use short but specific explanations; avoid generic filler."""

    ai_result = None
    provider_name = ""
    if provider in {"openai", "auto"} and is_valid_openai_key(AI_CONFIG.get("openai_api_key", "")):
        ai_result = call_openai_api(user_prompt, system_prompt, timeout=25)
        if ai_result:
            provider_name = f"OpenAI ({AI_CONFIG['openai_model']})"
    if not ai_result and provider in {"gemini", "auto"} and is_valid_gemini_key(AI_CONFIG.get("gemini_api_key", "")):
        ai_result = call_gemini_api(user_prompt, system_prompt, timeout=35)
        if ai_result:
            provider_name = f"Google Gemini ({AI_CONFIG['gemini_model']})"

    if not isinstance(ai_result, dict):
        fallback["analysis_mode"] = "evidence_based_fallback"
        fallback["domain_explanation"] = (fallback.get("domain_explanation", "") + " AI provider was unavailable; field meanings are conservative inferences from observed values and data types.").strip()
        result = fallback
    else:
        result = ai_result
        result["provider_used"] = provider_name
        result["analysis_mode"] = "llm_contextual_analysis"

    # Reconcile AI text with measured source facts; no invented missingness or sample values.
    source_cols = {c["name"]: c for c in summary.get("columns", [])}
    ai_cols = {str(c.get("column_name")): c for c in result.get("column_dictionary", []) if isinstance(c, dict)}
    final_dictionary = []
    fallback_by_name = {}
    for name, source in source_cols.items():
        fallback_card = generate_plain_english_column_card(source, result.get("primary_domain", "Uncertain / Mixed Dataset"))
        fallback_by_name[name] = fallback_card
        base = dict(fallback_card)
        ai_col = ai_cols.get(name, {})
        if ai_col:
            for key in ("display_name", "suggested_field_name", "field_classification", "simple_type", "description", "business_purpose", "business_value", "how_to_use", "relationships", "reasoning_evidence"):
                value = ai_col.get(key)
                if value not in (None, "", []):
                    base[key] = value
            if ai_col.get("type_icon"):
                base["type_icon"] = ai_col["type_icon"]
            # LLM-provided confidence is not treated as a measured probability;
            # final confidence is computed below from the observed evidence.
        # Deterministic structural evidence takes precedence over unsupported LLM guesses.
        if int(source.get("non_null_count", 0) or 0) == 0 or source.get("multi_select_signal") or (
            any(token in name.lower() for token in ("satisfaction", "satisfied", "likert")) and source.get("raw_type") == "numeric"
        ):
            for key in ("field_classification", "simple_type", "description", "business_value", "business_purpose", "how_to_use", "ai_confidence", "reasoning_evidence"):
                base[key] = fallback_card.get(key)
        total_rows = max(int(summary.get("total_rows", 0) or 0), 1)
        non_null = int(source.get("non_null_count", 0) or 0)
        coverage_score = 100.0 * non_null / total_rows
        header_name = str(name).strip().lower()
        header_score = 25.0 if header_name.startswith("unnamed") or header_name.startswith("column_") else 100.0
        sample_score = 100.0 if source.get("sample_values") else 0.0
        semantic_score = float(fallback_card.get("ai_confidence", 0) or 0)
        if non_null == 0:
            evidence_confidence = 0
        else:
            evidence_confidence = round(0.55 * semantic_score + 0.20 * coverage_score + 0.15 * header_score + 0.10 * sample_score)
            if non_null < 5:
                evidence_confidence = min(evidence_confidence, 65)
        base["ai_confidence"] = int(max(0, min(100, evidence_confidence)))
        base["confidence_evidence"] = {
            "semantic_prior": round(semantic_score, 1),
            "observed_coverage_pct": round(coverage_score, 1),
            "header_evidence_score": round(header_score, 1),
            "sample_evidence_score": round(sample_score, 1),
            "method": "Heuristic evidence index; not a statistical probability."
        }
        base["column_name"] = name
        base["data_type"] = source.get("pandas_dtype", source.get("raw_type"))
        base["sample_values"] = source.get("sample_values", [])[:5]
        base["unique_values"] = int(source.get("unique_count", 0))
        base["completeness_pct"] = round(100 - float(source.get("missing_pct", 0)), 1)
        base["quality"] = {
            "missing_count": int(source.get("missing_count", 0)),
            "missing_pct": float(source.get("missing_pct", 0)),
            "non_null_count": int(source.get("non_null_count", 0)),
            "unique_count": int(source.get("unique_count", 0)),
            "duplicate_values_count": max(0, int(source.get("non_null_count", 0)) - int(source.get("unique_count", 0))),
            "numeric_range": source.get("numeric_stats"),
        }
        base["status_badge"] = "100% Filled" if source.get("missing_pct", 0) == 0 else f"{source.get('missing_pct', 0)}% Missing"
        if not base.get("relationships"):
            related = []
            for relation in summary.get("numeric_relationships", []):
                if name in {relation.get("column_a"), relation.get("column_b")}:
                    other = relation.get("column_b") if relation.get("column_a") == name else relation.get("column_a")
                    related.append(f"{other} has a measured correlation of {relation.get('correlation')} with this field (association only, not causation).")
            base["relationships"] = related
        final_dictionary.append(base)

    # LLMs sometimes repeat generic prose across multiple fields. Detect exact repeated
    # narratives and replace only those repeated pieces with the per-column evidence fallback.
    for narrative_key in ("description", "business_value", "business_purpose", "how_to_use"):
        normalized = [re.sub(r"\s+", " ", str(card.get(narrative_key, "")).strip().lower()) for card in final_dictionary]
        repeated = {value for value, count in Counter(normalized).items() if value and count > 1}
        if repeated:
            for card in final_dictionary:
                value = re.sub(r"\s+", " ", str(card.get(narrative_key, "")).strip().lower())
                if value in repeated:
                    fallback_value = fallback_by_name.get(card["column_name"], {}).get(narrative_key)
                    if fallback_value:
                        card[narrative_key] = fallback_value
                        card["ai_confidence"] = min(int(card.get("ai_confidence", 50)), 70)
                        card["reasoning_evidence"] = str(fallback_by_name.get(card["column_name"], {}).get("reasoning_evidence", "Explanation grounded in this column's observed values and metadata."))

    result["column_dictionary"] = final_dictionary
    result["confidence_method"] = {
        "description": "Interpretation confidence is a heuristic evidence index, not a probability.",
        "components": {"semantic_prior": 0.55, "observed_coverage": 0.20, "header_evidence": 0.15, "sample_evidence": 0.10},
        "low_sample_rule": "Columns with fewer than five observed values are capped at 65; fully empty columns receive 0."
    }
    result.setdefault("primary_domain", "Uncertain / Mixed Dataset")
    result.setdefault("domain_icon", "📊")
    result.setdefault("sub_domain", "Dataset context requires review")
    result.setdefault("confidence_score", 0)
    result.setdefault("confidence_level", "Low")
    result.setdefault("is_uncertain", True)
    result.setdefault("domain_explanation", "The available evidence is insufficient for a reliable domain classification.")
    result.setdefault("dataset_purpose", {"summary": "Purpose requires confirmation from the dataset owner.", "details": [], "target_audience": "To be confirmed"})
    result.setdefault("practical_applications", [])
    result.setdefault("executive_summary", f"The uploaded dataset contains {summary['total_rows']:,} rows and {summary['total_columns']} columns. Review the field dictionary below to understand the observed information.")
    result["dataset_profile"] = {
        "rows": summary["total_rows"],
        "columns": summary["total_columns"],
        "duplicate_rows": summary["duplicate_row_count"],
        "numeric_relationships": summary["numeric_relationships"],
    }
    return result

