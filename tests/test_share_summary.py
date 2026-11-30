import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import main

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

    def test_cli_exports_count_only_json_csv_and_html(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "input.json")
            output = Path(folder, "share.html")
            source.write_text(json.dumps({"osint_username": {
                "target": "PRIVATE-TARGET", "results": [{"status": "found", "url": "https://example.org/PRIVATE"}],
            }}), encoding="utf8")
            args = ["share", str(source), "--lang", "tr"]
            with patch("main.handle_username") as scan:
                with redirect_stdout(io.StringIO()) as stdout, self.assertRaises(SystemExit) as code:
                    main.main([*args, "--json"])
                self.assertEqual(code.exception.code, 0)
                self.assertEqual(json.loads(stdout.getvalue())["row_count"], 1)
                self.assertNotIn("PRIVATE", stdout.getvalue())
                with redirect_stdout(io.StringIO()) as stdout, self.assertRaises(SystemExit) as code:
                    main.main([*args, "--csv"])
                self.assertEqual(code.exception.code, 0)
                row, = csv.DictReader(io.StringIO(stdout.getvalue()))
                self.assertEqual(row["kind"], "username")
                self.assertEqual(row["found"], "1")
                self.assertNotIn("PRIVATE", stdout.getvalue())
                with self.assertRaises(SystemExit) as code:
                    main.main([*args, "--html", str(output)])
                self.assertEqual(code.exception.code, 0)
                scan.assert_not_called()
            html = output.read_text(encoding="utf8")
            self.assertIn("Paylaşım özeti", html)
            self.assertNotIn("PRIVATE", html)

    def test_no_dates_keeps_counts_without_timestamps(self):
        summary = build_share_summary({
            "version": 1, "scans": [{"kind": "domain", "checked_at": "2026-11-20T13:00:00Z", "rows": []}],
        }, include_dates=False)
        self.assertIsNone(summary["months"])
        self.assertEqual(summary["scan_count"], 1)

    def test_desktop_exports_current_case_without_metadata_or_months(self):
        from gui.tabs.research import ResearchTabMixin

        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder, "share.html")
            window = Mock()
            window._case_path = None
            window._case = {
                "version": 1, "title": "PRIVATE TITLE",
                "scans": [{"kind": "username", "checked_at": "2026-11-20T12:00:00Z", "rows": []}],
            }
            with patch("gui.tabs.research.filedialog.asksaveasfilename", return_value=str(output)):
                ResearchTabMixin._export_share_summary(window)
            html = output.read_text(encoding="utf8")
            self.assertIn("Sharing summary", html)
            self.assertNotIn("PRIVATE", html)
            self.assertNotIn("Period:", html)
            self.assertNotIn("Generated:</strong>", html)
            self.assertEqual(window._case["title"], "PRIVATE TITLE")
