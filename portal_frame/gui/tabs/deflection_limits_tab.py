"""Deflection Limits tab — apex deflection + eave drift limits (wind/EQ/dead)."""

import tkinter as tk
from tkinter import ttk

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
