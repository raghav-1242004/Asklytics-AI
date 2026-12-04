import pandas as pd
from app.qa_engine import is_id_column, fallback_parse_query, execute_natural_language_query


def test_sno_and_mrd_number_are_identifiers_even_when_numeric():
    df = pd.DataFrame({
        "SNO": range(1, 101),
        "MRD No.": range(10001, 10101),
        "Age": [20 + (i % 60) for i in range(100)],
        "Outcome": ["DISCHARGE", "DAMA"] * 50,
    })
    assert is_id_column("SNO", df["SNO"])
    assert is_id_column("MRD No.", df["MRD No."])
    assert not is_id_column("Age", df["Age"])


def test_total_record_question_returns_total_count_not_arbitrary_mean():
    df = pd.DataFrame({"SNO": range(1, 21), "Age": [30] * 20, "Outcome": ["A", "B"] * 10})
    result = execute_natural_language_query(df, "How many total records are in this dataset?")
    assert result["table"]["rows"][0]["total_records"] == 20


def test_identifier_is_not_selected_as_default_numeric_measure():
    df = pd.DataFrame({"SNO": range(1, 21), "MRD No.": range(500, 520),
                       "Age": [25 + i % 20 for i in range(20)], "Outcome": ["A", "B"] * 10})
    plan = fallback_parse_query(df, "What is the average age by outcome?")
    assert plan["metric_column"] == "Age"
    assert plan["groupby_column"] == "Outcome"
