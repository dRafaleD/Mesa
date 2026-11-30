import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import main
from gui.tabs.research import ResearchTabMixin
from utils.language import using_language
from utils.case_scan_index import case_scan_index
from utils.research import new_case, record_scan, save_case


class CaseScanIndexTests(unittest.TestCase):
    def setUp(self):
        self.case = new_case("PRIVATE")
        first = record_scan(self.case, "domain", "private.example", "standard", [])
        first["checked_at"] = "2026-11-30T18:00:00+03:00"
        record_scan(self.case, "username", "private.example", "standard", [])
        last = record_scan(self.case, "domain", "private.example", "quick", [
            {"platform": "SITE", "retained_from_previous_scan": True},
        ], stopped=True)
        last["checked_at"] = "PRIVATE"

    def test_filters_keep_original_scan_and_group_numbers(self):
        original = deepcopy(self.case)
        full = case_scan_index(self.case)
        self.assertEqual([scan["group"] for scan in full["scans"]], [1, 2, 1])
        self.assertEqual(full["scans"][0]["checked_at_utc"], "2026-11-30T15:00:00+00:00")
        result = case_scan_index(self.case, kind="domain", group=1, stopped_only=True)
        self.assertEqual(result["total_scans"], 3)
        self.assertEqual(result["total_groups"], 2)
        self.assertEqual(result["scans"], [{
            "scan": 3, "group": 1, "kind": "domain", "profile": "quick",
            "checked_at_utc": None, "stopped": True, "rows": 1, "carried_rows": 1,
        }])
        self.assertEqual(self.case, original)

    def test_cli_json_keeps_saved_targets_and_raw_timestamps_out(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            save_case(path, self.case)
            with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                main.main(["case-scans", str(path), "--stopped", "--json"])
            self.assertEqual(code.exception.code, 0)
            self.assertEqual(json.loads(out.getvalue())["scans"][0]["scan"], 3)
            for value in ("private.example", "PRIVATE", "SITE"):
                self.assertNotIn(value, out.getvalue())
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as code:
                main.main(["case-scans", str(path), "--group", "3"])
            self.assertEqual(code.exception.code, 2)

    def test_desktop_index_uses_current_case_and_localized_scan_status(self):
        window = Mock(_case=self.case)
        with using_language("tr"):
            ResearchTabMixin._show_case_scan_index(window)
        title, report = window._show_document.call_args.args
        self.assertEqual(title, "Tarama dizini")
        self.assertIn("#3 · Grup 1 · domain/quick", report)
        self.assertIn("durduruldu", report)
        self.assertNotIn("private.example", report)
