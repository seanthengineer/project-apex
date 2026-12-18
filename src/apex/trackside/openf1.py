"""Documented OpenF1 historical fallback, with its own timing provenance."""
import json
from dataclasses import dataclass
from decimal import Decimal
from http.client import HTTPException
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pandas as pd
from filelock import FileLock

from apex.qualifying.battles import analyse_qualifying
from apex.qualifying.classification import normalize_classification
from apex.qualifying.laps import assign_segments, match_deletions, parse_deletion_messages, validity_audit
from apex.qualifying.numbers import car_number
from apex.qualifying.rules import knockout_format

from .jobs import ServiceError
from .models import Reason
from .provider import Loaded
from .storage import METHOD, digest

ROOT = "https://api.openf1.org/v1/"
SEGMENTS = ("Q1", "Q2", "Q3")
VERSION = "openf1-historical-v1"


def request(endpoint: str, params: dict):
    url = f"{ROOT}{endpoint}?{urlencode(params)}"
    try:
        with urlopen(Request(url, headers={"User-Agent": "Project-APEX Trackside/1"}),
                     timeout=25) as response:
            body = response.read(16 * 1024 * 1024 + 1)
        if len(body) > 16 * 1024 * 1024:
            raise ValueError("Historical response exceeded its size limit.")
        data = json.loads(body)
        if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
            raise ValueError("Historical provider response was not a record array.")
    except (HTTPError, URLError, OSError, ValueError, HTTPException) as exc:
        raise ServiceError(503, "historical_feed_unavailable",
                           "The public historical feed did not return this dataset.",
                           retryable=True) from exc
    return data


def ms(seconds):
    if seconds is None:
        return None
    result = Decimal(str(seconds)) * 1000
    if result != result.to_integral_value() or not result.is_finite() or result <= 0:
        return None
    return int(result)


def race_control_times(values):
    """Parse OpenF1 race-control dates. OpenF1 drops a zero fractional second, so rows mix
    "...T20:45:07+00:00" with "...T20:25:03.120000+00:00"; one inferred format rejects that."""
    return pd.to_datetime(values, utc=True, format="ISO8601")


@dataclass
class Historical:
    reader: "OpenF1"
    source: dict
    drivers: list[dict]
    audit: pd.DataFrame
    analysis: object | None
    reasons: list[Reason]

    @property
    def source_ref(self):
        return f"{ROOT}sessions?session_key={self.source['session_key']}"

    def car(self, driver: str, report):
        return self.reader.car(self.source["session_key"], driver, report)


class OpenF1:
    def __init__(self, store, config, fingerprint):
        self.store = store
        self.config = config
        self.fingerprint = fingerprint

    def load(self, item, report, *, offline):
        source = self.store.read("alternate-index", item.session_id)
        data = None
        if isinstance(source, dict) and "session_key" in source:
            data = self.store.read("alternate-timing", str(source["session_key"]))
            if not isinstance(data, dict) or digest(data) != source.get("snapshot_sha256"):
                data = None
            elif source != {**data["session"], "snapshot_sha256": digest(data)}:
                data = None
        if data is None and not offline:
            data = self._fetch_timing(item, report)
            source = data["session"]
        if data is None or source is None:
            raise ServiceError(503, "historical_timing_missing",
                               "The cached historical timing is incomplete.", retryable=True)
        historical = self._normalize(data, item)
        summary = item.model_copy(update={"availability": "limited",
                                          "circuit_label": str(source["location"]),
                                          "circuit_id": f"openf1:{source['circuit_key']}"})
        if not offline:
            self.store.write("alternate-timing", str(source["session_key"]), data)
            self.store.write("alternate-index", item.session_id, {
                **source, "snapshot_sha256": digest(data),
            })
        # Match the same validated fingerprint on lookup, preparation and after restart.
        revision = self.fingerprint(item.session_id)
        return Loaded(historical, summary, revision or digest([METHOD, VERSION, data]), {},
                      "Historical sector timing is not verified for distance alignment.",
                      "OpenF1 historical timing and car data")

    @staticmethod
    def _fetch_timing(item, report):
        report("acquiring", "Finding the historical session.")
        catalogue = request("sessions", {"year": item.season, "session_name": "Qualifying"})
        target = pd.to_datetime(item.date, utc=True, errors="coerce")
        candidates = [s for s in catalogue if s.get("location", "").casefold()
                      == item.circuit_label.casefold() and pd.notna(target)
                      and abs(pd.Timestamp(s["date_start"]).tz_convert("UTC") - target)
                      < pd.Timedelta(hours=24)]
        if len(candidates) != 1:
            raise ServiceError(503, "historical_identity_unverified",
                               "The historical source did not uniquely identify this qualifying session.")
        source = candidates[0]
        data = {"session": source}
        for endpoint in ("drivers", "laps", "race_control", "session_result"):
            report("acquiring", f"Reading historical {endpoint.replace('_', ' ')}.")
            data[endpoint] = request(endpoint, {"session_key": source["session_key"]})
            if not data[endpoint]:
                raise ServiceError(503, "historical_timing_missing",
                                   "Historical lap identity or validity evidence is incomplete.")
        return data

    def _normalize(self, data, item):
        source = data["session"]
        drivers = data["drivers"]
        by_car = {car_number(d["driver_number"]): d for d in drivers}
        rows = []
        for row in data["laps"]:
            car = car_number(row["driver_number"])
            if car not in by_car:
                continue
            time = ms(row.get("lap_duration"))
            start = pd.to_datetime(row.get("date_start"), utc=True)
            row_data = {
                "driver": by_car[car]["name_acronym"], "driver_number": car,
                "lap_number": int(row["lap_number"]), "lap_time_ms": time,
                "start_utc": start, "end_utc": start + pd.Timedelta(milliseconds=time)
                if time and pd.notna(start) else pd.NaT,
                # OpenF1 supplies a pit-out flag. A timed start with an entire sector
                # sequence is additionally required by the Trackside selector.
                "pit_out": bool(row.get("is_pit_out_lap")), "pit_in": False,
                "provider_deleted": False, "provider_segment": None, "is_accurate": False,
                "track_status": "", "compound": None, "tyre_life": None, "fresh_tyre": None,
            }
            for segment in range(1, 4):
                row_data[f"sector{segment}_ms"] = ms(row.get(f"duration_sector_{segment}"))
                sector = row.get(f"segments_sector_{segment}") or []
                if 2064 in sector:
                    row_data["pit_in"] = True
            rows.append(row_data)
        if not rows:
            raise ServiceError(503, "historical_timing_missing", "No historical laps were recorded.")
        laps = pd.DataFrame(rows)
        for col in ("start_utc", "end_utc"):
            laps[col] = pd.to_datetime(laps[col], utc=True)
        rc = pd.DataFrame(data["race_control"]).rename(columns={"date": "time_utc"})
        rc["time_utc"] = race_control_times(rc["time_utc"])
        starts = {}
        for phase in (1, 2, 3):
            green = rc[(rc["qualifying_phase"] == phase)
                       & rc["message"].eq("GREEN LIGHT - PIT EXIT OPEN")]
            if len(green):
                starts[f"Q{phase}"] = green["time_utc"].min()
        # The clock in FIA message text is circuit local. Use the schedule offset only
        # when it is explicitly equal to the circuit offset; OpenF1's API presentation
        # timezone is not the circuit timezone. Stated exact times can still be matched.
        deletions = parse_deletion_messages(rc, pd.Timedelta(0))
        deletions["incident_utc"] = pd.NaT
        deletions["incident_utc"] = pd.to_datetime(deletions["incident_utc"], utc=True)
        matched = match_deletions(deletions, laps)
        audit = validity_audit(laps, matched)
        audit["segment"] = assign_segments(audit, starts) if len(starts) == 3 else None
        uncertain = matched[(matched.lap_number.isna()) & (matched.action == "deleted")]
        for row in uncertain.itertuples():
            is_car = audit.driver_number.eq(row.driver_number)
            if pd.notna(row.stated_time_ms):
                audit.loc[is_car & (audit.lap_time_ms == row.stated_time_ms), "valid"] = False
            elif pd.notna(row.rc_lap):
                audit.loc[is_car & audit.lap_number.eq(row.rc_lap), "valid"] = False
            else:
                audit.loc[is_car, "valid"] = False
        # Mask timed laps intersecting a reported interruption.
        track_messages = rc[rc["scope"].eq("Track")].sort_values("time_utc")
        interruption_start = None
        for row in track_messages.itertuples():
            if row.flag == "RED" and interruption_start is None:
                interruption_start = row.time_utc
            if interruption_start is not None and row.flag in {"GREEN", "CHEQUERED"}:
                audit.loc[(audit.start_utc < row.time_utc)
                          & (audit.end_utc > interruption_start), "valid"] = False
                interruption_start = None
        if interruption_start is not None:
            audit.loc[audit.end_utc > interruption_start, "valid"] = False
        analysis = None
        records = []
        for result in data["session_result"]:
            car = car_number(result["driver_number"])
            duration = result.get("duration")
            if car not in by_car or not isinstance(duration, list) or len(duration) != 3:
                continue
            d = by_car[car]
            records.append({"driver": d["name_acronym"], "driver_number": car,
                            "team": d["team_name"], "position": result["position"],
                            **{f"{seg}_ms": ms(t) for seg, t in zip(SEGMENTS, duration)}})
        if len(starts) == 3 and len(records) == len(by_car):
            try:
                classification = normalize_classification(pd.DataFrame(records), SEGMENTS)
                rules = knockout_format(len(records), season=item.season, round_number=item.round)
                analysis = analyse_qualifying(classification, rules, session_label=item.session_id,
                                              audit=audit)
            except ValueError:
                pass
        reason = Reason(code="historical_registration_unverified",
                        message="Historical sector timing is not verified for distance alignment.")
        return Historical(self, source, drivers, audit, analysis, [reason])

    def car(self, session_key, driver, report):
        key = f"{session_key}:{driver}"
        data = self.store.read("alternate-car", key)
        if data is not None:
            return data
        if not self.config.allow_acquisition:
            raise ServiceError(503, "historical_car_missing",
                               "Car samples are not cached.", retryable=True)
        lock_dir = self.store.root / "locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        with FileLock(lock_dir / f"{digest(key)}.lock", timeout=60):
            data = self.store.read("alternate-car", key)
            if data is None:
                report("acquiring", "Retrieving historical car samples for the selected lap.")
                data = request("car_data", {"session_key": session_key, "driver_number": driver})
                if data:
                    self.store.write("alternate-car", key, data)
                else:
                    raise ServiceError(503, "historical_car_missing",
                                       "Car samples are unavailable.", retryable=True)
        return data
