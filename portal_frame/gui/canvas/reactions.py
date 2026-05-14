"""Reaction arrow/label rendering at support nodes.

Free functions operating on a FramePreview canvas instance (passed as the
first argument). Follows the same pattern as canvas/loads.py and canvas/diagrams.py.
"""

import math

from portal_frame.gui.theme import COLORS, FONT_SMALL
from portal_frame.gui.canvas.interaction import tx as _tx
from portal_frame.gui.canvas.labels import create_boxed_draggable_label


ARROW_MAX_PX = 60       # cap on arrow length (pixels)
MZ_ARC_RADIUS = 18      # px — arc scales proportionally from 0 to this radius based on mz/max_mz
MZ_THRESHOLD = 0.01     # kNm below which MZ is treated as zero (pinned base)

REACTION_COLOR = "#98c379"      # soft green — single case or MAX envelope
REACTION_COLOR_MIN = "#e5c07b"  # amber — MIN envelope


def draw_reactions(canvas, payload):
    """Draw reaction arrows + labels at each support node in the payload.

    Single-case payload:
        { "type": "R", "reactions": dict[int, ReactionResult], "topology_nodes": ... }

    Envelope payload (max + min):
        { "type": "R", "reactions_max": ..., "reactions_min": ..., "topology_nodes": ... }
    """
    nodes = payload.get("topology_nodes") or {}
    if not nodes:
        return

    reactions_max = payload.get("reactions_max")
    reactions_min = payload.get("reactions_min")

    if reactions_max is not None and reactions_min is not None:
        _draw_envelope(canvas, nodes, reactions_max, reactions_min)
    else:
        reactions = payload.get("reactions") or {}
        if reactions:
            _draw_single(canvas, nodes, reactions)


# ---------------------------------------------------------------------------
# Single-case rendering
# ---------------------------------------------------------------------------

def _draw_single(canvas, nodes, reactions):
    amp = canvas._diagram_scales.get("R", 1.0)
    max_fx = max((abs(r.fx) for r in reactions.values()), default=0.0)
    max_fy = max((abs(r.fy) for r in reactions.values()), default=0.0)
    max_mz = max((abs(r.mz) for r in reactions.values()), default=0.0)

    for nid, r in reactions.items():
        world = nodes.get(nid)
        if world is None:
            continue
        sx, sy = _tx(canvas, world[0], world[1])

        _draw_fx(canvas, sx, sy, r.fx, max_fx, amp, REACTION_COLOR)
        _draw_fy(canvas, sx, sy, r.fy, max_fy, amp, REACTION_COLOR)
        if abs(r.mz) >= MZ_THRESHOLD:
            _draw_mz(canvas, sx, sy, r.mz, max_mz, amp, REACTION_COLOR)

        label_text = (f"FX={r.fx:.1f} kN\n"
                      f"FY={r.fy:.1f} kN\n"
                      f"MZ={r.mz:.1f} kNm")
        create_boxed_draggable_label(
            canvas, sx + 20, sy + 30, label_text,
            label_key=f"reaction_label_{nid}",
            fg=REACTION_COLOR,
        )


# ---------------------------------------------------------------------------
# Envelope rendering (max + min)
# ---------------------------------------------------------------------------

def _draw_envelope(canvas, nodes, reactions_max, reactions_min):
    amp = canvas._diagram_scales.get("R", 1.0)

    # Scale arrows against the global absolute max across both sets
    all_rxns = list(reactions_max.values()) + list(reactions_min.values())
    max_fx = max((abs(r.fx) for r in all_rxns), default=0.0)
    max_fy = max((abs(r.fy) for r in all_rxns), default=0.0)
    max_mz = max((abs(r.mz) for r in all_rxns), default=0.0)

    for nid in reactions_max:
        world = nodes.get(nid)
        if world is None:
            continue
        sx, sy = _tx(canvas, world[0], world[1])

        rmax = reactions_max[nid]
        rmin = reactions_min.get(nid, rmax)

        # Max arrows (green)
        _draw_fx(canvas, sx, sy, rmax.fx, max_fx, amp, REACTION_COLOR)
        _draw_fy(canvas, sx, sy, rmax.fy, max_fy, amp, REACTION_COLOR)
        if abs(rmax.mz) >= MZ_THRESHOLD:
            _draw_mz(canvas, sx, sy, rmax.mz, max_mz, amp, REACTION_COLOR)

        # Min arrows (amber) — only draw when the min differs meaningfully from max
        if abs(rmin.fx - rmax.fx) > 1e-3:
            _draw_fx(canvas, sx, sy, rmin.fx, max_fx, amp, REACTION_COLOR_MIN)
        if abs(rmin.fy - rmax.fy) > 1e-3:
            _draw_fy(canvas, sx, sy, rmin.fy, max_fy, amp, REACTION_COLOR_MIN)
        if abs(rmin.mz) >= MZ_THRESHOLD and abs(rmin.mz - rmax.mz) > 1e-3:
            _draw_mz(canvas, sx, sy, rmin.mz, max_mz, amp, REACTION_COLOR_MIN)

        # MAX label
        max_text = (f"MAX\n"
                    f"FX={rmax.fx:+.1f} kN\n"
                    f"FY={rmax.fy:+.1f} kN\n"
                    f"MZ={rmax.mz:+.1f} kNm")
        create_boxed_draggable_label(
            canvas, sx + 20, sy + 30, max_text,
            label_key=f"reaction_label_max_{nid}",
            fg=REACTION_COLOR,
        )

        # MIN label (below MAX)
        min_text = (f"MIN\n"
                    f"FX={rmin.fx:+.1f} kN\n"
                    f"FY={rmin.fy:+.1f} kN\n"
                    f"MZ={rmin.mz:+.1f} kNm")
        create_boxed_draggable_label(
            canvas, sx + 20, sy + 125, min_text,
            label_key=f"reaction_label_min_{nid}",
            fg=REACTION_COLOR_MIN,
        )


# ---------------------------------------------------------------------------
# Primitive drawing helpers
# ---------------------------------------------------------------------------

def _draw_fx(canvas, sx, sy, fx, max_fx, amp, color):
    if max_fx <= 1e-9 or abs(fx) < 1e-9:
        return
    length = amp * ARROW_MAX_PX * (fx / max_fx)
    canvas.create_line(
        sx, sy, sx + length, sy,
        fill=color, width=2, arrow="last",
        tags=("diagram", "reaction_arrow"),
    )


def _draw_fy(canvas, sx, sy, fy, max_fy, amp, color):
    if max_fy <= 1e-9 or abs(fy) < 1e-9:
        return
    length = amp * ARROW_MAX_PX * (fy / max_fy)
    canvas.create_line(
        sx, sy, sx, sy - length,
        fill=color, width=2, arrow="last",
        tags=("diagram", "reaction_arrow"),
    )


def _draw_mz(canvas, sx, sy, mz, max_mz, amp, color):
    if max_mz <= 1e-9:
        return
    r = MZ_ARC_RADIUS * amp * min(1.0, abs(mz) / max_mz)
    r = max(r, 6)
    start = 30 if mz > 0 else 210
    extent = 270 if mz > 0 else -270
    canvas.create_arc(
        sx - r, sy - r, sx + r, sy + r,
        start=start, extent=extent, style="arc",
        outline=color, width=2,
        tags=("diagram", "reaction_moment"),
    )
    end_angle_rad = math.radians(start + extent)
    ax = sx + r * math.cos(end_angle_rad)
    ay = sy - r * math.sin(end_angle_rad)
    tangent = end_angle_rad + (math.pi / 2 if mz > 0 else -math.pi / 2)
    ex = ax + 4 * math.cos(tangent)
    ey = ay - 4 * math.sin(tangent)
    canvas.create_line(
        ax, ay, ex, ey,
        fill=color, width=2, arrow="last",
        tags=("diagram", "reaction_moment"),
    )
