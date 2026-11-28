"""Resource and launcher helpers for source, installed, and frozen Mesa runs."""

from __future__ import annotations

import os
import platform
import sys
from pathlib import Path


def is_frozen() -> bool:
    """Return True when running from a frozen executable bundle."""
    return bool(getattr(sys, "frozen", False))


def project_root() -> Path:
    """Return the source or installed module root."""
    return Path(__file__).resolve().parent.parent


def bundle_root() -> Path:
    """Return the active bundle root when frozen, otherwise the project root."""
    if is_frozen():
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            return Path(meipass)
        return Path(sys.executable).resolve().parent
    return project_root()


def resource_path(*parts: str) -> Path:
    """Resolve a runtime resource from a frozen bundle or source tree."""
    relative = Path(*parts)
    candidates = [
        bundle_root() / relative,
        Path(sys.executable).resolve().parent / relative,
        Path(sys.prefix).resolve() / relative,
        project_root() / relative,
    ]
    for candidate in candidates:
        if candidate.exists():
            return candidate
    return project_root() / relative


def launcher_arguments(*args: str) -> list[str]:
    """Return a safe launcher command for scheduled or shell-integrated runs."""
    if is_frozen():
        return [str(Path(sys.executable)), *args]
    return [sys.executable, str(project_root() / "main.py"), *args]


def user_state_dir(component: str) -> Path:
    """Resolve Mesa state while continuing to use existing Trackher data."""
    variable = f"{component.upper()}_DIR"
    for prefix in ("MESA", "TRACKHER"):
        override = os.environ.get(f"{prefix}_{variable}", "").strip()
        if override:
            return Path(override).expanduser().resolve()

    home = Path.home()
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", home / "AppData" / "Local"))
        current_name, legacy_name = "Mesa", "Trackher"
    elif platform.system() == "Darwin":
        root = home / "Library" / "Application Support"
        current_name, legacy_name = "Mesa", "Trackher"
    else:
        root = Path(os.environ.get("XDG_STATE_HOME", home / ".local" / "state"))
        current_name, legacy_name = "mesa", "trackher"

    current = root / current_name / component
    legacy = root / legacy_name / component
    return legacy if not current.exists() and legacy.is_dir() else current
