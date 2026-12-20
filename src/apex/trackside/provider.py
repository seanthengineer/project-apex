"""Grand Prix qualifying catalogue and FastF1 input access."""
import gc
import logging
import traceback
from contextlib import contextmanager, nullcontext
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from threading import RLock
from time import time

import fastf1
import pandas as pd
from filelock import FileLock

from apex.comparison import fastf1_adapter as adapter
from apex.comparison.engine import _markers
from apex.comparison.fia import REGISTRY, load_registry
from apex.corner_analysis.session import session_id

from . import acquire
from .config import Config
from .gate import FairGate
from .jobs import ServiceError, is_control
from .models import Catalogue, Provenance, Reason, SessionSummary
from .storage import METHOD, Store, digest, policy_key

LOG = logging.getLogger(__name__)
NEEDED = {"_extended_timing_data.ff1pkl", "car_data.ff1pkl"}
CANONICAL_CACHE_DATE = 11
RETRY_SECONDS = 900


@dataclass(frozen=True)
class LoadPlan:
    recovery: bool
    units: int


class _CatalogueChanged(Exception):
    """A refresh changed this session's catalogue entry while an unlocked archive load ran.
    Deliberately outside every exception family the load's fallbacks catch."""


def _discard(error):
    """Release what a failed attempt decoded before the next attempt decodes anything: the
    finished frames of the traceback, and of every exception chained to it (`raise ... from`,
    or raised while handling another), hold its locals, for example a session that failed a
    later check. Archive sessions are cyclic, so they also need a collection."""
    pending, seen = [error], set()
    while pending:
        current = pending.pop()
        if current is None or id(current) in seen:
            continue
        seen.add(id(current))
        traceback.clear_frames(current.__traceback__)
        pending += [current.__cause__, current.__context__]
    gc.collect()


@dataclass
class Loaded:
    session: object
    summary: SessionSummary
    revision: str
    markers: dict
    marker_note: str | None
    source: str = "FastF1 (Formula 1 timing archive)"


class Provider:
    def __init__(self, config: Config, store: Store):
        self.config = config
        self.store = store
        self.lock = RLock()
        # Every archive transfer of every session shares these permits, granted in order.
        self.gate = FairGate(config.tracinginsights_workers)
        self.registry = load_registry()
        self.source_files: dict[str, tuple[Path, Path]] = {}
        self.summaries = {}
        self.failed = {}
        # The provider that last loaded each session: its revision is the one in use.
        self.active: dict[str, str] = {}
        self.uncovered = set(range(config.start_year, (config.last_year or date.today().year) + 1))
        self._inventory()
        prior = self.store.read("catalogue", "schedule", Catalogue)
        if prior:
            self.summaries.update((s.session_id, self._rederive(s)) for s in prior.sessions)
            self.uncovered = set(prior.uncovered_seasons)

    @staticmethod
    def summary(year, event, round_number, location, session_date):
        return SessionSummary(
            session_id=session_id(year, event), season=year, event=event, round=round_number,
            circuit_label=location or event, date=session_date,
            availability="discoverable", modes=["official", "free"])

    @staticmethod
    def _rederive(record: SessionSummary) -> SessionSummary:
        """Catalogue records written under the old reserved-session rule say "restricted".
        Every session is accessible now, so such a record is discoverable again."""
        if record.availability != "restricted":
            return record
        return record.model_copy(update={
            "availability": "discoverable", "modes": ["official", "free"], "reasons": []})

    def _inventory(self):
        # First match wins. Primary telemetry stays the default for existing sessions.
        for root in (self.config.input_cache, self.config.acquisition_cache):
            for folder in root.glob("*/*/*_Qualifying"):
                if not folder.parts[-3].isdigit():
                    continue
                if not all((folder / name).is_file() for name in NEEDED):
                    continue
                year = int(folder.parts[-3])
                if year < self.config.start_year:
                    continue
                event = folder.parent.name[CANONICAL_CACHE_DATE:].replace("_", " ")
                record = self.summary(year, event, 0, "", folder.name[:10])
                self.source_files.setdefault(record.session_id, (root, folder))
                self.summaries.setdefault(record.session_id, record)

    def catalogue(self):
        with self.lock:
            sessions = []
            for key, original in self.summaries.items():
                details = None if self.weather_supplement_pending(key) else self.store.read(
                    "session-current", policy_key(key))
                if details and details.get("revision") == self.fingerprint(key):
                    record = SessionSummary.model_validate(details["summary"])
                elif key in self.failed:
                    record = original.model_copy(update={
                        "availability": "temporarily_inaccessible",
                        "reasons": [self.failed[key]]})
                else:
                    record = original
                sessions.append(record)
            sessions.sort(key=lambda row: (row.season, row.round, row.date or "", row.event))
            return Catalogue(
                sessions=sessions, seasons=sorted({s.season for s in sessions}),
                uncovered_seasons=sorted(self.uncovered),
                provenance=Provenance(data_kind="provider", source="FastF1 event schedules",
                                      source_version=fastf1.__version__, method_version=METHOD,
                                      input_fingerprint=digest([
                                          s.model_dump(mode="json") for s in sessions])))

    @staticmethod
    def _configure(cache, offline):
        cache.mkdir(parents=True, exist_ok=True)
        fastf1.Cache.configure(cache_dir=str(cache))
        fastf1.Cache.offline_mode(offline)

    def refresh(self, report):
        if not self.config.allow_acquisition:
            raise ServiceError(403, "acquisition_disabled", "Schedule discovery is disabled.")
        # FastF1's default falls back to the live-timing schedule, which can ask for an F1 TV
        # sign-in; hosted mode names the two backends that never do (FastF1's own schedule,
        # then Ergast) and has no further fallback.
        backends = (None,) if self.config.fastf1_online else ("fastf1", "ergast")
        for year in range(self.config.start_year, (self.config.last_year or date.today().year) + 1):
            report("acquiring", f"Checking the {year} qualifying schedule.")
            schedule = None
            for backend in backends:
                try:
                    with _FASTF1_LOCK, self._write_lock():
                        self._configure(self.config.acquisition_cache, False)
                        schedule = (fastf1.get_event_schedule(year, include_testing=False)
                                    if backend is None else fastf1.get_event_schedule(
                                        year, include_testing=False, backend=backend))
                    break
                except Exception as error:  # noqa: BLE001 - the next backend, or the next year
                    if is_control(error):
                        raise
                    LOG.warning("Unable to refresh the %s schedule (%s)", year,
                                backend or "default", exc_info=True)
            if schedule is None:
                continue
            records = {}
            for _, event in schedule.iterrows():
                number = int(event["RoundNumber"])
                if not number:
                    continue
                try:
                    q = event.get_session_date("Q", utc=True)
                except ValueError:
                    continue
                q = pd.to_datetime(q, utc=True)
                if q is None or pd.isna(q) or q > pd.Timestamp.now(tz="UTC"):
                    continue
                item = self.summary(year, str(event["EventName"]), number,
                                    str(event["Location"]), q.isoformat())
                records[item.session_id] = item
            if records:
                with self.lock:
                    self.summaries.update(records)
                    self.uncovered.discard(year)
                baseline = self.catalogue().model_copy(update={
                    "sessions": list(self.summaries.values())})
                self.store.write("catalogue", "schedule", baseline)

    def get(self, key):
        with self.lock:
            item = self.summaries.get(key)
        if item is None:
            raise ServiceError(404, "session_not_found", "Qualifying session not found.")
        return item

    def _supplement_weather_file(self, input_ref: tuple[Path, Path] | None) -> Path | None:
        if input_ref is None:
            return None
        root, folder = input_ref
        if root == self.config.acquisition_cache or (folder / "weather_data.ff1pkl").is_file():
            return None
        try:
            rel = folder.relative_to(root)
        except ValueError:
            return None
        candidate = self.config.acquisition_cache / rel / "weather_data.ff1pkl"
        return candidate if candidate.is_file() else None

    def weather_supplement_pending(self, key: str) -> bool:
        """True when an input-cache session lacks weather_data.ff1pkl and online supplementation has not yet run."""
        if not (self.config.allow_acquisition and self.config.fastf1_online):
            return False
        with self.lock:
            input_ref = self.source_files.get(key)
        if input_ref is None:
            return False
        root, folder = input_ref
        if root == self.config.acquisition_cache or (folder / "weather_data.ff1pkl").is_file():
            return False
        if self._supplement_weather_file(input_ref) is not None:
            return False
        checked = self.store.read("weather-supplement", policy_key(key))
        return not (isinstance(checked, dict) and checked.get("retry_at", 0) > time())

    def recovery_due(self, key):
        """Retry higher-priority sources on a later POST, keeping GETs usable meanwhile."""
        if not self.config.allow_acquisition:
            return False
        record = self.store.read("session-provider", key)
        if not isinstance(record, dict) or record.get("retry_at", 0) > time():
            return False
        if record.get("provider") == "openf1":
            return self.config.tracinginsights or self.config.fastf1_online
        if record.get("provider") == "tracinginsights":
            index = self.store.read("tracinginsights-index", key)
            return self.config.fastf1_online or (self.config.tracinginsights
                                                 and not (index or {}).get("classification"))
        return False

    def fingerprint(self, key, provider=None):
        """Revision of the session's inputs from `provider`. By default it is the provider that
        last loaded the session (remembered across restarts) while its inputs remain, else the
        first that `load` would try: cached FastF1, a current archive record, OpenF1.

        Each provider has its own revision, so results from one are never served as another's:
        FastF1 keeps the formula it always had; OpenF1 keeps it too unless FastF1 inputs are
        also present, when it is marked as OpenF1's; TracingInsights covers only its archive
        record, and a record from an older reader version supplies no revision."""
        item = self.get(key)
        with self.lock:
            input_ref = self.source_files.get(key)
            remembered = None if provider else self.active.get(key)
        if provider is None and remembered is None:
            record = self.store.read("session-provider", key)
            remembered = record.get("provider") if isinstance(record, dict) else None
        alternate = self.store.read("alternate-index", key)
        archive = self.store.read("tracinginsights-index", key)
        if archive is not None and not _current_archive(archive):
            archive = None
        registered = self.registry.get((item.season, item.event))
        fia = [self.config.fia_dir / registered.transcription] if registered else []

        def revision(name):
            if name == "tracinginsights":
                from .tracinginsights import indexed_files, record_current

                if archive and "files" in archive and not self.store.matches_archive(
                        indexed_files(self.config.tracinginsights_cache, item, archive)):
                    return None
                if archive and not record_current(item, archive):
                    return None
                return None if archive is None else self.store.fingerprint(
                    [REGISTRY, *fia], digest([key, fastf1.__version__, "tracinginsights",
                                              archive]))
            if name == "openf1":
                if not isinstance(alternate, dict):
                    return None
                if "location" in alternate:
                    timing = self.store.read("alternate-timing", str(alternate.get("session_key")))
                    if not isinstance(timing, dict) or digest(timing) != alternate.get("snapshot_sha256"):
                        return None
                if input_ref:            # FastF1 inputs too: never FastF1's revision
                    return self.store.fingerprint([REGISTRY, *fia], digest(
                        [key, fastf1.__version__, alternate, "openf1"]))
                return self.store.fingerprint([REGISTRY, *fia],
                                              digest([key, fastf1.__version__, alternate]))
            if not input_ref:
                return None
            files = [REGISTRY, *input_ref[1].glob("*.ff1pkl")]
            supplement = self._supplement_weather_file(input_ref)
            if supplement is not None:
                files.append(supplement)
            return self.store.fingerprint(files + fia,
                                          digest([key, fastf1.__version__, alternate]))

        if provider is not None:
            return revision(provider)
        if remembered is not None and (found := revision(remembered)) is not None:
            return found
        return revision("fastf1" if input_ref else "tracinginsights" if archive is not None
                        else "openf1")

    def _remember(self, key, name, *, attempted=True):
        """Record the provider that loaded `key`; its revision is the one in use."""
        with self.lock:
            self.active[key] = name
            self.failed.pop(key, None)
        prior = self.store.read("session-provider", key)
        if attempted or not isinstance(prior, dict) or prior.get("provider") != name:
            self.store.write("session-provider", key, {"provider": name,
                                                        "retry_at": time() + RETRY_SECONDS})

    def _write_lock(self):
        root = self.config.acquisition_cache.parent
        root.mkdir(parents=True, exist_ok=True)
        return FileLock(root / "fastf1-writer.lock", timeout=30)

    def plan(self, key) -> "LoadPlan":
        """The one recovery decision a load uses, and the decoded-session units it needs: two
        when recovery keeps the cached archive session while it tries online sources (the only
        decode deliberately kept across another), else one. Computed once, before admission,
        so a retry time expiring while the load waits cannot change it."""
        recovery = self.recovery_due(key)
        keeps = recovery and self.store.read("tracinginsights-index", key) is not None
        return LoadPlan(recovery=recovery, units=2 if keeps else 1)

    def load(self, key, report, *, plan=None, serial=None, preview=None):
        """Load `key` from the first source that supplies it (provider order unchanged).

        `preview(loaded)`: an online archive attempt offers a provisional `Loaded` (its
        session `telemetry_pending`, under a revision of its own) once the metadata is read,
        and `preview(None)` withdraws it if that attempt does not return the session. Every
        other source, and a cached archive session, loads exactly as without it.

        `serial()` (the service's global acquisition lock) is held around every FastF1 and
        OpenF1 attempt, as before. Archive attempts run without it, so archive sessions load
        concurrently. If a catalogue refresh changes this session's entry while an unlocked
        archive load runs, or while the load waits for `serial()`, the whole load runs again
        under `serial()`, which is exactly the serialised behaviour (refresh cannot interleave).
        A refresh after the load returns and before the session is published could already
        land between the two before this change (publication was never under the lock)."""
        plan = plan or self.plan(key)
        serial = serial or nullcontext
        try:
            return self._load_once(key, report, plan, serial, preview)
        except _CatalogueChanged as error:
            LOG.info("Catalogue changed during the load; loading %s again", key)
            _discard(error)                       # the first decode, before the rerun's
        with serial():
            return self._load_once(key, report, plan, nullcontext, preview)

    @contextmanager
    def _serial(self, serial, item):
        """`serial()`, refusing an `item` a refresh replaced while this load waited for it;
        the load then reruns entirely under the lock, with the current entry."""
        with serial():
            with self.lock:
                current = self.summaries.get(item.session_id)
            if current != item:
                raise _CatalogueChanged(item.session_id)
            yield

    def _load_once(self, key, report, plan, serial, preview=None):
        item = self.get(key)
        with self.lock:
            source = self.source_files.get(key)
        if source:
            report("loading", "Loading cached session.")
            try:
                with self._serial(serial, item):
                    return self._cached_fastf1(item, source[0], report)
            except (adapter.SessionUnavailableError, OSError) as error:
                LOG.warning("Cached session could not be loaded: %s", key, exc_info=True)
                _discard(error)

        from .openf1 import OpenF1
        retry = plan.recovery
        alternative = OpenF1(self.store, self.config, self._openf1_revision)
        cached = None
        if self.store.read("tracinginsights-index", key) is not None:
            report("loading", "Loading cached session.")
            try:
                cached = self._load_tracinginsights(item, report, offline=True)
            except (ServiceError, OSError, ValueError, KeyError) as error:
                if is_control(error):
                    raise
                LOG.warning("Cached archive session needs refresh: %s (%s)", key, error)
                _discard(error)
            else:
                if not retry:
                    return cached

        previous = self.store.read("session-provider", key)
        if (not retry and isinstance(previous, dict) and previous.get("provider") == "openf1"
                and self.store.read("alternate-index", key) is not None):
            try:
                reader = OpenF1(self.store, self.config,
                                lambda sid: self._openf1_revision(sid, attempted=False))
                with self._serial(serial, item):
                    return reader.load(item, report, offline=True)
            except ServiceError as error:
                if is_control(error):
                    raise
                LOG.warning("Cached historical timing needs refresh: %s", key)
                _discard(error)

        if not self.config.allow_acquisition:
            if self.store.read("alternate-index", key) is not None:
                with self._serial(serial, item):
                    return alternative.load(item, report, offline=True)
            raise ServiceError(503, "missing_offline_session",
                               "This session needs acquisition. The provider is disabled.",
                               retryable=True)
        if self.config.fastf1_online:
            report("acquiring", "Downloading telemetry.")
            try:
                with self._serial(serial, item), _FASTF1_LOCK, self._write_lock():
                    result = self._load_fastf1(item, self.config.acquisition_cache, offline=False)
                with self.lock:
                    self.failed.pop(key, None)
                return result
            except (adapter.SessionUnavailableError, OSError) as error:
                LOG.warning("FastF1 acquisition unavailable: %s", key, exc_info=True)
                _discard(error)

        if cached and (not self.config.tracinginsights or cached.session.manifest["classification"]):
            self._remember(key, "tracinginsights")
            return cached
        if self.config.tracinginsights:
            try:
                staged = {"preview": preview} if preview is not None else {}
                result = self._load_tracinginsights(item, report, offline=False, **staged)
                with self.lock:
                    self.failed.pop(key, None)
                return result
            except (ServiceError, OSError, ValueError, KeyError) as error:
                if is_control(error):
                    raise
                LOG.warning("TracingInsights acquisition unavailable: %s (%s)", key, error)
                _discard(error)
                if cached and self.fingerprint(key, "tracinginsights") == cached.revision:
                    self._remember(key, "tracinginsights")
                    return cached

        if item.season >= 2023:
            try:
                report("acquiring", "Checking historical coverage.")
                with self._serial(serial, item):
                    result = alternative.load(item, report, offline=False)
                with self.lock:
                    self.failed.pop(key, None)
                return result
            except (ServiceError, OSError, ValueError, KeyError, TypeError, ArithmeticError) as exc:
                if is_control(exc):
                    raise
                LOG.warning("OpenF1 historical acquisition unavailable: %s (%s)",
                            key, type(exc).__name__)
                _discard(exc)

        with self.lock:
            self.failed[key] = Reason(code="provider_unavailable",
                                      message="The timing provider did not supply this session.")
        raise ServiceError(503, "provider_unavailable",
                           "Historical timing is temporarily unavailable. Check FastF1 access.",
                           retryable=True)

    def _cached_fastf1(self, item, cache, report):
        """The cached FastF1 attempt in its own frame, so a failure after the session was
        opened (for example in weather supplementation) leaves nothing bound in `load`."""
        with _FASTF1_LOCK:
            loaded = self._load_fastf1(item, cache, offline=True)
            return self._ensure_weather(loaded, cache, report)

    def _load_fastf1(self, item, cache, *, offline):
        session = acquire.open_session(item.season, item.event, cache_dir=cache, offline=offline)
        metadata = adapter.event_info(session)
        acquire.check_identity(session, metadata, item.season, item.event, offline=offline)
        circuit = adapter.circuit_identity(session)
        markers, note = _markers(session, circuit)
        summary = item.model_copy(update={
            "round": metadata["round"], "circuit_label": metadata["location"],
            "circuit_id": str(circuit["circuit_key"]) if circuit.get("circuit_key") else None,
            "availability": "ready"})
        updated = cache / session.api_path.removeprefix("/static/").strip("/")
        if (updated / "_extended_timing_data.ff1pkl").is_file():
            with self.lock:
                self.source_files[item.session_id] = (cache, updated)
        revision = self.fingerprint(item.session_id, "fastf1")
        if revision is None:
            raise adapter.SessionUnavailableError("Required timing cache was not written.")
        self._remember(item.session_id, "fastf1")
        return Loaded(session, summary, revision, markers, note)

    def _openf1_revision(self, key, *, attempted=True):
        revision = self.fingerprint(key, "openf1")
        if revision is not None:
            self._remember(key, "openf1", attempted=attempted)
        return revision

    def _load_tracinginsights(self, item, report, *, offline, preview=None):
        """A descriptive-only session from the TracingInsights archive (merged telemetry).
        `preview` (online only): see `load`."""
        from . import tracinginsights as ti

        manifest = self.store.read("tracinginsights-index", item.session_id)
        if offline and not _current_archive(manifest):
            raise ti._mismatch()
        trusted = manifest if _current_archive(manifest) else {}
        archive = ti.Archive(self.config.tracinginsights_cache, online=not offline,
                             trusted_manifest=None if offline else trusted,
                             gate=self.gate, report=report)
        offered = []

        def staged(session):
            with self.lock:
                current = self.summaries.get(item.session_id)
            if current != item:                   # replaced already: this attempt reruns
                return
            markers, note, summary = self._archive_identity(item, session)
            # Its own revision: the final session's needs the record this load writes.
            revision = digest(["preview", item.session_id, session.manifest])
            offered.append(True)
            preview(Loaded(session, summary, revision, markers, note, ti.SOURCE))

        early = staged if preview is not None else None   # only online calls pass one
        try:
            session = ti.load(item, archive, report, manifest=manifest if offline else None,
                              workers=self.config.tracinginsights_workers, preview=early)
            with self.lock:
                current = self.summaries.get(item.session_id)
            if current != item:                   # refreshed or removed during the load
                del session                       # nothing of this decode rides the error
                raise _CatalogueChanged(item.session_id)
            if not session.manifest["laps"]:
                raise ServiceError(503, "tracinginsights_session_missing",
                                   "The telemetry archive has no lap telemetry for this session.")
            markers, note, summary = self._archive_identity(item, session)
            if not offline:
                self.store.write("tracinginsights-index", item.session_id, session.manifest)
            revision = self.fingerprint(item.session_id, "tracinginsights")
            if revision is None:
                raise ServiceError(503, "tracinginsights_session_missing",
                                   "The telemetry archive record was not written.")
        except BaseException:
            if offered:
                preview(None)
            raise
        self._remember(item.session_id, "tracinginsights", attempted=not offline)
        return Loaded(session, summary, revision, markers, note, ti.SOURCE)

    @staticmethod
    def _archive_identity(item, session):
        """(markers, marker note, summary) of an archive session, provisional or final."""
        circuit = adapter.circuit_identity(session)
        markers, note = _markers(session, circuit)
        layout = getattr(session._circuit, "layout", None) or (None, None)
        if note is None:
            markers = dict(markers, source="TracingInsights circuit markers (MultiViewer layout "
                                           f"{layout[0] or 'unknown'})")
        summary = item.model_copy(update={
            "round": session.round or item.round,
            "circuit_label": str(session.event["Location"]) or item.circuit_label,
            "circuit_id": str(circuit["circuit_key"]) if circuit.get("circuit_key") else None,
            "availability": "ready"})
        return markers, note, summary

    def _ensure_weather(self, loaded: Loaded, cache: Path, report) -> Loaded:
        session = loaded.session
        api_path = getattr(session, "api_path", None)
        if acquire.has_weather(session) or not api_path or cache == self.config.acquisition_cache:
            return loaded
        rel = api_path.removeprefix("/static/").strip("/")
        supplement = self.config.acquisition_cache / rel / "weather_data.ff1pkl"
        if supplement.is_file():
            acquire.supplement_weather(session, cache_dir=self.config.acquisition_cache,
                                       offline=True)
        elif self.config.allow_acquisition and self.config.fastf1_online:
            sid = loaded.summary.session_id
            report("acquiring", "Downloading weather.")
            with self._write_lock():
                ok = acquire.supplement_weather(session, cache_dir=self.config.acquisition_cache,
                                                offline=False)
            if not ok and not supplement.is_file():
                self.store.write("weather-supplement", policy_key(sid),
                                 {"retry_at": time() + RETRY_SECONDS})
        else:
            return loaded
        revision = self.fingerprint(loaded.summary.session_id)
        if revision is None or revision == loaded.revision:
            return loaded
        return Loaded(session, loaded.summary, revision, loaded.markers, loaded.marker_note,
                      loaded.source)


def _current_archive(record) -> bool:
    from .tracinginsights import VERSION
    return isinstance(record, dict) and record.get("version") == VERSION


# FastF1 has process-global cache state; switch it only while holding this lock.
_FASTF1_LOCK = RLock()
