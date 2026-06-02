"""Pure wind-case synthesis — generate 8 NZS 1170.2 WindCases from primitives.

No GUI imports. Both the Tk adapter (gui/wind_generator.py) and the Qt
WindTab call this with explicit dicts so the math has a single home.
"""
from __future__ import annotations

from portal_frame.models.loads import RafterZoneLoad, WindCase
from portal_frame.standards.wind_nzs1170_2 import (
    TABLE_5_3A_ZONES,
    cfig,
    mirror_zones,
    roof_cpe_zones,
)


def synthesise_wind_cases(
    *,
    geometry,
    params: dict,
    surface_data: dict,
    roof_edits: dict,
    active_case: str | None,
    building_length: float,
    roof_type: str,
    canopy_left,
    canopy_right,
    canopy_cpn_table: dict,
) -> list[WindCase]:
    """Build 8 WindCases (W1-W8) from geometry + wind params + surface data.

    ``surface_data`` is the nested dict returned by
    ``get_surface_coefficients()``:
        {
            "walls": {"windward_cpe": float, "leeward_cpe": float,
                      "side_zones": [...]},
            "roof":  {"type": str, "zones": [...],
                      "left_uniform": tuple|None,
                      "right_uniform": tuple|None},
            ...
        }

    ``roof_edits``: {case_name: {var_key: str_value}} — per-case user edits
                   (Ka * Cp,e overrides from the surface table).
    ``canopy_cpn_table``: {side: {"normal_up": float, "normal_dn": float,
                                  "parallel": float}} — Ka*Cp,n already
                          multiplied; used to compute canopy_loads.
    """
    qu = params["qu"]
    kc_e = params["kc_e"]
    kc_i = params["kc_i"]
    cpi_up = params["cpi_uplift"]
    cpi_dn = params["cpi_downward"]

    # Unpack surface data (nested format from get_surface_coefficients)
    walls = surface_data.get("walls", {})
    ww_cpe = walls.get("windward_cpe", 0.7)
    lw_cpe = walls.get("leeward_cpe", -0.5)
    side_zones = walls.get("side_zones", [])
    # side_cpes are the Cp,e values per side-wall zone
    side_cpes = [row[2] for row in side_zones] if side_zones else [-0.65]
    side_worst = min(side_cpes) if side_cpes else -0.65

    roof_info = surface_data.get("roof", {})
    rtype = roof_info.get("type", "zones")
    left_uni = roof_info.get("left_uniform")
    right_uni = roof_info.get("right_uniform")

    # ── Geometry ──────────────────────────────────────────────────────────
    span = geometry.span
    eave_h = geometry.eave_height
    ridge_h = geometry.ridge_height
    h = (eave_h + ridge_h) / 2.0
    h_over_d = h / span if span > 0 else 0.5
    split_pct = (geometry.apex_x / span * 100.0) if span > 0 else 50.0
    bldg_length = building_length if (building_length and building_length > 0) else span

    left_pitch = geometry.left_pitch if hasattr(geometry, "left_pitch") else geometry.roof_pitch
    right_pitch = geometry.right_pitch if hasattr(geometry, "right_pitch") else geometry.roof_pitch

    # Zone tables — crosswind uses d=span, transverse uses d=building_length
    std_zone_table = roof_cpe_zones(h_over_d)
    h_over_d_trans = h / bldg_length if bldg_length > 0 else h_over_d
    trans_zone_table_full = roof_cpe_zones(h_over_d_trans)

    # ── Helpers ───────────────────────────────────────────────────────────

    def wu(cpe, cpi):
        return round(cfig(cpe, cpi, kc_e, kc_i) * qu, 4)

    def _user_row_for(start_mult):
        """Map a fractional h-multiple from roof_cpe_zones to a TABLE_5_3A_ZONES row index."""
        for r_idx, row_data in enumerate(TABLE_5_3A_ZONES):
            rs = row_data[0]
            re = row_data[1]
            rs_end = float("inf") if re is None else re
            if rs <= start_mult < rs_end:
                return r_idx
        return len(TABLE_5_3A_ZONES) - 1

    def _zone_table_for_case(case_name):
        """Return zone_table with Cp values from cached edits (or NZS defaults).

        Priority: cached _roof_edits for this case → std_zone_table values.
        The GUI table uses TABLE_5_3A_ZONES row indices as edit keys.
        """
        is_LR = case_name in ("W1", "W2")
        side = "left" if is_LR else "right"
        cached = roof_edits.get(case_name, {})
        result = []
        for s_mult, e_mult, std_up, std_dn in std_zone_table:
            r_idx = _user_row_for(s_mult)
            ka_str = cached.get(f"roof_{side}_{r_idx}_ka")
            up_str = cached.get(f"roof_{side}_{r_idx}_cpe_up")
            dn_str = cached.get(f"roof_{side}_{r_idx}_cpe_dn")
            if ka_str is not None and up_str is not None and dn_str is not None:
                try:
                    ka_f = float(ka_str)
                    result.append((s_mult, e_mult,
                                   float(up_str) * ka_f,
                                   float(dn_str) * ka_f))
                    continue
                except ValueError:
                    pass
            result.append((s_mult, e_mult, std_up, std_dn))
        return result

    def _transverse_worst():
        """Worst-case Cp,e for transverse cases, clipped to building length."""
        # Pick cached edits from any transverse case (W5-W8 share same table)
        cached_t: dict = {}
        for cn in ("W5", "W6", "W7", "W8"):
            cached_t = roof_edits.get(cn) or cached_t

        ups, dns = [], []
        for i, (s_mult, e_mult, std_up, std_dn) in enumerate(trans_zone_table_full):
            if bldg_length > 0 and s_mult * h >= bldg_length:
                continue
            ka_s = cached_t.get(f"roof_trans_{i}_ka")
            up_s = cached_t.get(f"roof_trans_{i}_cpe_up")
            dn_s = cached_t.get(f"roof_trans_{i}_cpe_dn")
            cpe_up, cpe_dn = std_up, std_dn
            if ka_s is not None and up_s is not None and dn_s is not None:
                try:
                    ka_f = float(ka_s)
                    cpe_up, cpe_dn = float(up_s) * ka_f, float(dn_s) * ka_f
                except ValueError:
                    pass
            ups.append(cpe_up)
            dns.append(cpe_dn)
        if not ups:
            ups = [trans_zone_table_full[0][2]]
            dns = [trans_zone_table_full[0][3]]
        return min(ups), max(dns)

    roof_worst_up, roof_worst_dn = _transverse_worst()

    def _build_full_zones(cpi_val, use_uplift, zone_table):
        """Build full-span RafterZoneLoad list from a zone_table."""
        zones = []
        for s_mult, e_mult, cpe_up, cpe_dn in zone_table:
            start_m = s_mult * h
            if start_m >= span:
                break
            end_m = span if e_mult is None else min(e_mult * h, span)
            start_pct = (start_m / span) * 100.0
            end_pct = (end_m / span) * 100.0
            cpe = cpe_up if use_uplift else cpe_dn
            zones.append(RafterZoneLoad(
                start_pct=round(start_pct, 1),
                end_pct=round(end_pct, 1),
                pressure=wu(cpe, cpi_val),
            ))
        return zones

    def _split_zones(full_zones, split_pct_val):
        """Split full-span zones at the ridge into per-rafter zones (0-100%)."""
        left, right = [], []
        for z in full_zones:
            if z.end_pct <= split_pct_val:
                # Entirely on left rafter
                left.append(RafterZoneLoad(
                    round(z.start_pct / split_pct_val * 100.0, 1),
                    round(z.end_pct / split_pct_val * 100.0, 1),
                    z.pressure))
            elif z.start_pct >= split_pct_val:
                # Entirely on right rafter
                r_span = 100.0 - split_pct_val
                right.append(RafterZoneLoad(
                    round((z.start_pct - split_pct_val) / r_span * 100.0, 1),
                    round((z.end_pct - split_pct_val) / r_span * 100.0, 1),
                    z.pressure))
            else:
                # Straddles the ridge — split into two
                left.append(RafterZoneLoad(
                    round(z.start_pct / split_pct_val * 100.0, 1),
                    100.0, z.pressure))
                r_span = 100.0 - split_pct_val
                right.append(RafterZoneLoad(
                    0.0,
                    round((z.end_pct - split_pct_val) / r_span * 100.0, 1),
                    z.pressure))
        return left, right

    # ── Case generation ───────────────────────────────────────────────────

    cases: list[WindCase] = []
    is_mono = roof_type == "mono"

    # ── W1-W4: Crosswind (wind across the ridge) ──────────────────────────
    if is_mono and rtype == "uniform" and left_uni:
        # Mono >= 10 deg: Table 5.3(B) upwind, 5.3(C) downwind — uniform
        for case_num, is_upslope, cpi_val, envelope, desc_env in [
            (1, True,  cpi_up, "max_uplift",   "max uplift"),
            (2, True,  cpi_dn, "max_downward", "max downward"),
            (3, False, cpi_up, "max_uplift",   "max uplift"),
            (4, False, cpi_dn, "max_downward", "max downward"),
        ]:
            ww_p = wu(ww_cpe, cpi_val)
            lw_p = wu(lw_cpe, cpi_val)
            if is_upslope:
                left_wall, right_wall = ww_p, lw_p
                use_uplift = (envelope == "max_uplift")
                roof_cpe_val = left_uni[0] if use_uplift else left_uni[1]
            else:
                left_wall, right_wall = lw_p, ww_p
                roof_cpe_val = right_uni[0] if right_uni else left_uni[0]
            roof_p = wu(roof_cpe_val, cpi_val)
            dir_label = "Upslope" if is_upslope else "Downslope"
            cases.append(WindCase(
                name=f"W{case_num}",
                description=f"{dir_label} - {desc_env}",
                direction=f"crosswind_{'LR' if is_upslope else 'RL'}",
                envelope=envelope, is_crosswind=False,
                left_wall=left_wall, right_wall=right_wall,
                left_rafter=roof_p, right_rafter=0.0,
            ))
    else:
        # Zone-based crosswind (gable or mono < 10 deg)
        for case_num, is_LR, envelope in [
            (1, True,  "max_uplift"),
            (2, True,  "max_downward"),
            (3, False, "max_uplift"),
            (4, False, "max_downward"),
        ]:
            desc_env = "max uplift" if envelope == "max_uplift" else "max downward"
            dir_label = "L-R" if is_LR else "R-L"
            cpi_val = cpi_up if envelope == "max_uplift" else cpi_dn
            use_uplift = (envelope == "max_uplift")

            ww_p = wu(ww_cpe, cpi_val)
            lw_p = wu(lw_cpe, cpi_val)
            if is_LR:
                left_wall, right_wall = ww_p, lw_p
            else:
                left_wall, right_wall = lw_p, ww_p

            full_zones = _build_full_zones(
                cpi_val, use_uplift, _zone_table_for_case(f"W{case_num}"))

            if is_mono:
                rafter_zones = full_zones if is_LR else mirror_zones(full_zones)
                cases.append(WindCase(
                    name=f"W{case_num}",
                    description=f"Crosswind {dir_label} - {desc_env}",
                    direction=f"crosswind_{'LR' if is_LR else 'RL'}",
                    envelope=envelope, is_crosswind=True,
                    left_wall=left_wall, right_wall=right_wall,
                    left_rafter_zones=rafter_zones, right_rafter_zones=[],
                ))
            else:
                # Gable: split zones at ridge, then override per-rafter
                # if that rafter's pitch >= 10 deg (mixed type)
                if is_LR:
                    l_zones, r_zones = _split_zones(full_zones, split_pct)
                    left_role, right_role = "upwind", "downwind"
                else:
                    mirrored = mirror_zones(full_zones)
                    l_zones, r_zones = _split_zones(mirrored, split_pct)
                    left_role, right_role = "downwind", "upwind"

                l_uniform = 0.0
                r_uniform = 0.0

                if left_pitch >= 10.0 and left_uni:
                    if left_role == "upwind":
                        cpe = left_uni[0] if use_uplift else left_uni[1]
                    else:
                        # left_uni has (up, dn, downwind) for gable mixed
                        cpe = left_uni[2] if len(left_uni) >= 3 else left_uni[0]
                    l_uniform = wu(cpe, cpi_val)
                    l_zones = []

                if right_pitch >= 10.0 and right_uni:
                    if right_role == "upwind":
                        cpe = right_uni[0] if use_uplift else right_uni[1]
                    else:
                        cpe = right_uni[2] if len(right_uni) >= 3 else right_uni[0]
                    r_uniform = wu(cpe, cpi_val)
                    r_zones = []

                has_zones = bool(l_zones or r_zones)
                cases.append(WindCase(
                    name=f"W{case_num}",
                    description=f"Crosswind {dir_label} - {desc_env}",
                    direction=f"crosswind_{'LR' if is_LR else 'RL'}",
                    envelope=envelope, is_crosswind=has_zones,
                    left_wall=left_wall, right_wall=right_wall,
                    left_rafter_zones=l_zones, right_rafter_zones=r_zones,
                    left_rafter=l_uniform, right_rafter=r_uniform,
                ))

    # ── W5-W8: Transverse (wind along ridge — uniform roof pressure) ──────
    for case_num, is_mirrored, envelope in [
        (5, False, "max_uplift"),
        (6, False, "max_downward"),
        (7, True,  "max_uplift"),
        (8, True,  "max_downward"),
    ]:
        desc_env = "max uplift" if envelope == "max_uplift" else "max downward"
        mir_label = " (mirrored)" if is_mirrored else ""
        cpi_val = cpi_up if envelope == "max_uplift" else cpi_dn
        roof_cpe_val = roof_worst_up if envelope == "max_uplift" else roof_worst_dn
        sw_p = wu(side_worst, cpi_val)
        roof_p = wu(roof_cpe_val, cpi_val)
        cases.append(WindCase(
            name=f"W{case_num}",
            description=f"Transverse{mir_label} - {desc_env}",
            direction="transverse_mirrored" if is_mirrored else "transverse",
            envelope=envelope, is_crosswind=False,
            left_wall=sw_p, right_wall=sw_p,
            left_rafter=roof_p, right_rafter=roof_p,
        ))

    # ── Canopy loads ──────────────────────────────────────────────────────
    if canopy_left is not None or canopy_right is not None:
        from portal_frame.standards.wind_canopy import _compute_canopy_loads_from_table
        for wc in cases:
            wc.canopy_loads = _compute_canopy_loads_from_table(
                wc.name, canopy_left, canopy_right, canopy_cpn_table, qu)

    return cases
