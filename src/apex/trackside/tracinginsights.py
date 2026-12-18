"""TracingInsights qualifying archive for hosted Trackside: descriptive analysis only.

TracingInsights republishes FastF1's lap table, race control, session status, weather and
circuit markers, and FastF1's *merged* lap telemetry (``Lap.get_telemetry``): car and position
channels on one timebase, each interpolated at the other feed's timestamps, with the sample
origin removed. Checked against the FastF1 archive on four reference sessions (2018 United
States, 2024 Canada, 2025 Japan, 2026 Azerbaijan): lap identity, validity flags and race
control agree; lap and sector times agree except on three laps FastF1 marks inaccurate, where
the archive has no lap time and session times 0.1-0.3 s later; merged lap telemetry agrees
with FastF1's own merged product to floating-point precision, except that a lap-boundary
sample is interpolated separately in each lap's file (positions up to 0.17 m apart).

Original car-feed and position samples are not available, so a session from here is marked
``interpolated_telemetry``. Trackside then withholds what is defined on them: research
discovery, the research reference, registration methods D and E-path (and so research
alignment and target-lap integrity), and the quantities that depend on sample timing
(apex.trackside.observations.SAMPLE_TIMED). The relaxed reference registers its speed-profile
laps with method C (spatial.reference_profile_method). Elapsed and distance traces, maps,
timing, speeds and gears are descriptive and capped at exploratory.

Still computed on the merged rows, with their measured effect (controlled Suzuka 2025 Q
comparison, development data; merged against original samples of the same laps):
- the relaxed reference: length within 1 m, zone bounds within one 5 m grid step, and the
  reference entry and exit stations (medians of per-lap events) within 4.9 m, comparable to
  the 3.4 m between methods D and C on original samples;
- the frozen-frame filter, validated on the original car feed only: it flags the same laps
  (212 of 292, one differing each way) but removes 37% more samples;
- the 0.6 s cadence rule, which cannot see a gap in the original feed between merged rows:
  1.2% of station speeds and 5.9% of approach gears were read where the original samples
  refuse a value. Each such value carries observations.MERGED_LIMITATION;
- zone times, under the same cadence rule: a median of 6.7 ms (p95 23 ms) from the
  original-sample times; a difference between two laps, a median of 9.6 ms (p95 31 ms; 5% of
  10-20 ms differences change sign). Each carries observations.MERGED_LIMITATION and its
  measured sensitivity (MERGED_ZONE_TIME, MERGED_ZONE_DIFFERENCE). A difference under 50 ms is
  not shown (MERGED_DISPLAY_RULE: a conservative display rule, not a validated threshold).

The qualifying classification is not in the archive (tif1 derives it from lap times). It is
read from Jolpica-Ergast, the origin FastF1 itself uses, and checked against the event and
season; without matched rows the classification is unavailable rather than derived.

Reading uses the standard library only (no tif1, polars or pyarrow) so it fits a small host:
JSON is fetched from the public CDN mirrors, kept gzip-compressed on disk, and decoded lap by
lap into the few channels Trackside reads. Archive content is untrusted: names are checked
before they become paths, malformed records are refused, and an offline reload must match
the checksums recorded when the session was first read. The local cache directory itself is
trusted (it is the host's private storage); the checksums detect damage and change, not an
attacker who can write there.
"""
import gzip
import hashlib
import json
import logging
import os
import math
import re
import zlib
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPException
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from filelock import FileLock

from .jobs import ServiceError, is_control
from .models import Reason

LOG = logging.getLogger(__name__)
# v2: each lap keeps its own boundary sample; incomplete laps are recorded, not filled.
VERSION = "tracinginsights-v2"
SOURCE = "TracingInsights archive (FastF1-derived; merged, interpolated lap telemetry)"
MIRRORS = ("https://cdn.jsdelivr.net/gh/TracingInsights/{year}@main/",
           "https://cdn.staticdelivr.com/gh/TracingInsights/{year}/main/")
JOLPICA = "https://api.jolpi.ca/ergast/f1/{year}/{round}/qualifying.json?limit=100"
SESSION_FILES = ("session_info.json", "session_laptimes.json", "drivers.json", "rcm.json",
                 "weather.json", "corners.json")
REQUIRED = {"session_info.json", "session_laptimes.json", "drivers.json"}
LIMIT = 16 * 1024 * 1024
AGENT = "Project-APEX Trackside/1"
INTERPOLATED = Reason(
    code="telemetry_interpolated",
    message=("Telemetry is the provider's merged lap product: car and position channels are "
             "interpolated onto one timebase and original samples are unavailable. Research "
             "alignment and research measurements are withheld; results are descriptive."))
NO_CLASSIFICATION = Reason(
    code="classification_unavailable",
    message="The official qualifying classification could not be read for this session.")
DRIVER = re.compile(r"[A-Za-z0-9]{1,8}")
CAR_CHANNELS = ("time", "rpm", "speed", "gear", "throttle", "brake", "drs", "x", "y", "z")
MALFORMED = (KeyError, TypeError, ValueError, AttributeError, IndexError, OverflowError)


class Missing(LookupError):
    """The file is absent from every mirror (HTTP 404) or from the offline cache."""


def _invalid(message):
    return ServiceError(503, "tracinginsights_invalid", message)


def _mismatch():
    return ServiceError(503, "tracinginsights_cache_mismatch",
                        "The cached telemetry archive no longer matches its record.",
                        retryable=True)


def _relative(*parts) -> str:
    """Join archive path components, refusing any that could leave the cache or the URL."""
    out = []
    for part in parts:
        for piece in str(part).split("/"):
            if piece in ("", ".", "..") or "\\" in piece or ":" in piece or "\0" in piece:
                raise _invalid("The telemetry archive named an unsafe path.")
            out.append(piece)
    return "/".join(out)


def _get(url, timeout):
    with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=timeout) as response:
        body = response.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise ValueError("TracingInsights response exceeded its size limit.")
    return body


class Archive:
    """Gzip copies of archive files under `root`, fetched on first use when `online`."""

    def __init__(self, root: Path, *, online: bool, timeout: float = 20,
                 trusted_manifest: dict | None = None):
        self.root = Path(root)
        self.online = online
        self.timeout = timeout
        # During provider recovery, only indexed bytes are reusable. In particular,
        # valid JSON on disk is not evidence that a changed file came from a mirror.
        self.trusted_manifest = trusted_manifest

    def folder(self, year, event) -> Path:
        return self.root / str(int(year)) / _relative(event) / "Qualifying"

    def _inside(self, path: Path) -> Path:
        root = self.root.resolve()
        if not path.resolve().is_relative_to(root):
            raise _invalid("The telemetry archive named an unsafe path.")
        return path

    def _cached(self, path: Path, urls, error_code, expected=None):
        """(body bytes, parsed JSON). A cached copy that is empty or does not decode to JSON is
        damaged: it is fetched again online and Missing offline."""
        path = self._inside(path)
        if path.is_file() and (self.trusted_manifest is None or expected):
            try:
                body = read_body(path)
                if not expected or hashlib.sha256(body).hexdigest() == expected:
                    return body, json.loads(body)
            except (OSError, EOFError, zlib.error, ValueError) as exc:  # damaged: read it again
                if not self.online:
                    raise Missing(str(path)) from exc
        if not self.online:
            raise Missing(str(path))
        unavailable = False
        for url in urls:
            try:
                body = _get(url, self.timeout)
                parsed = json.loads(body)
            except HTTPError as exc:
                unavailable |= exc.code != 404
                continue
            except (URLError, TimeoutError, OSError, ValueError, HTTPException):
                unavailable = True
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_name(f"{path.name}.{os.getpid()}.part")
            try:
                partial.write_bytes(gzip.compress(body, compresslevel=6))
                partial.replace(path)
            finally:
                partial.unlink(missing_ok=True)
            return body, parsed
        if unavailable or expected:
            raise ServiceError(503, error_code, "The telemetry archive did not respond.",
                               retryable=True)
        raise Missing(urls[0])

    def read(self, year, event, name):
        """(parsed JSON, sha256 of the stored bytes). Raises Missing or ServiceError."""
        name = _relative(name)
        key = name.removesuffix("_tel.json") if "/" in name else name
        expected = (self.trusted_manifest or {}).get("files", {}).get(key)
        rel = quote(f"{_relative(event)}/Qualifying/{name}")
        body, parsed = self._cached(self.folder(year, event) / f"{name}.gz",
                                    [m.format(year=int(year)) + rel for m in MIRRORS],
                                    "tracinginsights_unavailable", expected)
        return parsed, hashlib.sha256(body).hexdigest()

    def classification(self, year, round_number):
        path = self.root / str(int(year)) / f"jolpica-qualifying-{int(round_number)}.json.gz"
        body, parsed = self._cached(path, [JOLPICA.format(year=int(year), round=int(round_number))],
                                    "classification_unavailable",
                                    (self.trusted_manifest or {}).get("classification"))
        return parsed, hashlib.sha256(body).hexdigest()


def read_body(path):
    with gzip.open(path, "rb") as stream:
        body = stream.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise ValueError("Cached telemetry exceeds its size limit.")
    return body


def indexed_files(root, item, manifest):
    """Canonical paths and expected hashes, without trusting index strings as paths."""
    archive = Archive(root, online=False)
    folder = archive.folder(item.season, item.event)
    for name, sha in manifest["files"].items():
        if name in SESSION_FILES:
            filename = name
        elif re.fullmatch(r"[A-Za-z0-9]{1,8}/[0-9]+", name):
            filename = f"{name}_tel.json"
        else:
            raise ValueError("Unknown archive file.")
        yield folder / f"{filename}.gz", sha
    if manifest.get("classification"):
        number = item.round or manifest.get("round")
        path = root / str(item.season) / f"jolpica-qualifying-{int(number)}.json.gz"
        yield path, manifest["classification"]


# ------------------------------------------------------------------ decoding
def _missing(value) -> bool:
    return value is None or value == "None" or (isinstance(value, float) and np.isnan(value))


def _values(items, kind: type = float) -> list:
    """Archive arrays use the string "None" for a missing value."""
    return [(np.nan if kind is float else None) if _missing(v) else kind(v) for v in items]


def _seconds(items):
    return pd.to_timedelta(pd.Series(_values(items), dtype=float), unit="s")


def _flags(items):
    return pd.Series([None if _missing(v) else bool(v) for v in items], dtype=object)


def lap_table(raw: dict) -> pd.DataFrame:
    """session_laptimes.json -> the FastF1 lap columns Trackside reads."""
    def text(key):
        return pd.Series(_values(raw[key], str), dtype=object)

    def num(key):
        return pd.Series(_values(raw[key]), dtype=float)

    return pd.DataFrame({
        "Time": _seconds(raw["sesT"]), "Driver": text("drv"), "DriverNumber": text("dNum"),
        "LapTime": _seconds(raw["time"]), "LapNumber": num("lap"), "Stint": num("stint"),
        "PitOutTime": _seconds(raw["pout"]), "PitInTime": _seconds(raw["pin"]),
        **{f"Sector{i}Time": _seconds(raw[f"s{i}"]) for i in (1, 2, 3)},
        **{f"Sector{i}SessionTime": _seconds(raw[f"s{i}T"]) for i in (1, 2, 3)},
        "SpeedI1": num("vi1"), "SpeedI2": num("vi2"), "SpeedFL": num("vfl"), "SpeedST": num("vst"),
        "IsPersonalBest": _flags(raw["pb"]), "Compound": text("compound"), "TyreLife": num("life"),
        "FreshTyre": _flags(raw["fresh"]), "Team": text("team"),
        "LapStartTime": _seconds(raw["lST"]),
        "LapStartDate": pd.to_datetime(pd.Series(_values(raw["lSD"], str)), format="ISO8601"),
        "TrackStatus": text("status"), "Position": num("pos"), "Deleted": _flags(raw["del"]),
        "DeletedReason": text("delR").fillna(""), "FastF1Generated": _flags(raw["ff1G"]),
        "IsAccurate": _flags(raw["iacc"]),
    })


def _finite(value) -> bool:
    try:
        return not _missing(value) and math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def complete(tel) -> bool:
    """Whether a lap file's samples are a record holding every car and position channel as an
    array of the same, non-zero length as `time`, each value a finite number. A missing value
    is never filled (a missing brake value is not "brake off"): a lap that fails this has no
    telemetry, and the other laps are unaffected."""
    if not isinstance(tel, dict):
        return False
    channels = [tel.get(key) for key in CAR_CHANNELS]
    if not all(isinstance(values, list) for values in channels):
        return False
    n = len(tel["time"])
    return n > 0 and all(len(values) == n and all(_finite(v) for v in values)
                         for values in channels)


def lap_samples(tel: dict, lap_start: pd.Timedelta, t0: pd.Timestamp) -> pd.DataFrame:
    """One complete {driver}/{lap}_tel.json on the session clock. Every row is merged."""
    session_time = lap_start + pd.to_timedelta(np.asarray(tel["time"], dtype=float), unit="s")

    def channel(key):
        return np.asarray(_values(tel[key]), dtype=float)

    return pd.DataFrame({
        "Date": t0 + session_time, "SessionTime": session_time,
        "RPM": channel("rpm"), "Speed": channel("speed"), "nGear": channel("gear"),
        "Throttle": channel("throttle"), "Brake": channel("brake") > 0, "DRS": channel("drs"),
        "X": channel("x"), "Y": channel("y"), "Z": channel("z"),
    })


def _lap_time_text(text):
    """Ergast "m:ss.sss" -> Timedelta, parsed as text so milliseconds stay exact."""
    if not text:
        return pd.NaT
    parts = str(text).strip().split(":")
    return pd.Timedelta(":".join(["00"] * (3 - len(parts)) + parts))


def results_table(drivers: list, classification: dict | None) -> pd.DataFrame:
    rows = {}
    for d in drivers:
        first, last = str(d.get("fn") or ""), str(d.get("ln") or "")
        rows[str(d["dn"])] = {
            "DriverNumber": str(d["dn"]), "BroadcastName": f"{first[:1]} {last.upper()}".strip(),
            "Abbreviation": str(d["driver"]), "TeamName": str(d.get("team") or ""),
            "TeamColor": str(d.get("tc") or ""), "FirstName": first, "LastName": last,
            "FullName": f"{first} {last}".strip(), "HeadshotUrl": d.get("url"),
            "Position": np.nan, "ClassifiedPosition": "", "Q1": pd.NaT, "Q2": pd.NaT,
            "Q3": pd.NaT, "Status": ""}
    for row in (classification or {}).get("QualifyingResults", []):
        target = rows.get(str(row.get("number")))
        if target is None:
            continue
        target.update(Position=float(row["position"]), ClassifiedPosition=str(row["position"]),
                      **{seg: _lap_time_text(row.get(seg)) for seg in ("Q1", "Q2", "Q3")})
    frame = pd.DataFrame(list(rows.values()))
    return frame.sort_values("Position", na_position="last", kind="stable").reset_index(drop=True)


def _status(raw: dict) -> pd.DataFrame:
    frame = pd.DataFrame(dict(raw))
    frame["Time"] = pd.to_timedelta(frame["Time"].astype(float), unit="s")
    for column in frame.columns.drop("Time"):
        frame[column] = frame[column].astype(str)
    return frame


def race_control(raw: dict) -> pd.DataFrame:
    def text(key):
        return pd.Series(_values(raw[key], str), dtype=object)

    return pd.DataFrame({
        "Time": pd.to_datetime(pd.Series(raw["time"]), format="ISO8601"),
        "Category": text("cat"), "Message": text("msg"), "Status": text("status"),
        "Flag": text("flag"), "Scope": text("scope"),
        "Sector": pd.to_numeric(pd.Series(_values(raw["sector"])), errors="coerce"),
        "RacingNumber": text("dNum"),
        "Lap": pd.to_numeric(pd.Series(_values(raw["lap"])), errors="coerce"),
    })


def weather(raw: dict) -> pd.DataFrame:
    return pd.DataFrame({
        "Time": _seconds(raw["wT"]), "AirTemp": _values(raw["wAT"]), "Humidity": _values(raw["wH"]),
        "Pressure": _values(raw["wP"]), "Rainfall": _flags(raw["wR"]),
        "TrackTemp": _values(raw["wTT"]), "WindDirection": _values(raw["wWD"]),
        "WindSpeed": _values(raw["wWS"])})


def _markers(raw, prefix):
    numbers = raw.get(f"{prefix}Number") or []
    return pd.DataFrame({
        "X": _values(raw.get(f"{prefix}X") or []), "Y": _values(raw.get(f"{prefix}Y") or []),
        "Number": numbers, "Letter": [""] * len(numbers),
        "Angle": _values(raw.get(f"{prefix}Angle") or []),
        "Distance": _values(raw.get(f"{prefix}Distance") or [])})


def circuit_info(raw: dict):
    """corners.json -> a FastF1 CircuitInfo look-alike (positions in 1/10 m, as FastF1)."""
    letters = raw.get("CornerLetter") or [""] * len(raw["X"])
    corners = pd.DataFrame({"X": _values(raw["X"]), "Y": _values(raw["Y"]),
                            "Number": raw["CornerNumber"],
                            "Letter": ["" if _missing(x) else str(x) for x in letters],
                            "Angle": _values(raw["Angle"]), "Distance": _values(raw["Distance"])})
    return SimpleNamespace(corners=corners, marshal_sectors=_markers(raw, "MarshalSector"),
                           marshal_lights=_markers(raw, "MarshalLight"),
                           rotation=float(raw.get("Rotation") or 0.0),
                           layout=(raw.get("LayoutYear"), raw.get("LayoutRound")))


# ------------------------------------------------------------------ the session
class Session:
    """The slice of fastf1.core.Session that Trackside reads, built from the archive.

    Laps, results and telemetry are FastF1's own classes, so lap slicing and padding behave as
    in FastF1. `car_data` and `pos_data` hold the same merged frames: every sample in them is
    interpolated in at least one channel, which `interpolated_telemetry` declares."""

    _QUALI_LIKE_SESSIONS = ("Qualifying", "Sprint Qualifying", "Sprint Shootout")
    interpolated_telemetry = True
    name = "Qualifying"

    def __init__(self, year, event, round_number, info, tables, source_ref, manifest, reasons,
                 classified):
        import fastf1.core as core
        from fastf1.events import Event

        self.session_info = info["session_info"]
        meeting = self.session_info.get("Meeting", {})
        self.t0_date = pd.Timestamp(info["t0_date"])
        self.session_start_time = pd.Timedelta(seconds=float(info["session_start_time"] or 0))
        start = self.session_info.get("StartDate")
        self.date = (pd.Timestamp(start) - pd.Timedelta(self.session_info.get("GmtOffset") or 0)
                     if start else None)
        self.event = Event({"RoundNumber": int(round_number), "EventName": event,
                            "Location": meeting.get("Location", ""),
                            "Country": meeting.get("Country", {}).get("Name", ""),
                            "OfficialEventName": meeting.get("OfficialName", ""),
                            "EventDate": self.date, "EventFormat": ""}, year=int(year))
        self.api_path = None
        self.track_status = _status(info["track_status"])
        self.session_status = _status(info["session_status"])
        self._session_split_times = None
        self.results = core.SessionResults(tables["results"], _force_default_cols=True)
        self.laps = core.Laps(tables["laps"], session=self)
        self.car_data = {num: core.Telemetry(frame, session=self, driver=num)
                         for num, frame in tables["car"].items()}
        self.pos_data = self.car_data
        self.race_control_messages = tables["rcm"]
        self.weather_data = tables["weather"]
        self._circuit = tables["circuit"]
        # (car number, lap number) of every lap with its own complete telemetry file. Lap
        # windows are sliced from one merged feed per driver, so a lap without its file would
        # otherwise pick up the boundary rows of the laps either side (series.has_telemetry).
        self.telemetry_laps = frozenset(tables["telemetry_laps"])
        self.source_ref = source_ref
        self.source_version = VERSION
        self.manifest = manifest
        self.reasons = reasons
        # Classification origin for apex.comparison.fastf1_adapter.official_classification.
        self._apex_results_derived = False if classified else None
        self.round = int(round_number)

    @property
    def drivers(self):
        return list(self.results["DriverNumber"].unique())

    def get_circuit_info(self):
        if self._circuit is None:
            raise LookupError("The archive has no circuit markers for this session.")
        return self._circuit


def _identity(info, year, event):
    si = info.get("session_info", {})
    meeting = si.get("Meeting", {})
    t0 = pd.Timestamp(info["t0_date"]) if info.get("t0_date") else None
    if (str(meeting.get("Name", "")).casefold() != str(event).casefold()
            or si.get("Type") != "Qualifying" or t0 is None or t0.year != int(year)):
        raise ServiceError(503, "tracinginsights_identity_unverified",
                           "The telemetry archive did not identify this qualifying session.")


def _classification(archive, year, event, round_number):
    """Jolpica-Ergast qualifying rows when they name the same season and event, else None."""
    if not round_number:
        return None, None
    try:
        data, sha = archive.classification(year, round_number)
        race = data["MRData"]["RaceTable"]["Races"][0]
    except ServiceError as error:
        if is_control(error) or (archive.trusted_manifest or {}).get("classification"):
            raise
        LOG.warning("Qualifying classification unavailable: %s %s (%s)", year, event, error)
        return None, None
    except (Missing, KeyError, IndexError, TypeError, ValueError):
        LOG.warning("Qualifying classification unavailable: %s %s", year, event, exc_info=True)
        return None, None
    if (int(race.get("season", 0)) != int(year)
            or str(race.get("raceName", "")).casefold() != str(event).casefold()):
        LOG.warning("Qualifying classification names another event: %s", race.get("raceName"))
        return None, None
    return race, sha


def _driver_frames(frames, numbers):
    """One merged frame per driver. Adjacent laps share their boundary instant, and each lap
    file interpolates it separately; the later lap's row is kept, so every lap starts on its
    own first sample (the earlier lap then ends on it)."""
    car = {}
    for driver, parts in frames.items():
        ordered = [frame for _, frame in sorted(parts, key=lambda part: part[0])]
        merged = pd.concat(ordered, ignore_index=True).sort_values("SessionTime", kind="stable")
        merged = merged.drop_duplicates("SessionTime", keep="last").reset_index(drop=True)
        merged["Time"] = merged["SessionTime"] - merged["SessionTime"].iloc[0]
        merged["Source"] = "merged"
        car[str(numbers[driver])] = merged
    return car


def load(item, archive: Archive, report, *, manifest=None, workers: int = 6) -> Session:
    """Open one qualifying session. `manifest` (a previous load's record) lists the lap files
    to read offline, and the reload must reproduce it exactly; online, every lap file is
    fetched once and cached.

    Raises ServiceError: absent everywhere -> tracinginsights_session_missing; no response ->
    tracinginsights_unavailable; another session -> tracinginsights_identity_unverified;
    malformed or unsafe content -> tracinginsights_invalid; an offline copy that differs from
    its record -> tracinginsights_cache_mismatch."""
    year, event = int(item.season), item.event
    if manifest is not None and manifest.get("version") != VERSION:
        raise _mismatch()
    lock_dir = archive.root / "locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    lock = lock_dir / f"{year}-{hashlib.sha256(event.encode()).hexdigest()[:16]}.lock"
    with FileLock(lock, timeout=300):
        report("acquiring", "Reading the telemetry archive.")
        files, shas = {}, {}
        try:
            for name in SESSION_FILES:
                report()
                try:
                    files[name], shas[name] = archive.read(year, event, name)
                except Missing:
                    if name in REQUIRED:
                        raise
                    files[name] = None
        except Missing as exc:
            if manifest is not None:         # it was read before: the cached copy is damaged
                raise _mismatch() from exc
            raise ServiceError(503, "tracinginsights_session_missing",
                               "The telemetry archive has no copy of this session.") from exc
        try:
            session, record = _decode(item, archive, report, files, shas, manifest, workers)
        except MALFORMED as exc:
            LOG.warning("Malformed archive record: %s %s", year, event, exc_info=True)
            raise _invalid("The telemetry archive returned a malformed record.") from exc
    if manifest is not None and record != manifest:
        raise _mismatch()
    return session


def _decode(item, archive, report, files, shas, manifest, workers):
    year, event = int(item.season), item.event
    info = files["session_info.json"]
    _identity(info, year, event)
    laps = lap_table(files["session_laptimes.json"])
    drivers = [d for d in laps["Driver"] if d is not None]
    if not all(isinstance(d, str) and DRIVER.fullmatch(d) for d in drivers):
        raise _invalid("The telemetry archive named an unknown driver code.")
    meeting = info["session_info"].get("Meeting", {})
    round_number = item.round or int(meeting.get("Number") or 0)
    race, class_sha = _classification(archive, year, event, round_number)
    t0 = pd.Timestamp(info["t0_date"])
    wanted = [(str(d), int(n), s) for d, n, s in
              zip(laps["Driver"], laps["LapNumber"], laps["LapStartTime"])
              if d is not None and pd.notna(n) and pd.notna(s)]
    if manifest is not None:
        listed = {(d, int(n)) for d, n in [*manifest.get("laps", []),
                                           *manifest.get("incomplete", [])]}
        wanted = [w for w in wanted if (w[0], w[1]) in listed]
    report("acquiring", f"Reading telemetry for {len(wanted)} laps.")

    def one(entry):
        report()
        driver, number, start = entry
        try:
            tel, sha = archive.read(year, event, f"{driver}/{number}_tel.json")
        except Missing:
            return entry, None, None, None
        samples = tel.get("tel") if isinstance(tel, dict) else None
        if not complete(samples):
            return entry, None, sha, "incomplete"
        return entry, lap_samples(samples, start, t0), sha, None

    frames, read, incomplete = {}, [], []
    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        for (driver, number, _), frame, sha, why in pool.map(one, wanted):
            report()                       # cancellation and the job time limit, per lap
            if sha is not None:
                shas[f"{driver}/{number}"] = sha
            if why == "incomplete":
                incomplete.append([driver, number])
            if frame is None or not len(frame):
                continue
            frames.setdefault(driver, []).append((number, frame))
            read.append([driver, number])
    finally:  # Drain in-flight reads before releasing the archive and acquisition locks.
        pool.shutdown(wait=True, cancel_futures=True)
    results = results_table(files["drivers.json"]["drivers"], race)
    classified = race is not None and bool(results["Position"].notna().any())
    number_of = dict(zip(laps["Driver"], laps["DriverNumber"]))
    tables = {
        "laps": laps, "results": results,
        "car": _driver_frames(frames, number_of),
        "rcm": race_control(files["rcm.json"]) if files["rcm.json"] else _empty_rcm(),
        "weather": weather(files["weather.json"]) if files["weather.json"] else None,
        "circuit": circuit_info(files["corners.json"]) if files["corners.json"] else None,
        "telemetry_laps": {(str(number_of[d]), int(n)) for d, n in read},
    }
    record = {"year": year, "event": event, "laps": sorted(read), "incomplete": sorted(incomplete),
              "files": shas, "classification": class_sha if classified else None,
              "version": VERSION}
    if not item.round:
        record["round"] = round_number
    reasons = [INTERPOLATED] + ([] if classified else [NO_CLASSIFICATION])
    source_ref = MIRRORS[0].format(year=year) + quote(f"{_relative(event)}/Qualifying/")
    return Session(year, event, round_number, info, tables, source_ref, record, reasons,
                   classified), record


def _empty_rcm():
    return pd.DataFrame({c: pd.Series(dtype=object) for c in
                         ("Time", "Category", "Message", "Status", "Flag", "Scope", "Sector",
                          "RacingNumber", "Lap")})
