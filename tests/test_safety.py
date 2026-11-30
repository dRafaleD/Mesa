import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import main as main_module
from main import build_parser, confirm_destructive_action
from utils.helpers import is_valid_username_query
from utils.reporter import export_to_html


class OutputAndCommandTests(unittest.TestCase):
    def test_no_argument_launches_terminal_home_and_exits_cleanly(self):
        with (
            patch("main.sys.argv", ["main.py"]),
            patch("main.show_home_screen") as home,
            patch("main.launch_gui") as launch_gui,
            self.assertRaises(SystemExit) as raised,
        ):
            main_module.main()

        self.assertEqual(raised.exception.code, 0)
        home.assert_called_once_with()
        launch_gui.assert_not_called()

    def test_gui_flag_launches_explicit_gui_mode(self):
        with (
            patch("main.sys.argv", ["main.py", "--gui"]),
            patch("main.show_home_screen") as home,
            patch("main.launch_gui") as launch_gui,
            self.assertRaises(SystemExit) as raised,
        ):
            main_module.main()

        self.assertEqual(raised.exception.code, 0)
        home.assert_not_called()
        launch_gui.assert_called_once()

    def test_html_report_escapes_dynamic_values(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "report.html"
            payload = "<script>alert('x')</script>"
            export_to_html(
                {
                    "osint_username": {
                        "target": payload,
                        "results": [
                            {
                                "platform": payload,
                                "url": payload,
                                "found": False,
                                "status": "unknown",
                            }
                        ],
                    }
                },
                str(output),
            )
            report = output.read_text(encoding="utf-8")

        self.assertNotIn("<script>", report)
        self.assertIn("&lt;script&gt;", report)

    def test_html_report_rejects_non_http_links(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            output = Path(temp_dir) / "report.html"
            export_to_html(
                {
                    "osint_username": {
                        "target": "test",
                        "results": [
                            {
                                "platform": "Unsafe",
                                "url": "javascript:alert(1)",
                                "found": True,
                                "status": "found",
                            }
                        ],
                    }
                },
                str(output),
            )
            report = output.read_text(encoding="utf-8")

        self.assertNotIn("javascript:", report)

    def test_noninteractive_destructive_action_requires_yes(self):
        args = build_parser().parse_args(["--clear-history"])
        fake_stdin = Mock()
        fake_stdin.isatty.return_value = False
        with patch("main.sys.stdin", fake_stdin):
            self.assertFalse(confirm_destructive_action(args))

        accepted = build_parser().parse_args(["--clear-history", "--yes"])
        self.assertTrue(confirm_destructive_action(accepted))

        simulated = build_parser().parse_args(["--clear-history", "--dry-run"])
        self.assertTrue(confirm_destructive_action(simulated))

    def test_retired_cleanup_arguments_are_rejected(self):
        parser = build_parser()
        for args in (["--clean-all"], ["--shred", "example.txt"], ["--schedule", "weekly"]):
            with self.subTest(args=args), self.assertRaises(SystemExit) as raised:
                parser.parse_args(args)
            self.assertEqual(raised.exception.code, 2)

    def test_history_preview_leaves_stored_scans_alone(self):
        with patch("main.clear_scan_history") as clear:
            main_module.main(["--clear-history", "--dry-run", "--no-banner"])
        clear.assert_not_called()

    def test_explicit_turkish_language_reaches_gui(self):
        from utils.language import language
        seen = []
        with patch("main.launch_gui", side_effect=lambda *_: seen.append(language())):
            with self.assertRaises(SystemExit) as raised:
                main_module.main(["--gui", "--lang", "tr"])
        self.assertEqual(raised.exception.code, 0)
        self.assertEqual(seen, ["tr"])

    def test_parser_accepts_show_manual_for_email_scans(self):
        args = build_parser().parse_args(["--email", "owner@example.test", "--show-manual"])

        self.assertEqual(args.email, "owner@example.test")
        self.assertTrue(args.show_manual)

    def test_parser_accepts_platform_health_flags(self):
        args = build_parser().parse_args(["--health-check", "--health-check-live"])

        self.assertTrue(args.health_check)
        self.assertTrue(args.health_check_live)

    def test_option_without_action_does_not_launch_gui(self):
        with (
            patch("main.sys.argv", ["main.py", "--dry-run", "--no-banner"]),
            patch("main.show_banner"),
            patch("argparse.ArgumentParser.print_help"),
            self.assertRaises(SystemExit) as raised,
        ):
            main_module.main()

        self.assertEqual(raised.exception.code, 2)

    def test_username_query_rejects_control_characters_and_extreme_length(self):
        self.assertTrue(is_valid_username_query("valid user-name"))
        self.assertFalse(is_valid_username_query("line\nbreak"))
        self.assertFalse(is_valid_username_query("x" * 101))


if __name__ == "__main__":
    unittest.main()
