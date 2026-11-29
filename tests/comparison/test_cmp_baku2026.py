"""Regression against the published M03 and M04 records (needs the local Baku 2026 cache;
skipped in CI like the other Baku tests; about 4 minutes).

The integrated backend selects its battles in memory (no saved M03 table is read). In legacy
mode it must reproduce the published M04 tables of battle A (pole) and battle C (the
supplemental LAW vs BOR chapter): the same deciding laps, the same calibration set (counts,
reference length and both timing-line stations to the last digit) and the same circuit model
and descriptors. Default mode (cleaning before registration, gap-aware rules) is allowed to
differ for the reasons M05 documented; that comparison is in docs/research/m07/.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "data" / "cache" / "2026" / "2026-09-26_Azerbaijan_Grand_Prix"
M03 = ROOT / "docs" / "research" / "m03" / "results"
M04 = {"A": ROOT / "docs" / "research" / "m04" / "results",
       "C": ROOT / "docs" / "research" / "m04" / "supplemental" / "c-law-bor" / "results"}
LAPS = {"A": (("RUS", 25), ("LEC", 22)), "C": (("LAW", 9), ("BOR", 5))}
pytestmark = pytest.mark.skipif(not CACHE.exists(), reason="Baku 2026 FastF1 cache not present")


@pytest.fixture(scope="module")
def legacy(tmp_path_factory):
    from apex.comparison import run_qualifying_comparison
    out = {}
    for b in ("A", "C"):
        out[b] = run_qualifying_comparison(2026, "Azerbaijan Grand Prix", battle=b,
                                           legacy_m04=True, figures=False, timing_check=False,
                                           output_dir=tmp_path_factory.mktemp(f"m07{b}"),
                                           log=lambda *a: None)
    return out


def _compare(pub: pd.DataFrame, new: pd.DataFrame, tol=1e-6, *, require=()):
    cols = [c for c in pub.columns if c in new.columns]
    missing = [c for c in require if c not in cols]
    assert not missing, missing
    assert len(pub) == len(new)
    for c in cols:
        a, b = pub[c].reset_index(drop=True), new[c].reset_index(drop=True)
        if pd.api.types.is_numeric_dtype(a) and pd.api.types.is_numeric_dtype(b):
            assert (a.isna() == b.isna()).all(), c
            d = np.abs(a.to_numpy(float) - b.to_numpy(float))
            assert np.nanmax(d, initial=0.0) <= tol, (c, np.nanmax(d))
        else:
            assert (a.fillna("").astype(str) == b.fillna("").astype(str)).all(), c
    return cols


def test_integrated_discovery_reproduces_m03_primary_battles(legacy):
    new = pd.read_csv(legacy["A"].output_dir / "battles.csv", dtype=str)
    pub = pd.read_csv(M03 / "battles.csv", dtype=str)
    pub = pub[pub.primary == "True"].reset_index(drop=True)
    cols = [c for c in pub.columns if c in new.columns]
    assert len(cols) == len(pub.columns)
    assert (pub[cols].fillna("") == new[cols].fillna("")).all().all()
    assert list(new.driver_a) == ["RUS", "COL", "LAW"]
    assert list(new.margin_ms) == ["837", "92", "264"]


@pytest.mark.parametrize("battle", ["A", "C"])
def test_legacy_mode_reproduces_published_m04(legacy, battle):
    b = legacy[battle].battle(battle)
    (da, la), (db, lb) = LAPS[battle]
    assert (b.drivers["A"]["driver"], b.drivers["A"]["lap_number"]) == (da, la)
    assert (b.drivers["B"]["driver"], b.drivers["B"]["lap_number"]) == (db, lb)
    t, pub = b.tables, M04[battle]
    _compare(pd.read_csv(pub / "zones.csv"), t["zones"],
             require=("zone_id", "start_m", "end_m", "apex_ref_m", "entry_ref_m", "exit_ref_m"))
    _compare(pd.read_csv(pub / "official_sectors.csv"), t["official_sectors"], tol=0)
    _compare(pd.read_csv(pub / "checkpoints.csv"), t["checkpoints"])
    _compare(pd.read_csv(pub / "zone_deltas.csv"), t["zone_time_deltas"])
    _compare(pd.read_csv(pub / "zone_delta_summary.csv"), t["zone_time_summary"],
             require=("primary_delta_ms", "status"))
    _compare(pd.read_csv(pub / "event_comparison.csv"), t["event_comparison"])
    _compare(pd.read_csv(pub / "sampling.csv"), t["sampling"])
    d = t["descriptors_all_methods"]
    pub_d = pd.read_csv(pub / "descriptors_primary.csv")
    cols = _compare(pub_d, d[d.method == "D"].drop(columns="method"))
    assert set(pub_d.columns) - set(cols) <= {"method"}   # every published column compared
    cal = pd.read_csv(pub / "calibration_summary.csv").iloc[0]
    s = b.summary
    assert (s["calibration"]["geometry_laps"], s["calibration"]["profile_laps"]) == \
        (cal.geometry_laps, cal.profile_laps)
    ba = b.analysis
    assert ba.circuit.length == pytest.approx(cal.reference_length_m, abs=1e-9)
    assert ba.circuit.lines.s1 == pytest.approx(cal.s1_station_m, abs=1e-9)
    assert ba.circuit.lines.s2 == pytest.approx(cal.s2_station_m, abs=1e-9)


def test_legacy_battle_statuses(legacy):
    a, c = legacy["A"].battle("A"), legacy["C"].battle("C")
    assert a.status == "complete"
    assert {r.severity for r in a.reasons} == {"note"}
    assert {"track_status_not_green", "zone_times_unresolved"} <= {r.code for r in a.reasons}
    # LAW passed yellow-flagged MS4 and MS5 (as M04 found): context for the zones those
    # sectors overlap, not a downgrade of the whole comparison (M07 final rules)
    assert "yellow_flag_regions" in {r.code for r in c.reasons}
    marked = c.tables["corner_summary"].query("flag_context != ''")
    assert len(marked) and marked.flag_context.str.contains("LAW").all()
    assert len(marked) < len(c.tables["corner_summary"])     # other zones unaffected
