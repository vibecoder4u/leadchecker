import unittest

from leadchecker.industries import get_playbook, list_playbooks
from leadchecker.scoring import score_lead


class IndustryPlaybookTests(unittest.TestCase):
    def test_all_industries_share_common_base_fields(self):
        keys = {item["key"] for item in list_playbooks()}
        self.assertEqual(keys, {"gym", "salon", "coaching", "clinic", "retail", "real_estate", "services", "general"})
        for key in keys:
            pack = get_playbook(key)
            self.assertTrue(pack["stages"])
            self.assertIn("full_name", {field["key"] for field in pack["base_fields"]})

    def test_unknown_industry_is_rejected(self):
        with self.assertRaises(KeyError):
            get_playbook("made_up")

    def test_playbook_is_defensive_copy(self):
        pack = get_playbook("gym")
        pack["stages"].clear()
        self.assertTrue(get_playbook("gym")["stages"])


class LeadScoringTests(unittest.TestCase):
    def test_score_is_explainable_and_bounded(self):
        result = score_lead({
            "phone": "+919999999999", "need": "membership", "source": "referral",
            "preferred_time": "evening", "consent_status": "granted"
        })
        self.assertEqual(result.score, 80)
        self.assertEqual(result.band, "high")
        self.assertGreaterEqual(result.score, 0)
        self.assertLessEqual(result.score, 100)
        self.assertGreater(len(result.reasons), 0)

    def test_discovered_prospect_does_not_get_contact_permission_points(self):
        result = score_lead({"phone": "+919999999999", "source": "public_directory"})
        self.assertEqual(result.score, 15)
        self.assertNotIn("Contact permission recorded", result.reasons)


if __name__ == "__main__":
    unittest.main()
