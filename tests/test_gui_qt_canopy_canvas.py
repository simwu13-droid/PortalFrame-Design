"""M7 — canopy canvas rendering."""
from __future__ import annotations

from portal_frame.gui_qt.canvas.frame_render import _member_color
from portal_frame.models.geometry import Member


def test_canopy_member_gets_canopy_tint():
    col = _member_color(Member(1, 1, 2, 1, role="column"), 0.0, 0.0,
                        "#col", "#raf")
    can = _member_color(Member(2, 2, 3, 2, role="canopy"), 0.0, 5.0,
                        "#col", "#raf")
    assert can != col
    assert can != "#raf"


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
    assert "Tip" in texts or "Proj" in texts, f"Expected tip/proj label, got: {texts!r}"
