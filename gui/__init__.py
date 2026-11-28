"""Public compatibility exports for the Mesa GUI."""

from gui.app import LOGGER, MesaApp, launch

TrackherApp = MesaApp
from gui.widgets.terminal import TERMINAL_MAX_LINES, TERMINAL_RETAIN_LINES

__all__ = [
    "LOGGER",
    "TERMINAL_MAX_LINES",
    "TERMINAL_RETAIN_LINES",
    "MesaApp",
    "TrackherApp",
    "launch",
]
