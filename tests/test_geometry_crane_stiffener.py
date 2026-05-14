"""Crane bracket inside a stiffened column must inherit the parent section."""

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment


def test_bracket_inside_stiffener_segment_inherits_section():
    """Column: base 'A' for 2m, then 'B' for 4m. Rail height 3m falls in the
    upper 'B' segment. Both sub-members straddling the bracket node must
    have the section assigned to 'B', NOT the default column section."""
    geom = PortalFrameGeometry(
        span=12.0, eave_height=6.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
        column_stiffeners=StiffenerLayout(
            base_section="A",
            segments=[
                StiffenerSegment(2.0, "A"),
                StiffenerSegment(4.0, "B"),
            ],
        ),
        mirror_columns=True,
        crane_rail_height=3.0,
    )
    topo = geom.to_topology_with_sections("A", "RAFTER")

    # Find left-column sub-members that touch the bracket node (y=3.0).
    # There must be exactly two: 2.0→3.0m segment ("B") and 3.0→6.0m segment ("B").
    bracket_y = 3.0
    left_col_touching = []
    for m in topo.members.values():
        n1 = topo.nodes[m.node_start]
        n2 = topo.nodes[m.node_end]
        if not (abs(n1.x) < 1e-6 and abs(n2.x) < 1e-6):
            continue  # not the left column (x=0)
        if abs(n1.y - bracket_y) < 1e-6 or abs(n2.y - bracket_y) < 1e-6:
            left_col_touching.append(m)

    assert len(left_col_touching) == 2, (
        f"expected 2 left-column sub-members at bracket y={bracket_y}, "
        f"got {len(left_col_touching)}"
    )
    for m in left_col_touching:
        name = topo.section_assignments[m.section_id]
        assert name == "B", (
            f"member {m.id} between y={topo.nodes[m.node_start].y:.2f} and "
            f"y={topo.nodes[m.node_end].y:.2f} has section '{name}', expected 'B'"
        )


def test_bracket_below_stiffener_boundary_inherits_lower_section():
    """Rail height 1.5 m falls in the lower 'A' segment (0–2 m).
    Both bracket-adjacent sub-members must have section 'A'."""
    geom = PortalFrameGeometry(
        span=12.0, eave_height=6.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
        column_stiffeners=StiffenerLayout(
            base_section="A",
            segments=[
                StiffenerSegment(2.0, "A"),
                StiffenerSegment(4.0, "B"),
            ],
        ),
        mirror_columns=True,
        crane_rail_height=1.5,
    )
    topo = geom.to_topology_with_sections("A", "RAFTER")

    bracket_y = 1.5
    left_col_touching = [
        m for m in topo.members.values()
        if abs(topo.nodes[m.node_start].x) < 1e-6
        and abs(topo.nodes[m.node_end].x) < 1e-6
        and (abs(topo.nodes[m.node_start].y - bracket_y) < 1e-6
             or abs(topo.nodes[m.node_end].y - bracket_y) < 1e-6)
    ]
    assert len(left_col_touching) == 2
    for m in left_col_touching:
        assert topo.section_assignments[m.section_id] == "A"
