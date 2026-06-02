"""Config persistence for the Qt app.

Same JSON schema as gui/persistence.py so saves round-trip between
the two GUIs during the M6-M8 transition.

Storage:
- Recent files: ~/.portal_frame/recent_qt.json  (cap 10)
- Last session: ~/.portal_frame/last_session_qt.json

Override root dir via PORTAL_FRAME_DIR env var (used by tests).
"""
from __future__ import annotations

import json
import os

from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment

RECENT_QT_FILENAME = "recent_qt.json"
LAST_SESSION_QT_FILENAME = "last_session_qt.json"
_RECENT_CAP = 10


def _app_dir() -> str:
    override = os.environ.get("PORTAL_FRAME_DIR")
    if override:
        return override
    return os.path.join(os.path.expanduser("~"), ".portal_frame")


def _recent_path() -> str:
    return os.path.join(_app_dir(), RECENT_QT_FILENAME)


def _last_session_path() -> str:
    return os.path.join(_app_dir(), LAST_SESSION_QT_FILENAME)


# ── Recent files ────────────────────────────────────────────────────

def load_recent_qt() -> list[str]:
    try:
        with open(_recent_path(), "r") as f:
            data = json.load(f)
        if not isinstance(data, list):
            return []
        return [p for p in data if os.path.exists(p)]
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_recent_qt(paths: list[str]) -> None:
    try:
        os.makedirs(_app_dir(), exist_ok=True)
        with open(_recent_path(), "w") as f:
            json.dump(paths, f, indent=2)
    except OSError:
        pass


def add_recent_qt(path: str) -> None:
    path = os.path.abspath(path)
    recent = load_recent_qt()
    recent = [p for p in recent if p != path]
    recent.insert(0, path)
    save_recent_qt(recent[:_RECENT_CAP])


# ── Stiffener layout helpers ─────────────────────────────────────────

def _layout_to_dict(layout) -> dict | None:
    if layout is None:
        return None
    return {
        "base_section": layout.base_section,
        "segments": [
            {"length_m": s.length_m, "section_name": s.section_name}
            for s in layout.segments
        ],
    }


def _layout_from_dict(d: dict | None) -> StiffenerLayout | None:
    if d is None:
        return None
    return StiffenerLayout(
        base_section=d["base_section"],
        segments=[
            StiffenerSegment(s["length_m"], s["section_name"])
            for s in d.get("segments", [])
        ],
    )


def _canopy_to_dict(cfg) -> dict | None:
    """Serialise a CanopyConfig. Keys match the Tk schema (gui/persistence.py)."""
    if cfg is None:
        return None
    return {
        "enabled": bool(cfg.enabled),
        "attach_height": float(cfg.attach_height),
        "projection": float(cfg.projection),
        "pitch_deg": float(cfg.pitch_deg),
        "section_name": cfg.section_name,
        "le_factor": float(cfg.le_factor),
    }


def _canopy_from_dict(d: dict | None):
    if d is None:
        return None
    from portal_frame.models.geometry import CanopyConfig
    return CanopyConfig(
        enabled=bool(d.get("enabled", False)),
        attach_height=float(d.get("attach_height", 0.0)),
        projection=float(d.get("projection", 2.4)),
        pitch_deg=float(d.get("pitch_deg", 5.0)),
        section_name=d.get("section_name", ""),
        le_factor=float(d.get("le_factor", 1.0)),
    )


# ── Config collect / apply ───────────────────────────────────────────

def collect_config_qt(app) -> dict:
    """Serialise Qt GUI state to a config dict (Tk-compatible schema)."""
    ft = app.frame_tab
    inputs = {**ft.get_inputs(),
              **(app.gravity_tab.get_inputs() if hasattr(app, "gravity_tab") else {})}
    cfg: dict = {
        "version": 1,
        "geometry": {
            "span":           inputs["span"],
            "eave_height":    inputs["eave_height"],
            "roof_pitch":     inputs["roof_pitch"],
            "roof_pitch_2":   inputs["roof_pitch_2"] or inputs["roof_pitch"],
            "bay_spacing":    inputs["bay_spacing"],
            "building_depth": inputs["building_depth"],
            "roof_type":      inputs["roof_type"],
            "column_stiffeners": _layout_to_dict(
                getattr(app, "_column_stiffener_layout", None)),
            "rafter_stiffeners": _layout_to_dict(
                getattr(app, "_rafter_stiffener_layout", None)),
            "stiffeners_enabled": getattr(app, "_stiffeners_enabled", False),
            "canopy_left": _canopy_to_dict(inputs.get("canopy_left")),
            "canopy_right": _canopy_to_dict(inputs.get("canopy_right")),
        },
        "sections": {
            "column": inputs["column_section"],
            "rafter": inputs["rafter_section"],
        },
        "supports": {
            "left_base":       inputs["left_base"],
            "right_base":      inputs["right_base"],
            "fixity_percent":  inputs["fixity_percent"],
            "sls_partial_only": inputs["sls_partial_only"],
        },
        "loads": {
            "dead_load_roof": inputs["dead_load_roof"],
            "dead_load_wall": inputs["dead_load_wall"],
            "live_load_roof": inputs["live_load_roof"],
        },
    }
    cfg["canopy_tip_ratio_wind"] = inputs.get("canopy_tip_ratio_wind", 120)
    cfg["canopy_tip_ratio_eq"] = inputs.get("canopy_tip_ratio_eq", 240)
    # Gravity / Wind / EQ / Crane tab state.
    if hasattr(app, "gravity_tab") and hasattr(app.gravity_tab, "get_state"):
        cfg["gravity"] = app.gravity_tab.get_state()
    if hasattr(app, "deflection_tab") and hasattr(app.deflection_tab, "get_state"):
        cfg["deflection_limits"] = app.deflection_tab.get_state()
    if hasattr(app, "wind_tab") and hasattr(app.wind_tab, "get_state"):
        cfg["wind"] = app.wind_tab.get_state()
    if hasattr(app, "eq_tab") and hasattr(app.eq_tab, "get_state"):
        cfg["earthquake"] = app.eq_tab.get_state()
    if hasattr(app, "crane_tab") and hasattr(app.crane_tab, "get_state"):
        cfg["crane"] = app.crane_tab.get_state()
    return cfg


def _apply_radio(ft, value: str, side: str) -> None:
    radios = {
        ("left",  "pinned"):  ft.left_base_pinned,
        ("left",  "fixed"):   ft.left_base_fixed,
        ("left",  "partial"): ft.left_base_partial,
        ("right", "pinned"):  ft.right_base_pinned,
        ("right", "fixed"):   ft.right_base_fixed,
        ("right", "partial"): ft.right_base_partial,
    }
    radio = radios.get((side, value))
    if radio is not None:
        radio.setChecked(True)


def _apply_config_inner(app, cfg: dict) -> None:
    """Inner apply — called inside a snapshot-restore wrapper."""
    ft = app.frame_tab
    geom = cfg.get("geometry", {})

    ft.roof_type.set(geom.get("roof_type", "gable"))
    ft.span.set(str(geom.get("span", 20.0)))
    ft.eave.set(str(geom.get("eave_height", 6.0)))
    ft.pitch_l.set(str(geom.get("roof_pitch", 10.0)))
    ft.pitch_r.set(str(geom.get("roof_pitch_2", 10.0)))
    ft.bay_spacing.set(str(geom.get("bay_spacing", 6.0)))
    ft.building_depth.set(str(geom.get("building_depth", 30.0)))

    sec = cfg.get("sections", {})
    if sec.get("column"):
        ft.column_section.set(sec["column"])
    if sec.get("rafter"):
        ft.rafter_section.set(sec["rafter"])

    sup = cfg.get("supports", {})
    _apply_radio(ft, sup.get("left_base", "pinned"), "left")
    _apply_radio(ft, sup.get("right_base", "pinned"), "right")
    ft.fixity_pct.set(f"{float(sup.get('fixity_percent', 0.0)):g}")
    ft.sls_partial_only.setChecked(bool(sup.get("sls_partial_only", True)))

    cl = _canopy_from_dict(geom.get("canopy_left"))
    cr = _canopy_from_dict(geom.get("canopy_right"))
    if cl is not None:
        ft.canopy_left.set_config(cl)
    if cr is not None:
        ft.canopy_right.set_config(cr)

    # Gravity loads live in the dedicated GravityTab (moved from frame_tab in M7).
    if hasattr(app, "gravity_tab") and hasattr(app.gravity_tab, "set_state"):
        app.gravity_tab.set_state(cfg.get("gravity", cfg.get("loads", {})))
    if hasattr(app, "deflection_tab") and hasattr(app.deflection_tab, "set_state"):
        app.deflection_tab.set_state(cfg.get("deflection_limits", {}))
    if hasattr(app, "wind_tab") and hasattr(app.wind_tab, "set_state"):
        app.wind_tab.set_state(cfg.get("wind", {}))
    if hasattr(app, "eq_tab") and hasattr(app.eq_tab, "set_state"):
        app.eq_tab.set_state(cfg.get("earthquake", {}))
    if hasattr(app, "crane_tab") and hasattr(app.crane_tab, "set_state"):
        app.crane_tab.set_state(cfg.get("crane", {}))

    # Stiffener layouts (Task 13 uses these).
    app._column_stiffener_layout = _layout_from_dict(geom.get("column_stiffeners"))
    app._rafter_stiffener_layout = _layout_from_dict(geom.get("rafter_stiffeners"))
    app._stiffeners_enabled = bool(geom.get("stiffeners_enabled", False))


def apply_config_qt(app, cfg: dict) -> None:
    """Apply a config dict. Snapshots state first; restores on any error."""
    snapshot = collect_config_qt(app)
    try:
        _apply_config_inner(app, cfg)
    except Exception:
        try:
            _apply_config_inner(app, snapshot)
        except Exception:
            pass
        raise


def write_last_session_qt(app) -> None:
    try:
        cfg = collect_config_qt(app)
        os.makedirs(_app_dir(), exist_ok=True)
        with open(_last_session_path(), "w") as f:
            json.dump(cfg, f, indent=2)
    except (OSError, ValueError):
        pass


def try_restore_qt(app) -> bool:
    try:
        with open(_last_session_path(), "r") as f:
            cfg = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return False
    try:
        apply_config_qt(app, cfg)
    except Exception:
        return False
    return True
