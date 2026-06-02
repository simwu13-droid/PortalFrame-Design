"""Tests for FsSelect — custom dropdown primitive."""
from portal_frame.gui_qt.widgets.fs.select import FsSelect


def test_fs_select_emits_value_on_click(qapp):
    sel = FsSelect(value="A", options=["A", "B", "C"])
    captured = []
    sel.value_changed.connect(captured.append)
    sel.set_value("B")
    assert captured == ["B"]
    assert sel.value() == "B"


def test_fs_select_handles_string_or_dict_options(qapp):
    # Plain strings
    a = FsSelect(value="x", options=["x", "y"])
    assert a.value() == "x"
    # Rich options with detail meta
    b = FsSelect(value="x", options=[{"value": "x", "label": "X label", "detail": "meta"}])
    assert b.value() == "x"


def test_fs_select_open_pick_close_lifecycle(qapp):
    sel = FsSelect(value="A", options=["A", "B", "C"])
    captured = []
    sel.value_changed.connect(captured.append)
    sel._toggle()                  # open
    assert sel._panel is not None
    assert sel._panel.isVisible()
    sel._pick("C")                 # selecting closes the panel
    assert sel._panel is None
    assert captured == ["C"]
    # Reopening works (regression check for orphan-reference bug)
    sel._toggle()
    assert sel._panel is not None
    sel._close_panel()
    assert sel._panel is None


def test_fs_select_set_options_drops_unknown_value(qapp):
    sel = FsSelect(value="A", options=["A", "B"])
    sel.set_options(["X", "Y"], keep_value=False)
    assert sel.value() == "X"


class _FakeWheel:
    """Duck-typed stand-in for QWheelEvent (avoids fragile event construction)."""

    def __init__(self, dy: int) -> None:
        self._dy = dy

    def angleDelta(self):  # noqa: N802 — Qt API shape
        dy = self._dy

        class _D:
            def y(self_inner):  # noqa: N805
                return dy
        return _D()

    def accept(self) -> None:
        pass


def test_fs_select_wheel_cycles_value_when_closed(qapp):
    sel = FsSelect(value="B", options=["A", "B", "C"])
    captured = []
    sel.value_changed.connect(captured.append)
    sel.wheelEvent(_FakeWheel(120))    # wheel up → previous
    assert sel.value() == "A"
    sel.wheelEvent(_FakeWheel(-120))   # wheel down → next
    sel.wheelEvent(_FakeWheel(-120))   # → next
    assert sel.value() == "C"
    sel.wheelEvent(_FakeWheel(-120))   # clamp at end (no change/emit)
    assert sel.value() == "C"
    assert captured == ["A", "B", "C"]


def test_fs_select_type_to_filter_narrows_rows(qapp):
    sel = FsSelect(value="63020N",
                   options=["63020N", "63020S1", "50020", "270115"])
    sel._toggle()                      # open panel
    sel._apply_filter("500")
    assert [r["value"] for r in sel._visible_rows] == ["50020"]
    sel._apply_filter("63020")
    assert [r["value"] for r in sel._visible_rows] == ["63020N", "63020S1"]
    sel._close_panel()


def test_fs_select_keyboard_nav_commits_highlight(qapp):
    sel = FsSelect(value="A", options=["A", "B", "C"])
    captured = []
    sel.value_changed.connect(captured.append)
    sel._toggle()                      # open
    sel._apply_filter("")              # all visible, highlight on current "A"
    sel._move_highlight(1)             # → B
    sel._move_highlight(1)             # → C
    sel._commit_highlight()            # Enter picks C and closes
    assert sel.value() == "C"
    assert sel._panel is None
    assert captured == ["C"]
