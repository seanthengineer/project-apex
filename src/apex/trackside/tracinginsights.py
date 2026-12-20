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
season; without matched rows the classification is unavailable rather than derived. When only
the event name differs, the rows are accepted solely by apex.trackside.classification's
verified-round checks, against the season schedule (stored content-addressed and pinned by
its checksum in the record) and the session's own lap timing.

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
import uuid
import zlib
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from http.client import HTTPException
from pathlib import Path
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from filelock import FileLock, Timeout

from apex.qualifying.numbers import car_number

from .classification import (MATCHED_BY_ROUND, ArchiveFacts, CatalogueFacts, LapEvidence,
                             verify_round)
from .jobs import ServiceError, is_control
from .models import Reason

LOG = logging.getLogger(__name__)
# v2: each lap keeps its own boundary sample; incomplete laps are recorded, not filled.
VERSION = "tracinginsights-v2"
SOURCE = "TracingInsights archive (FastF1-derived; merged, interpolated lap telemetry)"
MIRRORS = ("https://cdn.jsdelivr.net/gh/TracingInsights/{year}@main/",
           "https://cdn.staticdelivr.com/gh/TracingInsights/{year}/main/")
JOLPICA = "https://api.jolpi.ca/ergast/f1/{year}/{round}/qualifying.json?limit=100"
JOLPICA_SCHEDULE = "https://api.jolpi.ca/ergast/f1/{year}.json?limit=100"
SHA256 = re.compile(r"[0-9a-f]{64}")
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


# The CDN mirrors are asked for gzip transfers (about a third of the bytes on the wire); a live
# check of 224 archive files on both mirrors found the decoded bytes identical to uncompressed
# transfers in every case. Jolpica requests are unchanged.
_COMPRESSED = tuple(mirror.split("{year}")[0] for mirror in MIRRORS)


def _get(url, timeout):
    compressed = url.startswith(_COMPRESSED)
    headers = {"User-Agent": AGENT}
    if compressed:
        headers["Accept-Encoding"] = "gzip"
    with urlopen(Request(url, headers=headers), timeout=timeout) as response:
        body = response.read(LIMIT + 1)
        encodings = _encodings(response.headers)
    if len(body) > LIMIT:
        raise ValueError("TracingInsights response exceeded its size limit.")
    if not encodings:
        return body
    if not compressed or encodings != ["gzip"]:
        raise ValueError("TracingInsights response used an encoding it was not asked for.")
    return _gunzip(body)


def _encodings(headers):
    """Every coding named by every Content-Encoding header, in order, without `identity`."""
    if hasattr(headers, "get_all"):
        values = headers.get_all("Content-Encoding") or []
    else:
        values = [headers.get("Content-Encoding")] if headers.get("Content-Encoding") else []
    codings = [c.strip().lower() for value in values for c in str(value).split(",")]
    return [c for c in codings if c and c != "identity"]


def _gunzip(body):
    """One complete gzip member, decoded to at most LIMIT bytes; anything else is refused."""
    stream = zlib.decompressobj(16 + zlib.MAX_WBITS)
    try:
        decoded = stream.decompress(body, LIMIT + 1)
    except zlib.error as exc:
        raise ValueError("TracingInsights response was not valid gzip.") from exc
    if len(decoded) > LIMIT:
        raise ValueError("TracingInsights response exceeded its size limit.")
    if not stream.eof or stream.unused_data or stream.unconsumed_tail:
        raise ValueError("TracingInsights response was not valid gzip.")
    return decoded


_PATH_LOCKS: dict[str, list] = {}       # key -> [lock, users]; removed when unused
_PATH_LOCKS_GUARD = threading.Lock()

# Classifications in use by archive loads still in flight: key -> [sha256, users]. A load
# naming the same round while one is running reuses those bytes, which this process fetched
# from Jolpica during that load, rather than replacing the file the running load depends on
# (in the serial design the two loads could not overlap). Once every load that used a copy has
# finished, the next load fetches again, exactly as before.
_IN_FLIGHT: dict[str, list] = {}


def _lock_key(path):
    return os.path.normcase(os.path.abspath(path))


@contextmanager
def _cooperative(lock, report, budget=None):
    """Acquire `lock` (a threading lock or a FileLock) in 0.1 s attempts, calling `report()`
    between them so a cancelled or expired job stops waiting. A FileLock keeps its total
    `budget` (monotonic seconds) and raises its own Timeout when it runs out, as before."""
    deadline = None if budget is None else time.monotonic() + budget
    while True:
        try:
            if lock.acquire(timeout=0.1) is False:      # threading locks return False
                raise Timeout(str(lock))
            break
        except Timeout:
            if deadline is not None and time.monotonic() >= deadline:
                raise
            if report is not None:
                report()
    try:
        if report is not None:
            report()
        yield
    finally:
        lock.release()


@contextmanager
def _path_lock(path, report=None):
    key = _lock_key(path)
    with _PATH_LOCKS_GUARD:
        entry = _PATH_LOCKS.setdefault(key, [threading.Lock(), 0])
        entry[1] += 1
    try:
        with _cooperative(entry[0], report):
            yield
    finally:
        with _PATH_LOCKS_GUARD:
            entry[1] -= 1
            if entry[1] == 0 and _PATH_LOCKS.get(key) is entry:
                del _PATH_LOCKS[key]


def _plain(resolved: Path) -> Path:
    """`resolved` without a Windows extended-length prefix. Windows resolves a file that is
    being written at that moment to its extended-length form, the same location, which would
    otherwise never compare as inside the archive root."""
    text = str(resolved)
    if os.name == "nt" and text.startswith("\\\\?\\"):
        rest = text[4:]
        return Path("\\\\" + rest[4:] if rest[:4].upper() == "UNC\\" else rest)
    return resolved


class Archive:
    """Gzip copies of archive files under `root`, fetched on first use when `online`."""

    def __init__(self, root: Path, *, online: bool, timeout: float = 20,
                 trusted_manifest: dict | None = None, gate=None, report=None):
        self.root = Path(root)
        self.online = online
        self.timeout = timeout
        self.gate = gate                 # the provider's FairGate, shared by every session
        self.report = report             # the job's report(): waits for a permit are cancellable
        # During provider recovery, only indexed bytes are reusable. In particular,
        # valid JSON on disk is not evidence that a changed file came from a mirror.
        self.trusted_manifest = trusted_manifest
        self._in_flight: list | None = None      # [(key, entry)] while a load is running

    @contextmanager
    def scope(self):
        """One archive load: classifications it fetches are shared with loads that overlap it,
        and stop being shared when it ends."""
        self._in_flight = []
        try:
            yield self
        finally:
            with _PATH_LOCKS_GUARD:
                for key, entry in self._in_flight:
                    entry[1] -= 1
                    if entry[1] <= 0 and _IN_FLIGHT.get(key) is entry:
                        del _IN_FLIGHT[key]
            self._in_flight = None

    def _fetch(self, url):
        """One transfer. With a gate, the request and its body read hold one of the
        process-wide permits; nothing else is acquired while a permit is held."""
        with self.gate.hold(self.report) if self.gate is not None else nullcontext():
            return _get(url, self.timeout)

    def folder(self, year, event) -> Path:
        return self.root / str(int(year)) / _relative(event) / "Qualifying"

    def _inside(self, path: Path) -> Path:
        root = _plain(self.root.resolve())
        if not _plain(path.resolve()).is_relative_to(root):
            raise _invalid("The telemetry archive named an unsafe path.")
        return path

    def _cached(self, path: Path, urls, error_code, expected=None, fetched=None):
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
                body = self._fetch(url)
                parsed = json.loads(body)
            except HTTPError as exc:
                unavailable |= exc.code != 404
                continue
            except (URLError, TimeoutError, OSError, ValueError, HTTPException):
                unavailable = True
                continue
            path.parent.mkdir(parents=True, exist_ok=True)
            partial = path.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex}.part")
            try:
                partial.write_bytes(gzip.compress(body, compresslevel=6))
                partial.replace(path)
                if fetched is not None:
                    fetched.append(path)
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
        # One writer per path in this process: concurrent loads naming the same round read the
        # first one's copy instead of fetching (and pinning) a possibly different body.
        with _path_lock(path, self.report):
            key = _lock_key(path)
            expected = (self.trusted_manifest or {}).get("classification")
            with _PATH_LOCKS_GUARD:
                shared = _IN_FLIGHT.get(key) if self._in_flight is not None else None
            if shared is not None and self.trusted_manifest is not None:
                # What Jolpica served during an overlapping load: a fetch now would replace
                # the file that load uses, and its result is no fresher evidence than this.
                expected = shared[0]
            fetched = []
            body, parsed = self._cached(path, [JOLPICA.format(year=int(year),
                                                              round=int(round_number))],
                                        "classification_unavailable", expected, fetched)
            sha = hashlib.sha256(body).hexdigest()
            if self._in_flight is not None and (fetched or (shared and shared[0] == sha)):
                with _PATH_LOCKS_GUARD:
                    entry = _IN_FLIGHT.get(key)
                    if entry is None or entry[0] != sha:
                        entry = _IN_FLIGHT[key] = [sha, 0]
                    entry[1] += 1
                    self._in_flight.append((key, entry))
        return parsed, sha

    def schedule_path(self, year, sha) -> Path:
        if not (isinstance(sha, str) and SHA256.fullmatch(sha)):
            raise ValueError("Unknown schedule checksum.")
        return self.root / str(int(year)) / f"jolpica-schedule.{sha}.json.gz"

    def schedule(self, year, expected_sha=None):
        """(parsed JSON, sha256) of the Jolpica season schedule.

        Copies are content-addressed, one file per distinct response, so a later refresh never
        replaces the copy another session's record pins. With `expected_sha` the pinned copy
        is used when it is intact, whatever `trusted_manifest` says; offline, an unpinned or
        damaged copy is Missing (a copy is never chosen by guess). Online, the schedule is
        fetched and stored under its own checksum, which the caller records."""
        if expected_sha:
            path = self._inside(self.schedule_path(year, expected_sha))
            try:
                body = read_body(path)
                if hashlib.sha256(body).hexdigest() == expected_sha:
                    return json.loads(body), expected_sha
            except (OSError, EOFError, zlib.error, ValueError):
                pass
        url = JOLPICA_SCHEDULE.format(year=int(year))
        if not self.online:
            raise Missing(url)
        try:
            body = self._fetch(url)
            parsed = json.loads(body)
        except HTTPError as exc:
            if exc.code == 404:
                raise Missing(url) from exc
            raise _schedule_unavailable() from exc
        except (URLError, TimeoutError, OSError, ValueError, HTTPException) as exc:
            raise _schedule_unavailable() from exc
        sha = hashlib.sha256(body).hexdigest()
        path = self._inside(self.schedule_path(year, sha))
        try:
            stored = hashlib.sha256(read_body(path)).hexdigest() == sha
        except (OSError, EOFError, zlib.error, ValueError):
            stored = False
        if not stored:
            _write_once(path, body)
        return parsed, sha


def _schedule_unavailable():
    return ServiceError(503, "classification_unavailable",
                        "The season schedule did not respond.", retryable=True)


def _write_once(path: Path, body: bytes):
    """Atomic gzip write under a temporary name unique to this writer."""
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex}.part")
    try:
        partial.write_bytes(gzip.compress(body, compresslevel=6))
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)


def read_body(path):
    with gzip.open(path, "rb") as stream:
        body = stream.read(LIMIT + 1)
    if len(body) > LIMIT:
        raise ValueError("Cached telemetry exceeds its size limit.")
    return body


def record_current(item, manifest) -> bool:
    """Whether the catalogue still states what a round-route record was verified against."""
    return (not isinstance(manifest, dict) or manifest.get("classification_basis") != "round"
            or manifest.get("catalogue_qualifying_utc") == getattr(item, "date", None))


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
    if manifest.get("schedule"):
        yield archive.schedule_path(item.season, manifest["schedule"]), manifest["schedule"]


# ------------------------------------------------------------------ decoding
def _missing(value) -> bool:
    return value is None or value == "None" or (isinstance(value, float) and np.isnan(value))


_EXACT = 2.0 ** 53       # every int below this magnitude converts to binary64 exactly
_NUMERIC = frozenset((int, float))
_FAST_PATH_CALLS = 0     # how often _floats took the vectorised path (inspected by tests)


def _floats(items):
    """`items` as a float array exactly as `_values(items)` would give it, or None when the
    per-element rules are needed. Only lists of exact `int` and `float` values qualify: bools,
    strings ("None", numeric text), None and containers keep the reference path. Integers
    beyond 2**53 (or any value that magnitude, including infinities) also take the reference
    path, so no value is ever rounded differently. NaNs become `np.nan`, as `_missing` does."""
    global _FAST_PATH_CALLS
    if not set(map(type, items)) <= _NUMERIC:
        return None
    try:
        array = np.array(items, dtype=float)
    except (OverflowError, TypeError, ValueError):
        return None
    # An int beyond 2**53 rounds to at least 2**53 (rounding is monotonic), so `>=` catches
    # every inexact conversion. Infinities can only come from float inputs (an int too large
    # for binary64 raises OverflowError above) and are kept, as float() keeps them.
    if array.ndim != 1 or (np.abs(array[np.isfinite(array)]) >= _EXACT).any():
        return None
    nan = np.isnan(array)
    if nan.any():
        array[nan] = np.nan
    _FAST_PATH_CALLS += 1
    return array


def _values(items, kind: type = float) -> list:
    """Archive arrays use the string "None" for a missing value."""
    if kind is float:
        array = _floats(items)
        if array is not None:
            return array.tolist()
    return [(np.nan if kind is float else None) if _missing(v) else kind(v) for v in items]


def _float_array(items) -> np.ndarray:
    array = _floats(items)
    return array if array is not None else np.asarray(_values(items), dtype=float)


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
    return n > 0 and all(len(values) == n and _all_finite(values) for values in channels)


def _all_finite(values) -> bool:
    array = _floats(values)
    if array is not None:
        return bool(np.isfinite(array).all())
    return all(_finite(v) for v in values)


def lap_samples(tel: dict, lap_start: pd.Timedelta, t0: pd.Timestamp) -> pd.DataFrame:
    """One complete {driver}/{lap}_tel.json on the session clock. Every row is merged."""
    session_time = lap_start + pd.to_timedelta(np.asarray(tel["time"], dtype=float), unit="s")

    def channel(key):
        return _float_array(tel[key])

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
    # How the classification was matched: "name", "round" (classification.verify_round), or
    # None when it is unavailable.
    classification_basis = None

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


def archive_facts(info: dict):
    """The raw session_info values the verified-round route compares."""
    si = info.get("session_info", {})
    meeting = si.get("Meeting", {})
    return ArchiveFacts(meeting_number=meeting.get("Number"), start_date=si.get("StartDate"),
                        gmt_offset=si.get("GmtOffset"), location=meeting.get("Location"))


def roster(drivers: dict) -> dict:
    """drivers.json -> {car number: driver code}, as results_table reads it."""
    return {str(d["dn"]): str(d["driver"]) for d in drivers["drivers"]}


def lap_evidence(year, event, round_number, info, laps, files):
    """The website's lap inventory for this session (segments, validity), built from the
    session status, race control and lap table only: the session has no classification and
    no car samples, so nothing here can depend on the rows being verified."""
    from . import inventory

    tables = {"laps": laps, "results": results_table(files["drivers.json"]["drivers"], None),
              "car": {}, "rcm": race_control(files["rcm.json"]) if files.get("rcm.json")
              else _empty_rcm(), "weather": weather(files["weather.json"])
              if files.get("weather.json") else None, "circuit": None, "telemetry_laps": set()}
    session = Session(year, event, round_number, info, tables, "", {}, [], False)
    inv = inventory.build(session, f"{int(year)}_{event}")
    columns = ["driver_number", "lap_number", "segment", "lap_time_ms", "validity", "kind"]
    # Membership and duplicate records are read from the provider's lap table itself: the
    # inventory keeps only the first record of a repeated (car, lap), so the records must agree
    # on every field (a copy differing only in PitOutTime turns a flying lap into an out lap).
    timed, records = set(), {}
    fields = list(laps.columns)
    for row in laps.itertuples(index=False, name=None):
        values = dict(zip(fields, row))
        car, lap, time = values["DriverNumber"], values["LapNumber"], values["LapTime"]
        if _missing(car) or str(car).strip() == "":
            continue
        car = car_number(car)
        ms = None if pd.isna(time) else round(pd.Timedelta(time).total_seconds() * 1000)
        if ms is not None and ms > 0:
            timed.add(car)
        if not pd.isna(lap):
            records.setdefault((car, float(lap)), []).append(tuple(_field(v) for v in row))
    conflicting = sorted({car for (car, _), rows in records.items() if len(set(rows)) > 1},
                         key=lambda c: (len(c), c))
    ends = {(str(car), int(lap)): pd.Timestamp(end) for car, lap, end in
            zip(inv.laps["driver_number"], inv.laps["lap_number"], inv.laps["end_utc"])
            if pd.notna(lap) and pd.notna(end)}
    return LapEvidence(laps=inv.laps[columns].reset_index(drop=True),
                       segments_from=inv.segments_from, timed_cars=frozenset(timed),
                       conflicting=tuple(conflicting),
                       duplicates=sum(len(rows) - 1 for rows in records.values()),
                       unpinned_deletions=_unpinned_deletions(session, inv), lap_ends=ends,
                       contradicted_pins=_contradicted_pins(inv))


# How the validity audit pins a deletion to one lap (apex.qualifying.laps.match_deletions).
PINNED = ("incident_time", "incident_time_tol", "stated_time")


def _field(value):
    """A lap-table value comparable across duplicate records (every kind of null is None)."""
    return None if pd.api.types.is_scalar(value) and pd.isna(value) else value


def _unpinned_deletions(session, inv):
    """Race-control deletions whose lap the validity audit did not establish, as
    (car, stated time ms | None, race-control lap | None, published UTC | None, pinned lap |
    None); None when race control cannot be read without the audit. The pinned lap is the
    audit's for a deletion it pinned but left open (the verifier holds it to concern that lap).

    Open are: every deletion when the audit could not run; deletions it left unmatched or
    ambiguous, or pinned to a lap whose time contradicts the stated time; and a deletion it
    pinned but whose lap it then restored on weak evidence. The audit applies any reinstatement
    pinned to that lap, in publication order; a restoration is accepted only from a
    reinstatement that is itself pinned without contradiction and verifiably published after
    the deletion. An open deletion is withdrawn only by a reinstatement of the same car stating
    the same time, verifiably published after it, and one the audit pinned to a lap only when
    no other lap of the car has that time (otherwise it speaks for its lap alone); others
    withdraw nothing, which can only refuse."""
    from apex.qualifying import fastf1_adapter as qualifying
    from apex.qualifying.laps import parse_deletion_messages

    if inv.audited:
        found = inv.deletions
        if found is None or not len(found):
            return ()
        established = found["match_method"].isin(PINNED) & ~found["stated_time_agrees"].map(
            lambda v: v is False)
    else:
        try:
            found = parse_deletion_messages(qualifying.race_control_frame(session),
                                            qualifying.gmt_offset(session))
        except Exception:  # noqa: BLE001 - the verifier refuses when race control is unknown
            LOG.warning("Race control unreadable for %s %s", session.event, session.year,
                        exc_info=True)
            return None
        established = pd.Series(False, index=found.index)
    reinstated = [(index, r) for index, r in found.iterrows() if r["action"] != "deleted"]
    laps = getattr(inv, "laps", None)

    def only_lap(car, time, lap):
        """Whether `lap` is the car's only lap of `time` ms (False when laps are unknown)."""
        if laps is None or pd.isna(lap):
            return False
        same = laps[(laps["driver_number"].map(car_number) == car)
                    & (laps["lap_time_ms"] == time)]["lap_number"]
        return len(same) > 0 and all(pd.notna(n) and int(n) == int(lap) for n in same)

    def after(r, d):
        return (pd.notna(d["message_utc"]) and pd.notna(r["message_utc"])
                and r["message_utc"] > d["message_utc"])

    out = []
    for index, d in found.sort_values("message_utc", kind="stable").iterrows():
        if d["action"] != "deleted":
            continue
        car = car_number(d["driver_number"])
        stated = None if pd.isna(d["stated_time_ms"]) else int(d["stated_time_ms"])
        mine = [(i, r) for i, r in reinstated if car_number(r["driver_number"]) == car]
        if established.loc[index]:
            # Reinstatements the audit may have applied to this lap after the deletion: all but
            # those verifiably published before it (an unknown publication time sorts last, and
            # the audit's order of messages published at the same instant is not defined).
            lap = d.get("lap_number")
            applied = [(i, r) for i, r in mine if pd.notna(r.get("lap_number")) and pd.notna(lap)
                       and int(r["lap_number"]) == int(lap) and not (
                           pd.notna(r["message_utc"]) and pd.notna(d["message_utc"])
                           and r["message_utc"] < d["message_utc"])]
            if all(established.loc[i] and after(r, d) for i, r in applied):
                continue                                  # deleted, or restored on firm evidence
        elif stated is not None and any(
                pd.notna(r["stated_time_ms"]) and int(r["stated_time_ms"]) == stated
                and after(r, d) and (not established.loc[i]
                                     or only_lap(car, stated, r.get("lap_number")))
                for i, r in mine):
            continue                                      # withdrawn by a later reinstatement
        pinned = d.get("lap_number") if established.loc[index] else None
        out.append((car, stated, None if pd.isna(d["rc_lap"]) else int(d["rc_lap"]),
                    None if pd.isna(d["message_utc"]) else pd.Timestamp(d["message_utc"]),
                    None if pinned is None or pd.isna(pinned) else int(pinned)))
    return tuple(out)


def _contradicted_pins(inv):
    """(car, stated time ms, lap number), in publication order, of the race-control deletions
    and reinstatements the validity audit pinned to a lap whose time is not the time the message
    states. Read only for the verifier: the audit's validity marks are left as they are."""
    found = inv.deletions if inv.audited else None
    if found is None or not len(found):
        return ()
    bad = found[found["match_method"].isin(PINNED)
                & found["stated_time_agrees"].map(lambda v: v is False)]
    return tuple((car_number(d["driver_number"]), int(d["stated_time_ms"]), int(d["lap_number"]))
                 for _, d in bad.sort_values("message_utc", kind="stable").iterrows())


def _identity(info, year, event):
    si = info.get("session_info", {})
    meeting = si.get("Meeting", {})
    t0 = pd.Timestamp(info["t0_date"]) if info.get("t0_date") else None
    if (str(meeting.get("Name", "")).casefold() != str(event).casefold()
            or si.get("Type") != "Qualifying" or t0 is None or t0.year != int(year)):
        raise ServiceError(503, "tracinginsights_identity_unverified",
                           "The telemetry archive did not identify this qualifying session.")


def _classification(archive, item, round_number, pinned, facts):
    """(race, sha, extra). Jolpica-Ergast qualifying rows when they name the same season and
    event (extra None), or, when only the name differs, when classification.verify_round
    accepts them (extra: the record fields of that route); else (None, None, None).

    `pinned` is the schedule checksum a previous record holds. `facts` is called only on the
    round route: () -> (ArchiveFacts, roster, LapEvidence)."""
    year, event = int(item.season), item.event
    if not round_number:
        return None, None, None
    try:
        data, sha = archive.classification(year, round_number)
        race = data["MRData"]["RaceTable"]["Races"][0]
        season = int(race.get("season", 0))      # a race that is not a record, or no season
    except ServiceError as error:
        if is_control(error) or (archive.trusted_manifest or {}).get("classification"):
            raise
        LOG.warning("Qualifying classification unavailable: %s %s (%s)", year, event, error)
        return None, None, None
    except (Missing, KeyError, IndexError, TypeError, ValueError, AttributeError, OverflowError):
        LOG.warning("Qualifying classification unavailable: %s %s", year, event, exc_info=True)
        return None, None, None
    if season != int(year):
        LOG.warning("Qualifying classification names another event: %s", race.get("raceName"))
        return None, None, None
    if str(race.get("raceName", "")).casefold() == str(event).casefold():
        return race, sha, None
    named = race.get("raceName")
    if not (isinstance(named, str) and named.strip()):   # no name: not a differently named event
        LOG.warning("Qualifying classification names another event: %s", named)
        return None, None, None
    return _by_round(archive, item, round_number, data, sha, pinned, facts)


def _by_round(archive, item, round_number, data, sha, pinned, facts):
    year, event = int(item.season), item.event
    named = data["MRData"]["RaceTable"]["Races"][0].get("raceName")
    try:
        schedule, schedule_sha = archive.schedule(year, pinned)
    except ServiceError as error:
        if is_control(error) or pinned:
            raise
        LOG.warning("Season schedule unavailable: %s %s (%s)", year, event, error)
        return None, None, None
    except (Missing, ValueError):
        LOG.warning("Season schedule unavailable: %s %s", year, event, exc_info=True)
        return None, None, None
    catalogue = CatalogueFacts(season=year, round=getattr(item, "round", None) or 0,
                               qualifying_utc=getattr(item, "date", None))
    try:
        archive_rec, drivers, evidence = facts()
        verdict = verify_round(data, schedule, round_number, catalogue, archive_rec, drivers,
                               evidence)
    except MALFORMED:
        LOG.warning("Qualifying classification could not be verified: %s %s", year, event,
                    exc_info=True)
        return None, None, None
    if verdict.failed:
        LOG.warning("Qualifying classification names another event (%s) and failed %s: %s %s",
                    named, verdict.failed, year, event)
        return None, None, None
    LOG.info("Qualifying classification matched by round: %s %s (%s)", year, event, named)
    return verdict.race, sha, {"classification_basis": "round", "schedule": schedule_sha,
                               "catalogue_qualifying_utc": catalogue.qualifying_utc,
                               "classification_check": verdict.check}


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


def load(item, archive: Archive, report, *, manifest=None, workers: int = 6,
         preview=None) -> Session:
    """Open one qualifying session (see `_load`), as one archive load: classifications it
    fetches are shared with overlapping loads only while it runs."""
    with archive.scope():
        return _load(item, archive, report, manifest=manifest, workers=workers, preview=preview)


def _load(item, archive: Archive, report, *, manifest=None, workers: int = 6,
          preview=None) -> Session:
    """Open one qualifying session. `manifest` (a previous load's record) lists the lap files
    to read offline, and the reload must reproduce it exactly; online, every lap file is
    fetched once and cached.

    `preview(session)`, for an online load: called once, before the lap telemetry, with a
    provisional session (`telemetry_pending`: no car data, every lap's samples unknown) built
    from the metadata, once the fastest timed lap of each driver has been read and at least
    one exists. Those reads are kept for the full load, so no file is fetched twice and the
    returned session is exactly the one a load without a preview builds.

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
    with _cooperative(FileLock(lock), report, budget=300):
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
            session, record = _decode(item, archive, report, files, shas, manifest, workers,
                                      None if manifest is not None else preview)
        except MALFORMED as exc:
            LOG.warning("Malformed archive record: %s %s", year, event, exc_info=True)
            raise _invalid("The telemetry archive returned a malformed record.") from exc
    if manifest is not None and record != manifest:
        raise _mismatch()
    return session


def _fastest(wanted, laps):
    """The fastest timed lap of each driver among `wanted`, in first-listed driver order."""
    times = {(d, int(n)): t for d, n, t in zip(laps["Driver"], laps["LapNumber"], laps["LapTime"])
             if d is not None and pd.notna(n) and pd.notna(t)}
    best = {}
    for entry in wanted:
        time = times.get((entry[0], entry[1]))
        if time is not None and (entry[0] not in best or time < best[entry[0]][0]):
            best[entry[0]] = (time, entry)
    return [entry for _, entry in best.values()]


def _tables(files, laps, race, frames, read):
    results = results_table(files["drivers.json"]["drivers"], race)
    number_of = dict(zip(laps["Driver"], laps["DriverNumber"]))
    return results, number_of, {
        "laps": laps, "results": results,
        "car": _driver_frames(frames, number_of),
        "rcm": race_control(files["rcm.json"]) if files["rcm.json"] else _empty_rcm(),
        "weather": weather(files["weather.json"]) if files["weather.json"] else None,
        "circuit": circuit_info(files["corners.json"]) if files["corners.json"] else None,
        "telemetry_laps": {(str(number_of[d]), int(n)) for d, n in read},
    }


def _decode(item, archive, report, files, shas, manifest, workers, preview=None):
    year, event = int(item.season), item.event
    info = files["session_info.json"]
    _identity(info, year, event)
    laps = lap_table(files["session_laptimes.json"])
    drivers = [d for d in laps["Driver"] if d is not None]
    if not all(isinstance(d, str) and DRIVER.fullmatch(d) for d in drivers):
        raise _invalid("The telemetry archive named an unknown driver code.")
    meeting = info["session_info"].get("Meeting", {})
    round_number = item.round or int(meeting.get("Number") or 0)

    def pin(record):
        # A record verified against another catalogue time pins a schedule that may be stale:
        # re-verification reads the current one.
        return (record.get("schedule") if isinstance(record, dict)
                and record_current(item, record) else None)

    pinned = pin(manifest) or pin(archive.trusted_manifest)

    def facts():
        return (archive_facts(info), roster(files["drivers.json"]),
                lap_evidence(year, event, round_number, info, laps, files))

    race, class_sha, by_round = _classification(archive, item, round_number, pinned, facts)
    # What the metadata decides, for the preview and the session alike.
    classified = race is not None and bool(
        results_table(files["drivers.json"]["drivers"], race)["Position"].notna().any())
    basis = None if not classified else "round" if by_round else "name"
    reasons = ([INTERPOLATED] + ([] if classified else [NO_CLASSIFICATION])
               + ([MATCHED_BY_ROUND] if basis == "round" else []))
    source_ref = MIRRORS[0].format(year=year) + quote(f"{_relative(event)}/Qualifying/")
    t0 = pd.Timestamp(info["t0_date"])
    wanted = [(str(d), int(n), s) for d, n, s in
              zip(laps["Driver"], laps["LapNumber"], laps["LapStartTime"])
              if d is not None and pd.notna(n) and pd.notna(s)]
    if manifest is not None:
        listed = {(d, int(n)) for d, n in [*manifest.get("laps", []),
                                           *manifest.get("incomplete", [])]}
        wanted = [w for w in wanted if (w[0], w[1]) in listed]
    report("acquiring", f"Reading telemetry for {len(wanted)} laps.")
    probed = {}

    def fetch(entry):
        report()
        driver, number, _ = entry
        if entry in probed:
            return probed[entry]
        try:
            return archive.read(year, event, f"{driver}/{number}_tel.json")
        except Missing:
            return None

    def one(entry):
        found = fetch(entry)
        if found is None:
            return entry, None, None, None
        tel, sha = found
        samples = tel.get("tel") if isinstance(tel, dict) else None
        if not complete(samples):
            return entry, None, sha, "incomplete"
        return entry, lap_samples(samples, entry[2], t0), sha, None

    frames, read, incomplete = {}, [], []
    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        if preview is not None:
            # Presence probe: one lap per driver. With none in the archive the session has no
            # lap telemetry and is refused after the load, exactly as before (no preview).
            probes = _fastest(wanted, laps)
            probed.update(zip(probes, pool.map(fetch, probes)))
            if any(found is not None for found in probed.values()):
                _, _, early = _tables(files, laps, race, {}, [])
                record = {"year": year, "event": event, "files": dict(shas),
                          "classification": class_sha if classified else None,
                          "version": VERSION, "provisional": True}
                session = Session(year, event, round_number, info, early, source_ref, record,
                                  reasons, classified)
                session.classification_basis = basis
                session.telemetry_pending = True
                preview(session)
                del session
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
    _, _, tables = _tables(files, laps, race, frames, read)
    record = {"year": year, "event": event, "laps": sorted(read), "incomplete": sorted(incomplete),
              "files": shas, "classification": class_sha if classified else None,
              "version": VERSION}
    if not item.round:
        record["round"] = round_number
    if basis == "round":                 # name-route records keep exactly their old fields
        record.update(by_round)
    session = Session(year, event, round_number, info, tables, source_ref, record, reasons,
                      classified)
    session.classification_basis = basis
    return session, record


def _empty_rcm():
    return pd.DataFrame({c: pd.Series(dtype=object) for c in
                         ("Time", "Category", "Message", "Status", "Flag", "Scope", "Sector",
                          "RacingNumber", "Lap")})
