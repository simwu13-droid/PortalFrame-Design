"""Gravity Load tab — dead load (roof/wall), live load (roof), self-weight toggle."""

import tkinter as tk

from portal_frame.gui.theme import COLORS, FONT
from portal_frame.gui.widgets import LabeledEntry


def build_gravity_load_tab(app, parent):
    pad = {"padx": 10, "pady": (0, 2)}

    app._section_header(parent, "LOADS  (unfactored, kPa)")

    app.dead_roof = LabeledEntry(parent, "Dead Load - Roof (SDL)", 0.15, "kPa")
    app.dead_roof.pack(fill="x", **pad)
    app.dead_roof.bind_change(app._on_frame_change)

    app.dead_wall = LabeledEntry(parent, "Dead Load - Wall", 0.10, "kPa")
    app.dead_wall.pack(fill="x", **pad)
    app.dead_wall.bind_change(app._on_frame_change)

    app.live_roof = LabeledEntry(parent, "Live Load - Roof (Q)", 0.25, "kPa")
    app.live_roof.pack(fill="x", **pad)
    app.live_roof.bind_change(app._on_frame_change)

    app.self_weight_var = tk.BooleanVar(value=True)
    tk.Checkbutton(
        parent, text="Include self-weight in Dead Load case",
        variable=app.self_weight_var, font=FONT,
        fg=COLORS["fg"], bg=COLORS["bg_panel"],
        selectcolor=COLORS["bg_input"],
        activebackground=COLORS["bg_panel"],
        activeforeground=COLORS["fg"],
        command=app._on_frame_change
    ).pack(fill="x", padx=10, pady=(0, 4))
