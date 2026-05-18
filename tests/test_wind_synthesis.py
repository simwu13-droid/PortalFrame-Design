"""Parity tests for the pure wind-synthesis function."""
from __future__ import annotations

import pytest

from portal_frame.models.geometry import PortalFrameGeometry
from portal_frame.standards.wind_nzs1170_2 import get_surface_coefficients
from portal_frame.standards.wind_synthesis import synthesise_wind_cases


def _baseline_geometry():
    return PortalFrameGeometry(
        span=20.0, eave_height=6.0,
        roof_pitch=10.0, roof_pitch_2=10.0,
        bay_spacing=6.0,
    )


def test_synthesis_returns_eight_cases():
    geom = _baseline_geometry()
    sd = get_surface_coefficients(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        building_depth=30.0, windward_wall_cpe=0.7,
        roof_type="gable", roof_pitch_2=10.0,
    )
    params = {"qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
              "cpi_uplift": 0.2, "cpi_downward": -0.3}
    cases = synthesise_wind_cases(
        geometry=geom, params=params, surface_data=sd,
        roof_edits={}, active_case=None,
        building_length=30.0, roof_type="gable",
        canopy_left=None, canopy_right=None,
        canopy_cpn_table={},
    )
    assert len(cases) == 8
    names = [c.name for c in cases]
    assert names == [f"W{i}" for i in range(1, 9)]


def test_synthesis_crosswind_w1_uplift_walls_match_cfig():
    """W1: L-R uplift -> windward wall Wu = cfig(0.7, +0.2, 0.8, 1.0) * 1.2."""
    geom = _baseline_geometry()
    sd = get_surface_coefficients(
        span=20.0, eave_height=6.0, roof_pitch=10.0,
        building_depth=30.0, windward_wall_cpe=0.7,
        roof_type="gable", roof_pitch_2=10.0,
    )
    params = {"qu": 1.2, "qs": 0.9, "kc_e": 0.8, "kc_i": 1.0,
              "cpi_uplift": 0.2, "cpi_downward": -0.3}
    cases = synthesise_wind_cases(
        geometry=geom, params=params, surface_data=sd,
        roof_edits={}, active_case=None,
        building_length=30.0, roof_type="gable",
        canopy_left=None, canopy_right=None,
        canopy_cpn_table={},
    )
    w1 = cases[0]
    # Cfig = 0.7*1*0.8 - 0.2*1.0 = 0.36; Wu = 0.36 * 1.2 = 0.432
    assert w1.left_wall == pytest.approx(0.432, abs=1e-4)
