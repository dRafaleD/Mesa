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
from utils.case_compare import compare_case_scans
from utils.research import new_case, record_scan, save_case


class CaseCompareTests(unittest.TestCase):
    def setUp(self):
        self.case = new_case()
        row = {"platform": "Example", "status": "found"}
        record_scan(self.case, "username", "demo", "standard", [row])
        record_scan(self.case, "username", "other", "standard", [row])
        record_scan(self.case, "username", "demo", "quick", [
            {**row, "retained_from_previous_scan": True},
            {"platform": "Second", "status": "found"},
        ], stopped=True)

    def test_nonconsecutive_scans_preserve_missing_coverage(self):
        original = deepcopy(self.case)
        result = compare_case_scans(self.case, 1, 3)
        self.assertEqual(result["uncovered"], ["Example|"])
        self.assertEqual([item["type"] for item in result["changes"]], ["new_profile"])
        self.assertEqual(result["excluded_after"], 1)
        self.assertTrue(result["coverage_changed"])
        self.assertTrue(result["after_stopped"])
        self.assertEqual(self.case, original)

    def test_rejects_unrelated_or_reversed_scans(self):
        for before, after in ((1, 2), (3, 1), (0, 3), (1, 4), (1, 1)):
            with self.subTest(before=before, after=after), self.assertRaises(ValueError):
                compare_case_scans(self.case, before, after)

    def test_cli_json_and_invalid_selection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            save_case(path, self.case)
            with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as exit_code:
                main.main(["case-compare", str(path), "1", "3", "--json"])
            self.assertEqual(exit_code.exception.code, 0)
            self.assertEqual(json.loads(out.getvalue())["after_scan"], 3)
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as exit_code:
                main.main(["case-compare", str(path), "1", "2"])
            self.assertEqual(exit_code.exception.code, 2)

    def test_desktop_baseline_excludes_other_targets_and_shows_selected_pair(self):
        window = Mock(_case=self.case)
        window._case_scan_labels = dict(zip(("one", "two", "three"), self.case["scans"]))
        window.case_scan_menu.get.return_value = "three"
        window.case_baseline.get.return_value = "one"
        ResearchTabMixin._refresh_case_baselines(window, self.case["scans"][2])
        window.case_baseline.configure.assert_called_once_with(values=["one"], state="normal")
        with using_language("tr"):
            ResearchTabMixin._compare_selected_scans(window)
        title, report = window._show_document.call_args.args
        self.assertEqual(title, "Tarama karşılaştırması")
        self.assertIn("Tarama #1 → #3", report)
        self.assertIn("Kapsam dışı: Example|", report)
