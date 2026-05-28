"""Tidy = sort segments by `from`, clamp into [0, total_length] contiguously,
force last segment's `to` to total_length. Pure function; no Qt.
"""
import math

from portal_frame.gui_qt.widgets.stiffener_editor import tidy_segments


def test_tidy_clamps_to_total_length():
    raw = [{"from": 0.0, "to": 5.0, "sectionId": "A"}]
    out = tidy_segments(raw, total_length=4.0)
    assert out[-1]["to"] == 4.0


def test_tidy_sorts_by_from():
    raw = [
        {"from": 3.0, "to": 5.0, "sectionId": "B"},
        {"from": 0.0, "to": 3.0, "sectionId": "A"},
    ]
    out = tidy_segments(raw, total_length=5.0)
    assert [s["sectionId"] for s in out] == ["A", "B"]


def test_tidy_makes_segments_contiguous():
    # Gaps are closed by extending the earlier segment's `to`.
    raw = [
        {"from": 0.0, "to": 2.0, "sectionId": "A"},
        {"from": 3.0, "to": 5.0, "sectionId": "B"},
    ]
    out = tidy_segments(raw, total_length=5.0)
    assert out[0]["to"] == out[1]["from"]
    assert out[-1]["to"] == 5.0


def test_tidy_handles_overlapping_segments():
    raw = [
        {"from": 0.0, "to": 3.0, "sectionId": "A"},
        {"from": 1.0, "to": 4.0, "sectionId": "B"},
    ]
    out = tidy_segments(raw, total_length=4.0)
    # Second segment cursor pushed to first's `to`
    assert out[1]["from"] >= out[0]["to"]


def test_tidy_empty_returns_empty():
    assert tidy_segments([], total_length=5.0) == []
