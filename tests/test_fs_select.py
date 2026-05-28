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
