"""Tests for FrameTopology.section_assignments map."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)


def test_section_assignments_defaults_to_none():
    topo = FrameTopology(
        nodes={1: Node(1, 0, 0)},
        members={},
    )
    assert topo.section_assignments is None


def test_section_assignments_can_be_set():
    topo = FrameTopology(
        nodes={1: Node(1, 0, 0)},
        members={},
        section_assignments={1: "63020", 2: "63020"},
    )
    assert topo.section_assignments == {1: "63020", 2: "63020"}
