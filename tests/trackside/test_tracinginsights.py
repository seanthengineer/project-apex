"""TracingInsights archive: decoding, caching, failure modes and provider order (synthetic)."""
# ruff: noqa: E402
import gzip
import json
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

import pytest

pytest.importorskip("fastapi")

import numpy as np
import pandas as pd

from apex.trackside import acquire, observations, spatial
from apex.trackside import models as m
from apex.trackside import tracinginsights as ti
from apex.trackside.config import Config
from apex.trackside.jobs import ServiceError
from apex.trackside.provider import Provider
from apex.trackside.storage import Store

EVENT, YEAR = "Japanese Grand Prix", 2025
ITEM = SimpleNamespace(season=YEAR, event=EVENT, round=3)


def lap_rows():
    # VER laps 1 (out lap) and 2 (timed), lap 2 starts where lap 1 ends.
    rows = [dict(drv="VER", dNum="1", lap=1, time="None", lST=900.0, sesT=1000.0, del_=False),
            dict(drv="VER", dNum="1", lap=2, time=86.983, lST=1000.0, sesT=1086.983, del_=True)]
    table = {k: [] for k in ("sesT", "drv", "dNum", "time", "lap", "stint", "pout", "pin", "s1",
                             "s2", "s3", "s1T", "s2T", "s3T", "vi1", "vi2", "vfl", "vst", "pb",
                             "compound", "life", "fresh", "team", "lST", "lSD", "status", "pos",
                             "del", "delR", "ff1G", "iacc", "qs")}
    for r in rows:
        timed = r["time"] != "None"
        for key, value in dict(sesT=r["sesT"], drv=r["drv"], dNum=r["dNum"], time=r["time"],
                               lap=r["lap"], stint=1, pout=900.0 if not timed else "None",
                               pin="None", s1=30.0 if timed else "None", s2=40.0, s3=16.983,
                               s1T="None", s2T="None", s3T=r["sesT"], vi1=280.0, vi2=290.0,
                               vfl="None", vst=300.0, pb=timed, compound="SOFT", life=r["lap"],
                               fresh=True, team="Red Bull Racing", lST=r["lST"],
                               lSD="2025-04-05T06:01:37.132000000", status="1", pos="None",
                               delR="TRACK LIMITS" if r["del_"] else "None", ff1G=False,
                               iacc=timed, qs="Q1").items():
            table[key].append(value)
        table["del"].append(r["del_"])
    return table


def tel(times, base):
    n = len(times)
    return {"tel": {"time": times, "rpm": [11000.0 + i for i in range(n)],
                    "speed": [base + i for i in range(n)], "gear": [7] * n,
                    "throttle": [100.0] * n, "brake": [0] * n, "drs": [0] * n,
                    "x": [10.0 * i for i in range(n)], "y": [0.0] * n, "z": [0.0] * n}}


CLASSIFIED = [{"number": "1", "position": "1", "Q1": "1:27.943", "Q2": "1:27.502",
               "Q3": "1:26.983"}]


def write_archive(root, *, classification=True, event=EVENT, results=CLASSIFIED, driver="VER",
                  overrides=None):
    folder = root / str(YEAR) / EVENT / "Qualifying"
    laps = lap_rows()
    laps["drv"] = [driver] * len(laps["drv"])
    files = {
        "session_info.json": {
            "t0_date": "2025-04-05T05:46:21.880000", "session_start_time": 818.282,
            "track_status": {"Time": [0.0], "Status": ["1"], "Message": ["AllClear"]},
            "session_status": {"Time": [818.282], "Status": ["Started"]},
            "session_info": {"Meeting": {"Name": event, "Location": "Suzuka", "Number": 3,
                                         "Country": {"Name": "Japan"},
                                         "Circuit": {"Key": 46, "ShortName": "Suzuka"}},
                             "Type": "Qualifying", "StartDate": "2025-04-05T15:00:00",
                             "GmtOffset": "09:00:00"}},
        "session_laptimes.json": laps,
        "drivers.json": {"drivers": [{"driver": "VER", "team": "Red Bull Racing", "dn": "1",
                                      "fn": "Max", "ln": "Verstappen", "tc": "3671C6"}]},
        "rcm.json": {"time": ["2025-04-05T06:00:00.000000000"], "cat": ["Flag"],
                     "msg": ["GREEN LIGHT - PIT EXIT OPEN"], "status": ["None"], "flag": ["GREEN"],
                     "scope": ["Track"], "sector": ["None"], "dNum": ["None"], "lap": ["None"]},
        "VER/1_tel.json": tel([0.0, 50.0, 100.0], 100.0),
        "VER/2_tel.json": tel([0.0, 0.1, 40.0, 86.983], 200.0),
        **(overrides or {}),
    }
    for name, data in files.items():
        path = folder / f"{name}.gz"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(json.dumps(data).encode()))
    if classification:
        race = {"MRData": {"RaceTable": {"Races": [{
            "season": str(YEAR), "raceName": EVENT, "QualifyingResults": results}]}}}
        (root / str(YEAR) / "jolpica-qualifying-3.json.gz").write_bytes(
            gzip.compress(json.dumps(race).encode()))


def loaded(root, **kwargs):
    return ti.load(ITEM, ti.Archive(root, online=False), lambda *a: None, **kwargs)


def test_archive_session_matches_fastf1_columns_and_is_marked_interpolated(tmp_path):
    write_archive(tmp_path)
    s = loaded(tmp_path)
    laps = s.laps
    lap = laps.pick_laps(2).iloc[0]
    assert lap["LapTime"] == pd.Timedelta("0 days 00:01:26.983")
    assert lap["LapStartTime"] == pd.Timedelta(seconds=1000)
    assert pd.isna(laps.pick_laps(1).iloc[0]["LapTime"])
    assert lap["Deleted"] is True and lap["DeletedReason"] == "TRACK LIMITS"
    assert s.interpolated_telemetry and s.reasons[0].code == "telemetry_interpolated"
    result = s.results.iloc[0]
    assert result["Q3"] == pd.Timedelta("0 days 00:01:26.983") and result["Position"] == 1
    car = s.car_data["1"]
    # The shared lap boundary (session time 1000 s) appears once; every row is merged.
    assert car["SessionTime"].is_unique and set(car["Source"]) == {"merged"}
    assert len(car) == 6
    padded = lap.get_car_data(pad=1, pad_side="both")
    assert padded["SessionTime"].min() < lap["LapStartTime"]      # padding from lap 1
    assert s.race_control_messages["Time"].iloc[0] == pd.Timestamp("2025-04-05 06:00:00")
    with pytest.raises(LookupError):
        s.get_circuit_info()


@pytest.mark.parametrize("archive", [
    dict(classification=False),
    dict(results=[]),                                             # the event, but no rows
    dict(results=[CLASSIFIED[0] | {"number": "99"}]),            # rows for no listed driver
])
def test_missing_classification_is_unavailable_not_derived(tmp_path, archive):
    write_archive(tmp_path, **archive)
    s = loaded(tmp_path)
    assert s.results["Position"].isna().all() and s.results["Q1"].isna().all()
    assert "classification_unavailable" in {r.code for r in s.reasons}
    assert s._apex_results_derived is None and s.manifest["classification"] is None


def test_each_lap_keeps_its_own_boundary_sample(tmp_path):
    write_archive(tmp_path)
    s = loaded(tmp_path)
    lap1, lap2 = (s.laps.pick_laps(n).iloc[0] for n in (1, 2))
    # Session time 1000 s ends lap 1 (speed 102 in lap 1's file) and starts lap 2 (speed 200).
    assert lap2.get_car_data()["Speed"].iloc[0] == 200.0
    assert lap1.get_car_data()["Speed"].tolist() == [100.0, 101.0, 200.0]
    assert "Status" not in s.car_data["1"]           # no position status is invented


@pytest.mark.parametrize("broken", [
    {"brake": ["None", 1, 0, 0]},                    # never read as "brake off"
    {"speed": [200.0, 10 ** 400, 202.0, 203.0]},     # not a finite number
    {key: [] for key in ti.CAR_CHANNELS},            # an empty lap file
    {"brake": []},                                   # one channel truncated (Codex cycle 3)
    {"brake": [1]},
    {"brake": None},
    {"brake": "0000"},                               # not an array
    {"time": [0.0, 0.1, 40.0]},                      # fewer timestamps than values
    "no brake channel", "no samples", "not a record",
])
def test_a_lap_with_missing_or_invalid_car_values_has_no_telemetry(tmp_path, broken):
    from apex.trackside import inventory, series

    lap2 = tel([0.0, 0.1, 40.0, 86.983], 200.0)
    if broken == "no brake channel":
        del lap2["tel"]["brake"]
    elif broken == "no samples":
        lap2 = {"tel": None}
    elif broken == "not a record":
        lap2 = ["not", "a", "record"]
    else:
        lap2["tel"].update(broken)
    write_archive(tmp_path, overrides={"VER/2_tel.json": lap2})
    s = loaded(tmp_path)
    assert s.manifest["laps"] == [["VER", 1]] and s.manifest["incomplete"] == [["VER", 2]]
    assert loaded(tmp_path, manifest=s.manifest).manifest == s.manifest     # replays exactly
    # Lap 2 inherits nothing from the laps either side of it, anywhere downstream.
    row = s.laps.pick_laps(2).iloc[0]
    assert len(series.from_fastf1(s, row, YEAR)) == 0
    assert ("VER", 2) not in spatial.lap_telemetry(s) and ("VER", 1) in spatial.lap_telemetry(s)
    inv = inventory.build(s, "2025_Japanese_Grand_Prix")
    telemetry = dict(zip(inv.laps["lap_number"].astype(int), inv.laps["telemetry"]))
    assert telemetry[2] == "unavailable" and telemetry[1] == "available"


def test_offline_reload_rejects_a_changed_or_incomplete_cache(tmp_path):
    write_archive(tmp_path)
    manifest = loaded(tmp_path).manifest
    assert loaded(tmp_path, manifest=manifest).manifest == manifest
    folder = tmp_path / str(YEAR) / EVENT / "Qualifying"

    def refused(record=manifest):
        with pytest.raises(ServiceError) as error:
            loaded(tmp_path, manifest=record)
        assert error.value.detail.code == "tracinginsights_cache_mismatch"

    refused(manifest | {"version": "tracinginsights-v0"})
    drivers = gzip.decompress((folder / "drivers.json.gz").read_bytes()).replace(b"3671C6",
                                                                               b"000000")
    (folder / "drivers.json.gz").write_bytes(gzip.compress(drivers))
    refused()
    write_archive(tmp_path)
    (folder / "VER" / "2_tel.json.gz").unlink()
    refused()
    write_archive(tmp_path)
    (tmp_path / str(YEAR) / "jolpica-qualifying-3.json.gz").unlink()
    refused()
    write_archive(tmp_path)
    (folder / "drivers.json.gz").unlink()               # a required file, gone
    refused()


def test_damaged_cache_copies_are_controlled_failures(tmp_path):
    write_archive(tmp_path)
    folder = tmp_path / str(YEAR) / EVENT / "Qualifying"
    good = (folder / "drivers.json.gz").read_bytes()
    (folder / "drivers.json.gz").write_bytes(good[:10] + b"\xff" * 40)     # bad deflate data
    with pytest.raises(ServiceError) as error:
        loaded(tmp_path)
    assert error.value.detail.code == "tracinginsights_session_missing"


def test_archive_names_never_leave_the_cache(tmp_path):
    write_archive(tmp_path, driver="../../escape")
    with pytest.raises(ServiceError) as error:
        loaded(tmp_path)
    assert error.value.detail.code == "tracinginsights_invalid"
    archive = ti.Archive(tmp_path, online=False)
    for year, event, name in ((YEAR, EVENT, "../../../outside.json"), (YEAR, "../x", "a.json"),
                              (YEAR, EVENT, "/abs.json")):
        with pytest.raises(ServiceError) as error:
            archive.read(year, event, name)
        assert error.value.detail.code == "tracinginsights_invalid"


def test_truncated_and_malformed_responses_are_controlled_failures(tmp_path, monkeypatch):
    import http.client

    calls = []

    def truncated(url, timeout):
        calls.append(url)
        raise http.client.IncompleteRead(b"{")

    monkeypatch.setattr(ti, "_get", truncated)
    with pytest.raises(ServiceError) as error:
        ti.Archive(tmp_path / "online", online=True).read(YEAR, EVENT, "rcm.json")
    assert error.value.detail.code == "tracinginsights_unavailable" and len(calls) == 2
    write_archive(tmp_path, overrides={"drivers.json": ["not", "a", "record"]})
    with pytest.raises(ServiceError) as error:
        loaded(tmp_path)
    assert error.value.detail.code == "tracinginsights_invalid"
    laps = lap_rows()
    laps["lap"] = [1, 10 ** 400]
    write_archive(tmp_path, overrides={"session_laptimes.json": laps})
    with pytest.raises(ServiceError) as error:
        loaded(tmp_path)
    assert error.value.detail.code == "tracinginsights_invalid"


def test_reading_laps_stops_promptly_on_cancellation(tmp_path):
    from apex.trackside.jobs import Cancelled

    write_archive(tmp_path)
    calls = []

    def report(*args, **kwargs):
        calls.append(args)
        if len(calls) > 3:
            raise Cancelled

    with pytest.raises(Cancelled):
        ti.load(ITEM, ti.Archive(tmp_path, online=False), report)


def test_another_session_is_refused(tmp_path):
    write_archive(tmp_path, event="Chinese Grand Prix")
    with pytest.raises(ServiceError) as error:
        ti.load(ITEM, ti.Archive(tmp_path, online=False), lambda *a: None)
    assert error.value.detail.code == "tracinginsights_identity_unverified"


@pytest.mark.parametrize("damaged", [b"", gzip.compress(b""), gzip.compress(b"{trunc")])
@pytest.mark.parametrize("name", ["rcm.json", "VER/2_tel.json"])
def test_an_empty_or_undecodable_cache_copy_is_fetched_again(tmp_path, monkeypatch, damaged,
                                                             name):
    # gzip.decompress(b"") is b"" without an error, and JSON was parsed outside the recovery
    # boundary, so a zero-byte copy was reread forever (Codex cycle 3, finding 4).
    folder = tmp_path / str(YEAR) / EVENT / "Qualifying"
    path = folder / f"{name}.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(damaged)
    with pytest.raises(ti.Missing):
        ti.Archive(tmp_path, online=False).read(YEAR, EVENT, name)
    calls = []

    def ok(url, timeout):
        calls.append(url)
        return b'{"a": 1}'

    monkeypatch.setattr(ti, "_get", ok)
    assert ti.Archive(tmp_path, online=True).read(YEAR, EVENT, name)[0] == {"a": 1}
    assert len(calls) == 1
    assert json.loads(gzip.decompress(path.read_bytes())) == {"a": 1}     # repaired


def test_archive_fetch_caches_and_reports_failures(tmp_path, monkeypatch):
    archive = ti.Archive(tmp_path, online=True)
    calls = []

    def ok(url, timeout):
        calls.append(url)
        return b'{"a": 1}'

    monkeypatch.setattr(ti, "_get", ok)
    assert archive.read(YEAR, EVENT, "rcm.json")[0] == {"a": 1}
    assert ti.Archive(tmp_path, online=False).read(YEAR, EVENT, "rcm.json")[0] == {"a": 1}
    assert len(calls) == 1 and "Japanese%20Grand%20Prix/Qualifying/rcm.json" in calls[0]

    def missing(url, timeout):
        raise HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr(ti, "_get", missing)
    with pytest.raises(ti.Missing):
        archive.read(YEAR, EVENT, "weather.json")

    def down(url, timeout):
        raise URLError("unreachable")

    monkeypatch.setattr(ti, "_get", down)
    with pytest.raises(ServiceError) as error:
        archive.read(YEAR, EVENT, "drivers.json")
    assert error.value.detail.code == "tracinginsights_unavailable" and error.value.detail.retryable
    with pytest.raises(ServiceError) as error:      # a session with no archive copy
        ti.load(ITEM, ti.Archive(tmp_path / "none", online=False), lambda *a: None)
    assert error.value.detail.code == "tracinginsights_session_missing"


def test_merged_telemetry_never_reaches_the_research_reference():
    assert "research" not in spatial.reference_tiers(True)
    assert spatial.reference_tiers(False) == spatial.TIERS


def test_interpolated_laps_are_registered_only_by_the_fallback_methods(monkeypatch):
    from apex.corners.registration import METHODS

    tried = []

    def register(tel, ref, lines, method, cfg):
        tried.append(method)
        raise ValueError("not needed here")

    monkeypatch.setattr(spatial, "register", register)
    lap = SimpleNamespace(raw=SimpleNamespace(pos_t=np.ones(3)), label="lap")
    circuit = SimpleNamespace(ref=None, lines=None)
    spatial.role_tracks(lap, circuit, methods=spatial.INTERPOLATED_METHODS)
    assert tried == ["B", "C"] == list(spatial.INTERPOLATED_METHODS)
    tried.clear()
    spatial.role_tracks(lap, circuit)                 # original samples: every method, as before
    assert tried == list(METHODS)


def test_the_merged_reference_profile_is_registered_by_a_fallback_method(monkeypatch):
    # Codex review 2, finding 1: the relaxed reference registered its speed-profile laps with
    # D, the research method calibrated on original samples. Merged telemetry now uses C; the
    # research default (PRIMARY_METHOD) is unchanged when no method is given.
    import apex.corners.atlas as atlas
    from synthetic_laps import lap_set, no_markers, store_of

    seen = []
    original = atlas.register

    def register(tel, ref, lines, method, cfg):
        seen.append(method)
        return original(tel, ref, lines, method, cfg)

    monkeypatch.setattr(atlas, "register", register)
    store = store_of(lap_set(others=3))
    laps = list(store.laps.values())
    _, _, _ = atlas.build_circuit(laps, laps, no_markers())
    assert set(seen) == {atlas.PRIMARY_METHOD}
    seen.clear()
    circuit, _, _ = atlas.build_circuit(laps, laps, no_markers(), profile_method="C")
    assert set(seen) == {"C"} and circuit.info["registration"] == "C"

    passed = []
    monkeypatch.setattr(spatial, "build_tier",
                        lambda tier, *a, profile_method=None: passed.append(profile_method)
                        or SimpleNamespace(tier=tier))
    spatial.first_tier(store, set(), no_markers(), tiers=("relaxed",), profile_method="C")
    spatial.first_tier(store, set(), no_markers(), tiers=("relaxed",))
    assert passed == ["C", None]
    assert spatial.reference_profile_method(True) == "C"
    assert spatial.reference_profile_method(False) is None


PROVENANCE = m.Provenance(data_kind="provider", source=ti.SOURCE, source_version=ti.VERSION,
                          method_version="test", input_fingerprint="rev", source_refs=[])


@pytest.mark.parametrize("quantity", sorted(observations.SAMPLE_TIMED))
def test_sample_timed_quantities_are_withheld_for_interpolated_telemetry(quantity):
    row = dict(quantity=quantity, eligibility="exploratory", measurement_status="not_assessed",
               value_B=55.0, low_B=50.0, high_B=60.0, value_C=55.0, low_C=50.0, high_C=60.0,
               value_D=54.0, low_D=50.0, high_D=58.0)
    kept = observations.serialize(row, "A", PROVENANCE, method="C", research=False)
    assert kept.evidence_level == "exploratory"       # unchanged for original measurements
    held = observations.serialize(row, "A", PROVENANCE, method="C", research=False,
                                  interpolated=True)
    assert (held.evidence_level, held.value, held.per_method) == ("unavailable", None, {})
    assert held.missing == ["original_samples_required"]
    pair = observations.serialize(row | dict(delta=3.0, delta_C=3.0, delta_low=1.0,
                                             delta_high=5.0), "pair", PROVENANCE,
                                  research=False, interpolated=True, point_delta=False)
    assert pair.evidence_level == "unavailable"


def test_withheld_quantities_follow_the_controlled_comparison():
    # Controlled Suzuka 2025 Q comparison (development data; 98 laps, one reference, method C):
    # event locations moved by a median of 1.5-4.7 m (p95 up to 13 m), peak deceleration by
    # more than 0.1 g in 33% of zones, and the entry maximum speed, bounded by the deceleration
    # onset sample, by more than 2 km/h in 8.6%. Speeds at stations, gears, the minimum speed
    # and the exit acceleration exceeded their resolution in at most 1.2%.
    assert observations.SAMPLE_TIMED == {"lift", "brake_on", "decel_onset", "min_speed",
                                         "pickup", "full_throttle", "peak_decel_g",
                                         "entry_speed_max_kmh"}


def test_merged_values_state_that_feed_gaps_cannot_be_detected():
    # Codex review 2, finding 6: merged rows defeat the 0.6 s cadence rule, so a read the
    # original feed would refuse can be admitted (Suzuka: 1.2% of station speeds, 5.9% of
    # approach gears). The value stays exploratory and says so.
    row = dict(quantity="exit_ref_speed_kmh", eligibility="exploratory",
               measurement_status="not_assessed", value_C=200.0, low_C=199.0, high_C=201.0)
    merged = observations.serialize(row, "A", PROVENANCE, method="C", research=False,
                                    interpolated=True)
    original = observations.serialize(row, "A", PROVENANCE, method="C", research=False)
    assert observations.MERGED_LIMITATION in merged.limitations
    assert observations.MERGED_LIMITATION not in original.limitations
    pair = observations.serialize(row | dict(delta=3.0, delta_C=3.0, delta_low=1.0,
                                             delta_high=5.0, comparison="robust"), "pair",
                                  PROVENANCE, research=False, interpolated=True)
    assert pair.evidence_level == "exploratory"
    assert observations.MERGED_LIMITATION in pair.limitations
    held = observations.serialize(dict(row, quantity="lift"), "A", PROVENANCE, method="C",
                                  research=False, interpolated=True)
    assert held.limitations == []                     # nothing to qualify on a withheld value
    # Zone times cross their boundaries inside the same 0.6 s rule (Suzuka: 21 merged-only).
    comp = SimpleNamespace(provenance=PROVENANCE, alignment={"A": "approximate",
                                                             "B": "approximate"})
    times = observations.corner_time(comp, {"A": 5000.0, "B": 4950.0}, interpolated=True)
    assert all(observations.MERGED_LIMITATION in t.limitations for t in times)
    plain = observations.corner_time(comp, {"A": 5000.0, "B": 4950.0})
    assert not any(observations.MERGED_LIMITATION in t.limitations for t in plain)
    gone = observations.corner_time(comp, {"A": None, "B": 4950.0}, interpolated=True)
    assert [observations.MERGED_LIMITATION in t.limitations for t in gone] == [False, True, False]


def test_merged_zone_times_state_their_measured_sensitivity():
    # Codex cycle 3, finding 5. Controlled Suzuka 2025 Q comparison (development data, 19,716
    # lap pairs): a merged-telemetry zone time differs from the original-sample one by p95 23
    # ms; a difference between two laps by p95 31 ms, and 5% of 10-20 ms differences flip sign.
    comp = SimpleNamespace(provenance=PROVENANCE, alignment={"A": "approximate",
                                                             "B": "approximate"})
    times = {t.scope: t for t in observations.corner_time(comp, {"A": 5000.0, "B": 4950.0},
                                                          interpolated=True)}
    assert observations.MERGED_ZONE_TIME in times["A"].limitations
    assert observations.MERGED_ZONE_TIME in times["B"].limitations
    assert observations.MERGED_ZONE_DIFFERENCE in times["pair"].limitations
    assert times["pair"].value == 50 and times["pair"].evidence_level == "exploratory"
    plain = observations.corner_time(comp, {"A": 5000.0, "B": 4950.0})
    assert not any({observations.MERGED_ZONE_TIME, observations.MERGED_ZONE_DIFFERENCE}
                   & set(t.limitations) for t in plain)


@pytest.mark.parametrize("a, b, shown", [(5000.0, 4951.0, None), (5000.0, 5049.9, None),
                                         (5000.0, 4950.0, 50), (5000.0, 5060.0, -60),
                                         (5000.0, 4990.0, None)])
def test_merged_zone_time_differences_under_50_ms_are_not_shown(a, b, shown):
    # Owner decision (16 Dec 2026): a conservative display rule for merged telemetry, from the
    # development comparison (under 0.1% of differences from 50 ms changed sign), not a
    # validated threshold. The difference is withheld as within resolution; members stay.
    comp = SimpleNamespace(provenance=PROVENANCE, alignment={"A": "approximate",
                                                             "B": "approximate"})
    times = {t.scope: t for t in observations.corner_time(comp, {"A": a, "B": b},
                                                          interpolated=True)}
    pair = times["pair"]
    assert pair.value == shown and pair.evidence_level == "exploratory"
    if shown is None:
        assert "No resolved difference." in pair.limitations
        assert observations.MERGED_DISPLAY_RULE in pair.limitations
    else:
        assert observations.MERGED_DISPLAY_RULE not in pair.limitations
    assert times["A"].value == round(a, -1) and times["B"].value == round(b, -1)


def test_original_sample_zone_time_differences_keep_the_research_display_step():
    comp = SimpleNamespace(provenance=PROVENANCE, alignment={"A": "approximate",
                                                             "B": "approximate"})
    pair = {t.scope: t for t in observations.corner_time(comp, {"A": 5000.0, "B": 4980.0})}["pair"]
    assert pair.value == 20 and observations.MERGED_DISPLAY_RULE not in pair.limitations


def test_interpolated_values_report_only_the_methods_that_ran():
    row = dict(quantity="min_speed_kmh", eligibility="exploratory",
               measurement_status="not_assessed", value_B=101.0, value_C=100.0, low_C=99.0,
               high_C=101.0, value_D=None, **{"value_E-path": None})
    record = observations.serialize(row, "A", PROVENANCE, method="C", research=False,
                                    interpolated=True)
    assert record.evidence_level == "exploratory" and record.value == 100
    assert set(record.per_method) == {"B", "C"}


def hosted(tmp_path, **kwargs):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026, fastf1_online=False, **kwargs)
    provider = Provider(config, Store(config.storage))
    item = provider.summary(2025, EVENT, 3, "Suzuka", "2025-04-05T06:00:00+00:00")
    provider.summaries[item.session_id] = item
    return provider, item


def test_hosted_acquisition_never_opens_fastf1_online(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)
    monkeypatch.setattr(acquire, "open_session", lambda *a, **k: pytest.fail("FastF1 online"))
    sentinel = object()
    monkeypatch.setattr(Provider, "_load_tracinginsights",
                        lambda self, it, report, offline: sentinel)
    assert provider.load(item.session_id, lambda *a: None) is sentinel


def test_hosted_failures_fall_back_to_openf1_then_fail_promptly(tmp_path, monkeypatch):
    from apex.trackside import openf1

    provider, item = hosted(tmp_path)
    order = []

    def archive_down(self, it, report, offline):
        order.append("tracinginsights")
        raise ServiceError(503, "tracinginsights_unavailable", "down", retryable=True)

    def openf1_down(self, it, report, offline):
        order.append("openf1")
        raise ServiceError(503, "historical_feed_unavailable", "down", retryable=True)

    monkeypatch.setattr(acquire, "open_session", lambda *a, **k: pytest.fail("FastF1 online"))
    monkeypatch.setattr(Provider, "_load_tracinginsights", archive_down)
    monkeypatch.setattr(openf1.OpenF1, "load", openf1_down)
    with pytest.raises(ServiceError) as error:
        provider.load(item.session_id, lambda *a: None)
    assert error.value.detail.code == "provider_unavailable" and error.value.detail.retryable
    assert order == ["tracinginsights", "openf1"]
    assert provider.catalogue().sessions[0].availability == "temporarily_inaccessible"


def cached_fastf1(tmp_path, provider, item):
    folder = tmp_path / "inputs" / "2025" / "2025-04-06_Japanese_Grand_Prix" / "2025-04-05_Qualifying"
    folder.mkdir(parents=True)
    (folder / "car_data.ff1pkl").write_bytes(b"car")
    provider.source_files[item.session_id] = (tmp_path / "inputs", folder)
    return folder


def test_hosted_mode_never_downloads_weather_through_fastf1(tmp_path, monkeypatch):
    from apex.trackside.provider import Loaded

    provider, item = hosted(tmp_path)
    cached_fastf1(tmp_path, provider, item)                # an input session without weather
    assert not provider.weather_supplement_pending(item.session_id)
    monkeypatch.setattr(acquire, "has_weather", lambda session: False)
    monkeypatch.setattr(acquire, "supplement_weather",
                        lambda *a, **k: pytest.fail("FastF1 online"))
    session = SimpleNamespace(api_path="/static/2025/2025-04-06_Japanese_Grand_Prix/x/")
    result = Loaded(session, item, "rev", {}, None)
    assert provider._ensure_weather(result, tmp_path / "inputs", lambda *a: None) is result


def test_revisions_identify_the_provider_that_loaded(tmp_path):
    import fastf1

    from apex.comparison.fia import REGISTRY
    from apex.trackside.storage import digest

    provider, item = hosted(tmp_path)
    key = item.session_id
    folder = cached_fastf1(tmp_path, provider, item)
    # The revision formula before the archive existed (HEAD a872ccb).
    registered = provider.registry.get((item.season, item.event))
    fia = [provider.config.fia_dir / registered.transcription] if registered else []
    original = provider.store.fingerprint([REGISTRY, folder / "car_data.ff1pkl", *fia],
                                          digest([key, fastf1.__version__, None]))
    assert provider.fingerprint(key) == original
    provider.store.write("tracinginsights-index", key, {"laps": [], "version": ti.VERSION})
    assert provider.fingerprint(key) == original          # an archive copy never changes it
    archive = provider.fingerprint(key, "tracinginsights")
    assert archive not in (None, original)
    with provider.lock:
        provider.active[key] = "tracinginsights"           # the archive loaded this session
    assert provider.fingerprint(key) == archive
    with provider.lock:
        provider.active[key] = "fastf1"
    assert provider.fingerprint(key) == original


def test_openf1_never_shares_a_revision_with_fastf1(tmp_path):
    import fastf1

    from apex.comparison.fia import REGISTRY
    from apex.trackside.storage import digest

    provider, item = hosted(tmp_path)
    key = item.session_id
    index = {"session_key": 1, "snapshot_sha256": "abc"}
    provider.store.write("alternate-index", key, index)
    registered = provider.registry.get((item.season, item.event))
    fia = [provider.config.fia_dir / registered.transcription] if registered else []
    alone = provider.fingerprint(key, "openf1")
    # Without FastF1 inputs the OpenF1 revision is computed exactly as before.
    assert alone == provider.store.fingerprint([REGISTRY, *fia],
                                               digest([key, fastf1.__version__, index]))
    cached_fastf1(tmp_path, provider, item)
    assert provider.fingerprint(key, "openf1") not in (None, provider.fingerprint(key, "fastf1"))


def test_the_loading_provider_survives_a_restart(tmp_path):
    provider, item = hosted(tmp_path)
    key = item.session_id
    provider.store.write("alternate-index", key, {"session_key": 1})
    provider.store.write("tracinginsights-index", key, {"laps": [], "version": ti.VERSION})
    assert provider.fingerprint(key) == provider.fingerprint(key, "tracinginsights")
    provider._openf1_revision(key)                      # OpenF1 loaded it after the archive failed
    revision = provider.fingerprint(key)
    assert revision == provider.fingerprint(key, "openf1")
    again = Provider(provider.config, Store(provider.config.storage))
    again.summaries[key] = item
    assert again.fingerprint(key) == revision


def test_an_outdated_archive_record_never_supplies_a_revision(tmp_path):
    provider, item = hosted(tmp_path)
    key = item.session_id
    provider.store.write("tracinginsights-index", key, {"laps": [], "version": "tracinginsights-v1"})
    assert provider.fingerprint(key) is None
    provider.store.write("alternate-index", key, {"session_key": 1})
    assert provider.fingerprint(key) == provider.fingerprint(key, "openf1")


def test_job_time_limits_pass_through_the_provider(tmp_path, monkeypatch):
    provider, item = hosted(tmp_path)

    def late(self, it, report, offline):
        raise ServiceError(504, "processing_timeout", "late", retryable=True)

    monkeypatch.setattr(Provider, "_load_tracinginsights", late)
    with pytest.raises(ServiceError) as error:
        provider.load(item.session_id, lambda *a: None)
    assert error.value.detail.code == "processing_timeout"
    assert item.session_id not in provider.failed


def test_hosted_schedule_refresh_never_uses_the_signed_in_backend(tmp_path, monkeypatch):
    import fastf1

    backends = []

    def schedule(year, include_testing=False, backend=None):
        backends.append(backend)
        raise ValueError("no schedule")

    monkeypatch.setattr(fastf1, "get_event_schedule", schedule)
    provider, _ = hosted(tmp_path)
    provider.config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                             tmp_path / "fia", start_year=2025, last_year=2025,
                             fastf1_online=False)
    provider.refresh(lambda *a: None)
    assert backends == ["fastf1", "ergast"]


# ------------------------------------------------------------------ verified-round route
# A consistent synthetic round-route session: Jolpica names the event differently; two cars,
# every official time a lap of that car in its segment; explicit round, schedule, catalogue UTC.
ROUND_NAME = "Japanese Grand Prix at Suzuka"
ROUND_ITEM = SimpleNamespace(season=YEAR, event=EVENT, round=3, date="2025-04-05T06:00:00+00:00")
ROUND_ROWS = [{"number": "1", "position": "1", "Driver": {"code": "VER"}, "Q1": "1:26.983"},
              {"number": "4", "position": "2", "Driver": {"code": "NOR"}, "Q1": "1:27.500"}]
SCHEDULE = {"MRData": {"RaceTable": {"season": str(YEAR), "Races": [
    {"season": str(YEAR), "round": "3", "raceName": ROUND_NAME,
     "Circuit": {"Location": {"locality": "Suzuka"}}, "date": "2025-04-06",
     "Qualifying": {"date": "2025-04-05", "time": "06:00:00Z"}}]}}}
# The name-route record the reader wrote at 54e1399, before the round route existed.
NAME_ROUTE_RECORD = (
    '{"classification":"1da98d697b1e907fe75ad87c57732a5154b49584e6198dd3b1a07344bd8e37c9",'
    '"event":"Japanese Grand Prix","files":{'
    '"VER/1":"8f755385960c69aec616e051ac4a26920bc7b285ffe4b46bcfbaff73de2f4876",'
    '"VER/2":"15aed66ac362b3ed5383bff5c6a1f48001e4c6008997a739b8e7657064e2a464",'
    '"drivers.json":"ec389b4df56157caffd111659a992faf000068fd3d41e09fca2244d9f19fcc47",'
    '"rcm.json":"801702dbea8eaa557b7f16b26e2bb7a0c35f01e1c682a0b29f82b90d3726e625",'
    '"session_info.json":"33010cc5eac957887357f90606e0f5a7caa76ca393b71f8e743dd2e4ca87291d",'
    '"session_laptimes.json":"e897a5c91a751952dfd63de146ce067592bce75ee0cc2f0bc7d0abae86bd68d6"},'
    '"incomplete":[],"laps":[["VER",1],["VER",2]],"version":"tracinginsights-v2","year":2025}')
ROUND_KEYS = {"classification_basis", "schedule", "catalogue_qualifying_utc",
              "classification_check"}


def two_car_laps():
    laps = lap_rows()
    laps["del"] = [False, False]
    laps["delR"] = ["None", "None"]
    for key in list(laps):
        laps[key] = laps[key] * 2
    laps["drv"] = ["VER", "VER", "NOR", "NOR"]
    laps["dNum"] = ["1", "1", "4", "4"]
    laps["time"] = ["None", 86.983, "None", 87.5]
    laps["lST"] = [900.0, 1000.0, 905.0, 1005.0]
    laps["sesT"] = [1000.0, 1086.983, 1005.0, 1092.5]
    laps["s3T"] = laps["sesT"]
    return laps


def write_round_archive(root, *, rows=ROUND_ROWS, race_name=ROUND_NAME, meeting_number=3,
                        season=str(YEAR), laps=None, extra_drivers=(), rcm=None):
    info = {"t0_date": "2025-04-05T05:46:21.880000", "session_start_time": 818.282,
            "track_status": {"Time": [0.0], "Status": ["1"], "Message": ["AllClear"]},
            "session_status": {"Time": [818.282, 2000.0], "Status": ["Started", "Finished"]},
            "session_info": {"Meeting": {"Name": EVENT, "Location": "Suzuka",
                                         "Number": meeting_number, "Country": {"Name": "Japan"},
                                         "Circuit": {"Key": 46, "ShortName": "Suzuka"}},
                             "Type": "Qualifying", "StartDate": "2025-04-05T15:00:00",
                             "GmtOffset": "09:00:00"}}
    drivers = {"drivers": [
        {"driver": "VER", "team": "Red Bull Racing", "dn": "1", "fn": "Max", "ln": "Verstappen"},
        {"driver": "NOR", "team": "McLaren", "dn": "4", "fn": "Lando", "ln": "Norris"},
        *extra_drivers]}
    write_archive(root, classification=False, overrides={
        "session_info.json": info, "session_laptimes.json": laps or two_car_laps(),
        "drivers.json": drivers, "NOR/1_tel.json": tel([0.0, 50.0, 100.0], 100.0),
        "NOR/2_tel.json": tel([0.0, 0.1, 40.0, 87.5], 200.0), **({"rcm.json": rcm} if rcm else {})})
    race = {"MRData": {"RaceTable": {"season": season, "round": "3", "Races": [{
        "season": season, "round": "3", "raceName": race_name, "QualifyingResults": rows}]}}}
    (root / str(YEAR) / "jolpica-qualifying-3.json.gz").write_bytes(
        gzip.compress(json.dumps(race).encode()))


def serve(monkeypatch, schedule=SCHEDULE, calls=None, extra=None):
    """Mirrors answer 404 except for the season schedule (and any `extra` URL fragments)."""
    body = json.dumps(schedule).encode()

    def fetch(url, timeout):
        if calls is not None:
            calls.append(url)
        if url == ti.JOLPICA_SCHEDULE.format(year=YEAR):
            return body
        for fragment, payload in (extra or {}).items():
            if fragment in url:
                return payload
        raise HTTPError(url, 404, "Not Found", None, None)

    monkeypatch.setattr(ti, "_get", fetch)
    return body


def round_loaded(root, *, online=True, item=ROUND_ITEM, **kwargs):
    return ti.load(item, ti.Archive(root, online=online), lambda *a: None, **kwargs)


def schedule_path(root, sha):
    return root / str(YEAR) / f"jolpica-schedule.{sha}.json.gz"


def never(*args, **kwargs):
    pytest.fail("the round route ran")


def test_name_route_record_bytes_are_unchanged(tmp_path):
    import fastf1

    from apex.trackside.provider import REGISTRY
    from apex.trackside.storage import digest

    provider, item = hosted(tmp_path)
    root = provider.config.tracinginsights_cache
    write_archive(root)
    record = loaded(root).manifest
    assert json.dumps(record, sort_keys=True, separators=(",", ":")) == NAME_ROUTE_RECORD
    provider.store.write("tracinginsights-index", item.session_id, record)
    registered = provider.registry.get((item.season, item.event))
    fia = [provider.config.fia_dir / registered.transcription] if registered else []
    assert provider.fingerprint(item.session_id) == provider.store.fingerprint(
        [REGISTRY, *fia], digest([item.session_id, fastf1.__version__, "tracinginsights",
                                  json.loads(NAME_ROUTE_RECORD)]))


def test_name_route_never_builds_lap_evidence(tmp_path, monkeypatch):
    write_archive(tmp_path)
    monkeypatch.setattr(ti, "lap_evidence", never)
    monkeypatch.setattr(ti.Archive, "schedule", never)
    s = loaded(tmp_path)
    assert s.results["Position"].iloc[0] == 1 and s.manifest["classification"]
    assert "classification_matched_by_round" not in {r.code for r in s.reasons}
    assert getattr(s, "classification_basis", None) == "name"


@pytest.mark.parametrize("race_name", [None, "", "   ", {}, True, ["Japanese Grand Prix"]])
def test_a_missing_or_malformed_race_name_is_never_round_routed(tmp_path, monkeypatch,
                                                                 race_name):
    write_round_archive(tmp_path, race_name=race_name)
    monkeypatch.setattr(ti, "lap_evidence", never)
    monkeypatch.setattr(ti.Archive, "schedule", never)
    s = round_loaded(tmp_path, online=False)
    assert s.manifest["classification"] is None and not ROUND_KEYS & set(s.manifest)


def test_a_timed_car_hidden_by_a_duplicate_record_refuses(tmp_path, monkeypatch, caplog):
    """Codex implementation review: car 99, rostered and unclassified, has two records of lap
    1; the inventory keeps the first (no time), which hid its 88.000 s lap from membership."""
    laps = two_car_laps()
    for key in list(laps):
        laps[key] = laps[key] + laps[key][:1] * 2
    laps["drv"][-2:] = ["XXX", "XXX"]
    laps["dNum"][-2:] = ["99", "99"]
    laps["lap"][-2:] = [1, 1]
    laps["time"][-2:] = ["None", 88.0]
    write_round_archive(tmp_path, laps=laps, extra_drivers=[
        {"driver": "XXX", "team": "Other", "dn": "99", "fn": "X", "ln": "X"}])
    serve(monkeypatch)
    with caplog.at_level("WARNING", logger=ti.LOG.name):
        s = round_loaded(tmp_path)
    assert s.manifest["classification"] is None and "failed membership" in caplog.text


def round_evidence(root, laps=None):
    """lap_evidence for the round archive, read the way the reader reads it."""
    archive = ti.Archive(root, online=False)
    files = {name: archive.read(YEAR, EVENT, name)[0]
             for name in ("session_info.json", "session_laptimes.json", "drivers.json",
                          "rcm.json")}
    files["weather.json"] = None
    table = ti.lap_table(files["session_laptimes.json"]) if laps is None else laps
    return ti.lap_evidence(YEAR, EVENT, 3, files["session_info.json"], table, files)


@pytest.mark.parametrize("record, conflicting", [("identical", ()), ("pit out differs", ("1",))])
def test_duplicate_lap_records_conflict_unless_identical(tmp_path, record, conflicting):
    """Codex confirmation review: a same-time copy of a lap that differs in PitOutTime turns the
    kept record into an out lap; duplicates must agree on every field, not just the time."""
    laps = two_car_laps()
    for key in list(laps):
        laps[key] = laps[key][1:2] + laps[key]                   # VER lap 2, recorded twice
    if record == "pit out differs":
        laps["pout"][0] = 1000.0
    write_round_archive(tmp_path, laps=laps)
    evidence = round_evidence(tmp_path)
    assert evidence.duplicates == 1 and evidence.conflicting == conflicting


DELETION_RCM = {
    "time": ["2025-04-05T06:00:00.000000000", "2025-04-05T06:06:00.000000000"],
    "cat": ["Flag", "Other"],
    "msg": ["GREEN LIGHT - PIT EXIT OPEN",
            "CAR 1 (VER) TIME 1:26.983 DELETED - TRACK LIMITS AT TURN 1 LAP 3 15:04:20"],
    "status": ["None", "None"], "flag": ["GREEN", "None"], "scope": ["Track", "None"],
    "sector": ["None", "None"], "dNum": ["None", "1"], "lap": ["None", "3"]}


def test_a_deletion_the_audit_could_not_check_still_refuses_the_round_route(
        tmp_path, monkeypatch, caplog):
    """Codex confirmation review: when the validity audit cannot run, race control's deletion
    of VER's 1:26.983 left that lap eligible. (A deletion the audit pins is covered on 2026
    Bahrain, test_classification_recovery.test_recorded_unpinned_deletions.)"""
    from apex.trackside import inventory

    def unreadable(*args, **kwargs):
        raise TypeError("audit unavailable")

    monkeypatch.setattr(inventory, "match_deletions", unreadable)
    write_round_archive(tmp_path, rcm=DELETION_RCM)
    evidence = round_evidence(tmp_path)
    assert set(evidence.laps["validity"]) == {"unverified"} and evidence.lap_ends == {}
    assert [d[:3] for d in evidence.unpinned_deletions] == [("1", 86983, 3)]
    serve(monkeypatch)
    with caplog.at_level("WARNING", logger=ti.LOG.name):
        s = round_loaded(tmp_path)
    assert s.manifest["classification"] is None and "failed segment_times" in caplog.text


def test_laps_read_without_the_clock_pin_a_deletion_by_its_stated_time(tmp_path):
    """This archive has too few clock anchors, so its laps are read without the session clock
    (as 2026 São Paulo's). The audit still runs: the deletion states VER's 1:26.983, which
    names the lap, so that lap is deleted and nothing is left open."""
    write_round_archive(tmp_path, rcm=DELETION_RCM)
    evidence = round_evidence(tmp_path)
    assert evidence.lap_ends == {} and evidence.unpinned_deletions == ()
    deleted = evidence.laps[evidence.laps["validity"] == "deleted"]
    assert list(zip(deleted["driver_number"], deleted["lap_time_ms"])) == [("1", 86983)]


def test_unpinned_deletions_are_those_the_audit_did_not_establish():
    """Audited: open are the unmatched and ambiguous deletions and a pin that contradicts the
    stated time; a later reinstatement of the same car and time withdraws one."""
    def at(minute):
        return pd.Timestamp(f"2025-04-05T06:{minute:02d}:00Z")

    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap",
               "match_method", "stated_time_agrees", "lap_number"]
    rows = [(at(1), "1", "deleted", 90000, 3, "incident_time", True, 2),     # established
            (at(2), "1", "deleted", 91000, 4, "incident_time", False, 3),    # contradicted
            (at(3), "4", "deleted", None, None, "unmatched", None, None),    # open, undated
            (at(4), "4", "deleted", None, 6, "incident_time_tol", None, 5),  # established
            (at(5), "16", "deleted", 92000, 7, "ambiguous", None, None),     # reinstated below
            (at(6), "16", "reinstated", 92000, 7, "ambiguous", None, None),
            (at(7), "16", "deleted", 93000, None, "stated_time", True, 8),   # established
            (at(8), "44", "deleted", 94000, 9, "unmatched", None, None)]     # open
    inv = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns))
    assert ti._unpinned_deletions(None, inv) == (
        ("1", 91000, 4, at(2), None), ("4", None, None, at(3), None),
        ("44", 94000, 9, at(8), None))



@pytest.mark.parametrize("other_lap_time, open_", [(92000, True), (92500, False)])
def test_a_reinstatement_pinned_to_one_lap_withdraws_an_unpinned_deletion_only_there(
        other_lap_time, open_):
    """Codex release review: car 16 set 92000 ms in Q1 (lap 3) and, here, in Q2 (lap 8). A
    deletion stating that time without an incident clock could be either lap; a later
    reinstatement pinned to lap 8 says nothing about lap 3. With only one such lap it is the
    one the deletion meant, and the reinstatement withdraws it."""
    def at(minute):
        return pd.Timestamp(f"2025-04-05T06:{minute:02d}:00Z")

    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap",
               "match_method", "stated_time_agrees", "lap_number"]
    rows = [(at(5), "16", "deleted", 92000, None, "ambiguous", None, None),
            (at(6), "16", "reinstated", 92000, 9, "incident_time", True, 8)]
    laps = pd.DataFrame({"driver_number": ["16", "16", "16"], "lap_number": [3, 8, 9],
                         "lap_time_ms": [other_lap_time, 92000, 95000]})
    inv = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns), laps=laps)
    expected = (("16", 92000, None, at(5), None),) if open_ else ()
    assert ti._unpinned_deletions(None, inv) == expected
    # Without the car's laps nothing establishes that lap 8 was the only one: it stays open.
    bare = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns))
    assert ti._unpinned_deletions(None, bare) == (("16", 92000, None, at(5), None),)


def test_a_pinned_deletion_left_open_carries_its_lap():
    deleted = pd.Timestamp("2025-04-05T06:01:00Z")
    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap",
               "match_method", "stated_time_agrees", "lap_number"]
    rows = [(deleted, "3", "deleted", None, 12, "incident_time", None, 11),
            (deleted, "3", "reinstated", None, 12, "incident_time", None, 11)]   # tied
    inv = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns))
    assert ti._unpinned_deletions(None, inv) == (("3", None, 12, deleted, 11),)

def test_contradicted_pins_are_audit_matches_that_disagree_with_the_stated_time():
    """Owner ruling, 19 Dec 2026: a deletion or reinstatement the audit pinned to a lap whose
    time is not the time it states is passed to the verifier as (car, stated ms, lap)."""
    def at(minute):
        return pd.Timestamp(f"2025-04-05T06:{minute:02d}:00Z")

    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap",
               "match_method", "stated_time_agrees", "lap_number"]
    rows = [(at(5), "3", "reinstated", 115123, 12, "incident_time_tol", False, 11),
            (at(1), "1", "deleted", 90000, 3, "incident_time", True, 2),       # agrees
            (at(2), "1", "deleted", 91000, 4, "incident_time", False, 3),      # contradicted
            (at(3), "4", "deleted", None, 6, "incident_time_tol", None, 5),    # states no time
            (at(4), "16", "deleted", 92000, 7, "ambiguous", None, None)]       # not pinned
    inv = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns))
    assert ti._contradicted_pins(inv) == (("1", 91000, 3), ("3", 115123, 11))
    assert ti._contradicted_pins(SimpleNamespace(audited=True, deletions=None)) == ()
    assert ti._contradicted_pins(SimpleNamespace(audited=False, deletions=None)) == ()


def _deletion_frame(rows, columns):
    frame = pd.DataFrame(rows, columns=columns)
    for name in ("stated_time_ms", "rc_lap", "lap_number"):
        if name in frame:
            frame[name] = pd.array(frame[name], dtype="Int64")
    return frame


@pytest.mark.parametrize("reinstatement, open_", [
    (("2025-04-05T06:02:00Z", 95130, "incident_time", True), False),     # established
    (("2025-04-05T06:02:00Z", 115123, "incident_time", False), True),    # contradicts its pin
    ((None, 95130, "incident_time", True), True),                        # unknown order
    (("2025-04-05T06:00:30Z", 95130, "incident_time", True), False),     # earlier: no effect
    (("2025-04-05T06:01:00Z", 95130, "incident_time", True), True),      # tied: order unknown
])
def test_a_pinned_deletion_reopens_when_the_audit_restored_it_on_weak_evidence(
        reinstatement, open_):
    """Codex review cycle 3: the audit applies any reinstatement pinned to the lap, even one
    whose stated time contradicts the pin or whose publication time is unknown."""
    when, stated, method, agrees = reinstatement
    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap",
               "match_method", "stated_time_agrees", "lap_number"]
    deleted = pd.Timestamp("2025-04-05T06:01:00Z")
    rows = [(deleted, "3", "deleted", 95130, 12, "incident_time", True, 11),
            (pd.Timestamp(when) if when else pd.NaT, "3", "reinstated", stated, 12, method,
             agrees, 11)]
    inv = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns))
    expected = (("3", 95130, 12, deleted, 11),) if open_ else ()
    assert ti._unpinned_deletions(None, inv) == expected


def test_one_firm_restoration_does_not_outweigh_a_weak_one():
    """Codex review 4: the audit also applied a second reinstatement of unknown publication
    time, so the lap's restoration rests partly on weak evidence."""
    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap",
               "match_method", "stated_time_agrees", "lap_number"]
    deleted = pd.Timestamp("2025-04-05T06:01:00Z")
    rows = [(deleted, "3", "deleted", 95130, 12, "incident_time", True, 11),
            (pd.Timestamp("2025-04-05T06:02:00Z"), "3", "reinstated", 95130, 12,
             "incident_time", True, 11),
            (pd.NaT, "3", "reinstated", 95130, 12, "incident_time", True, 11)]
    inv = SimpleNamespace(audited=True, deletions=_deletion_frame(rows, columns))
    assert ti._unpinned_deletions(None, inv) == (("3", 95130, 12, deleted, 11),)


@pytest.mark.parametrize("when, car, stated, withdrawn", [
    ("2025-04-05T06:02:00", "3", 95130, True),
    (None, "3", 95130, False),
    ("2025-04-05T06:00:30", "3", 95130, False),
    ("2025-04-05T06:01:00", "3", 95130, False),         # tied (Codex review 4)
    ("2025-04-05T06:02:00", "3", 95131, False),         # another time (Codex review 4)
    ("2025-04-05T06:02:00", "4", 95130, False)])        # another car (Codex review 4)
def test_an_open_deletion_is_withdrawn_only_by_a_later_matching_reinstatement(
        monkeypatch, when, car, stated, withdrawn):
    """Unaudited: a reinstatement with no publication time, or an earlier one, withdraws
    nothing (Codex review cycle 3)."""
    from apex.qualifying import fastf1_adapter, laps

    columns = ["message_utc", "driver_number", "action", "stated_time_ms", "rc_lap"]
    deleted = pd.Timestamp("2025-04-05T06:01:00Z")
    rows = [(deleted, "3", "deleted", 95130, 12),
            (pd.Timestamp(when, tz="UTC") if when else pd.NaT, car, "reinstated", stated, 12)]
    monkeypatch.setattr(laps, "parse_deletion_messages",
                        lambda *a: _deletion_frame(rows, columns))
    monkeypatch.setattr(fastf1_adapter, "race_control_frame", lambda s: None)
    monkeypatch.setattr(fastf1_adapter, "gmt_offset", lambda s: None)
    inv = SimpleNamespace(audited=False, deletions=None)
    expected = () if withdrawn else (("3", 95130, 12, deleted, None),)
    assert ti._unpinned_deletions(None, inv) == expected


def test_an_overflowing_season_is_unavailable_not_an_error(tmp_path, monkeypatch):
    """Codex review cycle 3: JSON 1e309 decodes to infinity and int() overflowed."""
    write_round_archive(tmp_path)
    body = ('{"MRData": {"RaceTable": {"season": "2025", "round": "3", "Races": '
            '[{"season": 1e309, "raceName": "' + ROUND_NAME + '"}]}}}')
    (tmp_path / str(YEAR) / "jolpica-qualifying-3.json.gz").write_bytes(
        gzip.compress(body.encode()))
    serve(monkeypatch)
    s = round_loaded(tmp_path)
    assert s.manifest["classification"] is None
    assert "classification_unavailable" in {r.code for r in s.reasons}


@pytest.mark.parametrize("races", [[[]], [None], [{"season": None, "raceName": ROUND_NAME}],
                                   [{"season": "twenty", "raceName": ROUND_NAME}]])
def test_a_malformed_round_response_is_unavailable_not_an_error(tmp_path, monkeypatch, races):
    """Codex confirmation review: these shapes raised before the verifier could refuse them,
    failing the whole session as tracinginsights_invalid."""
    write_round_archive(tmp_path)
    body = {"MRData": {"RaceTable": {"season": str(YEAR), "round": "3", "Races": races}}}
    (tmp_path / str(YEAR) / "jolpica-qualifying-3.json.gz").write_bytes(
        gzip.compress(json.dumps(body).encode()))
    serve(monkeypatch)
    s = round_loaded(tmp_path)
    assert s.manifest["classification"] is None and not ROUND_KEYS & set(s.manifest)
    assert "classification_unavailable" in {r.code for r in s.reasons}


@pytest.mark.parametrize("race_name", [EVENT, ROUND_NAME])
def test_wrong_season_is_never_round_routed(tmp_path, monkeypatch, race_name):
    write_round_archive(tmp_path, season=str(YEAR - 1), race_name=race_name)
    monkeypatch.setattr(ti, "lap_evidence", never)
    monkeypatch.setattr(ti.Archive, "schedule", never)
    s = round_loaded(tmp_path, online=False)
    assert s.manifest["classification"] is None and not ROUND_KEYS & set(s.manifest)
    assert "classification_unavailable" in {r.code for r in s.reasons}


def test_round_route_accepts_and_records(tmp_path, monkeypatch):
    import hashlib

    write_round_archive(tmp_path)
    body = serve(monkeypatch)
    s = round_loaded(tmp_path)
    assert list(s.results["DriverNumber"]) == ["1", "4"]
    assert list(s.results["Position"]) == [1, 2]
    assert s.results["Q1"].iloc[1] == pd.Timedelta("0 days 00:01:27.500")
    codes = {r.code for r in s.reasons}
    assert "classification_matched_by_round" in codes and "classification_unavailable" not in codes
    assert s._apex_results_derived is False and s.classification_basis == "round"
    manifest = s.manifest
    sha = hashlib.sha256(body).hexdigest()
    assert manifest["classification_basis"] == "round" and manifest["schedule"] == sha
    assert manifest["catalogue_qualifying_utc"] == ROUND_ITEM.date
    check = manifest["classification_check"]
    assert check["official_times"] == 2 and check["segments_from"] in ("clock", "provider")
    assert json.loads(json.dumps(manifest)) == manifest          # stored as JSON, unchanged
    assert gzip.decompress(schedule_path(tmp_path, sha).read_bytes()) == body


@pytest.mark.parametrize("change, check", [
    (dict(meeting_number=4), "round"),
    (dict(rows=[ROUND_ROWS[0] | {"Q1": "1:26.984"}, ROUND_ROWS[1]]), "segment_times"),
    (dict(rows=ROUND_ROWS[:1]), "membership"),
])
def test_round_route_refusal_is_unavailable_and_logged(tmp_path, monkeypatch, caplog, change,
                                                       check):
    write_round_archive(tmp_path, **change)
    serve(monkeypatch)
    with caplog.at_level("WARNING", logger=ti.LOG.name):
        s = round_loaded(tmp_path)
    assert s.manifest["classification"] is None and not ROUND_KEYS & set(s.manifest)
    assert s.results["Position"].isna().all() and s._apex_results_derived is None
    assert "classification_unavailable" in {r.code for r in s.reasons}
    assert f"failed {check}" in caplog.text


def _battles(s):
    from apex.trackside import battles, inventory

    sid = f"{YEAR}_{EVENT}"
    inv = inventory.build(s, sid)
    pairs = inventory.lap_models(inv, sid=sid, source_ref="ref", research_available=False)
    laps = {lap.lap_id: lap for lap, _ in pairs}
    return battles.build(sid, s, laps, None, "ref", season=YEAR, round_number=3)[0]


def test_round_route_battles_are_limited(tmp_path, monkeypatch):
    from apex.trackside import battles

    write_round_archive(tmp_path)
    serve(monkeypatch)
    s = round_loaded(tmp_path)
    official = _battles(s)
    assert official and all("classification_matched_by_round" in {r.code for r in b.reasons}
                            for b in official)
    # Even a battle that would otherwise be complete is limited on this route.
    complete = battles._battle("sid", "A", "Q3", "complete", "provider_fallback",
                               {"A": None, "B": None}, [],
                               m.Classification(source_ref="ref",
                                                verification="provider_reported",
                                                ranks={"A": 1, "B": 2}))
    monkeypatch.setattr(battles, "_tier2", lambda *a: [complete])
    limited = _battles(s)
    assert [b.status for b in limited] == ["limited"]
    assert [r.code for r in limited[0].reasons] == ["classification_matched_by_round"]
    write_archive(tmp_path / "name")                              # the name route: unchanged
    assert _battles(loaded(tmp_path / "name"))[0].status == "complete"


def test_offline_reload_reproduces_round_route_record(tmp_path, monkeypatch):
    write_round_archive(tmp_path)
    serve(monkeypatch)
    manifest = json.loads(json.dumps(round_loaded(tmp_path).manifest))
    monkeypatch.setattr(ti, "_get", never)
    again = round_loaded(tmp_path, online=False, manifest=manifest)
    assert again.manifest == manifest and again.classification_basis == "round"
    assert list(again.results["Position"]) == [1, 2]


@pytest.mark.parametrize("damage", ["other bytes", "deleted"])
def test_schedule_wrong_hash_is_mismatch(tmp_path, monkeypatch, damage):
    write_round_archive(tmp_path)
    serve(monkeypatch)
    manifest = round_loaded(tmp_path).manifest
    path = schedule_path(tmp_path, manifest["schedule"])
    if damage == "deleted":
        path.unlink()
    else:
        path.write_bytes(gzip.compress(json.dumps(SCHEDULE, indent=1).encode()))   # valid JSON
    with pytest.raises(ServiceError) as error:
        round_loaded(tmp_path, online=False, manifest=manifest)
    assert error.value.detail.code == "tracinginsights_cache_mismatch"


def test_schedule_refresh_does_not_invalidate_other_manifest(tmp_path, monkeypatch):
    write_round_archive(tmp_path)
    serve(monkeypatch)
    manifest = round_loaded(tmp_path).manifest
    refreshed = json.loads(json.dumps(SCHEDULE))
    refreshed["MRData"]["total"] = "1"
    serve(monkeypatch, refreshed)
    _, sha = ti.Archive(tmp_path, online=True).schedule(YEAR)
    assert sha != manifest["schedule"]
    assert schedule_path(tmp_path, sha).is_file()
    assert schedule_path(tmp_path, manifest["schedule"]).is_file()
    monkeypatch.setattr(ti, "_get", never)
    assert round_loaded(tmp_path, online=False, manifest=manifest).manifest == manifest


def test_offline_reload_never_guesses_an_unpinned_schedule(tmp_path, monkeypatch):
    """A record without a pinned schedule (any record written before the round route) is
    reproduced offline even when a schedule copy is on disk: offline never picks one."""
    write_round_archive(tmp_path)
    legacy = round_loaded(tmp_path, online=False).manifest       # no schedule: unclassified
    assert legacy["classification"] is None and not ROUND_KEYS & set(legacy)
    serve(monkeypatch)
    ti.Archive(tmp_path, online=True).schedule(YEAR)             # a copy is now on disk
    monkeypatch.setattr(ti, "_get", never)
    again = round_loaded(tmp_path, online=False, manifest=legacy)
    assert again.manifest == legacy


def test_lap_evidence_is_built_without_the_classification(tmp_path, monkeypatch):
    """The segment and validity evidence must exist independently of the rows it verifies."""
    from apex.trackside import inventory

    write_round_archive(tmp_path)
    serve(monkeypatch)
    seen = []
    build = inventory.build

    def spy(session, sid):
        seen.append(session)
        return build(session, sid)

    monkeypatch.setattr(inventory, "build", spy)
    s = round_loaded(tmp_path)
    (evidence_session,) = seen
    assert evidence_session.results["Position"].isna().all()
    assert evidence_session.results["Q1"].isna().all() and evidence_session.car_data == {}
    monkeypatch.setattr(inventory, "build", build)
    shown = inventory.build(s, "site").laps                       # what the website shows
    evidence = ti.lap_evidence(YEAR, EVENT, 3, ti.Archive(tmp_path, online=False).read(
        YEAR, EVENT, "session_info.json")[0], s.laps, {
        "drivers.json": {"drivers": [{"dn": "1", "driver": "VER"}]}, "rcm.json": None})
    pd.testing.assert_series_equal(evidence.laps["segment"], shown["segment"].reset_index(
        drop=True), check_names=False)


def test_schedule_copies_are_named_by_their_full_checksum(tmp_path):
    archive = ti.Archive(tmp_path, online=False)
    a, b = "a" * 64, "a" * 20 + "b" * 44             # one 20-character prefix
    assert archive.schedule_path(YEAR, a) != archive.schedule_path(YEAR, b)
    assert archive.schedule_path(YEAR, a).name == f"jolpica-schedule.{a}.json.gz"


def test_the_verifier_sees_exactly_the_website_inventory(tmp_path, monkeypatch):
    """The evidence passed to verify_round equals, column for column, the inventory the
    website builds for the accepted session (whose results now hold the classification)."""
    from apex.trackside import inventory

    write_round_archive(tmp_path)
    serve(monkeypatch)
    seen = []
    verify = ti.verify_round

    def spy(*args):
        seen.append(args[-1])
        return verify(*args)

    monkeypatch.setattr(ti, "verify_round", spy)
    s = round_loaded(tmp_path)
    (evidence,) = seen
    assert s.classification_basis == "round"
    shown = inventory.build(s, "site").laps[list(evidence.laps.columns)].reset_index(drop=True)
    pd.testing.assert_frame_equal(evidence.laps, shown)
    assert evidence.timed_cars == {"1", "4"} and evidence.duplicates == 0


def test_indexed_files_cover_the_pinned_schedule(tmp_path, monkeypatch):
    write_round_archive(tmp_path)
    serve(monkeypatch)
    manifest = round_loaded(tmp_path).manifest
    files = dict(ti.indexed_files(tmp_path, ROUND_ITEM, manifest))
    assert files[schedule_path(tmp_path, manifest["schedule"])] == manifest["schedule"]
    with pytest.raises(ValueError):
        list(ti.indexed_files(tmp_path, ROUND_ITEM, manifest | {"schedule": "../../x"}))
