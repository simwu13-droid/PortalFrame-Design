"""SpaceGass SECTIONS block emits one row per unique name in topology."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member, PortalFrameGeometry,
)
from portal_frame.models.stiffeners import StiffenerLayout, StiffenerSegment
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.io.section_library import load_all_sections, get_section
from portal_frame.io.spacegass_writer import SpaceGassWriter


def test_sections_block_lists_every_unique_name():
    library = load_all_sections()
    col = get_section("63020N", library)
    raf = get_section("63020N", library)

    g = PortalFrameGeometry(
        span=10.0, eave_height=4.0, roof_pitch=5.0, bay_spacing=6.0,
    )
    g.column_stiffeners = StiffenerLayout(
        base_section="63020N",
        segments=[
            StiffenerSegment(1.5, "63020S2"),
            StiffenerSegment(2.5, "63020N"),
        ],
    )
    topo = g.to_topology_with_sections(col.name, raf.name)

    writer = SpaceGassWriter(
        topology=topo,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        loads=LoadInput(
            dead_load_roof=0.15, dead_load_wall=0.10, live_load_roof=0.25,
            wind_cases=[], include_self_weight=True,
        ),
        span=g.span, eave_height=g.eave_height,
        roof_pitch=g.roof_pitch, bay_spacing=g.bay_spacing,
    )

    sections_block = writer._sections()
    assert '"63020N"' in sections_block
    assert '"63020S2"' in sections_block
    # Count data lines (not the SECTIONS header)
    lines = [ln for ln in sections_block.splitlines()
             if ln and not ln.startswith("SECTIONS")]
    # Expect exactly len(section_assignments) data lines
    assert len(lines) == len(topo.section_assignments)
