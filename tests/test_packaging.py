import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from osint.services import EMAIL_PLATFORMS_PATH
from osint.username_checker import PLATFORMS_PATH
from utils.app_paths import launcher_arguments, resource_path


class PackagingConfigTests(unittest.TestCase):
    def test_pyproject_exposes_mesa_entry_point(self):
        text = Path("pyproject.toml").read_text(encoding="utf-8")

        self.assertIn('name = "mesa-privacy-toolkit"', text)
        self.assertIn('mesa = "main:main"', text)
        self.assertIn('version = { attr = "utils.__version__" }', text)
        self.assertIn(
            'packages = ["assets", "footprint", "osint", "utils", "gui", "gui.tabs", "gui.widgets"]',
            text,
        )
        self.assertIn('py-modules = ["main", "setup_context_menu"]', text)
        self.assertIn(
            'assets = ["mesa-logo.png", "mesa-banner.png", "mesa-theme.json"]',
            text,
        )
        self.assertIn('osint = ["*.json"]', text)

    def test_catalog_paths_exist(self):
        self.assertTrue(EMAIL_PLATFORMS_PATH.exists())
        self.assertTrue(PLATFORMS_PATH.exists())
        self.assertTrue(resource_path("assets", "mesa-logo.png").exists())
        self.assertTrue(resource_path("assets", "mesa-banner.png").exists())
        self.assertTrue(resource_path("assets", "mesa-theme.json").is_file())


class RuntimePathTests(unittest.TestCase):
    def test_launcher_arguments_use_main_script_in_source_mode(self):
        with (
            patch("utils.app_paths.is_frozen", return_value=False),
            patch("utils.app_paths.project_root", return_value=Path("C:/Mesa")),
            patch("utils.app_paths.sys.executable", "C:/Python/python.exe"),
        ):
            command = launcher_arguments("--version")

        self.assertEqual(command[0], "C:/Python/python.exe")
        self.assertEqual(command[1], str(Path("C:/Mesa") / "main.py"))
        self.assertEqual(command[2], "--version")

    def test_launcher_arguments_use_executable_when_frozen(self):
        with (
            patch("utils.app_paths.is_frozen", return_value=True),
            patch("utils.app_paths.sys.executable", "C:/Apps/Mesa/Mesa.exe"),
        ):
            command = launcher_arguments("--version")

        self.assertEqual(command[0], str(Path("C:/Apps/Mesa/Mesa.exe")))
        self.assertEqual(command[1], "--version")

    def test_resource_path_prefers_bundle_dir_when_frozen(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            bundle = Path(temp_dir)
            bundled_asset = bundle / "assets" / "mesa-logo.png"
            bundled_asset.parent.mkdir(parents=True)
            bundled_asset.write_bytes(b"logo")

            with (
                patch("utils.app_paths.is_frozen", return_value=True),
                patch("utils.app_paths.bundle_root", return_value=bundle),
            ):
                resolved = resource_path("assets", "mesa-logo.png")

        self.assertEqual(resolved, bundled_asset)


if __name__ == "__main__":
    unittest.main()
