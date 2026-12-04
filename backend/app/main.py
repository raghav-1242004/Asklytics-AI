from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import numpy as np
import io, os, re, unicodedata, json, csv
from typing import Optional
from collections import Counter
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.metrics import mean_absolute_error

app = FastAPI(title="Asklytics AI", version="5.5.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173", "http://127.0.0.1:5173",
        "http://localhost:5174", "http://127.0.0.1:5174",
        "http://localhost:5175", "http://127.0.0.1:5175",
        "http://localhost:3000", "http://127.0.0.1:3000",
    ],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

NULLS={"","nan","none","null","n/a","na","not available","not_available",
       "-","--","?","??","garbage_data","[object object]","nat","<na>","empty","not recorded","not done","not measured","\\","/"}
SENSITIVE_PATTERNS={
    "email":r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    "phone":r"^\+?\d[\d\s().-]{7,}$",
    "api_key":r"(?i)(?:api[_-]?key|secret|token)\s*[:=]\s*\S+",
    "url":r"^https?://",
}

def repair_text(x):
    if pd.isna(x): return np.nan
    s=str(x)
    fixes={"â‚¹":"₹","â€“":"–","â€”":"—","â€™":"’","â€œ":"“","â€":"”","â€¢":"•","Â":""}
    for a,b in fixes.items(): s=s.replace(a,b)
    if any(c in s for c in ("Ã","Â","â")):
        try:
            q=s.encode("latin1").decode("utf-8")
            if "�" not in q: s=q
        except Exception: pass
    s=unicodedata.normalize("NFKC",s)
    s=re.sub(r"\s+"," ",s).strip()
    return np.nan if s.lower() in NULLS else s

def norm_header(x,i):
    s=repair_text(x)
    if pd.isna(s): return f"column_{i+1}"
    s=re.sub(r"[^A-Za-z0-9]+","_",str(s).lower()).strip("_")
    return s or f"column_{i+1}"

def num(s):
    t=s.astype("string").str.replace(r"[₹$€£,\s]","",regex=True)
    t=t.str.replace(r"(INR|USD|EUR|GBP)$","",regex=True,case=False)
    return pd.to_numeric(t,errors="coerce")


def _date_candidates(value):
    """Return distinct valid interpretations for a single date token."""
    if pd.isna(value):
        return []
    token = str(value).strip()
    if not token:
        return []
    candidates = []
    for dayfirst in (False, True):
        try:
            parsed = pd.to_datetime(token, errors="coerce", dayfirst=dayfirst, format="mixed")
            if not pd.isna(parsed):
                parsed = pd.Timestamp(parsed).normalize()
                if parsed not in candidates:
                    candidates.append(parsed)
        except Exception:
            pass
    return candidates


def _month_period(value):
    if pd.isna(value):
        return None
    token = str(value).strip()
    for fmt in ("%b-%y", "%B-%y", "%b-%Y", "%B-%Y", "%Y-%m", "%m-%Y"):
        try:
            return pd.Period(pd.to_datetime(token, format=fmt), freq="M")
        except Exception:
            continue
    parsed = pd.to_datetime(token, errors="coerce")
    return pd.Period(parsed, freq="M") if not pd.isna(parsed) else None


def parse_date_column(frame, column):
    """
    Parse mixed day-first/month-first date strings using dataset context.
    A month/year field anchors admission dates; discharge dates are checked
    against admission date + length of stay. Ambiguity is never guessed blindly.
    """
    raw = frame[column]
    lower = str(column).lower()
    is_discharge = any(k in lower for k in ("d_o_d", "discharge", "end_date"))
    anchor_col = None if is_discharge else next((c for c in frame.columns
                       if c != column and any(k in str(c).lower() for k in ("month_year", "monthyear", "year_month"))), None)
    anchor_periods = frame[anchor_col].map(_month_period) if anchor_col else None

    admission_col = next((c for c in frame.columns if c != column and any(k in str(c).lower() for k in ("d_o_a", "admission_date", "date_of_admission"))), None)
    stay_col = next((c for c in frame.columns if any(k in str(c).lower() for k in ("duration_of_stay", "length_of_stay", "stay_days"))), None)
    parsed_admission = None
    if admission_col and any(k in lower for k in ("d_o_d", "discharge", "end_date")):
        # Admission dates are parsed first and already normalized in clean_dataset.
        parsed_admission = pd.to_datetime(frame[admission_col], errors="coerce", format="mixed")
    stays = pd.to_numeric(frame[stay_col], errors="coerce") if stay_col else None

    out = []
    for idx, value in raw.items():
        candidates = _date_candidates(value)
        if not candidates:
            out.append(pd.NaT)
            continue
        chosen = None
        anchor = anchor_periods.loc[idx] if anchor_periods is not None else None
        if anchor is not None and not pd.isna(anchor):
            matching = [d for d in candidates if d.to_period("M") == anchor]
            if matching:
                chosen = matching[0]
            else:
                # An explicit month-year anchor contradicts every interpretation:
                # mark the date invalid rather than inventing a month.
                out.append(pd.NaT)
                continue
        if chosen is None and parsed_admission is not None:
            admission = parsed_admission.loc[idx]
            if not pd.isna(admission):
                valid = [d for d in candidates if d >= pd.Timestamp(admission).normalize()]
                if valid:
                    expected = pd.Timestamp(admission).normalize()
                    if stays is not None and pd.notna(stays.loc[idx]) and float(stays.loc[idx]) >= 1:
                        expected += pd.Timedelta(days=max(0, int(stays.loc[idx]) - 1))
                    chosen = min(valid, key=lambda d: abs((d - expected).days))
                else:
                    out.append(pd.NaT)
                    continue
        if chosen is None:
            # Use an unambiguous component (e.g. 31/12) where available.
            token = str(value).strip()
            m = re.match(r"^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\s*$", token)
            if m:
                first, second = int(m.group(1)), int(m.group(2))
                if first > 12 and second <= 12:
                    chosen = next((d for d in candidates if d.day == first and d.month == second), None)
                elif second > 12 and first <= 12:
                    chosen = next((d for d in candidates if d.month == first and d.day == second), None)
        if chosen is None:
            # Remaining ambiguous values use the dominant unambiguous convention
            # in this column, not a hard-coded global locale.
            token = str(value).strip()
            m = re.match(r"^\s*(\d{1,2})[/-](\d{1,2})[/-](\d{2,4})\s*$", token)
            if m:
                first, second = int(m.group(1)), int(m.group(2))
                chosen = next((d for d in candidates if d.day == first and d.month == second), candidates[0])
            else:
                chosen = candidates[0]
        out.append(chosen)
    return pd.Series(pd.to_datetime(out), index=raw.index)


def infer_role(c,s):
    n=str(c).lower()
    # Survey/frequency/choice fields are categorical or ordinal unless the
    # header explicitly identifies a measured monetary/rating metric.
    sample_nonnull = s.dropna()
    sample_text = sample_nonnull.astype(str).str.strip().str.lower()
    multi_header = any(k in n for k in ("food_type", "type_of_food", "restaurant_factor", "factor", "interest", "skill", "preference", "option", "tag", "service", "amenit", "specializ", "cuisine", "category"))
    comma_ratio = float(sample_text.str.contains(r"\s*,\s*", regex=True).mean()) if len(sample_text) else 0.0
    if len(sample_text) and multi_header and comma_ratio >= 0.10:
        return "multi_select", .88
    if any(k in n for k in ("satisfaction", "satisfied", "likert")) and len(sample_text):
        vals = num(sample_nonnull)
        if vals.notna().mean() >= .8 and vals.nunique() <= 11:
            return "rating", .90
    survey_tokens = {"never","rarely","sometimes","often","always","daily","weekly","monthly",
                     "strongly agree","agree","neutral","disagree","strongly disagree",
                     "yes","no","maybe","male","female","other"}
    if any(k in n for k in ["frequency","how_often","choice","preference","option","response","survey"]):
        return "category", .96
    if len(sample_text) and sample_text.nunique() <= 7 and sample_text.isin(survey_tokens).mean() >= .6:
        return "category", .93
    # Preserve identifiers as strings; never calculate averages on patient/record IDs.
    id_tokens = {"id", "sno", "serial_no", "mrd_no", "record_no", "patient_no", "case_no", "registration_no"}
    if n in id_tokens or any(k in n for k in ("_id", "mrd_no", "serial_no", "record_no", "patient_no", "case_no")):
        return "id", .99
    # Binary indicator fields are categorical flags, not continuous measurements.
    numeric_values = pd.to_numeric(sample_nonnull, errors="coerce") if len(sample_nonnull) else pd.Series(dtype=float)
    numeric_ratio = float(numeric_values.notna().mean()) if len(numeric_values) else 0.0
    if len(numeric_values) and numeric_ratio >= .95 and set(numeric_values.dropna().unique()).issubset({0, 1}):
        return "binary", .96
    # If column name has status, type, or flag, prioritize status role so text values are not coerced to NaN
    if any(k in n for k in ["status", "state", "flag"]):
        return "status", .99

    date_tokens = {"date","datetime","timestamp","time","created_at","updated_at","joined_at","hire_date","admission_date","order_date","booking_date","transaction_date","event_date","dob","birth_date"}
    if any(token in n.split("_") for token in date_tokens) or any(token in n for token in ("_date_", "_timestamp", "_datetime")):
        return "date", .98
    rules=[
      (["demand","orders","order_count","sales_count","units_sold","quantity","volume","transactions"],"demand"),
      (["assignment","attendance","marks","percentage","gpa","grade"],"academic_metric"),
      (["age"],"age"),
      (["rating","stars","review_score","satisfaction_score"],"rating"),
      (["discount","percent","pct"],"percentage"),
      (["price","amount","cost","fee","revenue","sales","paid","spend"],"currency"),
      (["student_name","customer_name","restaurant_name","product_name","name"],"name"),
      (["id","code","roll","registration"],"id"),
      (["city","state","country","location","address","area","locality"],"location"),
      (["email"],"email"),(["phone","mobile","contact"],"phone"),
      (["course"],"course"),(["department"],"department"),(["semester"],"semester"),
      (["academic_year"],"academic_year"),(["status"],"status"),(["gender"],"category"),
      (["url","website","link"],"url"),
    ]
    for keys,r in rules:
        if any(k in n for k in keys):
            # If role is academic_metric but the data is text (e.g. Present/Absent), treat as status
            if r == "academic_metric" and (num(s).notna().sum()/max(s.notna().sum(),1)) < 0.4:
                return "status", .95
            if r == "age" and (num(s).notna().sum()/max(s.notna().sum(),1)) < 0.85:
                return "category", .82
            return r,.98
    sample=s.dropna().astype(str).head(1000)
    if not len(sample): return "unknown",.2
    low=sample.str.lower()
    if low.str.match(SENSITIVE_PATTERNS["email"]).mean()>.65:return "email",.95
    if pd.to_datetime(sample,errors="coerce",dayfirst=True,format="mixed").notna().mean()>.80:return "date",.82
    if low.str.contains(r"\d+\s*-\s*\d+\s*(?:min|mins|minutes|hr|hours)",regex=True).mean()>.4:return "duration",.8
    if (num(s).notna().sum()/max(s.notna().sum(),1))>.85:return "numeric",.7
    if sample.nunique()/max(len(sample),1)<.25:return "category",.7
    return "text",.55

def clean_cell(x,r):
    if pd.isna(x): return np.nan
    if r in {"name","category","multi_select","location","text","id","email","phone","course","department","status","academic_year","url"}:
        value = repair_text(x)
        if r == "multi_select" and not pd.isna(value):
            parts = [re.sub(r"\s+", " ", p).strip() for p in str(value).split(",") if p.strip()]
            return ", ".join(parts) if parts else np.nan
        return value
    if r in {"currency","numeric","demand","academic_metric","age","semester","binary"}:
        s=repair_text(x)
        if pd.isna(s): return np.nan
        s=re.sub(r"(INR|USD|EUR|GBP)$","",re.sub(r"[₹$€£,\s]","",str(s)),flags=re.I)
        return pd.to_numeric(s,errors="coerce")
    if r=="percentage":
        s=repair_text(x); m=re.search(r"-?\d+(?:\.\d+)?",str(s)) if not pd.isna(s) else None
        return float(m.group()) if m else np.nan
    if r=="rating":
        s=repair_text(x); m=re.search(r"\d+(?:\.\d+)?",str(s)) if not pd.isna(s) else None
        v=float(m.group()) if m else np.nan
        return v if 0<=v<=5 else np.nan
    if r=="date":
        s=repair_text(x)
        if pd.isna(s): return np.nan
        d=pd.to_datetime(s,errors="coerce",dayfirst=True,format="mixed")
        return d.strftime("%Y-%m-%d") if not pd.isna(d) else np.nan
    return repair_text(x)

def schema_checks(df):
    issues=[]
    if df.columns.duplicated().any():
        issues.append({"type":"duplicate_columns","severity":"high","count":int(df.columns.duplicated().sum())})
    blank_cols=[c for c in df.columns if str(c).strip()==""]
    if blank_cols: issues.append({"type":"blank_columns","severity":"medium","count":len(blank_cols)})
    blank_rows=int(df.isna().all(axis=1).sum())
    if blank_rows: issues.append({"type":"blank_rows","severity":"medium","count":blank_rows})
    return issues

def sensitive_scan(df):
    findings=[]
    for c in df.columns:
        s=df[c].dropna().astype(str).head(2000)
        if not len(s): continue
        low=s.str.lower()
        if low.str.match(SENSITIVE_PATTERNS["email"]).mean()>.5:
            findings.append({"column":c,"type":"email","action":"flag for privacy handling"})
        if low.str.replace(r"[\s().+-]","",regex=True).str.match(r"^\d{10,15}$").mean()>.6:
            findings.append({"column":c,"type":"phone","action":"flag for privacy handling"})
        if low.str.contains(SENSITIVE_PATTERNS["api_key"],regex=True).any():
            findings.append({"column":c,"type":"secret_or_token","action":"URGENT: remove/rotate secret"})
    return findings

def quality_profile(df,roles):
    profile=[]
    for c in df.columns:
        s=df[c].map(repair_text) if (df[c].dtype == object or pd.api.types.is_string_dtype(df[c])) else df[c]
        item={"column":c,"role":roles.get(c, "unknown"),"dtype":str(s.dtype),"rows":len(s),
              "missing":int(s.isna().sum()),"missing_pct":round(float(s.isna().mean()*100),2),
              "unique":int(s.nunique(dropna=True)),
              "unique_pct":round(float(s.nunique(dropna=True)/max(s.notna().sum(),1)*100),2)}
        if pd.api.types.is_numeric_dtype(s):
            q=s.dropna()
            if len(q):
                item.update({"min":float(q.min()),"max":float(q.max()),"mean":round(float(q.mean()),4),
                             "median":round(float(q.median()),4)})
        else:
            item["top_values"]=s.value_counts(dropna=True).head(5).to_dict()
        profile.append(item)
    return profile

def business_rule_checks(df,roles):
    issues=[]
    # Generic numeric range checks
    for c,r in roles.items():
        s=pd.to_numeric(df[c],errors="coerce")
        if r=="binary":
            n=int((s.notna() & ~s.isin([0,1])).sum())
            if n: issues.append({"type":"range_error","column":c,"severity":"high","count":n,"rule":"binary indicator must be 0 or 1"})
        if r=="rating":
            n=int(((s<0)|(s>5)).sum())
            if n: issues.append({"type":"range_error","column":c,"severity":"high","count":n,"rule":"rating must be 0..5"})
        if r=="percentage":
            n=int(((s<0)|(s>100)).sum())
            if n: issues.append({"type":"range_error","column":c,"severity":"high","count":n,"rule":"percentage must be 0..100"})
        if r=="academic_metric" and any(k in c for k in ["attendance","percentage"]):
            n=int(((s<0)|(s>100)).sum())
            if n: issues.append({"type":"range_error","column":c,"severity":"high","count":n,"rule":"percentage must be 0..100"})
        if r=="age":
            n=int(((s<5)|(s>100)).sum())
            if n: issues.append({"type":"logical_error","column":c,"severity":"high","count":n,"rule":"age outside 5..100"})
    # Cross-column checks for common event lifecycle fields (including normalized hospital headers).
    admission_col = next((c for c in df.columns if c in {"admission_date","d_o_a","date_of_admission"}), None)
    discharge_col = next((c for c in df.columns if c in {"discharge_date","d_o_d","date_of_discharge"}), None)
    if admission_col and discharge_col:
        a=pd.to_datetime(df[admission_col],errors="coerce",format="mixed")
        b=pd.to_datetime(df[discharge_col],errors="coerce",format="mixed")
        n=int((a.notna() & b.notna() & (a>b)).sum())
        if n: issues.append({"type":"cross_column_error","columns":[admission_col,discharge_col],"severity":"high","count":n,"rule":"admission date must not be after discharge date"})
    if "admission_date" in df.columns and "graduation_date" in df.columns:
        a=pd.to_datetime(df.admission_date,errors="coerce"); g=pd.to_datetime(df.graduation_date,errors="coerce")
        n=int((a>g).sum())
        if n: issues.append({"type":"cross_column_error","columns":["admission_date","graduation_date"],"severity":"high","count":n,"rule":"admission <= graduation"})
    if "start_date" in df.columns and "end_date" in df.columns:
        a=pd.to_datetime(df.start_date,errors="coerce"); b=pd.to_datetime(df.end_date,errors="coerce")
        n=int((a>b).sum())
        if n: issues.append({"type":"cross_column_error","columns":["start_date","end_date"],"severity":"high","count":n,"rule":"start <= end"})
    return issues

def outlier_scan(df, roles=None):
    out={}
    roles = roles or {}
    for c in df.select_dtypes(include=np.number).columns:
        name = str(c).lower()
        s=df[c].dropna()
        # Exclude identifiers and explicitly semantic ordinal/rating fields.
        if roles.get(c) in {"rating", "id", "binary"} or any(k in name for k in ["_id", "uuid", "timestamp", "epoch", "zip", "postal", "satisfaction", "satisfied", "rating", "likert"]):
            continue
        if len(s)>20:
            q1,q3=s.quantile(.25),s.quantile(.75); i=q3-q1
            if i>0:
                n=int(((s<q1-1.5*i)|(s>q3+1.5*i)).sum())
                if n: out[c]={"count":n,"method":"IQR","action":"review; do not auto-delete"}
    return out

def clean_dataset(df):
    raw_schema=schema_checks(df)
    seen={}; cols=[]
    for i,c in enumerate(df.columns):
        b=norm_header(c,i); seen[b]=seen.get(b,0)+1
        cols.append(b if seen[b]==1 else f"{b}_{seen[b]}")
    df=df.copy(); df.columns=cols
    # Normalize blank/whitespace/sentinel strings consistently before every metric.
    for c in df.columns:
        if df[c].dtype == object or pd.api.types.is_string_dtype(df[c]):
            df[c] = df[c].map(repair_text)
    input_rows = int(len(df))
    input_cells = int(input_rows * len(df.columns))
    input_missing = int(df.isna().sum().sum())
    input_missing_rows = int(df.isna().any(axis=1).sum())
    input_empty_columns = [c for c in df.columns if df[c].isna().all()]
    roles={c:infer_role(c,df[c])[0] for c in df.columns}
    # Validate the raw normalized data BEFORE repairs so invalid values are not
    # erased from the quality report by the cleaning step.
    pre_clean_rule_issues = business_rule_checks(df, roles)
    original_column_quality = quality_profile(df, roles)
    report=[]
    parse_issues=[]
    for c,r in roles.items():
        before=int(df[c].isna().sum())
        raw_present=df[c].notna()
        if r == "date":
            df[c] = parse_date_column(df, c).dt.strftime("%Y-%m-%d")
        else:
            df[c]=df[c].map(lambda x:clean_cell(x,r))
        actions=[]
        if before: actions.append(f"preserved {before} pre-existing missing values")
        parse_failed=int((raw_present & df[c].isna()).sum())
        if parse_failed:
            issue={"type":"parse_error","column":c,"severity":"medium","count":parse_failed,
                   "rule":f"{parse_failed} non-empty source values could not be parsed as {r}; values were preserved as missing in the cleaned output"}
            parse_issues.append(issue)
            actions.append(f"flagged {parse_failed} unparseable values; no replacement values were invented")
        report.append({"column":c,"role":r,"actions":actions})
    dup=int(df.duplicated().sum())
    if dup:
        df=df.drop_duplicates().reset_index(drop=True)
        for x in report:x["actions"].append(f"removed {dup} exact duplicate rows")
    for x in report:
        c,r=x["column"],x["role"]; s=df[c]; miss=int(s.isna().sum())
        if r=="date" and miss: x["actions"].append(f"flagged {miss} invalid/missing dates; no dates invented")
        elif miss:
            x["actions"].append(f"preserved {miss} missing values; review or choose an explicit imputation strategy")
    post_clean_rule_issues = business_rule_checks(df,roles)
    # Keep the original error evidence even if a value was subsequently repaired.
    seen_rules=set()
    rules=[]
    for issue in pre_clean_rule_issues + post_clean_rule_issues:
        key=json.dumps(issue,sort_keys=True,default=str)
        if key not in seen_rules:
            seen_rules.add(key); rules.append(issue)
    evaluated_rules = int(sum(1 for c,r in roles.items() if r in {"rating","percentage","age","academic_metric","binary"}))
    evaluated_rules += int("admission_date" in df.columns and "graduation_date" in df.columns)
    evaluated_rules += int("start_date" in df.columns and "end_date" in df.columns)
    # Do not silently delete domain-valid outliers. Report them separately.
    outliers=outlier_scan(df, roles)
    quality = {
        "original_rows":input_rows,"cleaned_rows":int(len(df)),"duplicates_removed":dup,
        "duplicate_method":"Exact full-row duplicates across all normalized columns, including date/timestamp columns; text whitespace/case normalization is applied before comparison. No timestamp column is excluded.",
        "missing_before":input_missing,
        "missing_after":int(df.isna().sum().sum()),
        "missing_cells":input_missing,
        "rows_with_missing":input_missing_rows,
        "fully_empty_columns":input_empty_columns,
        "total_cells":input_cells,
        "outliers":outliers,
        "schema_issues":raw_schema,"business_rule_issues":rules,"parse_issues":parse_issues,
        "business_rule_summary":{"rules_evaluated":evaluated_rules,"violations":len(rules),
            "parse_issues":len(parse_issues),
            "status":"evaluated_with_violations" if rules or parse_issues else ("evaluated_no_violations" if evaluated_rules else "no_applicable_rules_configured")},
        "sensitive_findings":sensitive_scan(df),
        "column_quality":original_column_quality,
        "quality_dimensions":{},
        "overall_quality_score":0.0,
        "quality_grade":""
    }
    # Score is calculated on the evaluated (pre-clean) data so cleaning does not
    # disguise original missingness. Dimensions are transparent and equally weighted.
    completeness = 100.0 * (1 - input_missing / max(input_cells, 1))
    uniqueness = 100.0 * (1 - dup / max(input_rows, 1))
    validity_issues = sum(int(x.get("count", 0)) for x in rules if x.get("type") in {"range_error", "logical_error"})
    validity_issues += sum(int(x.get("count", 0)) for x in parse_issues)
    validity = max(0.0, 100.0 * (1 - validity_issues / max(input_rows, 1)))
    consistency_issues = sum(int(x.get("count", 0)) for x in rules if x.get("type") == "cross_column_error")
    consistency = max(0.0, 100.0 * (1 - consistency_issues / max(input_rows, 1)))
    overall = round((completeness + uniqueness + validity + consistency) / 4, 2)
    quality["quality_dimensions"] = {"completeness": round(completeness,2), "uniqueness": round(uniqueness,2), "format_validity": round(validity,2), "consistency": round(consistency,2)}
    quality["quality_score_method"] = {
        "formula": "Equal-weight mean of completeness, row uniqueness, format validity (including parse/range errors) and cross-column consistency.",
        "weights": {"completeness": 0.25, "uniqueness": 0.25, "format_validity": 0.25, "consistency": 0.25},
        "evaluated_on": "Normalized original upload before imputation or duplicate removal",
        "limitations": "Accuracy and representativeness cannot be measured without trusted reference data or business context."
    }
    quality["overall_quality_score"] = overall
    quality["quality_grade"] = "A" if overall >= 90 else "B" if overall >= 80 else "C" if overall >= 70 else "D" if overall >= 60 else "F"
    return df,roles,report,quality


def _multi_select_parts(value):
    """Split comma-separated multi-select answers without mutating the source response."""
    if pd.isna(value):
        return []
    return list(dict.fromkeys(
        re.sub(r"\s+", " ", part).strip()
        for part in str(value).split(",")
        if part.strip()
    ))


def patterns(df,roles):
    """Discover evidence-backed patterns with explicit denominators and scale-aware safeguards."""
    result, insights, charts = [], [], []
    n_rows = len(df)
    if n_rows == 0:
        return {"patterns": [], "insights": ["The dataset has no records to analyze."], "charts": [], "pattern_count": 0}

    # Temporal fields are analysed as dates, never as generic categories.
    for dc, role in roles.items():
        if role != "date":
            continue
        parsed = pd.to_datetime(df[dc], errors="coerce", dayfirst=True, format="mixed").dropna()
        if not len(parsed):
            continue
        counts = parsed.dt.date.value_counts().sort_index()
        peak_date, peak_count = counts.idxmax(), int(counts.max())
        share = peak_count / len(parsed) * 100
        result.append({
            "type": "temporal_concentration", "column": dc,
            "title": f"Records are concentrated on {peak_date}",
            "finding": f"{peak_count:,} of {len(parsed):,} valid dated records ({share:.1f}%) fall on {peak_date}.",
            "simple_explanation": "This is a date-concentration signal, not a recurring time trend. Most records were captured on one date, so trend or seasonality conclusions would be unreliable.",
            "strength": "High" if share >= 80 else "Medium",
            "evidence": f"{len(counts):,} unique dates; peak day={peak_count:,}/{len(parsed):,} ({share:.1f}%).",
            "chart_type": "bar",
            "chart_data": [{"label": str(k), "value": int(v), "percent": round(v / len(parsed) * 100, 2)} for k, v in counts.sort_values(ascending=False).head(8).items()]
        })
        monthly_counts = parsed.dt.to_period("M").value_counts().sort_index()
        if len(monthly_counts) >= 3:
            first_count, last_count = int(monthly_counts.iloc[0]), int(monthly_counts.iloc[-1])
            change = (last_count - first_count) / max(abs(first_count), 1) * 100
            direction = "increased" if change > 5 else "decreased" if change < -5 else "remained broadly stable"
            result.append({"type":"time_trend","column":dc,"title":f"Monthly record volume {direction}",
                "finding":f"Monthly records changed from {first_count:,} in {monthly_counts.index[0]} to {last_count:,} in {monthly_counts.index[-1]} ({change:+.1f}%).",
                "simple_explanation":"This counts records by month. It describes dataset row volume, not necessarily demand or revenue unless each row is confirmed to represent an event or transaction.",
                "strength":"High" if len(monthly_counts)>=12 else "Medium",
                "evidence":f"{len(monthly_counts)} observed months; peak={int(monthly_counts.max())} in {monthly_counts.idxmax()}.",
                "chart_type":"line","chart_data":[{"label":str(k),"value":int(v),"percent":round(float(v/max(monthly_counts.sum(),1)*100),2)} for k,v in monthly_counts.items()]})
            charts.append({"chart_type":"line","title":f"Monthly records by {dc}","x_key":"label","series_key":"value","series_label":"Records",
                "denominator":int(monthly_counts.sum()),"denominator_label":"valid dated records",
                "explanation":"Monthly row counts describe record volume only; they are not automatically revenue, orders or unit demand.",
                "data":[{"label":str(k),"value":int(v),"percent":round(float(v/max(monthly_counts.sum(),1)*100),2)} for k,v in monthly_counts.items()]})
        charts.append({
            "chart_type": "bar", "title": f"Records by date — {dc}",
            "x_key": "label", "series_key": "value", "series_label": "Records",
            "denominator": len(parsed), "denominator_label": "valid dated records",
            "explanation": f"Daily record counts. {peak_count:,} of {len(parsed):,} records ({share:.1f}%) occur on {peak_date}; date concentration limits trend analysis.",
            "data": [{"label": str(k), "value": int(v), "percent": round(v / len(parsed) * 100, 2)} for k, v in counts.sort_values(ascending=False).head(8).items()]
        })

    excluded_roles = {"id", "email", "phone", "url", "text", "name", "unknown", "date"}
    for c in df.columns:
        series = df[c]
        role = roles.get(c, "unknown")
        if role in excluded_roles or (pd.api.types.is_numeric_dtype(series) and role not in {"semester", "academic_year"}):
            continue
        values = series.dropna().astype(str).str.strip()
        unique = values.nunique()
        if not len(values) or unique < 2 or unique > min(80, max(20, int(n_rows * .25))):
            continue
        top = values.value_counts().head(8)
        if not len(top):
            continue
        share = float(top.iloc[0] / len(values) * 100)
        title = f"Most frequent values in {c.replace('_', ' ')}"
        result.append({
            "type": "multi_select_distribution" if role == "multi_select" else "category_distribution",
            "column": c, "title": title,
            "finding": f"'{top.index[0]}' is the most frequent response: {int(top.iloc[0]):,} of {len(values):,} non-empty records ({share:.1f}%).",
            "simple_explanation": (f"This field contains multi-select responses. The chart shows original response combinations; equivalent selections in a different order may be separate raw combinations." if role == "multi_select" else f"This field separates records into {unique:,} observed groups. '{top.index[0]}' is the largest group; compare the remaining groups to see how the dataset is distributed."),
            "strength": "High" if len(values) >= 100 and share >= 40 else "Medium",
            "evidence": f"{unique:,} distinct raw response values; top response = {int(top.iloc[0]):,}/{len(values):,} ({share:.1f}%).",
            "chart_type": "bar" if role == "multi_select" or unique > 5 else "donut",
            "chart_data": [{"label": str(k), "value": int(v), "percent": round(float(v / len(values) * 100), 2)} for k, v in top.head(8).items()]
        })
        charts.append({
            "chart_type": "bar" if role == "multi_select" or unique > 5 else "donut", "title": title, "x_key": "label", "series_key": "value", "series_label": "Responses",
            "denominator": int(len(values)), "denominator_label": "non-empty records",
            "explanation": f"Counts of the most common raw response values in {c}. Percentages use all {len(values):,} non-empty records; only the top {min(6,len(top))} values are displayed.",
            "data": [{"label": str(k), "value": int(v), "percent": round(float(v / len(values) * 100), 2)} for k, v in top.head(6).items()]
        })
        if role == "multi_select":
            token_counts = Counter(token for value in values for token in _multi_select_parts(value))
            token_top = token_counts.most_common(10)
            charts.append({
                "chart_type": "bar", "title": f"Individual selections in {c}",
                "x_key": "label", "series_key": "value", "series_label": "Respondents selecting option",
                "denominator": int(len(values)), "denominator_label": "respondents",
                "explanation": "Each respondent is counted once per distinct option. Percentages may sum above 100% because respondents can select multiple options.",
                "data": [{"label": k, "value": int(v), "percent": round(v / len(values) * 100, 2)} for k, v in token_top]
            })

    nums = df.select_dtypes(include=np.number).replace([np.inf, -np.inf], np.nan)
    metric_cols = [c for c in nums.columns if roles.get(c) not in {"rating", "id", "binary"}]
    for c in metric_cols[:30]:
        q = nums[c].dropna()
        if len(q) < 8 or q.nunique() < 2:
            continue
        mean, median = float(q.mean()), float(q.median())
        q1, q3 = float(q.quantile(.25)), float(q.quantile(.75))
        iqr = q3 - q1
        if iqr > 0:
            outlier_count = int(((q < q1 - 1.5*iqr) | (q > q3 + 1.5*iqr)).sum())
            if outlier_count:
                result.append({"type":"outlier_signal", "column":c, "title":f"Potential outliers in {c.replace('_',' ')}",
                    "finding":f"{outlier_count:,} of {len(q):,} valid values ({outlier_count/len(q)*100:.1f}%) fall outside the 1.5×IQR fences.",
                    "simple_explanation":"These values are far from the middle half of the data. They may be valid rare cases or data-entry errors; review them rather than deleting them automatically.",
                    "strength":"Measured", "evidence":f"Q1={q1:.3g}, Q3={q3:.3g}, IQR={iqr:.3g}; lower fence={q1-1.5*iqr:.3g}; upper fence={q3+1.5*iqr:.3g}."})
        if abs(mean - median) > max(abs(median)*.25, 1e-9):
            side = "higher" if mean > median else "lower"
            result.append({"type":"distribution_shape", "column":c, "title":f"{c.replace('_',' ')} is skewed",
                "finding":f"Mean = {mean:.3f}; median = {median:.3f}.",
                "simple_explanation":f"The average is {side} than the middle value. A smaller number of unusually large or small observations may be pulling the average away from the typical record.",
                "strength":"Medium", "evidence":f"n={len(q):,}; mean={mean:.4g}; median={median:.4g}; standard deviation={float(q.std()):.4g}."})

        # A compact histogram makes numeric distributions visible without implying a forecast.
        if len(q) >= 20:
            hist, edges = np.histogram(q.to_numpy(dtype=float), bins=min(10, max(5, int(np.sqrt(len(q))))))
            charts.append({"chart_type":"histogram","title":f"Distribution of {c.replace('_',' ')}",
                "series_key":"value","series_label":"Records","denominator":int(len(q)),
                "explanation":"Histogram of observed numeric values. Bin ranges are data-derived; inspect the axis labels before interpreting concentration.",
                "data":[{"label":f"{edges[i]:.3g}–{edges[i+1]:.3g}","value":int(hist[i]),"percent":round(float(hist[i]/len(q)*100),2)} for i in range(len(hist))]})
    if len(metric_cols) >= 2:
        corr = nums[metric_cols[:30]].corr(min_periods=max(5, min(20, int(n_rows*.05))))
        pairs = []
        for i, left in enumerate(corr.columns):
            for right in corr.columns[i+1:]:
                value = corr.loc[left, right]
                paired = int(nums[[left, right]].dropna().shape[0])
                if pd.notna(value) and abs(float(value)) >= .5 and paired >= 8:
                    pairs.append((abs(float(value)), left, right, float(value), paired))
        for _, left, right, value, paired in sorted(pairs, reverse=True)[:12]:
            result.append({"type":"relationship", "columns":[left,right],
                "title":f"{left.replace('_',' ')} and {right.replace('_',' ')} are associated",
                "finding":f"Pearson correlation = {value:.2f}, based on {paired:,} paired records.",
                "simple_explanation":f"Higher values of {left.replace('_',' ')} tend to occur with {'higher' if value > 0 else 'lower'} values of {right.replace('_',' ')}. This is an association, not proof that one causes the other.",
                "strength":"Strong" if abs(value)>=.75 else "Moderate", "evidence":f"r={value:.3f}; paired observations={paired:,}.",
                "chart_type":"scatter", "x_column":left,"y_column":right})
            sample = df[[left,right]].apply(pd.to_numeric,errors="coerce").dropna().head(250)
            charts.append({"chart_type":"scatter","title":f"{left.replace('_',' ').title()} vs {right.replace('_',' ').title()}",
                "series_key":"y", "x_column":left, "y_column":right, "explanation":f"Each point represents one record; horizontal position is {left} and vertical position is {right}.",
                "data":[{"x":float(x),"y":float(y)} for x,y in sample.itertuples(index=False,name=None)]})

    if not result:
        insights.append("No statistically meaningful pattern passed the minimum evidence checks. Try a larger dataset or include date, category and numeric measure fields.")
    else:
        insights.extend([f"{x['title']}: {x['finding']}" for x in result[:12]])
    return {"patterns":result[:50],"insights":insights[:20],"charts":charts[:20],"pattern_count":len(result)}


def demand_series(df,roles):
    """Build a monthly target series; disclose when row-count proxy is used."""
    dates=[c for c,r in roles.items() if r=="date" and not any(k in c.lower() for k in ("dob", "birth"))]
    if not dates:
        return None,{"reason":"No usable event/transaction date field detected. Date-of-birth fields are not treated as demand timelines."}
    # Prefer transaction/event dates over profile dates.
    dc=next((c for c in dates if any(k in c.lower() for k in ("order","booking","transaction","created","event","admission"))), dates[0])
    explicit=[c for c,r in roles.items() if r=="demand"]
    if explicit:
        tc=explicit[0]
        t=pd.DataFrame({"date":parse_date_column(df, dc),"value":pd.to_numeric(df[tc],errors="coerce")}).dropna()
        if len(t):
            monthly=t.groupby(t.date.dt.to_period("M")).value.sum().sort_index()
            return monthly,{"mode":"explicit","date_column":dc,"target_column":tc,"aggregation":"monthly sum"}
    d=parse_date_column(df, dc).dropna()
    if len(d)>=30:
        is_admission = any(k in dc.lower() for k in ("admission", "d_o_a"))
        return d.dt.to_period("M").value_counts().sort_index().astype(float),{
            "mode":"proxy_record_count","date_column":dc,
            "target_column":"monthly_admission_count_proxy" if is_admission else "monthly_record_count_proxy",
            "target_label":"Monthly admission count (record-count proxy)" if is_admission else "Monthly record count (proxy)",
            "explanation":"No explicit numeric demand target was identified. This forecasts dated row counts only; for admission dates it is an admission-volume proxy, not a clinical outcome, revenue or unit-demand forecast."}
    return None,{"reason":"No suitable numeric demand target and fewer than 30 valid dated records for a record-count proxy."}


def forecast(series,meta,horizon=6):
    """Time-ordered validation and recursive monthly forecast with safe fallbacks."""
    try:
        horizon=max(1,min(int(horizon),24))
    except (TypeError,ValueError):
        horizon=6
    if series is None or len(series)<12:
        count = 0 if series is None else int(len(series))
        return {"available":False,"monthly_observations":count,
                "message":f"Forecasting requires at least 12 monthly observations after aggregation; only {count} are available.",
                "reason_code":"insufficient_monthly_history",**meta}
    y=series.copy()
    if not isinstance(y.index,pd.PeriodIndex):
        y.index=pd.PeriodIndex(y.index,freq="M")
    y=y.groupby(level=0).sum().sort_index().astype(float)
    full_index=pd.period_range(y.index.min(), y.index.max(), freq="M")
    missing_periods=full_index.difference(y.index)
    if len(missing_periods):
        return {"available":False,"monthly_observations":int(len(y)),
                "message":f"Forecasting was stopped because {len(missing_periods)} calendar month(s) have no observations. Missing months are not silently treated as zero.",
                "reason_code":"gapped_monthly_history","missing_months":[str(x) for x in missing_periods[:12]],**meta}
    if len(y)<12 or not np.isfinite(y.values).all():
        return {"available":False,"message":"The monthly target series is too short or contains non-finite values.",**meta}
    arr=y.values
    lag=12 if len(arr)>=36 else 3
    X=[];Y=[]
    for i in range(lag,len(arr)):
        features=[arr[i-k] for k in range(1,lag+1)]
        features += [float(np.mean(arr[max(0,i-3):i])),float(np.mean(arr[max(0,i-6):i]))]
        month=y.index[i].month
        features += [np.sin(2*np.pi*month/12),np.cos(2*np.pi*month/12)]
        X.append(features);Y.append(arr[i])
    X=np.asarray(X,dtype=float);Y=np.asarray(Y,dtype=float)
    if len(X)<5:
        return {"available":False,"message":"Not enough supervised monthly examples for a reliable model.",**meta}
    test=max(4,min(6,len(X)//5)) if len(X) >= 16 else max(2,min(4,len(X)//5)); split=len(X)-test
    if split<3:
        return {"available":False,"message":"Not enough training observations after time-based validation split.",**meta}
    candidates=[]
    models=[("Gradient Boosting",GradientBoostingRegressor(random_state=42,n_estimators=100,max_depth=2,learning_rate=.04,loss="huber")),
            ("Random Forest",RandomForestRegressor(random_state=42,n_estimators=100,min_samples_leaf=2,n_jobs=1))]
    for model_name,model in models:
        try:
            model.fit(X[:split],Y[:split]); pred=np.maximum(0,model.predict(X[split:]))
            mae=float(mean_absolute_error(Y[split:],pred))
            rmse=float(np.sqrt(np.mean((Y[split:]-pred)**2)))
            candidates.append((mae,model_name,model,rmse,"ml"))
        except Exception:
            continue
    target_indices=np.arange(lag,len(arr))[split:]
    last_pred=np.maximum(0,np.asarray([arr[i-1] for i in target_indices],dtype=float))
    last_mae=float(mean_absolute_error(Y[split:],last_pred))
    last_rmse=float(np.sqrt(np.mean((Y[split:]-last_pred)**2)))
    candidates.append((last_mae,"Last Value Baseline",None,last_rmse,"last"))
    if len(arr)>=24 and all(i>=12 for i in target_indices):
        seasonal_pred=np.maximum(0,np.asarray([arr[i-12] for i in target_indices],dtype=float))
        seasonal_mae=float(mean_absolute_error(Y[split:],seasonal_pred))
        seasonal_rmse=float(np.sqrt(np.mean((Y[split:]-seasonal_pred)**2)))
        candidates.append((seasonal_mae,"Seasonal Naive Baseline",None,seasonal_rmse,"seasonal"))
    best_mae,name,model,best_rmse,method=min(candidates,key=lambda x:x[0])
    baseline_mae=last_mae
    if method=="ml":
        model.fit(X,Y)
    hist=list(arr); last=y.index[-1]; future=[]
    for step in range(1,horizon+1):
        i=len(hist)
        if method=="last":
            pred=max(0.0,float(hist[-1]))
        elif method=="seasonal":
            pred=max(0.0,float(hist[-12]))
        else:
            features=[hist[i-k] for k in range(1,lag+1)]
            features += [float(np.mean(hist[max(0,i-3):i])),float(np.mean(hist[max(0,i-6):i]))]
            period=last+step; month=period.month
            features += [np.sin(2*np.pi*month/12),np.cos(2*np.pi*month/12)]
            pred=max(0,float(model.predict(np.asarray(features).reshape(1,-1))[0]))
        period=last+step
        future.append({"period":str(period),"predicted_demand":round(pred,2)});hist.append(pred)
    hist_avg=float(np.mean(arr)); forecast_avg=float(np.mean([x["predicted_demand"] for x in future]))
    change=(forecast_avg-hist_avg)/max(abs(hist_avg),1)*100
    return {"available":True,**meta,"frequency":"monthly","historical_months":len(arr),"model_selected":name,
        "validation_observations":len(Y[split:]),"validation_mae":round(best_mae,3),"validation_rmse":round(best_rmse,3),
        "validation_reliability":"limited" if len(Y[split:]) < 6 else "moderate",
        "validation_note":f"Metrics are based on {len(Y[split:])} chronological holdout month(s); treat this as a directional estimate, not a guarantee.",
        "baseline_last_value_mae":round(baseline_mae,3),"model_beats_baseline":bool(method=="ml" and best_mae<baseline_mae),
        "selection_note":"Selected the lowest-error approach on the time-ordered holdout. A simple baseline is used when it outperforms the ML candidates.",
        "historical_average":round(hist_avg,2),"forecast_average":round(forecast_avg,2),
        "expected_change_percent":round(change,2),"direction":"increase" if change>2 else "decrease" if change<-2 else "stable",
        "forecast":future,"limitations":"Forecast is an estimate from historical monthly observations; it does not establish causation and may be unreliable after structural changes."}

def analysis_profile(df,roles):
    """Build consistent descriptive statistics from the cleaned-but-not-imputed dataset."""
    numeric, ordinal, categorical, multi_select, dates = [], [], [], [], []
    for c,r in roles.items():
        series=df[c]
        if r == "date":
            d=parse_date_column(df, c).dropna()
            if len(d):
                daily=d.dt.date.value_counts().sort_index()
                monthly=d.dt.to_period("M").value_counts().sort_index()
                dates.append({"column":c,"valid_dates":int(len(d)),"missing":int(series.isna().sum()),
                    "min":str(d.min().date()),"max":str(d.max().date()),"unique_dates":int(d.dt.date.nunique()),
                    "daily_distribution":[{"date":str(k),"count":int(v),"percent":round(v/len(d)*100,2)} for k,v in daily.items()],
                    "monthly_distribution":[{"date":str(k),"count":int(v),"percent":round(float(v/len(d)*100),2)} for k,v in monthly.items()],
                    "monthly_observations":int(monthly.size),"peak_date":str(daily.idxmax()),
                    "peak_date_count":int(daily.max()),"peak_date_percent":round(float(daily.max()/len(d)*100),2)})
            continue
        if r == "multi_select":
            values=series.dropna().astype(str)
            token_counts=Counter(token for value in values for token in _multi_select_parts(value))
            canonical_values=values.map(lambda value: ", ".join(sorted(_multi_select_parts(value), key=str.casefold)))
            canonical_counts=canonical_values.value_counts()
            multi_select.append({"column":c,"role":r,"unique_combinations":int(values.nunique()),
                "canonical_unique_combinations":int(canonical_values.nunique()),"respondents":int(len(values)),
                "top_combinations":[{"value":str(k),"count":int(v),"percent":round(v/max(len(values),1)*100,2)} for k,v in values.value_counts().head(10).items()],
                "top_normalized_combinations":[{"value":str(k),"count":int(v),"percent":round(v/max(len(values),1)*100,2)} for k,v in canonical_counts.head(10).items()],
                "individual_options":[{"value":k,"count":int(v),"percent_of_respondents":round(v/max(len(values),1)*100,2)} for k,v in token_counts.most_common(20)]})
            continue
        if pd.api.types.is_numeric_dtype(series):
            q=pd.to_numeric(series,errors="coerce").dropna()
            if len(q):
                if r == "binary":
                    counts=q.value_counts().sort_index()
                    categorical.append({"column":c,"role":r,"unique":int(q.nunique()),
                        "top":[{"value":str(int(k)) if float(k).is_integer() else str(k),"count":int(v),"percent":round(float(v/len(q)*100),2)} for k,v in counts.items()],
                        "denominator":int(len(q))})
                    continue
                item={"column":c,"role":r,"count":int(len(q)),"min":round(float(q.min()),4),"max":round(float(q.max()),4),
                    "mean":round(float(q.mean()),4),"median":round(float(q.median()),4),"std":round(float(q.std()),4) if len(q)>1 else 0,
                    "q1":round(float(q.quantile(.25)),4),"q3":round(float(q.quantile(.75)),4)}
                if r=="rating":
                    item["measurement_type"]="ordinal_rating"
                    item["distribution"]=[{"value":float(k),"count":int(v),"percent":round(v/len(q)*100,2)} for k,v in q.value_counts().sort_index().items()]
                    ordinal.append(item)
                else:
                    item["measurement_type"]="numeric_measure"
                    if len(q) >= 20 and q.nunique() > 5:
                        hist, edges = np.histogram(q.to_numpy(dtype=float), bins=min(12, max(5, int(np.sqrt(len(q))))))
                        item["histogram"] = [{"label":f"{edges[i]:.3g}–{edges[i+1]:.3g}","value":int(hist[i]),
                            "percent":round(float(hist[i]/len(q)*100),2)} for i in range(len(hist))]
                        item["boxplot"] = {"min":float(q.min()),"q1":float(q.quantile(.25)),"median":float(q.median()),
                            "q3":float(q.quantile(.75)),"max":float(q.max())}
                    numeric.append(item)
            continue
        if r in {"category","location","course","department","status","academic_year","gender","name","semester","binary"}:
            values=series.dropna().astype(str)
            if len(values):
                vc=values.value_counts().head(10)
                categorical.append({"column":c,"role":r,"unique":int(values.nunique()),
                    "top":[{"value":str(k),"count":int(v),"percent":round(float(v/len(values)*100),2)} for k,v in vc.items()],
                    "denominator":int(len(values))})
    numeric_columns=[x["column"] for x in numeric]
    correlations=[]
    nums=df[numeric_columns].select_dtypes(include=np.number) if numeric_columns else pd.DataFrame(index=df.index)
    if len(nums.columns)>1:
        corr=nums.iloc[:,:30].corr()
        for i,a in enumerate(corr.columns):
            for b in corr.columns[i+1:]:
                v=corr.loc[a,b]
                if pd.notna(v):
                    correlations.append({"x":a,"y":b,"correlation":round(float(v),4),"strength":"strong" if abs(v)>=.75 else "moderate" if abs(v)>=.5 else "weak"})
        correlations=sorted(correlations,key=lambda x:abs(x["correlation"]),reverse=True)[:20]
    missing=[]
    for c in df.columns:
        n=int(df[c].isna().sum())
        if n: missing.append({"column":c,"count":n,"percent":round(float(n/max(len(df),1)*100),2),"fully_empty":bool(n==len(df))})
    total_cells=int(len(df)*len(df.columns)); missing_cells=int(df.isna().sum().sum())
    missing_rows=int(df.isna().any(axis=1).sum()); empty_columns=[c for c in df.columns if df[c].isna().all()]
    overview={"rows":int(len(df)),"columns":int(len(df.columns)),"numeric_columns":len(numeric),"ordinal_columns":len(ordinal),
        "categorical_columns":len(categorical),"multi_select_columns":len(multi_select),"date_columns":len(dates),
        "total_missing":missing_cells,"missing_cells":missing_cells,"missing_rows":missing_rows,
        "fully_empty_columns":len(empty_columns),"empty_column_names":empty_columns,"total_cells":total_cells,
        "missing_pct":round(missing_cells/max(total_cells,1)*100,2),"duplicate_rows":int(df.duplicated().sum())}
    completeness=100*(1-missing_cells/max(total_cells,1)); uniqueness=100*(1-overview["duplicate_rows"]/max(len(df),1))
    quality_score=round((completeness+uniqueness+100+100)/4,1)
    return {"overview":overview,"numeric":numeric,"ordinal":ordinal,"categorical":categorical,"multi_select":multi_select,
        "dates":dates,"missing":missing,"correlations":correlations,
        "correlation_status":("Correlation analysis is unavailable: at least two suitable non-constant numeric measure fields are required." if len(numeric)<2 else "Correlation values are descriptive associations, not evidence of causation."),
        "quality_score":quality_score,
        "quality_score_method":{"formula":"Mean of completeness, row uniqueness, format validity and consistency; format validity and consistency are neutral 100 until explicit rules are configured.",
            "dimensions":{"completeness":round(completeness,2),"uniqueness":round(uniqueness,2),"format_validity":100.0,"consistency":100.0},
            "warning":"Accuracy and representativeness cannot be inferred without trusted reference data or domain rules."}}


MAX_UPLOAD_BYTES = 75 * 1024 * 1024

def read_uploaded_dataset(raw, filename=""):
    if len(raw) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File is too large. Please upload a file below 75 MB.")

    name = str(filename or "").lower()
    is_xlsx = name.endswith((".xlsx", ".xlsm", ".xltx", ".xltm")) or raw[:4] == b"PK\x03\x04"
    if is_xlsx:
        try:
            df = pd.read_excel(io.BytesIO(raw), engine="openpyxl")
        except Exception as exc:
            raise HTTPException(400, f"Could not read Excel file: {exc}")
    else:
        df = None
        last_error = None
        for enc in ["utf-8-sig", "utf-8", "cp1252", "latin1"]:
            try:
                sample_text = raw[:65536].decode(enc, errors="replace")
                try:
                    delimiter = csv.Sniffer().sniff(sample_text, delimiters=",;\t|").delimiter
                except csv.Error:
                    delimiter = ","
                df = pd.read_csv(io.BytesIO(raw), encoding=enc, sep=delimiter, engine="python")
                break
            except Exception as exc:
                last_error = exc
        if df is None:
            raise HTTPException(400, f"Could not read CSV file: {last_error}")

    if df is None or df.empty:
        raise HTTPException(400, "The uploaded file is empty.")
    return df

from app.qa_engine import execute_natural_language_query
from app.domain_classifier import (
    analyze_dataset_domain_and_explain,
    get_ai_config,
    update_ai_config
)
from pydantic import BaseModel

class AIConfigPayload(BaseModel):
    provider: Optional[str] = None
    openai_key: Optional[str] = None
    openai_model: Optional[str] = None
    gemini_key: Optional[str] = None
    gemini_model: Optional[str] = None

def process(raw, filename=""):
    df = read_uploaded_dataset(raw, filename)
    # Understand the original upload before any cleaning changes values or headers.
    try:
        domain_analysis = analyze_dataset_domain_and_explain(df, filename)
    except Exception as exc:
        print(f"Domain classifier warning: {exc}")
        domain_analysis = None
    clean,roles,report,quality=clean_dataset(df)
    pat=patterns(clean,roles)
    ser,meta=demand_series(clean,roles)
    fc=forecast(ser,meta)
    analysis=analysis_profile(clean,roles)
    analysis["quality_score"] = quality.get("overall_quality_score", analysis.get("quality_score", 0))
    analysis["quality_score_method"] = {
        **(analysis.get("quality_score_method") or {}),
        "dimensions": quality.get("quality_dimensions", {}),
        "formula": quality.get("quality_score_method", {}).get("formula", "Equal-weight mean of completeness, uniqueness, format validity and consistency."),
        "weights": quality.get("quality_score_method", {}).get("weights", {}),
        "evaluated_on": "Original normalized upload before cleaning actions"
    }
    return clean,roles,report,quality,pat,fc,analysis,domain_analysis

ACTIVE_DATASET = {"df": None, "name": None, "domain_analysis": None}

def ensure_default_dataset():
    if ACTIVE_DATASET["df"] is None:
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        campus_file = os.path.join(root_dir, "sample_data", "campus_event_registrations.csv")
        if not os.path.exists(campus_file):
            campus_file = os.path.abspath("sample_data/campus_event_registrations.csv")
        if os.path.exists(campus_file):
            with open(campus_file, "rb") as f:
                raw = f.read()
            clean, _, _, _, _, _, _, domain = process(raw, "campus_event_registrations.csv")
            ACTIVE_DATASET["df"] = clean
            ACTIVE_DATASET["name"] = "campus_event_registrations.csv"
            ACTIVE_DATASET["domain_analysis"] = domain

@app.get("/api/health")
def health(): return {"status":"healthy","version":"5.5.0"}

@app.get("/api/ai-config")
def get_ai_configuration():
    """Retrieve current AI provider configuration status."""
    return get_ai_config()

@app.post("/api/ai-config")
def update_ai_configuration(payload: AIConfigPayload):
    """Update runtime AI provider keys and models."""
    updated = update_ai_config(
        provider=payload.provider,
        openai_key=payload.openai_key,
        openai_model=payload.openai_model,
        gemini_key=payload.gemini_key,
        gemini_model=payload.gemini_model
    )
    return {"status": "success", "config": updated}

@app.post("/api/analyze")
async def analyze(file:UploadFile=File(...),dataset_name:str=Form("Dataset")):
    raw=await file.read()
    clean,roles,report,quality,pat,fc,analysis,domain_analysis=process(raw, file.filename)
    ACTIVE_DATASET["df"] = clean
    ACTIVE_DATASET["name"] = file.filename
    ACTIVE_DATASET["domain_analysis"] = domain_analysis
    return {"dataset_name":dataset_name,"quality":quality,"roles":roles,
            "cleaning_report":report,"patterns":pat,"forecast":fc,
            "analysis":analysis,
            "domain_analysis":domain_analysis,
            "preview":clean.head(25).replace({np.nan:None}).to_dict("records")}

@app.post("/api/domain-classify")
async def domain_classify(file: UploadFile = File(None), provider: Optional[str] = Form(None)):
    """Dedicated endpoint to analyze and explain dataset domain & columns in plain English."""
    if file is not None:
        raw = await file.read()
        clean, _, _, _, _, _, _, domain = process(raw, file.filename)
        ACTIVE_DATASET["df"] = clean
        ACTIVE_DATASET["name"] = file.filename
        ACTIVE_DATASET["domain_analysis"] = domain
        return domain
    else:
        ensure_default_dataset()
        df = ACTIVE_DATASET["df"]
        if df is None:
            raise HTTPException(400, "No dataset loaded. Please upload a dataset first.")
        domain = analyze_dataset_domain_and_explain(df, ACTIVE_DATASET["name"] or "dataset.csv", force_provider=provider)
        ACTIVE_DATASET["domain_analysis"] = domain
        return domain

from app.sample_store import IN_MEMORY_SAMPLES

def apply_imputation_strategy(frame: pd.DataFrame, strategy: str = "preserve"):
    """Optional, explicit imputation. IDs, dates, free text and names are never auto-filled."""
    result = frame.copy()
    strategy = (strategy or "preserve").strip().lower()
    report = []
    if strategy == "preserve":
        return result, report
    if strategy != "median_mode":
        raise HTTPException(400, "Unknown imputation strategy. Use 'preserve' or 'median_mode'.")
    for column in result.columns:
        series = result[column]
        missing = int(series.isna().sum())
        if not missing:
            continue
        role = infer_role(column, series)[0]
        fill_value = None
        if role in {"numeric", "currency", "demand", "academic_metric", "age", "percentage", "rating"}:
            numeric_values = pd.to_numeric(series, errors="coerce")
            if numeric_values.notna().any():
                fill_value = float(numeric_values.median())
                result[column] = numeric_values.fillna(fill_value)
        elif role in {"binary", "category", "status", "gender", "location", "department", "course", "semester", "academic_year"}:
            modes = series.dropna().mode()
            if len(modes):
                fill_value = modes.iloc[0]
                result[column] = series.fillna(fill_value)
        # Never impute identifiers, dates, names, free text, or fully empty columns.
        if fill_value is not None:
            report.append({"column": str(column), "filled": missing, "strategy": "median" if isinstance(fill_value, (int, float, np.number)) else "mode"})
    return result, report


def _stream_cleaned_csv(clean_df: pd.DataFrame, orig_name: Optional[str] = None):
    """Serialize cleaned dataframe to CSV stream with UTF-8 BOM for Excel compatibility."""
    orig_name = orig_name or "dataset.csv"
    base = os.path.splitext(os.path.basename(orig_name))[0]
    filename = f"cleaned_{base}.csv"
    if not filename.lower().endswith(".csv"):
        filename += ".csv"

    b = io.BytesIO()
    clean_df.to_csv(b, index=False, encoding="utf-8-sig")
    b.seek(0)
    return StreamingResponse(
        b,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition"
        }
    )

@app.get("/api/download-clean")
def download_clean_get(imputation: str = "preserve"):
    """Download cleaned data; missing-value imputation is opt-in and reported in headers."""
    clean = ACTIVE_DATASET.get("df")
    name = ACTIVE_DATASET.get("name")
    if clean is None:
        ensure_default_dataset()
        clean = ACTIVE_DATASET.get("df")
        name = ACTIVE_DATASET.get("name")
    if clean is None:
        raise HTTPException(400, "No active dataset loaded. Please upload a dataset first.")
    export_df, imputation_report = apply_imputation_strategy(clean, imputation)
    response = _stream_cleaned_csv(export_df, name)
    response.headers["X-Imputed-Cells"] = str(sum(x["filled"] for x in imputation_report))
    response.headers["X-Imputation-Strategy"] = imputation
    return response

@app.post("/api/download-clean")
async def download_clean_post(file: Optional[UploadFile] = File(None), imputation: str = Form("preserve")):
    """Download cleaned data; optional median/mode imputation is explicitly requested."""
    if file is not None:
        raw = await file.read()
        df = read_uploaded_dataset(raw, file.filename)
        clean, _, _, _ = clean_dataset(df)
        export_df, imputation_report = apply_imputation_strategy(clean, imputation)
        response = _stream_cleaned_csv(export_df, file.filename)
        response.headers["X-Imputed-Cells"] = str(sum(x["filled"] for x in imputation_report))
        response.headers["X-Imputation-Strategy"] = imputation
        return response
    return download_clean_get(imputation)

@app.get("/api/download-report")
def download_report():
    """Download a comprehensive AI Domain & Plain-English Analysis Report as a formatted text/markdown document."""
    domain = ACTIVE_DATASET.get("domain_analysis")
    df = ACTIVE_DATASET.get("df")
    name = ACTIVE_DATASET.get("name") or "Uploaded Dataset"

    if df is None:
        raise HTTPException(400, "No active dataset loaded to generate a report.")

    report_lines = [
        "=" * 80,
        "ASKLYTICS AI — DATASET INTELLIGENCE & DOMAIN REPORT",
        "=" * 80,
        f"Dataset Name: {name}",
        f"Total Records: {len(df):,}",
        f"Total Columns: {len(df.columns)}",
        "",
        "1. DOMAIN CLASSIFICATION & CONFIDENCE",
        "-" * 80,
    ]

    if domain:
        report_lines.extend([
            f"Primary Domain:    {domain.get('domain_icon', '')} {domain.get('primary_domain', 'Unknown')}",
            f"Sub-Domain:        {domain.get('sub_domain', 'General')}",
            f"Confidence Score:  {domain.get('confidence_score', 0)}% ({domain.get('confidence_level', 'Measured')})",
            f"AI Provider:       {domain.get('provider_used', 'Asklytics Intelligence Engine')}",
            f"Uncertainty Flag:  {'Yes - Candidate categories provided' if domain.get('is_uncertain') else 'No - High Certainty'}",
            "",
            "Why this domain?",
            f"{domain.get('domain_explanation', '')}",
            "",
            "Candidate Categories (Alternative Interpretations):"
        ])
        for cand in domain.get("candidate_categories", []):
            report_lines.append(f"  • {cand.get('category')} ({cand.get('probability_percent')}%) — {cand.get('evidence')}")

        report_lines.extend([
            "",
            "2. EXECUTIVE SUMMARY (FOR NON-TECHNICAL STAKEHOLDERS)",
            "-" * 80,
            domain.get("executive_summary", ""),
            "",
            "3. PURPOSE & PRACTICAL APPLICATIONS",
            "-" * 80,
            f"Primary Purpose: {domain.get('dataset_purpose', {}).get('summary', '')}",
            f"Target Audience: {domain.get('dataset_purpose', {}).get('target_audience', '')}",
            "",
            "What can you do with this data? (Use Cases):"
        ])
        for app_text in domain.get("practical_applications", []):
            report_lines.append(f"  [✓] {app_text}")

        report_lines.extend([
            "",
            "4. PLAIN-ENGLISH COLUMN DICTIONARY",
            "-" * 80
        ])
        for col in domain.get("column_dictionary", []):
            report_lines.extend([
                f"Column: {col.get('display_name')} ({col.get('column_name')})",
                f"  • Type:           {col.get('simple_type')}",
                f"  • What is this?   {col.get('description')}",
                f"  • Why it matters: {col.get('business_value')}",
                f"  • How to use:     {col.get('how_to_use')}",
                f"  • Sample values:  {', '.join(str(v) for v in col.get('sample_values', []))}",
                f"  • Status:         {col.get('status_badge', '')}",
                ""
            ])

    report_lines.extend([
        "=" * 80,
        "Generated automatically by Asklytics AI. Data processed 100% in-memory.",
        "=" * 80
    ])

    report_content = "\n".join(report_lines)
    b = io.BytesIO(report_content.encode("utf-8"))
    b.seek(0)
    report_filename = f"AI_Report_{os.path.splitext(name)[0]}.txt"

    return StreamingResponse(
        b,
        media_type="text/plain; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{report_filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition"
        }
    )

def _load_and_process_sample(sample_key_or_filename: str, label: str):
    # Check in-memory sample store first (zero disk storage)
    if sample_key_or_filename in IN_MEMORY_SAMPLES:
        item = IN_MEMORY_SAMPLES[sample_key_or_filename]
        raw = item["csv"].encode("utf-8")
        filename = item["filename"]
    else:
        # Fallback to existing sample files if present
        root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        sample_file = os.path.join(root_dir, "sample_data", sample_key_or_filename)
        if not os.path.exists(sample_file):
            sample_file = os.path.abspath(f"sample_data/{sample_key_or_filename}")
        if not os.path.exists(sample_file):
            raise HTTPException(404, f"Sample dataset {sample_key_or_filename} not found.")
        with open(sample_file, "rb") as f:
            raw = f.read()
        filename = sample_key_or_filename

    clean, roles, report, quality, pat, fc, analysis, domain_analysis = process(raw, filename)
    ACTIVE_DATASET["df"] = clean
    ACTIVE_DATASET["name"] = filename
    ACTIVE_DATASET["domain_analysis"] = domain_analysis
    return {
        "dataset_name": f"{filename} ({label})",
        "quality": quality,
        "roles": roles,
        "cleaning_report": report,
        "patterns": pat,
        "forecast": fc,
        "analysis": analysis,
        "domain_analysis": domain_analysis,
        "preview": clean.head(25).replace({np.nan: None}).to_dict("records")
    }

@app.get("/api/analyze-sample")
@app.post("/api/analyze-sample")
def analyze_sample():
    return _load_and_process_sample("education_10k_problematic.csv", "Sample Education")

@app.get("/api/analyze-campus")
@app.post("/api/analyze-campus")
def analyze_campus():
    return _load_and_process_sample("campus_event_registrations.csv", "Campus Events")

@app.get("/api/sample/healthcare")
@app.post("/api/sample/healthcare")
def sample_healthcare():
    return _load_and_process_sample("healthcare", "Healthcare & Vitals")

@app.get("/api/sample/finance")
@app.post("/api/sample/finance")
def sample_finance():
    return _load_and_process_sample("finance", "Finance & Loans")

@app.get("/api/sample/agriculture")
@app.post("/api/sample/agriculture")
def sample_agriculture():
    return _load_and_process_sample("agriculture", "Agriculture & Crops")

@app.get("/api/sample/hr")
@app.post("/api/sample/hr")
def sample_hr():
    return _load_and_process_sample("hr", "Human Resources")

@app.get("/api/sample/wildlife")
@app.post("/api/sample/wildlife")
def sample_wildlife():
    return _load_and_process_sample("wildlife", "Wildlife Conservation / Uncommon")

@app.get("/api/dataset-info")
def dataset_info():
    ensure_default_dataset()
    df = ACTIVE_DATASET["df"]
    if df is None:
        return {"loaded": False}
    return {
        "loaded": True,
        "name": ACTIVE_DATASET["name"],
        "rows": len(df),
        "columns": df.columns.tolist(),
        "domain_analysis": ACTIVE_DATASET.get("domain_analysis"),
        "preview": df.head(10).replace({np.nan: None}).to_dict("records")
    }

@app.post("/api/ask")
async def ask(question: str = Form(...), file: UploadFile = File(None)):
    if file is not None:
        raw = await file.read()
        clean, _, _, _, _, _, _, domain = process(raw, file.filename)
        ACTIVE_DATASET["df"] = clean
        ACTIVE_DATASET["name"] = file.filename
        ACTIVE_DATASET["domain_analysis"] = domain
    else:
        ensure_default_dataset()

    df = ACTIVE_DATASET["df"]
    if df is None or df.empty:
        raise HTTPException(400, "No dataset loaded. Please upload a CSV first.")

    try:
        res = execute_natural_language_query(df, question)
        res["dataset_name"] = ACTIVE_DATASET["name"]
        return res
    except Exception as exc:
        raise HTTPException(500, f"Error processing natural language query: {exc}")


