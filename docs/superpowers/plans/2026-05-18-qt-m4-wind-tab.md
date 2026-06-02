# Qt UI Foundation — M4: Wind Tab + Canopy Panel Parity

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bring the Qt Wind tab to functional parity with the Tk Wind tab — wind parameters form (qu/qs/Kc/Cp,i/Cp,e Windward), surface coefficient panel with W1–W8 case tabs and Walls/Roof sub-tabs, Auto-Generate-8-Cases, per-case roof-edit caching, and canopy Cp,n sub-tab. Wire the synthesised `WindCase` list into the analysis pipeline so PyNite produces ULS/SLS combos against wind.

**Architecture:**

- **Backend split.** Today `gui/wind_generator.py::synthesize_wind_cases` is a 360-line function that reads from `app.*` Tk vars and `app.wind_table._roof_vars`. Refactor the standards-side math into a pure function `portal_frame/standards/wind_synthesis.py::synthesise_wind_cases(geometry, params, surface_data, roof_edits, active_case, building_length, roof_type, canopy_left, canopy_right, canopy_cpn_table) -> list[WindCase]`. Tk and Qt then both adapt to it. The pure function returns the same list of `WindCase` objects the rest of the codebase already consumes.
- **Qt-side mirrors Tk layout.** `portal_frame/gui_qt/tabs/wind_tab.py::WindTab` holds the params form + an "Auto Generate" button + a `WindSurfacePanel`. `portal_frame/gui_qt/dialogs/wind_surface_panel.py::WindSurfacePanel` owns the W1–W8 case-tab strip, the sub-tab area (Walls / Roof / Canopy), `_wall_vars` / `_roof_vars` / `_roof_edits` state, and the populate/get_surface_data/get_editor_state/set_editor_state API contract from the Tk version. Each sub-tab is built by a free builder function in `gui_qt/dialogs/wall_builders.py` / `roof_builders.py` to mirror the Tk file layout.
- **Variable storage.** Tk uses `StringVar`s in a `dict`. Qt mirrors this with a thin wrapper `gui_qt/dialogs/helpers.py::TextVar` (holds a string, exposes `get()`/`set()`/a `changed` signal), so the existing `_wall_vars` / `_roof_vars` dict-of-vars API survives transparently and lets the *same* pure synthesis function read both.
- **Analysis hookup.** `gui_qt/analysis_runner.build_request` grows a `wind_cases=` kwarg. App composes `WindCase` list from the WindTab on each Analyse click and passes it into `LoadInput.wind_cases`. PyNite already handles that.

**Tech Stack:** PySide6 (existing) + reuse of `gui_qt/widgets.py` `LabeledLineEdit` / `LabeledCombo`. New modules: `gui_qt/dialogs/{helpers, wall_builders, roof_builders, wind_surface_panel, __init__}.py`, `gui_qt/tabs/wind_tab.py`, and pure `standards/wind_synthesis.py`. Backend-only edits to `gui/wind_generator.py` (re-route through the pure function) and `gui_qt/analysis_runner.py` (accept wind cases).

**Out of scope:**

- Live "selected wind case" canvas overlay drawing arrows on members for the active W-tab. Selection still emits a Qt signal the app can route, but rendering wind UDLs/Cp,n arrows on the canvas is deferred to M4.5 or M5.
- Earthquake tab, Crane tab, Combos tab — those are M5.
- Persistence of wind tab state across launches — M6.
- Tk-side cleanup beyond making `wind_generator.py::synthesize_wind_cases` a thin adapter (full Tk removal happens when Qt parity reaches 100%).

**Acceptance — "M4 done" visually:**

- New `WindTab` populates the Wind tab in the main window (replacing the empty placeholder).
- All numeric defaults match Tk (qu=1.2, qs=0.9, Kc,e=0.8, Kc,i=1.0, Cp,i uplift=0.2, downward=−0.3, Windward Cp,e=0.7).
- "AUTO GENERATE 8 CASES" populates the surface table from `get_surface_coefficients` and exposes 8 selectable case tabs W1–W8.
- Editing any Ka or Cp,e cell recomputes the Cfig and pnet labels live (debounced via `QTimer.singleShot(0, ...)` for parity with Tk's `after_idle`).
- Selecting a different W-tab snapshots the current roof_vars into `_roof_edits[active_case]` and rebuilds the roof table for the new case's direction, then restores cached edits.
- Toggling a canopy on (from the existing Tk Frame tab — Qt FrameTab still doesn't own canopy controls; in M4 they're added as a minimal "Canopy enabled / projection" pair, sufficient to exercise the canopy sub-tab) reveals the Canopy sub-tab populated with `attached_canopy_cpn` values; editing those values updates pnet live.
- Clicking Analyse on the FrameTab runs PyNite with the synthesised wind cases included; the resulting ULS envelope on the canvas reflects 1.2G+Wu / 0.9G+Wu combos.
- All existing M3 tests pass; new tests cover the pure synthesis function (parity vs Tk-path output), the Qt widgets, and `WindSurfacePanel` round-trip.

---

## File Structure

**New files:**

- `portal_frame/standards/wind_synthesis.py` — pure `synthesise_wind_cases(...)` (no GUI imports)
- `portal_frame/gui_qt/tabs/wind_tab.py` — `WindTab(QWidget)` params form + Auto button + panel
- `portal_frame/gui_qt/dialogs/__init__.py` — re-exports `WindSurfacePanel`
- `portal_frame/gui_qt/dialogs/helpers.py` — `TextVar(QObject)`, `styled_line_edit(parent, var)`
- `portal_frame/gui_qt/dialogs/wall_builders.py` — `build_walls_page(panel, parent_layout)`
- `portal_frame/gui_qt/dialogs/roof_builders.py` — `build_roof_page`, `rebuild_roof_table`, `build_roof_crosswind_per_rafter`, `build_roof_transverse`
- `portal_frame/gui_qt/dialogs/wind_surface_panel.py` — `WindSurfacePanel(QWidget)`
- `tests/test_wind_synthesis.py` — parity tests for pure function
- `tests/test_gui_qt_dialogs_helpers.py`
- `tests/test_gui_qt_wall_builders.py`
- `tests/test_gui_qt_roof_builders.py`
- `tests/test_gui_qt_wind_surface_panel.py`
- `tests/test_gui_qt_wind_tab.py`

**Modified:**

- `portal_frame/gui/wind_generator.py` — `synthesize_wind_cases(app)` becomes adapter that collects state, calls `wind_synthesis.synthesise_wind_cases`, returns result. No behaviour change.
- `portal_frame/gui_qt/analysis_runner.py` — `build_request(..., wind_cases=None)` and threads into `LoadInput`.
- `portal_frame/gui_qt/app.py` — replace Wind tab placeholder with `WindTab`; analyse path passes wind cases.
- `portal_frame/gui_qt/tabs/frame_tab.py` — add "Building length (d)" and "Roof type" inputs (needed for wind lookup).
- `tests/test_gui_qt_frame_tab.py` — new field tests.
- `tests/test_gui_qt_analysis_runner.py` — wind_cases parameter.

---

### Task 1: Extract pure `synthesise_wind_cases`

**Files:**
- Create: `portal_frame/standards/wind_synthesis.py`
- Create: `tests/test_wind_synthesis.py`

**Goal:** Move the math from `gui/wind_generator.py::synthesize_wind_cases` into a pure function that takes explicit primitive dicts/objects instead of an `app`. No behaviour change yet — Tk side still calls its own implementation; the pure function is new.

- [ ] **Step 1: Write the failing test**

Create `tests/test_wind_synthesis.py`:

```python
"""Parity tests for the pure wind-synthesis function."""
from __future__ import annotations

import pytest

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.standards.wind_nzs1170_2 import get_surface_coefficients
from portal_frame.standards.wind_synthesis import synthesise_wind_cases


def _baseline_geometry():
    return PortalFrameGeometry(
        span=20.0, eave_height=6.0,
        roof_pitch=10.0, roof_pitch_2=10.0,
        bay_spacing=6.0,
    )


def test_synthesis_returns_eight_cases():
    geom = _baseline_geometry()
    sd = get_surface_coefficients(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        building_depth=30.0, windward_wall_cpe=0.7,
        roof_type="gable", roof_pitch_2=10.0,
    )
    params = {"qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
              "cpi_uplift": 0.2, "cpi_downward": -0.3}
    cases = synthesise_wind_cases(
        geometry=geom, params=params, surface_data=sd,
        roof_edits={}, active_case=None,
        building_length=30.0, roof_type="gable",
        canopy_left=None, canopy_right=None,
        canopy_cpn_table={},
    )
    assert len(cases) == 8
    names = [c.name for c in cases]
    assert names == [f"W{i}" for i in range(1, 9)]


def test_synthesis_crosswind_w1_uplift_walls_match_cfig():
    """W1: L-R uplift -> windward wall Wu = cfig(0.7, +0.2, 0.8, 1.0) * 1.2."""
    geom = _baseline_geometry()
    sd = get_surface_coefficients(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        building_depth=30.0, windward_wall_cpe=0.7,
        roof_type="gable", roof_pitch_2=10.0,
    )
    sd["windward_cpe"] = 0.7
    sd["leeward_cpe"] = sd["walls"]["leeward_cpe"]
    sd["side_cpes"] = [z[2] for z in sd["walls"]["side_zones"]]
    sd["roof_uniform"] = {"type": sd["roof"]["type"],
                          "left_uniform": sd["roof"]["left_uniform"],
                          "right_uniform": sd["roof"]["right_uniform"]}
    params = {"qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
              "cpi_uplift": 0.2, "cpi_downward": -0.3}
    cases = synthesise_wind_cases(
        geometry=geom, params=params, surface_data=sd,
        roof_edits={}, active_case=None,
        building_length=30.0, roof_type="gable",
        canopy_left=None, canopy_right=None,
        canopy_cpn_table={},
    )
    w1 = cases[0]
    # Cfig = 0.7*1*0.8 - 0.2*1.0 = 0.36; Wu = 0.36 * 1.2 = 0.432
    assert w1.left_wall == pytest.approx(0.432, abs=1e-4)


def test_synthesis_tk_parity(monkeypatch):
    """Tk adapter must produce identical cases to the pure function."""
    from portal_frame.gui.wind_generator import synthesize_wind_cases as tk_synth

    # Fake the smallest app shape tk_synth needs.
    class _Var:
        def __init__(self, v): self._v = v
        def get(self): return self._v

    class _Geo:
        roof_type = "gable"

    sd_raw = get_surface_coefficients(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        building_depth=30.0, windward_wall_cpe=0.7,
        roof_type="gable", roof_pitch_2=10.0,
    )

    class _Panel:
        _roof_vars = {}
        _roof_edits = {}
        _active_case = None
        def get_surface_data(self):
            walls = sd_raw["walls"]
            roof = sd_raw["roof"]
            return {
                "windward_cpe": walls["windward_cpe"],
                "leeward_cpe": walls["leeward_cpe"],
                "side_cpes": [z[2] for z in walls["side_zones"]],
                "roof_zones_up": [],
                "roof_zones_dn": [],
                "roof_uniform": {
                    "type": roof["type"],
                    "left_uniform": roof["left_uniform"],
                    "right_uniform": roof["right_uniform"],
                },
            }

    class _App:
        qu = _Var(1.2); qs = _Var(0.9)
        kc_e = _Var(0.8); kc_i = _Var(1.0)
        cpi_uplift_var = _Var("0.2"); cpi_downward_var = _Var("-0.3")
        building_depth = _Var(30.0)
        roof_type_var = _Var("gable")
        wind_table = _Panel()
        _canopy_cpn_vars = {}
        def _get_canopy_config(self, side): return None
        def _build_geometry(self):
            return PortalFrameGeometry(
                span=20.0, eave_height=6.0,
                roof_pitch=10.0, roof_pitch_2=10.0,
                bay_spacing=6.0,
            )

    tk_cases = tk_synth(_App())
    geom = _Geo()
    geom = _App()._build_geometry()
    params = {"qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
              "cpi_uplift": 0.2, "cpi_downward": -0.3}
    pure_sd = {
        "windward_cpe": sd_raw["walls"]["windward_cpe"],
        "leeward_cpe": sd_raw["walls"]["leeward_cpe"],
        "side_cpes": [z[2] for z in sd_raw["walls"]["side_zones"]],
        "roof_uniform": {
            "type": sd_raw["roof"]["type"],
            "left_uniform": sd_raw["roof"]["left_uniform"],
            "right_uniform": sd_raw["roof"]["right_uniform"],
        },
    }
    pure_cases = synthesise_wind_cases(
        geometry=geom, params=params, surface_data=pure_sd,
        roof_edits={}, active_case=None,
        building_length=30.0, roof_type="gable",
        canopy_left=None, canopy_right=None,
        canopy_cpn_table={},
    )

    assert len(tk_cases) == len(pure_cases) == 8
    for tk_c, pu_c in zip(tk_cases, pure_cases):
        assert tk_c.name == pu_c.name
        assert tk_c.left_wall == pytest.approx(pu_c.left_wall, abs=1e-6)
        assert tk_c.right_wall == pytest.approx(pu_c.right_wall, abs=1e-6)
        assert tk_c.left_rafter == pytest.approx(pu_c.left_rafter, abs=1e-6)
        assert tk_c.right_rafter == pytest.approx(pu_c.right_rafter, abs=1e-6)
```

- [ ] **Step 2: Run tests to verify failure**

Run: `python -m pytest tests/test_wind_synthesis.py -v`
Expected: `ImportError: cannot import name 'synthesise_wind_cases'`.

- [ ] **Step 3: Create the pure function**

Create `portal_frame/standards/wind_synthesis.py`:

```python
"""Pure wind-case synthesis — generate 8 NZS 1170.2 WindCases from primitives.

No GUI imports. Both the Tk adapter (gui/wind_generator.py) and the Qt
WindTab call this with explicit dicts so the math has a single home.
"""
from __future__ import annotations

from portal_frame.models.loads import WindCase, RafterZoneLoad
from portal_frame.standards.wind_nzs1170_2 import (
    cfig, roof_cpe_zones, mirror_zones, TABLE_5_3A_ZONES,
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

    ``surface_data`` keys: windward_cpe, leeward_cpe, side_cpes,
                          roof_uniform={type,left_uniform,right_uniform}.
    ``roof_edits``: {case_name: {var_key: str_value}} — per-case user edits.
    ``canopy_cpn_table``: {side: {normal_up: float, normal_dn: float, parallel: float}}
                          where each value is Ka*Cp,n already multiplied.
    """
    qu = params["qu"]
    kc_e = params["kc_e"]
    kc_i = params["kc_i"]
    cpi_up = params["cpi_uplift"]
    cpi_dn = params["cpi_downward"]

    ww_cpe = surface_data["windward_cpe"]
    lw_cpe = surface_data["leeward_cpe"]
    side_cpes = surface_data["side_cpes"]
    roof_uniform = surface_data.get("roof_uniform", {})

    side_worst = min(side_cpes) if side_cpes else -0.65

    def wu(cpe, cpi):
        return round(cfig(cpe, cpi, kc_e, kc_i) * qu, 4)

    span = geometry.span
    h = (geometry.eave_height + geometry.ridge_height) / 2.0
    h_over_d = h / span if span > 0 else 0.5
    split_pct = (geometry.apex_x / span * 100.0) if span > 0 else 50.0
    bldg_length = building_length if building_length and building_length > 0 else span

    std_zone_table = roof_cpe_zones(h_over_d)
    h_over_d_trans = h / bldg_length if bldg_length > 0 else h_over_d
    trans_zone_table_full = roof_cpe_zones(h_over_d_trans)

    def _zone_table_for_case(case_name):
        is_LR = case_name in ("W1", "W2")
        side = "left" if is_LR else "right"

        def _user_row_for(start_mult):
            for r_idx, (rs, re, _, _) in enumerate(TABLE_5_3A_ZONES):
                rs_end = float("inf") if re is None else re
                if rs <= start_mult < rs_end:
                    return r_idx
            return len(TABLE_5_3A_ZONES) - 1

        result = []
        cached = roof_edits.get(case_name, {})
        for s_mult, e_mult, std_up, std_dn in std_zone_table:
            r_idx = _user_row_for(s_mult)
            ka = cached.get(f"roof_{side}_{r_idx}_ka")
            up = cached.get(f"roof_{side}_{r_idx}_cpe_up")
            dn = cached.get(f"roof_{side}_{r_idx}_cpe_dn")
            if ka is not None and up is not None and dn is not None:
                try:
                    ka_f = float(ka)
                    result.append((s_mult, e_mult,
                                   float(up) * ka_f,
                                   float(dn) * ka_f))
                    continue
                except ValueError:
                    pass
            result.append((s_mult, e_mult, std_up, std_dn))
        return result

    def _transverse_worst():
        cached_t = {}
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
            ups, dns = [trans_zone_table_full[0][2]], [trans_zone_table_full[0][3]]
        return min(ups), max(dns)

    roof_worst_up, roof_worst_dn = _transverse_worst()

    def _build_full_zones(cpi_val, use_uplift, zone_table):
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

    def _split_zones(full_zones, split_pct):
        left, right = [], []
        for z in full_zones:
            if z.end_pct <= split_pct:
                left.append(RafterZoneLoad(
                    round(z.start_pct / split_pct * 100.0, 1),
                    round(z.end_pct / split_pct * 100.0, 1),
                    z.pressure))
            elif z.start_pct >= split_pct:
                r_span = 100.0 - split_pct
                right.append(RafterZoneLoad(
                    round((z.start_pct - split_pct) / r_span * 100.0, 1),
                    round((z.end_pct - split_pct) / r_span * 100.0, 1),
                    z.pressure))
            else:
                left.append(RafterZoneLoad(
                    round(z.start_pct / split_pct * 100.0, 1),
                    100.0, z.pressure))
                r_span = 100.0 - split_pct
                right.append(RafterZoneLoad(
                    0.0,
                    round((z.end_pct - split_pct) / r_span * 100.0, 1),
                    z.pressure))
        return left, right

    cases: list[WindCase] = []
    is_mono = roof_type == "mono"
    left_pitch = getattr(geometry, "left_pitch", geometry.roof_pitch)
    right_pitch = getattr(geometry, "right_pitch", geometry.roof_pitch)
    rtype = roof_uniform.get("type", "zones")
    left_uni = roof_uniform.get("left_uniform")
    right_uni = roof_uniform.get("right_uniform")

    # W1-W4: Crosswind
    if is_mono and rtype == "uniform" and left_uni:
        for case_num, is_upslope, cpi_val, envelope, desc_env in [
            (1, True, cpi_up, "max_uplift", "max uplift"),
            (2, True, cpi_dn, "max_downward", "max downward"),
            (3, False, cpi_up, "max_uplift", "max uplift"),
            (4, False, cpi_dn, "max_downward", "max downward"),
        ]:
            ww_p = wu(ww_cpe, cpi_val)
            lw_p = wu(lw_cpe, cpi_val)
            if is_upslope:
                left_wall, right_wall = ww_p, lw_p
                use_uplift = (envelope == "max_uplift")
                roof_cpe = left_uni[0] if use_uplift else left_uni[1]
            else:
                left_wall, right_wall = lw_p, ww_p
                roof_cpe = right_uni[0] if right_uni else left_uni[0]
            roof_p = wu(roof_cpe, cpi_val)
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
        for case_num, is_LR, envelope in [
            (1, True, "max_uplift"),
            (2, True, "max_downward"),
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
                if is_LR:
                    l_zones, r_zones = _split_zones(full_zones, split_pct)
                    left_role, right_role = "upwind", "downwind"
                else:
                    mirrored = mirror_zones(full_zones)
                    l_zones, r_zones = _split_zones(mirrored, split_pct)
                    left_role, right_role = "downwind", "upwind"
                l_uniform = r_uniform = 0.0
                if left_pitch >= 10.0 and left_uni:
                    if left_role == "upwind":
                        cpe = left_uni[0] if use_uplift else left_uni[1]
                    else:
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

    # W5-W8: Transverse
    for case_num, is_mirrored, envelope in [
        (5, False, "max_uplift"),
        (6, False, "max_downward"),
        (7, True, "max_uplift"),
        (8, True, "max_downward"),
    ]:
        desc_env = "max uplift" if envelope == "max_uplift" else "max downward"
        mir_label = " (mirrored)" if is_mirrored else ""
        cpi_val = cpi_up if envelope == "max_uplift" else cpi_dn
        roof_cpe = roof_worst_up if envelope == "max_uplift" else roof_worst_dn
        sw_p = wu(side_worst, cpi_val)
        roof_p = wu(roof_cpe, cpi_val)
        cases.append(WindCase(
            name=f"W{case_num}",
            description=f"Transverse{mir_label} - {desc_env}",
            direction="transverse_mirrored" if is_mirrored else "transverse",
            envelope=envelope, is_crosswind=False,
            left_wall=sw_p, right_wall=sw_p,
            left_rafter=roof_p, right_rafter=roof_p,
        ))

    # Canopy loads
    if canopy_left is not None or canopy_right is not None:
        from portal_frame.standards.wind_canopy import _compute_canopy_loads_from_table
        for wc in cases:
            wc.canopy_loads = _compute_canopy_loads_from_table(
                wc.name, canopy_left, canopy_right, canopy_cpn_table, qu)

    return cases
```

- [ ] **Step 4: Re-point Tk adapter at the pure function**

Edit `portal_frame/gui/wind_generator.py`. Replace the body of `synthesize_wind_cases(app)` (function defined around line 160 onward) with a thin adapter:

```python
def synthesize_wind_cases(app):
    """Tk adapter — collects state from app and delegates to pure synthesis."""
    from portal_frame.standards.wind_synthesis import synthesise_wind_cases

    canopy_left = app._get_canopy_config("left")
    canopy_right = app._get_canopy_config("right")
    p = get_wind_params(app)
    geom = app._build_geometry()
    try:
        bldg_length = float(app.building_depth.get())
    except (ValueError, AttributeError):
        bldg_length = geom.span

    # Surface data from the panel.
    sd = app.wind_table.get_surface_data()

    # Per-case edits — collapse StringVar dicts to plain {key: str}.
    roof_edits = {
        case: dict(edits) for case, edits in
        getattr(app.wind_table, "_roof_edits", {}).items()
    }
    # Also fold the *live* roof_vars into roof_edits[active_case] so the
    # active case sees current uncommitted edits.
    active = getattr(app.wind_table, "_active_case", None)
    if active is not None:
        live = {k: v.get() for k, v in
                getattr(app.wind_table, "_roof_vars", {}).items()}
        roof_edits.setdefault(active, {}).update(live)

    # Canopy Cp,n table — collapse to Ka*Cp,n products.
    canopy_cpn = {}
    for side in ("left", "right"):
        sv = getattr(app, "_canopy_cpn_vars", {}).get(side, {})
        try:
            canopy_cpn[side] = {
                "normal_up": float(sv["normal_up_ka"].get()) * float(sv["normal_up_cpn"].get()),
                "normal_dn": float(sv["normal_dn_ka"].get()) * float(sv["normal_dn_cpn"].get()),
                "parallel":  float(sv["parallel_ka"].get())  * float(sv["parallel_cpn"].get()),
            }
        except (KeyError, ValueError, AttributeError):
            pass

    return synthesise_wind_cases(
        geometry=geom, params=p, surface_data=sd,
        roof_edits=roof_edits, active_case=active,
        building_length=bldg_length, roof_type=app.roof_type_var.get(),
        canopy_left=canopy_left, canopy_right=canopy_right,
        canopy_cpn_table=canopy_cpn,
    )
```

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/test_wind_synthesis.py tests/test_wind*.py -v`
Expected: all pass. The existing Tk-side wind tests should be unchanged.

- [ ] **Step 6: Run the full suite to ensure no regression**

Run: `python -m pytest tests/ -q`
Expected: pass count ≥ previous (existing tests all green).

- [ ] **Step 7: Commit**

```bash
git add portal_frame/standards/wind_synthesis.py portal_frame/gui/wind_generator.py tests/test_wind_synthesis.py
git commit -m "refactor(wind): extract pure synthesise_wind_cases — no behaviour change"
```

---

### Task 2: Qt `dialogs/helpers.py` — `TextVar` + `styled_line_edit`

**Files:**
- Create: `portal_frame/gui_qt/dialogs/__init__.py`
- Create: `portal_frame/gui_qt/dialogs/helpers.py`
- Create: `tests/test_gui_qt_dialogs_helpers.py`

**Goal:** Provide a `StringVar`-like object so the Qt builders can mirror the Tk `_wall_vars`/`_roof_vars` dict-of-vars pattern with no API drift.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_dialogs_helpers.py`:

```python
"""Tests for dialogs helpers."""
from __future__ import annotations

import pytest
from PySide6.QtWidgets import QWidget

from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit


@pytest.mark.usefixtures("qtbot")
def test_textvar_get_set(qtbot):
    v = TextVar("1.0")
    assert v.get() == "1.0"
    v.set("2.5")
    assert v.get() == "2.5"


@pytest.mark.usefixtures("qtbot")
def test_textvar_emits_changed_on_set(qtbot):
    v = TextVar("0.0")
    sink = []
    v.changed.connect(lambda s: sink.append(s))
    v.set("3.14")
    assert sink == ["3.14"]


@pytest.mark.usefixtures("qtbot")
def test_textvar_does_not_emit_when_value_unchanged(qtbot):
    v = TextVar("0.0")
    sink = []
    v.changed.connect(lambda s: sink.append(s))
    v.set("0.0")
    assert sink == []


@pytest.mark.usefixtures("qtbot")
def test_styled_line_edit_bidirectional(qtbot):
    parent = QWidget()
    qtbot.addWidget(parent)
    v = TextVar("1.5")
    le = styled_line_edit(parent, v, width=60)
    qtbot.addWidget(le)
    assert le.text() == "1.5"
    le.setText("9.9")
    assert v.get() == "9.9"
    v.set("4.2")
    assert le.text() == "4.2"
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_dialogs_helpers.py -v`
Expected: `ImportError`.

- [ ] **Step 3: Create the helpers module**

Create `portal_frame/gui_qt/dialogs/__init__.py`:

```python
"""Qt dialogs package."""
from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel  # noqa: F401
```

Create `portal_frame/gui_qt/dialogs/helpers.py`:

```python
"""Helpers shared across the Qt dialog widgets.

TextVar gives `_wall_vars`/`_roof_vars` dict-of-vars parity with the Tk
StringVar pattern, so the same pure synthesis function can read both
codebases without an adapter shim.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QLineEdit, QWidget

from portal_frame.gui_qt.theme import COLORS, FONT_MONO


class TextVar(QObject):
    """Minimal StringVar analogue: get/set with a `changed(str)` signal."""

    changed = Signal(str)

    def __init__(self, initial: str = "") -> None:
        super().__init__()
        self._value = str(initial)

    def get(self) -> str:
        return self._value

    def set(self, value) -> None:
        new = str(value)
        if new != self._value:
            self._value = new
            self.changed.emit(new)


def styled_line_edit(parent: QWidget, var: TextVar, width: int = 60) -> QLineEdit:
    """QLineEdit two-way-bound to a TextVar. Style matches the Tk styled_entry."""
    le = QLineEdit(var.get(), parent)
    le.setFont(FONT_MONO)
    le.setFixedWidth(width)
    le.setStyleSheet(
        f"QLineEdit {{ background: {COLORS['bg_input']};"
        f" color: {COLORS['fg_bright']};"
        f" border: 1px solid {COLORS['border']};"
        f" padding: 1px 3px; }}"
        f"QLineEdit:focus {{ border: 1px solid {COLORS['accent']}; }}"
    )
    le.textEdited.connect(var.set)  # user typing -> var
    var.changed.connect(lambda s, w=le: w.setText(s) if w.text() != s else None)
    return le
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_dialogs_helpers.py -v`
Expected: all 4 pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/dialogs/__init__.py portal_frame/gui_qt/dialogs/helpers.py tests/test_gui_qt_dialogs_helpers.py
git commit -m "feat(qt-m4): TextVar + styled_line_edit helpers for dialog widgets"
```

---

### Task 3: Qt `WindSurfacePanel` skeleton (case-tab strip + sub-tab area)

**Files:**
- Create: `portal_frame/gui_qt/dialogs/wind_surface_panel.py`
- Create: `tests/test_gui_qt_wind_surface_panel.py`

**Goal:** A `QWidget` with the 8 case tabs (W1–W8) and a sub-tab area (Walls / Roof). Mirrors the Tk class shape: keeps the same instance attributes (`_wall_vars`, `_roof_vars`, `_roof_edits`, `_active_case`, `_case_btns`, `_sub_tabs`, `_sub_tab_btns`, `_active_sub`) so the pure synthesis function and builders work uniformly. Sub-tab pages are *empty* in this task; Walls / Roof content is added in Tasks 4–5.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_wind_surface_panel.py`:

```python
"""Tests for WindSurfacePanel (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel


@pytest.mark.usefixtures("qtbot")
def test_panel_constructs(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    assert p._wall_vars == {}
    assert p._roof_vars == {}
    assert p._roof_edits == {}
    assert p._active_case is None


@pytest.mark.usefixtures("qtbot")
def test_panel_has_eight_case_buttons(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    for name in ("W1", "W2", "W3", "W4", "W5", "W6", "W7", "W8"):
        assert name in p._case_btns


@pytest.mark.usefixtures("qtbot")
def test_panel_has_walls_and_roof_sub_tabs(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    assert "Walls" in p._sub_tabs
    assert "Roof" in p._sub_tabs
    assert p._active_sub == "Walls"


@pytest.mark.usefixtures("qtbot")
def test_panel_select_case_toggles_active(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    p._select_case("W1")
    assert p._active_case == "W1"
    p._select_case("W1")  # second click clears
    assert p._active_case is None


@pytest.mark.usefixtures("qtbot")
def test_panel_select_case_emits_signal(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    sink = []
    p.case_selected.connect(lambda n: sink.append(n))
    p._select_case("W3")
    assert sink == ["W3"]
    p._select_case("W3")
    assert sink == ["W3", None]


@pytest.mark.usefixtures("qtbot")
def test_panel_add_and_hide_sub_tab(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    page = p.add_sub_tab("Canopy")
    assert "Canopy" in p._sub_tabs
    assert page is p._sub_tabs["Canopy"]
    p.set_sub_tab_visible("Canopy", False)
    assert not p._sub_tab_btns["Canopy"].isVisible()
    p.set_sub_tab_visible("Canopy", True)
    # On Qt, isVisible() returns False until widget shown — guard with isVisibleTo
    assert p._sub_tab_btns["Canopy"].isVisibleTo(p)
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_wind_surface_panel.py -v`
Expected: `ImportError`.

- [ ] **Step 3: Implement the panel**

Create `portal_frame/gui_qt/dialogs/wind_surface_panel.py`:

```python
"""Surface-based wind coefficient panel (Qt).

Mirrors gui/dialogs/wind_surface_panel.py. Holds:
- W1-W8 case tab strip + sub-tab strip (Walls/Roof + opt. Canopy).
- _wall_vars / _roof_vars / _roof_edits state dicts (same keys as Tk).
- populate / get_surface_data / get_editor_state / set_editor_state API.

Sub-tab page content (Walls / Roof) is built by free functions in
wall_builders.py / roof_builders.py to keep this file focused on
state management and signal routing.
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.theme import COLORS, FONT_BOLD, FONT_SMALL


_CASE_INFO = [
    ("W1", "L-R", "uplift",   "crosswind"),
    ("W2", "L-R", "downward", "crosswind"),
    ("W3", "R-L", "uplift",   "crosswind"),
    ("W4", "R-L", "downward", "crosswind"),
    ("W5", "90",  "uplift",   "transverse"),
    ("W6", "90",  "downward", "transverse"),
    ("W7", "270", "uplift",   "transverse"),
    ("W8", "270", "downward", "transverse"),
]


class _CaseButton(QLabel):
    """Clickable case tab — emits clicked(name) on mouse press."""

    clicked = Signal(str)

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(name, parent)
        self._name = name
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, e):  # noqa: N802
        if e.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._name)
        super().mousePressEvent(e)


class WindSurfacePanel(QWidget):
    """W1-W8 case tabs + Walls/Roof/(Canopy) sub-tabs."""

    case_selected = Signal(object)  # str or None
    surface_changed = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        get_geometry_fn: Callable[[], dict] | None = None,
        get_wind_params_fn: Callable[[], dict] | None = None,
    ) -> None:
        super().__init__(parent)
        self.get_geometry_fn = get_geometry_fn
        self.get_wind_params_fn = get_wind_params_fn

        self._wall_vars: dict = {}
        self._roof_vars: dict = {}
        self._roof_edits: dict = {}
        self._cfig_labels: dict = {}
        self._pnet_labels: dict = {}
        self._dist_labels: dict = {}
        self._roof_uniform = {"type": "zones",
                              "left_uniform": None,
                              "right_uniform": None}

        self._active_case: str | None = None
        self._case_btns: dict = {}
        self._sub_tabs: dict[str, QWidget] = {}
        self._sub_tab_btns: dict[str, QLabel] = {}
        self._active_sub: str | None = None

        self._recalc_scheduled = False

        self._build_ui()

    # ---- UI build ------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Case-tab strip
        case_strip = QFrame()
        cs_layout = QHBoxLayout(case_strip)
        cs_layout.setContentsMargins(4, 4, 4, 4)
        cs_layout.setSpacing(2)

        cs_layout.addWidget(self._make_strip_label("CROSSWIND"))
        for name, direction, envelope, _ in _CASE_INFO[:4]:
            cs_layout.addWidget(self._build_case_button(name, direction, envelope))
        cs_layout.addSpacing(8)
        cs_layout.addWidget(self._make_strip_label("TRANSVERSE"))
        for name, direction, envelope, _ in _CASE_INFO[4:]:
            cs_layout.addWidget(self._build_case_button(name, direction, envelope))
        cs_layout.addStretch(1)
        root.addWidget(case_strip)

        # Sub-tab bar
        self._tab_bar = QFrame()
        self._tab_bar.setStyleSheet(f"background: {COLORS['bg']};")
        self._tab_bar_layout = QHBoxLayout(self._tab_bar)
        self._tab_bar_layout.setContentsMargins(0, 0, 0, 0)
        self._tab_bar_layout.setSpacing(0)
        root.addWidget(self._tab_bar)

        # Stacked content
        self._stack = QStackedLayout()
        root.addLayout(self._stack)

        for name in ("Walls", "Roof"):
            self._register_sub_tab(name)

        self._select_sub("Walls")

    def _make_strip_label(self, text: str) -> QLabel:
        lbl = QLabel(text)
        lbl.setFont(FONT_SMALL)
        lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
        return lbl

    def _build_case_button(self, name: str, direction: str, envelope: str) -> _CaseButton:
        if envelope == "uplift":
            active_bg, active_fg = "#1b5e7a", "#7fdbff"
        else:
            active_bg, active_fg = "#5e3a1b", "#ffbd7f"
        arrow = {"L-R": "→", "R-L": "←",
                 "90": "↑", "270": "↓"}.get(direction, "")
        btn = _CaseButton(name)
        btn.setFont(FONT_BOLD)
        btn.setContentsMargins(4, 2, 4, 2)
        btn.setStyleSheet(
            f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 2px 4px;"
        )
        btn.clicked.connect(self._select_case)
        self._case_btns[name] = {
            "widget": btn, "direction": direction, "envelope": envelope,
            "arrow": arrow, "active_bg": active_bg, "active_fg": active_fg,
        }
        return btn

    def _register_sub_tab(self, name: str) -> QWidget:
        btn = QLabel(f"  {name}  ")
        btn.setFont(FONT_BOLD)
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.setStyleSheet(
            f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 6px 4px;"
        )

        # Wire click via mousePressEvent shim — QLabel has no clicked signal.
        def _press(_e, n=name):
            self._select_sub(n)
        btn.mousePressEvent = _press  # type: ignore[assignment]

        self._tab_bar_layout.addWidget(btn)
        self._sub_tab_btns[name] = btn

        page = QWidget()
        page.setStyleSheet(f"background: {COLORS['bg_panel']};")
        QVBoxLayout(page).setContentsMargins(4, 4, 4, 4)
        self._sub_tabs[name] = page
        self._stack.addWidget(page)
        return page

    # ---- Public API ----------------------------------------------------

    def add_sub_tab(self, name: str) -> QWidget:
        """Append a named sub-tab and return its content widget."""
        if name in self._sub_tabs:
            return self._sub_tabs[name]
        return self._register_sub_tab(name)

    def set_sub_tab_visible(self, name: str, visible: bool) -> None:
        btn = self._sub_tab_btns.get(name)
        if btn is None:
            return
        btn.setVisible(visible)
        if not visible and self._active_sub == name:
            self._select_sub("Walls")

    # ---- Internal ------------------------------------------------------

    def _select_sub(self, name: str) -> None:
        if name not in self._sub_tabs or self._active_sub == name:
            return
        for n, b in self._sub_tab_btns.items():
            b.setStyleSheet(
                f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 6px 4px;"
            )
        self._sub_tab_btns[name].setStyleSheet(
            f"background: {COLORS['accent']};"
            f" color: {COLORS['fg_bright']}; padding: 6px 4px;"
        )
        self._stack.setCurrentWidget(self._sub_tabs[name])
        self._active_sub = name

    def _select_case(self, name: str) -> None:
        self._snapshot_roof_edits()

        # Deactivate previous
        if self._active_case and self._active_case in self._case_btns:
            prev = self._case_btns[self._active_case]
            prev["widget"].setStyleSheet(
                f"background: {COLORS['bg']}; color: {COLORS['fg_dim']}; padding: 2px 4px;"
            )

        if self._active_case == name:
            self._active_case = None
            self.case_selected.emit(None)
            return

        self._active_case = name
        info = self._case_btns[name]
        info["widget"].setStyleSheet(
            f"background: {info['active_bg']};"
            f" color: {info['active_fg']}; padding: 2px 4px;"
        )
        # Rebuild roof table (free function — gated; resolved by Task 5).
        self._rebuild_roof_table_for(name)
        self._restore_roof_edits(name)
        self.case_selected.emit(name)

    def _snapshot_roof_edits(self) -> None:
        if not self._active_case:
            return
        snap = {k: v.get() for k, v in self._roof_vars.items()}
        if snap:
            self._roof_edits[self._active_case] = snap

    def _restore_roof_edits(self, case_name: str) -> None:
        cached = self._roof_edits.get(case_name)
        if not cached:
            return
        for k, v in cached.items():
            var = self._roof_vars.get(k)
            if var is not None:
                var.set(v)

    def _rebuild_roof_table_for(self, case_name: str) -> None:
        """Defer to roof_builders. Resolved in Task 5; no-op in Task 3."""
        try:
            from portal_frame.gui_qt.dialogs.roof_builders import rebuild_roof_table
        except ImportError:
            return
        case_group = next(
            (g for n, _, _, g in _CASE_INFO if n == case_name), "crosswind")
        rebuild_roof_table(self, case_group, case_name=case_name)

    # ---- Recalc scheduling ---------------------------------------------

    def _schedule_recalc(self) -> None:
        if self._recalc_scheduled:
            return
        self._recalc_scheduled = True
        QTimer.singleShot(0, self._recalc_pressures)

    def _recalc_pressures(self) -> None:
        """Resolved by Task 4/5 (needs labels). No-op until then."""
        self._recalc_scheduled = False
        if self.surface_changed:
            self.surface_changed.emit()
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_wind_surface_panel.py -v`
Expected: all 6 pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/dialogs/wind_surface_panel.py tests/test_gui_qt_wind_surface_panel.py
git commit -m "feat(qt-m4): WindSurfacePanel skeleton — case tabs + sub-tab framework"
```

---

### Task 4: Qt `wall_builders.py` — Walls sub-tab content

**Files:**
- Create: `portal_frame/gui_qt/dialogs/wall_builders.py`
- Create: `tests/test_gui_qt_wall_builders.py`

**Goal:** Free function `build_walls_page(panel, parent)` that adds a grid: header row + Windward / Leeward / 4 Side rows, each with Distance label / Ka / Cp,e entries and Cfig/pnet output labels (uplift+downward). Registers `TextVar`s on `panel._wall_vars` keyed `{key}_ka` / `{key}_cpe`, and labels on `panel._cfig_labels[f"wall_{key}_{env}"]` / `panel._pnet_labels[...]`. Every Ka/Cp,e var change schedules a recalc.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_wall_builders.py`:

```python
"""Tests for wall_builders (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.dialogs.wall_builders import build_walls_page
from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel


@pytest.mark.usefixtures("qtbot")
def test_walls_registers_windward_and_leeward_vars(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    walls_page = p._sub_tabs["Walls"]
    build_walls_page(p, walls_page)
    assert "windward_ka" in p._wall_vars
    assert "windward_cpe" in p._wall_vars
    assert "leeward_ka" in p._wall_vars
    assert "leeward_cpe" in p._wall_vars


@pytest.mark.usefixtures("qtbot")
def test_walls_registers_four_side_zones(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    for i in range(4):
        assert f"side_{i}_ka" in p._wall_vars
        assert f"side_{i}_cpe" in p._wall_vars


@pytest.mark.usefixtures("qtbot")
def test_walls_label_dicts_populated(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    for env in ("uplift", "downward"):
        assert f"wall_windward_{env}" in p._cfig_labels
        assert f"wall_windward_{env}" in p._pnet_labels
        assert f"wall_leeward_{env}" in p._cfig_labels


@pytest.mark.usefixtures("qtbot")
def test_walls_var_change_schedules_recalc(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    sink = []
    p.surface_changed.connect(lambda: sink.append(1))
    p._wall_vars["windward_cpe"].set("0.9")
    qtbot.wait(20)
    assert sink, "surface_changed should fire after Ka/Cp,e edit"
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_wall_builders.py -v`
Expected: `ImportError`.

- [ ] **Step 3: Implement wall_builders**

Create `portal_frame/gui_qt/dialogs/wall_builders.py`:

```python
"""Walls sub-tab builder for WindSurfacePanel (Qt)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QWidget

from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit
from portal_frame.gui_qt.theme import COLORS, FONT_BOLD, FONT_MONO, FONT_SMALL
from portal_frame.standards.wind_nzs1170_2 import SIDE_WALL_CPE_ZONES


def _hdr(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(FONT_BOLD)
    lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _sub_hdr(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setFont(FONT_SMALL)
    lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _out_label(color_key: str) -> QLabel:
    lbl = QLabel("--")
    lbl.setFont(FONT_MONO)
    lbl.setStyleSheet(f"color: {COLORS[color_key]};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def build_walls_page(panel, parent: QWidget) -> None:
    """Populate the Walls sub-tab with the External wall table."""
    layout = parent.layout()
    if layout is None:
        return

    title = QLabel("EXTERNAL")
    title.setFont(FONT_BOLD)
    title.setStyleSheet(f"color: {COLORS['fg_dim']};")
    layout.addWidget(title)

    grid = QGridLayout()
    grid.setHorizontalSpacing(4)
    grid.setVerticalSpacing(2)
    layout.addLayout(grid)

    # Header row 0
    for col, text in enumerate(("Surface", "Distance", "Ka", "Cp,e")):
        grid.addWidget(_hdr(text), 0, col)
    grid.addWidget(_hdr("Cfig"), 0, 4, 1, 2)
    grid.addWidget(_hdr("pnet"), 0, 6, 1, 2)
    # Header row 1 (sub)
    for col, text in zip((4, 5, 6, 7), ("uplift", "downward", "uplift", "downward")):
        grid.addWidget(_sub_hdr(text), 1, col)

    row = 2
    for key, surface, dist, default_cpe, is_side in [
        ("windward", "Windward", "All", 0.7, False),
        ("leeward",  "Leeward",  "",    -0.5, False),
    ]:
        _add_row(panel, grid, row, key, surface, dist, default_cpe)
        row += 1

    side_hdr = QLabel("Side")
    side_hdr.setFont(FONT_BOLD)
    grid.addWidget(side_hdr, row, 0)
    row += 1

    for i, (s_mult, e_mult, cpe) in enumerate(SIDE_WALL_CPE_ZONES):
        zone_label = f"{s_mult:.0f}h" + ("-end" if e_mult is None else f"-{e_mult:.0f}h")
        _add_row(panel, grid, row, f"side_{i}", "", zone_label, cpe)
        row += 1

    layout.addStretch(1)


def _add_row(panel, grid: QGridLayout, row: int, key: str,
             surface: str, dist_text: str, default_cpe: float) -> None:
    if surface:
        s_lbl = QLabel(surface)
        s_lbl.setFont(FONT_MONO)
        grid.addWidget(s_lbl, row, 0)

    dist_lbl = QLabel(dist_text)
    dist_lbl.setFont(FONT_MONO)
    dist_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
    grid.addWidget(dist_lbl, row, 1)
    panel._dist_labels[f"wall_{key}_dist"] = dist_lbl

    ka_var = TextVar("1.0")
    panel._wall_vars[f"{key}_ka"] = ka_var
    grid.addWidget(styled_line_edit(panel, ka_var, width=50), row, 2)

    cpe_var = TextVar(str(default_cpe))
    panel._wall_vars[f"{key}_cpe"] = cpe_var
    grid.addWidget(styled_line_edit(panel, cpe_var, width=60), row, 3)

    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("warning")
        grid.addWidget(lbl, row, 4 + j)
        panel._cfig_labels[f"wall_{key}_{env}"] = lbl
    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("success")
        grid.addWidget(lbl, row, 6 + j)
        panel._pnet_labels[f"wall_{key}_{env}"] = lbl

    ka_var.changed.connect(lambda *_: panel._schedule_recalc())
    cpe_var.changed.connect(lambda *_: panel._schedule_recalc())
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_wall_builders.py -v`
Expected: all 4 pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/dialogs/wall_builders.py tests/test_gui_qt_wall_builders.py
git commit -m "feat(qt-m4): Walls sub-tab builder + var registration"
```

---

### Task 5: Qt `roof_builders.py` — Roof sub-tab content (crosswind per-rafter + transverse)

**Files:**
- Create: `portal_frame/gui_qt/dialogs/roof_builders.py`
- Create: `tests/test_gui_qt_roof_builders.py`

**Goal:** Free functions `build_roof_page(panel, parent)`, `rebuild_roof_table(panel, direction, case_name=None)`, `build_roof_crosswind_per_rafter(panel, container, is_LR)`, `build_roof_transverse(panel, container)`. Mirrors the Tk roof_builders. Crosswind crosswind table has per-rafter rows keyed `roof_{left|right}_{i}_ka`/`_cpe_up`/`_cpe_dn`; transverse table keyed `roof_trans_{i}_*`. Default Cp,e values come from `TABLE_5_3A_ZONES` or `roof_cpe_zones(h/d)` depending on whether geometry is available. Builds zone-label strings via `panel.get_geometry_fn()` if available, else falls back to `"{s_mult:.0f}h-..."`.

- [ ] **Step 1: Write the failing test**

Create `tests/test_gui_qt_roof_builders.py`:

```python
"""Tests for roof_builders (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.dialogs.roof_builders import (
    build_roof_page, rebuild_roof_table,
)
from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel


@pytest.mark.usefixtures("qtbot")
def test_roof_page_builds_with_no_geometry(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    # Initial build is crosswind by default.
    keys = list(p._roof_vars.keys())
    assert any(k.startswith("roof_left_") for k in keys)
    assert any(k.startswith("roof_right_") for k in keys)


@pytest.mark.usefixtures("qtbot")
def test_rebuild_transverse_uses_roof_trans_keys(qtbot):
    p = WindSurfacePanel(get_geometry_fn=lambda: {"h": 6.0, "span": 20.0, "length": 30.0})
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    rebuild_roof_table(p, "transverse", case_name="W5")
    assert any(k.startswith("roof_trans_") for k in p._roof_vars)


@pytest.mark.usefixtures("qtbot")
def test_rebuild_crosswind_LR_vs_RL_keys_same_shape(qtbot):
    p = WindSurfacePanel(get_geometry_fn=lambda: {"h": 6.0, "span": 20.0, "length": 30.0})
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    rebuild_roof_table(p, "crosswind", case_name="W1")
    n_lr = sum(1 for k in p._roof_vars if k.endswith("_ka"))
    rebuild_roof_table(p, "crosswind", case_name="W3")
    n_rl = sum(1 for k in p._roof_vars if k.endswith("_ka"))
    assert n_lr == n_rl  # same shape


@pytest.mark.usefixtures("qtbot")
def test_roof_change_schedules_recalc(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_roof_page(p, p._sub_tabs["Roof"])
    sink = []
    p.surface_changed.connect(lambda: sink.append(1))
    first_ka = next(k for k in p._roof_vars if k.endswith("_ka"))
    p._roof_vars[first_ka].set("0.7")
    qtbot.wait(20)
    assert sink
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_roof_builders.py -v`
Expected: `ImportError`.

- [ ] **Step 3: Implement roof_builders**

Create `portal_frame/gui_qt/dialogs/roof_builders.py`:

```python
"""Roof sub-tab builder for WindSurfacePanel (Qt).

Two table shapes: crosswind (per-rafter zones, L/R) and transverse
(uniform zones along building length).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QLabel, QVBoxLayout, QWidget

from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit
from portal_frame.gui_qt.theme import COLORS, FONT_BOLD, FONT_MONO, FONT_SMALL
from portal_frame.standards.wind_nzs1170_2 import TABLE_5_3A_ZONES, roof_cpe_zones


def build_roof_page(panel, parent: QWidget) -> None:
    """Initial build of the Roof sub-tab (crosswind by default)."""
    layout = parent.layout()
    if layout is None:
        return

    panel._roof_header_lbl = QLabel("EXTERNAL — Crosswind Slope (Table 5.3A)")
    panel._roof_header_lbl.setFont(FONT_BOLD)
    panel._roof_header_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
    layout.addWidget(panel._roof_header_lbl)

    panel._roof_container = QWidget()
    QVBoxLayout(panel._roof_container).setContentsMargins(0, 0, 0, 0)
    layout.addWidget(panel._roof_container)

    rebuild_roof_table(panel, "crosswind")


def rebuild_roof_table(panel, direction: str, case_name: str | None = None) -> None:
    """Rebuild the roof table in place — clears state, repopulates."""
    # Clear existing vars/labels (Tk's del pattern).
    panel._roof_vars.clear()
    for key in list(panel._cfig_labels.keys()):
        if key.startswith("roof_"):
            del panel._cfig_labels[key]
    for key in list(panel._pnet_labels.keys()):
        if key.startswith("roof_"):
            del panel._pnet_labels[key]
    for key in list(panel._dist_labels.keys()):
        if key.startswith("roof_"):
            del panel._dist_labels[key]

    # Drain the container layout.
    cont_layout: QVBoxLayout = panel._roof_container.layout()
    while cont_layout.count():
        item = cont_layout.takeAt(0)
        w = item.widget()
        if w is not None:
            w.setParent(None)
            w.deleteLater()

    tbl_widget = QWidget()
    grid = QGridLayout(tbl_widget)
    grid.setHorizontalSpacing(4)
    grid.setVerticalSpacing(2)
    cont_layout.addWidget(tbl_widget)

    if direction == "crosswind":
        is_LR = case_name not in ("W3", "W4")
        panel._roof_header_lbl.setText(
            f"EXTERNAL — Crosswind ({'L→R' if is_LR else 'R→L'})")
        build_roof_crosswind_per_rafter(panel, grid, is_LR)
    else:
        panel._roof_header_lbl.setText(
            "EXTERNAL — Transverse (Table 5.3A — zones along building length)")
        build_roof_transverse(panel, grid)

    panel._schedule_recalc()


def _header_row(grid: QGridLayout) -> None:
    for col, text in enumerate(("Surface", "Distance", "Ka")):
        lbl = QLabel(text); lbl.setFont(FONT_BOLD)
        lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(lbl, 0, col)
    grid.addWidget(_span_hdr("Cp,e"), 0, 3, 1, 2)
    grid.addWidget(_span_hdr("Cfig"), 0, 5, 1, 2)
    grid.addWidget(_span_hdr("pnet"), 0, 7, 1, 2)
    for col, text in zip((3, 4, 5, 6, 7, 8),
                         ("uplift", "downward",
                          "uplift", "downward",
                          "uplift", "downward")):
        sub = QLabel(text); sub.setFont(FONT_SMALL)
        sub.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        grid.addWidget(sub, 1, col)


def _span_hdr(text: str) -> QLabel:
    lbl = QLabel(text); lbl.setFont(FONT_BOLD)
    lbl.setStyleSheet(f"color: {COLORS['fg_dim']}; background: {COLORS['bg']};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
    return lbl


def _out_label(color_key: str) -> QLabel:
    lbl = QLabel("--")
    lbl.setFont(FONT_MONO)
    lbl.setStyleSheet(f"color: {COLORS[color_key]};")
    lbl.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return lbl


def _zone_label(s_mult: float, e_mult, h_ref, ref_dim) -> str:
    if h_ref and ref_dim:
        start_m = s_mult * h_ref
        end_m = ref_dim if e_mult is None else min(e_mult * h_ref, ref_dim)
        return f"{start_m:.1f}-{end_m:.1f}m"
    return f"{s_mult:.0f}h" + ("-end" if e_mult is None else f"-{e_mult:.0f}h")


def _add_zone_row(panel, grid: QGridLayout, row: int, key: str,
                  surface_label: str | None, dist_text: str,
                  cpe_up: float, cpe_dn: float) -> None:
    if surface_label is not None:
        s_lbl = QLabel(surface_label); s_lbl.setFont(FONT_MONO)
        grid.addWidget(s_lbl, row, 0)

    d_lbl = QLabel(dist_text)
    d_lbl.setFont(FONT_MONO)
    d_lbl.setStyleSheet(f"color: {COLORS['fg_dim']};")
    grid.addWidget(d_lbl, row, 1)
    panel._dist_labels[f"roof_{key}_dist"] = d_lbl

    ka_var = TextVar("1.0")
    panel._roof_vars[f"{key}_ka"] = ka_var
    grid.addWidget(styled_line_edit(panel, ka_var, width=50), row, 2)

    up_var = TextVar(str(cpe_up))
    panel._roof_vars[f"{key}_cpe_up"] = up_var
    grid.addWidget(styled_line_edit(panel, up_var, width=60), row, 3)

    dn_var = TextVar(str(cpe_dn))
    panel._roof_vars[f"{key}_cpe_dn"] = dn_var
    grid.addWidget(styled_line_edit(panel, dn_var, width=60), row, 4)

    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("warning")
        grid.addWidget(lbl, row, 5 + j)
        panel._cfig_labels[f"roof_{key}_{env}"] = lbl
    for j, env in enumerate(("uplift", "downward")):
        lbl = _out_label("success")
        grid.addWidget(lbl, row, 7 + j)
        panel._pnet_labels[f"roof_{key}_{env}"] = lbl

    ka_var.changed.connect(lambda *_: panel._schedule_recalc())
    up_var.changed.connect(lambda *_: panel._schedule_recalc())
    dn_var.changed.connect(lambda *_: panel._schedule_recalc())


def build_roof_crosswind_per_rafter(panel, grid: QGridLayout, is_LR: bool) -> None:
    _header_row(grid)
    row = 2

    h_ref = span_ref = None
    if panel.get_geometry_fn is not None:
        try:
            g = panel.get_geometry_fn()
            h_ref, span_ref = g["h"], g["span"]
        except Exception:
            h_ref = span_ref = None

    left_uni = panel._roof_uniform.get("left_uniform")
    right_uni = panel._roof_uniform.get("right_uniform")

    if is_LR:
        left_role, right_role = "upwind", "downwind"
    else:
        left_role, right_role = "downwind", "upwind"

    for side, role, uni_data in [("Left", left_role, left_uni),
                                 ("Right", right_role, right_uni)]:
        side_lower = side.lower()
        surface_label = f"{side} ({role})"

        if uni_data is not None:
            if role == "upwind":
                cpe_up_val = uni_data[0] if len(uni_data) >= 1 else -0.9
                cpe_dn_val = uni_data[1] if len(uni_data) >= 2 else -0.4
            else:
                cpe_val = uni_data[2] if len(uni_data) >= 3 else uni_data[0]
                cpe_up_val = cpe_dn_val = cpe_val
            key = f"roof_{side_lower}_{role}"
            _add_zone_row(panel, grid, row, key, surface_label,
                          f"Tbl 5.3({'B' if role == 'upwind' else 'C'})",
                          cpe_up_val, cpe_dn_val)
            row += 1
            continue

        first = True
        for i, (s_mult, e_mult, cpe_up, cpe_dn) in enumerate(TABLE_5_3A_ZONES):
            if h_ref and span_ref and s_mult * h_ref >= span_ref:
                continue
            zone_label = _zone_label(s_mult, e_mult, h_ref, span_ref)
            key = f"roof_{side_lower}_{i}"
            _add_zone_row(panel, grid, row, key,
                          surface_label if first else None,
                          zone_label, cpe_up, cpe_dn)
            row += 1
            first = False


def build_roof_transverse(panel, grid: QGridLayout) -> None:
    _header_row(grid)
    row = 2

    h_ref = depth = None
    if panel.get_geometry_fn is not None:
        try:
            g = panel.get_geometry_fn()
            h_ref, depth = g["h"], g["length"]
        except Exception:
            h_ref = depth = None

    if h_ref and depth and depth > 0:
        zones = roof_cpe_zones(h_ref / depth)
    else:
        zones = list(TABLE_5_3A_ZONES)

    first = True
    for i, (s_mult, e_mult, cpe_up, cpe_dn) in enumerate(zones):
        if h_ref and depth and s_mult * h_ref >= depth:
            continue
        zone_label = _zone_label(s_mult, e_mult, h_ref, depth)
        key = f"roof_trans_{i}"
        _add_zone_row(panel, grid, row, key,
                      "Roof" if first else None,
                      zone_label, cpe_up, cpe_dn)
        row += 1
        first = False
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_roof_builders.py -v`
Expected: all 4 pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/dialogs/roof_builders.py tests/test_gui_qt_roof_builders.py
git commit -m "feat(qt-m4): Roof sub-tab builder — crosswind + transverse tables"
```

---

### Task 6: Wire panel — populate, get_surface_data, _recalc_pressures, editor_state

**Files:**
- Modify: `portal_frame/gui_qt/dialogs/wind_surface_panel.py`
- Modify: `tests/test_gui_qt_wind_surface_panel.py`

**Goal:** Now that Walls and Roof builders exist, finish the public API: `populate(surface_data)`, `get_surface_data()`, `get_editor_state()`, `set_editor_state(state)`, plus real `_recalc_pressures()` that writes Cfig/pnet text into the registered labels.

- [ ] **Step 1: Add the failing tests**

Append to `tests/test_gui_qt_wind_surface_panel.py`:

```python
from portal_frame.gui_qt.dialogs.wall_builders import build_walls_page
from portal_frame.gui_qt.dialogs.roof_builders import build_roof_page


@pytest.mark.usefixtures("qtbot")
def test_populate_sets_windward_and_leeward(qtbot):
    p = WindSurfacePanel(get_wind_params_fn=lambda: {
        "qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
        "cpi_uplift": 0.2, "cpi_downward": -0.3})
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p.populate({
        "walls": {"windward_cpe": 0.8, "leeward_cpe": -0.5,
                  "side_zones": []},
        "roof": {"type": "zones", "left_uniform": None, "right_uniform": None},
        "building_depth": 30.0,
    })
    assert p._wall_vars["windward_cpe"].get() == "0.8"
    assert p._wall_vars["leeward_cpe"].get() == "-0.5"


@pytest.mark.usefixtures("qtbot")
def test_recalc_pressures_writes_pnet_labels(qtbot):
    p = WindSurfacePanel(get_wind_params_fn=lambda: {
        "qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
        "cpi_uplift": 0.2, "cpi_downward": -0.3})
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p._wall_vars["windward_cpe"].set("0.7")
    qtbot.wait(20)  # let QTimer.singleShot fire
    # Cfig = 0.7*1*0.8 - 0.2*1.0 = 0.36; pnet = 0.36 * 1.2 = 0.432
    lbl = p._pnet_labels["wall_windward_uplift"]
    assert "0.43" in lbl.text() or "+0.43" in lbl.text()


@pytest.mark.usefixtures("qtbot")
def test_get_surface_data_round_trip(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p._wall_vars["windward_cpe"].set("0.8")
    sd = p.get_surface_data()
    assert sd["windward_cpe"] == pytest.approx(0.8)


@pytest.mark.usefixtures("qtbot")
def test_editor_state_round_trip(qtbot):
    p = WindSurfacePanel()
    qtbot.addWidget(p)
    build_walls_page(p, p._sub_tabs["Walls"])
    build_roof_page(p, p._sub_tabs["Roof"])
    p._wall_vars["windward_cpe"].set("0.9")
    state = p.get_editor_state()
    p._wall_vars["windward_cpe"].set("0.1")
    p.set_editor_state(state)
    assert p._wall_vars["windward_cpe"].get() == "0.9"
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_wind_surface_panel.py -v`
Expected: 4 new failures (`populate`, `_recalc_pressures` label text, `get_surface_data`, editor state).

- [ ] **Step 3: Implement the methods**

Edit `portal_frame/gui_qt/dialogs/wind_surface_panel.py`. Replace `_recalc_pressures` and add new methods at the end of the class:

```python
    def _recalc_pressures(self) -> None:
        self._recalc_scheduled = False
        if self.get_wind_params_fn is None:
            self.surface_changed.emit()
            return
        try:
            p = self.get_wind_params_fn()
        except Exception:
            return
        qu = p.get("qu", 0)
        kc_e = p.get("kc_e", 0.8)
        kc_i = p.get("kc_i", 1.0)
        cpi_up = p.get("cpi_uplift", 0.2)
        cpi_dn = p.get("cpi_downward", -0.3)

        def _fmt(v):
            return f"{v:+.2f}" if v != 0 else "0.00"

        wall_keys = ["windward", "leeward"] + [f"side_{i}" for i in range(4)]
        for key in wall_keys:
            ka_v = self._wall_vars.get(f"{key}_ka")
            cpe_v = self._wall_vars.get(f"{key}_cpe")
            if not ka_v or not cpe_v:
                continue
            try:
                ka = float(ka_v.get()); cpe = float(cpe_v.get())
            except ValueError:
                continue
            for env, cpi in (("uplift", cpi_up), ("downward", cpi_dn)):
                cfig_v = round(cpe * ka * kc_e - cpi * kc_i, 4)
                pnet = round(cfig_v * qu, 4)
                if (lbl := self._cfig_labels.get(f"wall_{key}_{env}")):
                    lbl.setText(_fmt(cfig_v))
                if (lbl := self._pnet_labels.get(f"wall_{key}_{env}")):
                    lbl.setText(_fmt(pnet))

        roof_keys = {k[:-3] for k in self._roof_vars if k.endswith("_ka")}
        for key in sorted(roof_keys):
            ka_v = self._roof_vars.get(f"{key}_ka")
            up_v = self._roof_vars.get(f"{key}_cpe_up")
            dn_v = self._roof_vars.get(f"{key}_cpe_dn")
            if not ka_v or not up_v or not dn_v:
                continue
            try:
                ka = float(ka_v.get())
                cpe_up = float(up_v.get()); cpe_dn = float(dn_v.get())
            except ValueError:
                continue
            for env, cpi, cpe in (("uplift", cpi_up, cpe_up),
                                  ("downward", cpi_dn, cpe_dn)):
                cfig_v = round(cpe * ka * kc_e - cpi * kc_i, 4)
                pnet = round(cfig_v * qu, 4)
                if (lbl := self._cfig_labels.get(f"roof_{key}_{env}")):
                    lbl.setText(_fmt(cfig_v))
                if (lbl := self._pnet_labels.get(f"roof_{key}_{env}")):
                    lbl.setText(_fmt(pnet))

        self.surface_changed.emit()

    def populate(self, surface_data: dict) -> None:
        """Fill table from get_surface_coefficients() output."""
        self._roof_edits = {}  # auto-generate wipes per-case edits
        walls = surface_data.get("walls", {})
        roof = surface_data.get("roof", {})
        self._roof_uniform = {
            "type": roof.get("type", "zones"),
            "left_uniform": roof.get("left_uniform"),
            "right_uniform": roof.get("right_uniform"),
        }
        if (v := self._wall_vars.get("windward_cpe")):
            v.set(str(walls.get("windward_cpe", 0.7)))
        if (v := self._wall_vars.get("leeward_cpe")):
            v.set(str(walls.get("leeward_cpe", -0.5)))

        for i, zone_data in enumerate(walls.get("side_zones", [])):
            _s, _e, cpe, start_m, end_m = zone_data
            if (v := self._wall_vars.get(f"side_{i}_cpe")):
                v.set(str(cpe))
            if (lbl := self._dist_labels.get(f"wall_side_{i}_dist")):
                lbl.setText(f"{start_m:.1f}-{end_m:.1f} m")

        if self._active_case:
            self._rebuild_roof_table_for(self._active_case)
        else:
            from portal_frame.gui_qt.dialogs.roof_builders import rebuild_roof_table
            rebuild_roof_table(self, "crosswind")

        self._recalc_pressures()

    def _get_var_float(self, var_dict, key, default=0.0):
        var = var_dict.get(key)
        if var is None:
            return default
        try:
            return float(var.get())
        except ValueError:
            return default

    def get_editor_state(self) -> dict:
        return {
            "wall_vars": {k: v.get() for k, v in self._wall_vars.items()},
            "roof_edits": {c: dict(e) for c, e in self._roof_edits.items()},
        }

    def set_editor_state(self, state: dict) -> None:
        for k, val in state.get("wall_vars", {}).items():
            if (v := self._wall_vars.get(k)):
                v.set(val)
        self._roof_edits = {c: dict(e) for c, e in state.get("roof_edits", {}).items()}
        if self._active_case:
            self._restore_roof_edits(self._active_case)
        self._recalc_pressures()

    def get_surface_data(self) -> dict:
        ww_cpe = (self._get_var_float(self._wall_vars, "windward_cpe")
                  * self._get_var_float(self._wall_vars, "windward_ka", 1.0))
        lw_cpe = (self._get_var_float(self._wall_vars, "leeward_cpe")
                  * self._get_var_float(self._wall_vars, "leeward_ka", 1.0))
        side_cpes = []
        for i in range(4):
            cpe = self._get_var_float(self._wall_vars, f"side_{i}_cpe")
            ka = self._get_var_float(self._wall_vars, f"side_{i}_ka", 1.0)
            side_cpes.append(cpe * ka)
        return {
            "windward_cpe": ww_cpe,
            "leeward_cpe": lw_cpe,
            "side_cpes": side_cpes,
            "roof_zones_up": [],
            "roof_zones_dn": [],
            "roof_uniform": self._roof_uniform,
        }
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_wind_surface_panel.py -v`
Expected: all 10 pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/dialogs/wind_surface_panel.py tests/test_gui_qt_wind_surface_panel.py
git commit -m "feat(qt-m4): WindSurfacePanel populate/get_surface_data/editor_state + recalc"
```

---

### Task 7: Add building length + roof type inputs to FrameTab

**Files:**
- Modify: `portal_frame/gui_qt/tabs/frame_tab.py`
- Modify: `tests/test_gui_qt_frame_tab.py`

**Goal:** Two new inputs that the wind tab depends on: `building_depth` (a `LabeledLineEdit`, kPa→m, default "30.0") and `roof_type` (a `LabeledCombo` with values `["gable", "mono"]`, default `"gable"`). `get_inputs()` returns them as `building_depth` and `roof_type`.

- [ ] **Step 1: Add failing tests**

Append to `tests/test_gui_qt_frame_tab.py`:

```python
@pytest.mark.usefixtures("qtbot")
def test_frame_tab_has_building_depth_and_roof_type(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    assert hasattr(tab, "building_depth")
    assert hasattr(tab, "roof_type")
    inputs = tab.get_inputs()
    assert "building_depth" in inputs
    assert "roof_type" in inputs
    assert inputs["roof_type"] in ("gable", "mono")


@pytest.mark.usefixtures("qtbot")
def test_frame_tab_roof_type_change_signal(qtbot):
    tab = FrameTab(sections=["S1"])
    qtbot.addWidget(tab)
    sink = []
    tab.geometry_changed.connect(lambda: sink.append(1))
    tab.roof_type.set("mono")
    assert sink
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_frame_tab.py -v`
Expected: 2 new failures.

- [ ] **Step 3: Add inputs + signal**

Edit `portal_frame/gui_qt/tabs/frame_tab.py`:

1. Add `geometry_changed = Signal()` next to the existing two signals.
2. After `self.bay_spacing = LabeledLineEdit("Bay spacing", default="6.0", unit="m")`, add:

```python
        self.building_depth = LabeledLineEdit(
            "Building depth", default="30.0", unit="m")
        self.roof_type = LabeledCombo(
            "Roof type", values=["gable", "mono"], default="gable")
```

3. In the row-loop that adds geometry widgets, extend the iterable to include the new two:

```python
        for row, w in enumerate([
            self.span, self.eave, self.pitch_l, self.pitch_r,
            self.bay_spacing, self.building_depth, self.roof_type,
        ]):
            geom_grid.addWidget(w, row, 0)
```

4. After the geometry block is added, wire change signals:

```python
        for w in (self.span, self.eave, self.pitch_l, self.pitch_r,
                  self.bay_spacing, self.building_depth):
            w.value_changed.connect(lambda *_: self.geometry_changed.emit())
        self.roof_type.value_changed.connect(lambda *_: self.geometry_changed.emit())
```

5. In `get_inputs()`, add the two new keys before the `dead_load_*` keys:

```python
            "building_depth": self.building_depth.get(),
            "roof_type": self.roof_type.get(),
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_frame_tab.py -v`
Expected: all green (existing 6 + new 2).

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/frame_tab.py tests/test_gui_qt_frame_tab.py
git commit -m "feat(qt-m4): FrameTab adds building_depth + roof_type inputs + geometry_changed"
```

---

### Task 8: Build `WindTab` — parameters form + panel + auto-generate

**Files:**
- Create: `portal_frame/gui_qt/tabs/wind_tab.py`
- Create: `tests/test_gui_qt_wind_tab.py`

**Goal:** A `QWidget` exposing:

- Numeric inputs: `qu`, `qs`, `kc_e`, `kc_i`, `cpi_uplift`, `cpi_downward`, `windward_cpe` (each a `LabeledLineEdit`).
- An "AUTO GENERATE 8 CASES" button.
- A child `WindSurfacePanel` exposed as `self.panel`.
- A `set_geometry_provider(fn)` and `set_roof_type_provider(fn)` so the host app injects current geometry without coupling.
- Signals: `cases_changed()` (fires every time the case list logically changes — Auto Generate, edits, case selection), `case_selected(object)` (re-emitted from panel).
- Methods: `get_params() -> dict`, `auto_generate()`, `get_wind_cases() -> list[WindCase]`.

`auto_generate()` calls `get_surface_coefficients(...)` with current geometry, calls `panel.populate(...)`, emits `cases_changed`. `get_wind_cases()` calls the pure `synthesise_wind_cases` with the panel's `get_surface_data()` + edits + active case.

- [ ] **Step 1: Add failing tests**

Create `tests/test_gui_qt_wind_tab.py`:

```python
"""Tests for WindTab (Qt)."""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.tabs.wind_tab import WindTab


def _provider():
    """Stub geometry provider — returns 20×30m gable frame, eave 6 m, 10° pitch."""
    return {
        "span": 20.0, "eave_height": 6.0,
        "roof_pitch": 10.0, "roof_pitch_2": 10.0,
        "building_depth": 30.0, "roof_type": "gable",
    }


@pytest.mark.usefixtures("qtbot")
def test_wind_tab_constructs_with_defaults(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    p = t.get_params()
    assert p["qu"] == pytest.approx(1.2)
    assert p["qs"] == pytest.approx(0.9)
    assert p["kc_e"] == pytest.approx(0.8)
    assert p["kc_i"] == pytest.approx(1.0)
    assert p["cpi_uplift"] == pytest.approx(0.2)
    assert p["cpi_downward"] == pytest.approx(-0.3)


@pytest.mark.usefixtures("qtbot")
def test_auto_generate_populates_panel(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    t.auto_generate()
    assert t.panel._wall_vars["windward_cpe"].get() == "0.7"


@pytest.mark.usefixtures("qtbot")
def test_get_wind_cases_returns_eight_after_auto(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    t.auto_generate()
    cases = t.get_wind_cases()
    assert len(cases) == 8
    assert [c.name for c in cases] == [f"W{i}" for i in range(1, 9)]


@pytest.mark.usefixtures("qtbot")
def test_cases_changed_fires_on_auto_generate(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    sink = []
    t.cases_changed.connect(lambda: sink.append(1))
    t.auto_generate()
    assert sink


@pytest.mark.usefixtures("qtbot")
def test_case_selection_signal_re_emitted(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    t.auto_generate()
    sink = []
    t.case_selected.connect(lambda name: sink.append(name))
    t.panel._select_case("W2")
    assert sink == ["W2"]
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_wind_tab.py -v`
Expected: `ImportError`.

- [ ] **Step 3: Implement WindTab**

Create `portal_frame/gui_qt/tabs/wind_tab.py`:

```python
"""Wind tab — params form + AUTO GENERATE button + WindSurfacePanel."""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from portal_frame.gui_qt.dialogs.wind_surface_panel import WindSurfacePanel
from portal_frame.gui_qt.theme import COLORS, FONT_HEADER
from portal_frame.gui_qt.widgets import LabeledLineEdit
from portal_frame.standards.wind_nzs1170_2 import get_surface_coefficients
from portal_frame.standards.wind_synthesis import synthesise_wind_cases
from portal_frame.models.geometry import PortalFrameGeometry


class WindTab(QWidget):
    """Wind parameters form + surface coefficient panel."""

    cases_changed = Signal()
    case_selected = Signal(object)  # str or None

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._geom_provider: Callable[[], dict] | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QLabel("WIND PARAMETERS  (NZS 1170.2:2021)")
        header.setFont(FONT_HEADER)
        layout.addWidget(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        self.qu = LabeledLineEdit("qu (ULS pressure)", default="1.2", unit="kPa")
        self.qs = LabeledLineEdit("qs (SLS pressure)", default="0.9", unit="kPa")
        self.kc_e = LabeledLineEdit("Kc,e (external)", default="0.8")
        self.kc_i = LabeledLineEdit("Kc,i (internal)", default="1.0")
        self.cpi_uplift = LabeledLineEdit("Cp,i (max uplift)", default="0.2")
        self.cpi_downward = LabeledLineEdit("Cp,i (max downward)", default="-0.3")
        self.windward_cpe = LabeledLineEdit("Windward Cp,e", default="0.7")

        for row, w in enumerate([
            self.qu, self.qs, self.kc_e, self.kc_i,
            self.cpi_uplift, self.cpi_downward, self.windward_cpe,
        ]):
            grid.addWidget(w, row, 0)
            w.value_changed.connect(lambda *_: self._on_params_changed())
        layout.addLayout(grid)

        self.auto_button = QPushButton("  AUTO GENERATE 8 CASES  ")
        self.auto_button.setStyleSheet(
            f"QPushButton {{ background: {COLORS['analyse_btn']};"
            f" color: {COLORS['fg_bright']}; font-weight: bold; padding: 6px 12px; }}"
            f"QPushButton:hover {{ background: {COLORS['analyse_btn_hover']}; }}"
        )
        self.auto_button.clicked.connect(self.auto_generate)
        layout.addWidget(self.auto_button)

        panel_header = QLabel("WIND COEFFICIENTS  (Cp,e per surface)")
        panel_header.setFont(FONT_HEADER)
        layout.addWidget(panel_header)

        self.panel = WindSurfacePanel(
            get_geometry_fn=self._panel_geometry,
            get_wind_params_fn=self.get_params,
        )
        self.panel.surface_changed.connect(self.cases_changed.emit)
        self.panel.case_selected.connect(self.case_selected.emit)
        layout.addWidget(self.panel, stretch=1)

        # Walls/Roof content lives in builder modules — wire here.
        from portal_frame.gui_qt.dialogs.wall_builders import build_walls_page
        from portal_frame.gui_qt.dialogs.roof_builders import build_roof_page
        build_walls_page(self.panel, self.panel._sub_tabs["Walls"])
        build_roof_page(self.panel, self.panel._sub_tabs["Roof"])

    # ---- Public API ----------------------------------------------------

    def set_geometry_provider(self, fn: Callable[[], dict]) -> None:
        self._geom_provider = fn

    def get_params(self) -> dict:
        return {
            "qu": self.qu.get(),
            "qs": self.qs.get(),
            "kc_e": self.kc_e.get(),
            "kc_i": self.kc_i.get(),
            "cpi_uplift": self.cpi_uplift.get(),
            "cpi_downward": self.cpi_downward.get(),
        }

    def auto_generate(self) -> None:
        if self._geom_provider is None:
            return
        g = self._geom_provider()
        try:
            sd_raw = get_surface_coefficients(
                span=g["span"], eave_height=g["eave_height"],
                roof_pitch=g["roof_pitch"],
                building_depth=g.get("building_depth", g["span"]),
                windward_wall_cpe=self.windward_cpe.get(),
                roof_type=g.get("roof_type", "gable"),
                roof_pitch_2=g.get("roof_pitch_2"),
            )
        except Exception:
            return
        sd_raw["building_depth"] = g.get("building_depth", 0.0)
        self.panel.populate(sd_raw)
        self.cases_changed.emit()

    def get_wind_cases(self) -> list:
        if self._geom_provider is None:
            return []
        g = self._geom_provider()
        geom = PortalFrameGeometry(
            span=g["span"], eave_height=g["eave_height"],
            roof_pitch=g["roof_pitch"],
            roof_pitch_2=g.get("roof_pitch_2"),
            bay_spacing=6.0,
            roof_type=g.get("roof_type", "gable"),
        )
        sd = self.panel.get_surface_data()
        roof_edits = {c: dict(e) for c, e in self.panel._roof_edits.items()}
        if self.panel._active_case is not None:
            live = {k: v.get() for k, v in self.panel._roof_vars.items()}
            roof_edits.setdefault(self.panel._active_case, {}).update(live)
        return synthesise_wind_cases(
            geometry=geom, params=self.get_params(),
            surface_data=sd, roof_edits=roof_edits,
            active_case=self.panel._active_case,
            building_length=g.get("building_depth", g["span"]),
            roof_type=g.get("roof_type", "gable"),
            canopy_left=None, canopy_right=None,
            canopy_cpn_table={},
        )

    # ---- Internal ------------------------------------------------------

    def _panel_geometry(self) -> dict:
        """Translate the host geometry dict into the {h, span, length} the
        WindSurfacePanel's roof_builders need for zone labels."""
        if self._geom_provider is None:
            return {"h": 0.0, "span": 0.0, "length": 0.0}
        g = self._geom_provider()
        # Approximate h = mean roof height = eave + 0.5 * span * tan(avg pitch)
        import math
        pitch_l = g["roof_pitch"]
        pitch_r = g.get("roof_pitch_2", pitch_l)
        # apex offset to ridge: same formula as PortalFrameGeometry.ridge_height
        tan_l, tan_r = math.tan(math.radians(pitch_l)), math.tan(math.radians(pitch_r))
        if g.get("roof_type") == "mono":
            ridge = g["eave_height"] + g["span"] * tan_l
        else:
            apex_x = (g["span"] * tan_r / (tan_l + tan_r)
                      if (tan_l + tan_r) > 0 else g["span"] * 0.5)
            ridge = g["eave_height"] + apex_x * tan_l
        h = 0.5 * (g["eave_height"] + ridge)
        return {"h": h, "span": g["span"],
                "length": g.get("building_depth", g["span"])}

    def _on_params_changed(self) -> None:
        # qu/Kc/Cp,i edits trigger a recalc of pnet labels.
        self.panel._schedule_recalc()
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_wind_tab.py -v`
Expected: all 5 pass.

- [ ] **Step 5: Commit**

```bash
git add portal_frame/gui_qt/tabs/wind_tab.py tests/test_gui_qt_wind_tab.py
git commit -m "feat(qt-m4): WindTab — params form, auto-generate, synthesise_wind_cases bridge"
```

---

### Task 9: Wire WindTab into the app + pass wind cases into analysis

**Files:**
- Modify: `portal_frame/gui_qt/analysis_runner.py`
- Modify: `portal_frame/gui_qt/app.py`
- Modify: `tests/test_gui_qt_analysis_runner.py`

**Goal:** Replace the empty Wind tab placeholder with the new `WindTab`. Provide the geometry provider via `FrameTab.get_inputs`. Extend `build_request` with `wind_cases=None`. On Analyse, the app fetches `WindTab.get_wind_cases()` and threads them through.

- [ ] **Step 1: Add failing test**

Append to `tests/test_gui_qt_analysis_runner.py`:

```python
def test_build_request_accepts_wind_cases(qtbot, default_sections):
    from portal_frame.models.loads import WindCase
    from portal_frame.gui_qt.analysis_runner import build_request

    wc = WindCase(name="W1", description="test", direction="crosswind_LR",
                  envelope="max_uplift", is_crosswind=False,
                  left_wall=0.3, right_wall=-0.2,
                  left_rafter=-0.4, right_rafter=-0.4)
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=next(iter(default_sections)),
        rafter_section_name=next(iter(default_sections)),
        sections=default_sections,
        wind_cases=[wc],
    )
    assert req.load_input.wind_cases == [wc]
```

(If the test file lacks a `default_sections` fixture, add one near the top:

```python
@pytest.fixture
def default_sections():
    from portal_frame.io.section_library import load_all_sections
    return load_all_sections()
```

— but check the existing file first; reuse what's there.)

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py::test_build_request_accepts_wind_cases -v`
Expected: `TypeError: build_request() got an unexpected keyword argument 'wind_cases'`.

- [ ] **Step 3: Extend `build_request`**

Edit `portal_frame/gui_qt/analysis_runner.py`. Add `wind_cases=None` to the kwargs and thread into `LoadInput`:

```python
def build_request(
    *,
    span: float,
    eave_height: float,
    roof_pitch: float,
    bay_spacing: float,
    column_section_name: str,
    rafter_section_name: str,
    sections: dict[str, CFS_Section],
    roof_pitch_2: float | None = None,
    supports: SupportCondition | None = None,
    load_input: LoadInput | None = None,
    dead_load_roof: float = 0.0,
    dead_load_wall: float = 0.0,
    live_load_roof: float = 0.25,
    wind_cases: list | None = None,
) -> AnalysisRequest:
    ...
    if load_input is None:
        load_input = LoadInput(
            dead_load_roof=dead_load_roof,
            dead_load_wall=dead_load_wall,
            live_load_roof=live_load_roof,
            wind_cases=list(wind_cases) if wind_cases else [],
        )
    ...
```

- [ ] **Step 4: Wire WindTab into the app**

Edit `portal_frame/gui_qt/app.py`:

1. Replace the import block at the top to also import `WindTab`:

```python
from portal_frame.gui_qt.tabs.frame_tab import FrameTab
from portal_frame.gui_qt.tabs.wind_tab import WindTab
```

2. In `_build_central`, replace the placeholder-tabs loop with explicit construction so we can inject the Wind tab:

```python
        self.frame_tab = FrameTab(sections=sorted(self._sections.keys()))
        self.wind_tab = WindTab()
        self.wind_tab.set_geometry_provider(self._geometry_for_wind)

        self.tabs.addTab(self.frame_tab, TAB_NAMES[0])
        self.tabs.addTab(self.wind_tab,  TAB_NAMES[1])
        for name in TAB_NAMES[2:]:
            self.tabs.addTab(QWidget(), name)
```

3. Add a helper just below `_wire_signals`:

```python
    def _geometry_for_wind(self) -> dict:
        i = self.frame_tab.get_inputs()
        return {
            "span": i["span"], "eave_height": i["eave_height"],
            "roof_pitch": i["roof_pitch"], "roof_pitch_2": i["roof_pitch_2"],
            "building_depth": i.get("building_depth", i["span"]),
            "roof_type": i.get("roof_type", "gable"),
        }
```

4. In `_on_analyse`, thread the wind cases into `build_request`:

```python
            wind_cases = self.wind_tab.get_wind_cases()
            req = build_request(
                span=inputs["span"],
                eave_height=inputs["eave_height"],
                roof_pitch=inputs["roof_pitch"],
                roof_pitch_2=inputs["roof_pitch_2"],
                bay_spacing=inputs["bay_spacing"],
                column_section_name=inputs["column_section"],
                rafter_section_name=inputs["rafter_section"],
                sections=self._sections,
                dead_load_roof=inputs["dead_load_roof"],
                dead_load_wall=inputs["dead_load_wall"],
                live_load_roof=inputs["live_load_roof"],
                wind_cases=wind_cases,
            )
```

(Apply the same `wind_cases` argument inside `_on_render` if it also calls `build_request` — leave `wind_cases=None` there since render-only path doesn't need them.)

- [ ] **Step 5: Run tests**

Run: `python -m pytest tests/test_gui_qt_analysis_runner.py tests/test_gui_qt_wind_tab.py -v`
Expected: all green.

- [ ] **Step 6: Run the full suite**

Run: `python -m pytest tests/ -q`
Expected: ≥ 418 passing (M3 baseline + new tests).

- [ ] **Step 7: Commit**

```bash
git add portal_frame/gui_qt/analysis_runner.py portal_frame/gui_qt/app.py tests/test_gui_qt_analysis_runner.py
git commit -m "feat(qt-m4): wire WindTab into app + thread wind_cases through analysis_runner"
```

---

### Task 10: Canopy sub-tab — ratio display + Cp,n table + auto-generate

**Files:**
- Modify: `portal_frame/gui_qt/tabs/wind_tab.py`
- Modify: `tests/test_gui_qt_wind_tab.py`

**Goal:** A "Canopy" sub-tab inside the panel, hidden by default, shown when either canopy side is enabled. For each enabled side, render: hc / wc / h (avg) / hc/h / hc/wc readouts + a 3-row table (`W1,W3 uplift`, `W2,W4 down`, `W5-W8 parallel`) of `Ka` / `Cp,n` / `pnet` cells. `auto_generate_canopy_coeffs()` populates Cp,n values from `attached_canopy_cpn`. Editing Cp,n recomputes pnet live.

Because the Qt FrameTab doesn't own canopy enable/disable yet, this task adds a minimal `enable_canopy(side, cfg)` API on `WindTab` so the host can drive it. The app calls `enable_canopy("left", cfg)` whenever the user toggles canopies (a control we add in a later milestone). For M4 the canopy sub-tab is testable in isolation.

- [ ] **Step 1: Add failing tests**

Append to `tests/test_gui_qt_wind_tab.py`:

```python
from portal_frame.models.geometry import CanopyConfig


@pytest.mark.usefixtures("qtbot")
def test_canopy_subtab_hidden_by_default(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    # Tab is created but hidden until enabled.
    assert "Canopy" in t.panel._sub_tabs
    assert not t.panel._sub_tab_btns["Canopy"].isVisibleTo(t.panel)


@pytest.mark.usefixtures("qtbot")
def test_enable_canopy_shows_subtab(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.5,
                       pitch_deg=5.0)
    t.enable_canopy("left", cfg)
    assert t.panel._sub_tab_btns["Canopy"].isVisibleTo(t.panel)


@pytest.mark.usefixtures("qtbot")
def test_canopy_auto_generate_populates_cpn_rows(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.5,
                       pitch_deg=5.0)
    t.enable_canopy("left", cfg)
    rows = t._canopy_cpn_vars["left"]
    # All six text vars exist
    for k in ("normal_up_ka", "normal_up_cpn",
              "normal_dn_ka", "normal_dn_cpn",
              "parallel_ka", "parallel_cpn"):
        assert k in rows


@pytest.mark.usefixtures("qtbot")
def test_wind_cases_carry_canopy_loads(qtbot):
    t = WindTab()
    qtbot.addWidget(t)
    t.set_geometry_provider(_provider)
    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.5,
                       pitch_deg=5.0)
    t.enable_canopy("left", cfg)
    t.auto_generate()
    cases = t.get_wind_cases()
    # At least one case has a canopy_loads entry
    assert any(getattr(c, "canopy_loads", None) for c in cases)
```

- [ ] **Step 2: Run to verify failure**

Run: `python -m pytest tests/test_gui_qt_wind_tab.py -v`
Expected: 4 new failures (missing `_canopy_cpn_vars`, `enable_canopy`, hidden subtab assertions).

- [ ] **Step 3: Add canopy sub-tab support to WindTab**

Edit `portal_frame/gui_qt/tabs/wind_tab.py`. Add a canopy sub-tab in `__init__` after Walls/Roof builders are wired:

```python
        # Canopy sub-tab — hidden by default.
        self._canopy_cpn_vars: dict[str, dict] = {}
        self._canopy_configs: dict[str, object] = {}
        self._canopy_page = self.panel.add_sub_tab("Canopy")
        self._canopy_layout = QVBoxLayout()
        self._canopy_page.layout().addLayout(self._canopy_layout)
        self.panel.set_sub_tab_visible("Canopy", False)
```

Add new public methods on `WindTab`:

```python
    def enable_canopy(self, side: str, cfg) -> None:
        """Register a canopy side; builds its row group if not already shown."""
        from portal_frame.gui_qt.dialogs.helpers import TextVar, styled_line_edit
        from PySide6.QtWidgets import QHBoxLayout, QLabel, QGridLayout
        if side in self._canopy_cpn_vars:
            self._canopy_configs[side] = cfg
            self._refresh_canopy_ratios()
            self._auto_generate_canopy_coeffs(force=True)
            self.panel.set_sub_tab_visible("Canopy", True)
            return
        self._canopy_configs[side] = cfg

        title = QLabel(f"EXTERNAL — {side.title()} Canopy (NZS §B.4 Table B.9)")
        title.setStyleSheet(f"color: {COLORS['fg_dim']}; font-weight: bold;")
        self._canopy_layout.addWidget(title)

        ratios = QHBoxLayout()
        hc_lbl, wc_lbl, h_lbl = QLabel("--"), QLabel("--"), QLabel("--")
        hch_lbl, hcwc_lbl = QLabel("--"), QLabel("--")
        for lab, val in (("hc:", hc_lbl), ("wc:", wc_lbl), ("h (avg):", h_lbl),
                        ("hc/h:", hch_lbl), ("hc/wc:", hcwc_lbl)):
            l = QLabel(lab); l.setStyleSheet(f"color: {COLORS['fg_dim']};")
            ratios.addWidget(l); ratios.addWidget(val); ratios.addSpacing(8)
        ratios.addStretch(1)
        self._canopy_layout.addLayout(ratios)

        grid = QGridLayout()
        for col, hdr in enumerate(("Surface", "Ka", "Cp,n", "pnet (kPa)")):
            l = QLabel(hdr); l.setStyleSheet(f"color: {COLORS['fg_dim']}; font-weight: bold;")
            grid.addWidget(l, 0, col)

        side_vars: dict = {}
        self._canopy_cpn_vars[side] = side_vars
        rows = [("normal_up", "W1,W3 uplift"),
                ("normal_dn", "W2,W4 down"),
                ("parallel",  "W5-W8 parallel")]
        for r, (key, label) in enumerate(rows, start=1):
            grid.addWidget(QLabel(label), r, 0)
            ka_v = TextVar("1.0"); cpn_v = TextVar("0.0")
            side_vars[f"{key}_ka"] = ka_v
            side_vars[f"{key}_cpn"] = cpn_v
            grid.addWidget(styled_line_edit(self, ka_v, width=50), r, 1)
            grid.addWidget(styled_line_edit(self, cpn_v, width=60), r, 2)
            pnet_lbl = QLabel("--")
            pnet_lbl.setStyleSheet(f"color: {COLORS['success']};")
            grid.addWidget(pnet_lbl, r, 3)
            side_vars[f"{key}_pnet_lbl"] = pnet_lbl
            ka_v.changed.connect(lambda *_: self._recalc_canopy())
            cpn_v.changed.connect(lambda *_: self._recalc_canopy())
        self._canopy_layout.addLayout(grid)
        side_vars["_ratio_labels"] = {
            "hc": hc_lbl, "wc": wc_lbl, "h": h_lbl,
            "hch": hch_lbl, "hcwc": hcwc_lbl,
        }

        self._refresh_canopy_ratios()
        self._auto_generate_canopy_coeffs(force=True)
        self.panel.set_sub_tab_visible("Canopy", True)

    def disable_canopy(self, side: str) -> None:
        self._canopy_configs.pop(side, None)
        if not self._canopy_configs:
            self.panel.set_sub_tab_visible("Canopy", False)
        self.cases_changed.emit()

    def _refresh_canopy_ratios(self) -> None:
        if self._geom_provider is None:
            return
        g = self._geom_provider()
        h = self._panel_geometry()["h"]
        for side, cfg in self._canopy_configs.items():
            row = self._canopy_cpn_vars.get(side, {})
            labs = row.get("_ratio_labels", {})
            hc = float(getattr(cfg, "attach_height", 0.0))
            wc = float(getattr(cfg, "projection", 0.0))
            labs.get("hc",  QLabel()).setText(f"{hc:.2f} m")
            labs.get("wc",  QLabel()).setText(f"{wc:.2f} m")
            labs.get("h",   QLabel()).setText(f"{h:.2f} m")
            labs.get("hch", QLabel()).setText(f"{hc/h:.3f}" if h > 0 else "--")
            labs.get("hcwc",QLabel()).setText(f"{hc/wc:.3f}" if wc > 0 else "--")

    def _auto_generate_canopy_coeffs(self, force: bool = False) -> None:
        from portal_frame.standards.wind_canopy import attached_canopy_cpn
        h = self._panel_geometry()["h"]
        for side, cfg in self._canopy_configs.items():
            if not getattr(cfg, "enabled", False):
                continue
            side_vars = self._canopy_cpn_vars.get(side, {})
            if not side_vars:
                continue
            try:
                cpn_pos, cpn_neg, _ = attached_canopy_cpn(
                    hc=cfg.attach_height, h=h, wc=cfg.projection,
                    canopy_pitch_deg=cfg.pitch_deg, case_type="normal")
                par_pos, _, _ = attached_canopy_cpn(
                    hc=cfg.attach_height, h=h, wc=cfg.projection,
                    canopy_pitch_deg=cfg.pitch_deg, case_type="parallel")
            except Exception:
                continue
            if force or side_vars["normal_up_cpn"].get() in ("0.0", "0"):
                side_vars["normal_up_cpn"].set(f"{cpn_neg:.3f}")
                side_vars["normal_dn_cpn"].set(f"{cpn_pos:.3f}")
                side_vars["parallel_cpn"].set(f"{par_pos:.3f}")
        self._recalc_canopy()

    def _recalc_canopy(self) -> None:
        qu = self.qu.get()
        for side_vars in self._canopy_cpn_vars.values():
            for key in ("normal_up", "normal_dn", "parallel"):
                try:
                    pnet = (float(side_vars[f"{key}_ka"].get())
                            * float(side_vars[f"{key}_cpn"].get())
                            * qu)
                    side_vars[f"{key}_pnet_lbl"].setText(f"{pnet:+.2f}")
                except (ValueError, KeyError):
                    side_vars.get(f"{key}_pnet_lbl", QLabel()).setText("--")
        self.cases_changed.emit()
```

Also update `get_wind_cases()` to feed canopy state into the pure function:

```python
    def get_wind_cases(self) -> list:
        if self._geom_provider is None:
            return []
        g = self._geom_provider()
        geom = PortalFrameGeometry(
            span=g["span"], eave_height=g["eave_height"],
            roof_pitch=g["roof_pitch"],
            roof_pitch_2=g.get("roof_pitch_2"),
            bay_spacing=6.0,
            roof_type=g.get("roof_type", "gable"),
        )
        sd = self.panel.get_surface_data()
        roof_edits = {c: dict(e) for c, e in self.panel._roof_edits.items()}
        if self.panel._active_case is not None:
            live = {k: v.get() for k, v in self.panel._roof_vars.items()}
            roof_edits.setdefault(self.panel._active_case, {}).update(live)
        canopy_cpn = {}
        for side, vars_ in self._canopy_cpn_vars.items():
            try:
                canopy_cpn[side] = {
                    "normal_up": float(vars_["normal_up_ka"].get()) * float(vars_["normal_up_cpn"].get()),
                    "normal_dn": float(vars_["normal_dn_ka"].get()) * float(vars_["normal_dn_cpn"].get()),
                    "parallel":  float(vars_["parallel_ka"].get())  * float(vars_["parallel_cpn"].get()),
                }
            except (ValueError, KeyError):
                pass
        return synthesise_wind_cases(
            geometry=geom, params=self.get_params(),
            surface_data=sd, roof_edits=roof_edits,
            active_case=self.panel._active_case,
            building_length=g.get("building_depth", g["span"]),
            roof_type=g.get("roof_type", "gable"),
            canopy_left=self._canopy_configs.get("left"),
            canopy_right=self._canopy_configs.get("right"),
            canopy_cpn_table=canopy_cpn,
        )
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_gui_qt_wind_tab.py -v`
Expected: all green (5 existing + 4 new).

- [ ] **Step 5: Run the full suite**

Run: `python -m pytest tests/ -q`
Expected: ≥ previous count.

- [ ] **Step 6: Commit**

```bash
git add portal_frame/gui_qt/tabs/wind_tab.py tests/test_gui_qt_wind_tab.py
git commit -m "feat(qt-m4): canopy sub-tab — Cp,n table + auto-generate + wind-case threading"
```

---

### Task 11: Visual gate + tag M4

**Files:**
- Touch only: docs + tag.

**Goal:** Launch the GUI, verify visually that:

1. The Wind tab now shows the parameters form, Auto Generate button, and the surface panel.
2. Clicking Auto Generate populates the table; clicking W1–W8 highlights and rebuilds the Roof table.
3. Editing a Ka or Cp,e updates Cfig/pnet live.
4. Clicking Analyse on the Frame tab succeeds with wind cases included; the canvas ULS overlay reflects 1.2G + Wu / 0.9G + Wu combos.

- [ ] **Step 1: Launch and verify**

Run: `python -m portal_frame.run_gui_qt`

Check each acceptance point above. Capture screenshots if useful, but no commit-tracked artefacts required.

- [ ] **Step 2: Run full suite one last time**

Run: `python -m pytest tests/ -q`
Expected: all green.

- [ ] **Step 3: Update memory file**

Edit `C:\Users\CadWork4\.claude\projects\c--Users-CadWork4-Desktop-AI-PortalFrame-Design\memory\project_qt_migration_status.md`:

- Add `qt-m4-complete` to the milestones list.
- Replace the "Next: M4" section with "Next: M5 — Earthquake + Crane tabs".
- Add `2026-05-18-qt-m4-wind-tab.md` to the "Plans" link line.

- [ ] **Step 4: Commit + tag**

```bash
git add C:/Users/CadWork4/.claude/projects/c--Users-CadWork4-Desktop-AI-PortalFrame-Design/memory/project_qt_migration_status.md
git commit -m "docs(qt-m4): update migration status memory for M4 completion"
git tag qt-m4-complete
git tag -l "qt-*"
```

Expected output of `git tag -l "qt-*"`: m0, m1, m2, m3, m4 all listed.

---

## Self-Review Checklist

- [x] Pure synthesis function exists and has Tk-parity test (Task 1).
- [x] `TextVar` + `styled_line_edit` shared infra (Task 2).
- [x] `WindSurfacePanel` constructed before Walls/Roof builders (Task 3) — verified by import order in Task 8 wiring.
- [x] Walls and Roof builders register the SAME var-key conventions the pure synthesis function consumes (`windward_cpe`, `side_{i}_cpe`, `roof_{left|right}_{i}_*`, `roof_trans_{i}_*`). Verified against the pure function source.
- [x] FrameTab grows `building_depth` and `roof_type`; the WindTab consumes them via the geometry provider.
- [x] WindTab.get_wind_cases threads through every input the pure function needs (geometry, params, surface_data, roof_edits, active_case, building_length, roof_type, canopy configs, canopy_cpn_table).
- [x] Analysis runner threads `wind_cases` into `LoadInput`.
- [x] Canopy sub-tab carries its own state and feeds back into `get_wind_cases`.
- [x] Visual gate + tag in Task 11.
- [x] All steps have concrete code or commands — no placeholders.

---

**Plan complete and saved to `docs/superpowers/plans/2026-05-18-qt-m4-wind-tab.md`. Two execution options:**

**1. Subagent-Driven (recommended)** — I dispatch a fresh subagent per task, review between tasks, fast iteration.

**2. Inline Execution** — Execute tasks in this session using executing-plans, batch execution with checkpoints.

Which approach?
