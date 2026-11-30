import hashlib
import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import main
from gui.tabs.research import ResearchTabMixin
from utils.language import using_language
from utils.case_integrity import fingerprint_case


class CaseIntegrityTests(unittest.TestCase):
    def test_cli_distinguishes_calculation_match_mismatch_and_input_errors(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            raw = b"{}"
            path.write_bytes(raw)
            digest = hashlib.sha256(raw).hexdigest()
            for extra, status, match in (
                ([], 0, None),
                (["--expect", digest.upper()], 0, True),
                (["--expect", "0" * 64], 1, False),
            ):
                with redirect_stdout(io.StringIO()) as out, self.assertRaises(SystemExit) as code:
                    main.main(["case-fingerprint", str(path), "--json", *extra])
                self.assertEqual(code.exception.code, status)
                self.assertEqual(json.loads(out.getvalue()), {
                    "schema_version": 1, "type": "mesa_case_fingerprint", "algorithm": "sha256",
                    "sha256": digest, "size_bytes": 2, "matches": match,
                })
            with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as code:
                main.main(["case-fingerprint", str(path), "--expect", "invalid"])
            self.assertEqual(code.exception.code, 2)
            self.assertEqual(path.read_bytes(), raw)

    def test_corrupt_case_can_be_compared_and_retains_size_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            path.write_bytes(b"{}")
            expected = fingerprint_case(path)["sha256"]
            path.write_bytes(b"\xff\n")
            self.assertFalse(fingerprint_case(path, expected)["matches"])
            with patch("utils.research.MAX_CASE_BYTES", 1), self.assertRaises(ValueError):
                fingerprint_case(path, expected)

    def test_desktop_reports_match_for_chosen_file_and_handles_cancel(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory, "case.mesa.json")
            path.write_bytes(b"{}")
            digest = fingerprint_case(path)["sha256"]
            window = Mock(_case_path=path)
            with (using_language("tr"),
                  patch("gui.tabs.research.filedialog.askopenfilename", return_value=str(path)),
                  patch("gui.tabs.research.simpledialog.askstring", return_value=digest) as prompt):
                ResearchTabMixin._show_case_fingerprint(window)
                title, report = window._show_document.call_args.args
                self.assertEqual(title, "Dosya bütünlüğü")
                self.assertIn("Dosya özeti eşleşiyor", report)
                self.assertIn(digest, report)
                prompt.return_value = None
                window._show_document.reset_mock()
                ResearchTabMixin._show_case_fingerprint(window)
                window._show_document.assert_not_called()
