import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import main
from gui.tabs.intelligence import IntelligenceTabMixin
from utils.language import using_language
from utils.research import new_case, record_scan, save_case
from utils.timeline_export import timeline_csv


class CaseTimelineCliTests(unittest.TestCase):
    def test_exports_saved_events_and_neutralizes_spreadsheet_formulas(self):
        case = new_case()
        record_scan(case, "mentions", "@Example", "standard", [{
            "status": "possible",
            "public_metadata": {
                "source_url": "https://news.google.com/rss/search?q=example",
                "records": [
                    {"url": "https://example.org/new", "title": "=2+2", "published": "2025-01-02"},
                    {"url": "https://example.org/old", "title": "Earlier", "published": "2025-01-01"},
                ],
            },
        }])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            save_case(path, case)
            original = path.read_bytes()
            outputs = {}
            for option in ("--json", "--csv"):
                with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                    main.main(["case-timeline", str(path), option])
                self.assertEqual(code.exception.code, 0)
                outputs[option] = out.getvalue()
            events = json.loads(outputs["--json"])["events"]
            self.assertEqual([event["title"] for event in events], ["Earlier", "=2+2"])
            self.assertEqual(events[1]["time_kind"], "published")
            csv_rows = list(csv.DictReader(io.StringIO(outputs["--csv"])))
            self.assertEqual(csv_rows[1]["title"], "'=2+2")
            self.assertEqual(csv_rows[1]["target"], "'@Example")
            self.assertEqual(csv_rows[1]["source_kind"], "news_feed")
            self.assertEqual(path.read_bytes(), original)

    def test_date_and_date_type_filters_apply_before_event_cap(self):
        case = new_case()
        record_scan(case, "mentions", "Example", "standard", [{
            "status": "possible",
            "public_metadata": {"records": [
                {"url": "https://example.org/earlier", "published": "2025-01-01"},
                {"url": "https://example.org/undated"},
                {"url": "https://example.org/match", "published": "2025-01-03T01:00:00+03:00"},
            ]},
        }])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            save_case(path, case)
            with (patch("utils.research.MAX_TIMELINE_EVENTS", 1),
                  redirect_stdout(io.StringIO()) as out,
                  self.assertRaises(SystemExit) as code):
                main.main(["case-timeline", str(path), "--time-kind", "published",
                           "--from", "2025-01-02", "--to", "2025-01-02"])
            self.assertEqual(code.exception.code, 0)
            event, = json.loads(out.getvalue())["events"]
            self.assertEqual(event["url"], "https://example.org/match")

            for bounds in (["--from", "2025-02-30"], ["--from", "2025-01-02", "--to", "2025-01-01"]):
                with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as code:
                    main.main(["case-timeline", str(path), *bounds])
                self.assertEqual(code.exception.code, 2)

    def test_desktop_date_type_filter_hides_other_observations(self):
        case = new_case()
        record_scan(case, "mentions", "Example", "standard", [{
            "status": "possible",
            "public_metadata": {"records": [
                {"url": "https://example.org/news", "title": "Published", "date": "2025-01-01T01:00:00+00:00",
                 "published": "2025-01-01"},
                {"url": "https://example.org/undated", "title": "Undated"},
            ]},
        }])
        window = Mock(_case=case, timeline_date_filter=Mock())
        window.timeline_date_filter.get.return_value = "Yayın tarihi"
        with using_language("tr"):
            IntelligenceTabMixin._render_case_timeline(window)
        report = window._set_box.call_args.args[1]
        self.assertIn("Published", report)
        self.assertNotIn("Undated", report)

    def test_desktop_export_matches_cli_and_preserves_open_case(self):
        case = new_case()
        record_scan(case, "mentions", "Example", "standard", [{
            "status": "possible",
            "public_metadata": {"records": [
                {"url": "https://example.org/news", "title": "İstanbul", "published": "2025-01-01"},
                {"url": "https://example.org/undated", "title": "Undated"},
            ]},
        }])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "case.mesa.json")
            save_case(path, case)
            original = path.read_bytes()
            window = Mock(_case=case, _case_path=path, timeline_date_filter=Mock())
            window.timeline_date_filter.get.return_value = "Yayın tarihi"
            with (using_language("tr"),
                  patch("gui.tabs.intelligence.filedialog.asksaveasfilename") as save_dialog,
                  patch("gui.tabs.intelligence.messagebox.showinfo"),
                  patch("gui.tabs.intelligence.messagebox.showerror") as error):
                IntelligenceTabMixin._render_case_timeline(window)
                for file_format in ("csv", "json"):
                    destination = Path(folder, "timeline." + file_format)
                    save_dialog.return_value = str(destination)
                    IntelligenceTabMixin._export_visible_timeline(window, file_format)
                    with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                        main.main(["case-timeline", str(path), "--time-kind", "published", "--" + file_format])
                    self.assertEqual(code.exception.code, 0)
                    self.assertEqual(destination.read_bytes(), out.getvalue().encode("utf-8"))
                save_dialog.return_value = str(path)
                IntelligenceTabMixin._export_visible_timeline(window, "json")
                error.assert_called_once()
                self.assertEqual(path.read_bytes(), original)

    def test_csv_preserves_embedded_carriage_return_within_one_cell(self):
        exported = timeline_csv([{"title": "First line\rSecond line", "time_kind": "published"}])
        row, = csv.DictReader(io.StringIO(exported, newline=""))
        self.assertEqual(row["title"], "First line\rSecond line")
        self.assertEqual(row["time_kind"], "published")
