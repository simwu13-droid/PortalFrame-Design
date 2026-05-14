"""Wind tab — surface-pressure table with wind-case dropdown."""

import tkinter as tk

from portal_frame.gui.theme import COLORS, FONT, FONT_BOLD, FONT_SMALL, FONT_MONO
from portal_frame.gui.widgets import LabeledEntry
from portal_frame.gui.dialogs import WindSurfacePanel


def build_wind_tab(app, parent):
    pad = {"padx": 10, "pady": (0, 2)}

    app._section_header(parent, "WIND PARAMETERS  (NZS 1170.2:2021)")

    wind_param_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
    wind_param_frame.pack(fill="x", padx=10, pady=(0, 4))

    app.qu = LabeledEntry(wind_param_frame, "qu (ULS pressure)", 1.2, "kPa", width=6)
    app.qu.pack(fill="x", pady=(0, 2))

    app.qs = LabeledEntry(wind_param_frame, "qs (SLS pressure)", 0.9, "kPa", width=6)
    app.qs.pack(fill="x", pady=(0, 2))

    app.kc_e = LabeledEntry(wind_param_frame, "Kc,e (external)", 0.8, "", width=6)
    app.kc_e.pack(fill="x", pady=(0, 2))

    app.kc_i = LabeledEntry(wind_param_frame, "Kc,i (internal)", 1.0, "", width=6)
    app.kc_i.pack(fill="x", pady=(0, 2))

    tk.Label(wind_param_frame, text="Cp,i  (internal pressure - Table 5.1)",
             font=FONT_BOLD, fg=COLORS["fg_dim"], bg=COLORS["bg_panel"],
             anchor="w").pack(fill="x", pady=(4, 2))

    cpi_grid = tk.Frame(wind_param_frame, bg=COLORS["bg_panel"])
    cpi_grid.pack(fill="x", pady=(0, 4))

    app.cpi_uplift_var = tk.StringVar(value="0.2")
    app.cpi_downward_var = tk.StringVar(value="-0.3")

    for i, (label, var) in enumerate([
        ("Cp,i (max uplift)", app.cpi_uplift_var),
        ("Cp,i (max downward)", app.cpi_downward_var),
    ]):
        tk.Label(cpi_grid, text=label, font=FONT_SMALL, fg=COLORS["fg"],
                 bg=COLORS["bg_panel"], anchor="w", width=22
                 ).grid(row=i, column=0, sticky="w", padx=(0, 4))
        tk.Entry(cpi_grid, textvariable=var, font=FONT_MONO, width=7,
                 bg=COLORS["bg_input"], fg=COLORS["fg_bright"],
                 insertbackground=COLORS["fg_bright"], relief="flat",
                 highlightthickness=1, highlightcolor=COLORS["accent"],
                 highlightbackground=COLORS["border"]
                 ).grid(row=i, column=1, padx=2, pady=1)

    tk.Label(wind_param_frame, text="Cp,e  (external - Table 5.2A)",
             font=FONT_BOLD, fg=COLORS["fg_dim"], bg=COLORS["bg_panel"],
             anchor="w").pack(fill="x", pady=(4, 2))

    cp_grid = tk.Frame(wind_param_frame, bg=COLORS["bg_panel"])
    cp_grid.pack(fill="x", pady=(0, 4))

    app.cp_vars = {}
    for i, (label, key, default) in enumerate([
        ("Windward Wall", "cp_ww", 0.7),
    ]):
        tk.Label(cp_grid, text=label, font=FONT_SMALL, fg=COLORS["fg"],
                 bg=COLORS["bg_panel"], anchor="w", width=22
                 ).grid(row=i, column=0, sticky="w", padx=(0, 4))
        var = tk.StringVar(value=str(default))
        tk.Entry(cp_grid, textvariable=var, font=FONT_MONO, width=7,
                 bg=COLORS["bg_input"], fg=COLORS["fg_bright"],
                 insertbackground=COLORS["fg_bright"], relief="flat",
                 highlightthickness=1, highlightcolor=COLORS["accent"],
                 highlightbackground=COLORS["border"]
                 ).grid(row=i, column=1, padx=2, pady=1)
        app.cp_vars[key] = var

    tk.Label(wind_param_frame,
             text="Leeward Cp,e from Table 5.2(B) by d/b ratio\n"
                  "Roof zones from Table 5.3(A) by h/d ratio\n"
                  "Side wall zones from Table 5.2(C)",
             font=FONT_SMALL, fg=COLORS["fg_dim"], bg=COLORS["bg_panel"],
             anchor="w", justify="left").pack(fill="x", pady=(2, 4))

    tk.Button(
        wind_param_frame, text="  AUTO GENERATE 8 CASES  ", font=FONT_BOLD,
        fg=COLORS["fg_bright"], bg="#2d7d46",
        activebackground="#3a9d5a", activeforeground=COLORS["fg_bright"],
        relief="flat", cursor="hand2", padx=12, pady=4,
        command=app._auto_generate_wind_cases
    ).pack(fill="x", pady=(6, 4))

    app._section_header(parent, "WIND COEFFICIENTS  (Cp,e per surface)")

    app.wind_table = WindSurfacePanel(
        parent,
        get_geometry_fn=app._get_h_and_depth,
        get_wind_params_fn=app._get_wind_params,
        on_change_fn=app._on_wind_table_change,
        on_case_select_fn=app._on_wind_case_select,
    )
    app.wind_table.pack(fill="x", padx=10, pady=(0, 8))

    # Trace wind params so pe/pnet update when qu/kc/cpi change
    def _trigger_recalc():
        app.wind_table._schedule_recalc()
    for widget in [app.qu, app.qs, app.kc_e, app.kc_i]:
        widget.bind_change(_trigger_recalc)
    app.cpi_uplift_var.trace_add("write", lambda *_: _trigger_recalc())
    app.cpi_downward_var.trace_add("write", lambda *_: _trigger_recalc())

    # Editing the Windward Wall Cp,e at the top requires re-populating the
    # surface table so the new value flows into W1-W4 case synthesis.
    for var in app.cp_vars.values():
        var.trace_add("write", lambda *_: app._auto_generate_wind_cases())

    # ── CANOPY WIND  (§B.4) ───────────────────────────────────────────────
    # Section header always visible; content frame shown/hidden by toggle.
    app._section_header(parent, "CANOPY WIND  (NZS 1170.2 §B.4)")
    canopy_wind_outer = tk.Frame(parent, bg=COLORS["bg_panel"])
    canopy_wind_outer.pack(fill="x")
    app._canopy_wind_frame = tk.Frame(canopy_wind_outer, bg=COLORS["bg_panel"])
    # Not packed initially — _on_canopy_toggle shows it when any canopy is on.

    cw_pad = {"padx": 10, "pady": (0, 2)}
    for side in ("left", "right"):
        prefix = f"canopy_{side}"
        label = "Left" if side == "left" else "Right"

        # Per-side outer always visible within the canopy wind frame.
        side_outer = tk.Frame(app._canopy_wind_frame, bg=COLORS["bg_panel"])
        side_outer.pack(fill="x")
        # Per-side inner is registered in _canopy_detail_frames so toggle
        # shows/hides it alongside the geometry/section/Le fields.
        side_inner = tk.Frame(side_outer, bg=COLORS["bg_panel"])
        if hasattr(app, "_canopy_detail_frames"):
            app._canopy_detail_frames[side].append(side_inner)

        mode_var = getattr(app, f"{prefix}_wind_mode", tk.StringVar(value="auto"))
        mode_row = tk.Frame(side_inner, bg=COLORS["bg_panel"])
        mode_row.pack(fill="x", padx=10, pady=(2, 2))
        tk.Label(mode_row, text=f"{label} canopy", font=FONT, fg=COLORS["fg"],
                 bg=COLORS["bg_panel"], width=14, anchor="w").pack(side="left")
        for val, txt in [("auto", "Auto §B.4"), ("manual", "Manual")]:
            tk.Radiobutton(
                mode_row, text=txt, variable=mode_var, value=val,
                font=FONT, fg=COLORS["fg"], bg=COLORS["bg_panel"],
                selectcolor=COLORS["bg_input"], activebackground=COLORS["bg_panel"],
                command=lambda s=side: app._on_wind_mode_change(s),
            ).pack(side="left", padx=(0, 8))

        manual_frame = tk.Frame(side_inner, bg=COLORS["bg_panel"])
        setattr(app, f"{prefix}_manual_frame", manual_frame)

        cpn_up_w = LabeledEntry(manual_frame, "Cp,n upper", 0.0, "")
        cpn_up_w.pack(fill="x", **cw_pad)
        setattr(app, f"{prefix}_cpn_upper", cpn_up_w)

        cpn_lo_w = LabeledEntry(manual_frame, "Cp,n lower", 0.0, "")
        cpn_lo_w.pack(fill="x", **cw_pad)
        setattr(app, f"{prefix}_cpn_lower", cpn_lo_w)

        for w in (cpn_up_w, cpn_lo_w):
            w.var.trace_add("write", lambda *_: app._on_frame_change())


def on_wind_table_change(app):
    """Called when user edits any Cp,e or Ka value in the surface table."""
    if not hasattr(app, 'load_case_var'):
        return  # still building UI
    app.refresh_load_case_list()
    app._update_preview()


def on_wind_case_select(app, case_name):
    """Called when user clicks a W1-W8 tab in the surface panel."""
    if case_name is None:
        app.load_case_var.set("(none)")
    else:
        # Find the matching entry in the load case dropdown
        try:
            cases = app._synthesize_wind_cases()
            for wc in cases:
                if wc.name == case_name:
                    app.load_case_var.set(f"{wc.name} - {wc.description}"[:50])
                    break
        except Exception:
            pass
    app._draw_preview()
