"""M09.4 repeated-lap cohorts: synthetic known-answer fixtures (M05 rules, M09 qualification)."""

from __future__ import annotations

from math import comb

import numpy as np
import pandas as pd
import pytest

from apex.corner_analysis.cohort import (
    M09_DESCRIPTORS,
    cohort_contrasts,
    feasibility,
    mask_unfit,
    relabel_fraction,
    variability,
)
from apex.corners.registration import METHODS
from apex.repeatability.stats import relabelings

DRV = ("AAA", "BBB")
SESSION = "2030_Synthetic_Grand_Prix"


def desc(brake_a, brake_b, *, speed_a=None, speed_b=None, offsets=None, width=4.0,
         segments=None):
    """Long table: one row per lap, method and zone (zone 1): brake_on brackets and approach
    speed. offsets: per-method station offset applied to driver B only."""
    rows = []
    off = offsets or {}
    for drv, vals, spd in (("AAA", brake_a, speed_a), ("BBB", brake_b, speed_b)):
        for i, x in enumerate(vals):
            seg = (segments or {}).get((drv, i), "Q1")
            for m in METHODS:
                y = x + (off.get(m, 0.0) if drv == "BBB" else 0.0)
                rows.append(dict(driver=drv, lap_number=i + 1, segment=seg, method=m,
                                 zone_id=1, brake_on_m=y, brake_on_lo_m=y - width / 2,
                                 brake_on_hi_m=y + width / 2,
                                 approach_ref_speed_kmh=(spd[i] if spd is not None
                                                         else np.nan)))
    return pd.DataFrame(rows)


ONLY = {k: M09_DESCRIPTORS[k] for k in ("brake_on", "approach_ref_speed_kmh")}


def records(d, status="qualified", override=None):
    out = []
    for (drv, lap), _ in d.groupby(["driver", "lap_number"]):
        for q in ONLY:
            st = (override or {}).get((drv, lap, q), status)
            out.append(dict(driver=drv, lap=lap, zone_id=1, quantity=q, measurement_status=st))
    return pd.DataFrame(out)


def test_separated_under_every_method_exceeds():
    d = desc([1000, 1002, 1001, 1003], [1020, 1022, 1021, 1019],
             speed_a=[300, 301, 302, 300], speed_b=[290, 291, 289, 290])
    ct, ver, _ = cohort_contrasts(d, DRV, descriptors=ONLY)
    v = ver.set_index("descriptor")
    assert v.loc["brake_on", "verdict"] == "exceeds" and v.loc["brake_on", "direction"] == -1
    assert v.loc["approach_ref_speed_kmh", "verdict"] == "exceeds"
    assert v.loc["brake_on", "relabel_all"] == pytest.approx(2 / comb(8, 4))
    assert set(ct.method) == set(METHODS)


def test_one_method_overlapping_withholds_the_verdict():
    # B shifted by -16 m under E-path only: its brackets then overlap A's
    d = desc([1000, 1002, 1001, 1003], [1020, 1022, 1021, 1019], offsets={"E-path": -16.0})
    _, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]})
    assert ver.iloc[0].verdict == "overlapping"
    assert ver.iloc[0].methods_separated == 3


def test_leave_one_out_and_overlap_rules():
    # medians differ but one B lap lies among the A laps: not separated
    d = desc([1000, 1002, 1001, 1003], [1020, 1001.5, 1021, 1019], width=0.0)
    _, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]})
    assert ver.iloc[0].verdict == "overlapping"


def test_unfit_laps_are_excluded_and_counted():
    d = desc([1000, 1002, 1001, 1003], [1020, 1022, 1021, 1019],
             speed_a=[300, 301, 302, 300], speed_b=[290, 291, 289, 290])
    rec = records(d, override={("BBB", 2, "brake_on"): "not_assessed",
                               ("AAA", 1, "brake_on"): "disqualified"})
    masked, ex = mask_unfit(d, rec, ONLY)
    assert len(ex) == 2 and set(ex.status) == {"not_assessed", "disqualified"}
    assert masked[(masked.driver == "BBB") & (masked.lap_number == 2)].brake_on_m.isna().all()
    ct, ver, excl = cohort_contrasts(d, DRV, descriptors=ONLY, lap_records=rec,
                                     session=SESSION)
    v = ver.set_index("descriptor")
    assert v.loc["brake_on", "laps_excluded"] == 2
    assert v.loc["brake_on", "n_a"] == 3 and v.loc["brake_on", "n_b"] == 3
    assert v.loc["brake_on", "verdict"] == "exceeds"
    assert v.loc["brake_on", "eligibility"] == "conditional"     # comparison: R1, single session
    assert v.loc["approach_ref_speed_kmh", "laps_excluded"] == 0


def test_too_few_fit_laps_is_a_structured_result():
    d = desc([1000, 1002], [1020, 1022])
    rec = records(d, override={("BBB", 1, "brake_on"): "not_assessed"})
    _, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]},
                                 lap_records=rec, session=SESSION)
    r = ver.iloc[0]
    assert r.verdict == "too few laps" and r.eligibility == "exploratory"


def test_overlapping_contrast_supports_no_directional_statement():
    d = desc([1000, 1022, 1001, 1003], [1020, 1002, 1021, 1019])
    _, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]},
                                 lap_records=records(d), session=SESSION)
    r = ver.iloc[0]
    assert r.verdict == "overlapping" and r.eligibility == "prohibited"
    assert "D3" in r.binding


def test_r0_is_recorded_but_not_material_for_cohort_contrasts():
    d = desc([1000, 1002, 1001, 1003], [1020, 1022, 1021, 1019])
    _, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]},
                                 lap_records=records(d), session=SESSION)
    r = ver.iloc[0]
    assert "C-R0" in r.binding                     # reaches comparisons (lap eligibility)
    assert "C-R0" not in r.material                # ties with R1 at conditional


def test_relabelling_reference_known_answers():
    lo = hi = np.array([1.0, 2.0, 3.0, 10.0, 11.0, 12.0])
    is_a = np.array([0, 0, 0, 1, 1, 1], bool)
    assert relabel_fraction(lo, hi, is_a) == pytest.approx(2 / 20)
    strata = np.array(["Q1", "Q2", "Q3", "Q1", "Q2", "Q3"])    # one lap each per segment
    assert relabel_fraction(lo, hi, is_a, strata) == pytest.approx(2 / 8)
    # a lap without a value is ignored inside each relabelling (M05 review definition):
    # of the 20 assignments, separation needs both groups >= 2 valid laps and no overlap
    with_nan = np.array([1.0, 2.0, np.nan, 10.0, 11.0, 12.0])
    masks = relabelings(is_a)
    ok = ~np.isnan(with_nan)
    expect = 0
    for m in masks:
        a, b = with_nan[m & ok], with_nan[~m & ok]
        if len(a) >= 2 and len(b) >= 2 and (a.min() > b.max() or a.max() < b.min()):
            expect += 1
    assert relabel_fraction(with_nan, with_nan, is_a) == pytest.approx(expect / 20)


def test_segment_strata_flag_confounding():
    segs = {("AAA", 0): "Q1", ("AAA", 1): "Q1", ("AAA", 2): "Q2", ("AAA", 3): "Q2",
            ("BBB", 0): "Q1", ("BBB", 1): "Q1", ("BBB", 2): "Q2", ("BBB", 3): "Q2"}
    d = desc([1000, 1002, 1001, 1003], [1020, 1022, 1021, 1019], segments=segs)
    _, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]})
    r = ver.iloc[0]
    assert r.segments_tested == 2 and r.segment_status == "all segments agree"
    assert r.relabel_within_segments == pytest.approx(2 / (comb(4, 2) * comb(4, 2)))


@pytest.mark.parametrize("n_a,n_b,status", [(6, 6, "complete"), (4, 6, "limited"),
                                            (2, 6, "unsupported")])
def test_feasibility_gate_maps_to_status(n_a, n_b, status):
    rows = []
    for drv, n in (("AAA", n_a), ("BBB", n_b)):
        for i in range(n):
            rows.append(dict(driver=drv, lap_number=i + 1, segment="Q1" if i % 2 else "Q2",
                             eligible=True))
    st, gate, reasons = feasibility(pd.DataFrame(rows), DRV)
    assert st == status
    assert (reasons == []) == (status == "complete")


def test_m07_result_context_is_memory_only():
    from apex.comparison.contracts import ComparisonResult, QualifyingComparisonRequest
    req = QualifyingComparisonRequest(2030, "Synthetic")
    a = ComparisonResult(req, {}, [], [], None)
    b = ComparisonResult(req, {}, [], [], None)
    b.context = {"store": object()}
    assert "context" not in b.to_dict() and b.to_dict() == a.to_dict()
    assert a == b                                   # compare=False: M07 equality unchanged
    assert "context" not in repr(b)


def test_within_driver_variability_and_determinism():
    d = desc([1000, 1002, 1001, 1003], [1020, 1022, 1021, 1019])
    ct, ver, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]})
    v = variability(ct).iloc[0]
    assert v.range_a == pytest.approx(3.0) and v.range_b == pytest.approx(3.0)
    assert v.delta == pytest.approx(1001.5 - 1020.5)
    ct2, ver2, _ = cohort_contrasts(d, DRV, descriptors={"brake_on": ONLY["brake_on"]})
    pd.testing.assert_frame_equal(ver, ver2)
