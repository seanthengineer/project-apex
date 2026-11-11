"""Lap eligibility and per-section quality checks."""

import pytest

from apex.alignment.method_e import LineStations, MethodEConfig, fit_method_e
from apex.alignment.quality import alignment_eligibility, section_quality
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap

GOOD_FLAGS = dict(is_accurate=True, deleted=False, track_status="1", pit_in=False,
                  pit_out=False)


@pytest.fixture(scope="module")
def setup():
    ref, kappa = figure_eight_circuit()
    raw, truth = simulate_lap(ref, kappa, SimOptions(lag=0.0, outages=((40.0, 41.5),)), seed=2)
    track = fit_method_e(raw, ref, LineStations(truth.s1, truth.s2, truth.length),
                         MethodEConfig(lag=0.0))
    return raw, truth, track


def test_clean_lap_is_alignment_eligible(setup):
    raw, _, _ = setup
    ok, reasons = alignment_eligibility(GOOD_FLAGS, raw)
    assert ok and reasons == []


@pytest.mark.parametrize("key,value", [("is_accurate", False), ("deleted", True),
                                       ("track_status", "12"), ("pit_out", True)])
def test_flag_failures_are_reported(setup, key, value):
    raw, _, _ = setup
    ok, reasons = alignment_eligibility({**GOOD_FLAGS, key: value}, raw)
    assert not ok and len(reasons) == 1


def test_lap_time_is_not_an_alignment_criterion(setup):
    raw, _, _ = setup
    ok, _ = alignment_eligibility({**GOOD_FLAGS, "lap_time_pct": 125.0}, raw)
    assert ok


def test_section_without_outage_does_not_fail(setup):
    # Normal 0.6-1.04 s sampling gaps at high speed may legitimately reach the warn level.
    raw, truth, track = setup
    q = section_quality(raw, track, 500.0, 800.0)
    assert q["status"] in ("pass", "warn")
    assert q["failed"] == []
    assert q["n_pos"] >= 2


def test_section_containing_outage_fails_gap_check(setup):
    raw, truth, track = setup
    s_out = track.station_at(raw.anchors.t_start + 40.75)
    q = section_quality(raw, track, s_out - 30.0, s_out + 30.0)
    assert q["gap_s"] > 1.5          # no sample in either feed for > 1.5 s
    assert q["car_gap_m"] > 80.0     # distance form reported for information
    assert q["status"] == "fail"
    assert "gap" in q["failed"]


def test_gap_inflates_section_uncertainty(setup):
    raw, truth, track = setup
    s_out = track.station_at(raw.anchors.t_start + 40.75)
    q_gap = section_quality(raw, track, s_out - 100.0, s_out + 100.0)
    q_ok = section_quality(raw, track, 500.0, 700.0)
    assert q_gap["gap_sd_s"] > 0.08     # ~0.05 s/s^2 * (1.7 s)^2
    assert q_gap["section_sd_s"] > q_gap["model_sd_s"]
    assert q_ok["gap_sd_s"] < q_gap["gap_sd_s"]
