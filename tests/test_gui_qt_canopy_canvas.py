"""M7 — canopy canvas rendering."""
from __future__ import annotations

from portal_frame.gui_qt.canvas.frame_render import _member_color
from portal_frame.gui_qt.section_colors import color_for_section


def test_member_color_is_section_based():
    # Colour is driven purely by section name — role no longer matters.
    # Same section ⇒ same colour (a column and a canopy sharing a section
    # look identical); different sections ⇒ different colours.
    same_a = _member_color("63020N")
    same_b = _member_color("63020N")
    assert same_a == same_b == color_for_section("63020N")

    other = _member_color("270115")
    assert other != same_a
    assert other == color_for_section("270115")

    # No resolvable section → neutral fallback (not a crash).
    assert _member_color("") != same_a


def test_canopy_member_ids_helper():
    from portal_frame.gui_qt.canvas.load_arrows_geometry import _canopy_member_ids
    from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig

    geom = PortalFrameGeometry(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        roof_pitch_2=10.0, bay_spacing=6.0, roof_type="gable",
        canopy_left=CanopyConfig(enabled=True, attach_height=6.0,
                                 projection=2.4, section_name="S1"),
    )
    topo = geom.to_topology_with_sections("S1", "S1")
    assert len(_canopy_member_ids(topo)) == 1


def test_gravity_arrows_include_canopy_member(qtbot):
    from portal_frame.gui_qt.canvas.load_arrows import build_gravity_arrows_grouped
    from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig

    geom = PortalFrameGeometry(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        roof_pitch_2=10.0, bay_spacing=6.0, roof_type="gable",
        canopy_left=CanopyConfig(enabled=True, attach_height=6.0,
                                 projection=2.4, section_name="S1"),
    )
    topo = geom.to_topology_with_sections("S1", "S1")
    arrows, _ = build_gravity_arrows_grouped(
        topology=topo,
        dead_load_roof=0.20,
        dead_load_wall=0.10,
        live_load_roof=0.25,
        bay_spacing=6.0,
        case_name="G",
    )
    # Gravity arrows must include some that are positioned on the canopy member
    has_canopy_arrow = any(
        abs(a.position[1] - 6.0) < 0.01  # canopy attaches at y=6 (eave height)
        or a.position[0] < 0  # canopy tip is to the left of x=0
        for a in arrows
    )
    assert has_canopy_arrow, "Expected at least one arrow on the canopy member"


def test_canopy_dimension_labels_present():
    """draw_dimensions emits a tip-height label for an enabled canopy (no Qt required)."""
    import pyvista as pv
    from unittest.mock import MagicMock
    from portal_frame.gui_qt.canvas.dimensions import draw_dimensions
    from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig

    geom = PortalFrameGeometry(
        span=20.0, eave_height=6.0, roof_pitch=10.0, roof_pitch_2=10.0,
        bay_spacing=6.0, roof_type="gable",
        canopy_left=CanopyConfig(enabled=True, attach_height=6.0,
                                 projection=2.4, section_name="S1"),
    )
    topo = geom.to_topology_with_sections("S1", "S1")
    plotter = MagicMock()
    plotter.renderer.actors = {}
    plotter.add_mesh = lambda *a, **k: None
    plotter.width.return_value = 1  # triggers early-return in reposition()
    plotter.height.return_value = 1
    # Mock WorldAnchoredLabel creation by making parent a real QWidget
    from PySide6.QtWidgets import QApplication, QWidget
    import sys
    app = QApplication.instance() or QApplication(sys.argv)
    parent = QWidget()
    labels = draw_dimensions(plotter, parent, topo,
                             {"span": 20.0, "eave_height": 6.0,
                              "roof_pitch": 10.0}, visible=True)
    texts = " ".join(lbl.text() for lbl in labels)
    parent.deleteLater()
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()
    assert "Tip" in texts, f"Expected tip label, got: {texts!r}"
    assert "Proj" in texts, f"Expected proj label, got: {texts!r}"


def test_canopy_tip_label_red_when_low_clearance():
    """Tip height < 2.1 m → red label styling (#e06c75)."""
    import sys
    from unittest.mock import MagicMock
    from portal_frame.gui_qt.canvas.dimensions import draw_dimensions
    from portal_frame.models.geometry import PortalFrameGeometry, CanopyConfig
    from PySide6.QtWidgets import QApplication, QWidget

    # pitch_deg = 20 and attach_height = 2.0 gives tip_y ≈ 1.13 m (< 2.1)
    geom = PortalFrameGeometry(
        span=20.0, eave_height=6.0, roof_pitch=10.0, roof_pitch_2=10.0,
        bay_spacing=6.0, roof_type="gable",
        canopy_left=CanopyConfig(enabled=True, attach_height=2.0,
                                 projection=2.4, pitch_deg=20.0,
                                 section_name="S1"),
    )
    topo = geom.to_topology_with_sections("S1", "S1")
    plotter = MagicMock()
    plotter.renderer.actors = {}
    plotter.add_mesh = lambda *a, **k: None
    plotter.width.return_value = 1  # triggers early-return in reposition()
    plotter.height.return_value = 1
    _app = QApplication.instance() or QApplication(sys.argv)
    parent = QWidget()
    labels = draw_dimensions(plotter, parent, topo,
                             {"span": 20.0, "eave_height": 6.0,
                              "roof_pitch": 10.0}, visible=True)
    # Find the tip label and check it has the red warning colour
    tip_labels = [lbl for lbl in labels if "Tip" in lbl.text()]
    parent.deleteLater()
    for lbl in labels:
        lbl.cleanup()
        lbl.deleteLater()
    assert tip_labels, "Expected at least one tip label"
    assert any("#e06c75" in lbl.styleSheet() for lbl in tip_labels), \
        "Expected red warning colour for low-clearance tip height"
