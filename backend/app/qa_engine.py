import os
import json
import re
import urllib.request
import pandas as pd
import numpy as np

def get_gemini_api_key() -> str:
    """Load Gemini API key from environment variable or local .env file."""
    key = os.environ.get("GEMINI_API_KEY", "")
    if key and key.strip():
        return key.strip()
    root_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    for env_path in [
        os.path.join(root_dir, ".env"),
        os.path.join(root_dir, "backend", ".env"),
        ".env"
    ]:
        if os.path.exists(env_path):
            try:
                with open(env_path, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("GEMINI_API_KEY="):
                            return line.split("=", 1)[1].strip().strip('"').strip("'")
            except Exception:
                pass
    return ""

GEMINI_API_KEY = get_gemini_api_key()
GEMINI_MODEL = "models/gemini-3.8-flash"

def call_gemini(prompt: str, timeout: int = 25) -> str:
    """Call Google Gemini API using urllib without extra external dependencies."""
    if not GEMINI_API_KEY:
        return ""
    url = f"https://generativelanguage.googleapis.com/v1beta/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    payload = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode("utf-8")
    req = urllib.request.Request(url, data=payload, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as res:
            data = json.loads(res.read().decode("utf-8"))
            return data["candidates"][0]["content"]["parts"][0]["text"]
    except Exception as exc:
        print(f"Gemini API call notice: {exc}")
        return ""


def is_id_column(col_name: str, s: pd.Series = None) -> bool:
    """
    Identify if a column is an ID, UUID, record index, or primary key that
    should NOT be used as a categorical grouping dimension in visual charts.
    """
    c = re.sub(r"[^a-z0-9_]+", "", str(col_name).lower().strip().replace(" ", "_"))
    id_words = [
        "id", "record_id", "event_id", "student_id", "emp_id", "user_id", "row_id",
        "uuid", "hash", "code", "roll", "roll_no", "index", "key", "sr_no",
        "sno", "serial_no", "serial_number", "mrd_no", "mrn", "uhid", "patient_no",
        "registration_no", "admission_no", "account_no", "invoice_no", "ticket_no"
    ]
    # Check exact match or common ID suffixes/prefixes
    if c in id_words or any(c == x or c.endswith("_" + x) or c.startswith(x + "_") for x in id_words):
        return True

    # Explicit identifier semantics override numeric storage (e.g. SNO, MRD No.).
    id_patterns = (r"(^|_)sno($|_)", r"(^|_)mrd(_?no)?($|_)", r"(^|_)mrn($|_)",
                   r"(^|_)uhid($|_)", r"(^|_)serial(_?number|_?no)?($|_)",
                   r"(^|_)(patient|admission|registration|account|invoice|ticket)_?no($|_)")
    if any(re.search(pattern, c) for pattern in id_patterns):
        return True

    # High-cardinality numeric fields are often surrogate identifiers, not measures.
    # Keep known measurement concepts eligible even when mostly unique.
    measure_terms = ("age", "height", "weight", "bmi", "bp", "pressure", "temperature",
                     "glucose", "creatinine", "duration", "stay", "score", "rating",
                     "salary", "amount", "revenue", "attendance", "count", "quantity",
                     "dose", "rate", "percentage", "percent", "ef", "dm", "hb", "wbc")
    if s is not None and len(s) > 10:
        unique_ratio = s.nunique(dropna=True) / max(int(s.notna().sum()), 1)
        if unique_ratio > 0.95 and not any(k in c for k in ["name", "title", "desc", "comment", "review"]):
            if pd.api.types.is_numeric_dtype(s) and not any(term in c for term in measure_terms):
                return True
            if not pd.api.types.is_numeric_dtype(s):
                return True

    return False


def find_best_group_column(df: pd.DataFrame, avoid_col: str = None) -> str:
    """
    Find the most meaningful categorical column to group by for visual charts,
    strictly excluding ID columns.
    """
    cols = df.columns.tolist()
    # High-priority semantic categories for campus & business analytics
    priority_keywords = [
        "category", "dept", "department", "course", "type", "status",
        "gender", "city", "state", "location", "group", "class", "name", "title"
    ]
    for kw in priority_keywords:
        for c in cols:
            if c != avoid_col and kw in c.lower() and not is_id_column(c, df[c]):
                n_uniq = df[c].nunique()
                if 2 <= n_uniq <= 50:
                    return c

    # Filter out numeric columns and ID columns
    cat_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()
    valid_cats = [c for c in cat_cols if c != avoid_col and not is_id_column(c, df[c])]
    if valid_cats:
        # Sort by proximity to an ideal chart category count (~8 categories)
        valid_cats.sort(key=lambda c: abs(df[c].nunique() - 8))
        return valid_cats[0]

    # No safe grouping field exists; callers should explain this rather than group by an ID.
    non_ids = [c for c in cols if c != avoid_col and not is_id_column(c, df[c])]
    return non_ids[0] if non_ids else None


def fallback_parse_query(df: pd.DataFrame, question: str) -> dict:
    """Deterministic regex/keyword parser when LLM is unavailable, rate-limited, or times out."""
    q = question.lower()
    cols = df.columns.tolist()
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()

    # Valid numeric metric columns must contain at least one observed numeric value.
    valid_numeric_cols = [c for c in numeric_cols if df[c].notna().any() and not is_id_column(c, df[c])]
    if not valid_numeric_cols:
        # Do not silently select a text/ID field and coerce it to zero.
        valid_numeric_cols = []

    wants_count = any(term in q for term in ("count", "how many", "number of", "record count", "total records"))
    # Pick the best metric column mentioned in question
    metric_col = None
    for c in valid_numeric_cols:
        c_clean = c.lower().replace("_", " ")
        if c.lower() in q or c_clean in q:
            metric_col = c
            break
    if not metric_col:
        # Check semantic aliases
        if "attendance" in q:
            metric_col = next((c for c in valid_numeric_cols if "attendance" in c.lower()), None)
        elif "feedback" in q or "rating" in q or "score" in q or "satisfaction" in q or "satisfied" in q:
            metric_col = next((c for c in valid_numeric_cols if any(k in c.lower() for k in ["feedback", "score", "rating", "satisfaction", "satisfied"])), valid_numeric_cols[0] if valid_numeric_cols else None)
        else:
            metric_col = valid_numeric_cols[0] if valid_numeric_cols else None
    if wants_count and not any(c.lower() in q or c.lower().replace("_", " ") in q for c in valid_numeric_cols):
        metric_col = None

    # Simple total-record questions should return a scalar row count, not an arbitrary grouped metric.
    if wants_count and not any(term in q for term in (" by ", " per ", " across ", " each ", " grouped by ")):
        return {
            "operation": "summary", "groupby_column": None, "metric_column": None,
            "aggregation_func": "count", "filter_column": None, "filter_operator": None,
            "filter_value": None, "sort_by": None, "sort_descending": True, "limit": 10,
            "chart_type": "metric", "chart_title": "Total matching records",
            "description": "Count all records in the active dataset"
        }

    # Pick the best grouping column
    groupby_col = None
    for c in cols:
        if not is_id_column(c, df[c]) and c != metric_col:
            c_clean = c.lower().replace("_", " ")
            if c.lower() in q or c_clean in q:
                groupby_col = c
                break

    if not groupby_col:
        # Semantic aliases connect natural-language phrases to longer survey-style headers.
        alias_rules = [
            (("age", "age group"), ("age_group", "age")),
            (("platform", "delivery app", "app used"), ("platform", "app")),
            (("food type", "cuisine", "food preference"), ("type_of_food", "food_type", "cuisine")),
            (("restaurant factor", "factor"), ("factor",)),
            (("order frequency", "how often", "frequency"), ("frequency", "how_often")),
            (("delivery problem", "delivery issue", "problem"), ("problem", "issue")),
            (("ordering reason", "reason for ordering"), ("reason",)),
            (("satisfaction", "satisfied", "rating"), ("satisfaction", "satisfied", "rating", "score")),
            (("date", "time trend", "when"), ("timestamp", "date", "created_at", "event_date", "order_date")),
            (("dept", "department"), ("dept", "department")),
            (("category", "event category"), ("category",)),
            (("course",), ("course",)),
            (("status", "outcome", "patient outcome", "discharge outcome"), ("status", "outcome", "result", "discharge")),
            (("gender", "sex"), ("gender", "sex")),
            (("admission type", "type of admission"), ("admission", "type")),
            (("age", "age group"), ("age",)),
            (("status",), ("status",)),
        ]
        for phrases, column_tokens in alias_rules:
            if any(phrase in q for phrase in phrases):
                candidate = next((c for c in cols if any(token in c.lower() for token in column_tokens)
                                  and c != metric_col and not is_id_column(c, df[c])), None)
                if candidate:
                    groupby_col = candidate
                    break

    if not groupby_col or is_id_column(groupby_col, df.get(groupby_col)):
        groupby_col = find_best_group_column(df, avoid_col=metric_col)

    # Detect filter e.g. "attendance > 100" or "feedback_score > 4"
    filter_match = re.search(r"(\w+)\s*(>|<|>=|<=|==|=)\s*([0-9\.]+)", q)
    if filter_match:
        f_col_raw, f_op, f_val = filter_match.groups()
        matched_f_col = next((c for c in cols if f_col_raw in c.lower()), None)
        if matched_f_col:
            return {
                "operation": "filter",
                "filter_column": matched_f_col,
                "filter_operator": "==" if f_op == "=" else f_op,
                "filter_value": float(f_val) if "." in f_val or f_val.isdigit() else f_val,
                "groupby_column": None,
                "metric_column": metric_col,
                "aggregation_func": None,
                "sort_by": matched_f_col,
                "sort_descending": True,
                "limit": 50,
                "chart_type": "bar",
                "chart_title": f"Filtered Records ({matched_f_col} {f_op} {f_val})",
                "description": f"Filter rows where {matched_f_col} {f_op} {f_val}"
            }

    # Detect top N ranking e.g. "top 5 events by attendance"
    top_match = re.search(r"top\s*(\d+)", q)
    limit = int(top_match.group(1)) if top_match else 5
    if "top" in q or "highest rated" in q or "highest event" in q:
        if metric_col is None:
            return {
                "operation": "aggregation", "groupby_column": groupby_col,
                "metric_column": None, "aggregation_func": "count",
                "filter_column": None, "filter_operator": None, "filter_value": None,
                "sort_by": None, "sort_descending": True, "limit": limit,
                "chart_type": "bar", "chart_title": f"Top {limit} groups by record count",
                "description": f"Count records grouped by {groupby_col}"
            }
        return {
            "operation": "ranking",
            "sort_by": metric_col,
            "sort_descending": True,
            "limit": limit,
            "groupby_column": None,
            "metric_column": metric_col,
            "aggregation_func": None,
            "filter_column": None,
            "filter_operator": None,
            "filter_value": None,
            "chart_type": "bar",
            "chart_title": f"Top {limit} Records by {metric_col}",
            "description": f"Top {limit} records ranked by {metric_col}"
        }

    # Default to aggregation
    agg_func = "mean"
    if "total" in q or "sum" in q:
        agg_func = "sum"
    elif "count" in q or "how many" in q or "number of" in q:
        agg_func = "count"
    elif "highest" in q or "max" in q or "maximum" in q:
        agg_func = "max"
    elif "lowest" in q or "min" in q or "minimum" in q:
        agg_func = "min"

    return {
        "operation": "aggregation",
        "groupby_column": groupby_col,
        "metric_column": metric_col,
        "aggregation_func": agg_func,
        "filter_column": None,
        "filter_operator": None,
        "filter_value": None,
        "sort_by": None,
        "sort_descending": True,
        "limit": 10,
        "chart_type": "bar",
        "chart_title": (f"Record counts by {groupby_col}" if agg_func == "count" and metric_col is None else f"{agg_func.capitalize()} {metric_col} by {groupby_col}"),
        "description": (f"Count records grouped by {groupby_col}" if agg_func == "count" and metric_col is None else f"Calculate {agg_func} of {metric_col} grouped by {groupby_col}")
    }


def parse_query_with_llm(df: pd.DataFrame, question: str) -> dict:
    """Uses Gemini 3.8 Flash to translate natural language into structured query plan."""
    cols = df.columns.tolist()
    numeric_cols = df.select_dtypes(include=[np.number]).columns.tolist()
    raw_cat_cols = df.select_dtypes(exclude=[np.number]).columns.tolist()

    # Never suggest ID columns for categorical grouping
    cat_cols = [c for c in raw_cat_cols if not is_id_column(c, df[c])] or raw_cat_cols
    sensitive_tokens = ("email", "phone", "mobile", "address", "name", "patient", "employee", "student", "customer", "account", "ssn", "passport")
    sample_rows = df.head(3).to_dict(orient="records")
    for row in sample_rows:
        for column in list(row):
            if any(token in str(column).lower() for token in sensitive_tokens):
                row[column] = "[REDACTED]"

    prompt = f"""You are an expert data analytics query planner.
Dataset Columns: {cols}
Numeric Columns: {numeric_cols}
Meaningful Categorical Columns (Use ONLY these for grouping): {cat_cols}
Sample records: {sample_rows}

User Question: "{question}"

CRITICAL RULES:
1. NEVER use ID columns (like record_id, event_id, student_id, id, roll_no) as groupby_column! Group by meaningful categories like event_category, department, course, status, etc.
2. If the user asks about attendance, metric_column should be attendance.
3. If user asks "top N", use operation "ranking" with limit N.
4. Return ONLY valid JSON (no markdown backticks, no text before or after):
{{
  "operation": "aggregation" | "filter" | "ranking" | "summary",
  "groupby_column": "<exact column from Meaningful Categorical Columns or null>",
  "metric_column": "<exact column from numeric columns or null>",
  "aggregation_func": "mean" | "sum" | "count" | "min" | "max" | null,
  "filter_column": "<exact column from columns or null>",
  "filter_operator": ">" | "<" | ">=" | "<=" | "==" | "!=" | "contains" | null,
  "filter_value": "<value as number or string, or null>",
  "sort_by": "<column name or null>",
  "sort_descending": true,
  "limit": <integer e.g. 5 or 10>,
  "chart_type": "bar" | "line" | "metric",
  "chart_title": "<Concise clear chart title>",
  "description": "<One concise sentence describing the operation>"
}}"""

    llm_resp = call_gemini(prompt)
    if llm_resp:
        try:
            match = re.search(r"\{.*\}", llm_resp, re.DOTALL)
            if match:
                plan = json.loads(match.group(0))
                # Validate columns exist
                if plan.get("groupby_column") and plan["groupby_column"] not in cols:
                    plan["groupby_column"] = next((c for c in cat_cols if plan["groupby_column"].lower() in c.lower()), None)

                # Overwrite if LLM accidentally picked an ID column
                if plan.get("groupby_column") and is_id_column(plan["groupby_column"], df.get(plan["groupby_column"])):
                    plan["groupby_column"] = find_best_group_column(df, avoid_col=plan.get("metric_column"))

                if plan.get("metric_column") and plan["metric_column"] not in cols:
                    plan["metric_column"] = next((c for c in numeric_cols if plan["metric_column"].lower() in c.lower()), None)
                if plan.get("filter_column") and plan["filter_column"] not in cols:
                    plan["filter_column"] = next((c for c in cols if str(plan["filter_column"]).lower() in c.lower()), None)
                allowed_operations = {"aggregation", "filter", "ranking", "summary"}
                allowed_aggs = {"mean", "avg", "sum", "count", "min", "max"}
                allowed_operators = {">", "<", ">=", "<=", "==", "=", "!=", "contains"}
                if plan.get("operation") not in allowed_operations:
                    raise ValueError("Unsupported query operation")
                if plan.get("aggregation_func") not in allowed_aggs | {None}:
                    raise ValueError("Unsupported aggregation")
                if plan.get("filter_operator") not in allowed_operators | {None}:
                    raise ValueError("Unsupported filter operator")
                metric = plan.get("metric_column")
                if metric and (metric not in cols or not pd.api.types.is_numeric_dtype(df[metric]) or not df[metric].notna().any()):
                    plan["metric_column"] = None
                if plan.get("operation") == "aggregation":
                    if not plan.get("groupby_column"):
                        plan["groupby_column"] = find_best_group_column(df, avoid_col=plan.get("metric_column"))
                    if plan.get("aggregation_func") not in allowed_aggs:
                        plan["aggregation_func"] = "count" if plan.get("metric_column") is None else "mean"
                if plan.get("operation") == "filter" and (not plan.get("filter_column") or not plan.get("filter_operator")):
                    raise ValueError("Filter plan is incomplete")
                if plan.get("operation") == "ranking" and not plan.get("metric_column"):
                    raise ValueError("Ranking requires a numeric measure")
                return plan
        except Exception as e:
            print(f"Error parsing Gemini plan: {e}")

    return fallback_parse_query(df, question)


def generate_llm_explanation(question: str, description: str, result_summary: list) -> str:
    """Feature 6: Explain the query result in natural language using Gemini with a smart deterministic fallback."""
    prompt = f"""User Asked: "{question}"
Analysis Performed: {description}
Key Results Obtained: {result_summary[:10]}

Provide a concise, professional natural-language explanation (2 to 3 clear sentences) for a general data analyst or business stakeholder.
Describe only the computed results. Do not infer causation, invent units, or recommend actions unsupported by the dataset."""

    explanation = call_gemini(prompt)
    if explanation:
        return explanation.strip().replace("```", "")

    # Smart deterministic fallback explanation when LLM is unavailable or quota limited
    if result_summary and isinstance(result_summary, list) and len(result_summary) > 0:
        first = result_summary[0]
        keys = list(first.keys())
        if len(keys) >= 2:
            top_cat = str(first[keys[0]])
            top_val = first[keys[1]]
            val_str = f"{top_val:,.2f}" if isinstance(top_val, (int, float)) else str(top_val)
            metric_name = keys[1].replace("_", " ")

            if len(result_summary) > 1:
                last = result_summary[-1]
                low_cat = str(last[keys[0]])
                low_val = last[keys[1]]
                low_val_str = f"{low_val:,.2f}" if isinstance(low_val, (int, float)) else str(low_val)
                return (
                    f"Analysis reveals that '{top_cat}' leads across categories with {val_str} for {metric_name}, "
                    f"while '{low_cat}' registered {low_val_str}. Compare the group definitions and data coverage before making operational decisions."
                )
            return f"The analysis highlights that '{top_cat}' recorded {val_str} for {metric_name}. Interpret the result in the context of the field definition and available data coverage."

    return "The requested dataset analysis was executed successfully and the findings are detailed in the table and chart below."


def execute_natural_language_query(df: pd.DataFrame, question: str) -> dict:
    """
    Full workflow covering Features 3, 4, 5, and 6 from Problem 6:
    - Feature 3: Accepts natural language questions.
    - Feature 4: Translates questions into validated filtering / aggregation operations.
    - Feature 5: Displays results in a table and at least one chart.
    - Feature 6: Explains the result in natural language using an LLM.
    """
    if df is None or df.empty:
        raise ValueError("No dataset loaded to query.")

    clean_df = df.copy()
    plan = parse_query_with_llm(clean_df, question)
    operation = plan.get("operation", "aggregation")
    desc = plan.get("description", f"Analysis for: {question}")
    chart_type = plan.get("chart_type", "bar")
    chart_title = plan.get("chart_title", "Query Results")

    res_df = clean_df
    chart_data = []

    # 1. Aggregation Operation
    if operation == "aggregation":
        grp_col = plan.get("groupby_column")
        met_col = plan.get("metric_column")
        func = plan.get("aggregation_func") or "mean"
        if func == "avg":
            func = "mean"
        if func not in {"mean", "sum", "count", "min", "max"}:
            raise ValueError("Unsupported aggregation function.")
        if not grp_col or grp_col not in clean_df.columns or is_id_column(grp_col, clean_df.get(grp_col)):
            grp_col = find_best_group_column(clean_df, avoid_col=met_col)
            plan["groupby_column"] = grp_col
        if not grp_col:
            raise ValueError("No suitable non-ID category column is available for grouped analysis.")

        if func == "count":
            if met_col and met_col in clean_df.columns:
                agg_series = clean_df.groupby(grp_col, dropna=False)[met_col].count()
                metric_label = f"count_{met_col}"
            else:
                agg_series = clean_df.groupby(grp_col, dropna=False).size()
                metric_label = "record_count"
        else:
            if not met_col or met_col not in clean_df.columns:
                numeric_cols = [c for c in clean_df.select_dtypes(include=[np.number]).columns if clean_df[c].notna().any() and not is_id_column(c, clean_df[c])]
                met_col = numeric_cols[0] if numeric_cols else None
                plan["metric_column"] = met_col
            if not met_col:
                raise ValueError(f"The requested {func} analysis needs a non-empty numeric measure. No suitable numeric field was found.")
            numeric_values = pd.to_numeric(clean_df[met_col], errors="coerce")
            if not numeric_values.notna().any():
                raise ValueError(f"Column '{met_col}' contains no usable numeric values.")
            working = clean_df[[grp_col]].copy()
            working["_asklytics_metric"] = numeric_values
            agg_series = working.groupby(grp_col, dropna=False)["_asklytics_metric"].agg(func)
            metric_label = f"{func}_{met_col}"

        if pd.api.types.is_numeric_dtype(agg_series):
            agg_series = agg_series.round(2)
        res_df = agg_series.reset_index(name=metric_label).sort_values(by=metric_label, ascending=False)
        chart_df = res_df.head(min(int(plan.get("limit") or 10), 20))
        chart_data = [{"label": str(row[grp_col]), "value": float(row[metric_label]) if pd.notna(row[metric_label]) else 0.0} for _, row in chart_df.iterrows()]
        chart_title = plan.get("chart_title") or f"{func.capitalize()} {met_col or 'records'} by {grp_col}"
        desc = plan.get("description") or f"Calculate {func} grouped by {grp_col}"
    # 2. Filter Operation
    elif operation == "filter" and plan.get("filter_column") and plan.get("filter_operator"):
        f_col = plan["filter_column"]
        f_op = plan["filter_operator"]
        f_val = plan.get("filter_value")

        try:
            if f_op in (">", ">=", "<", "<="):
                val_num = float(f_val)
                col_numeric = pd.to_numeric(clean_df[f_col], errors="coerce")
                if f_op == ">":
                    res_df = clean_df[col_numeric > val_num]
                elif f_op == ">=":
                    res_df = clean_df[col_numeric >= val_num]
                elif f_op == "<":
                    res_df = clean_df[col_numeric < val_num]
                elif f_op == "<=":
                    res_df = clean_df[col_numeric <= val_num]
            elif f_op in ("==", "="):
                res_df = clean_df[clean_df[f_col].astype(str).str.lower() == str(f_val).lower()]
            elif f_op == "!=":
                res_df = clean_df[clean_df[f_col].astype(str).str.lower() != str(f_val).lower()]
            elif f_op == "contains":
                res_df = clean_df[clean_df[f_col].astype(str).str.contains(str(f_val), case=False, na=False, regex=False)]

            met_col = plan.get("metric_column") or next((c for c in res_df.select_dtypes(include=[np.number]).columns if not is_id_column(c, res_df[c])), None)
            label_col = next((c for c in ["event_name", "department", "event_category", "course"] if c in res_df.columns), None)
            if not label_col:
                label_col = find_best_group_column(res_df, avoid_col=met_col)

            if met_col and label_col:
                # Top 10 filtered records for visual chart
                sorted_filtered = res_df.sort_values(by=met_col, ascending=False).head(10)
                for _, row in sorted_filtered.iterrows():
                    val = pd.to_numeric(row[met_col], errors="coerce")
                    chart_data.append({
                        "label": str(row[label_col])[:24],
                        "value": round(float(val), 2) if pd.notna(val) else 0.0
                    })
        except Exception as e:
            print("Filter error:", e)
            res_df = clean_df.head(20)

    # 3. Ranking Operation (Top N)
    elif operation == "ranking":
        sort_col = plan.get("sort_by") or plan.get("metric_column")
        if not sort_col or sort_col not in clean_df.columns:
            num_cols = clean_df.select_dtypes(include=[np.number]).columns.tolist()
            valid_nums = [c for c in num_cols if clean_df[c].notna().any() and not is_id_column(c, clean_df[c])]
            sort_col = valid_nums[0] if valid_nums else None
        if not sort_col:
            raise ValueError("Ranking requires a non-empty numeric measure; none was found.")

        limit = min(int(plan.get("limit") or 5), 10)
        label_col = next((c for c in ["event_name", "event_category", "department", "course"] if c in clean_df.columns), None)
        if not label_col:
            label_col = find_best_group_column(clean_df, avoid_col=sort_col)

        try:
            clean_df[sort_col] = pd.to_numeric(clean_df[sort_col], errors="coerce")
            clean_df = clean_df.dropna(subset=[sort_col])
            res_df = clean_df.sort_values(by=sort_col, ascending=False).head(limit)
            for _, row in res_df.iterrows():
                val = row[sort_col]
                chart_data.append({
                    "label": str(row[label_col])[:24],
                    "value": round(float(val), 2) if pd.notna(val) else 0.0
                })
        except Exception as e:
            print("Ranking error:", e)
            res_df = clean_df.head(limit)

    # 4. Summary Operation (Single metric aggregate)
    else:
        met_col = plan.get("metric_column")
        func = plan.get("aggregation_func") or "mean"
        if func not in {"mean", "sum", "count", "min", "max"}:
            func = "mean"
        if func == "count" and (not met_col or met_col not in clean_df.columns):
            val_rounded = int(len(clean_df))
            result_label = "total_records"
            result_description = "Total records"
        else:
            if not met_col or met_col not in clean_df.columns or is_id_column(met_col, clean_df.get(met_col)):
                numeric_candidates = [c for c in clean_df.select_dtypes(include=[np.number]).columns if clean_df[c].notna().any() and not is_id_column(c, clean_df[c])]
                met_col = numeric_candidates[0] if numeric_candidates else None
            if not met_col:
                raise ValueError("A single-metric summary requires a suitable non-empty numeric measure; identifiers are excluded.")
            numeric_values = pd.to_numeric(clean_df[met_col], errors="coerce").dropna()
            if numeric_values.empty:
                raise ValueError(f"Column '{met_col}' has no usable numeric values.")
            val = numeric_values.agg(func)
            val_rounded = round(float(val), 2) if pd.notna(val) else None
            result_label = f"{func}_{met_col}"
            result_description = f"{func.capitalize()} of {met_col}"
        res_df = pd.DataFrame([{result_label: val_rounded, "dataset_total_records": len(clean_df)}])
        chart_type = "metric"
        chart_data = [{"label": result_description, "value": val_rounded}]

    # Format result for frontend display (table shows up to 50 rows)
    records = res_df.head(50).replace({np.nan: None}).to_dict(orient="records")
    sensitive_tokens = ("email", "phone", "mobile", "address", "name", "patient", "employee", "student", "customer", "account", "ssn", "passport")
    safe_records = []
    for row in records:
        safe_row = {}
        for key, value in row.items():
            safe_row[key] = "[REDACTED]" if any(token in str(key).lower() for token in sensitive_tokens) else value
        safe_records.append(safe_row)
    explanation = generate_llm_explanation(question, desc, safe_records)

    return {
        "question": question,
        "operation_type": operation,
        "execution_description": desc,
        "explanation": explanation,
        "chart": {
            "type": chart_type,
            "title": chart_title,
            "data": chart_data
        },
        "table": {
            "columns": list(res_df.columns),
            "rows": records
        },
        "total_matches": len(res_df)
    }
