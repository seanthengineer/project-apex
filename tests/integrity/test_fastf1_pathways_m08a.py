"""M08A source audit, executed: the FastF1 3.9.2 lap-parser pathways that M08 left "not
isolated" (report section 6.1, rows 22-25 and 27), each forced on a synthetic message stream.

Every assertion records observed parser behaviour, not a desired one. Two receipt-latency
patterns are used: L1 (S1 0.30 s, S2 0.20 s, S3 0.10 s; the finish message is the fastest)
and L2 (0.05 s, 0.30 s, 0.40 s; the S1 message is the fastest), as in the M08 fixtures.
"""

import numpy as np
import pandas as pd
import pytest

api = pytest.importorskip("fastf1._api")

from test_fastf1_pathways import TRUE, fmt, sec, ts  # noqa: E402

from apex.validation.stats import apply_rfail  # noqa: E402

L1, L2 = (0.30, 0.20, 0.10), (0.05, 0.30, 0.40)
S1_LAP2 = 5             # message index of lap 2's S1 value (2 header messages, 3 per lap)


def build(lat, reported=None, mutate=None) -> pd.DataFrame:
    rep = reported or TRUE
    msgs = [["00:10:00.000", {"InPit": False}], ["00:10:00.500", {"NumberOfLaps": 1}]]
    t = 600.4
    for n, (true, r) in enumerate(zip(TRUE, rep), start=2):
        msgs += [[t + true[0] + lat[0], {"Sectors": {"0": {"Value": fmt(r[0])}}}],
                 [t + sum(true[:2]) + lat[1], {"Sectors": {"1": {"Value": fmt(r[1])}}}],
                 [t + sum(true) + lat[2], {"Sectors": {"2": {"Value": fmt(r[2])}},
                                           "LastLapTime": {"Value": fmt(sum(true))},
                                           "NumberOfLaps": n}]]
        t += sum(true)
    if mutate:
        msgs = mutate(msgs)
    msgs.sort(key=lambda m: m[0] if isinstance(m[0], float) else 0.0)
    raw = [(ts(m[0]) if isinstance(m[0], float) else m[0], m[1]) for m in msgs]
    d, _ = api._laps_data_driver(raw, api.EMPTY_LAPS, "1")
    return pd.DataFrame(d)


def delta(a, b, col):
    return (sec(b[col]) - sec(a[col])).to_numpy()


def label(df):
    return (sec(df.Sector2SessionTime) - sec(df.Sector1SessionTime)).to_numpy()


def delayed(idx, d):
    def f(m):
        m[idx][0] += d
        return m
    return f


def with_value(lap, sector, e):
    rep = [list(x) for x in TRUE]
    rep[lap][sector] += e
    return [tuple(x) for x in rep]


@pytest.mark.parametrize("lat", [L1, L2])
@pytest.mark.parametrize("which", [0, 1, 2])
def test_row23_receipt_time_alone_moves_nothing_while_the_chain_is_earlier(lat, which):
    """S1ST/S2ST come from previous end + sector values whenever that is earlier than the
    receipt (row 8), so a receipt delay alone reaches no boundary and no label."""
    a, b = build(lat), build(lat, mutate=delayed(S1_LAP2 + which, 0.05))
    for c in ("Time", "Sector1SessionTime", "Sector2SessionTime", "LapTime"):
        assert np.nanmax(np.abs(delta(a, b, c))) == 0.0


@pytest.mark.parametrize("lat", [L1, L2])
def test_row23_a_late_s2_write_after_the_finish_message_stays_with_its_lap(lat):
    a, b = build(lat), build(lat, mutate=delayed(S1_LAP2 + 1, 25.0))
    for c in ("Time", "Sector2Time", "Sector2SessionTime"):
        assert np.nanmax(np.abs(delta(a, b, c))) == 0.0


def test_row24_a_negative_s3_value_error_moves_three_lap_ends_but_no_label():
    """L2: the S2 receipt + S3T candidate wins, so the end moves by e, and chaining carries
    it to the previous lap's end and into the next lap's interior session times. The S1-S2
    label (S2ST - S1ST) is unchanged on every lap."""
    a, b = build(L2), build(L2, with_value(1, 2, -0.05))
    np.testing.assert_allclose(delta(a, b, "Time"), [-0.05, -0.05, -0.05], atol=1e-6)
    np.testing.assert_allclose(label(b) - label(a), 0.0, atol=1e-6)
    c1 = build(L1, with_value(1, 2, -0.05))                  # L1: the S3 receipt wins
    np.testing.assert_allclose(delta(build(L1), c1, "Time"), 0.0, atol=1e-6)


@pytest.mark.parametrize("lat,label_shift", [(L1, -0.10), (L2, 0.25)])
def test_row24_a_positive_s3_value_error_drops_laptime_and_moves_the_label(lat, label_shift):
    """S3T + e breaks the sector sum: LapTime is set to NaT, the forward chain stops, and the
    interior session times fall back to receipt times, so the S1-S2 label moves by the
    receipt-latency difference (an S3 value reaches the S1-S2 label)."""
    a, b = build(lat), build(lat, with_value(1, 2, +0.05))
    assert pd.isna(b.LapTime.iloc[1]) and pd.notna(a.LapTime.iloc[1])
    np.testing.assert_allclose(delta(a, b, "Time"), 0.0, atol=1e-6)
    assert (label(b) - label(a))[1] == pytest.approx(label_shift, abs=1e-6)


@pytest.mark.parametrize("lat", [L1, L2])
def test_row24_an_s3_receipt_delay_alone_moves_nothing(lat):
    a, b = build(lat), build(lat, mutate=delayed(S1_LAP2 + 2, 0.05))
    for c in ("Time", "Sector1SessionTime", "Sector2SessionTime", "LapTime"):
        assert np.nanmax(np.abs(delta(a, b, c))) == 0.0


@pytest.mark.parametrize("lat", [L1, L2])
def test_row25_a_missing_s2_write_is_not_imputed(lat):
    """The imputation branch needs the missing sector to equal the previous lap's value; with
    distinct values the S2 fields stay missing and the label is unavailable."""
    def drop(m):
        return [x for i, x in enumerate(m) if i != S1_LAP2 + 1]
    a, b = build(lat), build(lat, mutate=drop)
    assert pd.isna(b.Sector2Time.iloc[1]) and pd.isna(b.Sector2SessionTime.iloc[1])
    assert sec(b.LapTime).iloc[1] == pytest.approx(sec(a.LapTime).iloc[1])
    np.testing.assert_allclose(delta(a, b, "Time"), 0.0, atol=1e-6)


@pytest.mark.parametrize("lat,label_shift", [(L1, 0.40), (L2, 0.75)])
def test_row25_a_repeated_s2_write_keeps_the_last_value_and_moves_the_label(lat, label_shift):
    """A second S2 message 0.5 s later with a value 50 ms larger: the last value wins, the
    sector sum no longer matches, LapTime is dropped, and the label moves by far more than
    the value change (receipt-time fallback)."""
    def repeat(m):
        m.append([m[S1_LAP2 + 1][0] + 0.5,
                  {"Sectors": {"1": {"Value": fmt(TRUE[1][1] + 0.05)}}}])
        return m
    a, b = build(lat), build(lat, mutate=repeat)
    assert sec(b.Sector2Time).iloc[1] - sec(a.Sector2Time).iloc[1] == pytest.approx(0.05)
    assert pd.isna(b.LapTime.iloc[1])
    assert (label(b) - label(a))[1] == pytest.approx(label_shift, abs=1e-6)


def test_row27_a_label_error_on_the_last_lap_chains_back_two_lap_ends():
    """L2, consistent error -0.05 on lap 3 (S1T + 0.05, S2T - 0.05 relative to the M08
    convention's sign): the end of lap 3 moves, and backward chaining carries the move to the
    ends of laps 2 and 1, so a lap's start can carry a label error from two laps later."""
    rep = [list(x) for x in TRUE]
    rep[2][0] += 0.05
    rep[2][1] -= 0.05
    a, b = build(L2), build(L2, [tuple(x) for x in rep])
    np.testing.assert_allclose(delta(a, b, "Time"), [-0.05, -0.05, -0.05], atol=1e-6)
    c = build(L1, [tuple(x) for x in rep])                   # L1: the S3 receipt wins
    np.testing.assert_allclose(delta(build(L1), c, "Time"), 0.0, atol=1e-6)


def test_row22_rfail_carries_one_lap_label_into_every_failed_laps_penalty():
    """The R-fail penalty is 2 x the largest |e| of frozen D on the circuit, and e is scored
    against the label. An error in ONE lap's label that becomes D's largest error therefore
    changes the scored error of every failed lap of every method on that circuit."""
    def table(label_err_ms):
        rows = []
        for lap, (eK, eD) in enumerate([(10.0, 20.0), (12.0, 30.0 + label_err_ms),
                                        (np.nan, 25.0)], start=1):
            for m, e in (("K0", eK), ("D", eD)):
                rows.append(dict(circuit="c", session="c", driver="X", lap_number=lap,
                                 method=m, e=e, fail="" if np.isfinite(e) else "R-cross"))
        return pd.DataFrame(rows)
    base, _ = apply_rfail(table(0.0))
    pert, _ = apply_rfail(table(50.0))
    pen = lambda d: float(d[(d.method == "K0") & (d.lap_number == 3)].e_scored.iloc[0])  # noqa: E731
    assert pen(base) == pytest.approx(60.0) and pen(pert) == pytest.approx(160.0)
    assert pen(pert) - pen(base) == pytest.approx(2 * 50.0)      # d penalty / d label = 2
