"""PyVista renderers for the load-arrow data specs.

Turns the ``ArrowSpec`` / ``LabelSpec`` / member-zone-group data produced by
``load_arrows`` into VTK actors on the canvas. All arrows of one category are
merged into a single actor — VTK render cost scales with actor count.
"""
from __future__ import annotations

import pyvista as pv
from PySide6.QtWidgets import QWidget
from pyvistaqt import QtInteractor

from portal_frame.gui_qt.canvas.load_arrows_geometry import ArrowSpec, LabelSpec


ARROW_ACTOR_PREFIX = "load_arrow_"
ARROW_LABEL_PREFIX = "load_label_"
BASELINE_ACTOR_PREFIX = "load_baseline_"

# Fixed world dimensions (metres) for all arrows regardless of length.
# These stay constant so short and long arrows have the same visual weight.
_TIP_LEN_ABS = 0.25    # arrowhead length in world-m
_TIP_RAD_ABS = 0.08    # arrowhead radius in world-m
_SHAFT_RAD_ABS = 0.025  # shaft radius in world-m


def render_arrows(
    plotter: QtInteractor,
    arrows: list[ArrowSpec],
    *,
    colors: dict[str, str] | None = None,
) -> list[str]:
    """Add load arrows to the plotter, one merged actor per category.

    Tip lands AT a.position; shaft extends in the opposite direction.
    Shaft radius and arrowhead size are absolute world constants so all
    arrows have the same visual weight regardless of their length.
    """
    if not arrows:
        return []
    from portal_frame.gui_qt.theme import LOAD_ARROW_COLORS
    palette = dict(LOAD_ARROW_COLORS)
    if colors:
        palette.update(colors)

    by_cat: dict[str, list] = {}
    for a in arrows:
        vx, vy, vz = a.vector
        mag = (vx * vx + vy * vy + vz * vz) ** 0.5
        if mag < 1e-9:
            continue
        # Place tail so the tip lands exactly at a.position.
        # pv.Arrow: start=tail, tip in +direction * scale.
        start = (a.position[0] - vx, a.position[1] - vy, a.position[2] - vz)
        # Express absolute tip/shaft sizes as fractions of arrow length so
        # they stay constant in world space regardless of how long the arrow is.
        tip_len_frac = min(_TIP_LEN_ABS / mag, 0.5)   # cap at 50% of total length
        tip_rad_frac = _TIP_RAD_ABS / mag
        shaft_rad_frac = _SHAFT_RAD_ABS / mag
        glyph = pv.Arrow(
            start=start,
            direction=(vx, vy, vz),
            tip_length=tip_len_frac,
            tip_radius=tip_rad_frac,
            shaft_radius=shaft_rad_frac,
            scale=mag,
        )
        by_cat.setdefault(a.category, []).append(glyph)

    # One merged actor per category. VTK render cost scales with actor
    # count, so ~80 individual arrow actors used to dominate every redraw;
    # merging keeps the visual density at a fraction of the cost.
    names: list[str] = []
    for cat, glyphs in by_cat.items():
        merged = glyphs[0] if len(glyphs) == 1 else pv.merge(glyphs)
        name = f"{ARROW_ACTOR_PREFIX}{cat}"
        plotter.add_mesh(
            merged,
            color=palette.get(cat, "#cccccc"),
            lighting=False,
            name=name,
            reset_camera=False,
            render=False,
        )
        names.append(name)
    return names


def clear_arrows(plotter: QtInteractor, names: list[str]) -> None:
    for n in names:
        plotter.remove_actor(n, render=False)


def render_baselines(
    plotter: QtInteractor,
    member_zone_groups: list[list[list[ArrowSpec]]],
) -> list[str]:
    """Render a staircase baseline per member.

    `member_zone_groups` is a list with one entry per member. Each entry is an
    ordered list of zone groups (start → end along the member). Zones within
    the same member are merged into a single continuous staircase polyline:
    at zone transitions a step connector joins the end of one zone's baseline
    to the start of the next zone's baseline, creating the UDL-block outline
    that the Tk canvas shows.
    """
    import numpy as np
    from portal_frame.gui_qt.theme import COLORS
    color = COLORS["frame_load"]
    names: list[str] = []

    for mi, member_zones in enumerate(member_zone_groups):
        # Build one staircase polyline through all zone tails for this member.
        pts: list[tuple[float, float, float]] = []
        for zone_arrows in member_zones:
            zone_tails = [
                (a.position[0] - a.vector[0],
                 a.position[1] - a.vector[1],
                 a.position[2] - a.vector[2])
                for a in zone_arrows
            ]
            if not zone_tails:
                continue
            if pts:
                # Step connector: duplicate the first tail of this zone to
                # bridge from the previous zone's last tail.  This creates the
                # vertical step at zone pressure transitions.
                pts.append(zone_tails[0])
            pts.extend(zone_tails)

        if len(pts) < 2:
            continue

        tails = np.array(pts, dtype=float)
        n = len(tails)
        lines = np.empty((n - 1) * 3, dtype=int)
        for k in range(n - 1):
            lines[k * 3]     = 2
            lines[k * 3 + 1] = k
            lines[k * 3 + 2] = k + 1
        mesh = pv.PolyData(tails)
        mesh.lines = lines
        name = f"{BASELINE_ACTOR_PREFIX}{mi}"
        # Render as a tube so the baseline has the same world-space thickness
        # as the arrow shafts, eliminating node-like caps at arrow tails.
        try:
            tube = mesh.tube(radius=_SHAFT_RAD_ABS)
            plotter.add_mesh(
                tube,
                color=color,
                lighting=False,
                name=name,
                reset_camera=False,
                render=False,
            )
        except Exception:
            # Fallback for degenerate polylines (e.g. only 2 coincident points).
            plotter.add_mesh(
                mesh,
                color=color,
                line_width=1.5,
                lighting=False,
                name=name,
                reset_camera=False,
                render=False,
            )
        names.append(name)

    return names


def clear_baselines(plotter: QtInteractor, names: list[str]) -> None:
    for n in names:
        plotter.remove_actor(n, render=False)


def render_arrow_labels(
    plotter: QtInteractor,
    parent: QWidget,
    labels: list[LabelSpec],
    *,
    colors: dict[str, str] | None = None,
) -> list:
    """Create draggable WorldAnchoredLabel widgets for each load-value label.

    Switched from VTK add_point_labels to WorldAnchoredLabel so labels track
    world coordinates and can be dragged by the user.
    """
    if not labels:
        return []
    from portal_frame.gui_qt.canvas.world_label import WorldAnchoredLabel
    from portal_frame.gui_qt.theme import LOAD_ARROW_COLORS
    palette = dict(LOAD_ARROW_COLORS)
    if colors:
        palette.update(colors)

    result: list[WorldAnchoredLabel] = []
    for spec in labels:
        color = palette.get(spec.category, "#cccccc")
        lbl = WorldAnchoredLabel(
            spec.text,
            anchor_xyz=spec.position,
            plotter=plotter,
            parent=parent,
            draggable=True,
        )
        lbl.setStyleSheet(
            f"QLabel {{ background: rgba(40,40,48,200); color: {color}; "
            f"padding: 2px 5px; border: 1px solid {color}; }}"
        )
        lbl.adjustSize()
        lbl.show()
        lbl.raise_()
        result.append(lbl)
    return result


def clear_arrow_labels(labels: list) -> None:
    """Detach VTK observers and destroy all load-label widgets."""
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()
