import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path

import main
from utils.case_queue import case_queue
from utils.finding_reviews import set_review
from utils.research import new_case, record_scan, save_case


class CaseQueueTests(unittest.TestCase):
    def setUp(self):
        self.case = new_case("PRIVATE")
        first = record_scan(self.case, "username", "PRIVATE", "standard", [
            {"platform": "changed", "status": "found"},
            {"platform": "uncertain", "status": "possible"},
            {"platform": "rejected", "status": "found"},
            {"platform": "new", "status": "found"},
            {"platform": "skip", "status": "not_found"},
        ])
        set_review(self.case, first, first["rows"][0], state="reviewed", priority="high", notes="PRIVATE")
        set_review(self.case, first, first["rows"][1], state="uncertain", priority="low")
        set_review(self.case, first, first["rows"][2], state="rejected")
        changed = {"platform": "changed", "status": "unknown"}
        record_scan(self.case, "username", "PRIVATE", "quick", [changed])
        record_scan(self.case, "username", "PRIVATE", "quick", [{**changed, "retained_from_previous_scan": True}])

    def test_queue_deduplicates_and_prefers_fresh_locations(self):
        original = deepcopy(self.case)
        result = case_queue(self.case)
        self.assertEqual(result["totals"], {"stale": 1, "uncertain": 1, "new": 1})
        self.assertEqual([(row["scan"], row["row"], row["state"]) for row in result["locations"]],
                         [(2, 1, "stale"), (1, 4, "new"), (1, 2, "uncertain")])
        self.assertEqual(self.case, original)

    def test_cli_returns_filtered_locations_without_targets_or_notes(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            save_case(path, self.case)
            with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                main.main(["case-queue", str(path), "--state", "stale", "--priority", "high", "--json"])
            self.assertEqual(code.exception.code, 0)
            result = json.loads(out.getvalue())
            self.assertEqual(result["matching"], 1)
            self.assertEqual(result["locations"], [
                {"scan": 2, "row": 1, "state": "stale", "priority": "high", "carried": False},
            ])
            self.assertNotIn("PRIVATE", out.getvalue())
