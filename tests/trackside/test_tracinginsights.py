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
