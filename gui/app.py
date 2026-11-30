from __future__ import annotations

from utils.language import message

import logging
import queue
import threading
import tkinter as tk

from PIL import Image, ImageTk

from gui.tabs.osint import OsintTabMixin
from gui.tabs.reports import ReportsMixin
from gui.tabs.research import ResearchTabMixin
from gui.tabs.intelligence import IntelligenceTabMixin
from gui.widgets.common import MesaTabview, build_fonts, configure_theme, ctk
from gui.widgets.terminal import TERMINAL_COLORS, TerminalOutputMixin
from gui.widgets.results import ScanResultsMixin
from gui.workers import UiWorkerMixin
from utils.app_logging import configure_logging, get_logger, safe_log
from utils.app_paths import resource_path
from utils.branding import ACCENT, BORDER, CONTROL, FOREGROUND, HOVER, INK, MUTED, SURFACE
from utils.profiles import DEFAULT_SCAN_PROFILE
from utils.runtime import validate_runtime
from utils import __version__


LOG_PREVIEW_HEIGHT = 32
LOG_EXPANDED_HEIGHT = 140


LOGGER = get_logger("gui")


class MesaApp(
    ctk.CTk,
    UiWorkerMixin,
    TerminalOutputMixin,
    ScanResultsMixin,
    ReportsMixin,
    ResearchTabMixin,
    IntelligenceTabMixin,
    OsintTabMixin,
):
    """Mesa's existing root window and shared GUI state."""

    def __init__(self):
        configure_theme()
        configure_logging()
        super().__init__()
        self._ui_queue = queue.Queue()
        self._ui_state_lock = threading.Lock()
        self._closing = threading.Event()
        self._queue_after_id = None
        self._terminal_line_count = 0
        self.profile_var = tk.StringVar(value=DEFAULT_SCAN_PROFILE)
        self.health_live_var = tk.IntVar(value=0)

        self.title(message('Mesa - Digital Footprint OSINT', 'Mesa - Dijital Ayak İzi OSINT'))
        scaling = self._get_window_scaling()
        width = min(1180, int(self.winfo_screenwidth() / scaling) - 60)
        height = min(860, int(self.winfo_screenheight() / scaling) - 100)
        self.geometry(f'{width}x{height}+16+16')
        self.minsize(min(1040, width), min(740, height))

        self.bg_color = INK
        self.fg_color = TERMINAL_COLORS['body']
        self.font_terminal, self.font_ui = build_fonts()
        self.configure(fg_color=INK)
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        self._setup_header()
        self._setup_scan_status()
        self._setup_tabs()
        self._setup_terminal()
        self.bind("<Control-l>", lambda event: self._focus_osint(self.osint_entry))
        self.bind("<Control-f>", lambda event: self._focus_osint(self.result_search))
        self._initialize_runtime_status()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._schedule_ui_drain()

    def _setup_header(self):
        self.header_frame = ctk.CTkFrame(
            self, fg_color=SURFACE, border_color=BORDER, border_width=1, corner_radius=12,
        )
        self.header_frame.grid(row=0, column=0, sticky="ew", padx=24, pady=(16, 8))
        self.header_frame.grid_columnconfigure(2, weight=1)
        ctk.CTkFrame(self.header_frame, width=3, height=42, fg_color=ACCENT).grid(
            row=0, column=0, padx=(14, 8), pady=12,
        )

        logo_path = resource_path("assets", "mesa-logo.png")
        if logo_path.exists():
            with Image.open(logo_path) as source_image:
                icon = source_image.copy()
            self.window_icon = ImageTk.PhotoImage(icon, master=self)
            self.iconphoto(True, self.window_icon)
            self.logo_image = ctk.CTkImage(light_image=icon, dark_image=icon, size=(44, 44))
            self.lbl_logo = ctk.CTkLabel(self.header_frame, image=self.logo_image, text="")
            self.lbl_logo.grid(row=0, column=1, padx=(0, 10))

        identity = ctk.CTkFrame(self.header_frame, fg_color="transparent")
        identity.grid(row=0, column=2, sticky="w", pady=10)
        self.lbl_title = ctk.CTkLabel(
            identity, text="Mesa", height=28, font=ctk.CTkFont(size=26, weight="bold"),
            text_color=FOREGROUND,
        )
        self.lbl_title.pack(anchor="w")
        ctk.CTkLabel(
            identity, text=message('Digital footprint OSINT', 'Dijital ayak izi ve gizlilik'), height=18, text_color=MUTED,
        ).pack(anchor="w")
        ctk.CTkLabel(
            self.header_frame, text=f"v{__version__}", text_color=MUTED, font=self.font_terminal,
        ).grid(row=0, column=3, padx=16)

    def _setup_scan_status(self):
        status = ctk.CTkFrame(self, fg_color="transparent")
        status.grid(row=1, column=0, sticky="ew", padx=24, pady=(0, 4))
        status.grid_columnconfigure(0, weight=1)
        self.scan_status = ctk.CTkLabel(
            status, text=message('Ready · Start a search', 'Hazır · Bir arama başlatın'), text_color=MUTED, anchor="w", height=28,
        )
        self.scan_status.grid(row=0, column=0, sticky="ew", padx=(0, 12))
        self.scan_progress = ctk.CTkProgressBar(
            status, width=142, height=5, fg_color=BORDER, progress_color=ACCENT,
        )
        self.scan_progress.set(0)
        self.scan_progress.grid(row=0, column=1, padx=(0, 12))
        self.pause_scan_button = ctk.CTkButton(
            status, text=message('Pause', 'Beklet'), width=74, height=28, state="disabled",
            command=self._toggle_scan_pause, fg_color=CONTROL,
        )
        self.pause_scan_button.grid(row=0, column=2, padx=(0, 6))
        self.stop_scan_button = ctk.CTkButton(
            status, text=message('Stop', 'Durdur'), width=74, height=28, state="disabled",
            command=self._stop_scan, fg_color=CONTROL, border_width=1,
            border_color=BORDER, hover_color="#71394c",
        )
        self.stop_scan_button.grid(row=0, column=3)

    def _setup_tabs(self):
        self.tabview = MesaTabview(
            self,
            width=720,
            height=500,
            fg_color=INK,
            segmented_button_fg_color=CONTROL,
            segmented_button_selected_color=HOVER,
            segmented_button_selected_hover_color=HOVER,
            segmented_button_unselected_color=CONTROL,
            segmented_button_unselected_hover_color=HOVER,
        )
        self.tabview.grid(row=2, column=0, sticky="nsew", padx=18, pady=(0, 8))
        self.tabview.add("OSINT")
        self.tabview.add(message('Investigation', 'Araştırma'))
        self.setup_osint_tab()
        self.setup_research_tab()

    def _focus_osint(self, widget):
        if self.tabview.get() != "OSINT":
            self.tabview.set("OSINT")
        widget.focus_set()
        return "break"

    def _setup_terminal(self):
        self.log_frame = ctk.CTkFrame(
            self, fg_color=SURFACE, corner_radius=10, border_width=1, border_color=BORDER,
        )
        self.log_frame.grid(row=3, column=0, sticky="ew", padx=24, pady=(0, 12))
        self.log_frame.grid_columnconfigure(1, weight=1)
        self.lbl_term = ctk.CTkLabel(
            self.log_frame, text=message('Activity log', 'İşlem günlüğü'), text_color=MUTED, height=24,
            font=ctk.CTkFont(size=12, weight="bold"),
        )
        self.lbl_term.grid(row=0, column=0, sticky="nw", padx=12, pady=8)
        self._log_expanded = False
        self.log_toggle = ctk.CTkButton(
            self.log_frame, text=message('Expand', 'Genişlet'), width=78, height=24, command=self._toggle_log,
            fg_color=CONTROL, hover_color=HOVER,
        )
        self.log_toggle.grid(row=0, column=2, sticky="ne", padx=8, pady=7)
        self.terminal = ctk.CTkTextbox(
            self.log_frame, height=LOG_PREVIEW_HEIGHT, fg_color=SURFACE, text_color=self.fg_color,
            font=self.font_terminal, wrap="word", state="disabled",
        )
        self.terminal.grid(row=0, column=1, sticky="ew", pady=3)
        for category, color in TERMINAL_COLORS.items():
            self.terminal.tag_config(category, foreground=color)

    def _toggle_log(self):
        self._log_expanded = not self._log_expanded
        self.terminal.configure(height=LOG_EXPANDED_HEIGHT if self._log_expanded else LOG_PREVIEW_HEIGHT)
        self.log_toggle.configure(text=message('Collapse', 'Küçült') if self._log_expanded else message('Expand', 'Genişlet'))

    def _initialize_runtime_status(self):
        self.print_to_terminal("root@mesa:~# System initialized.")
        self.print_to_terminal("root@mesa:~# Modules loaded. Awaiting instructions...\n")
        runtime_state = validate_runtime()
        for warning in runtime_state.get("warnings", []):
            self.print_to_terminal(f"  [i] Runtime warning: {warning}")
        if runtime_state.get("warnings"):
            safe_log(
                LOGGER,
                logging.WARNING,
                "GUI runtime validation warnings: %s",
                runtime_state.get("warnings"),
            )
        self._refresh_cached_health_summary()


def launch() -> None:
    """Run the GUI directly while keeping main.py's explicit GUI path unchanged."""
    app = MesaApp()
    app.mainloop()
