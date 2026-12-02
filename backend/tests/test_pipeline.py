import unittest

from leadchecker.pipeline import ImportValidationError, analyze_leads, import_csv


class CsvPipelineTests(unittest.TestCase):
    def test_import_normalizes_scores_and_reports_duplicates(self):
        content = """full_name,phone,email,source,need,preferred_time,consent_status,stage
Asha,+91 98765-43210,ASHA@example.com,website,membership,evening,granted,Trial booked
Asha Duplicate,+91-9876543210,other@example.com,website,membership,,granted,New enquiry
Ravi,,ravi@example.com,referral,course,,unknown,Won
"""
        result = import_csv(content, "gym")
        self.assertEqual(result["imported"], 2)
        self.assertEqual(result["duplicates_skipped"], 1)
        self.assertEqual(result["invalid_rows"], 0)
        self.assertEqual(result["leads"][0]["phone"], "+919876543210")
        self.assertEqual(result["leads"][0]["email"], "asha@example.com")
        self.assertEqual(result["leads"][0]["score"], 65)
        self.assertEqual(result["analysis"]["won_leads"], 1)
        self.assertEqual(result["analysis"]["lead_to_customer_rate_percent"], 50.0)

    def test_missing_name_is_reported_not_silently_imported(self):
        result = import_csv("full_name,phone\n,9876543210\n", "salon")
        self.assertEqual(result["imported"], 0)
        self.assertEqual(result["invalid_rows"], 1)
        self.assertEqual(result["errors"][0]["row"], 2)

    def test_unknown_consent_never_becomes_granted(self):
        result = import_csv("full_name,phone,consent_status\nMeera,9876543210,yes\n", "clinic")
        lead = result["leads"][0]
        self.assertEqual(lead["consent_status"], "unknown")
        self.assertEqual(result["analysis"]["consent_granted"], 0)
        self.assertNotIn("Contact permission recorded", lead["score_reasons"])

    def test_rejects_missing_header_and_unknown_industry(self):
        with self.assertRaises(ImportValidationError):
            import_csv("Asha,9876543210\n", "gym")
        with self.assertRaises(ImportValidationError):
            import_csv("full_name\nAsha\n", "spaceship")

    def test_empty_analytics_are_safe(self):
        result = analyze_leads([])
        self.assertEqual(result["total_leads"], 0)
        self.assertEqual(result["lead_to_customer_rate_percent"], 0.0)


if __name__ == "__main__":
    unittest.main()
