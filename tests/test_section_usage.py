"""Tests for analysis.section_usage.compute_section_usage."""

import math

import pytest

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.analysis.section_usage import (
    compute_section_usage, SectionUsage,
)


def _section(name, Ax_mm2=600.0):
    return CFS_Section(
        name=name, library="lib", library_name="FS", group="G",
        Ax=Ax_mm2, J=1e3, Iy=1e5, Iz=1e6,
    )


def test_compute_section_usage_aggregates_lengths_and_mass():
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),
        3: Node(3, 0.0, 4.0),
    }
    members = {
        1: Member(1, 1, 2, 1),  # 1.5 m of "63020"
        2: Member(2, 2, 3, 3),  # 2.5 m of "63020S2"
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )
    sec_lookup = {
        "63020": _section("63020", Ax_mm2=600.0),
        "63020S2": _section("63020S2", Ax_mm2=750.0),
    }
    usage = compute_section_usage(topo, sec_lookup)

    # 7850 kg/m^3 * 1e-6 m^2/mm^2 = 7.85e-3 kg/(m*mm^2)
    expected_mass_63020 = 1.5 * 600.0 * 7.85e-3
    expected_mass_S2 = 2.5 * 750.0 * 7.85e-3

    assert usage["63020"] == SectionUsage(
        section_name="63020",
        length_m=pytest.approx(1.5),
        mass_kg=pytest.approx(expected_mass_63020),
    )
    assert usage["63020S2"] == SectionUsage(
        section_name="63020S2",
        length_m=pytest.approx(2.5),
        mass_kg=pytest.approx(expected_mass_S2),
    )
