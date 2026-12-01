"""Regression tests for the M08 analysis scripts (review cycle 2 defects, fixed test-first).

The scripts live in scripts/; they are imported here as modules. Every test uses small
synthetic tables, so no FastF1 cache is needed.
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

import m08_g2_check as g2  # noqa: E402
import m08_prospective_analyse as pa  # noqa: E402
import m08_r0_analyse as ra  # noqa: E402


# ------------------------------------------------------------------ T3 band (F2: |e| <= 2 sigma)
def _band_rows(e_ms, failed=False, q=(40.0, 40.0)):
    return dict(circuit="C", e_scored=e_ms, failed=failed, q_s1=q[0], q_s2=q[1])


def test_t3_band_uses_the_frozen_f2_multiplier_of_two_sigma():
    sigma = np.sqrt(pa.SIGMA_M ** 2 * (1 / 40.0 ** 2 + 1 / 40.0 ** 2)) * 1000   # ms
    k = pd.DataFrame([_band_rows(1.98 * sigma), _band_rows(2.02 * sigma)])
    cov = pa.band_coverage(k)
    row = cov.set_index("circuit").loc["C"]
    assert row.covered == 1 and row.n == 2          # 1.98 sigma inside, 2.02 sigma outside
    assert pa.BAND_K == 2.0


def test_t3_failed_laps_enter_with_their_penalty_error_and_are_not_covered():
    k = pd.DataFrame([_band_rows(1.0), _band_rows(500.0, failed=True, q=(np.nan, np.nan))])
    row = pa.band_coverage(k).set_index("circuit").loc["C"]
    assert row.n == 2 and row.covered == 1


def test_t3_follows_f2_a_retained_failure_whose_penalty_is_inside_the_band_is_covered():
    """Review cycle 3, finding 19: F2 compares the R-fail penalty error with the band; it
    does not mask failed laps."""
    k = pd.DataFrame([_band_rows(1.0), _band_rows(5.0, failed=True)])
    row = pa.band_coverage(k).set_index("circuit").loc["C"]
    assert row.n == 2 and row.covered == 2


def test_t3_invalid_crossing_rates_take_the_circuit_median_variance():
    """F2 fills a missing variance term with the session median; zero, negative and infinite
    rates are invalid and treated as missing, never as an infinite or zero band."""
    k = pd.DataFrame([_band_rows(1.0), _band_rows(1.0), _band_rows(1000.0, q=(0.0, 40.0)),
                      _band_rows(1.0, q=(-5.0, np.inf))])
    row = pa.band_coverage(k).set_index("circuit").loc["C"]
    assert row.n == 4 and row.covered == 3        # the 1000 ms lap is outside the median band


def test_prospective_roster_treats_a_duplicate_session_as_extra():
    full = list(pa.EXPECTED_TAGS)
    missing, extra = pa.roster_problems(full + [full[0]])
    assert missing == [] and extra == [full[0]]


# ------------------------------------------------------------------ P5 identical needs equality
def test_p5_identical_requires_observed_equality_not_only_zero_rebuilds():
    diff = pd.Series({"A": 0.0, "B": 0.4})
    v, r = pa.p5_verdict(diff, dict(diff=0.2, lo=-0.1, hi=0.5), rebuilt=0)
    assert v != "identical (uninformative)"
    v, r = pa.p5_verdict(pd.Series({"A": 0.0, "B": 0.0}), dict(diff=0.0, lo=0.0, hi=0.0),
                         rebuilt=0)
    assert v == "identical (uninformative)"


# ------------------------------------------------------------------ roster
def test_prospective_roster_reports_missing_and_extra_sessions():
    full = list(pa.EXPECTED_TAGS)
    assert pa.roster_problems(full) == ([], [])
    missing, extra = pa.roster_problems(full[:5] + ["2099_Other_Q"])
    assert missing == [full[5]] and extra == ["2099_Other_Q"]


# ------------------------------------------------------------------ target-lap diagnostic linkage
def test_target_lap_faults_marks_laps_missing_from_the_survey_as_unmatched(tmp_path, monkeypatch):
    t = "2099_Test_Q"
    (tmp_path / t).mkdir()
    pd.DataFrame(dict(driver=["AAA"], lap_number=[2], flagged_anchor=[True],
                      flagged_kinematic=[False], flagged_consensus=[False])
                 ).to_csv(tmp_path / t / "position_survey.csv", index=False)
    monkeypatch.setattr(pa, "PROS", tmp_path)
    d = pd.DataFrame(dict(session=t, driver=["AAA", "BBB"], lap_number=[2, 3], method="K0",
                          fail=[np.nan, np.nan], e=[10.0, 20.0]))
    out = pa.target_lap_faults(d, [t]).set_index("target_flagged")
    assert set(out.index) == {"flagged", "unmatched"}
    assert out.loc["unmatched", "laps"] == 1


# ------------------------------------------------------------------ R0 identity control
def _pred(conds, dup=False):
    rows = []
    for c in conds:
        rows.append(dict(driver="AAA", lap_number=2, method="K0", cond=c, h1=1.0, h2=2.0,
                         fail=np.nan))
        if dup:
            rows.append(rows[-1].copy())
    return pd.DataFrame(rows)


def _info(**kw):
    base = dict(raw_inputs_identical_laps=1, evaluated=1, predictive_key_sets_equal=True,
                line_only_boundaries_identical=True)
    base.update(kw)
    return base


def test_identity_needs_every_expected_condition(tmp_path):
    _pred(["std", "cf_target"]).to_csv(tmp_path / "predictions.csv", index=False)
    assert ra.identity_check(tmp_path, _info())["identity_exact"] is False
    _pred(["std", "cf_target", "cf_full"]).to_csv(tmp_path / "predictions.csv", index=False)
    assert ra.identity_check(tmp_path, _info())["identity_exact"] is True


def test_identity_rejects_duplicate_keys(tmp_path):
    _pred(["std", "cf_target", "cf_full"], dup=True).to_csv(tmp_path / "predictions.csv",
                                                             index=False)
    assert ra.identity_check(tmp_path, _info())["identity_exact"] is False


@pytest.mark.parametrize("bad", [dict(raw_inputs_identical_laps=0),
                                 dict(predictive_key_sets_equal=None),
                                 dict(predictive_key_sets_equal=False),
                                 dict(line_only_boundaries_identical=False)])
def test_identity_requires_raw_inputs_key_sets_and_line_only(tmp_path, bad):
    _pred(["std", "cf_target", "cf_full"]).to_csv(tmp_path / "predictions.csv", index=False)
    assert ra.identity_check(tmp_path, _info(**bad))["identity_exact"] is False


@pytest.mark.parametrize("evaluated", [0, 20])
def test_identity_rejects_tables_that_do_not_cover_the_evaluated_laps(tmp_path, evaluated):
    """Review cycle 3, finding 20: one row per condition must not pass for 20 (or 0) laps."""
    _pred(["std", "cf_target", "cf_full"]).to_csv(tmp_path / "predictions.csv", index=False)
    info = _info(evaluated=evaluated, raw_inputs_identical_laps=evaluated)
    assert ra.identity_check(tmp_path, info)["identity_exact"] is False


def test_r0_roster_requires_every_panel_session_in_each_estimate():
    req = ["S1", "S2", "S3"]
    pooled = pd.DataFrame([dict(panel="development", mode="consistent", method="K0",
                                cond="target", session_list="S1;S2;S3"),
                           dict(panel="development", mode="consistent", method="K0",
                                cond="full", session_list="S1;S2")])
    assert ra.roster_missing(pooled, "development", "K0", "target", req) == []
    assert ra.roster_missing(pooled, "development", "K0", "full", req) == ["S3"]
    assert ra.roster_missing(pooled, "development", "D", "full", req) == req


def test_pooled_planted_rows_record_their_session_list():
    rows = []
    for s in ("S1", "S2"):
        for e in (-20.0, 20.0, -50.0, 50.0, 150.0, -150.0):
            rows.append(dict(panel="development", mode="consistent", method="K0", session=s,
                             team="T" + str(int(e) % 3), e_ms=e, e_prev_ms=np.nan,
                             dur_target=0.0, dur_full=0.001 * e))
    out = pd.DataFrame(ra.pooled_rows(pd.DataFrame(rows), "development", "consistent"))
    planted = out[out.method.str.contains("planted")]
    assert len(planted) and (planted.session_list == "S1;S2").all()


# ------------------------------------------------------------------ s2only transitions
def test_s2only_transitions_count_each_stage_by_error_sign():
    L = pd.DataFrame(dict(
        e_s=[-0.05, -0.05, 0.05], _merge="both",
        LapTime_std=[90.0, 90.0, 90.0], LapTime_cf=[90.0, np.nan, np.nan],
        IsAccurate_std=[True, True, True], IsAccurate_cf=[False, False, False],
        label_available=[True, True, True], label_available_cf=[False, False, False],
        cohort=[True, True, True], cohort_cf=[False, False, False]))
    t = ra.s2only_transitions(L, "X").set_index("sign")
    assert t.loc["negative", "laps"] == 2 and t.loc["negative", "laptime_kept"] == 1
    assert t.loc["positive", "laptime_kept"] == 0
    assert t.loc["negative", "accurate_kept"] == 0 and t.loc["negative", "cohort_kept"] == 0


# ------------------------------------------------------------------ fold-cache quarantine
def test_unverified_fold_cache_is_quarantined_before_reuse(tmp_path):
    import m08_prospective as pr
    (tmp_path / "folds_abc.pkl").write_bytes(b"x")
    moved = pr.quarantine_unverified(tmp_path)
    assert moved == ["folds_abc.pkl"]
    assert not (tmp_path / "folds_abc.pkl").exists()
    assert (tmp_path / "folds_abc.unverified.pkl").exists()


def test_verified_fold_cache_is_left_in_place(tmp_path):
    import m08_prospective as pr
    (tmp_path / "folds_abc.pkl").write_bytes(b"x")
    (tmp_path / "fold_checks.json").write_text("{}")
    assert pr.quarantine_unverified(tmp_path) == []
    assert (tmp_path / "folds_abc.pkl").exists()


# ------------------------------------------------------------------ G2 comparison
def _scores(rows):
    return pd.DataFrame([dict(driver="AAA", lap_number=n, method="K0", e_s1=1.0, e_s2=2.0,
                              e_dur=1.0) for n in rows])


def test_g2_passes_on_identical_tables_and_fails_on_duplicates_or_differences():
    a = _scores([2, 3])
    assert g2.compare(a, a.copy())["ok"] is True
    assert g2.compare(a, _scores([2, 2, 3]))["ok"] is False
    b = a.copy()
    b.loc[0, "e_dur"] += 1e-3
    assert g2.compare(a, b)["ok"] is False


def test_g2_fails_on_empty_tables_and_on_non_finite_mismatches():
    """Review cycle 3, finding 21."""
    empty = _scores([])
    assert g2.compare(empty, empty.copy())["ok"] is False
    a = _scores([2])
    b = a.copy()
    b.loc[0, "e_dur"] = np.inf
    assert g2.compare(a, b)["ok"] is False


def test_target_lap_survey_join_rejects_duplicate_survey_keys(tmp_path, monkeypatch):
    t = "2099_Test_Q"
    (tmp_path / t).mkdir()
    pd.DataFrame(dict(driver=["AAA", "AAA"], lap_number=[2, 2], flagged_anchor=[True, False],
                      flagged_kinematic=False, flagged_consensus=False)
                 ).to_csv(tmp_path / t / "position_survey.csv", index=False)
    monkeypatch.setattr(pa, "PROS", tmp_path)
    d = pd.DataFrame(dict(session=t, driver=["AAA"], lap_number=[2], method="K0",
                          fail=[np.nan], e=[10.0]))
    with pytest.raises(Exception):
        pa.target_lap_faults(d, [t])
