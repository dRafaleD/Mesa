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
from utils.language import using_language
from utils.case_sources import case_sources
from utils.research import new_case, record_scan, save_case


class CaseSourcesTests(unittest.TestCase):
    def setUp(self):
        self.case = new_case("Private case")
        record_scan(self.case, "domain", "private.example", "standard", [
            {"response_evidence": {"source_url": "https://source.example/path?token=secret"},
             "url": "https://discarded.example"},
            {"evidence_card": {"source_url": "https://source.example./other", "source_type": "public_record_link"}},
            {"public_metadata": {"source_url": "https://İzmir.example/public"}},
            {"url": "https://mirror.example/handle", "retained_from_previous_scan": True},
            {"source_url": "http://127.0.0.1/private"},
            {"url": "https://user:pass@example.org/"},
        ])
        record_scan(self.case, "domain", "private.example", "quick", [
            {"evidence_card": {"source_url": "https://source.example/older", "source_type": "response"}},
        ])

    def test_rolls_up_hosts_without_urls_and_marks_missing_locations(self):
        original = deepcopy(self.case)
        result = case_sources(self.case)
        self.assertEqual(result["totals"], {
            "rows": 7, "response": 2, "recorded": 2, "result_link": 1, "missing_url": 2, "carried": 1,
        })
        self.assertEqual(result["hosts"][0], {"host": "source.example", "rows": 3})
        self.assertEqual(result["missing_locations"], [{"scan": 1, "row": 5}, {"scan": 1, "row": 6}])
        self.assertEqual(self.case, original)
        encoded = json.dumps(result)
        for fragment in ("token", "secret", "handle", "private.example", "discarded.example"):
            self.assertNotIn(fragment, encoded)

    def test_cli_scan_filter_uses_original_case_number(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            save_case(path, self.case)
            with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                main.main(["case-sources", str(path), "--scan", "2", "--json"])
            self.assertEqual(code.exception.code, 0)
            result = json.loads(out.getvalue())
            self.assertEqual(result["totals"]["rows"], 1)
            self.assertEqual([scan["scan"] for scan in result["scans"]], [2])
        with self.assertRaises(ValueError):
            case_sources(self.case, 0)

    def test_desktop_reports_selected_scan_only(self):
        window = Mock(_case=self.case, _case_scan_labels={"first": {}, "second": {}})
        window.case_scan_menu.get.return_value = "second"
        with using_language("tr"):
            ResearchTabMixin._show_scan_sources(window)
        title, report = window._show_document.call_args.args
        self.assertEqual(title, "Tarama kaynakları")
        self.assertIn("source.example · 1 satır", report)
        self.assertNotIn("mirror.example", report)
