import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock

import main

from gui.tabs.research import ResearchTabMixin
from utils.case_check import check_case
from utils.finding_reviews import finding_id, set_review
from utils.language import using_language
from utils.research import new_case, record_scan, save_case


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
        self.assertEqual(result["scan_issues"], [{
            "scan": 2, "stopped": True, "invalid_timestamp": False, "stale_reviews": 1,
        }])
        self.assertEqual(result["findings"]["distinct"], 1)
        self.assertEqual(case, original)

    def test_carried_row_does_not_move_changed_evidence_to_new_scan(self):
        case = new_case()
        row = {"platform": "Example", "status": "found"}
        first = record_scan(case, "username", "demo", "standard", [row])
        set_review(case, first, row, state="reviewed")
        changed = {**row, "status": "unknown"}
        record_scan(case, "username", "demo", "standard", [changed])
        record_scan(case, "username", "demo", "standard", [
            {**changed, "retained_from_previous_scan": True},
        ])
        result = check_case(case)
        self.assertEqual(result["reviews"]["stale"], 1)
        self.assertEqual([issue["scan"] for issue in result["scan_issues"]], [2])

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

    def test_cli_strict_and_regular_exit_codes_keep_identifiers_private(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            case = new_case("PRIVATE")
            record_scan(case, "username", "PRIVATE", "standard", [], stopped=True)
            save_case(path, case)
            before = path.read_bytes()
            for flags, expected in (([], 0), (["--strict"], 1)):
                with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as exit_code:
                    main.main(["case-check", str(path), "--json", *flags])
                self.assertEqual(exit_code.exception.code, expected)
                self.assertEqual(json.loads(output.getvalue())["status"], "attention")
                self.assertNotIn("PRIVATE", output.getvalue())
            self.assertEqual(path.read_bytes(), before)
            path.write_text("not JSON", encoding="utf8")
            with self.assertRaises(SystemExit) as exit_code:
                main.main(["case-check", str(path)])
            self.assertEqual(exit_code.exception.code, 2)

    def test_desktop_checks_unsaved_case_in_selected_language(self):
        case = new_case("PRIVATE")
        record_scan(case, "username", "PRIVATE", "standard", [], stopped=True)
        original = deepcopy(case)
        window = Mock(_case=case)
        with using_language("tr"):
            ResearchTabMixin._check_open_case(window)
        window._show_document.assert_called_once()
        title, report = window._show_document.call_args.args
        self.assertEqual(title, "Vaka kontrolü")
        self.assertIn("Tarama #1: durduruldu", report)
        self.assertNotIn("PRIVATE", report)
        self.assertEqual(case, original)
