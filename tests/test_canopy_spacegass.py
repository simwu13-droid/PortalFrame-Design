"""Tests for SpaceGass export with canopy topology."""
import io
from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.io.section_library import load_all_sections, get_section
from portal_frame.io.spacegass_writer import SpaceGassWriter


def test_canopy_header_comment():
    """Verify canopy parameters appear in SpaceGass header comment."""
    library = load_all_sections()
    col = get_section("63020N", library)
    raf = get_section("63020N", library)

    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)

    topo = geom.to_topology_with_sections(col.name, raf.name)

    writer = SpaceGassWriter(
        topology=topo,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        loads=LoadInput(wind_cases=[], include_self_weight=False),
        span=geom.span,
        eave_height=geom.eave_height,
        roof_pitch=geom.roof_pitch,
        bay_spacing=geom.bay_spacing,
        geometry=geom,  # Pass geometry to writer
    )

    content = writer.write()

    # Verify canopy appears in header
    assert "Canopy" in content or "canopy" in content.lower(), \
        "Canopy info should appear in SpaceGass header"
    assert "4.50" in content or "4.5" in content, \
        "Canopy attach height should appear in header"


def test_canopy_disabled_header_comment():
    """Verify disabled canopy status is noted."""
    library = load_all_sections()
    col = get_section("63020N", library)
    raf = get_section("63020N", library)

    cfg = CanopyConfig(enabled=False)
    geom = PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)

    topo = geom.to_topology_with_sections(col.name, raf.name)

    writer = SpaceGassWriter(
        topology=topo,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        loads=LoadInput(wind_cases=[], include_self_weight=False),
        span=geom.span,
        eave_height=geom.eave_height,
        roof_pitch=geom.roof_pitch,
        bay_spacing=geom.bay_spacing,
        geometry=geom,
    )

    content = writer.write()

    # Should mention canopy left (even if disabled)
    assert "Canopy" in content or "canopy" in content.lower()


def test_output_has_nodes_and_members():
    """Verify basic topology sections are present."""
    library = load_all_sections()
    col = get_section("63020N", library)
    raf = get_section("63020N", library)

    cfg = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                       pitch_deg=5.0, section_name="63020N")
    geom = PortalFrameGeometry(
        span=12.0, eave_height=4.5, roof_pitch=5.0, bay_spacing=6.0,
        canopy_left=cfg)

    topo = geom.to_topology_with_sections(col.name, raf.name)

    writer = SpaceGassWriter(
        topology=topo,
        column_section=col,
        rafter_section=raf,
        supports=SupportCondition(left_base="pinned", right_base="pinned"),
        loads=LoadInput(wind_cases=[], include_self_weight=False),
        span=geom.span,
        eave_height=geom.eave_height,
        roof_pitch=geom.roof_pitch,
        bay_spacing=geom.bay_spacing,
        geometry=geom,
    )

    content = writer.write()

    assert "NODES" in content
    assert "MEMBERS" in content
