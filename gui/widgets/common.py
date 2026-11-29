from __future__ import annotations

import platform

from utils.app_paths import resource_path

try:
    import customtkinter as ctk
except ImportError as exc:
    raise ImportError(
        "customtkinter eksik; 'pip install -r requirements.txt' calistirin"
    ) from exc


class MesaTabview(ctk.CTkTabview):
    """Keep the most recently selected tab when a delayed cleanup runs."""

    def _grid_forget_all_tabs(self, exclude_name=None):
        # CustomTkinter's set() schedules cleanup using the former selection.
        # Mouse clicks and keyboard navigation can switch again before it runs.
        current = self.get() if exclude_name is not None else None
        super()._grid_forget_all_tabs(exclude_name=current)


def configure_theme() -> None:
    """Apply the existing application-wide CustomTkinter theme."""
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme(str(resource_path("assets", "mesa-theme.json")))


def build_fonts() -> tuple[ctk.CTkFont, ctk.CTkFont]:
    """Return the existing platform-appropriate terminal and UI fonts."""
    font_map = {
        "Windows": ("Consolas", "Segoe UI"),
        "Darwin": ("Menlo", "Helvetica Neue"),
        "Linux": ("DejaVu Sans Mono", "DejaVu Sans"),
    }
    terminal_font, ui_font = font_map.get(platform.system(), ("Courier", "Helvetica"))
    return (
        ctk.CTkFont(family=terminal_font, size=13),
        ctk.CTkFont(family=ui_font, size=13, weight="bold"),
    )


def format_result_sample(items: list[dict], key: str, limit: int = 5) -> str:
    """Build a short, deduplicated sample string from result rows."""
    labels: list[str] = []
    for item in items:
        value = str(item.get(key, "")).strip()
        if not value or value in labels:
            continue
        labels.append(value)
        if len(labels) >= limit:
            break

    if not labels:
        return ""
    suffix = " ..." if len(items) > len(labels) else ""
    return ", ".join(labels) + suffix
