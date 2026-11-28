"""Regression coverage for report writes and app-state compatibility."""

import os
from pathlib import Path
import platform
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from utils.app_paths import user_state_dir
from utils.atomic_write import write_atomic


class ExportTests(unittest.TestCase):
    def test_replacing_an_export_preserves_the_previous_copy_on_failure(self):
        with TemporaryDirectory() as directory:
            report = Path(directory) / "report.json"
            write_atomic(report, b"previous report")
            with patch.object(Path, "replace", side_effect=OSError("target locked")):
                with self.assertRaises(OSError):
                    write_atomic(report, b"new report")
            self.assertEqual(report.read_bytes(), b"previous report")
            self.assertEqual(list(report.parent.iterdir()), [report])

            write_atomic(report, b"new report")
            self.assertEqual(report.read_bytes(), b"new report")


class StateDirectoryTests(unittest.TestCase):
    def test_existing_state_is_used_until_a_mesa_directory_exists(self):
        with TemporaryDirectory() as directory:
            home = Path(directory).resolve()
            if os.name == "nt":
                root, current, legacy = home, "Mesa", "Trackher"
            elif platform.system() == "Darwin":
                root = home / "Library" / "Application Support"
                current, legacy = "Mesa", "Trackher"
            else:
                root, current, legacy = home, "mesa", "trackher"

            with patch.object(Path, "home", return_value=home), patch.dict(
                os.environ, {"LOCALAPPDATA": str(home), "XDG_STATE_HOME": str(home)}, clear=True
            ):
                mesa = root / current / "history"
                old = root / legacy / "history"
                self.assertEqual(user_state_dir("history"), mesa)
                old.mkdir(parents=True)
                self.assertEqual(user_state_dir("history"), old)
                mesa.mkdir(parents=True)
                self.assertEqual(user_state_dir("history"), mesa)

    def test_new_environment_override_takes_priority(self):
        old = Path("legacy-health").resolve()
        new = Path("mesa-health").resolve()
        with patch.dict(os.environ, {"TRACKHER_HEALTH_DIR": str(old)}, clear=True):
            self.assertEqual(user_state_dir("health"), old)
            with patch.dict(os.environ, {"MESA_HEALTH_DIR": str(new)}):
                self.assertEqual(user_state_dir("health"), new)
