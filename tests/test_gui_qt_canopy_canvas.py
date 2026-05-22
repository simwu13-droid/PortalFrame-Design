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
