
def test_quality_dimensions():
    import pandas as pd
    from app.main import clean_dataset
    df=pd.DataFrame({
        "id":["1","1","2","3"],
        "rating":[4,4,8,5],
        "email":["a@example.com","a@example.com","bad","b@example.com"],
        "start_date":["2025-02-01","2025-02-01","2025-02-01","2025-02-01"],
        "end_date":["2025-01-01","2025-01-01","2025-01-01","2025-01-01"],
        "marker":["a","a","b","c"]
    })
    clean,roles,report,quality=clean_dataset(df)
    assert quality["duplicates_removed"]>=1
    assert any(x["type"]=="range_error" for x in quality["business_rule_issues"])
    assert any(x["type"]=="cross_column_error" for x in quality["business_rule_issues"])
    assert any(x["type"]=="email" for x in quality["sensitive_findings"])

def test_outliers_are_reported_not_silently_deleted():
    import pandas as pd
    from app.main import clean_dataset
    df=pd.DataFrame({"value":list(range(30))+[1000]})
    clean,roles,report,quality=clean_dataset(df)
    assert len(clean)==31
    assert "value" in quality["outliers"]
