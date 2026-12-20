"""Tolerant qualifying inventory: every driver and every lap the provider recorded.

The research pipeline (`apex.comparison.discovery.discover`) is strict: one inconsistency in
the official classification stops it. Trackside must not inherit that as an access gate, so
this module reads the same session independently, one guarded step at a time:

    drivers     union of session.results, session.laps and session.car_data
    laps        qualifying.fastf1_adapter.laps_from_session, else session.laps directly
    segments    session-status windows (assign_segments), else the provider split, else none
    validity    race-control deletions matched to laps (match_deletions, validity_audit),
                else the provider's own Deleted flag

A failing step degrades only its own outputs and adds one short note. Nothing here changes a
research rule: kind, validity and the notes describe a lap, and none of them gates selection.
A lap is selectable when it has a lap time or car samples inside its time bounds.
"""
import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apex.qualifying import fastf1_adapter as qualifying
from apex.qualifying.classification import duration_to_ms
from apex.qualifying.laps import (assign_segments, match_deletions, parse_deletion_messages,
                                  validity_audit)
from apex.qualifying.numbers import car_number

from . import models as m
from . import series, weather

LOG = logging.getLogger(__name__)

NOTES = {
    "deleted": ("lap_deleted", "Deleted lap"),
    "unverified": ("lap_validity_unverified", "Lap validity unverified"),
    "out_lap": ("out_lap", "Out lap"),
    "in_lap": ("in_lap", "In lap"),
    "no_time": ("no_lap_time", "No recorded lap time"),
    "segment": ("segment_not_recorded", "Qualifying segment not recorded"),
    "unresolved": ("unresolved_deletion", "Unresolved deletion may refer to this lap"),
    "duplicate": ("duplicate_record", "Duplicate provider record"),
    "no_data": ("no_lap_data", "No lap time or car samples recorded"),
}
LAP_COLUMNS = [
    "driver", "driver_number", "lap_number", "lap_time_ms", "sector1_ms", "sector2_ms",
    "sector3_ms", "start_utc", "end_utc", "provider_deleted", "is_accurate", "track_status",
    "compound", "tyre_life", "fresh_tyre", "pit_in", "pit_out", "provider_segment"]


def present(value):
    return None if value is None or pd.isna(value) or str(value) in ("", "nan", "<NA>") else value


def as_int(value):
    return int(value) if present(value) is not None else None


def segment(value):
    return value if isinstance(value, str) and value in ("Q1", "Q2", "Q3") else None


def cross_suspension(row, window):
    for start, resume in zip(window.get("suspended_utc", ()), window.get("resumed_utc", ())):
        if pd.notna(row.start_utc) and pd.notna(row.end_utc) and row.end_utc > start:
            if resume is None or pd.isna(resume) or row.start_utc < resume:
                return True
    return False


def note(key):
    code, message = NOTES[key]
    return m.Reason(code=code, message=message)


@dataclass
class Inventory:
    drivers: list
    laps: pd.DataFrame
    windows: dict = field(default_factory=dict)
    deletions: pd.DataFrame | None = None
    notes: list = field(default_factory=list)       # session-level notes (m.Reason)
    raw_rows: dict = field(default_factory=dict)     # (car, lap number) -> provider lap row
    segments_from: str = "clock"                     # clock | provider | none
    audited: bool = True
    # Built before the lap telemetry was read (an archive preview): every lap's samples are
    # unknown, which is all that distinguishes it from the final inventory.
    provisional: bool = False


def _ms(value):
    try:
        return duration_to_ms(value)
    except (TypeError, ValueError):
        return None


def _column(frame, name, default=None):
    if name in frame.columns:
        return frame[name]
    return pd.Series([default] * len(frame), index=frame.index, dtype=object)


def _provider_segments(laps) -> pd.Series:
    blank = pd.Series(None, index=laps.index, dtype=object)
    try:
        parts = laps.split_qualifying_sessions()
        for name, part in zip(("Q1", "Q2", "Q3"), parts):
            if part is not None:
                blank.loc[part.index] = name
    except Exception:  # noqa: BLE001 - the provider split is a cross-check only
        return pd.Series(None, index=laps.index, dtype=object)
    return blank


def direct_laps(session) -> pd.DataFrame:
    """The lap table built straight from session.laps. UTC fields are null: without the
    session clock a session-time lap boundary cannot be placed on the UTC scale."""
    raw = session.laps
    n = len(raw)
    never = pd.to_datetime(pd.Series([pd.NaT] * n), utc=True)
    return pd.DataFrame({
        "driver": _column(raw, "Driver", "").astype(str).to_numpy(),
        "driver_number": _column(raw, "DriverNumber", "").map(car_number).to_numpy(),
        "lap_number": pd.array(pd.to_numeric(_column(raw, "LapNumber"), errors="coerce"),
                               dtype="Int64"),
        "lap_time_ms": pd.array([_ms(v) for v in _column(raw, "LapTime")], dtype="Int64"),
        "sector1_ms": pd.array([_ms(v) for v in _column(raw, "Sector1Time")], dtype="Int64"),
        "sector2_ms": pd.array([_ms(v) for v in _column(raw, "Sector2Time")], dtype="Int64"),
        "sector3_ms": pd.array([_ms(v) for v in _column(raw, "Sector3Time")], dtype="Int64"),
        "start_utc": never.array, "end_utc": never.array,        # null, but on the UTC scale
        "provider_deleted": _column(raw, "Deleted", False).fillna(False).astype(bool).to_numpy(),
        "is_accurate": _column(raw, "IsAccurate", False).fillna(False).astype(bool).to_numpy(),
        "track_status": _column(raw, "TrackStatus", "").fillna("").astype(str).to_numpy(),
        "compound": _column(raw, "Compound", "").astype(str).to_numpy(),
        "tyre_life": pd.to_numeric(_column(raw, "TyreLife"), errors="coerce").to_numpy(),
        "fresh_tyre": _column(raw, "FreshTyre").to_numpy(),
        "pit_in": _column(raw, "PitInTime").notna().to_numpy(),
        "pit_out": _column(raw, "PitOutTime").notna().to_numpy(),
        "provider_segment": _provider_segments(raw).to_numpy(),
    }).reset_index(drop=True)


def _from_results(session):
    for row in session.results.to_dict("records"):
        yield row.get("DriverNumber"), {"code": row.get("Abbreviation"),
                                        "name": row.get("FullName"), "team": row.get("TeamName")}


def _from_laps(session):
    for row in session.laps.drop_duplicates("DriverNumber").to_dict("records"):
        yield row.get("DriverNumber"), {"code": row.get("Driver"), "team": row.get("Team")}


def _from_car_data(session):
    for key in session.car_data:
        yield key, {}


def _drivers(session, sid, notes) -> list:
    """Union of results, laps and car data. A driver with laps or car data is never dropped.

    Results come first, in their order; drivers found only in laps or car data follow by car
    number. The first source to name a field wins (results, then laps)."""
    found: dict[str, dict] = {}
    failed = False
    for label, reader, ordered in (("results", _from_results, False),
                                   ("laps", _from_laps, True),
                                   ("car data", _from_car_data, True)):
        try:
            items = [(car_number(key), fields) for key, fields in reader(session)
                     if present(key) is not None]
        except Exception:  # noqa: BLE001 - a failing source degrades only its own drivers
            failed = True
            LOG.warning("Drivers from %s unavailable for %s", label, sid, exc_info=True)
            continue
        if ordered:
            items.sort(key=lambda item: (len(item[0]), item[0]))
        for key, fields in items:
            entry = found.setdefault(key, {})
            for name, value in fields.items():
                if present(value) is not None:
                    entry.setdefault(name, str(value))
    if failed:
        notes.append(m.Reason(code="drivers_incomplete",
                              message="Some driver details could not be read."))
    return [m.Driver(driver_id=f"{sid}:{key}", car_number=key, code=found[key].get("code", key),
                     name=found[key].get("name"), team=found[key].get("team"))
            for key in found]


def _unresolved(deletions, row) -> bool:
    """A race-control deletion the matcher could not pin to one lap, whose stated lap time
    or lap number fits this lap (M07 rule, kept as a note rather than a gate)."""
    if deletions is None or not len(deletions) or as_int(row.lap_time_ms) is None:
        return False
    for d in deletions.itertuples():
        if (car_number(d.driver_number) != row.driver_number or d.action != "deleted"
                or (pd.notna(row.start_utc) and d.message_utc < row.start_utc)):
            continue
        if (d.match_method in ("ambiguous", "unmatched")
                and (as_int(d.stated_time_ms) == as_int(row.lap_time_ms)
                     or as_int(d.rc_lap) == row.lap_number)):
            return True
    return False


def _kind(row) -> str:
    time = as_int(row.lap_time_ms)
    if bool(row.pit_out):
        return "out_lap"
    if bool(row.pit_in):
        return "in_lap"
    return "timed" if time is not None and time > 0 else "no_time"


def build(session, sid) -> Inventory:
    """Inventory a loaded FastF1 qualifying session (see the module docstring)."""
    notes: list = []
    drivers = _drivers(session, sid, notes)

    clock_ok = True
    try:
        table = qualifying.laps_from_session(session)
    except Exception:  # noqa: BLE001 - read the provider table directly
        LOG.warning("Lap table with session clock unavailable for %s", sid, exc_info=True)
        clock_ok = False
        notes.append(m.Reason(code="lap_table_direct",
                              message="Lap times were read directly from the provider."))
        try:
            table = direct_laps(session)
        except Exception:  # noqa: BLE001
            LOG.warning("Provider lap table unavailable for %s", sid, exc_info=True)
            notes.append(m.Reason(code="laps_unavailable", message="No laps could be read."))
            table = pd.DataFrame({name: [] for name in LAP_COLUMNS})
    return _assemble(session, sid, drivers, table, clock_ok, notes)


def _assemble(session, sid, drivers, table, clock_ok, notes) -> Inventory:
    table = table.reset_index(drop=True)

    windows, segments, source = {}, pd.Series(None, index=table.index, dtype=object), "none"
    if clock_ok and len(table):
        try:
            windows = qualifying.segment_windows_utc(session, allow_interruptions=True)
            segments = assign_segments(table, {s: w["start_utc"] for s, w in windows.items()})
            source = "clock"
        except Exception:  # noqa: BLE001
            LOG.warning("Segment windows unavailable for %s", sid, exc_info=True)
            windows = {}
    if source != "clock":
        provider = table["provider_segment"].map(segment) if len(table) else segments
        if provider.notna().any():
            segments, source = provider, "provider"
            notes.append(m.Reason(code="segments_provider",
                                  message="Qualifying segments come from the provider split."))
        else:
            notes.append(m.Reason(code="segments_unavailable",
                                  message="Qualifying segments are not recorded."))
    table = table.assign(segment=segments.to_numpy())

    audited = True
    deletions = None
    try:
        rcm = qualifying.race_control_frame(session)
        gmt = qualifying.gmt_offset(session)
        deletions = match_deletions(parse_deletion_messages(rcm, gmt), table)
        table = validity_audit(table, deletions)
    except Exception:  # noqa: BLE001 - fall back to the provider's own deletion flag
        LOG.warning("Race-control validity audit unavailable for %s", sid, exc_info=True)
        audited, deletions = False, None
        table = table.assign(rc_deleted=False, rc_reason="")
        table["valid"] = ~table["provider_deleted"].astype(bool)
        notes.append(m.Reason(code="validity_unchecked",
                              message="Lap validity could not be checked against race control."))
    return _finish(session, sid, drivers, table, windows, deletions, notes, source, audited)


def _samples(session, sid, table):
    """Car samples inside each lap's bounds, the coverage they span, and the provider rows."""
    samples = np.full(len(table), -1, dtype=int)
    cover = [None] * len(table)
    raw_rows: dict = {}
    if getattr(session, "telemetry_pending", False):
        return samples, cover, raw_rows, series.LapClock(session)
    try:
        clock = series.LapClock(session)
        rows = list(session.laps.iterrows())
    except Exception:  # noqa: BLE001 - unknown samples never block a timed lap
        LOG.warning("Car-sample coverage unavailable for %s", sid, exc_info=True)
        return samples, cover, raw_rows, None
    for position, (_, lap) in enumerate(rows[:len(table)]):
        try:
            car = car_number(lap["DriverNumber"])
            window = clock.window(lap) if series.has_telemetry(session, lap) else None
            samples[position] = clock.count(car, window)
            cover[position] = clock.coverage_ms(car, window)
            number = present(lap["LapNumber"])
            if number is not None:
                raw_rows.setdefault((car, int(number)), lap)
        except Exception:  # noqa: BLE001 - this lap's samples stay unknown (-1)
            LOG.warning("Car samples unreadable for lap %d of %s", position, sid, exc_info=True)
    return samples, cover, raw_rows, clock


def _finish(session, sid, drivers, table, windows, deletions, notes, source, audited) -> Inventory:
    samples, cover, raw_rows, clock = _samples(session, sid, table)
    lap_weather = weather.for_laps(session, sid, len(table), clock)
    pending = bool(getattr(session, "telemetry_pending", False))
    if pending:
        # A lap whose window may end at its last car sample could match other weather once
        # the feed is read: unknown until then, never a value the final might change.
        for position, (_, lap) in enumerate(list(session.laps.iterrows())[:len(table)]):
            if clock.needs_samples(lap):
                lap_weather[position] = None
    table = table.assign(samples=samples, coverage_ms=cover, weather=lap_weather)
    return Inventory(drivers=drivers, laps=_classify(_unique(table), windows, deletions, audited),
                     windows=windows, deletions=deletions, notes=notes, raw_rows=raw_rows,
                     segments_from=source, audited=audited, provisional=pending)


def _unique(table) -> pd.DataFrame:
    """Rows with a lap number and a driver. A repeated (driver, lap) record keeps its first
    row, and the kept row is marked."""
    table = table[table["lap_number"].notna()]
    table = table[table["driver_number"].map(lambda v: present(v) is not None)]
    repeated = table.duplicated(["driver_number", "lap_number"], keep=False)
    later = table.duplicated(["driver_number", "lap_number"], keep="first")
    return table.assign(duplicate=repeated & ~later)[~later].reset_index(drop=True)


def historical(session, sid) -> Inventory:
    """Inventory of an OpenF1 session, whose lap table and validity are already audited.

    Race-control deletions are matched when the session is normalised, so a lap the audit
    marks not valid without a matched deletion is unverified, never "invalid"."""
    audit = session.audit.reset_index(drop=True)
    found: dict[str, dict] = {}
    for row in session.drivers:
        key = car_number(row["driver_number"])
        found[key] = {"code": str(row.get("name_acronym") or key), "name": row.get("full_name"),
                      "team": row.get("team_name")}
    for row in audit.drop_duplicates("driver_number").itertuples():
        found.setdefault(row.driver_number, {"code": str(row.driver or row.driver_number)})
    drivers = [m.Driver(driver_id=f"{sid}:{key}", car_number=key, code=value["code"],
                        name=value.get("name"), team=value.get("team"))
               for key, value in found.items()]
    table = audit.assign(samples=-1, coverage_ms=None, weather=None)
    if "provider_segment" not in table.columns:
        table["provider_segment"] = None
    return Inventory(drivers=drivers, laps=_classify(_unique(table), {}, None, True,
                                                     trust_valid=True),
                     windows={}, deletions=None, notes=[], raw_rows={}, segments_from="clock",
                     audited=True)


def _classify(table, windows, deletions, audited, *, trust_valid=False) -> pd.DataFrame:
    kinds, validity, unresolved, selectable, research, telemetry = [], [], [], [], [], []
    for row in table.itertuples():
        kind = _kind(row)
        try:
            loose = _unresolved(deletions, row)
        except Exception:  # noqa: BLE001 - an unreadable deletion row leaves the lap unverified
            LOG.warning("Deletion evidence unreadable for lap %s", row.lap_number, exc_info=True)
            loose = True
        deleted = bool(row.rc_deleted) or bool(row.provider_deleted)
        unsure = loose or not audited or (trust_valid and not bool(row.valid))
        state = "deleted" if deleted else "unverified" if unsure else "valid"
        timed = as_int(row.lap_time_ms) is not None and as_int(row.lap_time_ms) > 0
        have = row.samples > 0 if row.samples >= 0 else None
        seg = segment(row.segment)
        known = pd.notna(row.start_utc) and pd.notna(row.end_utc) and row.start_utc < row.end_utc
        conflict = bool(windows) and (
            cross_suspension(row, windows.get(seg, {}))
            or (present(row.provider_segment) is not None and row.provider_segment != seg))
        kinds.append(kind)
        validity.append(state)
        unresolved.append(loose)
        selectable.append(bool(timed or have))
        telemetry.append("unknown" if have is None else "available" if have else "unavailable")
        research.append(kind == "timed" and state == "valid" and bool(known) and seg is not None
                        and not conflict and audited)
    return table.assign(kind=kinds, validity=validity, unresolved=unresolved,
                        selectable=selectable, research_ok=research, telemetry=telemetry)

def notes_for(row, *, provisional=False) -> list:
    """The short user-facing notes for one inventory lap, in reading order. A provisional
    inventory never says a lap has no car samples: they are unknown until it is read."""
    keys = []
    if row.kind in ("out_lap", "in_lap", "no_time"):
        keys.append(row.kind)
    if row.validity == "deleted":
        keys.append("deleted")
    elif row.unresolved:
        keys.append("unresolved")
    elif row.validity == "unverified":
        keys.append("unverified")
    if segment(row.segment) is None:
        keys.append("segment")
    if row.duplicate:
        keys.append("duplicate")
    if not row.selectable and not (provisional and row.telemetry == "unknown"):
        keys.append("no_data")
    return [note(key) for key in keys]


def lap_models(inv: Inventory, *, sid, source_ref, research_available, notes=None) -> list:
    """(m.Lap, inventory row) for every lap whose driver is in the inventory.

    A lap that cannot be expressed as a model is skipped and noted once in `notes`; it never
    removes the other laps."""
    by_car = {d.car_number: d for d in inv.drivers}
    models, skipped = [], 0
    for row in inv.laps.itertuples():
        driver = by_car.get(row.driver_number)
        if driver is None:
            continue
        try:
            lap_ms = as_int(row.lap_time_ms)
            sectors = tuple(as_int(getattr(row, f"sector{i}_ms")) for i in (1, 2, 3))
            models.append((m.Lap(
                lap_id=f"{driver.driver_id}:{int(row.lap_number)}", driver_id=driver.driver_id,
                lap_number=int(row.lap_number), segment=segment(row.segment), kind=row.kind,
                validity=row.validity, selectable=bool(row.selectable), telemetry=row.telemetry,
                analysis_eligibility="candidate" if research_available and row.research_ok
                else "restricted",
                reasons=notes_for(row, provisional=True) if inv.provisional
                else notes_for(row),
                timing=m.Timing(lap=timing_value(lap_ms, source_ref),
                                sectors=tuple(timing_value(s, source_ref) for s in sectors)),
                context=m.LapContext(track_status=present(row.track_status),
                                     tyre_compound=present(row.compound),
                                     tyre_life_laps=series.num(row.tyre_life),
                                     weather=getattr(row, "weather", None))), row))
        except Exception:  # noqa: BLE001 - one unreadable lap never removes the others
            skipped += 1
            LOG.warning("Lap %s of %s could not be read", getattr(row, "lap_number", "?"), sid,
                        exc_info=True)
    if skipped and notes is not None:
        notes.append(m.Reason(code="laps_skipped", message="Some laps could not be read."))
    return models


def timing_value(value, ref, *, verified=False):
    return m.TimingValue(value_ms=value, source_ref=ref,
                         source="fia_verified" if verified else "provider_reported"
                         ) if value is not None else m.TimingValue()
