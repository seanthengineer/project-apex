"""Verified-round recovery of a qualifying classification the provider names differently.

The verifier (apex.trackside.classification.verify_round) is exercised twice:

- on a synthetic 22-car knockout session built here, so every check runs in CI;
- on recorded sessions (2026 R15, R16, R17, R20; 2025 Azerbaijan; 2018 Italy) read from a
  local TracingInsights metadata cache with the raw Jolpica responses beside it. Provider rows
  and lap tables are not redistributed in the repository, so these tests skip, explicitly,
  when the cache is absent. Point APEX_CLASSIFICATION_EVIDENCE at the cache root (layout:
  {year}/{event}/Qualifying/*.json.gz, {year}/jolpica-qualifying-{round}.json.gz and
  {year}/jolpica-schedule.json.gz, the raw season schedule).

Every refusal case first shows that the unmutated case is accepted, then that the mutation
fails with exactly the named check, so a test cannot pass because an earlier check failed.
"""
import copy
import gzip
import json
import os
import re
from dataclasses import dataclass, replace
from pathlib import Path

import pandas as pd
import pytest

from apex.trackside import classification, tracinginsights as ti
from apex.trackside.classification import (ArchiveFacts, CatalogueFacts, LapEvidence,
                                           verify_round)

# ------------------------------------------------------------------ cases


@dataclass
class Case:
    round_response: dict
    schedule: dict
    requested_round: int
    catalogue: CatalogueFacts
    archive: ArchiveFacts
    roster: dict
    evidence: LapEvidence

    def verify(self):
        return verify_round(self.round_response, self.schedule, self.requested_round,
                            self.catalogue, self.archive, self.roster, self.evidence)

    @property
    def race(self):
        return self.round_response["MRData"]["RaceTable"]["Races"][0]

    @property
    def rows(self):
        return self.race["QualifyingResults"]

    def row_at(self, position):
        return next(r for r in self.rows if r["position"] == str(position))

    @property
    def schedule_row(self):
        return next(r for r in self.schedule["MRData"]["RaceTable"]["Races"]
                    if r["round"] == str(self.requested_round))

    def lap_times(self, car, segment):
        laps = self.evidence.laps
        mine = laps[(laps["driver_number"] == car) & (laps["segment"] == segment)]
        return {int(t) for t in mine["lap_time_ms"].dropna()}


def text(ms):
    minutes, rest = divmod(ms, 60_000)
    return f"{minutes}:{rest // 1000:02d}.{rest % 1000:03d}"


def ms(value):
    minutes, seconds = value.split(":")
    whole, frac = seconds.split(".")
    return (int(minutes) * 60 + int(whole)) * 1000 + int(frac)


CARS = ["1", "3", "4", "5", "6", "10", "11", "12", "14", "16", "18", "22", "23", "27", "30",
        "31", "41", "43", "44", "55", "63", "87"]
UNTIMED = "50"          # entered, set no lap time (an out lap only)


def synthetic() -> Case:
    """2026-style knockout: P1-10 run Q3, P11-16 stop in Q2, P17-22 stop in Q1, P23 untimed.

    Every car has an out lap, a slower valid lap and its official lap (its fastest) in each
    segment it ran, plus (car 4) a faster deleted lap in Q1. Segments come from the session
    clock."""
    rows, laps = [], []
    for p, car in enumerate(CARS, start=1):
        depth = 3 if p <= 10 else 2 if p <= 16 else 1
        times = {"Q1": 89_000 + 47 * p, "Q2": 88_500 + 43 * p, "Q3": 88_000 + 41 * p}
        row = {"number": car, "position": str(p), "Driver": {"code": f"D{car}"}}
        lap = 1
        for seg in ("Q1", "Q2", "Q3")[:depth]:
            row[seg] = text(times[seg])
            for time, validity, kind in ((None, "valid", "out_lap"),
                                         (times[seg] + 250, "valid", "timed"),
                                         (times[seg], "valid", "timed")):
                laps.append((car, lap, seg, time, validity, kind))
                lap += 1
        if car == "4":
            laps.append((car, lap, "Q1", times["Q1"] - 300, "deleted", "timed"))
        rows.append(row)
    rows.append({"number": UNTIMED, "position": "23", "Driver": {"code": f"D{UNTIMED}"}})
    laps.append((UNTIMED, 1, "Q1", None, "valid", "out_lap"))
    frame = pd.DataFrame(laps, columns=["driver_number", "lap_number", "segment", "lap_time_ms",
                                        "validity", "kind"])
    frame["lap_time_ms"] = frame["lap_time_ms"].astype("Int64")
    race = {"season": "2026", "round": "16", "raceName": "Synthetic Grand Prix in Elsewhere",
            "Circuit": {"Location": {"locality": "Kuala Lumpur"}}, "date": "2026-10-04",
            "QualifyingResults": rows}
    schedule_rows = [
        {"season": "2026", "round": str(n), "raceName": f"Round {n}",
         "Circuit": {"Location": {"locality": "Elsewhere"}}, "date": "2026-01-01",
         "Qualifying": {"date": f"2026-{(n % 12) + 1:02d}-0{(n % 7) + 1}", "time": "08:00:00Z"}}
        for n in (14, 15, 17)]
    schedule_rows.insert(2, {"season": "2026", "round": "16", "raceName": race["raceName"],
                             "Circuit": {"Location": {"locality": "Kuala Lumpur"}},
                             "date": "2026-10-04",
                             "Qualifying": {"date": "2026-10-03", "time": "08:00:00Z"}})
    return Case(
        round_response={"MRData": {"RaceTable": {"season": "2026", "round": "16",
                                                 "Races": [race]}}},
        schedule={"MRData": {"RaceTable": {"season": "2026", "Races": schedule_rows}}},
        requested_round=16,
        catalogue=CatalogueFacts(season=2026, round=16,
                                 qualifying_utc="2026-10-03T08:00:00+00:00"),
        archive=ArchiveFacts(meeting_number=16, start_date="2026-10-03T16:00:00",
                             gmt_offset="08:00:00", location="Kuala Lumpur"),
        roster={car: f"D{car}" for car in [*CARS, UNTIMED]},
        evidence=LapEvidence(laps=frame, segments_from="clock"))


# ------------------------------------------------------------------ recorded sessions

EVIDENCE = os.environ.get("APEX_CLASSIFICATION_EVIDENCE") or str(
    Path(__file__).resolve().parents[2] / "outputs/tmp/trackside-performance/evidence/cache")
# Catalogue qualifying times (SessionSummary.date) from the FastF1 schedule backend.
RECORDED = {
    "2026-r15": (2026, "Azerbaijan Grand Prix", 15, "2026-09-25T12:00:00+00:00"),
    "2026-r16": (2026, "Bahrain Grand Prix", 16, "2026-10-03T08:00:00+00:00"),
    "2026-r17": (2026, "Singapore Grand Prix", 17, "2026-10-10T13:00:00+00:00"),
    "2026-r20": (2026, "São Paulo Grand Prix", 20, "2026-11-07T18:00:00+00:00"),
    "2025-baku": (2025, "Azerbaijan Grand Prix", 17, "2025-09-20T12:00:00+00:00"),
    "2018-monza": (2018, "Italian Grand Prix", 14, "2018-09-01T13:00:00+00:00"),
}


def _raw(path):
    return json.loads(gzip.decompress(Path(path).read_bytes()))


def recorded_inputs(name):
    root = Path(EVIDENCE)
    year, event, rnd, utc = RECORDED[name]
    if not (root / str(year) / "jolpica-schedule.json.gz").is_file():
        pytest.skip(f"Recorded provider evidence is not redistributed; no cache at {root}")
    archive = ti.Archive(root, online=False)
    files = {}
    for file in ti.SESSION_FILES:
        try:
            files[file] = archive.read(year, event, file)[0]
        except ti.Missing:
            files[file] = None
    return root, files, ti.lap_table(files["session_laptimes.json"])


def recorded(name) -> Case:
    root, files, laps = recorded_inputs(name)
    year, event, rnd, utc = RECORDED[name]
    info = files["session_info.json"]
    return Case(round_response=_raw(root / str(year) / f"jolpica-qualifying-{rnd}.json.gz"),
                schedule=_raw(root / str(year) / "jolpica-schedule.json.gz"),
                requested_round=rnd,
                catalogue=CatalogueFacts(season=year, round=rnd, qualifying_utc=utc),
                archive=ti.archive_facts(info),
                roster=ti.roster(files["drivers.json"]),
                evidence=ti.lap_evidence(year, event, rnd, info, laps, files))


_CACHE: dict = {}


def case(name) -> Case:
    if name not in _CACHE:
        _CACHE[name] = synthetic() if name == "synthetic" else recorded(name)
    return copy.deepcopy(_CACHE[name])


# ------------------------------------------------------------------ accepted

def test_synthetic_session_is_accepted_with_its_observations():
    verdict = case("synthetic").verify()
    assert verdict.failed is None and verdict.race is not None
    check = verdict.check
    assert check["official_times"] == 22 + 16 + 10
    assert check["segments_from"] == "clock"
    assert check["untimed_rows"] == [UNTIMED]
    assert check["meeting_number_missing"] is False
    assert check["archive_start_offset_s"] == 0
    # Car 4's faster deleted Q1 lap is not its official time and changes nothing.
    assert check["multiple_matches"] == [] and check["matched_unverified_only"] == []
    assert check["duplicate_lap_records"] == 0
    json.dumps(check)                               # stored in the manifest as JSON


@pytest.mark.parametrize("name, times, source", [("2026-r16", 46, "clock"),
                                                 ("2026-r20", 47, "provider")])
def test_recorded_rounds_are_accepted(name, times, source):
    c = case(name)
    verdict = c.verify()
    assert verdict.failed is None, verdict.check
    assert verdict.check["official_times"] == times
    assert verdict.check["segments_from"] == source
    assert verdict.race == c.race                    # the provider rows, unchanged


@pytest.mark.parametrize("name, failed, detail", [("2025-baku", "segment_times", None),
                                                  ("2018-monza", "stages", "order_Q1")])
def test_recorded_refusals(name, failed, detail):
    verdict = case(name).verify()
    assert verdict.failed == failed and verdict.race is None
    if detail:
        assert verdict.check["detail"] == detail


@pytest.mark.parametrize("days", [-1, 1])
def test_one_calendar_day_either_side_is_the_same_weekend(days):
    c = case("synthetic")
    c.schedule_row["Qualifying"]["date"] = str(
        (pd.Timestamp("2026-10-03") + pd.Timedelta(days=days)).date())
    c.archive = replace(c.archive, start_date=str(
        pd.Timestamp(c.archive.start_date) + pd.Timedelta(days=days)).replace(" ", "T"))
    assert c.verify().failed is None


# ------------------------------------------------------------------ refusals

def absent(c, car, segment, value):
    """The mutated time must not be a lap of that car in that segment."""
    assert ms(value) not in c.lap_times(car, segment), (car, segment, value)


def _second_race(c):
    c.round_response["MRData"]["RaceTable"]["Races"].append(copy.deepcopy(c.race))


def _duplicate_schedule_row(c):
    c.schedule["MRData"]["RaceTable"]["Races"].append(copy.deepcopy(c.schedule_row))


def _drop(key, target="race"):
    def mutate(c):
        (c.race if target == "race" else c.schedule_row).pop(key)
    return mutate


def _season(target):
    def mutate(c):
        row = c.race if target == "race" else c.schedule_row
        row["season"] = str(int(row["season"]) - 1)
    return mutate


def _response_round(c):
    c.race["round"] = str(c.requested_round + 1)
    assert c.schedule_row                            # the requested round is still scheduled


def _archive_number(value):
    def mutate(c):
        c.archive = replace(c.archive, meeting_number=value(c))
    return mutate


def _schedule_date(days):
    def mutate(c):
        q = pd.Timestamp(c.catalogue.qualifying_utc).tz_convert("UTC").normalize()
        c.schedule_row["Qualifying"]["date"] = str((q + pd.Timedelta(days=days)).date())
    return mutate


def _archive_start(days):
    def mutate(c):
        q = pd.Timestamp(c.catalogue.qualifying_utc).tz_convert("UTC").tz_localize(None)
        start = q + pd.Timedelta(c.archive.gmt_offset) + pd.Timedelta(days=days)
        c.archive = replace(c.archive, start_date=start.isoformat())
    return mutate


def _missing_schedule_date(c):
    c.schedule_row.pop("Qualifying")


def _missing_archive(field):
    def mutate(c):
        c.archive = replace(c.archive, **{field: None})
    return mutate


def _missing_catalogue_date(c):
    c.catalogue = replace(c.catalogue, qualifying_utc=None)


def _leading_zero(c):
    row = c.row_at(5)
    c.roster["0" + row["number"]] = c.roster[row["number"]]
    row["number"] = "0" + row["number"]


def _duplicate_car(c):
    c.row_at(2)["number"] = c.row_at(1)["number"]


def _outside_roster(position, code=True):
    def mutate(c):
        row = c.row_at(position)
        assert "999" not in c.roster
        row["number"] = "999"
        if not code:
            row.pop("Driver", None)
        else:
            row["Driver"] = {"code": "ZZZ"}
    return mutate


def _untimed_substitute(c):
    """An unlisted car replaces the untimed row: results_table would drop it silently."""
    row = next(r for r in c.rows if not any(r.get(s) for s in ("Q1", "Q2", "Q3")))
    row["number"] = "999"
    row.pop("Driver", None)


def _contradicting_code(c):
    c.row_at(3)["Driver"]["code"] = "ZZZ"


def _position_gap(c):
    last = max(int(r["position"]) for r in c.rows)
    c.row_at(last)["position"] = str(last + 1)


def _missing_position(c):
    c.row_at(4).pop("position")


def _padded_position(c):
    c.row_at(4)["position"] = "04"


def _truncated(c):
    c.race["QualifyingResults"] = [c.row_at(1), c.row_at(2)]


def _no_segments(c):
    c.evidence = replace(c.evidence, segments_from="none")


def _all_times_blank(c):
    for row in c.rows:
        for seg in ("Q1", "Q2", "Q3"):
            row.pop(seg, None)


def _time_text(value):
    def mutate(c):
        c.row_at(1)["Q1"] = value
    return mutate


def _plus_one_ms(c):
    row = c.row_at(18)
    value = text(ms(row["Q1"]) + 1)
    absent(c, row["number"], "Q1", value)
    row["Q1"] = value


def _swap(a, b, position):
    def mutate(c):
        row = c.row_at(position)
        row[a], row[b] = row[b], row[a]
        absent(c, row["number"], a, row[a])
        absent(c, row["number"], b, row[b])
    return mutate


def _copied_q2_into_q3(c):
    target, source = c.row_at(10), c.row_at(11)
    absent(c, target["number"], "Q3", source["Q2"])
    target["Q3"] = source["Q2"]


def _own_q1_into_q3(c):
    row = c.row_at(3)
    absent(c, row["number"], "Q3", row["Q1"])
    row["Q3"] = row["Q1"]


def _q3_without_q2(c):
    """P2 keeps its Q3 time but loses its Q2 time and its Q2 laps (so only `stages` sees it)."""
    car = c.row_at(2).pop("Q2") and c.row_at(2)["number"]
    laps = c.evidence.laps
    c.evidence = replace(c.evidence, laps=laps[~((laps["driver_number"] == car)
                                                 & (laps["segment"] == "Q2"))])


def _resort(c, segment, positions):
    """Reassign the rows at `positions` that have a time in `segment` so they follow those
    times (the order check passes)."""
    timed = [c.row_at(p) for p in positions if c.row_at(p).get(segment)]
    slots = sorted(int(r["position"]) for r in timed)
    for p, row in zip(slots, sorted(timed, key=lambda r: ms(r[segment]))):
        row["position"] = str(p)


def _slower_real_lap(c):
    """P1's official Q3 time replaced by another real Q3 lap of the same car, re-sorted."""
    row = c.row_at(1)
    others = sorted(c.lap_times(row["number"], "Q3") - {ms(row["Q3"])})
    assert others and max(others) > ms(row["Q3"])
    row["Q3"] = text(max(others))
    _resort(c, "Q3", range(1, 11))


def _q3_removed(c):
    """No Q3 times at all; the Q3 and Q2 groups re-sorted by Q2 times."""
    for row in c.rows:
        row.pop("Q3", None)
    _resort(c, "Q2", range(1, 17))


def _deleted_only_match(c):
    row = c.row_at(5)
    laps = c.evidence.laps
    hit = (laps["driver_number"] == row["number"]) & (laps["segment"] == "Q2") & (
        laps["lap_time_ms"] == ms(row["Q2"]))
    assert hit.sum() == 1
    laps.loc[hit, "validity"] = "deleted"


def _flying_lap_without_time(c):
    """A Q1-only car's flying lap in Q2: it ran in Q2 but has no Q2 time."""
    car = c.row_at(18)["number"]
    extra = pd.DataFrame([(car, 99, "Q2", 95_000, "valid", "timed")],
                         columns=c.evidence.laps.columns)
    extra["lap_time_ms"] = extra["lap_time_ms"].astype("Int64")
    c.evidence = replace(c.evidence, laps=pd.concat([c.evidence.laps, extra], ignore_index=True))


def _hidden_timed_car(c):
    """A rostered car whose timed lap the display inventory dropped as a duplicate record."""
    c.roster["99"] = "ZZZ"
    c.evidence = replace(c.evidence, timed_cars=frozenset({*_timed(c), "99"}))


def _timed(c):
    laps = c.evidence.laps
    return set(laps.loc[laps["lap_time_ms"].notna(), "driver_number"])


def _conflicting_records(c):
    c.evidence = replace(c.evidence, conflicting=(c.row_at(3)["number"],))


def _na_segment(c):
    row = c.row_at(5)
    laps = c.evidence.laps.astype({"segment": object})
    hit = (laps["driver_number"] == row["number"]) & (laps["lap_time_ms"] == ms(row["Q1"]))
    laps.loc[hit, "segment"] = pd.NA
    c.evidence = replace(c.evidence, laps=laps)


def _set(target, key, value):
    def mutate(c):
        obj = {"race": c.race, "schedule": c.schedule_row, "row": c.row_at(4)}[target]
        if key == "code":
            obj["Driver"]["code"] = value
        else:
            obj[key] = value
    return mutate


def _pole_position_true(c):
    c.row_at(1)["position"] = True


def _integer_schedule_duplicate(c):
    row = copy.deepcopy(c.schedule_row)
    row["round"] = c.requested_round
    c.schedule["MRData"]["RaceTable"]["Races"].append(row)


def _offset_cancels_shift(c):
    start = pd.Timestamp(c.archive.start_date) + pd.Timedelta(days=7)
    offset = pd.Timedelta(c.archive.gmt_offset) + pd.Timedelta(days=7)
    c.archive = replace(c.archive, start_date=start.isoformat(),
                        gmt_offset=f"{offset.days} days {str(offset).split(' ')[-1]}")


def _circuit_malformed_and_wrong_season(c):
    c.schedule_row["Circuit"] = [1]
    _season("race")(c)


def _swap_positions(a, b):
    def mutate(c):
        ra, rb = c.row_at(a), c.row_at(b)
        ra["position"], rb["position"] = rb["position"], ra["position"]
    return mutate


def _official_lap(c, position, segment):
    """(car, lap number) of the flying lap that gives this row its official time."""
    row = c.row_at(position)
    laps = c.evidence.laps
    hit = laps[(laps["driver_number"] == row["number"]) & (laps["segment"] == segment)
               & (laps["lap_time_ms"] == ms(row[segment])) & (laps["kind"] == "timed")]
    assert len(hit) == 1
    return row["number"], int(hit["lap_number"].iloc[0])


def _deleted(c, *entries):
    """Race-control deletions the validity audit did not pin to a lap:
    (car, stated time ms | None, race-control lap | None, published UTC | None)."""
    c.evidence = replace(c.evidence,
                         unpinned_deletions=(*c.evidence.unpinned_deletions, *entries))


def _deletion_states_pole_time(c):
    """Codex confirmation review: race control deleted P1's official Q3 time, but the audit
    could not pin the message to a lap, so the lap stayed eligible and the rows were accepted."""
    car, _ = _official_lap(c, 1, "Q3")
    _deleted(c, (car, ms(c.row_at(1)["Q3"]), None, None))


def _undated_deletion_unplaced(c):
    car, _ = _official_lap(c, 1, "Q3")
    _deleted(c, (car, None, None, None))


def _undated_deletion_at(offset):
    """An undated deletion of P1 naming race-control lap (official timing lap + offset). Race
    control counts one lap ahead of the timing in 661 of 662 matched deletions, level in 1."""
    def mutate(c):
        car, lap = _official_lap(c, 1, "Q3")
        _deleted(c, (car, None, lap + offset, None))
    return mutate


def _add_lap(c, car, number, segment, time, validity):
    row = pd.DataFrame([(car, number, segment, time, validity, "timed")],
                       columns=c.evidence.laps.columns)
    row["lap_time_ms"] = pd.array(row["lap_time_ms"], dtype="Int64")
    c.evidence = replace(c.evidence, laps=pd.concat([c.evidence.laps, row], ignore_index=True))


def _contradicted(c, car, stated, lap):
    """A deletion the validity audit pinned by its incident clock to `lap`, whose time is not
    the time the message states: the audit marks that lap; the stated time is struck."""
    c.evidence = replace(c.evidence,
                         contradicted_pins=(*c.evidence.contradicted_pins, (car, stated, lap)))
    _deleted(c, (car, stated, None, None))


def _pin_contradicts_official_lap(c):
    """Owner ruling (19 Dec 2026) on Codex cycle-3 finding 2. The pinned lap is P1's official
    Q3 lap; its validity mark is left as recorded, so only the contradiction can refuse."""
    car, lap = _official_lap(c, 1, "Q3")
    _contradicted(c, car, ms(c.row_at(1)["Q3"]) + 123, lap)


def _pin_states_another_laps_time(c):
    """Pinned to an untimed lap, stating the time of a slower lap of P1's that is eligible."""
    car, _ = _official_lap(c, 1, "Q1")
    slower = ms(c.row_at(1)["Q1"]) + 500
    _add_lap(c, car, 902, "Q1", slower, "valid")
    _add_lap(c, car, 901, "Q1", None, "deleted")
    assert c.verify().failed is None                 # a slower lap changes nothing alone
    _contradicted(c, car, slower, 901)


def _race_control_unreadable(c):
    c.evidence = replace(c.evidence, unpinned_deletions=None)


def _archive(**fields):
    def mutate(c):
        c.archive = replace(c.archive, **fields)
    return mutate


def _schedule_round_duplicate(value):
    def mutate(c):
        row = copy.deepcopy(c.schedule_row)
        row["round"] = value(c.requested_round)
        c.schedule["MRData"]["RaceTable"]["Races"].append(row)
    return mutate


MUTATIONS = {
    "second race": (_second_race, "cardinality"),
    "duplicated schedule row": (_duplicate_schedule_row, "cardinality"),
    "missing response season": (_drop("season"), "cardinality"),
    "missing response round": (_drop("round"), "cardinality"),
    "missing schedule season": (_drop("season", "schedule"), "cardinality"),
    "wrong response season": (_season("race"), "season"),
    "wrong schedule season": (_season("schedule"), "season"),
    "wrong response round": (_response_round, "round"),
    "archive number differs": (_archive_number(lambda c: c.requested_round + 1), "round"),
    "archive number malformed": (_archive_number(lambda c: "sixteen"), "round"),
    "schedule date +2 days": (_schedule_date(2), "weekend"),
    "schedule date -2 days": (_schedule_date(-2), "weekend"),
    "archive start +2 days": (_archive_start(2), "weekend"),
    "archive start -2 days": (_archive_start(-2), "weekend"),
    "missing schedule date": (_missing_schedule_date, "weekend"),
    "missing archive start": (_missing_archive("start_date"), "weekend"),
    "missing archive offset": (_missing_archive("gmt_offset"), "weekend"),
    "missing catalogue date": (_missing_catalogue_date, "weekend"),
    "car number with a leading zero": (_leading_zero, "numbers"),
    "duplicate car": (_duplicate_car, "numbers"),
    "timed row outside roster, with code": (_outside_roster(7), "numbers"),
    "timed row outside roster, no code": (_outside_roster(7, code=False), "numbers"),
    "contradicting driver code": (_contradicting_code, "numbers"),
    "positions with a gap": (_position_gap, "positions"),
    "missing position": (_missing_position, "positions"),
    "position with a leading zero": (_padded_position, "positions"),
    "truncated to the first two rows": (_truncated, "membership"),
    "segments not recorded": (_no_segments, "segment_times"),
    "all times blank": (_all_times_blank, "segment_times"),
    "malformed time": (_time_text("1:27.9x3"), "segment_times"),
    "zero time": (_time_text("0:00.000"), "segment_times"),
    "negative time": (_time_text("-1:27.943"), "segment_times"),
    "fractional millisecond": (_time_text("1:27.9435"), "segment_times"),
    "Q1 time +1 ms": (_plus_one_ms, "segment_times"),
    "Q1/Q2 swap": (_swap("Q1", "Q2", 12), "segment_times"),
    "Q2/Q3 swap": (_swap("Q2", "Q3", 1), "segment_times"),
    "P11 Q2 copied into P10 Q3": (_copied_q2_into_q3, "segment_times"),
    "own Q1 time copied into Q3": (_own_q1_into_q3, "segment_times"),
    "Q3 without Q2": (_q3_without_q2, "stages"),
    "Q3 and Q2-only cars swapped": (_swap_positions(10, 11), "stages"),
    "P1 and P2 swapped": (_swap_positions(1, 2), "stages"),
    "adjacent Q2 group swap": (_swap_positions(11, 12), "stages"),
    "adjacent Q1 group swap": (_swap_positions(17, 18), "stages"),
    # Implementation review (Codex): each official time must be the car's fastest flying lap
    # not deleted in that segment, and every car with such a lap there must have a time there.
    "slower real lap, re-sorted": (_slower_real_lap, "segment_times"),
    "Q3 removed, re-sorted by Q2": (_q3_removed, "segment_times"),
    "official time only a deleted lap": (_deleted_only_match, "segment_times"),
    "flying lap without an official time": (_flying_lap_without_time, "segment_times"),
    "timed car hidden by a duplicate record": (_hidden_timed_car, "membership"),
    "conflicting duplicate lap records": (_conflicting_records, "segment_times"),
    "missing lap segment (NA)": (_na_segment, "segment_times"),
    "boolean response season": (_set("race", "season", True), "season"),
    "boolean response round": (_set("race", "round", True), "round"),
    "boolean position": (_set("row", "position", True), "positions"),
    # True == 1, so only a boolean standing for a real 1 tests the guard itself.
    "boolean pole position": (_pole_position_true, "positions"),
    "very long position": (_set("row", "position", "9" * 5000), "positions"),
    "explicit null driver code": (_set("row", "code", None), "numbers"),
    "empty driver code": (_set("row", "code", ""), "numbers"),
    "impossible schedule date": (_set("schedule", "Qualifying", {"date": "2026-02-30"}),
                                 "weekend"),
    "integer duplicate of the schedule round": (_integer_schedule_duplicate, "cardinality"),
    "offset cancels a week's shift": (_offset_cancels_shift, "weekend"),
    "malformed circuit, wrong season": (_circuit_malformed_and_wrong_season, "season"),
    # Codex confirmation review (cycle 2).
    "unpinned deletion stating the pole time": (_deletion_states_pole_time, "segment_times"),
    "undated deletion that cannot be placed": (_undated_deletion_unplaced, "segment_times"),
    "undated deletion one race-control lap ahead": (_undated_deletion_at(1), "segment_times"),
    "undated deletion on the same lap number": (_undated_deletion_at(0), "segment_times"),
    "race control unreadable": (_race_control_unreadable, "segment_times"),
    "NA response season": (_set("race", "season", pd.NA), "season"),
    "NA official time": (_set("row", "Q1", pd.NA), "segment_times"),
    "NA driver code": (_set("row", "code", pd.NA), "numbers"),
    "archive start in 1700": (_archive(start_date="1700-01-01T08:00:00"), "weekend"),
    "offset just beyond 14 h": (_archive(gmt_offset="14:00:01"), "weekend"),
    # Owner ruling, 19 Dec 2026: contradictory deletion evidence that bears on the laps.
    "contradicted pin on the official lap": (_pin_contradicts_official_lap, "segment_times"),
    "contradicted pin stating another lap's time": (_pin_states_another_laps_time,
                                                    "segment_times"),
    "float duplicate of the schedule round": (_schedule_round_duplicate(float), "cardinality"),
    "decimal-text duplicate of the schedule round": (
        _schedule_round_duplicate(lambda n: f"{n}.0"), "cardinality"),
}
SYNTHETIC_ONLY = {"untimed row substituted": (_untimed_substitute, "numbers")}


@pytest.mark.parametrize("session", ["synthetic", "2026-r16", "2026-r20"])
@pytest.mark.parametrize("mutation", [*MUTATIONS, *SYNTHETIC_ONLY])
def test_each_failure_refuses(session, mutation):
    if mutation in SYNTHETIC_ONLY and session != "synthetic":
        pytest.skip("the recorded rounds have no untimed row")
    mutate, expected = {**MUTATIONS, **SYNTHETIC_ONLY}[mutation]
    c = case(session)
    assert c.verify().failed is None                 # the unmutated case is accepted
    mutate(c)
    verdict = c.verify()
    assert verdict.failed == expected, (verdict.failed, verdict.check)
    assert verdict.race is None


def test_r20_pole_from_another_real_q3_lap_refuses():
    """Codex implementation review: car 1's real 1:28.079 Q3 lap, re-sorted, gave car 63 P1."""
    c = case("2026-r20")
    row = next(r for r in c.rows if r["number"] == "1")
    assert row["Q3"] == "1:27.470" and ms("1:28.079") in c.lap_times("1", "Q3")
    row["Q3"] = "1:28.079"
    _resort(c, "Q3", range(1, 11))
    assert c.row_at(1)["number"] == "63"
    assert c.verify().failed == "segment_times"


def test_p1_p2_swap_names_the_recorded_cars():
    c = case("2026-r16")
    assert (c.row_at(1)["number"], c.row_at(2)["number"]) == ("3", "44")
    _swap_positions(1, 2)(c)
    assert c.verify().failed == "stages"


def test_r20_q2_q3_swap_of_car_1_refuses_on_provider_segments():
    c = case("2026-r20")
    assert c.evidence.segments_from == "provider"
    position = int(next(r for r in c.rows if r["number"] == "1")["position"])
    _swap("Q2", "Q3", position)(c)
    assert c.verify().failed == "segment_times"


def test_r20_car_3_own_q1_time_in_q3_refuses():
    c = case("2026-r20")
    row = next(r for r in c.rows if r["number"] == "3")
    absent(c, "3", "Q3", row["Q1"])
    row["Q3"] = row["Q1"]
    assert c.verify().failed == "segment_times"


@pytest.mark.parametrize("session", ["synthetic", "2026-r16", "2026-r20"])
@pytest.mark.parametrize("change", ["undated deletion two race-control laps later",
                                    "undated deletion one race-control lap earlier",
                                    "deleted faster lap is struck, not fastest",
                                    "offset of exactly 14 h",
                                    "contradicted pin on an untimed lap"])
def test_evidence_that_cannot_concern_the_official_laps_is_accepted(session, change):
    c = case(session)
    if change == "offset of exactly 14 h":
        _archive(gmt_offset="14:00:00")(c)
    elif change.startswith("contradicted pin"):
        # All 28 contradicted pins in the recorded corpus: the pinned lap has no provider time
        # and the stated time is no lap of that car's, so both readings exclude the same laps.
        car, _ = _official_lap(c, 1, "Q3")
        _add_lap(c, car, 901, "Q3", None, "deleted")
        _contradicted(c, car, 685678, 901)
    elif change.startswith("deleted faster lap"):
        # An unaudited lap 0.1 s quicker than P1's Q3 time, which race control deleted.
        car, _ = _official_lap(c, 1, "Q3")
        faster = ms(c.row_at(1)["Q3"]) - 100
        extra = pd.DataFrame([(car, 900, "Q3", faster, "unverified", "timed")],
                             columns=c.evidence.laps.columns)
        extra["lap_time_ms"] = extra["lap_time_ms"].astype("Int64")
        c.evidence = replace(c.evidence, laps=pd.concat([c.evidence.laps, extra],
                                                        ignore_index=True))
        assert c.verify().failed == "segment_times"           # fastest, until struck
        _deleted(c, (car, faster, None, None))
    else:
        _undated_deletion_at(3 if "later" in change else -1)(c)
    verdict = c.verify()
    assert verdict.failed is None, verdict.check


@pytest.mark.parametrize("session", ["synthetic", "2026-r16"])
@pytest.mark.parametrize("published, expected", [(-1, None), (0, "segment_times"),
                                                 (1, "segment_times")])
def test_an_undated_deletion_published_before_the_official_laps_ended_is_another_lap(
        session, published, expected):
    """With the session clock, a deletion published before a lap ended cannot be that lap:
    published before P1's first official lap ended, it concerns none of them."""
    c = case(session)
    row = c.row_at(1)
    car = row["number"]
    official = [_official_lap(c, 1, seg)[1] for seg in ("Q1", "Q2", "Q3") if row.get(seg)]
    ends = dict(c.evidence.lap_ends)                    # the session clock, where recorded
    for i, lap in enumerate(official):                  # synthetic: Q1, Q2, Q3 12 min apart
        ends.setdefault((car, lap), pd.Timestamp("2026-10-03T08:20:00Z")
                        + pd.Timedelta(minutes=12 * i))
    c.evidence = replace(c.evidence, lap_ends=ends)
    first = min(ends[(car, lap)] for lap in official)
    assert first == ends[(car, official[0])]
    assert c.verify().failed is None
    _deleted(c, (car, None, None, first + pd.Timedelta(seconds=published)))
    verdict = c.verify()
    assert verdict.failed == expected, verdict.check
    if expected:
        assert verdict.check["detail"] == "deletion_unresolved"
        assert (verdict.check["detail_car"], verdict.check["detail_segment"]) == (car, "Q1")


def test_the_session_clock_takes_precedence_over_lap_numbers():
    """Codex review cycle 3: published after P1's Q1 lap ended, an undated deletion may concern
    that lap even though its race-control lap number alone would rule it out."""
    c = case("2026-r16")
    car, lap = _official_lap(c, 1, "Q1")
    end = c.evidence.lap_ends[(car, lap)]
    after = max(_official_lap(c, 1, seg)[1] for seg in ("Q1", "Q2", "Q3")) + 3
    _deleted(c, (car, None, after, None))
    assert c.verify().failed is None                    # no publication time: lap numbers
    c = case("2026-r16")
    _deleted(c, (car, None, after, end + pd.Timedelta(minutes=1)))
    check = c.verify().check
    assert (check["failed"], check["detail"]) == ("segment_times", "deletion_unresolved")


def _with_messages(name, messages):
    """The recorded session's evidence with race-control messages (UTC, text) appended."""
    _, files, laps = recorded_inputs(name)
    year, event, rnd, _ = RECORDED[name]
    rcm = copy.deepcopy(files["rcm.json"])
    for when, message in messages:
        values = {"time": when.tz_convert(None).strftime("%Y-%m-%dT%H:%M:%S.%f000"),
                  "msg": message, "cat": "Other"}
        for key in rcm:
            rcm[key].append(values.get(key, "None"))
    files = {**files, "rcm.json": rcm}
    return ti.lap_evidence(year, event, rnd, files["session_info.json"], laps, files)


@pytest.mark.parametrize("reinstated, expected", [
    ("1:55.123", "deletion_contradictory"),  # contradicts the lap the audit pins it to
    ("official", None),                  # states the deleted time, strictly later
    ("official, same instant", "time_deleted"),  # tied: which came last is unknown
    (None, "time_not_fastest")])         # no reinstatement: the audit's deleted lap
def test_r16_only_an_established_reinstatement_restores_a_deleted_pole_lap(reinstated,
                                                                           expected):
    """Codex review cycle 3: race control deleted P1's official Q3 lap; a reinstatement stating
    another time, pinned by its incident clock to the same lap, restored it in the audit, and
    the 46 times were accepted."""
    c = case("2026-r16")
    car, lap = _official_lap(c, 1, "Q3")
    official = c.row_at(1)["Q3"]
    end = c.evidence.lap_ends[(car, lap)]
    local = (end - pd.Timedelta(seconds=20) + pd.Timedelta(c.archive.gmt_offset))
    clock = local.strftime("%H:%M:%S")
    code = c.roster[car]
    messages = [(end + pd.Timedelta(seconds=60),
                 f"CAR {car} ({code}) TIME {official} DELETED - TRACK LIMITS AT TURN 4 "
                 f"LAP {lap + 1} {clock}")]
    if reinstated:
        stated = official if reinstated.startswith("official") else reinstated
        tied = reinstated.endswith("same instant")
        messages.append((end + pd.Timedelta(seconds=60 if tied else 120),
                         f"CAR {car} ({code}) TIME {stated} REINSTATED - TRACK LIMITS AT TURN 4 "
                         f"LAP {lap + 1} {clock}"))
    c.evidence = _with_messages("2026-r16", messages)
    verdict = c.verify()
    if expected is None:
        assert verdict.failed is None, verdict.check
    else:
        assert (verdict.failed, verdict.check.get("detail")) == ("segment_times", expected)



def test_r16_a_pinned_deletion_left_open_by_a_tie_concerns_its_lap_whatever_its_clock():
    """Codex release review: the deletion is pinned to P1's official Q3 lap by its incident
    clock and states no time; a reinstatement published at the same instant leaves it open.
    Both were published before the lap's recorded end, which the publication-time rule reads
    as 'another lap', and the official time was accepted. The audit's pin names the lap."""
    c = case("2026-r16")
    car, lap = _official_lap(c, 1, "Q3")
    end = c.evidence.lap_ends[(car, lap)]
    clock = (end - pd.Timedelta(seconds=20) + pd.Timedelta(c.archive.gmt_offset)).strftime(
        "%H:%M:%S")
    code = c.roster[car]
    published = end - pd.Timedelta(seconds=10)
    c.evidence = _with_messages("2026-r16", [
        (published, f"CAR {car} ({code}) LAP DELETED - TRACK LIMITS AT TURN 4 LAP {lap + 1} "
                    f"{clock}"),
        (published, f"CAR {car} ({code}) LAP REINSTATED - TRACK LIMITS AT TURN 4 LAP {lap + 1} "
                    f"{clock}")])
    verdict = c.verify()
    assert (verdict.failed, verdict.check.get("detail")) == ("segment_times",
                                                             "deletion_unresolved")


def test_a_pinned_deletion_concerns_its_lap_even_when_published_before_the_lap_ended():
    """The pin outranks the publication-time inference, for the pinned lap alone."""
    end = pd.Timestamp("2026-10-03T09:00:14Z")
    early = end - pd.Timedelta(seconds=10)
    lap_ends = {("3", 11): end, ("3", 12): end + pd.Timedelta(seconds=90)}
    pinned = ("3", None, 12, early, 11)
    assert classification._may_concern("3", 11, pinned, lap_ends)
    assert not classification._may_concern("3", 12, pinned, lap_ends)
    assert not classification._may_concern("3", 11, pinned[:4], lap_ends)
    assert not classification._may_concern("3", 11, (*pinned[:4], None), lap_ends)


def test_an_unpinned_deletion_names_its_detail():
    c = case("synthetic")
    _deletion_states_pole_time(c)
    check = c.verify().check
    assert (check["failed"], check["detail"]) == ("segment_times", "time_deleted")


def test_contradictory_deletion_evidence_names_its_detail():
    c = case("synthetic")
    _pin_contradicts_official_lap(c)
    check = c.verify().check
    assert (check["failed"], check["detail"], check["detail_car"]) == (
        "segment_times", "deletion_contradictory", c.row_at(1)["number"])


def test_r16_contradicted_pin_refuses_and_keeps_the_website_validity():
    """Codex review cycle 3, finding 2: a message deleting car 3's real 1:35.250 Q3 lap, with an
    incident clock inside its 1:35.130 lap. The audit pins it to the 1:35.130 lap and marks
    that lap deleted, as the website shows; the round route refuses (owner ruling)."""
    c = case("2026-r16")
    car, lap = _official_lap(c, 1, "Q3")
    assert (car, c.row_at(1)["Q3"]) == ("3", "1:35.130")
    laps = c.evidence.laps
    other = laps[(laps["driver_number"] == car) & (laps["lap_time_ms"] == ms("1:35.250"))]
    assert other["lap_number"].tolist() == [8]
    end = c.evidence.lap_ends[(car, lap)]
    clock = (end - pd.Timedelta(seconds=20) + pd.Timedelta(c.archive.gmt_offset)).strftime(
        "%H:%M:%S")
    c.evidence = _with_messages("2026-r16", [(
        end + pd.Timedelta(seconds=60),
        f"CAR {car} ({c.roster[car]}) TIME 1:35.250 DELETED - TRACK LIMITS AT TURN 4 "
        f"LAP {lap + 1} {clock}")])
    assert c.evidence.contradicted_pins == ((car, ms("1:35.250"), lap),)
    shown = c.evidence.laps
    assert shown[(shown["driver_number"] == car)
                 & (shown["lap_number"] == lap)]["validity"].tolist() == ["deleted"]
    check = c.verify().check
    assert (check["failed"], check["detail"], check["detail_car"]) == (
        "segment_times", "deletion_contradictory", car)


def test_recorded_unpinned_deletions():
    """R16 was audited: one undated deletion (car 87) is unpinned, and the clock shows car 87's
    official lap ended after it was published. R20's laps were read without the clock: the
    audit pins the five deletions stating a time by it, and the four stating none stay open."""
    r16, r20 = case("2026-r16").evidence, case("2026-r20").evidence
    assert [d[:3] for d in r16.unpinned_deletions] == [("87", None, None)]
    assert r16.unpinned_deletions[0][3] == pd.Timestamp("2026-10-03 08:14:29+00:00")
    assert r16.lap_ends[("87", 8)] > r16.unpinned_deletions[0][3]
    assert len(r20.unpinned_deletions) == 4 and not r20.lap_ends
    assert all(d[1] is None for d in r20.unpinned_deletions)
    assert all(d[2] is not None for d in r20.unpinned_deletions)
    assert r16.contradicted_pins == () and r20.contradicted_pins == ()


def test_r20_duplicate_record_differing_only_in_pit_out_refuses():
    """Codex confirmation review: a copy of car 1's 1:27.470 Q3 record with PitOutTime set,
    placed first, made the inventory keep an out lap, and the 1:28.079 re-sort was accepted."""
    _, files, laps = recorded_inputs("2026-r20")
    year, event, rnd, _ = RECORDED["2026-r20"]
    mine = laps[(laps["DriverNumber"].astype(str) == "1")
                & (laps["LapTime"] == pd.Timedelta("0 days 00:01:27.470"))]
    assert len(mine) == 1
    copy_ = mine.copy()
    copy_["PitOutTime"] = copy_["LapStartTime"]
    doubled = pd.concat([copy_, laps], ignore_index=True)
    c = case("2026-r20")
    c.evidence = ti.lap_evidence(year, event, rnd, files["session_info.json"], doubled, files)
    assert c.evidence.conflicting == ("1",)
    row = next(r for r in c.rows if r["number"] == "1")
    row["Q3"] = "1:28.079"
    _resort(c, "Q3", range(1, 11))
    check = c.verify().check
    assert (check["failed"], check["detail"]) == ("segment_times", "lap_records_conflict")


# ------------------------------------------------------------------ adversarial sessions

def _relabel(response, rnd):
    race = response["MRData"]["RaceTable"]["Races"][0]
    race["round"] = str(rnd)
    response["MRData"]["RaceTable"]["round"] = str(rnd)
    return response


@pytest.mark.parametrize("other", ["2026-r15", "2026-r17"])
def test_another_rounds_rows_never_match_r16_laps(other):
    c = case("2026-r16")
    c.round_response = case(other).round_response
    assert c.verify().failed == "round"              # raw: the response names its own round
    c.round_response = _relabel(c.round_response, 16)
    assert c.verify().failed == "segment_times"      # relabelled: no time is an R16 lap


def test_baku_archive_and_rows_relabelled_as_r16_are_another_weekend():
    baku, r16 = case("2026-r15"), case("2026-r16")
    attack = Case(round_response=_relabel(baku.round_response, 16), schedule=r16.schedule,
                  requested_round=16, catalogue=r16.catalogue,
                  archive=replace(baku.archive, meeting_number=16), roster=baku.roster,
                  evidence=baku.evidence)
    assert attack.verify().failed == "weekend"


# ------------------------------------------------------------------ observations

def _lap_index(c, car, segment, value):
    laps = c.evidence.laps
    hit = laps[(laps["driver_number"] == car) & (laps["segment"] == segment)
               & (laps["lap_time_ms"] == value)]
    assert len(hit) == 1
    return hit.index[0]


def test_observations_are_recorded_not_refused():
    c = case("synthetic")
    start = pd.Timestamp(c.archive.start_date) + pd.Timedelta(minutes=30)
    c.archive = replace(c.archive, meeting_number=None, location="Sepang",
                        start_date=start.isoformat())
    laps = c.evidence.laps
    laps.loc[_lap_index(c, "3", "Q2", 88_586), "validity"] = "unverified"
    extra = pd.DataFrame([("44", 99, "Q1", 89_000 + 47 * 19, "valid", "timed"),  # same time
                          (UNTIMED, 2, "Q1", 95_000, "valid", "in_lap")],        # not flying
                         columns=laps.columns)
    extra["lap_time_ms"] = extra["lap_time_ms"].astype("Int64")
    c.evidence = replace(c.evidence, laps=pd.concat([laps, extra], ignore_index=True))
    verdict = c.verify()
    assert verdict.failed is None, verdict.check
    check = verdict.check
    assert check["meeting_number_missing"] is True
    assert check["archive_location"] == "Sepang"
    assert check["schedule_locality"] == "Kuala Lumpur"
    assert check["archive_start_offset_s"] == 1800
    assert check["matched_unverified_only"] == [["3", "Q2"]]
    assert check["multiple_matches"] == [["44", "Q1"]]
    assert check["untimed_rows"] == [UNTIMED]


def test_a_malformed_circuit_is_only_an_observation():
    c = case("synthetic")
    c.schedule_row["Circuit"] = [1]
    verdict = c.verify()
    assert verdict.failed is None and verdict.check["schedule_locality"] is None


def test_a_refusal_names_its_check_and_keeps_its_observations():
    c = case("synthetic")
    _plus_one_ms(c)
    verdict = c.verify()
    assert verdict.failed == "segment_times"
    assert verdict.check["segments_from"] == "clock"
    assert re.fullmatch(r"[0-9]+", verdict.check["detail_car"])


@pytest.mark.parametrize("name", ["2026-r16", "2026-r20"])
def test_recorded_evidence_equals_the_inventory_with_the_classification_inserted(name):
    """Owner condition: the segments and validity the verifier reads do not depend on the
    classification. The inventory of the same session with the Jolpica rows inserted into its
    results is identical, row for row, in every evidence column."""
    from apex.trackside import inventory

    _, files, laps = recorded_inputs(name)
    year, event, rnd, _ = RECORDED[name]
    c = case(name)
    tables = {"laps": laps, "results": ti.results_table(files["drivers.json"]["drivers"], c.race),
              "car": {}, "rcm": ti.race_control(files["rcm.json"]), "weather": None,
              "circuit": None, "telemetry_laps": set()}
    final = ti.Session(year, event, rnd, files["session_info.json"], tables, "", {}, [], True)
    assert final.results["Position"].notna().sum() == len(c.rows)
    shown = inventory.build(final, "site").laps[list(c.evidence.laps.columns)]
    pd.testing.assert_frame_equal(c.evidence.laps, shown.reset_index(drop=True))
