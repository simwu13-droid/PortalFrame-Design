"""Tests for gui_qt.analysis_runner — pure-data analysis pipeline.
No PySide6 imports — runs headless.
"""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.analysis_runner import build_request, run_pynite_analysis
from portal_frame.io.section_library import load_all_sections


@pytest.fixture(scope="module")
def sections():
    return load_all_sections()


def test_build_request_returns_analysis_request(sections):
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0,
        eave_height=6.0,
        roof_pitch=10.0,
        bay_spacing=6.0,
        column_section_name=col_name,
        rafter_section_name=raf_name,
        sections=sections,
    )
    assert req.span == 20.0
    assert req.eave_height == 6.0
    assert req.roof_pitch == 10.0
    assert req.bay_spacing == 6.0
    assert req.column_section.name == col_name
    assert req.rafter_section.name == raf_name
    assert len(req.topology.nodes) >= 5
    assert len(req.topology.members) >= 4


def test_run_pynite_analysis_produces_reactions(sections):
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col_name, rafter_section_name=raf_name,
        sections=sections,
    )
    output = run_pynite_analysis(req)
    # At least one case should be in results with reactions
    assert len(output.case_results) > 0
    first_case = next(iter(output.case_results))
    g = output.case_results[first_case]
    assert len(g.reactions) >= 2


def test_build_request_invalid_section_raises(sections):
    with pytest.raises(KeyError):
        build_request(
            span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
            column_section_name="NOT_A_SECTION",
            rafter_section_name=next(iter(sections)),
            sections=sections,
        )


def test_build_request_load_input_uses_supplied_loads(sections):
    col = next(iter(sections)); raf = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf,
        sections=sections,
        dead_load_roof=0.40, dead_load_wall=0.15, live_load_roof=0.50,
    )
    assert req.load_input.dead_load_roof == 0.40
    assert req.load_input.dead_load_wall == 0.15
    assert req.load_input.live_load_roof == 0.50


def test_build_request_accepts_wind_cases():
    from portal_frame.models.loads import WindCase
    from portal_frame.gui_qt.analysis_runner import build_request
    from portal_frame.io.section_library import load_all_sections

    sections = load_all_sections()
    wc = WindCase(name="W1", description="test", direction="crosswind_LR",
                  envelope="max_uplift", is_crosswind=False,
                  left_wall=0.3, right_wall=-0.2,
                  left_rafter=-0.4, right_rafter=-0.4)
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=next(iter(sections)),
        rafter_section_name=next(iter(sections)),
        sections=sections,
        wind_cases=[wc],
    )
    assert req.load_input.wind_cases == [wc]


def test_build_request_threads_earthquake_into_load_input(sections):
    from portal_frame.models.loads import EarthquakeInputs
    eq = EarthquakeInputs(Z=0.40, soil_class="C", mu=1.25, Sp=0.925)
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col_name,
        rafter_section_name=raf_name,
        sections=sections,
        earthquake=eq,
    )
    assert req.load_input.earthquake is eq


def test_build_request_threads_crane_into_load_input(sections):
    from portal_frame.models.crane import CraneInputs
    crane = CraneInputs(rail_height=4.0, dead_left=12.0, dead_right=12.0)
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col_name,
        rafter_section_name=raf_name,
        sections=sections,
        crane=crane,
    )
    assert req.load_input.crane is crane


def test_build_request_defaults_earthquake_and_crane_to_none(sections):
    col_name = next(iter(sections))
    raf_name = next(iter(sections))
    req = build_request(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col_name,
        rafter_section_name=raf_name,
        sections=sections,
    )
    assert req.load_input.earthquake is None
    assert req.load_input.crane is None
