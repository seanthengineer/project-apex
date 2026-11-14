"""Baku 2026 qualifying (M04 development session) and the tracked M04 result tables.

- Session tests need the local FastF1 cache with car and position telemetry (git-ignored);
  they are skipped without it, so CI runs only the result-table checks.
- Result-table checks read docs/research/m04/results/ (tracked) and verify the internal
  consistency that every M04 figure relies on.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/cache/2026/2026-09-26_Azerbaijan_Grand_Prix/2026-09-25_Qualifying"
RES = ROOT / "docs/research/m04/results"
M03 = ROOT / "docs/research/m03/results/selected_laps.csv"
needs_telemetry = pytest.mark.skipif(not (CACHE / "car_data.ff1pkl").exists(),
                                     reason="local FastF1 Baku 2026 Q telemetry cache absent")
needs_results = pytest.mark.skipif(not RES.exists(), reason="M04 results not published yet")


@pytest.fixture(scope="module")
def session():
    from apex.corners.fastf1_adapter import load_session

    return load_session(2026, "Azerbaijan Grand Prix", "Q", cache_dir=ROOT / "data/cache",
                        offline=True)


@needs_telemetry
def test_m03_lap_identities_and_telemetry_units(session):
    from apex.corners.fastf1_adapter import find_lap, lap_telemetry_from_fastf1
    from apex.corners.telemetry import sampling_summary

    sel = pd.read_csv(M03)
    pole = sel[sel.battle_id.str.endswith(":A")].set_index("role")
    for role in ("A", "B"):
        r = pole.loc[role]
        lap = find_lap(session, r.driver, int(r.provider_lap_number),
                       expected_lap_ms=int(r.official_ms))
        tel = lap_telemetry_from_fastf1(lap)
        m = tel.meta
        assert m["sector1_ms"] + m["sector2_ms"] + m["sector3_ms"] == int(r.official_ms)
        a = tel.raw.anchors
        inl = (tel.car_t >= a.t_start) & (tel.car_t <= a.t_end)
        v = tel.speed_kmh[inl]
        assert 60 < v.min() < 100 and 300 < v.max() < 360          # km/h, Baku
        assert np.all(v == np.round(v))                             # integer km/h channel
        assert tel.throttle_valid[inl].all()
        assert set(np.unique(tel.gear[inl])) <= set(range(1, 9))
        assert tel.brake.dtype == bool and 0 < tel.brake[inl].mean() < 0.4
        s = sampling_summary(tel)
        assert 0.2 < s["car_median_dt_s"] < 0.3 and s["car_max_gap_s"] < 1.5
        assert np.ptp(tel.raw.x) > 1000                             # metres, not 1/10 m


@needs_telemetry
def test_circuit_markers_are_in_metres(session):
    from apex.corners.fastf1_adapter import circuit_markers

    mk = circuit_markers(session)
    c = mk["corners"]
    assert list(c.label[:3]) == ["T1", "T2", "T3"] and len(c) == 20
    assert 500 < np.ptp(c.x_m) < 3000                                # Baku extent, metres


@needs_results
def test_published_tables_are_internally_consistent():
    off = pd.read_csv(RES / "official_sectors.csv").set_index("segment")
    assert off.loc[["S1", "S2", "S3"], "delta_ms"].sum() == off.loc["lap", "delta_ms"]
    sel = pd.read_csv(RES / "selected_laps.csv").set_index("role")
    assert (sel.official_ms == sel.fastf1_lap_ms).all()
    assert off.loc["lap", "delta_ms"] == sel.loc["A", "official_ms"] - sel.loc["B",
                                                                               "official_ms"]
    z = pd.read_csv(RES / "zones.csv")
    assert z.start_m.iloc[0] == 0 and np.allclose(z.end_m.iloc[:-1], z.start_m.iloc[1:])
    prov = json.loads((RES / "provenance.json").read_text(encoding="utf-8"))
    cal = pd.read_csv(RES / "calibration_summary.csv").iloc[0]
    assert z.end_m.iloc[-1] == pytest.approx(cal.reference_length_m)
    zd = pd.read_csv(RES / "zone_deltas.csv")
    ck = pd.read_csv(RES / "checkpoints.csv")
    fin = ck[ck.checkpoint == "finish"].set_index("method").model_delta_ms
    for m, g in zd.groupby("method"):
        assert g.delta_ms.sum() == pytest.approx(fin[m], abs=1e-6)
    d = ck[ck.method == prov["primary_method"]]
    assert (d.error_ms.abs() < 1.0).all()
    rep = pd.read_csv(RES / "consistency_report.csv")
    assert rep.passed.all()
    assert set(pd.read_csv(RES / "zone_delta_summary.csv").status) <= {"indicative",
                                                                      "unresolved"}
