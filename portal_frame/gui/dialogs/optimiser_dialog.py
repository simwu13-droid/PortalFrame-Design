"""Stiffener optimiser dialog — section family + segment cap + progress."""

import threading
import tkinter as tk
from tkinter import ttk

from portal_frame.gui.theme import COLORS, FONT
from portal_frame.standards.stiffener_optimiser import (
    find_lightest_layout, OptimiserInputs,
)


class OptimiserDialog(tk.Toplevel):
    """Modal dialog. Caller passes `OptimiserInputs` plus a callback
    `on_result(result)` that receives the OptimiserResult (or None).
    """

    def __init__(self, parent, *, inputs: OptimiserInputs,
                 available_sections: list,
                 on_result):
        super().__init__(parent)
        self.title("Suggest stiffener layout")
        self.configure(bg=COLORS["bg_panel"])
        self.transient(parent)
        self.grab_set()

        self.inputs = inputs
        self.available_sections = list(available_sections)
        self.on_result = on_result
        self._cancel = False
        self._worker = None

        self._build_ui()

    def _build_ui(self):
        outer = tk.Frame(self, bg=COLORS["bg_panel"], padx=12, pady=10)
        outer.pack(fill="both", expand=True)

        tk.Label(outer, text="Section family (column + rafter)",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"],
                 font=FONT).pack(anchor="w")

        self._section_vars = {}
        sec_frame = tk.Frame(outer, bg=COLORS["bg_panel"])
        sec_frame.pack(fill="x", pady=(2, 8))
        for name in self.available_sections:
            v = tk.BooleanVar(value=False)
            self._section_vars[name] = v
            tk.Checkbutton(sec_frame, text=name, variable=v,
                           bg=COLORS["bg_panel"], fg=COLORS["fg"],
                           selectcolor=COLORS["bg_panel"]).pack(anchor="w")

        row2 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row2.pack(fill="x", pady=(0, 8))
        tk.Label(row2, text="Max segments per member",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._max_seg = tk.IntVar(value=2)
        ttk.Combobox(row2, values=[1, 2, 3], textvariable=self._max_seg,
                     state="readonly", width=4).pack(side="left", padx=6)

        row3 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row3.pack(fill="x", pady=(0, 8))
        tk.Label(row3, text="Break-point snap (m)",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._snap = tk.DoubleVar(value=0.5)
        ttk.Combobox(row3, values=[0.25, 0.5, 1.0], textvariable=self._snap,
                     state="readonly", width=6).pack(side="left", padx=6)

        self._progress = ttk.Progressbar(outer, mode="determinate")
        self._progress.pack(fill="x", pady=(8, 4))
        self._status = tk.Label(outer, text="Idle", bg=COLORS["bg_panel"],
                                fg=COLORS["fg"])
        self._status.pack(anchor="w")

        btns = tk.Frame(outer, bg=COLORS["bg_panel"])
        btns.pack(fill="x", pady=(10, 0))
        ttk.Button(btns, text="Run", command=self._run).pack(side="right")
        ttk.Button(btns, text="Cancel", command=self._on_cancel).pack(
            side="right", padx=(0, 6))

    def _run(self):
        family = [n for n, v in self._section_vars.items() if v.get()]
        if not family:
            self._status.config(text="Select at least one section.")
            return
        max_seg = int(self._max_seg.get())
        snap = float(self._snap.get())
        self._cancel = False
        self._progress.config(value=0, maximum=1)
        self._status.config(text="Searching...")

        def _bg():
            def _progress_cb(done, total):
                self.after(0, lambda: self._update_progress(done, total))
                return not self._cancel
            try:
                result = find_lightest_layout(
                    self.inputs,
                    column_family=family,
                    rafter_family=family,
                    column_max_segments=max_seg,
                    rafter_max_segments=max_seg,
                    snap_m=snap,
                    progress=_progress_cb,
                )
            except Exception as exc:
                self.after(0, lambda: self._status.config(
                    text=f"Error: {exc}"))
                self.after(0, lambda: self.on_result(None))
                return
            self.after(0, lambda: self._finish(result))

        self._worker = threading.Thread(target=_bg, daemon=True)
        self._worker.start()

    def _update_progress(self, done, total):
        self._progress.config(value=done, maximum=total)
        self._status.config(text=f"{done}/{total} layouts evaluated")

    def _on_cancel(self):
        self._cancel = True
        self.after(100, self.destroy)

    def _finish(self, result):
        if self._cancel:
            return
        if result is None:
            self._status.config(text="No passing layout found.")
        else:
            self._status.config(
                text=f"Best layout: {result.mass_kg:.1f} kg total mass")
        self.on_result(result)
        self.after(800, self.destroy)
