import os
import sys
import unittest
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.domain_classifier import analyze_dataset_domain_and_explain


class TestDatasetIntelligence(unittest.TestCase):
    def test_restaurant_dataset_uses_values_not_generic_location_headers(self):
        df = pd.DataFrame({
            "District": ["Sitapur", "Jaunpur", "Azamgarh"],
            "Unnamed: 1": ["Thali, Roti, Mithai", "Noodles, Roti, Paneer", "Paneer Pizza, Thali"],
            "Unnamed: 2": ["cloud kitchen", "restaurants", "cloud kitchen"],
            "Business Name": ["Kanishka Cloud Kitchen", "Vaatsalya Kitchens", "Taste House"],
            "Address": ["Ward 16, Sitapur", "Vasant Vihar, Jaunpur", "Main Road, Azamgarh"],
            "Phone": ["8707643232", "7607427199", "9623836382"],
            "Rating": [4.2, 4.3, 5.0],
            "Reviews": [80, 171, 7],
        })
        result = analyze_dataset_domain_and_explain(df, "sample.xlsx", force_provider="heuristic")
        self.assertEqual(result["primary_domain"], "Food, Dining & Restaurants")
        fields = {item["column_name"]: item for item in result["column_dictionary"]}
        self.assertEqual(fields["Phone"]["field_classification"], "Contact Information")
        self.assertEqual(fields["Rating"]["field_classification"], "Performance Metric")
        self.assertEqual(fields["Reviews"]["field_classification"], "Count / Volume Metric")
        self.assertEqual(fields["Unnamed: 1"]["field_classification"], "Menu Items / Food Content")
        self.assertEqual(len(fields), len(df.columns))

    def test_all_fields_include_evidence_and_measured_quality(self):
        df = pd.DataFrame({"order_date": ["2026-01-01", "2026-01-02"], "order_total": [100, None], "customer_email": ["a@example.com", "b@example.com"]})
        result = analyze_dataset_domain_and_explain(df, "orders.csv", force_provider="heuristic")
        self.assertEqual(len(result["column_dictionary"]), len(df.columns))
        for field in result["column_dictionary"]:
            self.assertIn("field_classification", field)
            self.assertIn("reasoning_evidence", field)
            self.assertIn("quality", field)
            self.assertIn("ai_confidence", field)


if __name__ == "__main__":
    unittest.main()
