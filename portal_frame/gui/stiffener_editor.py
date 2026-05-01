"""Stiffener editor widget — visual segment bar + synchronised table.

Public API:
    StiffenerEditor(parent, *, member_label, available_sections, total_length_m,
                    initial_layout, on_change)

Properties:
    .layout -> StiffenerLayout (current state)
    .mirror -> bool (True = mirror left/right sides)
    .set_layout(layout)
    .set_total_length(L)
    .set_available_sections(names)
"""

import tkinter as tk
from tkinter import ttk

from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.gui.stiffener_editor_logic import (
    move_boundary, split_largest, delete_segment,
    snap_value, family_filter, MIN_SEG_M,
)

BAR_HEIGHT = 28
BAR_PAD = 4
HANDLE_W = 6
DEFAULT_SNAP = 0.1
SECTION_COLORS = {
    "base": "#7eb6ff",
    "S1":   "#5a8fd1",
    "S2":   "#2f5b9b",
    "fallback": "#888888",
}


class StiffenerEditor(ttk.Frame):
    def __init__(self, parent, *, member_label: str,
                 available_sections: list[str], total_length_m: float,
                 initial_layout: StiffenerLayout | None,
                 on_change=None):
        super().__init__(parent)
        self.member_label = member_label
        self.available_sections = list(available_sections)
        self.total_length_m = total_length_m
        self.on_change = on_change or (lambda layout: None)
        self._fetch_lookup = lambda: {}
        self._show_all = tk.BooleanVar(value=False)

        if initial_layout is None:
            base = (available_sections[0] if available_sections else "63020")
            initial_layout = StiffenerLayout(
                base_section=base,
                segments=[StiffenerSegment(total_length_m, base)],
            )
        self._layout = initial_layout

        self._build_ui()
        self.after_idle(self._refresh)  # defer until canvas is mapped and has real width

    # ── public API ──
    @property
    def layout(self) -> StiffenerLayout:
        return self._layout

    @property
    def mirror(self) -> bool:
        return self._mirror_var.get()

    def set_layout(self, layout: StiffenerLayout) -> None:
        self._layout = layout
        self._refresh()

    def set_total_length(self, L: float) -> None:
        self.total_length_m = L
        # Rescale segments proportionally to fit
        old_total = self._layout.total_length
        if old_total > 0:
            scale = L / old_total
            self._layout = StiffenerLayout(
                base_section=self._layout.base_section,
                segments=[
                    StiffenerSegment(s.length_m * scale, s.section_name)
                    for s in self._layout.segments
                ],
            )
        self._refresh()

    def set_available_sections(self, names: list[str]) -> None:
        self.available_sections = list(names)
        self._refresh()

    def set_mass_lookup(self, fetch_section_lookup) -> None:
        """Provide a `fetch_section_lookup() -> dict[str, CFS_Section]` callable."""
        self._fetch_lookup = fetch_section_lookup
        self._refresh()

    # ── UI build ──
    def _build_ui(self):
        self.columnconfigure(0, weight=1)
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew")
        ttk.Label(header, text=self.member_label,
                  font=("Segoe UI", 9, "bold")).pack(side="left")

        ttk.Label(header, text="  Base section:").pack(side="left")
        self._base_var = tk.StringVar(value=self._layout.base_section)
        self._base_combo = ttk.Combobox(
            header, textvariable=self._base_var, width=14,
            values=self.available_sections, state="readonly",
        )
        self._base_combo.pack(side="left", padx=(2, 8))
        self._base_combo.bind("<<ComboboxSelected>>", self._on_base_change)

        self._mirror_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(header, text="Mirror left/right",
                        variable=self._mirror_var,
                        command=self._fire).pack(side="left")

        self._canvas = tk.Canvas(
            self, height=BAR_HEIGHT + 2 * BAR_PAD, bg="#222831",
            highlightthickness=0,
        )
        self._canvas.grid(row=1, column=0, sticky="ew", pady=(6, 4))
        self._canvas.bind("<Configure>", lambda e: self._refresh())
        self._canvas.bind("<Button-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)
        self._dragging_handle = None

        # Table
        self._table_frame = ttk.Frame(self)
        self._table_frame.grid(row=2, column=0, sticky="ew", pady=(2, 4))

        # Buttons
        btns = ttk.Frame(self)
        btns.grid(row=3, column=0, sticky="ew")
        ttk.Button(btns, text="+ Add segment",
                   command=self._add_segment).pack(side="left")
        ttk.Button(btns, text="Reset to base section",
                   command=self._reset).pack(side="left", padx=(4, 0))
        ttk.Checkbutton(btns, text="Show all sections",
                        variable=self._show_all,
                        command=self._refresh).pack(side="right")

        # Mass readout label
        self._mass_label = ttk.Label(self, text="", font=("Consolas", 8),
                                     foreground="#bbbbbb", justify="left")
        self._mass_label.grid(row=4, column=0, sticky="w", pady=(2, 0))

    # ── refresh & paint ──
    def _refresh(self):
        self._draw_bar()
        self._draw_table()
        self.on_change(self._layout)
        self._update_mass_readout()

    def _draw_bar(self):
        self._canvas.delete("all")
        w = max(1, self._canvas.winfo_width())
        h = self._canvas.winfo_reqheight()
        if self.total_length_m <= 0:
            return
        x = BAR_PAD
        for s in self._layout.segments:
            seg_w = (s.length_m / self.total_length_m) * (w - 2 * BAR_PAD)
            color = self._color_for(s.section_name)
            self._canvas.create_rectangle(
                x, BAR_PAD, x + seg_w, BAR_PAD + BAR_HEIGHT,
                fill=color, outline="#111", width=1, tags=("seg",),
            )
            self._canvas.create_text(
                x + seg_w / 2, BAR_PAD + BAR_HEIGHT / 2,
                text=s.section_name, fill="white",
                font=("Segoe UI", 8),
            )
            x += seg_w
        # Handles
        x = BAR_PAD
        for i, s in enumerate(self._layout.segments[:-1]):
            x += (s.length_m / self.total_length_m) * (w - 2 * BAR_PAD)
            self._canvas.create_rectangle(
                x - HANDLE_W / 2, 0, x + HANDLE_W / 2, h,
                fill="#ddd", outline="#000", tags=(f"handle:{i}",),
            )

    def _color_for(self, name: str) -> str:
        if name.endswith("S2"):
            return SECTION_COLORS["S2"]
        if name.endswith("S1"):
            return SECTION_COLORS["S1"]
        if name == self._layout.base_section:
            return SECTION_COLORS["base"]
        return SECTION_COLORS["fallback"]

    def _draw_table(self):
        for w in self._table_frame.winfo_children():
            w.destroy()
        for col, hdr in enumerate(("From (m)", "To (m)", "Section", "")):
            ttk.Label(self._table_frame, text=hdr,
                      font=("Segoe UI", 8, "bold")).grid(
                row=0, column=col, sticky="w", padx=2)
        cumulative = 0.0
        names = (self.available_sections if self._show_all.get()
                 else family_filter(self.available_sections,
                                    self._layout.base_section))
        for i, s in enumerate(self._layout.segments):
            row = i + 1
            from_v = tk.StringVar(value=f"{cumulative:.2f}")
            to_v = tk.StringVar(value=f"{cumulative + s.length_m:.2f}")
            ttk.Entry(self._table_frame, textvariable=from_v, width=8).grid(
                row=row, column=0, padx=2)
            entry_to = ttk.Entry(self._table_frame, textvariable=to_v, width=8)
            entry_to.grid(row=row, column=1, padx=2)
            entry_to.bind("<Return>",
                          lambda e, idx=i, v=to_v: self._on_to_edit(idx, v))
            sec_var = tk.StringVar(value=s.section_name)
            cb = ttk.Combobox(self._table_frame, textvariable=sec_var,
                              values=names, width=14, state="readonly")
            cb.grid(row=row, column=2, padx=2)
            cb.bind("<<ComboboxSelected>>",
                    lambda e, idx=i, v=sec_var: self._on_section_edit(idx, v))
            ttk.Button(self._table_frame, text="×", width=2,
                       command=lambda idx=i: self._on_delete(idx)).grid(
                row=row, column=3, padx=2)
            cumulative += s.length_m

    # ── event handlers ──
    def _on_press(self, e):
        # Identify which handle (if any) was clicked; use find_overlapping so
        # text labels above handle rects don't shadow the hit test.
        items = self._canvas.find_overlapping(
            e.x - HANDLE_W, e.y - HANDLE_W, e.x + HANDLE_W, e.y + HANDLE_W
        )
        self._dragging_handle = None
        for iid in items:
            for t in self._canvas.gettags(iid):
                if t.startswith("handle:"):
                    self._dragging_handle = int(t.split(":", 1)[1])
                    return

    def _on_base_change(self, _e):
        new_base = self._base_var.get()
        old_base = self._layout.base_section
        def remap(name):
            if name == old_base:
                return new_base
            if name == old_base + "S1":
                return new_base + "S1"
            if name == old_base + "S2":
                return new_base + "S2"
            return name
        self._layout = StiffenerLayout(
            base_section=new_base,
            segments=[StiffenerSegment(s.length_m, remap(s.section_name))
                      for s in self._layout.segments],
        )
        self._refresh()

    def _on_drag(self, e):
        self._move_handle_to(e.x)

    def _on_release(self, _e):
        self._dragging_handle = None

    def _move_handle_to(self, px):
        if self._dragging_handle is None:
            return
        w = max(1, self._canvas.winfo_width())
        frac = (px - BAR_PAD) / (w - 2 * BAR_PAD)
        new_pos_m = max(0.0, min(self.total_length_m, frac * self.total_length_m))
        new_pos_m = snap_value(new_pos_m, DEFAULT_SNAP)
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=move_boundary(
                self._layout.segments, self._dragging_handle,
                new_pos_m, self.total_length_m,
            ),
        )
        self._refresh()

    def _on_to_edit(self, idx, var):
        try:
            new_to = float(var.get())
        except ValueError:
            return self._refresh()
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=move_boundary(
                self._layout.segments, idx, new_to, self.total_length_m,
            ),
        )
        self._refresh()

    def _on_section_edit(self, idx, var):
        new_name = var.get()
        new_segs = list(self._layout.segments)
        new_segs[idx] = StiffenerSegment(new_segs[idx].length_m, new_name)
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section, segments=new_segs,
        )
        self._refresh()

    def _on_delete(self, idx):
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=delete_segment(self._layout.segments, idx),
        )
        self._refresh()

    def _add_segment(self):
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=split_largest(self._layout.segments,
                                   self._layout.base_section),
        )
        self._refresh()

    def _reset(self):
        self._layout = StiffenerLayout(
            base_section=self._layout.base_section,
            segments=[StiffenerSegment(self.total_length_m,
                                       self._layout.base_section)],
        )
        self._refresh()

    def _fire(self):
        self.on_change(self._layout)

    def _update_mass_readout(self):
        try:
            lookup = self._fetch_lookup()
        except Exception:
            lookup = {}
        DENSITY = 7850.0
        total = 0.0
        lines = []
        for s in self._layout.segments:
            sec = lookup.get(s.section_name)
            kg_m = (DENSITY * sec.Ax * 1e-6) if sec else 0.0
            mass = s.length_m * kg_m
            total += mass
            lines.append(
                f"  {s.section_name:>12s}  "
                f"{s.length_m:5.2f} m  ×  {kg_m:5.2f} kg/m  =  {mass:6.2f} kg"
            )
        lines.append(f"{'Total':>50}  {total:6.2f} kg")
        self._mass_label.config(text="\n".join(lines))
