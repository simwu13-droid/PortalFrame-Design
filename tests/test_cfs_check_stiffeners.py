"""Per-sub-member capacity check uses section_assignments + member-level Le."""

from portal_frame.models.geometry import (
    FrameTopology, Node, Member,
)
from portal_frame.models.sections import CFS_Section
from portal_frame.analysis.results import (
    CaseResult, MemberResult, MemberStationResult,
    NodeResult, ReactionResult,
)
from portal_frame.standards.cfs_check import check_all_members


def _stub_section(name, Ax=600.0, Iz=1e6):
    return CFS_Section(
        name=name, library="lib", library_name="FS", group="G",
        Ax=Ax, J=1e3, Iy=1e5, Iz=Iz,
    )


def test_check_all_members_per_subsegment():
    # Topology: 1 column split into 2 sub-members + 1 rafter, all with distinct section_ids.
    nodes = {
        1: Node(1, 0.0, 0.0),
        2: Node(2, 0.0, 1.5),  # mid-column node
        3: Node(3, 0.0, 4.0),  # knee
        4: Node(4, 5.0, 4.4),  # apex
    }
    members = {
        1: Member(1, 1, 2, 1),  # base column segment (63020)
        2: Member(2, 2, 3, 3),  # upper column segment (63020S2)
        3: Member(3, 3, 4, 2),  # rafter (63020)
    }
    topo = FrameTopology(
        nodes=nodes, members=members,
        section_assignments={1: "63020", 2: "63020", 3: "63020S2"},
    )

    # Build dummy envelope curves with one station each
    def stations():
        return [MemberStationResult(
            position=0.0, position_pct=0.0, axial=0.0, shear=0.0, moment=0.0,
        )]

    max_cr = CaseResult(
        case_name="ULS-1",
        members={
            mid: MemberResult(member_id=mid, stations=stations())
            for mid in members
        },
        deflections={},
        reactions={},
    )
    min_cr = CaseResult(
        case_name="ULS-1",
        members={
            mid: MemberResult(member_id=mid, stations=stations())
            for mid in members
        },
        deflections={},
        reactions={},
    )

    col_sec = _stub_section("63020")
    raf_sec = _stub_section("63020")

    checks = check_all_members(
        topology=topo,
        envelope_curves=(max_cr, min_cr),
        column_section=col_sec,
        rafter_section=raf_sec,
        L_col=4.0,
        L_raf=5.5,
    )

    by_id = {c.member_id: c for c in checks}
    # Base column segment (section_id=1): name should be "63020"
    assert by_id[1].section_name == "63020"
    # Upper column segment (section_id=3): name should be "63020S2"
    assert by_id[2].section_name == "63020S2"
    # Column sub-members clamp L_eff to their geometric length:
    # Member 1 spans 0.0→1.5 m, so L_eff = min(4.0, 1.5) = 1.5
    assert by_id[1].L_eff == 1.5
    # Member 2 spans 1.5→4.0 m (length 2.5), so L_eff = min(4.0, 2.5) = 2.5
    assert by_id[2].L_eff == 2.5
    # Rafter spans ~5.39 m, so L_eff = min(5.5, 5.39) ≈ 5.39
    import math
    assert math.isclose(by_id[3].L_eff, math.hypot(5.0, 0.4), abs_tol=1e-6)
