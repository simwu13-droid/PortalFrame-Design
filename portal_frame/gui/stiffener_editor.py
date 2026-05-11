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

from portal_frame.gui.theme import COLORS, FONT, FONT_BOLD, FONT_SMALL, FONT_MONO
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.gui.stiffener_editor_logic import (
    move_boundary, split_largest, delete_segment,
    snap_value, family_filter, MIN_SEG_M,
)

def _bind_tooltip(widget, text: str) -> None:
    """Attach a hover tooltip to any tkinter widget."""
    _tip = [None]

    def _show(e):
        _tip[0] = tk.Toplevel(widget)
        _tip[0].wm_overrideredirect(True)
        _tip[0].wm_geometry(f"+{e.x_root + 12}+{e.y_root + 16}")
        tk.Label(_tip[0], text=text, bg="#2a2a2a", fg="#b0b0b0",
                 relief="solid", borderwidth=1, padx=5, pady=3,
                 font=FONT_SMALL, justify="left").pack()

    def _hide(_e):
        if _tip[0]:
            _tip[0].destroy()
            _tip[0] = None

    widget.bind("<Enter>", _show, add="+")
    widget.bind("<Leave>", _hide, add="+")


BAR_HEIGHT = 28
BAR_PAD = 4
HANDLE_W = 6
DEFAULT_SNAP = 0.1
SECTION_COLORS = {
    "base": "#7eb6ff",   # blue
    "S1":   "#98c379",   # green
    "S2":   "#e5c07b",   # amber
    "fallback": "#888888",
}
HANDLE_FILL = "#cccccc"
HANDLE_OUTLINE = COLORS["accent"]
SEG_OUTLINE = COLORS["border"]


class StiffenerEditor(tk.Frame):
    def __init__(self, parent, *, member_label: str,
                 available_sections: list[str], total_length_m: float,
                 initial_layout: StiffenerLayout | None,
                 on_change=None):
        super().__init__(parent, bg=COLORS["bg_panel"])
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

    def initialize_fresh(self, section_name: str, total_length_m: float) -> None:
        """Reset to a single segment with the given section and length."""
        self.total_length_m = max(0.1, total_length_m)
        self._base_var.set(section_name)
        self._layout = StiffenerLayout(
            base_section=section_name,
            segments=[StiffenerSegment(self.total_length_m, section_name)],
        )
        self._refresh()

    # ── UI build ──
    def _build_ui(self):
        bg = COLORS["bg_panel"]
        self.columnconfigure(0, weight=1)

        header = tk.Frame(self, bg=bg)
        header.grid(row=0, column=0, sticky="ew")
        tk.Label(header, text=self.member_label, font=FONT_BOLD,
                 fg=COLORS["fg_bright"], bg=bg).pack(side="left")

        tk.Label(header, text="  Base section:", font=FONT,
                 fg=COLORS["fg"], bg=bg).pack(side="left")
        self._base_var = tk.StringVar(value=self._layout.base_section)
        self._base_combo = ttk.Combobox(
            header, textvariable=self._base_var, width=14,
            values=self.available_sections, state="readonly", font=FONT_MONO,
        )
        self._base_combo.pack(side="left", padx=(4, 10))
        self._base_combo.bind("<<ComboboxSelected>>", self._on_base_change)

        self._mirror_var = tk.BooleanVar(value=True)
        tk.Checkbutton(
            header, text="Mirror left/right", variable=self._mirror_var,
            font=FONT, fg=COLORS["fg"], bg=bg,
            selectcolor=COLORS["bg_input"],
            activebackground=bg, activeforeground=COLORS["fg"],
            highlightthickness=0, bd=0,
            command=self._fire,
        ).pack(side="left")

        self._canvas = tk.Canvas(
            self, height=BAR_HEIGHT + 2 * BAR_PAD, bg=COLORS["canvas_bg"],
            highlightthickness=1, highlightbackground=COLORS["border"],
        )
        self._canvas.grid(row=1, column=0, sticky="ew", pady=(6, 4))
        self._canvas.bind("<Configure>", lambda e: self._refresh())
        self._canvas.bind("<Button-1>", self._on_press)
        self._canvas.bind("<B1-Motion>", self._on_drag)
        self._canvas.bind("<ButtonRelease-1>", self._on_release)
        self._dragging_handle = None

        # Table
        self._table_frame = tk.Frame(self, bg=bg)
        self._table_frame.grid(row=2, column=0, sticky="ew", pady=(2, 4))

        # Buttons
        btns = tk.Frame(self, bg=bg)
        btns.grid(row=3, column=0, sticky="ew")
        btn_kw = dict(
            font=FONT, fg=COLORS["fg"], bg=COLORS["bg_input"],
            activebackground=COLORS["hud_bg_hover"], activeforeground=COLORS["fg_bright"],
            relief="flat", bd=0, padx=8, pady=2, cursor="hand2",
        )
        tk.Button(btns, text="+ Add segment",
                  command=self._add_segment, **btn_kw).pack(side="left")
        tk.Button(btns, text="Reset to base section",
                  command=self._reset, **btn_kw).pack(side="left", padx=(4, 0))
        show_all_cb = tk.Checkbutton(
            btns, text="Show all sections", variable=self._show_all,
            font=FONT, fg=COLORS["fg"], bg=bg,
            selectcolor=COLORS["bg_input"],
            activebackground=bg, activeforeground=COLORS["fg"],
            highlightthickness=0, bd=0,
            command=self._refresh,
        )
        show_all_cb.pack(side="right")
        _bind_tooltip(show_all_cb,
                      "Unchecked: show only sections in the same family as\n"
                      "the base section (e.g. 63020N / S1 / S2 only).\n"
                      "Checked: show every CFS section in the library.")

        # Mass readout label
        self._mass_label = tk.Label(
            self, text="", font=FONT_MONO, fg=COLORS["fg_dim"], bg=bg,
            justify="left", anchor="w",
        )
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
                fill=color, outline=SEG_OUTLINE, width=1, tags=("seg",),
            )
            self._canvas.create_text(
                x + seg_w / 2, BAR_PAD + BAR_HEIGHT / 2,
                text=s.section_name, fill=COLORS["fg_bright"],
                font=FONT_SMALL,
            )
            x += seg_w
        # Handles
        x = BAR_PAD
        for i, s in enumerate(self._layout.segments[:-1]):
            x += (s.length_m / self.total_length_m) * (w - 2 * BAR_PAD)
            self._canvas.create_rectangle(
                x - HANDLE_W / 2, 0, x + HANDLE_W / 2, h,
                fill=HANDLE_FILL, outline=HANDLE_OUTLINE,
                tags=(f"handle:{i}",),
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
        bg = COLORS["bg_panel"]
        for w in self._table_frame.winfo_children():
            w.destroy()
        for col, hdr in enumerate(("From (m)", "To (m)", "Section", "")):
            tk.Label(self._table_frame, text=hdr, font=FONT_BOLD,
                     fg=COLORS["fg_dim"], bg=bg).grid(
                row=0, column=col, sticky="w", padx=2)
        cumulative = 0.0
        names = (self.available_sections if self._show_all.get()
                 else family_filter(self.available_sections,
                                    self._layout.base_section))

        def _entry(parent, var, width):
            return tk.Entry(
                parent, textvariable=var, width=width, font=FONT_MONO,
                bg=COLORS["bg_input"], fg=COLORS["fg_bright"],
                insertbackground=COLORS["fg_bright"],
                relief="flat", borderwidth=0,
                highlightthickness=1, highlightcolor=COLORS["accent"],
                highlightbackground=COLORS["border"],
            )

        for i, s in enumerate(self._layout.segments):
            row = i + 1
            from_v = tk.StringVar(value=f"{cumulative:.2f}")
            to_v = tk.StringVar(value=f"{cumulative + s.length_m:.2f}")
            from_entry = _entry(self._table_frame, from_v, 8)
            from_entry.configure(state="readonly", readonlybackground=bg,
                                 fg=COLORS["fg_dim"])
            from_entry.grid(row=row, column=0, padx=2, pady=1)
            entry_to = _entry(self._table_frame, to_v, 8)
            entry_to.grid(row=row, column=1, padx=2, pady=1)
            entry_to.bind("<Return>",
                          lambda e, idx=i, v=to_v: self._on_to_edit(idx, v))
            sec_var = tk.StringVar(value=s.section_name)
            cb = ttk.Combobox(self._table_frame, textvariable=sec_var,
                              values=names, width=14, state="readonly",
                              font=FONT_MONO)
            cb.grid(row=row, column=2, padx=2, pady=1)
            cb.bind("<<ComboboxSelected>>",
                    lambda e, idx=i, v=sec_var: self._on_section_edit(idx, v))
            tk.Button(
                self._table_frame, text="×", width=2,
                font=FONT_BOLD, fg=COLORS["error"], bg=COLORS["bg_input"],
                activebackground=COLORS["hud_bg_hover"],
                activeforeground=COLORS["fg_bright"],
                relief="flat", bd=0, cursor="hand2",
                command=lambda idx=i: self._on_delete(idx),
            ).grid(row=row, column=3, padx=2, pady=1)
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
