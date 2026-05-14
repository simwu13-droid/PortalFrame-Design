"""Frame tab — geometry, sections, loads, design-check inputs."""

import tkinter as tk
from tkinter import ttk

from portal_frame.gui.theme import COLORS, FONT, FONT_BOLD, FONT_SMALL
from portal_frame.gui.widgets import LabeledEntry, LabeledCombo
from portal_frame.gui.stiffener_editor import StiffenerEditor
from portal_frame.models.geometry import PortalFrameGeometry


def build_frame_tab(app, parent):
    pad = {"padx": 10, "pady": (0, 2)}

    app._section_header(parent, "GEOMETRY")

    # Roof type selector
    roof_type_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
    roof_type_frame.pack(fill="x", **pad)

    tk.Label(roof_type_frame, text="Roof Type", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"], width=14, anchor="w").pack(side="left")
    app.roof_type_var = tk.StringVar(value="gable")
    for text, val in [("Gable", "gable"), ("Mono", "mono")]:
        tk.Radiobutton(
            roof_type_frame, text=text, variable=app.roof_type_var,
            value=val, font=FONT, fg=COLORS["fg"],
            bg=COLORS["bg_panel"], selectcolor=COLORS["bg_input"],
            activebackground=COLORS["bg_panel"],
            activeforeground=COLORS["fg"],
            command=app._on_roof_type_change,
        ).pack(side="left", padx=(4, 8))

    app.span = LabeledEntry(parent, "Span", 12.0, "m")
    app.span.pack(fill="x", **pad)
    app.span.bind_change(app._on_frame_change)

    app.eave = LabeledEntry(parent, "Eave Height", 4.5, "m")
    app.eave.pack(fill="x", **pad)
    app.eave.bind_change(app._on_frame_change)

    app.pitch = LabeledEntry(parent, "Roof Pitch 1 (a1)", 5.0, "deg")
    app.pitch.pack(fill="x", **pad)
    app.pitch.bind_change(app._on_pitch_change)

    app.pitch2_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
    app.pitch2_frame.pack(fill="x", **pad)
    app.pitch2 = LabeledEntry(app.pitch2_frame, "Roof Pitch 2 (a2)", 5.0, "deg")
    app.pitch2.pack(fill="x")
    app.pitch2.bind_change(app._on_pitch_change)

    app.pitch_warning_label = tk.Label(
        parent, text="", font=FONT_SMALL, fg=COLORS["warning"],
        bg=COLORS["bg_panel"], anchor="w", justify="left",
    )
    app.pitch_warning_label.pack(fill="x", padx=10, pady=(0, 2))

    app.bay = LabeledEntry(parent, "Bay Spacing", 6.0, "m")
    app.bay.pack(fill="x", **pad)
    app.bay.bind_change(app._on_frame_change)

    app.building_depth = LabeledEntry(parent, "Building Depth (d)", 24.0, "m")
    app.building_depth.pack(fill="x", **pad)
    app.building_depth.bind_change(app._on_frame_change)

    app._section_header(parent, "MEMBER SECTIONS")

    # Top toggle — when ON, each member shows the segment editor; when OFF,
    # each member shows a single base-section combo. Existing state variable
    # name retained so all downstream code keeps working.
    member_toggle_row = tk.Frame(parent, bg=COLORS["bg_panel"])
    member_toggle_row.pack(fill="x", padx=10, pady=(2, 4))
    app._stif_header = member_toggle_row
    app.stiffeners_enabled = tk.BooleanVar(value=False)
    tk.Checkbutton(
        member_toggle_row, variable=app.stiffeners_enabled,
        text="Member varies along beam", font=FONT,
        bg=COLORS["bg_panel"], fg=COLORS["fg"],
        activebackground=COLORS["bg_panel"],
        selectcolor=COLORS["bg_input"], highlightthickness=0, bd=0,
        command=lambda: app._on_stiffeners_enabled_change(),
    ).pack(side="left")

    # Rafter sub-panel — combo (simple) + editor wrapper (advanced).
    app.raf_section = LabeledCombo(
        parent, "Rafter", values=app.section_names, default="650180295S2", width=24
    )
    app.raf_section.pack(fill="x", **pad)
    app.raf_section.bind_change(app._on_section_change)

    app._raf_stif_wrap = tk.Frame(parent, bg=COLORS["bg_panel"])
    app._rafter_stiffener_editor = StiffenerEditor(
        app._raf_stif_wrap,
        member_label="Rafter",
        available_sections=list(app.section_names),
        total_length_m=app._compute_rafter_length(),
        initial_layout=None,
        on_change=lambda layout: app._on_stiffener_change("rafter", layout),
    )
    app._rafter_stiffener_editor.pack(fill="x")

    # Column sub-panel — combo + editor wrapper.
    app.col_section = LabeledCombo(
        parent, "Column", values=app.section_names, default="63020S2", width=24
    )
    app.col_section.pack(fill="x", **pad)
    app.col_section.bind_change(app._on_section_change)

    app._col_stif_wrap = tk.Frame(parent, bg=COLORS["bg_panel"])
    app._column_stiffener_editor = StiffenerEditor(
        app._col_stif_wrap,
        member_label="Column",
        available_sections=list(app.section_names),
        total_length_m=float(app.eave.get() or 4.0),
        initial_layout=None,
        on_change=lambda layout: app._on_stiffener_change("column", layout),
    )
    app._column_stiffener_editor.pack(fill="x")

    app.sec_info = tk.Label(parent, text="", font=FONT_SMALL,
                            fg=COLORS["fg_dim"], bg=COLORS["bg_panel"],
                            anchor="w", justify="left")
    app.sec_info.pack(fill="x", padx=10, pady=(0, 4))
    app._update_section_info()

    # Single shared optimisation entry point — always visible. Works for both
    # the split ("varies along beam") and non-split cases (see _open_optimiser).
    app._suggest_wrap = tk.Frame(parent, bg=COLORS["bg_panel"])
    app._suggest_wrap.pack(fill="x", padx=10, pady=(2, 6))
    ttk.Button(
        app._suggest_wrap, text="Member Optimization",
        command=lambda: _open_optimiser(app),
    ).pack(anchor="e", padx=4, pady=(2, 4))

    # The `_stiffener_body` reference is kept for backward compat with code
    # that checks for its existence; it's now a no-op container.
    app._stiffener_body = tk.Frame(parent, bg=COLORS["bg_panel"])

    app._column_stiffener_editor.set_mass_lookup(lambda: app.section_library)
    app._rafter_stiffener_editor.set_mass_lookup(lambda: app.section_library)

    # Apply initial visibility (toggle OFF → combos shown, editors hidden).
    app._on_stiffeners_enabled_change()

    app._section_header(parent, "EFFECTIVE LENGTHS  (ULS Capacity Check)")

    app.col_Le = LabeledEntry(parent, "Column unbraced L", 4.5, "m")
    app.col_Le.pack(fill="x", **pad)
    app.col_Le.bind_change(app._on_design_input_change)

    app.raf_Le = LabeledEntry(parent, "Rafter unbraced L", 6.0, "m")
    app.raf_Le.pack(fill="x", **pad)
    app.raf_Le.bind_change(app._on_design_input_change)

    app._section_header(parent, "SUPPORTS")

    sup_frame = tk.Frame(parent, bg=COLORS["bg_panel"])
    sup_frame.pack(fill="x", **pad)

    def _mk_radio(row, var, text, value):
        return tk.Radiobutton(
            sup_frame, text=text, variable=var, value=value, font=FONT,
            fg=COLORS["fg"], bg=COLORS["bg_panel"],
            selectcolor=COLORS["bg_input"],
            activebackground=COLORS["bg_panel"],
            activeforeground=COLORS["fg"],
            command=lambda: (app._update_fixity_entry_state(),
                             app._update_preview()),
        )

    # Left base
    tk.Label(sup_frame, text="Left Base", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"]).grid(row=0, column=0, sticky="w")
    app.left_support = tk.StringVar(value="pinned")
    _mk_radio(0, app.left_support, "Pinned", "pinned").grid(
        row=0, column=1, padx=(10, 4))
    _mk_radio(0, app.left_support, "Fixed", "fixed").grid(
        row=0, column=2, padx=(0, 4))
    _mk_radio(0, app.left_support, "Partial", "partial").grid(
        row=0, column=3)

    # Right base
    tk.Label(sup_frame, text="Right Base", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"]).grid(row=1, column=0, sticky="w",
                                          pady=(4, 0))
    app.right_support = tk.StringVar(value="pinned")
    _mk_radio(1, app.right_support, "Pinned", "pinned").grid(
        row=1, column=1, padx=(10, 4), pady=(4, 0))
    _mk_radio(1, app.right_support, "Fixed", "fixed").grid(
        row=1, column=2, padx=(0, 4), pady=(4, 0))
    _mk_radio(1, app.right_support, "Partial", "partial").grid(
        row=1, column=3, pady=(4, 0))

    # Shared fixity percent entry (row 2, spanning)
    tk.Label(sup_frame, text="Fixity", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"]).grid(row=2, column=0, sticky="w",
                                          pady=(6, 0))
    app.fixity_pct = tk.StringVar(value="0")
    app._fixity_entry = tk.Entry(
        sup_frame, textvariable=app.fixity_pct, width=6, font=FONT,
        fg=COLORS["fg"], bg=COLORS["bg_input"],
        insertbackground=COLORS["fg"], relief="flat",
    )
    app._fixity_entry.grid(row=2, column=1, padx=(10, 4), pady=(6, 0),
                           sticky="w")
    tk.Label(sup_frame, text="%", font=FONT, fg=COLORS["fg"],
             bg=COLORS["bg_panel"]).grid(row=2, column=2, sticky="w",
                                          pady=(6, 0))

    app.sls_partial_only = tk.BooleanVar(value=True)
    tk.Checkbutton(
        sup_frame,
        text="Apply to SLS only (ULS uses pinned)",
        variable=app.sls_partial_only,
        font=FONT, fg=COLORS["fg"], bg=COLORS["bg_panel"],
        selectcolor=COLORS["bg_input"],
        activebackground=COLORS["bg_panel"],
        activeforeground=COLORS["fg"],
        command=app._update_preview,
    ).grid(row=2, column=3, padx=(10, 0), pady=(6, 0), sticky="w")

    def _on_fixity_change(*_):
        txt = app.fixity_pct.get().strip()
        if txt == "":
            app._update_preview()
            return
        try:
            v = float(txt)
        except ValueError:
            return
        clamped = max(0.0, min(100.0, v))
        if clamped != v:
            app.fixity_pct.set(f"{clamped:g}")
        app._update_preview()

    app.fixity_pct.trace_add("write", _on_fixity_change)

    def _update_fixity_entry_state():
        either_partial = (app.left_support.get() == "partial"
                          or app.right_support.get() == "partial")
        app._fixity_entry.configure(
            state="normal" if either_partial else "disabled")

    app._update_fixity_entry_state = _update_fixity_entry_state
    _update_fixity_entry_state()

    # ── CANOPY ───────────────────────────────────────────────────────────
    app._section_header(parent, "CANOPY (optional)")

    def _build_canopy_side(side):
        prefix = f"canopy_{side}"
        label = "Left" if side == "left" else "Right"

        toggle_row = tk.Frame(parent, bg=COLORS["bg_panel"])
        toggle_row.pack(fill="x", padx=10, pady=(4, 2))
        enabled_var = tk.BooleanVar(value=False)
        setattr(app, f"{prefix}_enabled", enabled_var)
        tk.Checkbutton(
            toggle_row, variable=enabled_var,
            text=f"Enable {label} canopy", font=FONT,
            bg=COLORS["bg_panel"], fg=COLORS["fg"],
            activebackground=COLORS["bg_panel"],
            selectcolor=COLORS["bg_input"], highlightthickness=0, bd=0,
            command=lambda s=side: _on_canopy_toggle(s),
        ).pack(side="left")

        sub = tk.Frame(parent, bg=COLORS["bg_panel"])
        setattr(app, f"{prefix}_frame", sub)

        try:
            eave_default = app.eave.get()
        except Exception:
            eave_default = 4.5

        mode_var = tk.StringVar(value="auto")
        setattr(app, f"{prefix}_wind_mode", mode_var)

        sub_pad = {"padx": 10, "pady": (0, 2)}
        attach_w = LabeledEntry(sub, "Attach height", eave_default, "m")
        attach_w.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_attach", attach_w)

        proj_w = LabeledEntry(sub, "Projection", 2.4, "m")
        proj_w.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_proj", proj_w)

        pitch_w = LabeledEntry(sub, "Pitch", 5.0, "deg")
        pitch_w.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_pitch", pitch_w)

        sec_names = list(getattr(app, "section_names", []))
        sec_default = sec_names[0] if sec_names else ""
        sec_combo = LabeledCombo(sub, "Section", values=sec_names, default=sec_default)
        sec_combo.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_section", sec_combo)

        le_w = LabeledEntry(sub, "Le factor", 1.0, "")
        le_w.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_le_factor", le_w)

        # Live tip height label
        tip_label = tk.Label(sub, text="", font=FONT_SMALL,
                             fg=COLORS["fg_dim"], bg=COLORS["bg_panel"], anchor="w")
        tip_label.pack(fill="x", padx=10, pady=(0, 2))
        setattr(app, f"{prefix}_tip_label", tip_label)

        def _update_tip(*_):
            import math as _m
            try:
                ht = attach_w.get() - proj_w.get() * _m.tan(_m.radians(pitch_w.get()))
                warn  = " *** < 2.1m clearance" if ht < 2.1 else ""
                color = COLORS.get("warning", "#e5c07b") if ht < 2.1 else COLORS["fg_dim"]
                tip_label.config(text=f"Tip height: {ht:.2f}m{warn}", fg=color)
            except Exception:
                tip_label.config(text="")
        for w in (attach_w, proj_w, pitch_w):
            w.var.trace_add("write", _update_tip)
        _update_tip()

        # Wind mode radio buttons
        mode_row = tk.Frame(sub, bg=COLORS["bg_panel"])
        mode_row.pack(fill="x", padx=10, pady=(0, 2))
        tk.Label(mode_row, text="Wind mode", font=FONT, fg=COLORS["fg"],
                 bg=COLORS["bg_panel"], width=14, anchor="w").pack(side="left")
        for val, txt in [("auto", "Auto §B.4"), ("manual", "Manual")]:
            tk.Radiobutton(
                mode_row, text=txt, variable=mode_var, value=val,
                font=FONT, fg=COLORS["fg"], bg=COLORS["bg_panel"],
                selectcolor=COLORS["bg_input"], activebackground=COLORS["bg_panel"],
                command=lambda s=side: _on_wind_mode_change(s),
            ).pack(side="left", padx=(0, 8))

        manual_frame = tk.Frame(sub, bg=COLORS["bg_panel"])
        setattr(app, f"{prefix}_manual_frame", manual_frame)
        cpn_up_w = LabeledEntry(manual_frame, "Cp,n upper", 0.0, "")
        cpn_up_w.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_cpn_upper", cpn_up_w)
        cpn_lo_w = LabeledEntry(manual_frame, "Cp,n lower", 0.0, "")
        cpn_lo_w.pack(fill="x", **sub_pad)
        setattr(app, f"{prefix}_cpn_lower", cpn_lo_w)

        for w in (attach_w, proj_w, pitch_w, le_w, cpn_up_w, cpn_lo_w):
            w.var.trace_add("write", lambda *_: app._on_frame_change())
        sec_combo.var.trace_add("write", lambda *_: app._on_frame_change())

    def _on_canopy_toggle(side):
        prefix = f"canopy_{side}"
        sub     = getattr(app, f"{prefix}_frame")
        enabled = getattr(app, f"{prefix}_enabled").get()
        if enabled:
            sub.pack(fill="x")
        else:
            sub.pack_forget()
        _update_canopy_sls_visibility()
        app._on_frame_change()

    def _on_wind_mode_change(side):
        prefix = f"canopy_{side}"
        manual = getattr(app, f"{prefix}_manual_frame")
        if getattr(app, f"{prefix}_wind_mode").get() == "manual":
            manual.pack(fill="x")
        else:
            manual.pack_forget()
        app._on_frame_change()

    def _update_canopy_sls_visibility():
        any_on = (
            (hasattr(app, "canopy_left_enabled")  and app.canopy_left_enabled.get()) or
            (hasattr(app, "canopy_right_enabled") and app.canopy_right_enabled.get())
        )
        if any_on:
            app._canopy_sls_frame.pack(fill="x", padx=10, pady=(4, 2))
        else:
            app._canopy_sls_frame.pack_forget()

    _build_canopy_side("left")
    _build_canopy_side("right")

    # SLS limit row (hidden until a canopy is enabled)
    app._canopy_sls_frame     = tk.Frame(parent, bg=COLORS["bg_panel"])
    app.canopy_tip_ratio_wind = tk.DoubleVar(value=120.0)
    app.canopy_tip_ratio_eq   = tk.DoubleVar(value=240.0)
    sls_row = tk.Frame(app._canopy_sls_frame, bg=COLORS["bg_panel"])
    sls_row.pack(fill="x")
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

    # Store toggle callback for persistence.py to call
    app._on_canopy_toggle = _on_canopy_toggle


def on_frame_change(app, *args):
    """Geometry or dead load changed — update preview and EQ results."""
    if app.stiffeners_enabled.get():
        app._sync_stiffener_editors(fresh_init=False)
    app._update_preview()
    app._update_eq_results()


def on_section_change(app, *args):
    """Section selection changed — update info display and EQ results."""
    app._invalidate_analysis()
    app._update_section_info()
    app._update_eq_results()


def on_design_input_change(app, *args):
    """Effective length changed — invalidate stale design checks."""
    app._invalidate_analysis()


def on_roof_type_change(app, *args):
    if app.roof_type_var.get() == "mono":
        app.pitch2_frame.pack_forget()
        app.pitch_warning_label.pack_forget()
    else:
        # Re-pack after pitch1 widget to maintain correct order
        app.pitch2_frame.pack(fill="x", padx=10, pady=(0, 2), after=app.pitch)
        app.pitch_warning_label.pack(fill="x", padx=10, pady=(0, 2), after=app.pitch2_frame)
    check_pitch_warnings(app)
    app._update_preview()
    app._update_eq_results()
    app._schedule_wind_geometry_refresh()


def on_pitch_change(app, *args):
    check_pitch_warnings(app)
    if app.stiffeners_enabled.get():
        app._sync_stiffener_editors(fresh_init=False)
    app._update_preview()
    app._update_eq_results()
    app._schedule_wind_geometry_refresh()


def check_pitch_warnings(app):
    from portal_frame.models.validation import validate_geometry_pitch
    geom = app._build_geometry()
    warnings = validate_geometry_pitch(geom)
    if warnings:
        app.pitch_warning_label.config(text="\n".join(warnings))
    else:
        app.pitch_warning_label.config(text="")


def _open_optimiser(app):
    """Open the shared optimiser dialog — picks members + settings inside."""
    from portal_frame.gui.dialogs.optimiser_dialog import OptimiserDialog

    try:
        inputs = _build_optimiser_inputs(app)
    except Exception as exc:
        from tkinter import messagebox
        messagebox.showerror("Optimiser", str(exc))
        return

    available = list(app.section_library.keys())
    held_col = getattr(app, "_column_stiffener_layout", None)
    held_raf = getattr(app, "_rafter_stiffener_layout", None)
    # When "Member varies along beam" is OFF, force the optimiser to consider
    # only uniform single-section layouts (no splits).
    allow_splits = bool(app.stiffeners_enabled.get())

    def _apply_single_section(layout, set_combo):
        """Pull the section name out of a uniform 1-segment layout and set it
        on the base combo. No-op if the result is multi-segment.
        """
        if layout is None or not layout.segments:
            return False
        if len(layout.segments) != 1:
            return False
        set_combo(layout.segments[0].section_name)
        return True

    def _on_result(result, *, apply_column: bool, apply_rafter: bool):
        if result is None:
            return
        changed = False
        if apply_column and result.column_layout is not None:
            if allow_splits:
                app._column_stiffener_editor.set_layout(result.column_layout)
                app._column_stiffener_layout = result.column_layout
                changed = True
            else:
                if _apply_single_section(
                        result.column_layout, app.col_section.set):
                    changed = True
        if apply_rafter and result.rafter_layout is not None:
            if allow_splits:
                app._rafter_stiffener_editor.set_layout(result.rafter_layout)
                app._rafter_stiffener_layout = result.rafter_layout
                changed = True
            else:
                if _apply_single_section(
                        result.rafter_layout, app.raf_section.set):
                    changed = True
        if changed:
            from portal_frame.gui.analysis_runner import invalidate_analysis
            invalidate_analysis(app)

    OptimiserDialog(app, inputs=inputs,
                    available_sections=available,
                    on_result=_on_result,
                    column_base_name=app.col_section.get(),
                    rafter_base_name=app.raf_section.get(),
                    held_column_layout=held_col,
                    held_rafter_layout=held_raf,
                    allow_splits=allow_splits)


def _build_optimiser_inputs(app):
    """Collect OptimiserInputs by reusing build_analysis_request to avoid drift."""
    from portal_frame.gui.analysis_runner import build_analysis_request
    from portal_frame.standards.stiffener_optimiser import OptimiserInputs

    req = build_analysis_request(app)
    return OptimiserInputs(
        geometry=app._build_geometry(),
        loads=req.load_input,
        supports=req.supports,
        column_section_name=app.col_section.get(),
        rafter_section_name=app.raf_section.get(),
        section_library=app.section_library,
        L_col=float(app.col_Le.get()),
        L_raf=float(app.raf_Le.get()),
        sls_apex_ratio_wind=int(round(app.apex_limit_wind.get())),
        sls_apex_ratio_eq=int(round(app.apex_limit_eq.get())),
        sls_apex_ratio_dead=int(round(app.apex_limit_dead.get())),
        sls_drift_ratio_wind=int(round(app.drift_limit_wind.get())),
        sls_drift_ratio_eq=int(round(app.drift_limit_eq.get())),
        sls_drift_ratio_eq_uls=int(round(app.drift_limit_eq_uls.get())),
        drift_kdm=float(app.drift_kdm.get()),
    )


def build_geometry(app) -> PortalFrameGeometry:
    crane_rail_height = None
    if hasattr(app, 'crane_enabled_var') and app.crane_enabled_var.get():
        crane_rail_height = app.crane_rail_height.get()

    if app.roof_type_var.get() == "mono":
        geometry = PortalFrameGeometry(
            span=app.span.get(),
            eave_height=app.eave.get(),
            roof_pitch=app.pitch.get(),
            bay_spacing=app.bay.get(),
            roof_type="mono",
            crane_rail_height=crane_rail_height,
        )
    else:
        geometry = PortalFrameGeometry(
            span=app.span.get(),
            eave_height=app.eave.get(),
            roof_pitch=app.pitch.get(),
            bay_spacing=app.bay.get(),
            roof_type="gable",
            roof_pitch_2=app.pitch2.get(),
            crane_rail_height=crane_rail_height,
        )

    if app.stiffeners_enabled.get():
        geometry.column_stiffeners = app._column_stiffener_layout
        geometry.rafter_stiffeners = app._rafter_stiffener_layout
        geometry.mirror_columns = app._column_stiffener_editor.mirror
        geometry.mirror_rafters = app._rafter_stiffener_editor.mirror
    else:
        geometry.column_stiffeners = None
        geometry.rafter_stiffeners = None

    # Attach canopy configs
    for side in ("left", "right"):
        prefix = f"canopy_{side}"
        ev = getattr(app, f"{prefix}_enabled", None)
        if ev and ev.get():
            from portal_frame.models.geometry import CanopyConfig
            cfg = CanopyConfig(
                enabled=True,
                attach_height=float(getattr(app, f"{prefix}_attach").get()),
                projection=float(getattr(app, f"{prefix}_proj").get()),
                pitch_deg=float(getattr(app, f"{prefix}_pitch").get()),
                section_name=getattr(app, f"{prefix}_section").get(),
                le_factor=float(getattr(app, f"{prefix}_le_factor").get()),
                wind_mode=getattr(app, f"{prefix}_wind_mode").get(),
                manual_cpn_upper=float(getattr(app, f"{prefix}_cpn_upper").get()),
                manual_cpn_lower=float(getattr(app, f"{prefix}_cpn_lower").get()),
            )
            setattr(geometry, f"canopy_{side}", cfg)

    return geometry
