"""find_lightest_layout: integrated search returns the minimum-mass passing pair."""

from portal_frame.io.section_library import load_all_sections
from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.models.loads import LoadInput
from portal_frame.models.supports import SupportCondition
from portal_frame.standards.stiffener_optimiser import (
    OptimiserInputs, find_lightest_layout,
)


def _inputs():
    from portal_frame.models.supports import SupportCondition
    geom = PortalFrameGeometry(
        span=12.0, eave_height=5.0, roof_pitch=10.0,
        bay_spacing=6.0, roof_type="gable",
    )
    loads = LoadInput(
        dead_load_roof=0.15, dead_load_wall=0.10, live_load_roof=0.25,
        wind_cases=[],
        include_self_weight=True,
        ws_factor=0.75,
        earthquake=None,
        crane=None,
    )
    return OptimiserInputs(
        geometry=geom,
        loads=loads,
        supports=SupportCondition(
            left_base="pinned", right_base="pinned",
            fixity_percent=0.0, sls_partial_only=True,
        ),
        column_section_name="63020S2",
        rafter_section_name="63020S2",
        section_library=load_all_sections(),
        L_col=1.5,
        L_raf=1.5,
    )


def test_search_returns_a_passing_layout_and_records_mass():
    inputs = _inputs()
    result = find_lightest_layout(
        inputs,
        column_family=["63020S2", "63020N"],
        rafter_family=["63020S2"],
        column_max_segments=2,
        rafter_max_segments=1,
        snap_m=1.0,
    )
    assert result is not None
    assert result.mass_kg > 0
    assert result.column_layout is None or len(result.column_layout.segments) >= 1
    assert result.rafter_layout is None or len(result.rafter_layout.segments) >= 1


def test_search_progress_callback_receives_increasing_progress():
    inputs = _inputs()
    seen = []
    def _cb(done, total):
        seen.append((done, total))
        return True
    find_lightest_layout(
        inputs,
        column_family=["63020S2"],
        rafter_family=["63020S2"],
        column_max_segments=1,
        rafter_max_segments=1,
        snap_m=1.0,
        progress=_cb,
    )
    assert seen, "progress callback should be invoked"
    # Search short-circuits on the first passing (lightest) candidate, so
    # done may be less than total — but done/total should be monotonic.
    for (d1, t1), (d2, t2) in zip(seen, seen[1:]):
        assert t1 == t2
        assert d2 >= d1
    assert seen[-1][0] <= seen[-1][1]


def test_search_cancels_when_callback_returns_false():
    # Use a frame that the unstiffened section cannot pass so the search
    # actually has to iterate past the first (lightest) candidate.
    geom = PortalFrameGeometry(
        span=30.0, eave_height=8.0, roof_pitch=5.0,
        bay_spacing=6.0, roof_type="gable",
    )
    loads = LoadInput(
        dead_load_roof=0.5, dead_load_wall=0.3, live_load_roof=1.5,
        wind_cases=[], include_self_weight=True, ws_factor=0.75,
        earthquake=None, crane=None,
    )
    inputs = OptimiserInputs(
        geometry=geom, loads=loads,
        supports=SupportCondition(
            left_base="pinned", right_base="pinned",
            fixity_percent=0.0, sls_partial_only=True,
        ),
        column_section_name="63020S2",
        rafter_section_name="63020S2",
        section_library=load_all_sections(),
        L_col=2.0, L_raf=2.0,
    )
    calls = {"n": 0}
    def _cb(done, total):
        calls["n"] += 1
        return calls["n"] < 2
    find_lightest_layout(
        inputs,
        column_family=["63020S2", "63020N"],
        rafter_family=["63020S2", "63020N"],
        column_max_segments=2,
        rafter_max_segments=2,
        snap_m=1.0,
        progress=_cb,
    )
    assert calls["n"] == 2
