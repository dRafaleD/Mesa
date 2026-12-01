import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, patch

import main
from gui.tabs.research import ResearchTabMixin
from utils.language import using_language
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

    def test_desktop_jump_clears_filters_and_selects_original_row(self):
        window = Mock(_case_scan_labels={"scan one": None, "scan two": None})
        with using_language("tr"):
            ResearchTabMixin._go_to_case_review(window, 2, 1)
        window.case_scan_menu.set.assert_called_once_with("scan two")
        window.review_search.delete.assert_called_once_with(0, "end")
        window.review_state_filter.set.assert_called_once_with("Tüm incelemeler")
        window.research_tabs.set.assert_called_once_with("Bulgu inceleme")
        window.review_tree.selection_set.assert_called_once_with("0")
        window.review_tree.see.assert_called_once_with("0")

    def test_cli_csv_is_filtered_and_includes_rows_beyond_display_cap(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            save_case(path, self.case)
            with (patch("utils.case_queue.MAX_LOCATIONS", 1),
                  redirect_stdout(io.StringIO()) as out,
                  self.assertRaises(SystemExit) as code):
                main.main(["case-queue", str(path), "--csv"])
            self.assertEqual(code.exception.code, 0)
            rows = list(csv.DictReader(io.StringIO(out.getvalue())))
            self.assertEqual([row["state"] for row in rows], ["stale", "new", "uncertain"])
            self.assertEqual(rows[0], {"scan": "2", "row": "1", "state": "stale", "priority": "high", "carried": "false"})
            self.assertNotIn("PRIVATE", out.getvalue())

    def test_queue_filters_before_applying_display_limit(self):
        with patch("utils.case_queue.MAX_LOCATIONS", 1):
            rows = case_queue(self.case, state="uncertain")["locations"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["state"], "uncertain")
