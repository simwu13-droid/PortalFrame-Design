"""Tests for NZS 1170.2 §B.4 attached canopy Cp,n lookup."""
import pytest
from portal_frame.standards.wind_canopy import attached_canopy_cpn


def test_in_range_returns_true():
    _, _, in_range = attached_canopy_cpn(hc=4.5, h=4.5, wc=2.4, canopy_pitch_deg=5.0,
                                         case_type="normal")
    assert in_range is True


def test_out_of_range_hc_over_h():
    # hc/h = 1.1 is above maximum coverage (table only goes to 1.0)
    _, _, in_range = attached_canopy_cpn(hc=5.0, h=4.5, wc=2.4, canopy_pitch_deg=5.0,
                                         case_type="normal")
    assert in_range is False


def test_out_of_range_pitch_too_high():
    _, _, in_range = attached_canopy_cpn(hc=4.5, h=4.5, wc=2.4, canopy_pitch_deg=15.0,
                                         case_type="normal")
    assert in_range is False


def test_returns_tuple_of_three():
    result = attached_canopy_cpn(hc=4.5, h=4.5, wc=2.4, canopy_pitch_deg=5.0,
                                 case_type="normal")
    assert len(result) == 3
    cpn_pos, cpn_neg, in_range = result
    assert isinstance(cpn_pos, float)
    assert isinstance(cpn_neg, float)
    assert isinstance(in_range, bool)


def test_downward_positive_uplift_negative():
    """Cp,n_pos should be positive (downward), Cp,n_neg should be negative (uplift)."""
    cpn_pos, cpn_neg, _ = attached_canopy_cpn(hc=4.5, h=4.5, wc=2.4,
                                               canopy_pitch_deg=5.0, case_type="normal")
    assert cpn_pos > 0.0
    assert cpn_neg < 0.0


def test_hch_low_range_values():
    """hc/h = 0.089 clamped to 0.1 boundary -> Cp,n_pos=1.2, Cp,n_neg=-0.2."""
    cpn_pos, cpn_neg, in_range = attached_canopy_cpn(hc=0.4, h=4.5, wc=2.4,
                                                      canopy_pitch_deg=5.0, case_type="normal")
    # hc/h ≈ 0.089 — in lower range (< 0.5), clamped to 0.1 boundary
    assert in_range is True
    assert cpn_pos == pytest.approx(1.2, abs=0.01)
    assert cpn_neg == pytest.approx(-0.2, abs=0.01)


def test_hch_mid_lower_range():
    """hc/h = 0.4 (lower range) — interpolate between (0.2, 0.7) and (0.5, 0.4)."""
    cpn_pos, cpn_neg, in_range = attached_canopy_cpn(hc=1.8, h=4.5, wc=2.4,
                                                      canopy_pitch_deg=5.0, case_type="normal")
    # hc/h = 0.4 -> t=(0.4-0.2)/(0.5-0.2)=0.667 -> cpn_pos=0.7-0.3*0.667≈0.5
    assert in_range is True
    assert cpn_pos == pytest.approx(0.5, abs=0.01)
    assert cpn_neg == pytest.approx(-0.2, abs=0.01)


def test_hch_05_upper_range():
    """hc/h exactly 0.5 goes to upper range (>= 0.5) -> Cp,n_pos=0.5, Cp,n_neg=-0.3."""
    cpn_pos, cpn_neg, in_range = attached_canopy_cpn(hc=4.5, h=9.0, wc=2.4,
                                                      canopy_pitch_deg=5.0, case_type="normal")
    # hc/h = 0.5, upper-range block: +0.5, -0.3
    assert in_range is True
    assert cpn_pos == pytest.approx(0.5, abs=0.01)
    assert cpn_neg == pytest.approx(-0.3, abs=0.01)


def test_parallel_wind_returns_fallback():
    cpn_pos, cpn_neg, in_range = attached_canopy_cpn(hc=4.5, h=4.5, wc=2.4,
                                                      canopy_pitch_deg=5.0,
                                                      case_type="parallel")
    assert in_range is False  # signals fallback
    assert cpn_pos > 0.0


def test_normal_and_parallel_accepted():
    for ct in ("normal", "parallel"):
        cpn_pos, cpn_neg, in_range = attached_canopy_cpn(
            hc=4.5, h=4.5, wc=2.4, canopy_pitch_deg=5.0, case_type=ct)
        assert isinstance(cpn_pos, float)


def test_wind_case_canopy_loads_populated():
    """generate_standard_wind_cases populates canopy_loads on each WindCase."""
    from portal_frame.models.geometry import CanopyConfig
    from portal_frame.standards.wind_nzs1170_2 import (
        generate_standard_wind_cases, WindCpInputs,
    )
    canopy = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                          pitch_deg=5.0, section_name="63020N")
    cp = WindCpInputs(qu=1.2, kc_e=0.9, kc_i=1.0, cpi_uplift=0.2, cpi_downward=-0.3)
    cases = generate_standard_wind_cases(
        span=12.0, eave_height=4.5, roof_pitch=5.0,
        building_depth=24.0, cp=cp, canopy_left=canopy,
    )
    assert len(cases) == 8
    for wc in cases:
        left_loads = [cl for cl in wc.canopy_loads if cl.side == "left"]
        assert len(left_loads) == 1


def test_parallel_wind_loads_nonzero_for_auto_mode():
    """Regression: W5-W8 parallel loads must not be zero in auto mode (bug fix)."""
    from portal_frame.models.geometry import CanopyConfig
    from portal_frame.standards.wind_nzs1170_2 import (
        generate_standard_wind_cases, WindCpInputs,
    )
    canopy = CanopyConfig(enabled=True, attach_height=4.5, projection=2.4,
                          pitch_deg=5.0, section_name="63020N")
    cp = WindCpInputs(qu=1.2, kc_e=0.9, kc_i=1.0, cpi_uplift=0.2, cpi_downward=-0.3)
    cases = generate_standard_wind_cases(
        span=12.0, eave_height=4.5, roof_pitch=5.0,
        building_depth=24.0, cp=cp, canopy_left=canopy,
    )
    parallel_cases = [c for c in cases if c.name in ("W5", "W6", "W7", "W8")]
    assert len(parallel_cases) == 4
    for wc in parallel_cases:
        left_loads = [cl for cl in wc.canopy_loads if cl.side == "left"]
        assert len(left_loads) == 1
        assert left_loads[0].pressure_kpa != 0.0, \
            f"{wc.name} parallel canopy load is zero — fallback not applied"


def test_wind_case_no_canopy_loads_when_disabled():
    from portal_frame.standards.wind_nzs1170_2 import (
        generate_standard_wind_cases, WindCpInputs,
    )
    cp = WindCpInputs(qu=1.2, kc_e=0.9, kc_i=1.0, cpi_uplift=0.2, cpi_downward=-0.3)
    cases = generate_standard_wind_cases(
        span=12.0, eave_height=4.5, roof_pitch=5.0,
        building_depth=24.0, cp=cp,
    )
    for wc in cases:
        assert wc.canopy_loads == []
