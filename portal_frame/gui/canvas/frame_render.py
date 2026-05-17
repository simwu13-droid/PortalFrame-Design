"""Frame rendering — fit-to-window, main frame draw, and load arrows.

Free functions that operate on a FramePreview canvas instance (passed as the
first argument ``canvas``). Extracted from preview.py to keep file sizes
within the project's 500–800 line target.
"""

import math
from collections import defaultdict

from portal_frame.gui.theme import COLORS, FONT_SMALL
from portal_frame.gui.canvas.labels import _envelope_label_parts
from portal_frame.gui.canvas.hud import draw_axis_indicator, draw_hud
from portal_frame.gui.canvas.loads import draw_loads as _draw_loads
from portal_frame.gui.canvas.reactions import draw_reactions as _draw_reactions

DIAGRAM_COLORS = {
    "M": "#e06c75",   # Red-pink for moment
    "V": "#c678dd",   # Purple for shear
    "N": "#e5c07b",   # Gold for axial
    "δ": "#61afef",   # Blue for deflection
}

ROLE_COLORS = {
    "column":     "#5ad",     # same as default member color
    "rafter":     "#5ad",
    "canopy":     "#7bcfee",  # lighter blue for canopy
    "crane_post": "#5ad",
}

SECTION_COLORS = {
    "base": "#7eb6ff",   # blue
    "S1":   "#98c379",   # green
    "S2":   "#e5c07b",   # amber
    "fallback": "#ababab",
}


def _draw_dim_with_extensions(canvas, spine_ax, spine_ay, spine_bx, spine_by,
                              anchor_a, anchor_b,
                              label_key, label_text, lbl_dx, lbl_dy,
                              dim_col, label_anchor="center"):
    """Draw an arrow dim line + draggable label + extension lines as a unit.

    spine_a/b:  default screen positions of the arrow line endpoints
    anchor_a/b: fixed screen positions of the geometry being measured

    The arrow line and label move together (drag partner). Extension lines
    stretch from the fixed anchors to the dim line endpoints in real-time
    during drag, so the user can always see what's being measured. The
    persisted drag offset (canvas._label_offsets[key]) is applied to both
    the arrow line and label on each redraw, so the dim keeps its dragged
    position across redraws.
    """
    mid_sx = (spine_ax + spine_bx) / 2
    mid_sy = (spine_ay + spine_by) / 2
    offs = canvas._label_offsets.get(label_key, (0, 0))
    ax_off = spine_ax + offs[0]
    ay_off = spine_ay + offs[1]
    bx_off = spine_bx + offs[0]
    by_off = spine_by + offs[1]
    line_id = canvas.create_line(ax_off, ay_off, bx_off, by_off,
                                 fill=dim_col, width=1, arrow="both")
    ext_a_id = canvas.create_line(anchor_a[0], anchor_a[1], ax_off, ay_off,
                                  fill=dim_col, width=1)
    ext_b_id = canvas.create_line(anchor_b[0], anchor_b[1], bx_off, by_off,
                                  fill=dim_col, width=1)
    text_id = canvas._create_label(mid_sx + lbl_dx, mid_sy + lbl_dy,
                                   label_text, label_key,
                                   fill=dim_col, anchor=label_anchor)
    canvas._label_partners.setdefault(text_id, []).append(line_id)

    def _upd_ext(_e=None, lid=line_id, eai=ext_a_id, ebi=ext_b_id,
                 aa=anchor_a, ab=anchor_b):
        c = canvas.coords(lid)
        if len(c) >= 4:
            canvas.coords(eai, aa[0], aa[1], c[0], c[1])
            canvas.coords(ebi, ab[0], ab[1], c[2], c[3])
    canvas.tag_bind(text_id, "<B1-Motion>", _upd_ext, add="+")
    canvas.tag_bind(line_id, "<B1-Motion>", _upd_ext, add="+")
    canvas.tag_bind(line_id, "<ButtonPress-1>",
        lambda e, tid=text_id, k=label_key: canvas._drag_start(e, tid, k))
    canvas.tag_bind(line_id, "<B1-Motion>", canvas._drag_move, add="+")
    canvas.tag_bind(line_id, "<ButtonRelease-1>", canvas._drag_end)
    canvas.tag_bind(line_id, "<Enter>",
                    lambda e: canvas.config(cursor="fleur"))
    canvas.tag_bind(line_id, "<Leave>",
                    lambda e: canvas.config(cursor=""))


def _color_for_section(name: str, base_name: str) -> str:
    """Map section name to colour per stiffener type.

    Matches the colour scheme in gui/stiffener_editor.py so canvas
    section colouring is visually consistent with the editor.
    """
    if name.endswith("S2"):
        return SECTION_COLORS["S2"]
    if name.endswith("S1"):
        return SECTION_COLORS["S1"]
    if name == base_name:
        return SECTION_COLORS["base"]
    return SECTION_COLORS["fallback"]


# ---------------------------------------------------------------------------
# fit_to_window
# ---------------------------------------------------------------------------

def _draw_stiffener_preview(canvas, geom, ns, roof_type, member_width):
    """Draw stiffener sub-segment colours from the layout (no analysis needed).

    Segments are always walked from the low-y end to the high-y end, matching
    the analysis convention in geometry._apply_stiffener_segments().
    For mirrored rafters: same segment order, start from eave on each side —
    so seg[0] is always near the eave and seg[-1] near the apex on both sides.
    """
    col_info = geom.get("col_stiffener") or {}
    raf_info = geom.get("raf_stiffener") or {}
    col_layout = col_info.get("layout")
    col_mirror = col_info.get("mirror", True)
    raf_layout = raf_info.get("layout")
    raf_mirror = raf_info.get("mirror", True)

    if not col_layout and not raf_layout:
        return

    col_base = col_layout.base_section if col_layout else ""
    raf_base = raf_layout.base_section if raf_layout else ""

    joint_pts = []  # collect intermediate segment boundary screen points

    def _draw_segs(p_start, p_end, layout, base_name):
        if layout is None:
            return
        segs = list(layout.segments)
        total = layout.total_length
        if total <= 0:
            return
        cumulative = 0.0
        for i, seg in enumerate(segs):
            frac_s = cumulative / total
            frac_e = (cumulative + seg.length_m) / total
            sx = p_start[0] + frac_s * (p_end[0] - p_start[0])
            sy = p_start[1] + frac_s * (p_end[1] - p_start[1])
            ex = p_start[0] + frac_e * (p_end[0] - p_start[0])
            ey = p_start[1] + frac_e * (p_end[1] - p_start[1])
            color = _color_for_section(seg.section_name, base_name)
            canvas.create_line(sx, sy, ex, ey, fill=color, width=member_width)
            if i > 0:
                joint_pts.append((sx, sy))
            cumulative += seg.length_m

    # For the right rafter, walk from ns[4] (right eave, low y) toward ns[3]
    # (apex, high y) without reversing — matches analysis convention.
    if roof_type == "mono":
        _draw_segs(ns[1], ns[2], col_layout, col_base)
        _draw_segs(ns[4], ns[3], col_layout if col_mirror else None, col_base)
        _draw_segs(ns[2], ns[3], raf_layout, raf_base)
    else:
        _draw_segs(ns[1], ns[2], col_layout, col_base)
        _draw_segs(ns[5], ns[4], col_layout if col_mirror else None, col_base)
        _draw_segs(ns[2], ns[3], raf_layout, raf_base)
        _draw_segs(ns[4], ns[3], raf_layout if raf_mirror else None, raf_base)

    # Draw small dots at segment joints (like knee-node markers)
    jr = 3
    for jx, jy in joint_pts:
        canvas.create_oval(jx - jr, jy - jr, jx + jr, jy + jr,
                           fill=COLORS["frame_node"], outline="")


def fit_to_window(canvas, geom, loads=None):
    """Compute view_cx, view_cy, view_zoom to fit the frame in the canvas.

    Replaces the old inline scale/ox/oy computation in update_frame().
    Stores result in _view_cx/cy/zoom so that tx() uses it.
    """
    w = canvas.winfo_width()
    h = canvas.winfo_height()
    if w < 50 or h < 50:
        return

    span = geom.get("span", 12)
    eave = geom.get("eave_height", 4.5)
    pitch = geom.get("roof_pitch", 5)
    pitch2 = geom.get("roof_pitch_2", pitch)
    roof_type = geom.get("roof_type", "gable")

    ridge = geom.get("ridge_height", None)
    apex_x = geom.get("apex_x", None)

    if roof_type == "mono":
        if ridge is None:
            ridge = eave + span * math.tan(math.radians(pitch))
    else:
        if apex_x is None:
            p1 = math.tan(math.radians(pitch))
            p2 = math.tan(math.radians(pitch2))
            apex_x = span * p2 / (p1 + p2) if (p1 + p2) > 0 else span / 2.0
        if ridge is None:
            ridge = eave + apex_x * math.tan(math.radians(pitch))

    has_loads = bool(loads and loads.get("members"))
    pad_side = 100 if has_loads else 55
    pad_top = 80
    pad_bot = 55
    total_h = ridge if ridge > 0 else 1.0

    # Extend x range to include canopy tips
    x_min = 0.0
    x_max = span
    for pts in geom.get("canopies", {}).values():
        tip_x = pts["tip"][0]
        x_min = min(x_min, tip_x)
        x_max = max(x_max, tip_x)
    total_w = max(x_max - x_min, span, 0.001)

    scale_x = (w - 2 * pad_side) / total_w if total_w > 0 else 1
    scale_y = (h - pad_top - pad_bot) / total_h if total_h > 0 else 1
    zoom = min(scale_x, scale_y)

    oy = h - pad_bot
    # Center the world x range [x_min, x_max] in the canvas
    world_center_x = (x_min + x_max) / 2.0
    canvas._view_cx = world_center_x
    canvas._view_cy = (oy - h / 2.0) / zoom

    canvas._view_zoom = zoom
    canvas._view_zoom_base = zoom
    canvas._view_dirty = False


# ---------------------------------------------------------------------------
# update_frame
# ---------------------------------------------------------------------------

def update_frame(canvas, geom: dict, supports: tuple, loads: dict = None, diagram: dict = None):
    """Main frame draw — clears canvas and redraws everything.

    This is the free-function body extracted from FramePreview.update_frame().
    The class keeps a thin delegate stub that calls this function.
    """
    # Detect geometry change -> mark view dirty for auto-refit
    old_geom = canvas._geom
    if old_geom is not None and geom is not None:
        for key in ("span", "eave_height", "roof_pitch", "roof_pitch_2",
                    "roof_type", "apex_x", "ridge_height", "crane_rail_height",
                    "canopies"):
            if geom.get(key) != old_geom.get(key):
                canvas._view_dirty = True
                # Roof type change is major topology change -> reset scales
                if key == "roof_type":
                    canvas._diagram_scales = {k: 1.0 for k in canvas._diagram_scales}
                break

    canvas._geom = geom
    canvas._supports = supports
    canvas._loads = loads
    canvas._diagram = diagram
    # Explicit tooltip cleanup before the global delete("all") — makes
    # intent clear and avoids surprising future readers who don't
    # realise delete("all") also clears tagged canvas items.
    canvas._hide_tooltip()
    canvas.delete("all")
    canvas._label_items = []
    canvas._label_positions = {}
    canvas._item_to_key = {}
    canvas._label_partners = {}

    w = canvas.winfo_width()
    h = canvas.winfo_height()
    if w < 50 or h < 50:
        return

    span = geom.get("span", 12)
    eave = geom.get("eave_height", 4.5)
    pitch = geom.get("roof_pitch", 5)
    pitch2 = geom.get("roof_pitch_2", pitch)
    roof_type = geom.get("roof_type", "gable")

    ridge = geom.get("ridge_height", None)
    apex_x = geom.get("apex_x", None)

    if roof_type == "mono":
        if ridge is None:
            ridge = eave + span * math.tan(math.radians(pitch))
        nodes = {
            1: (0, 0),
            2: (0, eave),
            3: (span, ridge),
            4: (span, 0),
        }
    else:
        if apex_x is None:
            p1 = math.tan(math.radians(pitch))
            p2 = math.tan(math.radians(pitch2))
            apex_x = span * p2 / (p1 + p2) if (p1 + p2) > 0 else span / 2.0
        if ridge is None:
            ridge = eave + apex_x * math.tan(math.radians(pitch))
        nodes = {
            1: (0, 0),
            2: (0, eave),
            3: (apex_x, ridge),
            4: (span, eave),
            5: (span, 0),
        }

    # Draw grid
    for i in range(0, w, 30):
        canvas.create_line(i, 0, i, h, fill=COLORS["canvas_grid"], dash=(1, 4))
    for i in range(0, h, 30):
        canvas.create_line(0, i, w, i, fill=COLORS["canvas_grid"], dash=(1, 4))

    # Refit view if dirty (first draw, geometry change, normalize)
    if canvas._view_dirty:
        fit_to_window(canvas, geom, loads)

    # Ground line — extend to cover canopy tips if present
    gx1, ground_sy = canvas.tx(0, 0)
    gx2 = canvas.tx(span, 0)[0]
    for _cpts in geom.get("canopies", {}).values():
        _tip_gx = canvas.tx(_cpts["tip"][0], 0)[0]
        gx1 = min(gx1, _tip_gx)
        gx2 = max(gx2, _tip_gx)
    gx1 -= 20
    gx2 += 20
    canvas.create_line(gx1, ground_sy, gx2, ground_sy, fill=COLORS["fg_dim"], width=1, dash=(4, 2))

    # Transform nodes
    ns = {k: canvas.tx(*v) for k, v in nodes.items()}


    # Merge any extra topology nodes supplied by the diagram payload
    # (e.g. crane bracket nodes with IDs outside the hardcoded 1-5 range).
    # Without this, draw_force_diagram skips members whose endpoints
    # aren't in ns — making column sub-members invisible on crane frames.
    if diagram and "topology_nodes" in diagram:
        for nid, (wx, wy) in diagram["topology_nodes"].items():
            if nid not in ns:
                ns[nid] = canvas.tx(wx, wy)

    # Section assignments — read from diagram payload if available.
    # member_section_names maps mid→section_name for dynamic colouring.
    sec_assignments = {}
    member_section_names = {}
    base_col_name = ""
    base_raf_name = ""
    if diagram and "section_assignments" in diagram:
        sec_assignments = diagram["section_assignments"] or {}
        member_section_names = diagram.get("member_section_names") or {}
        if sec_assignments:
            base_col_name = sec_assignments.get(1, "")
            base_raf_name = sec_assignments.get(2, "")

    # Members — when δ diagram is active, draw the undeformed frame as
    # thin dimmed outline so small column deflections (only a few pixels
    # wide) aren't hidden behind a thick structural member line.
    is_deflection = bool(diagram and diagram.get("type") == "δ")
    col_color = COLORS["frame_col_dim"] if is_deflection else COLORS["frame_col"]
    raf_color = COLORS["frame_raf_dim"] if is_deflection else COLORS["frame_raf"]
    member_width = 1 if is_deflection else 3

    # Overlay state — single-slot, mutually exclusive.
    uls_on = canvas._overlay_mode == "uls" and bool(canvas._dc_groups)
    sls_on = canvas._overlay_mode == "sls" and bool(canvas._sls_checks)

    sls_color = None
    if sls_on:
        worst_util, worst_status = canvas._sls_worst_util()
        sls_color = canvas._dc_color_for(worst_status, worst_util)

    def _line(pt_a, pt_b, base_color, role, dc_key, mid=None):
        if uls_on and dc_key in canvas._dc_groups and canvas._dc_groups[dc_key] is not None:
            chk = canvas._dc_groups[dc_key]
            # Use the worst of (combined, shear) for colouring so the
            # member turns red if either check fails.
            worst_util = max(chk.util_combined, chk.util_shear)
            color = canvas._dc_color_for(chk.status, worst_util)
            width = 4
        elif sls_on and role == "raf":
            color = sls_color
            width = 4
        else:
            # Apply section-based colouring when stiffener layout is active.
            sec_name = member_section_names.get(mid, "") if mid is not None else ""
            if sec_name:
                base_name = base_col_name if role == "col" else base_raf_name
                color = _color_for_section(sec_name, base_name)
            else:
                color = base_color
            width = member_width
        tags = ("member", f"member_{mid}") if mid is not None else ()
        canvas.create_line(*pt_a, *pt_b, fill=color, width=width, tags=tags)

    if roof_type == "mono":
        # Mono topology: 1=left col, 2=rafter, 3=right col
        _line(ns[1], ns[2], col_color, "col", "col_L", mid=1)
        _line(ns[2], ns[3], raf_color, "raf", "raf_L", mid=2)
        _line(ns[3], ns[4], col_color, "col", "col_R", mid=3)
    else:
        # Gable topology: 1=left col, 2=left rafter, 3=right rafter, 4=right col
        _line(ns[1], ns[2], col_color, "col", "col_L", mid=1)
        _line(ns[5], ns[4], col_color, "col", "col_R", mid=4)
        _line(ns[2], ns[3], raf_color, "raf", "raf_L", mid=2)
        _line(ns[3], ns[4], raf_color, "raf", "raf_R", mid=3)

    # When stiffeners are active, redraw sub-members on top using per-member
    # section colours. With analysis results the topology members are used;
    # without analysis results the stiffener layout is used directly.
    if member_section_names and diagram:
        members_map = diagram.get("members", {})
        topo_nodes_w = diagram.get("topology_nodes", {})
        member_roles_map = diagram.get("member_roles", {})
        for mid, (n_start, n_end) in members_map.items():
            if n_start not in ns or n_end not in ns:
                continue
            # Prefer the explicit Member.role from the topology (covers canopy,
            # crane_post etc.); fall back to x-position heuristic.
            mem_role = member_roles_map.get(mid)
            if mem_role is None:
                wx1, wy1 = topo_nodes_w.get(n_start, (0, 0))
                wx2, wy2 = topo_nodes_w.get(n_end, (0, 0))
                mem_role = "column" if abs(wx1 - wx2) < 1e-6 else "rafter"
            # Map topology roles to _line() role strings and base colours.
            if mem_role in ("column", "crane_post"):
                line_role = "col"
                base_color_dyn = col_color
            else:
                line_role = "raf"
                base_color_dyn = ROLE_COLORS.get(mem_role, raf_color)
            _line(ns[n_start], ns[n_end], base_color_dyn, line_role, "", mid=mid)
    elif not uls_on and not sls_on and not is_deflection:
        _draw_stiffener_preview(canvas, geom, ns, roof_type, member_width)

    # ULS midpoint utilisation labels — two lines: util ratio on top,
    # dominant combo name on the bottom so the user can see which
    # load case is driving the critical capacity check. Each label
    # is draggable (text + background rect move together).
    if uls_on:
        def _dominant(chk) -> tuple[float, str, str]:
            """Return (max_util, display_util_label, combo_name).

            Picks the governing check — whichever of:
            - combined bending+axial (the usual driver),
            - pure shear (rare but possible for deep beams)
            has the highest utilisation. Label shows that value and its
            controlling combo.
            """
            sigma = chk.util_combined
            v = chk.util_shear
            if v > sigma:
                return (v, f"V/φV={v:.2f}", chk.controlling_combo_v)
            # Combined governs — pick the sub-combo for display
            combo = chk.controlling_combo_n
            return (sigma, f"Σ={sigma:.2f}", combo)

        def _dc_label(pt_a, pt_b, dc_key):
            if dc_key not in canvas._dc_groups or canvas._dc_groups[dc_key] is None:
                return
            chk = canvas._dc_groups[dc_key]
            mx = (pt_a[0] + pt_b[0]) / 2
            my = (pt_a[1] + pt_b[1]) / 2
            if chk.status == "NO_DATA":
                text = "n/d"
                color_util = 0.0
                color_status = "NO_DATA"
            else:
                util, label, combo = _dominant(chk)
                text = f"{label}\n{combo}" if combo else label
                color_util = util
                color_status = chk.status
            color = canvas._dc_color_for(color_status, color_util)
            canvas._create_boxed_draggable_label(
                mx, my, text, f"uls_{dc_key}",
                fg=color, outline=color,
                anchor="center", bbox_pad=3)

        if roof_type == "mono":
            _dc_label(ns[1], ns[2], "col_L")
            _dc_label(ns[2], ns[3], "raf_L")
            _dc_label(ns[3], ns[4], "col_R")
        else:
            _dc_label(ns[1], ns[2], "col_L")
            _dc_label(ns[5], ns[4], "col_R")
            _dc_label(ns[2], ns[3], "raf_L")
            _dc_label(ns[3], ns[4], "raf_R")

    # SLS badges — one per metric (apex_dy, drift). Each badge shows
    # EVERY category for that metric (so the user sees both wind and
    # eq numbers, not just the one with the highest utilisation).
    # Colour is driven by the worst util across categories. Each
    # row shows the ACTUAL L/X or h/X deformation ratio the frame
    # reached (not the design limit — that's in the results panel).
    if sls_on and canvas._sls_checks:
        def _format_metric_badge(checks: list) -> str:
            """Build a multi-line badge text with one row per category.

            Rows are ordered wind-first-then-eq for consistency.
            Each row: '  CAT  delta=+X mm / L/Y  COMBO'
            """
            order = {"dead": 0, "wind": 1, "eq": 2, "eq_uls": 3}
            rows_sorted = sorted(checks, key=lambda c: order.get(c.category, 9))
            lines = []
            for c in rows_sorted:
                combo = f" {c.controlling_combo}" if c.controlling_combo else ""
                lines.append(
                    f"{c.category.upper():6s} "
                    f"δ={c.deflection_mm:>6.1f}mm / "
                    f"{c.reference_symbol}/{c.actual_ratio}"
                    f"{combo}"
                )
            return "\n".join(lines)

        apex_checks = [c for c in canvas._sls_checks if c.metric == "apex_dy"]
        drift_checks = [c for c in canvas._sls_checks if c.metric == "drift"]

        # Apex badge at the ridge node
        if apex_checks:
            worst_apex = max(apex_checks, key=lambda c: c.util)
            apex_node_id = 3   # node 3 = apex/ridge for gable and mono
            if apex_node_id in ns:
                ax, ay = ns[apex_node_id]
                color = canvas._dc_color_for(worst_apex.status, worst_apex.util)
                # Mono puts the ridge at the top-right column — offset
                # the badge left/up so it clears the a1 pitch label.
                if roof_type == "mono":
                    bx, by, banchor = ax - 20, ay - 28, "se"
                else:
                    bx, by, banchor = ax, ay - 20, "s"
                canvas._create_boxed_draggable_label(
                    bx, by, _format_metric_badge(apex_checks),
                    "sls_apex_badge",
                    fg=color, outline=color,
                    anchor=banchor, bbox_pad=4)

        # Drift badge next to the eave with the larger worst-case |dx|.
        if drift_checks:
            worst_drift = max(drift_checks, key=lambda c: c.util)
            eave_left = ns.get(2)
            eave_right = ns.get(4) if roof_type != "mono" else ns.get(3)
            if eave_left and eave_right:
                if worst_drift.deflection_mm >= 0:
                    bx, by, banchor = (eave_right[0] + 15, eave_right[1] - 8, "w")
                else:
                    bx, by, banchor = (eave_left[0] - 15, eave_left[1] - 8, "e")
                color = canvas._dc_color_for(worst_drift.status, worst_drift.util)
                canvas._create_boxed_draggable_label(
                    bx, by, _format_metric_badge(drift_checks),
                    "sls_drift_badge",
                    fg=color, outline=color,
                    anchor=banchor, bbox_pad=4)

        # Canopy tip deflection badges — one per side (left/right).
        # Requires topology to locate the tip node in screen space.
        _topo_sls = diagram.get("topology") if diagram else None
        canopy_tip_checks = [c for c in canvas._sls_checks if c.metric == "canopy_tip_dy"]
        if _topo_sls is not None and canopy_tip_checks:
            # Group checks by side so each badge shows all categories.
            _side_checks = defaultdict(list)
            for _chk in canopy_tip_checks:
                _side_checks[_chk.side].append(_chk)
            for _side, _checks in _side_checks.items():
                _tip_nid = getattr(_topo_sls, "canopy_tip_node_ids", {}).get(_side)
                if _tip_nid is None:
                    continue
                _tip = _topo_sls.nodes.get(_tip_nid)
                if _tip is None:
                    continue
                _worst = max(_checks, key=lambda c: c.util)
                _color = canvas._dc_color_for(_worst.status, _worst.util)
                _bx, _by = canvas.tx(_tip.x, _tip.y)
                # Position badge to the right of the tip for left canopy,
                # to the left for right canopy (clears the member line).
                _banchor = "w" if _side == "left" else "e"
                _boffset = 15 if _side == "left" else -15
                canvas._create_boxed_draggable_label(
                    _bx + _boffset, _by,
                    _format_metric_badge(_checks),
                    f"sls_canopy_tip_{_side}_badge",
                    fg=_color, outline=_color,
                    anchor=_banchor, bbox_pad=4)

    # Canopy arms — drawn from geometry dict when no analysis data is active.
    # When analysis is present, members are rendered via the topology path above.
    if not member_section_names:
        _r = 4
        for _cside, _cpts in geom.get("canopies", {}).items():
            _attach_s = canvas.tx(*_cpts["attach"])
            _tip_s = canvas.tx(*_cpts["tip"])
            _canopy_color = ROLE_COLORS.get("canopy", raf_color)
            canvas.create_line(*_attach_s, *_tip_s,
                               fill=_canopy_color, width=member_width,
                               tags=("member",))
            # Attach node (mid-column) and tip node
            for _npt in (_attach_s, _tip_s):
                canvas.create_oval(_npt[0] - _r, _npt[1] - _r,
                                   _npt[0] + _r, _npt[1] + _r,
                                   fill=COLORS["frame_node"], outline="")

    # Crane bracket nodes (if crane_rail_height is set)
    crane_h = geom.get("crane_rail_height")
    if crane_h is not None and 0 < crane_h < eave:
        # Draw bracket markers on each column
        bracket_left = canvas.tx(0, crane_h)
        bracket_right = canvas.tx(span, crane_h)
        ns["bracket_left"] = bracket_left
        ns["bracket_right"] = bracket_right
        br = 5
        for bpt in [bracket_left, bracket_right]:
            canvas.create_rectangle(
                bpt[0] - br, bpt[1] - br, bpt[0] + br, bpt[1] + br,
                fill=COLORS["warning"], outline=COLORS["fg_bright"], width=1)

    # Nodes
    r = 4
    for key, pt in ns.items():
        if isinstance(key, str) and key.startswith("bracket"):
            continue  # bracket nodes already drawn as squares
        canvas.create_oval(pt[0]-r, pt[1]-r, pt[0]+r, pt[1]+r,
                         fill=COLORS["frame_node"], outline="")

    # Supports
    base_nodes = sorted(
        [(nid, coord) for nid, coord in nodes.items() if coord[1] == 0],
        key=lambda item: item[1][0]
    )
    base_node_ids = [nid for nid, _ in base_nodes]
    support_pairs = []
    if len(base_node_ids) >= 2:
        support_pairs = [
            (base_node_ids[0], supports[0]),
            (base_node_ids[-1], supports[1]),
        ]

    for nid, condition in support_pairs:
        bx, by = ns[nid]
        if condition == "pinned":
            sz = 12
            canvas.create_polygon(
                bx, by, bx - sz, by + sz, bx + sz, by + sz,
                outline=COLORS["frame_support"], fill="", width=2
            )
            for j in range(-1, 2):
                hx = bx + j * 8
                canvas.create_line(hx - 4, by + sz + 2, hx + 4, by + sz + 8,
                                 fill=COLORS["frame_support"], width=1)
        else:
            sz = 10
            canvas.create_rectangle(
                bx - sz, by, bx + sz, by + sz * 1.5,
                outline=COLORS["frame_support"], fill=COLORS["frame_support"],
                stipple="gray50", width=2
            )

    # UDL load arrows — inject canopy world-coords so arrows render before analysis
    if loads:
        if geom.get("canopies"):
            loads = {**loads, "canopy_geom": geom["canopies"]}
        _draw_loads(canvas, loads, ns, canvas._view_zoom)

    # Dimension annotations (all as draggable labels)
    # Toggled via the HUD DIM button — hides arrows, dimension
    # labels, and pitch annotations as a group.
    if canvas._show_dimensions:
        dim_col = COLORS["fg_dim"]

        # Span — horizontal spine below the column bases, anchored at the bases
        left_base_sx = ns[base_node_ids[0]][0] if base_node_ids else canvas.tx(0, 0)[0]
        right_base_sx = ns[base_node_ids[-1]][0] if len(base_node_ids) >= 2 else canvas.tx(span, 0)[0]
        dim_y = min(ground_sy + 28, h - 20)
        _draw_dim_with_extensions(
            canvas,
            left_base_sx, dim_y, right_base_sx, dim_y,
            (left_base_sx, ground_sy), (right_base_sx, ground_sy),
            "dim_span", f"{span:.1f} m", 0, 12, dim_col)

        # Eave height — vertical spine offset 30 px left of column 1
        dx = max(40, ns[1][0] - 30)
        _draw_dim_with_extensions(
            canvas,
            dx, ns[1][1], dx, ns[2][1],
            (ns[1][0], ns[1][1]), (ns[1][0], ns[2][1]),
            "dim_eave", f"{eave:.1f} m", -8, 0, dim_col, label_anchor="e")

        if roof_type == "gable":
            # Ridge height — vertical spine offset 20 px right of the apex
            dx2 = ns[3][0] + 20
            _draw_dim_with_extensions(
                canvas,
                dx2, ground_sy, dx2, ns[3][1],
                (ns[3][0], ground_sy), (ns[3][0], ns[3][1]),
                "dim_ridge", f"{ridge:.2f} m", 8, 0, dim_col, label_anchor="w")

            # Apex horizontal distance — horizontal spine above the eave
            apex_dim_y = ns[2][1] - 15
            _draw_dim_with_extensions(
                canvas,
                ns[2][0], apex_dim_y, ns[3][0], apex_dim_y,
                (ns[2][0], ns[2][1]), (ns[3][0], ns[3][1]),
                "dim_apex_x", f"{apex_x:.2f} m", 0, -10, dim_col)

            # Left rafter pitch
            mx = (ns[2][0] + ns[3][0]) / 2
            my = (ns[2][1] + ns[3][1]) / 2
            canvas._create_label(
                mx, my - 15,
                f"a1={pitch:.1f}", "pitch_left",
                fill=COLORS["frame_raf"], anchor="s")

            # Right rafter pitch
            mx2 = (ns[3][0] + ns[4][0]) / 2
            my2 = (ns[3][1] + ns[4][1]) / 2
            canvas._create_label(
                mx2, my2 - 15,
                f"a2={pitch2:.1f}", "pitch_right",
                fill=COLORS["frame_raf"], anchor="s")
        else:
            mx = (ns[2][0] + ns[3][0]) / 2
            my = (ns[2][1] + ns[3][1]) / 2
            canvas._create_label(
                mx, my - 15,
                f"{pitch:.1f} deg", "pitch_mono",
                fill=COLORS["frame_raf"], anchor="s")

        # Canopy geometry dimensions — same helper as the main frame dims.
        for _cside, _cpts in geom.get("canopies", {}).items():
            _ax, _ay = _cpts["attach"]
            _tx, _ty = _cpts["tip"]
            _pitch = _cpts.get("pitch_deg", 0.0)
            _proj  = _cpts.get("projection", abs(_tx - _ax))

            _asx, _asy = canvas.tx(_ax, _ay)
            _tsx, _tsy = canvas.tx(_tx, _ty)
            _gbx, _gby = canvas.tx(_ax, 0.0)

            # Attach height — only draw when it differs from the eave height;
            # if equal the existing eave dim already covers it and a duplicate
            # would clutter the canvas.
            if abs(_ay - eave) > 0.05:
                _vx = _gbx - 30 if _cside == "left" else _gbx + 30
                _lbl_dx = -36 if _cside == "left" else 36
                _draw_dim_with_extensions(
                    canvas,
                    _vx, _gby, _vx, _asy,
                    (_gbx, _gby), (_gbx, _asy),
                    f"dim_can_hc_{_cside}",
                    f"{_ay:.2f} m", _lbl_dx, 0, dim_col)

            # Projection — horizontal spine 18 px above the canopy arm
            _hdim_y = min(_asy, _tsy) - 18
            _draw_dim_with_extensions(
                canvas,
                _asx, _hdim_y, _tsx, _hdim_y,
                (_asx, _asy), (_tsx, _tsy),
                f"dim_can_proj_{_cside}",
                f"{_proj:.2f} m", 0, -18, dim_col)

            # Pitch label on arm (no spine — text only, same style as rafter)
            if abs(_pitch) > 0.5:
                canvas._create_label(
                    (_asx + _tsx) / 2, (_asy + _tsy) / 2 + 12,
                    f"{_pitch:.1f} deg", f"dim_can_pitch_{_cside}",
                    fill=COLORS["frame_raf"], anchor="n")

        # Canopy tip clearance dimensions — vertical dashed line from ground to tip.
        # Drawn when topology data is available (after analysis or when diagram
        # carries topology). Red when clearance < 2.1 m, dim otherwise.
        _topo_for_dim = diagram.get("topology") if diagram else None
        if _topo_for_dim is not None:
            for _side in ("left", "right"):
                _tip_node_ids = getattr(_topo_for_dim, "canopy_tip_node_ids", {})
                _tip_nid = _tip_node_ids.get(_side)
                if _tip_nid is None:
                    continue
                _tip = _topo_for_dim.nodes.get(_tip_nid)
                if _tip is None:
                    continue
                _gx, _gy = canvas.tx(_tip.x, 0.0)
                _tip_sx, _tip_sy = canvas.tx(_tip.x, _tip.y)
                _tip_h = _tip.y
                _dim_color = "#e06c75" if _tip_h < 2.1 else dim_col
                canvas.create_line(_gx, _gy, _tip_sx, _tip_sy,
                                   fill=_dim_color, width=1,
                                   dash=(3, 3), tags=("dim_annotation",))
                _anchor = "w" if _side == "right" else "e"
                _offset = 12 if _side == "right" else -12
                canvas._create_label(
                    _gx + _offset, (_gy + _tip_sy) / 2,
                    f"{_tip_h:.2f}m", f"dim_canopy_tip_{_side}",
                    fill=_dim_color, anchor=_anchor)

    # Legend
    ly = 15
    lx = 10
    canvas.create_line(lx, ly, lx + 20, ly, fill=COLORS["frame_col"], width=2)
    canvas.create_text(lx + 25, ly, text="Column", fill=COLORS["fg_dim"],
                     font=FONT_SMALL, anchor="w")
    ly += 16
    canvas.create_line(lx, ly, lx + 20, ly, fill=COLORS["frame_raf"], width=2)
    canvas.create_text(lx + 25, ly, text="Rafter", fill=COLORS["fg_dim"],
                     font=FONT_SMALL, anchor="w")
    if loads:
        ly += 16
        canvas.create_line(lx, ly, lx + 20, ly, fill=canvas.ARROW_COLOR, width=2)
        canvas.create_text(lx + 25, ly, text="Load", fill=COLORS["fg_dim"],
                         font=FONT_SMALL, anchor="w")

    # Diagram overlay — dispatch by type
    if diagram is not None:
        dtype = diagram.get("type")
        if dtype == "R":
            _draw_reactions(canvas, diagram)
        elif diagram.get("data"):
            canvas.draw_force_diagram(diagram, ns)
            dcolor = DIAGRAM_COLORS.get(dtype, "#e06c75")
            ly += 16
            canvas.create_line(lx, ly, lx + 20, ly, fill=dcolor, width=2)
            label_map = {"M": "Moment", "V": "Shear", "N": "Axial", "δ": "Deflection"}
            canvas.create_text(lx + 25, ly, text=label_map.get(dtype, dtype),
                             fill=COLORS["fg_dim"], font=FONT_SMALL, anchor="w")

    # Drag offsets are intentionally NOT pruned here. Keeping the
    # offset for keys that aren't in the current redraw lets overlays
    # (ULS, SLS) and dimensions preserve user-set positions across
    # toggle cycles, and roof-type-specific labels (pitch_right,
    # dim_ridge, ...) keep their positions when the user switches
    # back to the matching roof type. The dict only grows with
    # active user drags, so there's no unbounded accumulation.

    # Resolve label overlaps
    canvas._resolve_overlaps()

    # Axis indicator (bottom-left corner)
    draw_axis_indicator(canvas)

    draw_hud(canvas, DIAGRAM_COLORS)
