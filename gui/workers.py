from __future__ import annotations

from contextlib import suppress
import queue
import threading
from contextvars import copy_context
import tkinter as tk


UI_BATCH_SIZE = 64


class UiWorkerMixin:
    """Keep background work and Tk main-thread updates safely separated."""

    def _schedule_ui_drain(self):
        if self._closing.is_set():
            return
        try:
            self._queue_after_id = self.after(50, self._drain_ui_queue)
        except tk.TclError:
            self._queue_after_id = None

    def _drain_ui_queue(self):
        """Deliver a bounded batch so continuous updates leave time for Tk events."""
        self._queue_after_id = None
        try:
            for _ in range(UI_BATCH_SIZE):
                if self._closing.is_set():
                    break
                try:
                    callback, args, kwargs = self._ui_queue.get_nowait()
                except queue.Empty:
                    break
                try:
                    callback(*args, **kwargs)
                except Exception as exc:
                    if not self._closing.is_set():
                        with suppress(RuntimeError, tk.TclError):
                            self._append_terminal(f"  [-] UI ERROR: {exc}")
                finally:
                    self._ui_queue.task_done()
        finally:
            self._schedule_ui_drain()

    def post_ui(self, callback, *args, **kwargs):
        with self._ui_state_lock:
            if self._closing.is_set():
                return
            self._ui_queue.put_nowait((callback, args, kwargs))

    def _discard_pending_ui_updates(self):
        while True:
            try:
                self._ui_queue.get_nowait()
                self._ui_queue.task_done()
            except queue.Empty:
                return

    def _on_close(self):
        if self._closing.is_set():
            return
        if self.__dict__.get('_case') is not None and not self._close_case_can_exit():
            return
        with self._ui_state_lock:
            if self._closing.is_set():
                return
            self._closing.set()
            self._discard_pending_ui_updates()

        after_id = self._queue_after_id
        self._queue_after_id = None
        if after_id is not None:
            try:
                self.after_cancel(after_id)
            except tk.TclError:
                pass
        control = self.__dict__.get("_scan_control")
        if control is not None:
            control.stopped.set()
        self.destroy()

    def run_in_thread(self, func, *args):
        if self._closing.is_set():
            return

        def runner():
            try:
                func(*args)
            except Exception as exc:
                self.print_to_terminal(f"  [-] ERROR: {exc}")

        context = copy_context()
        thread = threading.Thread(target=context.run, args=(runner,), daemon=True)
        thread.start()
