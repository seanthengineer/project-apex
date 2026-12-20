"""Verified-round matching of a Jolpica-Ergast qualifying classification.

The TracingInsights archive has no classification, so Trackside reads Jolpica's and accepts it
when the race name and season match the catalogue event (tracinginsights._classification).
Two 2026 rounds are named differently by the two providers (R16 "Bahrain Grand Prix" against
"Bahrain Grand Prix in Malaysia"; R20 "São Paulo Grand Prix" against "Brazilian Grand Prix").
For those, and only when every other name-route condition holds, `verify_round` decides from
independent evidence whether the rows are this session's. Its checks, in order; the first
failure refuses and nothing is ever derived from lap times:

1. cardinality    one race in the round response with explicit season and round; one race in
                  the season schedule for the requested round, with explicit season
2. season         response season = schedule season = catalogue season
3. round          response round = requested round = catalogue round; the archive meeting
                  number, when present, equals it (a missing number is recorded)
4. weekend        the schedule's qualifying date, and the UTC date of the archive start
                  (StartDate - GmtOffset, the offset within +-14 h), each within one calendar
                  day of the catalogue's qualifying date (consecutive qualifying sessions are
                  never under 5 d 21 h apart, 2018-2026)
5. numbers        every car number canonical, unique and in the archive roster; a stated driver
                  code agrees with the roster (an unlisted row would vanish from the results)
6. positions      exactly 1..N
7. membership     every car with a timed lap anywhere in the archive lap table, duplicate
                  records included, is classified (detects truncation, substitution)
8. segment_times  segments recorded (session clock or provider split); no conflicting duplicate
                  lap records; race control readable; every official time a positive whole
                  number of milliseconds equal to the car's fastest flying lap, not deleted, in
                  that segment; and every car with such a lap in a segment has an official time
                  there. A deletion the validity audit did not pin to a lap still counts: a
                  stated time is struck for that car, and an undated deletion refuses unless it
                  cannot concern the official lap (see `_may_concern`)
9. stages         Q3 implies Q2 implies Q1; down the order a car's deepest segment never
                  deepens; within each deepest-segment group its times never decrease

Check 8 makes the rows agree, segment by segment, with the lap timing the website shows; it
was tightened after the implementation review found that "a lap of that car in that segment"
admits a car's slower real lap (re-sorted, a different pole) or a removed Q3 column.

The lap evidence (segments, validity, lap kind) is the website's own inventory, built from the
session status, race control and lap table without the classification under test.

Observations that do not refuse are recorded in `check`: car numbers and counts only.
"""
import re
from dataclasses import dataclass, field

import pandas as pd

from .models import Reason

CHECKS = ("cardinality", "season", "round", "weekend", "numbers", "positions", "membership",
          "segment_times", "stages")
SEGMENTS = ("Q1", "Q2", "Q3")
NUMBER = re.compile(r"[1-9][0-9]{0,2}")
INTEGER = re.compile(r"[1-9][0-9]{0,8}")
LOOSE = re.compile(r"\s*0*([1-9][0-9]{0,8})\s*")
DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
LAP_TIME = re.compile(r"([0-9]{1,2}):([0-5][0-9])\.([0-9]{3})")
MAX_OFFSET = pd.Timedelta(hours=14)
MATCHED_BY_ROUND = Reason(
    code="classification_matched_by_round",
    message=("The qualifying classification was matched by season, round and race weekend, and "
             "every official time was found to be the car's fastest lap in its segment of the "
             "lap timing, because the provider names the event differently."))


@dataclass(frozen=True)
class CatalogueFacts:
    season: int
    round: int
    qualifying_utc: str | None           # SessionSummary.date, the catalogue's qualifying UTC


@dataclass(frozen=True)
class ArchiveFacts:
    """Raw session_info values, unparsed."""
    meeting_number: object
    start_date: object
    gmt_offset: object
    location: object


@dataclass(frozen=True)
class LapEvidence:
    """The website's lap inventory: driver_number, lap_number, segment, lap_time_ms, validity,
    kind. `timed_cars` are the cars with a positive lap time anywhere in the provider's lap
    table, before duplicate records are dropped (None: read from `laps`). `conflicting` are
    cars with duplicate (car, lap) records that differ in any field; `duplicates` counts
    dropped duplicate records.

    `unpinned_deletions` are the race-control deletions whose lap the validity audit did not
    establish (all of them when the audit could not run), as (car, stated time ms | None,
    race-control lap | None, published UTC | None, pinned lap | None), the last being the lap
    the audit pinned a deletion it then left open to; None when race control was unreadable.
    `lap_ends` maps (car, lap number) to the lap's end on the session clock, where known.
    `contradicted_pins` are the race-control deletions and reinstatements the audit pinned to
    a lap whose time is not the time the message states, as (car, stated time ms, lap number);
    the audit's validity marks stand as the website shows them."""
    laps: pd.DataFrame
    segments_from: str                   # clock | provider | none
    timed_cars: frozenset | None = None
    conflicting: tuple = ()
    duplicates: int = 0
    unpinned_deletions: tuple | None = ()
    lap_ends: dict = field(default_factory=dict)
    contradicted_pins: tuple = ()


@dataclass(frozen=True)
class Verdict:
    race: dict | None
    failed: str | None
    check: dict


class _Refused(Exception):
    def __init__(self, name, **detail):
        super().__init__(name)
        self.name = name
        self.detail = detail


def _integer(value):
    """A canonical positive integer (int, or up to nine digits without a leading zero)."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and INTEGER.fullmatch(value):
        return int(value)
    return None


def _loose(value):
    """The integer a round field could be read as, however written (to find duplicates):
    16, "016", " 16 ", 16.0, "16.0" and "1.6e1" all read as 16."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value) if value.is_integer() else None
    if not isinstance(value, str):
        return None
    match = LOOSE.fullmatch(value)
    if match:
        return int(match.group(1))
    try:
        number = float(value)
    except ValueError:
        return None
    return int(number) if number.is_integer() else None


def _blank(value) -> bool:
    """Absent or empty, without comparing anything else (pd.NA == "" is not a bool)."""
    return value is None or (isinstance(value, str) and value == "")


def _ms(value):
    """Official "m:ss.sss" -> positive whole milliseconds; None when absent. Raises otherwise."""
    if _blank(value):
        return None
    match = LAP_TIME.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise _Refused("segment_times", detail="time_malformed")
    minutes, seconds, millis = (int(g) for g in match.groups())
    total = (minutes * 60 + seconds) * 1000 + millis
    if total <= 0:
        raise _Refused("segment_times", detail="time_not_positive")
    return total


def _get(record, *keys):
    """A nested value, or None when any level is not a record."""
    for key in keys:
        if not isinstance(record, dict):
            return None
        record = record.get(key)
    return record


def _cardinality(round_response, schedule_response, requested_round):
    races = _get(round_response, "MRData", "RaceTable", "Races")
    rows = _get(schedule_response, "MRData", "RaceTable", "Races")
    if not isinstance(races, list) or len(races) != 1 or not isinstance(races[0], dict):
        raise _Refused("cardinality", detail="response_races")
    if not isinstance(rows, list):
        raise _Refused("cardinality", detail="schedule_rows")
    race = races[0]
    if _blank(race.get("season")) or _blank(race.get("round")):
        raise _Refused("cardinality", detail="response_fields")
    matching = [r for r in rows if isinstance(r, dict) and _loose(r.get("round")) == requested_round]
    if len(matching) != 1:
        raise _Refused("cardinality", detail="schedule_rows")
    scheduled = matching[0]
    canonical = scheduled.get("round")
    if not (isinstance(canonical, str) and canonical == str(requested_round)) or _blank(
            scheduled.get("season")):
        raise _Refused("cardinality", detail="schedule_rows")
    return race, scheduled


def _weekend(scheduled, catalogue, archive, check):
    try:
        # pandas reads None as NaT without raising: every input must be explicit text.
        inputs = (catalogue.qualifying_utc, archive.start_date, archive.gmt_offset)
        if not all(isinstance(value, str) and value for value in inputs):
            raise ValueError("missing input")
        catalogue_utc = pd.Timestamp(catalogue.qualifying_utc)
        if catalogue_utc.tzinfo is None:
            raise ValueError("naive catalogue time")
        catalogue_utc = catalogue_utc.tz_convert("UTC").tz_localize(None)
        qualifying = _get(scheduled, "Qualifying", "date")
        if not (isinstance(qualifying, str) and DATE.fullmatch(qualifying)):
            raise ValueError("schedule date")
        scheduled_day = pd.Timestamp(qualifying)
        start = pd.Timestamp(archive.start_date)
        if start.tzinfo is not None:
            raise ValueError("archive start carries a zone")
        offset = pd.Timedelta(archive.gmt_offset)
        if pd.isna(offset) or abs(offset) > MAX_OFFSET:
            raise ValueError("offset outside any time zone")
        archive_utc = start - offset
        if pd.isna(catalogue_utc) or pd.isna(scheduled_day) or pd.isna(archive_utc):
            raise ValueError("unreadable time")
        # The arithmetic stays inside the guard: a date centuries away overflows it.
        day = catalogue_utc.normalize()
        offset_s = int(round((archive_utc - catalogue_utc).total_seconds()))
        schedule_days = (scheduled_day - day).days
        archive_days = (archive_utc.normalize() - day).days
    except (TypeError, ValueError, AttributeError, OverflowError) as exc:
        raise _Refused("weekend", detail="input_missing") from exc
    check["archive_start_offset_s"] = offset_s
    if abs(schedule_days) > 1:
        raise _Refused("weekend", detail="schedule_date")
    if abs(archive_days) > 1:
        raise _Refused("weekend", detail="archive_start")


def _numbers(rows, roster):
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise _Refused("numbers", detail="rows")
    seen = set()
    for row in rows:
        number = row.get("number")
        if not (isinstance(number, str) and NUMBER.fullmatch(number)):
            raise _Refused("numbers", detail="not_canonical")
        if number in seen:
            raise _Refused("numbers", detail="duplicate", detail_car=number)
        if number not in roster:
            raise _Refused("numbers", detail="not_in_roster", detail_car=number)
        seen.add(number)
        driver = row.get("Driver")
        if driver is not None and not isinstance(driver, dict):
            raise _Refused("numbers", detail="driver_malformed", detail_car=number)
        code = driver.get("code") if isinstance(driver, dict) else None
        if isinstance(driver, dict) and "code" in driver and not (
                isinstance(code, str) and code == roster[number]):
            raise _Refused("numbers", detail="code_differs", detail_car=number)


def _positions(rows):
    positions = [_integer(row.get("position")) for row in rows]
    if None in positions or sorted(positions) != list(range(1, len(rows) + 1)):
        raise _Refused("positions")
    return sorted(rows, key=lambda row: int(row["position"]))


def _laps(evidence):
    """(car, segment | None, time ms | None, validity, kind, lap number | None) per lap."""
    laps = evidence.laps
    out = []
    for car, segment, time, validity, kind, number in zip(
            laps["driver_number"], laps["segment"], laps["lap_time_ms"], laps["validity"],
            laps["kind"], laps["lap_number"]):
        timed = time is not None and not pd.isna(time) and int(time) > 0
        out.append((str(car), segment if isinstance(segment, str) and segment in SEGMENTS
                    else None, int(time) if timed else None, str(validity), str(kind),
                    None if number is None or pd.isna(number) else int(number)))
    return out


def _may_concern(car, lap, deletion, lap_ends) -> bool:
    """Whether an undated race-control deletion could be the deletion of this lap.

    The session clock takes precedence: when the lap's end and the deletion's publication time
    are both known, a deletion published before the lap ended concerns another lap, and one
    published at or after it may concern this one, whatever lap number it names. Otherwise
    (no clock, or no publication time), race control's lap count runs one ahead of the
    timing's lap number or level with it (661 and 1 of the 662 deletions the audit pinned by
    incident time, 2018-2026), so a lap with either of those two numbers may be the one; lap
    numbers never establish that a lap was deleted, they only rule it in. With neither, any
    lap could be the one.

    A deletion the audit pinned to a lap (by its incident clock or stated time) concerns that
    lap whatever its publication time: the pin is direct evidence, the clock rule an inference
    that inconsistent timestamps can mislead."""
    _, _, rc_lap, published, *rest = deletion
    if rest and rest[0] is not None and lap == rest[0]:
        return True
    end = lap_ends.get((car, lap)) if lap is not None else None
    if end is not None and published is not None:
        return end <= published
    if rc_lap is not None and lap is not None:
        return lap in (rc_lap - 1, rc_lap)
    return True


def _pairs(items):
    return [list(item) for item in sorted(set(items), key=lambda p: (int(p[0]), p[1]))]


def _segment_times(ordered, laps, evidence, check):
    if evidence.segments_from not in ("clock", "provider"):
        raise _Refused("segment_times", detail="segments_not_recorded")
    if evidence.conflicting:
        raise _Refused("segment_times", detail="lap_records_conflict",
                       detail_car=sorted(map(str, evidence.conflicting), key=int)[0])
    deletions = evidence.unpinned_deletions
    if deletions is None:
        raise _Refused("segment_times", detail="deletions_unreadable")
    # Contradictory deletion evidence refuses wherever it bears on the laps (owner ruling,
    # 19 Dec 2026): the pinned lap has a time, or another lap of the car has the stated time.
    # Otherwise both readings exclude the same laps: the pinned lap has no time to choose, and
    # the stated time, struck, is no lap's.
    for car, stated, number in evidence.contradicted_pins:
        car = str(car)
        if any(c == car and ((n == number and t is not None) or t == stated)
               for c, _, t, _, _, n in laps):
            raise _Refused("segment_times", detail="deletion_contradictory", detail_car=car)
    struck = {(str(d[0]), int(d[1])) for d in deletions if d[1] is not None}
    undated = [d for d in deletions if d[1] is None]
    official = {}
    for row in ordered:
        try:
            official[row["number"]] = [_ms(row.get(seg)) for seg in SEGMENTS]
        except _Refused as refused:
            refused.detail["detail_car"] = row["number"]
            raise
    if not any(t is not None for times in official.values() for t in times):
        raise _Refused("segment_times", detail="no_times")
    # Flying laps not deleted, per (car, segment): the laps an official time is chosen from.
    # A time race control deleted is struck for that car even where the audit could not say
    # which lap it was.
    eligible: dict = {}
    for car, seg, time, validity, kind, number in laps:
        if (seg is not None and time is not None and kind == "timed" and validity != "deleted"
                and (car, time) not in struck):
            eligible.setdefault((car, seg), []).append((time, validity, number))
    unverified, multiple = [], []
    for car, times in official.items():
        for seg, time in zip(SEGMENTS, times):
            if time is None:
                continue
            if (car, time) in struck:
                raise _Refused("segment_times", detail="time_deleted", detail_car=car,
                               detail_segment=seg)
            fastest = min((t for t, _, _ in eligible.get((car, seg), [])), default=None)
            if time != fastest:
                shown = any(c == car and s == seg and t == time for c, s, t, _, _, _ in laps)
                raise _Refused("segment_times", detail="time_not_fastest" if shown
                               else "time_not_a_lap", detail_car=car, detail_segment=seg)
            hits = [(v, n) for t, v, n in eligible[(car, seg)] if t == time]
            if any(str(d[0]) == car and _may_concern(car, n, d, evidence.lap_ends)
                   for d in undated for _, n in hits):
                raise _Refused("segment_times", detail="deletion_unresolved", detail_car=car,
                               detail_segment=seg)
            if "valid" not in [v for v, _ in hits]:
                unverified.append((car, seg))
            if len(hits) > 1:
                multiple.append((car, seg))
    for car, seg in sorted(eligible, key=lambda p: (int(p[0]), p[1])):
        if official.get(car, [None] * 3)[SEGMENTS.index(seg)] is None:
            raise _Refused("segment_times", detail="segment_time_missing", detail_car=car,
                           detail_segment=seg)
    check["unpinned_deletions"] = len(deletions)
    check["official_times"] = sum(t is not None for times in official.values() for t in times)
    check["matched_unverified_only"] = _pairs(unverified)
    check["multiple_matches"] = _pairs(multiple)
    return official


def _stages(ordered, official):
    depths = []
    for row in ordered:
        times = official[row["number"]]
        present = [t is not None for t in times]
        if (present[2] and not present[1]) or (present[1] and not present[0]):
            raise _Refused("stages", detail="progression", detail_car=row["number"])
        depths.append(max((i for i, p in enumerate(present) if p), default=-1))
    if any(a < b for a, b in zip(depths, depths[1:])):
        raise _Refused("stages", detail="depth")
    for depth in (2, 1, 0):
        group = [official[row["number"]][depth] for row, d in zip(ordered, depths) if d == depth]
        if group != sorted(group):
            raise _Refused("stages", detail=f"order_{SEGMENTS[depth]}")


def verify_round(round_response: dict, schedule_response: dict, requested_round: int,
                 catalogue: CatalogueFacts, archive: ArchiveFacts, roster: dict,
                 evidence: LapEvidence) -> Verdict:
    """Whether the Jolpica rows are this session's classification (see the module docstring).

    `roster` maps car number to driver code (drivers.json). The returned race is the response's
    race object itself, unchanged; `failed` names the first failing check, else None."""
    check: dict = {
        "segments_from": evidence.segments_from,
        "meeting_number_missing": archive.meeting_number is None,
        "archive_location": None if archive.location is None else str(archive.location),
        "schedule_locality": None,
        "duplicate_lap_records": int(evidence.duplicates),
    }
    try:
        race, scheduled = _cardinality(round_response, schedule_response, requested_round)

        seasons = {_integer(race.get("season")), _integer(scheduled.get("season")),
                   _integer(catalogue.season)}
        if len(seasons) != 1 or None in seasons:
            raise _Refused("season")

        rounds = {_integer(race.get("round")), _integer(requested_round),
                  _integer(catalogue.round)}
        if len(rounds) != 1 or None in rounds:
            raise _Refused("round", detail="response_round")
        if archive.meeting_number is not None and _integer(archive.meeting_number) not in rounds:
            raise _Refused("round", detail="archive_meeting_number")

        _weekend(scheduled, catalogue, archive, check)
        locality = _get(scheduled, "Circuit", "Location", "locality")
        check["schedule_locality"] = locality if isinstance(locality, str) else None

        rows = race.get("QualifyingResults")
        _numbers(rows, roster)
        ordered = _positions(rows)
        check["untimed_rows"] = sorted((r["number"] for r in ordered if not any(
            isinstance(r.get(seg), str) and r.get(seg) for seg in SEGMENTS)), key=int)

        laps = _laps(evidence)
        timed = (set(map(str, evidence.timed_cars)) if evidence.timed_cars is not None
                 else {c for c, _, t, _, _, _ in laps if t is not None})
        missing = sorted(timed - {row["number"] for row in ordered}, key=int)
        if missing:
            raise _Refused("membership", detail_cars=missing)

        official = _segment_times(ordered, laps, evidence, check)
        _stages(ordered, official)
    except _Refused as refused:
        check["failed"] = refused.name
        check.update(refused.detail)
        return Verdict(race=None, failed=refused.name, check=check)
    return Verdict(race=race, failed=None, check=check)
