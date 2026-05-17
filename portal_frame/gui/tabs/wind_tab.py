"""Wind tab — surface-pressure table with wind-case dropdown."""

import tkinter as tk

from portal_frame.gui.theme import COLORS, FONT_BOLD, FONT_SMALL, FONT_MONO
from portal_frame.gui.widgets import LabeledEntry
from portal_frame.gui.dialogs import WindSurfacePanel
from portal_frame.gui.dialogs.helpers import styled_entry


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

    # ── CANOPY WIND  (§B.4) — lives as a 3rd sub-tab in the WIND COEFFICIENTS panel
    if not hasattr(app, "_canopy_cpn_vars"):
        app._canopy_cpn_vars = {}

    _canopy_page = app.wind_table.add_sub_tab("Canopy")
    # Tab button starts hidden; shown by _on_canopy_toggle when any canopy is on.

    def _make_pnet_recalc(kav, cpnv, lbl):
        def _recalc(*_):
            try:
                pnet = float(kav.get()) * float(cpnv.get()) * app.qu.get()
                lbl.config(text=f"{pnet:+.2f}")
            except Exception:
                lbl.config(text="--")
            app._on_frame_change()
        return _recalc

    _all_pnet_recalcs = []

    def _build_canopy_table(parent, side):
        """Build a roof-style Surface/Ka/Cp,n/pnet table for one canopy side."""
        label = "Left" if side == "left" else "Right"
        prefix = f"canopy_{side}"

        header_lbl = tk.Label(
            parent,
            text=f"EXTERNAL — {label} Canopy (NZS §B.4 Table B.9)",
            font=FONT_BOLD, fg=COLORS["fg_dim"], bg=COLORS["bg_panel"],
            anchor="w")
        header_lbl.pack(fill="x", padx=4, pady=(6, 0))

        # ── Geometry ratios row ───────────────────────────────────────────
        # hc = attach height (read from geometry); wc = user-editable canopy
        # width (defaults to projection but may differ, e.g. full building width).
        # hc/h and hc/wc drive the §B.4 Table B.9 lookup.
        ratio_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
        ratio_frame.pack(fill="x", padx=4, pady=(2, 0))

        _DIM = dict(font=FONT_SMALL, fg=COLORS["fg_dim"], bg=COLORS["bg_panel"])
        _VAL = dict(font=FONT_MONO,  fg=COLORS["fg"],     bg=COLORS["bg_panel"])

        tk.Label(ratio_frame, text="hc:", **_DIM).pack(side="left")
        hc_lbl = tk.Label(ratio_frame, text="--", width=7, anchor="w", **_VAL)
        hc_lbl.pack(side="left", padx=(0, 10))

        tk.Label(ratio_frame, text="wc:", **_DIM).pack(side="left")
        wc_lbl = tk.Label(ratio_frame, text="--", width=7, anchor="w", **_VAL)
        wc_lbl.pack(side="left", padx=(0, 10))

        tk.Label(ratio_frame, text="h (avg):", **_DIM).pack(side="left")
        h_lbl = tk.Label(ratio_frame, text="--", width=7, anchor="w", **_VAL)
        h_lbl.pack(side="left")

        ratio2_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
        ratio2_frame.pack(fill="x", padx=4, pady=(0, 4))
        tk.Label(ratio2_frame, text="hc/h:", **_DIM).pack(side="left")
        hch_lbl = tk.Label(ratio2_frame, text="--", width=8, anchor="w", **_VAL)
        hch_lbl.pack(side="left", padx=(0, 10))
        tk.Label(ratio2_frame, text="hc/wc:", **_DIM).pack(side="left")
        hcwc_lbl = tk.Label(ratio2_frame, text="--", width=8, anchor="w", **_VAL)
        hcwc_lbl.pack(side="left")

        def _refresh_ratios(*_):
            try:
                geom = app._build_geometry()
                cfg = getattr(geom, f"canopy_{side}", None)
                hc = cfg.attach_height if cfg else 0.0
                # h = mean roof height (eave + ridge) / 2
                h = (geom.eave_height + geom.ridge_height) / 2.0
                wc_var = getattr(app, "_canopy_wc_vars", {}).get(side)
                try:
                    wc = float(wc_var.get()) if wc_var is not None else 0.0
                except (ValueError, AttributeError):
                    wc = 0.0
                hc_lbl.config(text=f"{hc:.2f} m")
                wc_lbl.config(text=f"{wc:.2f} m")
                h_lbl.config(text=f"{h:.2f} m")
                hch_lbl.config(text=f"{hc/h:.3f}" if h > 0 else "--")
                hcwc_lbl.config(text=f"{hc/wc:.3f}" if wc > 0 else "--")
            except Exception:
                pass

        _all_pnet_recalcs.append(_refresh_ratios)
        # Register so geometry changes (attach height, eave, wc) can trigger it
        if not hasattr(app, "_canopy_ratio_refreshers"):
            app._canopy_ratio_refreshers = {}
        app._canopy_ratio_refreshers[side] = _refresh_ratios

        # ── Cp,n / pnet table ─────────────────────────────────────────────
        container = tk.Frame(parent, bg=COLORS["bg_panel"])
        container.pack(fill="x", padx=2, pady=(0, 6))

        tbl = tk.Frame(container, bg=COLORS["bg_panel"])
        tbl.pack(fill="x")

        # Header row — same look as roof table (bold dim text on bg)
        for col, (text, w) in enumerate([
            ("Surface",     14),
            ("Ka",           5),
            ("Cp,n",         8),
            ("pnet (kPa)",  10),
        ]):
            tk.Label(tbl, text=text, font=FONT_BOLD, fg=COLORS["fg_dim"],
                     bg=COLORS["bg"], width=w, anchor="center"
                     ).grid(row=0, column=col, padx=1, pady=(2, 2), sticky="ew")

        row_defs = [
            ("normal_up", "W1,W3 uplift"),
            ("normal_dn", "W2,W4 down"),
            ("parallel",  "W5-W8 parallel"),
        ]
        side_vars: dict[str, tk.StringVar] = {}
        app._canopy_cpn_vars[side] = side_vars

        for r, (key, row_lbl) in enumerate(row_defs, start=1):
            ka_var = tk.StringVar(value="1.0")
            cpn_var = tk.StringVar(value="0.0")
            side_vars[f"{key}_ka"] = ka_var
            side_vars[f"{key}_cpn"] = cpn_var

            tk.Label(tbl, text=row_lbl, font=FONT_MONO,
                     fg=COLORS["fg"], bg=COLORS["bg_panel"],
                     width=14, anchor="w"
                     ).grid(row=r, column=0, padx=1, sticky="w")

            styled_entry(tbl, ka_var, 5, r, 1)
            styled_entry(tbl, cpn_var, 8, r, 2)

            pnet_lbl = tk.Label(tbl, text="--", font=FONT_MONO,
                                fg=COLORS["success"], bg=COLORS["bg_panel"],
                                width=10, anchor="e")
            pnet_lbl.grid(row=r, column=3, padx=1, sticky="e")

            recalc = _make_pnet_recalc(ka_var, cpn_var, pnet_lbl)
            ka_var.trace_add("write", recalc)
            cpn_var.trace_add("write", recalc)
            _all_pnet_recalcs.append(recalc)

    for side in ("left", "right"):
        side_outer = tk.Frame(_canopy_page, bg=COLORS["bg_panel"])
        side_outer.pack(fill="x")
        side_inner = tk.Frame(side_outer, bg=COLORS["bg_panel"])
        if hasattr(app, "_canopy_detail_frames"):
            app._canopy_detail_frames[side].append(side_inner)
        _build_canopy_table(side_inner, side)

    app.qu.bind_change(lambda *_: [fn() for fn in _all_pnet_recalcs])

    # Wrap _on_canopy_toggle so toggling any canopy shows/hides the Canopy sub-tab
    _orig_canopy_toggle = app._on_canopy_toggle

    def _on_canopy_toggle_with_tab(side):
        _orig_canopy_toggle(side)
        any_on = any(
            getattr(app, f"canopy_{s}_enabled", None) and
            getattr(app, f"canopy_{s}_enabled").get()
            for s in ("left", "right"))
        app.wind_table.set_sub_tab_visible("Canopy", any_on)
        # Refresh ratio displays so hc/wc/h show correct values immediately
        for fn in getattr(app, "_canopy_ratio_refreshers", {}).values():
            try:
                fn()
            except Exception:
                pass

    app._on_canopy_toggle = _on_canopy_toggle_with_tab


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
