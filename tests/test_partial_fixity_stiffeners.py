"""Partial base fixity uses the smallest-Iz section in a stiffened column."""

import pytest

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.solvers.base import AnalysisRequest
from portal_frame.solvers.pynite_solver import PyNiteSolver


def _section(name, Iz):
    return CFS_Section(
        name=name, library="lib", library_name="FS", group="G",
        Ax=600.0, J=1e3, Iy=1e5, Iz=Iz,
    )


def test_ktheta_uses_smallest_Iz_in_column_stack():
    # Column with two sub-members: 63020 (base) and 63020S2 (upper)
    Iz_base = 1.0e6
    Iz_S2 = 5.0e6
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),
        3: Node(3, 0.0, 3.0),  # eave/knee
        4: Node(4, 5.0, 3.4),  # apex
        5: Node(5, 10.0, 3.0),
        6: Node(6, 10.0, 0.0),
    }
    members = {
        1: Member(1, 1, 2, 1),  # base column segment (63020)
        2: Member(2, 2, 3, 3),  # upper column segment (63020S2)
        3: Member(3, 3, 4, 2),  # rafter
        4: Member(4, 4, 5, 2),
        5: Member(5, 5, 6, 1),
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )

    base_sec = _section("63020", Iz_base)
    raf_sec = _section("63020", Iz_base)

    req = AnalysisRequest(
        topology=topo,
        column_section=base_sec,
        rafter_section=raf_sec,
        supports=SupportCondition(
            left_base="partial", right_base="partial",
            fixity_percent=50.0,
        ),
        load_input=LoadInput(
            dead_load_roof=0.0, dead_load_wall=0.0, live_load_roof=0.0,
            wind_cases=[], include_self_weight=False,
        ),
        span=10.0, eave_height=3.0, roof_pitch=5.0, bay_spacing=6.0,
    )

    solver = PyNiteSolver()
    solver._request = req

    base_node = nodes[1]
    k_theta = solver._compute_partial_ktheta(base_node)

    # Expected: alpha=0.5, E=200e6 kN/m^2, Iz=Iz_base * 1e-12 m^4, L=3.0
    expected = 0.5 * 4.0 * 200e6 * (Iz_base * 1e-12) / 3.0
    assert k_theta == pytest.approx(expected, rel=1e-9)


def test_ktheta_picks_smallest_when_S2_exists_in_stack():
    """If the column stack has a stiffener variant with larger Iz, use the smaller."""
    Iz_base = 1.0e6
    Iz_S2 = 5.0e6
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),
        3: Node(3, 0.0, 3.0),
        4: Node(4, 5.0, 3.4),
        5: Node(5, 10.0, 3.0),
        6: Node(6, 10.0, 0.0),
    }
    members = {
        # Base segment is the *stronger* one — solver should still pick the
        # weaker (63020) for kθ when present anywhere in the column stack.
        1: Member(1, 1, 2, 3),  # base segment (63020S2, larger Iz)
        2: Member(2, 2, 3, 1),  # upper segment (63020, smaller Iz)
        3: Member(3, 3, 4, 2),
        4: Member(4, 4, 5, 2),
        5: Member(5, 5, 6, 1),
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )

    base_sec_strong = _section("63020S2", Iz_S2)
    raf_sec = _section("63020", Iz_base)
    req = AnalysisRequest(
        topology=topo,
        column_section=base_sec_strong,
        rafter_section=raf_sec,
        supports=SupportCondition(
            left_base="partial", right_base="partial", fixity_percent=50.0,
        ),
        load_input=LoadInput(
            dead_load_roof=0.0, dead_load_wall=0.0, live_load_roof=0.0,
            wind_cases=[], include_self_weight=False,
        ),
        span=10.0, eave_height=3.0, roof_pitch=5.0, bay_spacing=6.0,
    )

    solver = PyNiteSolver()
    solver._request = req
    base_node = nodes[1]
    k_theta = solver._compute_partial_ktheta(base_node)

    # Smallest Iz in the column stack is Iz_base (63020), not Iz_S2.
    expected = 0.5 * 4.0 * 200e6 * (Iz_base * 1e-12) / 3.0
    assert k_theta == pytest.approx(expected, rel=1e-9)
