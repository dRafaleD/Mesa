import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, call, patch

import main
from gui.tabs.research import ResearchTabMixin
from utils.language import using_language
from utils.case_find import find_in_cases
from utils.research import new_case, record_scan, save_case


class CaseFindTests(unittest.TestCase):
    def test_cli_finds_matching_locations_and_keeps_unreadable_files_visible(self):
        with tempfile.TemporaryDirectory() as folder:
            selected = Path(folder, "selected.mesa.json")
            invalid = Path(folder, "invalid.mesa.json")
            unnamed = Path(folder, "unselected.mesa.json")
            case = new_case("PRIVATE_TITLE")
            record_scan(case, "username", "PRIVATE_TARGET", "standard", [
                {"platform": "Other", "status": "found"},
                {"platform": "İzmir", "detail": "PRIVATE_EVIDENCE", "retained_from_previous_scan": True},
                {"platform": "Example", "evidence_card": {"source_url": "https://example.org/izmir"}},
            ])
            save_case(selected, case)
            save_case(unnamed, case)
            invalid.write_text("broken", encoding="utf8")
            original = selected.read_bytes()
            with redirect_stdout(io.StringIO()) as output, self.assertRaises(SystemExit) as code:
                main.main(["case-find", "IZMIR", str(invalid), str(selected), "--json"])
            self.assertEqual(code.exception.code, 2)
            result = json.loads(output.getvalue())
            self.assertEqual(result["total_matches"], 2)
            self.assertFalse(result["files"][0]["readable"])
            self.assertEqual(result["locations"], [
                {"file": 2, "scan": 1, "row": 2, "carried": True},
                {"file": 2, "scan": 1, "row": 3, "carried": False},
            ])
            self.assertNotIn("PRIVATE", output.getvalue())
            self.assertNotIn(str(unnamed.name), output.getvalue())
            self.assertEqual(selected.read_bytes(), original)

    def test_location_limit_preserves_exact_total(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            case = new_case()
            record_scan(case, "domain", "example.org", "standard", [{"platform": "Example"}] * 3)
            save_case(path, case)
            with patch("utils.case_find.MAX_LOCATIONS", 2):
                result = find_in_cases("example", [path])
            self.assertEqual(result["total_matches"], 3)
            self.assertEqual(result["omitted_locations"], 1)
            self.assertEqual(len(result["locations"]), 2)

    def test_blank_query_and_empty_case_selection_are_rejected(self):
        with self.assertRaises(ValueError):
            find_in_cases("   ", [Path("case.mesa.json")])
        with self.assertRaises(ValueError):
            find_in_cases("example", [])

    def test_desktop_worker_posts_localized_results_and_restores_search(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            case = new_case()
            record_scan(case, "domain", "example.org", "standard", [{"platform": "Example"}])
            save_case(path, case)
            window = Mock()
            with using_language("tr"):
                ResearchTabMixin._search_selected_cases(window, "example", (path,))
            first, last = window.post_ui.call_args_list
            self.assertEqual(first.args[:2], (window._set_box, window.case_search_box))
            self.assertIn("Dosya #1, tarama #1, satır #1", first.args[2])
            self.assertEqual(last, call(window.case_search_button.configure, state="normal"))
