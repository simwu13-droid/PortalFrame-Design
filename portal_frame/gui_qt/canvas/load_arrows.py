"""Load arrow rendering for the Qt canvas.

Split into pure data-builders (ArrowSpec) and a PyVista renderer.

Sign convention: the CANVAS convention, NOT PyNite.
  positive w_kn  ->  arrow tip DOWN  (gravity loads)
  negative w_kn  ->  arrow tip UP    (uplift)
See CLAUDE.md "Canvas Load Arrow Sign Convention".
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pyvista as pv
from pyvistaqt import QtInteractor

from portal_frame.models.geometry import FrameTopology


ARROW_ACTOR_PREFIX = "load_arrow_"

_ARROW_SPACING_M = 0.5
_MAX_PER_MEMBER = 20
_ARROW_BBOX_FRACTION = 0.08
_ARROW_MIN_LEN_M = 0.4
_ARROW_MAX_LEN_M = 2.5
_ARROW_VISUAL_LEN_M = 0.8  # fallback for tests


@dataclass(frozen=True)
class ArrowSpec:
    position: tuple[float, float, float]
    vector:   tuple[float, float, float]
    category: Literal["dead", "live", "wind", "earthquake", "crane"]
    label:    str = ""


def _resolve_visual_length(topology: FrameTopology) -> float:
    if not topology.nodes:
        return _ARROW_VISUAL_LEN_M
    xs = [n.x for n in topology.nodes.values()]
    ys = [n.y for n in topology.nodes.values()]
    bbox = max(max(xs) - min(xs), max(ys) - min(ys), 1.0)
    return max(_ARROW_MIN_LEN_M, min(_ARROW_MAX_LEN_M, bbox * _ARROW_BBOX_FRACTION))


def _rafter_member_ids(topology: FrameTopology) -> list[int]:
    return [
        mid for mid, m in topology.members.items()
        if getattr(m, "role", "").startswith("rafter")
    ]


def _column_member_ids(topology: FrameTopology) -> list[int]:
    return [
        mid for mid, m in topology.members.items()
        if getattr(m, "role", "").startswith("column")
    ]


def _sample_member(topology: FrameTopology, mid: int) -> list[tuple[float, float]]:
    m = topology.members[mid]
    a = topology.nodes[m.node_start]
    b = topology.nodes[m.node_end]
    dx, dy = b.x - a.x, b.y - a.y
    L = max((dx * dx + dy * dy) ** 0.5, 1e-9)
    n = max(2, min(_MAX_PER_MEMBER, int(L / _ARROW_SPACING_M) + 1))
    return [
        (a.x + dx * (i + 0.5) / n, a.y + dy * (i + 0.5) / n)
        for i in range(n)
    ]


def _scaled_vector(
    magnitude_kn_per_m: float,
    max_magnitude: float,
    visual_length_m: float = _ARROW_VISUAL_LEN_M,
) -> tuple[float, float, float]:
    """Canvas convention: positive w_kn = downward arrow (negative world-Y)."""
    if max_magnitude <= 0:
        return (0.0, 0.0, 0.0)
    visual = visual_length_m * (abs(magnitude_kn_per_m) / max_magnitude)
    sign_y = -1.0 if magnitude_kn_per_m >= 0 else +1.0
    return (0.0, sign_y * visual, 0.0)


def build_gravity_arrows(
    *,
    topology: FrameTopology,
    dead_load_roof: float,
    dead_load_wall: float,
    live_load_roof: float,
    bay_spacing: float,
    case_name: str,
) -> list[ArrowSpec]:
    """Build arrows for case G or Q. Returns [] for any other case name."""
    if case_name not in ("G", "Q"):
        return []

    if case_name == "G":
        roof_w = dead_load_roof * bay_spacing
        wall_w = dead_load_wall * bay_spacing
        cat = "dead"
    else:
        roof_w = live_load_roof * bay_spacing
        wall_w = 0.0
        cat = "live"

    max_w = max(abs(roof_w), abs(wall_w), 1e-9)
    vlen = _resolve_visual_length(topology)
    arrows: list[ArrowSpec] = []

    if roof_w != 0.0:
        for mid in _rafter_member_ids(topology):
            for x, y in _sample_member(topology, mid):
                arrows.append(ArrowSpec(
                    position=(x, y, 0.0),
                    vector=_scaled_vector(roof_w, max_w, vlen),
                    category=cat,
                ))
    if wall_w != 0.0:
        for mid in _column_member_ids(topology):
            for x, y in _sample_member(topology, mid):
                arrows.append(ArrowSpec(
                    position=(x, y, 0.0),
                    vector=_scaled_vector(wall_w, max_w, vlen),
                    category=cat,
                ))
    return arrows


def render_arrows(
    plotter: QtInteractor,
    arrows: list[ArrowSpec],
    *,
    colors: dict[str, str] | None = None,
) -> list[str]:
    """Add one PyVista arrow actor per ArrowSpec. Returns actor names."""
    if not arrows:
        return []
    from portal_frame.gui_qt.theme import LOAD_ARROW_COLORS
    palette = dict(LOAD_ARROW_COLORS)
    if colors:
        palette.update(colors)

    names: list[str] = []
    for i, a in enumerate(arrows):
        if a.vector == (0.0, 0.0, 0.0):
            continue
        glyph = pv.Arrow(
            start=a.position,
            direction=a.vector,
            tip_length=0.25,
            tip_radius=0.06,
            shaft_radius=0.02,
            scale=1.0,
        )
        name = f"{ARROW_ACTOR_PREFIX}{a.category}_{i}"
        plotter.add_mesh(
            glyph,
            color=palette.get(a.category, "#cccccc"),
            name=name,
            reset_camera=False,
            render=False,
        )
        names.append(name)
    return names


def clear_arrows(plotter: QtInteractor, names: list[str]) -> None:
    for n in names:
        plotter.remove_actor(n, render=False)
