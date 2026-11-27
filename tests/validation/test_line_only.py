"""Line-only lap boundaries (M06 continuation P3): the stream filter, and FastF1's own lap-end
derivation on a synthetic stream, documenting what interior sector messages contribute."""

import pandas as pd
import pytest

from apex.validation.fastf1_adapter import strip_interior_sector_messages

api = pytest.importorskip("fastf1._api")


def _stream(s1, s2, s3, lat, t0=100.0):
    """One driver, an out lap then two timed laps (official durations exact). Each sector
    message arrives `lat[(lap, sector)]` seconds after the true line crossing."""
    def ts(x):
        return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}"

    msgs, t = [(ts(t0 - 60.0), {"InPit": False})], t0         # pit exit, out lap starts
    msgs.append((ts(t + 0.5), {"NumberOfLaps": 1}))           # out lap ends at t0 (+0.5 s)
    for lap, (a, b, c) in enumerate(zip(s1, s2, s3), start=2):
        e1, e2, e3 = t + a, t + a + b, t + a + b + c
        msgs.append((ts(e1 + lat[(lap, 0)]), {"Sectors": {"0": {"Value": f"{a:.3f}"}}}))
        msgs.append((ts(e2 + lat[(lap, 1)]), {"Sectors": {"1": {"Value": f"{b:.3f}"}}}))
        msgs.append((ts(e3 + lat[(lap, 2)]), {
            "Sectors": {"2": {"Value": f"{c:.3f}"}}, "NumberOfLaps": lap,
            "LastLapTime": {"Value": f"{int((a + b + c) // 60)}:{(a + b + c) % 60:06.3f}"}}))
        t = e3
    return msgs


def _lap_ends(stream):
    """Derived lap ends of the two timed laps (FastF1 keeps no row for the untimed out lap)."""
    data, _ = api._laps_data_driver(stream, api.EMPTY_LAPS, "1")
    assert len(data["Time"]) == 2
    return [x.total_seconds() if pd.notna(x) else float("nan") for x in data["Time"]]


LAT = {(2, 0): 0.30, (2, 1): 0.05, (2, 2): 0.40, (3, 0): 0.20, (3, 1): 0.25, (3, 2): 0.15}


def test_strip_removes_only_interior_sectors():
    resp = [["00:00:01.000", {"Lines": {"1": {"Sectors": {"0": {"Value": "30.0"},
                                                       "2": {"Value": "20.0"}},
                                           "NumberOfLaps": 3},
                                     "44": {"Sectors": [{"Value": ""}]}}}],
            ["00:00:02.000", {"SessionPart": 2}]]
    out = strip_interior_sector_messages(resp)
    assert out[0][1]["Lines"]["1"]["Sectors"] == {"2": {"Value": "20.0"}}
    assert out[0][1]["Lines"]["1"]["NumberOfLaps"] == 3
    assert out[0][1]["Lines"]["44"]["Sectors"] == [{"Value": ""}]     # list left as given
    assert out[1] == resp[1]
    assert resp[0][1]["Lines"]["1"]["Sectors"]["0"] == {"Value": "30.0"}  # input untouched


def test_fastf1_lap_end_is_min_latency_and_independent_of_the_s1_s2_split():
    a = _lap_ends(_stream([30.0, 30.5], [40.0, 39.0], [20.0, 20.5], LAT))
    # same lap times and latencies, different S1/S2 split (the label) on both timed laps
    b = _lap_ends(_stream([31.0, 29.0], [39.0, 40.5], [20.0, 20.5], LAT))
    assert a == pytest.approx(b, abs=1e-9)
    # chain minimum: the earliest message of the run (lap 2 S2, +0.05 s) sets every lap end
    assert a[0] == pytest.approx(190.0 + 0.05, abs=1e-6)
    assert a[1] == pytest.approx(280.0 + 0.05, abs=1e-6)


def test_line_only_stream_uses_finish_line_messages_only():
    full = _stream([30.0, 30.5], [40.0, 39.0], [20.0, 20.5], LAT)
    wrapped = [[t, {"Lines": {"1": d}}] for t, d in full]
    only = [(t, c["Lines"]["1"]) for t, c in strip_interior_sector_messages(wrapped)]
    ends = _lap_ends(only)
    # without interior messages the chain minimum is the lap-3 finish message (+0.15 s)
    assert ends[0] == pytest.approx(190.0 + 0.15, abs=1e-6)
    assert ends[1] == pytest.approx(280.0 + 0.15, abs=1e-6)


def _parsed(stream):
    data, _ = api._laps_data_driver(stream, api.EMPTY_LAPS, "1")
    return {k: [x.total_seconds() if pd.notna(x) else float("nan") for x in data[k]]
            for k in ("Time", "Sector1Time", "Sector2Time", "Sector3Time")}


@pytest.mark.parametrize("x", [0.150, -0.150])
def test_label_counterfactual_leaves_fastf1_lap_ends_invariant(x):
    """LC: the S1 crossing moved x later (S1T + x, S2T - x, S1 message x later) changes the
    label but not FastF1's derived lap boundaries."""
    from apex.validation.fastf1_adapter import counterfactual_split_stream

    full = _stream([30.0, 30.5], [40.0, 39.0], [20.0, 20.5], LAT)
    wrapped = [[t, {"Lines": {"1": d}}] for t, d in full]
    cf = [(t, c["Lines"]["1"]) for t, c in counterfactual_split_stream(wrapped, x)]
    a, b = _parsed(full), _parsed(cf)
    assert b["Time"] == pytest.approx(a["Time"], abs=1e-9)               # predictor input
    assert b["Sector3Time"] == pytest.approx(a["Sector3Time"], abs=1e-9)
    assert [q - p for p, q in zip(a["Sector1Time"], b["Sector1Time"])] == pytest.approx([x, x])
    assert [q - p for p, q in zip(a["Sector2Time"], b["Sector2Time"])] == pytest.approx([-x, -x])


def test_counterfactual_keeps_stream_time_ordered_and_input_untouched():
    from apex.validation.fastf1_adapter import _clock_s, counterfactual_split_stream

    full = _stream([30.0, 30.5], [40.0, 39.0], [20.0, 20.5], LAT)
    wrapped = [[t, {"Lines": {"1": d}}] for t, d in full]
    snapshot = repr(wrapped)
    cf = counterfactual_split_stream(wrapped, 0.150)
    ts = [_clock_s(e[0]) for e in cf]
    assert ts == sorted(ts) and repr(wrapped) == snapshot
