"""Support rules for the M05 correction (26 Nov 2026; audit findings F3 and F7).

Downstream speeds must not be interpolated across removed or invalid samples; profiles need a
supported exit for exit-relative classes; an all-method verdict needs every method.
"""

import numpy as np
import pandas as pd
import pytest

from apex.repeatability.downstream import classify_profile, speed_at
from apex.repeatability.stats import contrast_table, verdicts


def test_speed_at_never_interpolates_across_removed_samples():
    # audit example: retained samples at 0 m and 100 m (100 and 200 km/h) straddle a removed
    # frame; the published rule returns 150 km/h at 50 m
    s = np.array([0.0, 100.0, 120.0])
    v = np.array([100.0, 200.0, 210.0])
    removed_after = np.array([True, False])
    val, near = speed_at(s, v, [50.0, 110.0], max_dist_m=60.0)
    assert val[0] == pytest.approx(150.0)                        # published behaviour
    val2, near2, gap, sup = speed_at(s, v, [50.0, 110.0, 100.0], max_dist_m=60.0,
                                     removed_after=removed_after, return_support=True)
    assert np.isnan(val2[0]) and sup[0] == "bridged" and gap[0] == 100.0
    assert val2[1] == pytest.approx(205.0) and sup[1] == "ok"
    assert val2[2] == 200.0 and gap[2] == 0.0                     # exact hit


def test_speed_at_gap_aware_treats_nan_speed_as_unknown_and_keeps_the_60_m_rule():
    s = np.array([0.0, 20.0, 40.0, 200.0])
    v = np.array([100.0, 110.0, np.nan, 150.0])
    val, _, _, sup = speed_at(s, v, [10.0, 30.0, 120.0], removed_after=np.zeros(3, bool),
                              return_support=True)
    assert val[0] == pytest.approx(105.0)
    assert np.isnan(val[1]) and sup[1] == "bridged"
    assert np.isnan(val[2])


def test_speed_at_gap_aware_spacing_cap_is_a_sensitivity_option():
    s = np.array([0.0, 50.0, 100.0])
    v = np.array([100.0, 150.0, 200.0])
    ra = np.zeros(2, bool)
    val, *_ = speed_at(s, v, [25.0], removed_after=ra, return_support=True)
    assert val[0] == pytest.approx(125.0)
    val2, _, _, sup2 = speed_at(s, v, [25.0], removed_after=ra, return_support=True,
                                max_bracket_m=40.0)
    assert np.isnan(val2[0]) and sup2[0] == "spacing"


def test_profile_needs_a_supported_exit_for_exit_relative_classes():
    nan = np.nan
    # published rule promoted the first supported station to "the exit"
    assert classify_profile([nan, 1, 1]) == "persists"
    assert classify_profile([nan, 1, 1], require_exit=True) == "exit-unsupported"
    assert classify_profile([0, nan, 1], require_exit=True) == "emerges"
    assert classify_profile([nan, nan], require_exit=True) == "unsupported"


def _ct(values_by_method):
    rows = []
    for m, (a, b) in values_by_method.items():
        rows += [dict(driver="A", method=m, zone_id=1, x=x) for x in a]
        rows += [dict(driver="B", method=m, zone_id=1, x=x) for x in b]
    return contrast_table(pd.DataFrame(rows), {"x": ("x", None, None)}, drivers=("A", "B"))


def test_all_method_verdict_needs_every_method_supported():
    sep = ([10.0, 11, 12], [1.0, 2, 3])
    few = ([10.0], [1.0, 2, 3])                          # one A lap only: "too few laps"
    ct = _ct({"B": sep, "C": sep, "D": sep, "E-path": few})
    v = verdicts(ct, station_descriptors=("x",))
    assert v.verdict.iloc[0] == "overlapping"            # published: NaN != +1 -> overlap
    v2 = verdicts(ct, station_descriptors=("x",), required_methods=4)
    assert v2.verdict.iloc[0] == "unsupported" and v2.methods_supported.iloc[0] == 3
    ct_ok = _ct({m: sep for m in ("B", "C", "D", "E-path")})
    v3 = verdicts(ct_ok, station_descriptors=("x",), required_methods=4)
    assert v3.verdict.iloc[0] == "exceeds"
    ct_missing = _ct({m: sep for m in ("B", "C", "D")})  # a method absent altogether
    v4 = verdicts(ct_missing, station_descriptors=("x",), required_methods=4)
    assert v4.verdict.iloc[0] == "unsupported"
