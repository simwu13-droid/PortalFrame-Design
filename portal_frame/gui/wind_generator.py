"""Wind-case synthesis — generate 8 standard NZS 1170.2 wind cases from geometry."""

from tkinter import messagebox

from portal_frame.standards.wind_nzs1170_2 import get_surface_coefficients


def get_h_and_depth(app):
    """Return building geometry relevant to wind: average roof height h, the
    portal span (across-wind for crosswind), and the building length along the
    ridge (along-wind for transverse).
    """
    geom = app._build_geometry()
    h = (geom.eave_height + geom.ridge_height) / 2.0
    try:
        length = float(app.building_depth.get())
    except (ValueError, AttributeError):
        length = geom.span
    return {"h": h, "span": geom.span, "length": length}


def get_wind_params(app):
    """Return current wind parameters for WindSurfacePanel recalculation."""
    try:
        cpi_up = float(app.cpi_uplift_var.get())
    except ValueError:
        cpi_up = 0.2
    try:
        cpi_dn = float(app.cpi_downward_var.get())
    except ValueError:
        cpi_dn = -0.3
    return {
        "qu": app.qu.get(),
        "qs": app.qs.get(),
        "kc_e": app.kc_e.get(),
        "kc_i": app.kc_i.get(),
        "cpi_uplift": cpi_up,
        "cpi_downward": cpi_dn,
    }


def compute_surface_data(app):
    """Run the NZS 1170.2 surface-coefficient lookup for the current geometry."""
    def cpf(key):
        try:
            return float(app.cp_vars[key].get())
        except ValueError:
            return 0.0

    geom = app._build_geometry()
    pitch_2 = geom.right_pitch if geom.roof_type == "gable" else None
    return get_surface_coefficients(
        span=app.span.get(), eave_height=app.eave.get(),
        roof_pitch=app.pitch.get(), building_depth=app.building_depth.get(),
        windward_wall_cpe=cpf("cp_ww"),
        roof_type=app.roof_type_var.get(),
        roof_pitch_2=pitch_2,
    )


def auto_generate_canopy_coeffs(app, force: bool = False):
    """Populate the canopy Cp,n table with §B.4 values from current geometry.

    When force=False, only populates rows whose Cp,n is still at the default
    (0.0), so user edits survive geometry changes.  Pass force=True from the
    AUTO GENERATE button to always reset to the standard values.
    """
    from portal_frame.standards.wind_canopy import attached_canopy_cpn
    cpn_vars = getattr(app, "_canopy_cpn_vars", {})
    if not cpn_vars:
        return
    try:
        geom = app._build_geometry()
        # h = mean roof height per NZS 1170.2 (eave + ridge) / 2
        avg_h = (geom.eave_height + geom.ridge_height) / 2.0
    except Exception:
        return
    for side in ("left", "right"):
        cfg = getattr(geom, f"canopy_{side}", None)
        if cfg is None or not cfg.enabled:
            continue
        side_vars = cpn_vars.get(side, {})
        if not side_vars:
            continue
        if not force:
            try:
                if float(side_vars.get("normal_up_cpn",
                                       type("_", (), {"get": lambda s: "1"})()).get()) != 0.0:
                    continue
            except (ValueError, AttributeError):
                pass
        try:
            # wc from geometry field (user-editable, defaults to projection)
            wc_var = getattr(app, "_canopy_wc_vars", {}).get(side)
            try:
                wc = float(wc_var.get()) if wc_var is not None else cfg.projection
                if wc <= 0:
                    wc = cfg.projection
            except (ValueError, AttributeError):
                wc = cfg.projection
            cpn_pos, cpn_neg, _ = attached_canopy_cpn(
                hc=cfg.attach_height, h=avg_h, wc=wc,
                canopy_pitch_deg=cfg.pitch_deg, case_type="normal")
            par_pos, _, _ = attached_canopy_cpn(
                hc=cfg.attach_height, h=avg_h, wc=wc,
                canopy_pitch_deg=cfg.pitch_deg, case_type="parallel")
            side_vars["normal_up_ka"].set("1.0")
            side_vars["normal_up_cpn"].set(f"{cpn_neg:.3f}")
            side_vars["normal_dn_ka"].set("1.0")
            side_vars["normal_dn_cpn"].set(f"{cpn_pos:.3f}")
            side_vars["parallel_ka"].set("1.0")
            side_vars["parallel_cpn"].set(f"{par_pos:.3f}")
        except Exception:
            pass

    # Refresh hc/wc/h ratio labels in the Canopy wind sub-tab
    for fn in getattr(app, "_canopy_ratio_refreshers", {}).values():
        try:
            fn()
        except Exception:
            pass

def auto_generate_wind_cases(app):
    """Populate the surface table with Cp,e values from NZS 1170.2 lookup."""
    try:
        auto_generate_canopy_coeffs(app, force=True)
        app.wind_table.populate(compute_surface_data(app))
        app.refresh_load_case_list()
        app._update_preview()
    except Exception as e:
        messagebox.showerror("Wind Generation Error", str(e))


def refresh_wind_geometry(app):
    """Re-run the surface lookup after a geometry change, preserving user edits.

    Geometry changes can flip which NZS table a rafter uses (e.g. crossing the
    10 deg pitch threshold switches crosswind roof rows between Table 5.3(A)
    zones and 5.3(B)/(C) uniform) and shift zone distances — so the surface
    table must rebuild, but any Cp,e/Ka the user typed should survive.
    """
    table = getattr(app, "wind_table", None)
    if table is None:
        return
    try:
        sd = compute_surface_data(app)
    except Exception:
        return  # geometry mid-edit / invalid — leave the table as-is
    state = table.get_editor_state()
    table.populate(sd)
    table.set_editor_state(state)
    # Populate canopy table for newly-enabled canopies (won't overwrite user edits)
    auto_generate_canopy_coeffs(app, force=False)


def synthesize_wind_cases(app):
    """Synthesize 8 wind cases from the surface table Cp,e values.

    Thin adapter — builds explicit dicts and delegates to the pure
    ``synthesise_wind_cases`` function in ``portal_frame.standards.wind_synthesis``.
    """
    from portal_frame.standards.wind_synthesis import synthesise_wind_cases as _pure

    canopy_left  = app._get_canopy_config("left")
    canopy_right = app._get_canopy_config("right")

    params = get_wind_params(app)

    # --- Geometry ---
    geom = app._build_geometry()
    try:
        bldg_length = float(app.building_depth.get())
    except (ValueError, AttributeError):
        bldg_length = geom.span

    # --- Surface data (from GUI surface panel) ---
    # app.wind_table.get_surface_data() returns a flat dict; convert to the
    # nested format expected by the pure function.
    flat_sd = app.wind_table.get_surface_data()
    ww_cpe = flat_sd["windward_cpe"]
    lw_cpe = flat_sd["leeward_cpe"]
    side_cpes = flat_sd.get("side_cpes", [])
    roof_uniform = flat_sd.get("roof_uniform", {})

    # Reconstruct side_zones in the same format as get_surface_coefficients()
    # side_zones: [(start_mult, end_mult, cpe, start_m, end_m), ...]
    # For the pure function we only need cpe at index 2.
    side_zones_nested = [(i * 1.0, (i + 1) * 1.0, cpe)
                         for i, cpe in enumerate(side_cpes)]

    nested_sd = {
        "walls": {
            "windward_cpe": ww_cpe,
            "leeward_cpe": lw_cpe,
            "side_zones": side_zones_nested,
        },
        "roof": {
            "type": roof_uniform.get("type", "zones"),
            "zones": [],
            "left_uniform": roof_uniform.get("left_uniform"),
            "right_uniform": roof_uniform.get("right_uniform"),
        },
    }

    # --- Collect roof edits: cached edits + live StringVars collapsed to str ---
    roof_vars = getattr(app.wind_table, "_roof_vars", {})
    roof_edits_raw = dict(getattr(app.wind_table, "_roof_edits", {}))
    active_case = getattr(app.wind_table, "_active_case", None)

    # Fold live roof_vars into the active case's edit slot
    if active_case and roof_vars:
        live_edit = {k: v.get() for k, v in roof_vars.items()}
        roof_edits_raw[active_case] = live_edit

    # --- Canopy cpn table ---
    cpn_table: dict = {}
    for _side in ("left", "right"):
        _sv = getattr(app, "_canopy_cpn_vars", {}).get(_side, {})
        try:
            cpn_table[_side] = {
                "normal_up": (float(_sv["normal_up_ka"].get())
                              * float(_sv["normal_up_cpn"].get())),
                "normal_dn": (float(_sv["normal_dn_ka"].get())
                              * float(_sv["normal_dn_cpn"].get())),
                "parallel":  (float(_sv["parallel_ka"].get())
                              * float(_sv["parallel_cpn"].get())),
            }
        except (KeyError, ValueError, AttributeError):
            pass

    return _pure(
        geometry=geom,
        params=params,
        surface_data=nested_sd,
        roof_edits=roof_edits_raw,
        active_case=active_case,
        building_length=bldg_length,
        roof_type=app.roof_type_var.get(),
        canopy_left=canopy_left,
        canopy_right=canopy_right,
        canopy_cpn_table=cpn_table,
    )
