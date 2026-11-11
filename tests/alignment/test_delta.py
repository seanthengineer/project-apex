"""Pairwise time differences on the reference station axis."""

import numpy as np
import pytest

from apex.alignment.delta import delta_curve, section_delta
from apex.alignment.method_e import LineStations, MethodEConfig, fit_method_e
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap


@pytest.fixture(scope="module")
def tracks():
    ref, kappa = figure_eight_circuit()
    out = []
    for seed, off in ((1, 0.0), (2, -0.5)):
        raw, truth = simulate_lap(ref, kappa, SimOptions(speed_offset=off, lag=0.0), seed=seed)
        out.append((fit_method_e(raw, ref, LineStations(truth.s1, truth.s2, truth.length),
                                 MethodEConfig(lag=0.0)), truth))
    return out


def test_identity_delta_is_zero(tracks):
    (a, _), _ = tracks
    grid = np.linspace(0, 5000, 101)
    d, sd = delta_curve(a, a, grid)
    assert np.allclose(d, 0.0)


def test_antisymmetry(tracks):
    (a, _), (b, _) = tracks
    grid = np.linspace(0, 5000, 101)
    d_ab, _ = delta_curve(a, b, grid)
    d_ba, _ = delta_curve(b, a, grid)
    assert np.allclose(d_ab, -d_ba)


def test_delta_matches_truth_for_slower_lap(tracks):
    (a, ta), (b, tb) = tracks
    grid = np.linspace(0, ta.length, 201)
    d, sd = delta_curve(a, b, grid)
    # project convention (docs/methodology.md): DeltaT = T_A - T_B, positive = A takes longer
    truth = (ta.time_at(grid) - ta.time_at(0.0)) - (tb.time_at(grid) - tb.time_at(0.0))
    assert np.sqrt(np.mean((d - truth) ** 2)) < 0.05
    assert np.all(sd >= 0)


def test_section_delta_reports_uncertainty(tracks):
    (a, _), (b, _) = tracks
    dt, sd = section_delta(a, b, 1000.0, 1500.0)
    assert sd > 0


def test_section_delta_can_include_gap_uncertainty():
    ref, kappa = figure_eight_circuit()
    out = []
    for seed, outages in ((1, ()), (2, ((40.0, 41.5),))):
        raw, truth = simulate_lap(ref, kappa, SimOptions(lag=0.0, outages=outages), seed=seed)
        tr = fit_method_e(raw, ref, LineStations(truth.s1, truth.s2, truth.length),
                          MethodEConfig(lag=0.0))
        out.append((raw, tr))
    (ra, a), (rb, b) = out
    s_out = b.station_at(rb.anchors.t_start + 40.75)
    _, sd_model = section_delta(a, b, s_out - 100.0, s_out + 100.0)
    _, sd_full = section_delta(a, b, s_out - 100.0, s_out + 100.0, raw_a=ra, raw_b=rb)
    assert sd_full > sd_model + 0.03


def test_section_outside_coverage_raises(tracks):
    (a, ta), (b, _) = tracks
    with pytest.raises(ValueError):
        section_delta(a, b, -2000.0, 100.0)
