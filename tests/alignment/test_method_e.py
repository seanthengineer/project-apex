"""Method E and baselines on synthetic known-answer laps."""

import numpy as np
import pytest

from apex.alignment.baselines import method_a, method_b, method_c, method_d
from apex.alignment.method_e import LineStations, MethodEConfig, fit_method_e
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap


@pytest.fixture(scope="module")
def circuit():
    ref, kappa = figure_eight_circuit()
    return ref, kappa


def lines(truth):
    return LineStations(s1=truth.s1, s2=truth.s2, length=truth.length)


def time_errors(track, truth, step=10.0):
    grid = np.arange(0.0, truth.length, step)
    return track.time_at(grid) - truth.time_at(grid)


REALISTIC = SimOptions(speed_scale=1.004, lag=0.09, pos_jitter=0.033)


def test_noise_free_recovery(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(noise_free=True))
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig(lag=0.0))
    e = time_errors(track, truth)
    # "noise-free" still carries 0.1 m coordinate quantisation and 0.24 s sampling, so the
    # bound is stated as station-equivalent error |dt| * v (m), not as an absolute time.
    grid = np.arange(0.0, truth.length, 10.0)
    v = np.gradient(truth.sigma, truth.t)
    assert np.max(np.abs(e) * np.interp(grid, truth.sigma, v)) < 0.5
    assert np.sqrt(np.mean(e**2)) < 0.002
    grid = np.arange(raw.anchors.t_start, raw.anchors.t_end, 0.5)
    s_err = track.station_at(grid) - np.interp(grid, truth.t, truth.sigma)
    assert np.max(np.abs(s_err)) < 0.5


def test_realistic_noise_error_is_bounded(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, REALISTIC, seed=11)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig())
    e = time_errors(track, truth)
    assert np.sqrt(np.mean(e**2)) < 0.040
    assert track.monotone


def test_withheld_anchor_is_predicted(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, REALISTIC, seed=12)
    held = type(raw)(**{**raw.__dict__, "anchors": raw.anchors.withhold("s1")})
    track = fit_method_e(held, ref, lines(truth), MethodEConfig())
    assert abs(track.time_at(np.array([truth.s1]))[0] - raw.anchors.t_s1) < 0.08


def test_speed_scale_error_hurts_method_a_more_than_e(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(speed_scale=1.005, lag=0.0), seed=4)
    held = type(raw)(**{**raw.__dict__, "anchors": raw.anchors.withhold("s2")})
    cfg = MethodEConfig(lag=0.0)
    e_a = method_a(held, ref, lines(truth), cfg).time_at(np.array([truth.s2]))[0] - raw.anchors.t_s2
    e_e = fit_method_e(held, ref, lines(truth), cfg).time_at(np.array([truth.s2]))[0] \
        - raw.anchors.t_s2
    assert abs(e_a) > 3 * abs(e_e)


def test_different_driven_path_still_maps_to_reference_station(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(lateral_amp=4.0, pos_jitter=0.0, lag=0.0),
                              seed=5)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig(lag=0.0))
    e = time_errors(track, truth)
    assert np.sqrt(np.mean(e**2)) < 0.025


def test_outage_over_anchor_does_not_break_fit(circuit):
    ref, kappa = circuit
    raw0, truth = simulate_lap(ref, kappa, REALISTIC, seed=6)
    t_s1 = raw0.anchors.t_s1 - raw0.anchors.t_start
    raw, truth = simulate_lap(ref, kappa, SimOptions(
        speed_scale=1.004, lag=0.09, outages=((t_s1 - 1.0, t_s1 + 1.0),)), seed=6)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig())
    assert np.sqrt(np.mean(time_errors(track, truth) ** 2)) < 0.060


def test_non_monotone_fit_is_flagged(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(pos_jitter=0.25), seed=7)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig(lam_c=1e-6, s_g=0.1, s_tau=0.001))
    assert not track.monotone


def test_uncertainty_is_reported_and_small_at_anchors(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, REALISTIC, seed=8)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig())
    sd = track.time_sd(np.array([truth.s1, truth.s1 + 400.0]))
    assert 0 <= sd[0] < sd[1]
    dt, sd_sec = track.section_time(1000.0, 1400.0)
    assert dt > 0 and sd_sec > 0


def _slow_zone_rms(track, truth, ref, kappa):
    from apex.alignment.synthetic import speed_profile
    sv, vv = speed_profile(ref, kappa)
    grid = np.arange(50.0, truth.length - 50.0, 5.0)
    m = np.interp(grid, sv, vv) < 40.0
    e = track.time_at(grid) - truth.time_at(grid)
    return np.sqrt(np.mean(e[m] ** 2))


def test_path_model_absorbs_driven_line_offset_at_slow_corners(circuit):
    # A driven line offset from the reference changes path length by n*kappa per metre,
    # which is largest in tight corners. The path model estimates a smooth offset field.
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(lag=0.0, lateral_amp=3.0), seed=21)
    plain = fit_method_e(raw, ref, lines(truth), MethodEConfig(lag=0.0))
    pathm = fit_method_e(raw, ref, lines(truth), MethodEConfig(lag=0.0, path_model=True))
    assert _slow_zone_rms(pathm, truth, ref, kappa) < 0.6 * _slow_zone_rms(plain, truth, ref, kappa)


def test_path_model_keeps_noise_free_accuracy(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, SimOptions(noise_free=True))
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig(lag=0.0, path_model=True))
    assert np.sqrt(np.mean(time_errors(track, truth) ** 2)) < 0.002
    assert np.isfinite(track.time_sd(np.array([1000.0]))[0])


def test_covariance_can_be_skipped_for_speed(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, REALISTIC, seed=8)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig(compute_cov=False))
    assert np.isnan(track.time_sd(np.array([truth.s1]))[0])


def test_time_domain_variant_runs(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, REALISTIC, seed=9)
    track = fit_method_e(raw, ref, lines(truth), MethodEConfig(domain="time"))
    assert np.sqrt(np.mean(time_errors(track, truth) ** 2)) < 0.080


def test_baselines_produce_tracks(circuit):
    ref, kappa = circuit
    raw, truth = simulate_lap(ref, kappa, REALISTIC, seed=10)
    cfg = MethodEConfig()
    for fn in (method_a, method_b, method_c, method_d):
        tr = fn(raw, ref, lines(truth), cfg)
        assert np.all(np.isfinite(tr.time_at(np.array([100.0, 3000.0]))))
