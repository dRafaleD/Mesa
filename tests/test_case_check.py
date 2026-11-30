import unittest
from copy import deepcopy

from utils.case_check import check_case
from utils.finding_reviews import finding_id, set_review
from utils.research import new_case, record_scan


class CaseCheckTests(unittest.TestCase):
    def test_compares_review_with_latest_recorded_evidence_only(self):
        case = new_case("Private fixture")
        first = record_scan(case, "username", "private", "standard", [{"platform": "Site", "status": "found"}])
        set_review(case, first, first["rows"][0], state="reviewed")
        record_scan(case, "username", "private", "standard", [{"platform": "Site", "status": "unknown"}], stopped=True)
        original = deepcopy(case)
        result = check_case(case)
        self.assertEqual(result["status"], "attention")
        self.assertEqual(result["reviews"]["stale"], 1)
        self.assertEqual(result["reviews"]["current"], 0)
        self.assertEqual(result["scans"]["stopped"], 1)
        self.assertEqual(result["findings"]["distinct"], 1)
        self.assertEqual(case, original)

    def test_unmatched_review_and_invalid_scan_timestamp_are_counted(self):
        case = new_case()
        scan = record_scan(case, "email", "private@example.org", "standard", [{"service": "Example", "status": "FOUND"}])
        set_review(case, scan, scan["rows"][0])
        scan["rows"] = []
        scan["checked_at"] = ""
        result = check_case(case)
        self.assertEqual(result["reviews"]["unmatched"], 1)
        self.assertEqual(result["scans"]["missing_or_invalid_timestamps"], 1)

    def test_legacy_review_matches_current_identity_and_yields_to_current_review(self):
        case = new_case()
        row = {"platform": "Mentions · Article", "status": "found", "url": "https://example.org/article"}
        scan = record_scan(case, "mentions", "private", "standard", [row])
        review = set_review(case, scan, row)
        key = finding_id(scan, row)
        old_key = finding_id(scan, row, legacy=True)
        case["reviews"][old_key] = case["reviews"].pop(key)
        self.assertEqual(check_case(case)["reviews"]["current"], 1)
        case["reviews"][key] = review
        result = check_case(case)
        self.assertEqual(result["reviews"]["current"], 1)
        self.assertEqual(result["reviews"]["superseded"], 1)
