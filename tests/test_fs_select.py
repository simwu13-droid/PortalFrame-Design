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
