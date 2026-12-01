"""M08 R0 source audit, executed: FastF1's lap parser on synthetic message streams.

Each test forces one branch of fastf1._api._laps_data_driver (FastF1 3.9.2) that the M08 audit
classifies (report section 6), so the classification rests on executed code, not reading
alone (independent review cycle 1, finding 2). Tests only; src/ never imports FastF1 outside
the adapters.
"""

import pandas as pd
import pytest

api = pytest.importorskip("fastf1._api")


def ts(x):
    x = round(x, 3)
    return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}"


def fmt(v):
    return f"{v:.3f}" if v < 60 else f"{int(v // 60)}:{v % 60:06.3f}"


def stream(laps, lat):
    """laps: [(S1T, S2T, S3T)] true sector times; lat: receipt latency of the S1, S2, S3
    messages (s). Values may carry an error: (true, reported) pairs per sector."""
    raw = [("00:10:00.000", {"InPit": False}), ("00:10:00.500", {"NumberOfLaps": 1})]
    t = 600.4
    for n, sec in enumerate(laps, start=2):
        true = [s[0] for s in sec]
        rep = [s[1] for s in sec]
        raw += [(ts(t + true[0] + lat[0]), {"Sectors": {"0": {"Value": fmt(rep[0])}}}),
                (ts(t + sum(true[:2]) + lat[1]), {"Sectors": {"1": {"Value": fmt(rep[1])}}}),
                (ts(t + sum(true) + lat[2]), {"Sectors": {"2": {"Value": fmt(rep[2])}},
                                              "LastLapTime": {"Value": fmt(sum(true))},
                                              "NumberOfLaps": n})]
        t += sum(true)
    d, _ = api._laps_data_driver(raw, api.EMPTY_LAPS, "1")
    return pd.DataFrame(d)


TRUE = [(30.0, 40.0, 20.5), (30.2, 40.1, 20.4), (29.9, 40.3, 20.6)]


def with_error(e, lap=1, mode="consistent"):
    out = []
    for i, (a, b, c) in enumerate(TRUE):
        if i == lap:
            ra, rb = (a - e, b + e) if mode == "consistent" else (a, b + e)
        else:
            ra, rb = a, b
        out.append(((a, ra), (b, rb), (c, c)))
    return out


def sec(x):
    return x.dt.total_seconds()


def label(df):
    return sec(df.Sector2SessionTime) - sec(df.Sector1SessionTime)


def test_s3_receipt_wins_and_a_label_error_leaves_the_end_untouched():
    lat = (0.30, 0.20, 0.10)                        # the finish-line message is fastest
    a, b = stream(with_error(0.0), lat), stream(with_error(0.05), lat)
    assert (sec(a.Time) - sec(b.Time)).abs().max() < 1e-9
    assert sec(b.Sector2Time).iloc[1] - sec(a.Sector2Time).iloc[1] == pytest.approx(0.05)


def test_the_shared_pathway_is_sign_asymmetric():
    """The pathway M06's review named (S1 receipt + S2T + S3T sets the end) is one-sided.

    A NEGATIVE error makes that candidate the earliest: the end moves by e and the label
    with it (shared pathway). A POSITIVE error pushes it later than the forward chain
    (previous end + LapTime, unchanged), which then wins: the end stays put while the label
    still moves by e. An averaged slope over symmetric errors mixes the two cases."""
    lat = (0.05, 0.30, 0.40)
    a = stream(with_error(0.0), lat)
    neg, pos = stream(with_error(-0.05), lat), stream(with_error(0.05), lat)
    assert (sec(neg.Time) - sec(a.Time)).iloc[1] == pytest.approx(-0.05, abs=1e-6)
    assert (label(neg) - label(a)).iloc[1] == pytest.approx(-0.05, abs=1e-6)
    assert (sec(pos.Time) - sec(a.Time)).iloc[1] == pytest.approx(0.0, abs=1e-6)
    assert (label(pos) - label(a)).iloc[1] == pytest.approx(0.05, abs=1e-6)


def test_a_negative_error_propagates_backwards_to_the_previous_lap_end():
    """Backward chaining: previous end = end - LapTime when earlier, so the next lap's start
    (this lap's end) carries the NEXT lap's label error."""
    lat = (0.05, 0.30, 0.40)
    a, b = stream(with_error(0.0, lap=2), lat), stream(with_error(-0.05, lap=2), lat)
    d_end = sec(b.Time) - sec(a.Time)
    assert d_end.iloc[2] == pytest.approx(-0.05, abs=1e-6)
    assert d_end.iloc[1] == pytest.approx(-0.05, abs=1e-6)         # lap 2's end = lap 3 start


def test_an_inconsistent_error_that_breaks_the_sector_sum_drops_the_lap_time():
    lat = (0.30, 0.20, 0.10)
    b = stream(with_error(0.05, mode="s2only"), lat)
    assert pd.isna(b.LapTime.iloc[1])                    # integrity guard: sum > LapTime
    assert pd.notna(b.LapTime.iloc[0]) and pd.notna(b.LapTime.iloc[2])


def test_long_lap_times_are_kept_only_while_the_sector_sum_matches():
    """LastLapTime above 150 s is accepted only if it equals S1T + S2T + S3T at receipt."""
    lat = (0.30, 0.20, 0.10)
    slow = [((50.0, 50.0), (70.0, 70.0), (40.5, 40.5))]            # 160.5 s lap
    ok = stream(slow, lat)
    assert sec(ok.LapTime).iloc[0] == pytest.approx(160.5)
    cons = stream([((50.0, 49.9), (70.0, 70.1), (40.5, 40.5))], lat)   # sum preserved
    assert sec(cons.LapTime).iloc[0] == pytest.approx(160.5)
    brk = stream([((50.0, 50.0), (70.0, 70.1), (40.5, 40.5))], lat)    # sum broken
    assert pd.isna(brk.LapTime.iloc[0])
