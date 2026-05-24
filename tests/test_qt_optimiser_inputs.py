"""Tests for build_optimiser_inputs — composes OptimiserInputs from primitives.
No PySide6 imports — runs headless.
"""
from __future__ import annotations

import pytest

from portal_frame.gui_qt.analysis_runner import build_optimiser_inputs
from portal_frame.io.section_library import load_all_sections
from portal_frame.standards.stiffener_optimiser import OptimiserInputs


@pytest.fixture(scope="module")
def sections():
    return load_all_sections()


def test_build_optimiser_inputs_returns_populated_dataclass(sections):
    col = next(iter(sections))
    raf = next(iter(sections))
    oi = build_optimiser_inputs(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
        dead_load_roof=0.30, dead_load_wall=0.10, live_load_roof=0.25,
    )
    assert isinstance(oi, OptimiserInputs)
    assert oi.column_section_name == col
    assert oi.rafter_section_name == raf
    assert oi.section_library is sections
    assert oi.geometry.span == 20.0
    assert oi.geometry.eave_height == 6.0
    assert oi.loads.dead_load_roof == 0.30
    assert oi.loads.dead_load_wall == 0.10
    assert oi.loads.live_load_roof == 0.25


def test_build_optimiser_inputs_effective_lengths_match_app_fallback(sections):
    col = next(iter(sections))
    raf = next(iter(sections))
    oi = build_optimiser_inputs(
        span=20.0, eave_height=7.5, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
    )
    # Mirror the existing app.py design-check fallback.
    assert oi.L_col == 7.5
    assert oi.L_raf == 1.5


def test_build_optimiser_inputs_threads_sls_ratios(sections):
    col = next(iter(sections))
    raf = next(iter(sections))
    oi = build_optimiser_inputs(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
        sls_apex_ratio_wind=200, sls_apex_ratio_eq=400,
        sls_drift_ratio_wind=180, sls_drift_ratio_eq=360,
    )
    assert oi.sls_apex_ratio_wind == 200
    assert oi.sls_apex_ratio_eq == 400
    assert oi.sls_drift_ratio_wind == 180
    assert oi.sls_drift_ratio_eq == 360


def test_build_optimiser_inputs_threads_supports(sections):
    from portal_frame.models.supports import SupportCondition
    col = next(iter(sections))
    raf = next(iter(sections))
    sup = SupportCondition(left_base="fixed", right_base="fixed")
    oi = build_optimiser_inputs(
        span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
        column_section_name=col, rafter_section_name=raf, sections=sections,
        supports=sup,
    )
    assert oi.supports is sup


def test_build_optimiser_inputs_invalid_section_raises(sections):
    raf = next(iter(sections))
    with pytest.raises(KeyError):
        build_optimiser_inputs(
            span=20.0, eave_height=6.0, roof_pitch=10.0, bay_spacing=6.0,
            column_section_name="NOT_A_SECTION",
            rafter_section_name=raf, sections=sections,
        )
