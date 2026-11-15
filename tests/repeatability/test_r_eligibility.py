"""Lap eligibility rules R1-R8, comparability strata and the feasibility gate."""

import numpy as np
import pandas as pd
import pytest

from apex.repeatability.eligibility import (
    FeasibilityCriteria,
    audit_laps,
    classify_feasibility,
    cohort_counts,
)


def lap(driver="AAA", n=1, ms=100_000, seg="Q1", **kw):
    s1 = s2 = (ms // 3) if ms is not None else None
    rec = dict(driver=driver, lap_number=n, lap_time_ms=ms, sector1_ms=s1, sector2_ms=s2,
               sector3_ms=(ms - s1 - s2) if ms is not None else None, deleted=False, is_accurate=True, pit_in=False,
               pit_out=False, track_status="1", flag_exposed=None, timing_issues="",
               max_car_gap_s=1.0, incident=False, compound="SOFT", segment=seg)
    rec.update(kw)
    return rec


def reasons(df, n, driver="AAA"):
    return df[(df.driver == driver) & (df.lap_number == n)].reasons.iloc[0]


def test_each_rule_records_its_reason():
    laps = pd.DataFrame([
        lap(n=1, ms=100_000),                                   # best, eligible
        lap(n=2, ms=101_000),                                   # eligible (1.01)
        lap(n=3, ms=104_000),                                   # R4 pace 1.04
        lap(n=4, ms=100_500, deleted=True),                     # R2
        lap(n=5, ms=100_500, pit_out=True),                     # R3
        lap(n=6, ms=100_500, track_status="125"),               # R5 red flag
        lap(n=7, ms=100_500, track_status="12", flag_exposed=True),
        lap(n=8, ms=100_500, track_status="12", flag_exposed=False),   # yellow, clear
        lap(n=9, ms=100_500, track_status="12"),                # yellow, undetermined
        lap(n=10, ms=100_500, max_car_gap_s=2.1),               # R6 gap
        lap(n=11, ms=100_500, timing_issues="missing official timing event"),
        lap(n=12, ms=100_500, incident=True),                   # R7
        lap(n=13, ms=100_500, sector3_ms=1),                    # R1 sectors do not sum
        lap(n=14, ms=None),                                     # R1 missing
    ])
    a = audit_laps(laps)
    assert set(a[a.eligible].lap_number) == {1, 2, 8}
    assert "R4 pace 1.040" in reasons(a, 3)
    assert "R2 deleted" in reasons(a, 4)
    assert "R3 pit" in reasons(a, 5)
    assert "R5 red flag" in reasons(a, 6)
    assert "R5 exposed" in reasons(a, 7)
    assert "exposure not determined" in reasons(a, 9)
    assert "R6 car-sample gap 2.10" in reasons(a, 10)
    assert "R6 missing official timing event" in reasons(a, 11)
    assert "R7" in reasons(a, 12)
    assert "R1 sectors sum" in reasons(a, 13)
    assert "R1 missing" in reasons(a, 14)
    assert a.loc[a.lap_number == 2, "pace_ratio"].iloc[0] == pytest.approx(1.01)


def test_pace_reference_ignores_invalid_laps_and_is_per_driver():
    laps = pd.DataFrame([lap(n=1, ms=95_000, deleted=True), lap(n=2, ms=100_000),
                         lap(n=3, ms=102_900),
                         lap("BBB", n=1, ms=110_000), lap("BBB", n=2, ms=113_000)])
    a = audit_laps(laps)
    # the deleted 95.0 s lap does not set the reference; 102.9 / 100.0 = 1.029 passes
    assert set(a[(a.driver == "AAA") & a.eligible].lap_number) == {2, 3}
    # BBB's own best (110 s) is its reference, not AAA's
    assert set(a[(a.driver == "BBB") & a.eligible].lap_number) == {1, 2}
    assert not a[(a.driver == "AAA") & (a.lap_number == 3)].reasons.iloc[0]
    a2 = audit_laps(laps, pace_ratio=1.02)
    assert "R4" in reasons(a2, 3)


def test_majority_compound_rule():
    laps = pd.DataFrame([lap(n=1), lap(n=2, ms=100_100), lap(n=3, ms=100_200, compound="MEDIUM")])
    a = audit_laps(laps)
    assert "R8 compound MEDIUM" in reasons(a, 3)
    assert a.eligible.sum() == 2


def test_missing_columns_raise():
    with pytest.raises(ValueError, match="missing columns"):
        audit_laps(pd.DataFrame([dict(driver="A", lap_number=1)]))


def cohort(n_a: dict, n_b: dict):
    rows = []
    for drv, per_seg in (("AAA", n_a), ("BBB", n_b)):
        k = 0
        for seg, n in per_seg.items():
            for _ in range(n):
                k += 1
                rows.append(lap(drv, n=k, ms=100_000 + k, seg=seg))
    return audit_laps(pd.DataFrame(rows))


def test_feasibility_outcomes():
    a = cohort({"Q1": 2, "Q2": 3}, {"Q1": 2, "Q2": 3})
    g = classify_feasibility(a, ("AAA", "BBB"))
    assert g["outcome"] == "A" and g["common_segments"] == ["Q1", "Q2"]
    # five laps each but only one common segment with >= 2 laps: pilot
    b = cohort({"Q1": 4, "Q2": 1}, {"Q1": 4, "Q2": 1})
    assert classify_feasibility(b, ("AAA", "BBB"))["outcome"] == "B"
    c = cohort({"Q1": 3}, {"Q1": 2})
    gc = classify_feasibility(c, ("AAA", "BBB"))
    assert gc["outcome"] == "C" and "BBB" in gc["reason"]
    # an empty cohort is inadequate, never an error
    e = audit_laps(pd.DataFrame([lap(n=1, deleted=True), lap("BBB", n=1, deleted=True)]))
    assert classify_feasibility(e, ("AAA", "BBB"))["outcome"] == "C"
    t = cohort_counts(a, ("AAA", "BBB"))
    assert int(t.loc["all", "AAA"]) == 5


def test_criteria_are_fixed_and_two_drivers_required():
    crit = FeasibilityCriteria()
    assert (crit.study_min_laps, crit.stratum_min_laps, crit.study_min_segments,
            crit.pilot_min_laps) == (5, 2, 2, 3)
    a = cohort({"Q1": 2}, {"Q1": 2})
    with pytest.raises(ValueError):
        classify_feasibility(a, ("AAA",))
    assert np.isfinite(a.pace_ratio).all()
