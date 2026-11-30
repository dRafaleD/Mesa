import json
import tempfile
import unittest
from pathlib import Path

from utils.share_summary import build_share_summary, load_share_summary


class ShareSummaryTests(unittest.TestCase):
    def test_case_summary_uses_only_fixed_keys_and_aggregates(self):
        result = build_share_summary({
            "version": 1, "title": "PRIVATE-TITLE", "notes": "PRIVATE-NOTES",
            "reviews": {"PRIVATE-HANDLE": {"note": "PRIVATE-REVIEW"}},
            "scans": [
                {"kind": "username", "target": "PRIVATE-TARGET",
                 "checked_at": "2026-01-31T23:30:00-02:00", "stopped": True,
                 "rows": [
                     {"status": "FOUND", "url": "https://example.org/PRIVATE"},
                     {"status": "FOUND", "reliability": "unreliable"},
                     {"status": "PRIVATE-STATUS"},
                 ]},
                {"kind": "PRIVATE-KIND", "rows": [{"status": "found"}]},
            ],
        })
        self.assertEqual(result["months"], {"first": "2026-02", "last": "2026-02"})
        self.assertEqual(result["row_count"], 3)
        self.assertEqual(result["by_kind"]["username"]["stopped_scans"], 1)
        self.assertEqual(result["by_kind"]["username"]["statuses"]["found"], 1)
        self.assertEqual(result["by_kind"]["username"]["statuses"]["possible"], 1)
        self.assertEqual(result["by_kind"]["username"]["statuses"]["unknown"], 1)
        self.assertNotIn("PRIVATE", json.dumps(result))

    def test_report_counts_recognized_domain_sections_and_ignores_extra_fields(self):
        result = build_share_summary({"domain_research": {
            "domain": "private.example.org", "checked_at": "irrelevant-private",
            "dns": {"A": {"status": "FOUND", "records": ["192.0.2.1"]},
                    "unknown section": {"status": "FOUND"}},
            "rdap": {"status": "NO_RECORDS"},
        }})
        self.assertEqual(result["row_count"], 2)
        self.assertEqual(result["by_kind"]["domain"]["statuses"]["not_found"], 1)
        self.assertIsNone(result["months"])
        self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("192.0.2.1", json.dumps(result))

    def test_rejects_unrecognized_or_invalid_input(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "input.json")
            for content in ("[]", '{"title":"unrelated"}', "not JSON"):
                path.write_text(content, encoding="utf8")
                with self.assertRaises(ValueError):
                    load_share_summary(path)
