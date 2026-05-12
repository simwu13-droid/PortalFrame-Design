"""Stiffener optimiser dialog — section family + segment cap + progress."""

import os
import re
import threading
import time
import tkinter as tk
from tkinter import ttk

from portal_frame.gui.theme import COLORS, FONT
from portal_frame.standards.stiffener_optimiser import (
    find_lightest_layout, OptimiserInputs,
)


def _format_layout(layout, label: str) -> str:
    """One-line summary of a StiffenerLayout for the dialog preview."""
    if layout is None:
        return f"{label}: (no stiffener)"
    if len(layout.segments) == 1:
        seg = layout.segments[0]
        return f"{label}: {seg.section_name} (uniform {seg.length_m:.2f} m)"
    parts = []
    x = 0.0
    for seg in layout.segments:
        parts.append(f"{seg.section_name} [{x:.2f}-{x + seg.length_m:.2f} m]")
        x += seg.length_m
    return f"{label}: " + " + ".join(parts)


def _related_to_base(base_name: str, all_names: list[str]) -> set[str]:
    """Sections sharing the leading numeric stem with `base_name`.

    e.g. base "63020N" → matches "63020N", "63020S1", "63020S2".
    Requires the stem to be followed by a non-digit (or end of name) so
    "50020" does not match "500200".
    """
    if not base_name:
        return set()
    m = re.match(r"\d+", base_name)
    if not m:
        return {base_name} if base_name in all_names else set()
    stem = m.group(0)
    out: set[str] = set()
    for n in all_names:
        if n.startswith(stem) and (
                len(n) == len(stem) or not n[len(stem)].isdigit()):
            out.add(n)
    return out


class OptimiserDialog(tk.Toplevel):
    """Modal dialog. Caller passes `OptimiserInputs` plus a callback
    `on_result(result, *, apply_column, apply_rafter)` that receives the
    OptimiserResult (or None) and which members the user opted to update.
    """

    def __init__(self, parent, *, inputs: OptimiserInputs,
                 available_sections: list,
                 on_result,
                 column_base_name: str = "",
                 rafter_base_name: str = "",
                 held_column_layout=None,
                 held_rafter_layout=None,
                 allow_splits: bool = True):
        super().__init__(parent)
        self.title("Suggest stiffener layout")
        self.configure(bg=COLORS["bg_panel"])
        self.transient(parent)
        self.grab_set()

        self.inputs = inputs
        self.available_sections = list(available_sections)
        self.column_base_name = column_base_name
        self.rafter_base_name = rafter_base_name
        self.held_column_layout = held_column_layout
        self.held_rafter_layout = held_rafter_layout
        self.allow_splits = allow_splits
        self.on_result = on_result
        self._cancel = False
        self._worker = None

        self._build_ui()

    def _build_ui(self):
        outer = tk.Frame(self, bg=COLORS["bg_panel"], padx=12, pady=10)
        outer.pack(fill="both", expand=True)

        # Member selection — which sides to optimise.
        members_row = tk.Frame(outer, bg=COLORS["bg_panel"])
        members_row.pack(fill="x", pady=(0, 8))
        tk.Label(members_row, text="Optimise:",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"],
                 font=FONT).pack(side="left")
        self._opt_column = tk.BooleanVar(value=True)
        self._opt_rafter = tk.BooleanVar(value=True)
        tk.Checkbutton(members_row, text="Column", variable=self._opt_column,
                       bg=COLORS["bg_panel"], fg=COLORS["fg"],
                       selectcolor=COLORS["bg_panel"]).pack(side="left", padx=(8, 4))
        tk.Checkbutton(members_row, text="Rafter", variable=self._opt_rafter,
                       bg=COLORS["bg_panel"], fg=COLORS["fg"],
                       selectcolor=COLORS["bg_panel"]).pack(side="left", padx=4)

        tk.Label(outer, text="Section family (applied to selected members)",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"],
                 font=FONT).pack(anchor="w")

        defaults = (_related_to_base(self.column_base_name, self.available_sections)
                    | _related_to_base(self.rafter_base_name, self.available_sections))
        self._section_vars = {}
        sec_frame = tk.Frame(outer, bg=COLORS["bg_panel"])
        sec_frame.pack(fill="x", pady=(2, 8))
        for name in self.available_sections:
            v = tk.BooleanVar(value=name in defaults)
            self._section_vars[name] = v
            tk.Checkbutton(sec_frame, text=name, variable=v,
                           bg=COLORS["bg_panel"], fg=COLORS["fg"],
                           selectcolor=COLORS["bg_panel"]).pack(anchor="w")

        row2 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row2.pack(fill="x", pady=(0, 8))
        # When splits are disallowed (Member varies along beam = OFF), the
        # optimiser is restricted to uniform single-section layouts so the
        # segment selectors are forced to 1 and disabled.
        default_seg = 2 if self.allow_splits else 1
        seg_state = "readonly" if self.allow_splits else "disabled"
        tk.Label(row2, text="Max segments  - Column",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._col_max_seg = tk.IntVar(value=default_seg)
        ttk.Combobox(row2, values=[1, 2, 3], textvariable=self._col_max_seg,
                     state=seg_state, width=4).pack(side="left", padx=6)
        tk.Label(row2, text="Rafter",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left", padx=(12, 0))
        self._raf_max_seg = tk.IntVar(value=default_seg)
        ttk.Combobox(row2, values=[1, 2, 3], textvariable=self._raf_max_seg,
                     state=seg_state, width=4).pack(side="left", padx=6)
        if not self.allow_splits:
            tk.Label(row2, text="(splits disabled — toggle 'Member varies "
                                "along beam' to enable)",
                     bg=COLORS["bg_panel"], fg=COLORS["fg_dim"],
                     font=FONT).pack(side="left", padx=(12, 0))

        row3 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row3.pack(fill="x", pady=(0, 8))
        tk.Label(row3, text="Break-point snap (m)",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._snap = tk.DoubleVar(value=0.5)
        ttk.Combobox(row3, values=[0.25, 0.5, 1.0], textvariable=self._snap,
                     state="readonly", width=6).pack(side="left", padx=6)

        cpu_max = os.cpu_count() or 1
        row4 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row4.pack(fill="x", pady=(0, 8))
        tk.Label(row4, text="CPU cores",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        self._workers = tk.IntVar(value=min(4, cpu_max))
        ttk.Combobox(row4, values=list(range(1, cpu_max + 1)),
                     textvariable=self._workers,
                     state="readonly", width=4).pack(side="left", padx=6)
        tk.Label(row4, text=f"(machine has {cpu_max})",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")

        row5 = tk.Frame(outer, bg=COLORS["bg_panel"])
        row5.pack(fill="x", pady=(0, 8))
        tk.Label(row5, text="Solver mode",
                 bg=COLORS["bg_panel"], fg=COLORS["fg"]).pack(side="left")
        # Map user-facing label -> internal mode value.
        self._mode_labels = {
            "Optimal (provably optimal)": "optimal",
            "Fast (>=99% accuracy)": "fast",
            "Quickest (~90-95% accuracy)": "quickest",
        }
        self._mode_var = tk.StringVar(value="Optimal (provably optimal)")
        ttk.Combobox(row5, values=list(self._mode_labels.keys()),
                     textvariable=self._mode_var,
                     state="readonly", width=30).pack(side="left", padx=6)

        self._progress = ttk.Progressbar(outer, mode="determinate")
        self._progress.pack(fill="x", pady=(8, 4))
        status_row = tk.Frame(outer, bg=COLORS["bg_panel"])
        status_row.pack(fill="x")
        self._status = tk.Label(status_row, text="Idle", bg=COLORS["bg_panel"],
                                fg=COLORS["fg"])
        self._status.pack(side="left")
        self._elapsed = tk.Label(status_row, text="", bg=COLORS["bg_panel"],
                                 fg=COLORS["fg"])
        self._elapsed.pack(side="right")
        # Layout preview — populated after a successful run, blank otherwise.
        self._preview = tk.Label(outer, text="", bg=COLORS["bg_panel"],
                                 fg=COLORS["fg"], justify="left",
                                 anchor="w", wraplength=560)
        self._preview.pack(fill="x", pady=(4, 0))
        self._start_time = None
        self._tick_job = None

        btns = tk.Frame(outer, bg=COLORS["bg_panel"])
        btns.pack(fill="x", pady=(10, 0))
        self._action_btn = ttk.Button(btns, text="Run", command=self._run)
        self._action_btn.pack(side="right")
        ttk.Button(btns, text="Cancel", command=self._on_cancel).pack(
            side="right", padx=(0, 6))
        self._pending_result = None

    def _run(self):
        opt_col = bool(self._opt_column.get())
        opt_raf = bool(self._opt_rafter.get())
        if not (opt_col or opt_raf):
            self._status.config(text="Select at least one member to optimise.")
            return
        family = [n for n, v in self._section_vars.items() if v.get()]
        if not family:
            self._status.config(text="Select at least one section.")
            return
        col_max_seg = int(self._col_max_seg.get())
        raf_max_seg = int(self._raf_max_seg.get())
        snap = float(self._snap.get())
        workers = max(1, int(self._workers.get()))
        mode = self._mode_labels.get(self._mode_var.get(), "optimal")
        # Hold the unchecked side fixed at whatever layout the user currently has.
        column_family = family if opt_col else []
        rafter_family = family if opt_raf else []
        self._last_apply = (opt_col, opt_raf)
        self._cancel = False
        self._progress.config(value=0, maximum=1)
        self._status.config(text="Searching...")
        self._start_time = time.perf_counter()
        self._tick_elapsed()

        held_col = self.held_column_layout
        held_raf = self.held_rafter_layout

        def _bg():
            def _progress_cb(done, total):
                self.after(0, lambda: self._update_progress(done, total))
                return not self._cancel
            try:
                result = find_lightest_layout(
                    self.inputs,
                    column_family=column_family,
                    rafter_family=rafter_family,
                    column_max_segments=col_max_seg,
                    rafter_max_segments=raf_max_seg,
                    snap_m=snap,
                    progress=_progress_cb,
                    workers=workers,
                    mode=mode,
                    optimise_column=opt_col,
                    optimise_rafter=opt_raf,
                    held_column_layout=held_col,
                    held_rafter_layout=held_raf,
                )
            except Exception as exc:
                self.after(0, self._stop_timer)
                self.after(0, lambda: self._status.config(
                    text=f"Error: {exc}"))
                self.after(0, lambda: self.on_result(
                    None, apply_column=False, apply_rafter=False))
                return
            self.after(0, lambda: self._finish(result))

        self._worker = threading.Thread(target=_bg, daemon=True)
        self._worker.start()

    def _update_progress(self, done, total):
        self._progress.config(value=done, maximum=total)
        self._status.config(text=f"{done}/{total} layouts evaluated")

    def _tick_elapsed(self):
        if self._start_time is None:
            return
        self._elapsed.config(
            text=f"Elapsed: {time.perf_counter() - self._start_time:.1f}s")
        self._tick_job = self.after(100, self._tick_elapsed)

    def _stop_timer(self):
        if self._tick_job is not None:
            self.after_cancel(self._tick_job)
            self._tick_job = None

    def _on_cancel(self):
        self._cancel = True
        self._stop_timer()
        self.after(100, self.destroy)

    def _finish(self, result):
        if self._cancel:
            return
        self._stop_timer()
        elapsed = (time.perf_counter() - self._start_time
                   if self._start_time is not None else 0.0)
        self._elapsed.config(text=f"Elapsed: {elapsed:.1f}s")
        self._pending_result = result
        if result is None:
            self._status.config(text="No passing layout found.")
            self._preview.config(text="")
            # No layout to accept — let the user re-run or cancel.
            self._action_btn.config(text="Run", command=self._run)
        else:
            self._status.config(
                text=f"Best layout: {result.mass_kg:.1f} kg total mass — "
                     f"Accept to apply, Cancel to discard.")
            apply_col, apply_raf = getattr(self, "_last_apply", (True, True))
            preview_lines = []
            if apply_col:
                preview_lines.append(
                    _format_layout(result.column_layout, "Column"))
            if apply_raf:
                preview_lines.append(
                    _format_layout(result.rafter_layout, "Rafter"))
            self._preview.config(text="\n".join(preview_lines))
            self._action_btn.config(text="Accept", command=self._on_accept)

    def _on_accept(self):
        result = self._pending_result
        self._pending_result = None
        apply_col, apply_raf = getattr(self, "_last_apply", (True, True))
        if result is not None:
            self.on_result(result,
                           apply_column=apply_col,
                           apply_rafter=apply_raf)
        self.destroy()
