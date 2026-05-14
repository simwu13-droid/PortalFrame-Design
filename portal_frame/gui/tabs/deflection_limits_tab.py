"""Deflection Limits tab — apex deflection + eave drift limits (wind/EQ/dead)."""

import tkinter as tk

from portal_frame.gui.theme import COLORS, FONT
from portal_frame.gui.widgets import LabeledEntry


def build_deflection_limits_tab(app, parent):
    """Populate the Deflection Limits tab using app's existing LabeledEntry widgets."""
    pad = {"padx": 10, "pady": (0, 2)}

    app._section_header(parent, "APEX DEFLECTION  (vertical)")

    app.apex_limit_wind = LabeledEntry(
        parent, "Wind limit          span /", 180, "")
    app.apex_limit_wind.pack(fill="x", **pad)
    app.apex_limit_wind.bind_change(app._on_design_input_change)

    app.apex_limit_eq = LabeledEntry(
        parent, "Earthquake limit    span /", 360, "")
    app.apex_limit_eq.pack(fill="x", **pad)
    app.apex_limit_eq.bind_change(app._on_design_input_change)

    app.apex_limit_dead = LabeledEntry(
        parent, "Dead load limit     span /", 360, "")
    app.apex_limit_dead.pack(fill="x", **pad)
    app.apex_limit_dead.bind_change(app._on_design_input_change)

    app._section_header(parent, "EAVE DRIFT  (horizontal)")

    app.drift_limit_wind = LabeledEntry(
        parent, "Wind limit          h /", 150, "")
    app.drift_limit_wind.pack(fill="x", **pad)
    app.drift_limit_wind.bind_change(app._on_design_input_change)

    app.drift_limit_eq = LabeledEntry(
        parent, "Earthquake SLS limit h /", 200, "")
    app.drift_limit_eq.pack(fill="x", **pad)
    app.drift_limit_eq.bind_change(app._on_design_input_change)

    app.drift_limit_eq_uls = LabeledEntry(
        parent, "Earthquake ULS limit h /", 40, "")
    app.drift_limit_eq_uls.pack(fill="x", **pad)
    app.drift_limit_eq_uls.bind_change(app._on_design_input_change)

    app.drift_kdm = LabeledEntry(
        parent, "EQ ULS drift factor k_dm", 1.2, "")
    app.drift_kdm.pack(fill="x", **pad)
    app.drift_kdm.bind_change(app._on_design_input_change)

    # ── CANOPY TIP  (shown when any canopy is enabled) ────────────────────
    app._section_header(parent, "CANOPY TIP  (vertical)")
    canopy_outer = tk.Frame(parent, bg=COLORS["bg_panel"])
    canopy_outer.pack(fill="x")
    app._canopy_sls_frame = tk.Frame(canopy_outer, bg=COLORS["bg_panel"])
    # Not packed initially — _on_canopy_toggle shows it when a canopy is on.

    app.canopy_tip_ratio_wind = tk.DoubleVar(value=120.0)
    app.canopy_tip_ratio_eq   = tk.DoubleVar(value=240.0)
    sls_row = tk.Frame(app._canopy_sls_frame, bg=COLORS["bg_panel"])
    sls_row.pack(fill="x", padx=10, pady=(2, 2))
    tk.Label(sls_row, text="Canopy tip defl.", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"], width=16, anchor="w").pack(side="left")
    tk.Label(sls_row, text="wind P/", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"]).pack(side="left")
    tk.Entry(sls_row, textvariable=app.canopy_tip_ratio_wind, width=5,
             font=FONT, bg=COLORS["bg_input"], fg=COLORS["fg"],
             insertbackground=COLORS["fg"]).pack(side="left", padx=(0, 8))
    tk.Label(sls_row, text="EQ P/", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"]).pack(side="left")
    tk.Entry(sls_row, textvariable=app.canopy_tip_ratio_eq, width=5,
             font=FONT, bg=COLORS["bg_input"], fg=COLORS["fg"],
             insertbackground=COLORS["fg"]).pack(side="left")
