"""score_lap end to end on a synthetic lap with exact official events (known truth)."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from apex.alignment.method_e import LineStations, MethodEConfig
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap
from apex.alignment.types import TimingAnchors
from apex.corners.telemetry import LapTelemetry
from apex.validation.harness import predictive_eligibility, score_lap


@pytest.fixture(scope="module")
def scored():
    ref, kappa = figure_eight_circuit()
    raw, truth = simulate_lap(ref, kappa, SimOptions(lag=0.09, noise_free=True), seed=5)
    a = raw.anchors
    pred = LapTelemetry(
        raw=type(raw)(**{**raw.__dict__, "anchors": TimingAnchors(a.t_start, np.nan, np.nan,
                                                                   a.t_end)}),
        throttle_pct=np.full(len(raw.car_t), 50.0), brake=np.zeros(len(raw.car_t), bool),
        gear=np.full(len(raw.car_t), 5), rpm=np.full(len(raw.car_t), 10000.0),
        meta=dict(team="T", is_accurate=True, deleted=False, track_status="1",
                  pit_in=False, pit_out=False))
    lab = SimpleNamespace(driver="AAA", lap_number=1, t_s1=a.t_s1, t_s2=a.t_s2)
    lines = LineStations(truth.s1, truth.s2, truth.length)
    rows, est = score_lap(pred, lab, ref, lines, MethodEConfig(lam_c=1e7, compute_cov=False))
    return pd.DataFrame(rows), est, pred


def test_all_masks_and_methods_scored(scored):
    df, est, _ = scored
    sf = df[df["mask"] == "sf"]
    assert set(sf.method) == {"A", "B", "K0", "K1a", "K1b", "K1c", "D", "E-dist", "E-path",
                              "E-time"}
    assert (sf.fail == "").all()
    assert {"s1w", "s2w", "all"} <= set(df["mask"])
    assert np.isfinite(est["tau_sf"]) and np.isfinite(est["v_s1"])


def test_durations_exact_on_noise_free_synthetic_lap(scored):
    """Noise-free feeds: C-family durations are exact to < 1 ms; E-path (smoothing in the
    distance domain) within 10 ms (measured 4.9 ms)."""
    df, _, _ = scored
    sf = df[df["mask"] == "sf"].set_index("method")
    for m in ("K0", "K1b", "D", "K1c"):
        assert abs(sf.loc[m, "e_dur"]) < 1.0, m           # ms
    assert abs(sf.loc["E-path", "e_dur"]) < 10.0
    assert sf.loc["K0", "e_dur"] == pytest.approx(sf.loc["K1a", "e_dur"], abs=1e-6)


def test_primary_rows_carry_each_methods_own_crossing_rates(scored):
    """R-G2 (iv): q from the method's OWN trajectory at its predicted crossings (m/s)."""
    df, est, _ = scored
    sf = df[(df["mask"] == "sf") & (df.fail == "")].set_index("method")
    assert np.isfinite(sf[["q_s1", "q_s2"]].to_numpy(float)).all()
    assert (sf[["q_s1", "q_s2"]] > 5.0).all().all()
    assert sf.loc["K0", "q_s1"] == pytest.approx(est["v_s1"], rel=1e-12)
    assert sf.loc["K0", "q_s2"] == pytest.approx(est["v_s2"], rel=1e-12)


def test_canary_is_near_zero_for_near_hard_methods(scored):
    df, _, _ = scored
    can = df[df["mask"] == "all"]
    assert (can[["e_s1", "e_s2"]].abs() <= 1.0).all().all()


def test_predictive_eligibility_ignores_masked_interior(scored):
    _, _, pred = scored
    ok, reasons = predictive_eligibility(pred)
    assert ok, reasons


def test_k0_scored_end_to_end_when_the_shift_fit_fails(scored, monkeypatch):
    """Codex cycle 3 finding 2: anchors outside the C trajectory make the shift fit fail and
    return NaN rates; the conditioning diagnostics must not turn that into a K0 failure."""
    import apex.validation.harness as h

    ref, kappa = figure_eight_circuit()
    raw, truth = simulate_lap(ref, kappa, SimOptions(lag=0.09, noise_free=True), seed=5)
    _, _, pred = scored
    lab = SimpleNamespace(driver="AAA", lap_number=1, t_s1=raw.anchors.t_s1,
                          t_s2=raw.anchors.t_s2)
    lines = LineStations(truth.s1, truth.s2, truth.length)
    orig = h.candidates_from_c

    def outside(t, s, anc, cfg, return_failures=False):
        far = [(float(t[0]) - 5.0, 0.0), (float(t[-1]) + 5.0, lines.length)]
        return orig(t, s, far, cfg, return_failures=return_failures)

    monkeypatch.setattr(h, "candidates_from_c", outside)
    rows, est = h.score_lap(pred, lab, ref, lines, MethodEConfig(lam_c=1e7, compute_cov=False),
                            methods=("K0", "K1b", "D"), canary=False)
    df = pd.DataFrame(rows).set_index(["mask", "method"])
    assert df.loc[("sf", "K0"), "fail"] == ""
    assert abs(df.loc[("sf", "K0"), "e_dur"]) < 1.0
    assert df.loc[("sf", "D"), "fail"] != "" and df.loc[("sf", "K1b"), "fail"] != ""
    assert np.isnan(est["cond_sf"])
