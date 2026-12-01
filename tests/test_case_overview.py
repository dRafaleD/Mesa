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

from utils.case_check import check_case
from utils.case_overview import case_overview
from utils.case_queue import case_queue
from utils.research import new_case, record_scan, save_case


class CaseOverviewTests(unittest.TestCase):
    def test_overview_reuses_checks_and_queue_without_leaking_case_contents(self):
        case = new_case("PRIVATE_TITLE")
        record_scan(case, "domain", "secret.example", "standard", [
            {"platform": f"private-{number}", "status": "found"} for number in range(7)
        ], stopped=True)
        record_scan(case, "domain", "secret.example", "standard", [])
        record_scan(case, "username", "PRIVATE_TARGET", "quick", [])
        before = deepcopy(case)

        from utils.finding_reviews import index_case_observations
        with patch("utils.case_overview.index_case_observations", wraps=index_case_observations) as index:
            result = case_overview(case)
        index.assert_called_once()
        self.assertEqual(result["diagnostics"], check_case(case))
        self.assertEqual(result["scan_types"], [
            {"kind": "domain", "scans": 2, "stopped": 1},
            {"kind": "username", "scans": 1, "stopped": 0},
        ])
        queue = case_queue(case)
        self.assertEqual(result["queue"]["totals"], queue["totals"])
        self.assertEqual(result["queue"]["locations"], queue["locations"][:5])
        self.assertEqual(result["queue"]["omitted_locations"], 2)
        self.assertNotIn("PRIVATE", repr(result))
        self.assertNotIn("secret.example", repr(result))
        self.assertNotIn("private-0", repr(result))
        self.assertEqual(case, before)

    def test_empty_case_has_no_scan_types_or_review_locations(self):
        result = case_overview(new_case())
        self.assertEqual(result["diagnostics"]["status"], "ok")
        self.assertEqual(result["scan_types"], [])
        self.assertEqual(result["queue"]["locations"], [])
        self.assertEqual(result["queue"]["matching"], 0)

    def test_cli_json_reads_overview_without_changing_case(self):
        case = new_case("PRIVATE_TITLE")
        record_scan(case, "domain", "secret.example", "standard", [], stopped=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            save_case(path, case)
            original = path.read_bytes()
            with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                main.main(["case-overview", str(path), "--json"])
            self.assertEqual(code.exception.code, 0)
            self.assertEqual(json.loads(out.getvalue()), case_overview(case))
            self.assertEqual(path.read_bytes(), original)

    def test_desktop_overview_displays_localized_attention_and_queue(self):
        case = new_case()
        record_scan(case, "domain", "secret.example", "standard", [
            {"platform": "private", "status": "found"},
        ], stopped=True)
        window = Mock(_case=case)
        with using_language("tr"):
            ResearchTabMixin._show_case_overview(window)
        title, report = window._show_document.call_args.args
        self.assertEqual(title, "Vaka özeti")
        self.assertIn("Tarama #1: durduruldu", report)
        self.assertIn("Tarama #1, satır #1", report)
        self.assertNotIn("secret.example", report)
