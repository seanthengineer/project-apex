"""Within- vs between-driver statistics: the lap is the unit of replication."""

from math import comb

import numpy as np
import pandas as pd
import pytest

from apex.repeatability.stats import (
    contrast,
    contrast_table,
    loo_stable,
    p_separation,
    pooled_sd,
    separation,
    spearman,
    stratified_signs,
    summary,
    theil_sen,
    verdicts,
)


def test_separation_is_conservative_with_brackets():
    a, b = np.array([10.0, 11.0]), np.array([5.0, 6.0])
    assert separation(a, a, b, b) == 1
    assert separation(b, b, a, a) == -1
    # brackets that reach across the gap remove the separation
    assert separation(a - 4.5, a, b, b + 0.1) == 0
    assert separation(np.array([7.0]), np.array([8.0]), b, np.array([6.5, 6.9])) == 1


def test_permutation_reference_value():
    assert p_separation(5, 5) == pytest.approx(2 / comb(10, 5))
    assert p_separation(8, 7) == pytest.approx(2 / 6435)
    assert p_separation(1, 1) == 1.0
    assert np.isnan(p_separation(0, 3))


def test_pooled_sd_and_summary():
    a, b = [1.0, 2.0, 3.0], [10.0, 12.0]
    expected = np.sqrt((2.0 + 2.0) / 3)
    assert pooled_sd(a, b) == pytest.approx(expected)
    s = summary([3.0, 1.0, np.nan, 2.0])
    assert (s["n"], s["median"], s["range"]) == (3, 2.0, 2.0)
    assert np.isnan(s["iqr"])                        # IQR only from n >= 5
    assert summary([1, 2, 3, 4, 5])["iqr"] == pytest.approx(2.0)


def test_leave_one_out_stability():
    assert loo_stable([10, 11, 12], [1, 2, 3])
    # one extreme lap carries the sign: dropping it flips the median difference
    assert not loo_stable([0.0, 0.1, 9.0], [0.05, 0.06, 0.07])
    assert not loo_stable([1.0], [0.0, 2.0])


def test_contrast_uses_laps_not_samples_and_handles_small_samples():
    c = contrast([10, 11, 12, np.nan], [1, 2, 3])
    assert c["n_a"] == 3 and c["delta"] == pytest.approx(9.0)
    assert c["separation"] == 1 and c["loo_stable"] and c["status"] == "ok"
    tiny = contrast([1.0], [2.0, 3.0])
    assert tiny["status"] == "too few laps" and np.isnan(tiny["delta"])
    assert contrast([], [])["status"] == "too few laps"


def _long(values_by_method):
    rows = []
    for m, (a, b) in values_by_method.items():
        for i, v in enumerate(a):
            rows.append(dict(zone_id=1, method=m, driver="A", lap_number=i, x=v, segment="Q1"))
        for i, v in enumerate(b):
            rows.append(dict(zone_id=1, method=m, driver="B", lap_number=i, x=v, segment="Q2"))
    return pd.DataFrame(rows)


def test_verdict_requires_every_method():
    sep = ([10, 11, 12], [1, 2, 3])
    ovl = ([10, 11, 2], [1, 2, 3])
    ct = contrast_table(_long({"D": sep, "C": sep}), {"x": ("x", None, None)},
                        drivers=("A", "B"))
    v = verdicts(ct, station_descriptors=("x",))
    assert v.verdict.iloc[0] == "exceeds" and v.direction.iloc[0] == 1
    ct2 = contrast_table(_long({"D": sep, "C": ovl}), {"x": ("x", None, None)},
                         drivers=("A", "B"))
    v2 = verdicts(ct2, station_descriptors=("x",))
    assert v2.verdict.iloc[0] == "overlapping" and v2.methods_separated.iloc[0] == 1
    # descriptors not listed as method-dependent are judged on the primary only
    assert verdicts(ct2).verdict.iloc[0] == "exceeds"
    # a minimum magnitude can veto a separated contrast (quantised channels)
    v3 = verdicts(ct, station_descriptors=("x",), min_abs={"x": 20.0})
    assert v3.verdict.iloc[0] == "overlapping"


def test_relabelings_enumerate_exactly_and_keep_strata():
    from apex.repeatability.stats import relabelings
    is_a = np.array([True] * 8 + [False] * 7)
    allm = relabelings(is_a)
    assert allm.shape == (comb(15, 7), 15)
    assert (allm.sum(1) == 8).all() and (allm == is_a).all(1).sum() == 1
    strata = np.array(["Q1"] * 2 + ["Q2"] * 3 + ["Q3"] * 3 + ["Q1"] * 2 + ["Q2"] * 3
                      + ["Q3"] * 2)
    st = relabelings(is_a, strata)
    assert len(st) == comb(4, 2) * comb(6, 3) * comb(5, 3) == 1200
    for s in ("Q1", "Q2", "Q3"):
        assert (st[:, strata == s].sum(1) == is_a[strata == s].sum()).all()


def test_vectorised_separation_matches_scalar_rule():
    from apex.repeatability.stats import relabelings, separation_under
    rng = np.random.default_rng(3)
    lo = rng.normal(0, 1, 9)
    hi = lo + rng.uniform(0, 0.3, 9)
    lo[4] = np.nan                                   # an unusable lap is ignored
    is_a = np.array([True] * 5 + [False] * 4)
    masks = relabelings(is_a)
    vec = separation_under(masks, lo, hi)
    for m, v in zip(masks, vec):
        ok = np.isfinite(lo)
        a, b = m & ok, ~m & ok
        exp = separation(lo[a], hi[a], lo[b], hi[b]) if a.sum() >= 2 and b.sum() >= 2 else 0
        assert v == exp
    # perfectly ordered data: exactly two labellings separate, the observed one (A above)
    # and its mirror (the five lowest values labelled A, below every B lap)
    x = np.r_[np.arange(10, 15), np.arange(0, 4)].astype(float)
    s = separation_under(relabelings(is_a), x, x)
    assert (s == 1).sum() == 1 and (s == -1).sum() == 1


def test_complete_separation_implies_leave_one_out_stability():
    rng = np.random.default_rng(0)
    for _ in range(200):
        a = rng.normal(5, 1, 6)
        b = rng.normal(0, 1, 5)
        if separation(a, a, b, b) != 0:
            assert loo_stable(a, b)


def test_stratified_signs_and_trend_and_rank_correlation():
    df = pd.DataFrame(dict(driver=["A", "A", "B", "B", "A", "A", "B"],
                           segment=["Q1", "Q1", "Q1", "Q1", "Q2", "Q2", "Q2"],
                           x=[5, 6, 1, 2, 9, 9, 3]))
    s = stratified_signs(df, "x", drivers=("A", "B"))
    assert s == {"Q1": 4.0}                          # Q2 has one B lap only
    # one gross outlier among six points does not move the median pairwise slope
    assert theil_sen([0, 1, 2, 3, 4, 5], [0, 2, 4, 6, 8, 100]) == pytest.approx(2.0)
    assert theil_sen([0, 1, 2, 3], [0, 2, 4, 6]) == pytest.approx(2.0)
    assert np.isnan(theil_sen([1, 1], [2, 3]))
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert np.isnan(spearman([1, 2], [1, 2]))
