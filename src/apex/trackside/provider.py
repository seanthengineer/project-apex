"""Grand Prix qualifying catalogue and FastF1 input access."""
import logging
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from threading import RLock

import fastf1
import pandas as pd
from filelock import FileLock

from apex.comparison import fastf1_adapter as adapter
from apex.comparison.engine import _markers
from apex.comparison.fia import REGISTRY, load_registry
from apex.corner_analysis.session import session_id

from . import acquire
from .config import Config
from .jobs import ServiceError
from .models import Catalogue, Provenance, Reason, SessionSummary
from .storage import METHOD, Store, digest, policy_key

LOG = logging.getLogger(__name__)
NEEDED = {"_extended_timing_data.ff1pkl", "car_data.ff1pkl"}
CANONICAL_CACHE_DATE = 11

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
        self.registry = load_registry()
        self.source_files: dict[str, tuple[Path, Path]] = {}
        self.summaries = {}
        self.failed = {}
        self._weather_checked: set[str] = set()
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
        for year in range(self.config.start_year, (self.config.last_year or date.today().year) + 1):
            report("acquiring", f"Checking the {year} qualifying schedule.")
            try:
                with _FASTF1_LOCK, self._write_lock():
                    self._configure(self.config.acquisition_cache, False)
                    schedule = fastf1.get_event_schedule(year, include_testing=False)
            except Exception:
                LOG.warning("Unable to refresh the %s schedule", year, exc_info=True)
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
        if not self.config.allow_acquisition:
            return False
        with self.lock:
            if key in self._weather_checked:
                return False
            input_ref = self.source_files.get(key)
        if input_ref is None:
            return False
        root, folder = input_ref
        if root == self.config.acquisition_cache or (folder / "weather_data.ff1pkl").is_file():
            return False
        if self._supplement_weather_file(input_ref) is not None:
            return False
        checked = self.store.read("weather-supplement", policy_key(key))
        return not (isinstance(checked, dict) and checked.get("checked") is True)

    def fingerprint(self, key):
        item = self.get(key)
        with self.lock:
            input_ref = self.source_files.get(key)
        alternate = self.store.read("alternate-index", key)
        if input_ref is None and alternate is None:
            return None
        registered = self.registry.get((item.season, item.event))
        files = [REGISTRY]
        if input_ref:
            files.extend(input_ref[1].glob("*.ff1pkl"))
            supplement = self._supplement_weather_file(input_ref)
            if supplement is not None:
                files.append(supplement)
        if registered:
            files.append(self.config.fia_dir / registered.transcription)
        return self.store.fingerprint(files, digest([key, fastf1.__version__, alternate]))

    def _write_lock(self):
        root = self.config.acquisition_cache.parent
        root.mkdir(parents=True, exist_ok=True)
        return FileLock(root / "fastf1-writer.lock", timeout=30)

    def load(self, key, report):
        item = self.get(key)
        with self.lock:
            source = self.source_files.get(key)
        if source:
            report("loading", "Loading cached session.")
            try:
                with _FASTF1_LOCK:
                    loaded = self._load_fastf1(item, source[0], offline=True)
                    return self._ensure_weather(loaded, source[0], report)
            except (adapter.SessionUnavailableError, OSError):
                LOG.warning("Cached session could not be loaded: %s", key, exc_info=True)

        from .openf1 import OpenF1
        alternative = OpenF1(self.store, self.config, self.fingerprint)
        if self.store.read("alternate-index", key) is not None:
            report("loading", "Loading cached historical session.")
            try:
                return alternative.load(item, report, offline=True)
            except ServiceError as error:
                if error.detail.code != "historical_timing_missing":
                    raise
                LOG.warning("Cached historical timing needs refresh: %s", key)

        if not self.config.allow_acquisition:
            raise ServiceError(503, "missing_offline_session",
                               "This session needs acquisition. The provider is disabled.",
                               retryable=True)
        report("acquiring", "Downloading telemetry.")
        try:
            with _FASTF1_LOCK, self._write_lock():
                result = self._load_fastf1(item, self.config.acquisition_cache, offline=False)
            with self.lock:
                self.failed.pop(key, None)
            return result
        except (adapter.SessionUnavailableError, OSError):
            LOG.warning("FastF1 acquisition unavailable: %s", key, exc_info=True)

        if item.season >= 2023:
            try:
                report("acquiring", "Checking historical coverage.")
                result = alternative.load(item, report, offline=False)
                with self.lock:
                    self.failed.pop(key, None)
                return result
            except ServiceError as exc:
                LOG.warning("OpenF1 historical acquisition unavailable: %s (%s)",
                            key, exc.detail.code)

        with self.lock:
            self.failed[key] = Reason(code="provider_unavailable",
                                      message="The timing provider did not supply this session.")
        raise ServiceError(503, "provider_unavailable",
                           "Historical timing is temporarily unavailable. Check FastF1 access.",
                           retryable=True)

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
        revision = self.fingerprint(item.session_id)
        if revision is None:
            raise adapter.SessionUnavailableError("Required timing cache was not written.")
        return Loaded(session, summary, revision, markers, note)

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
        elif self.config.allow_acquisition:
            sid = loaded.summary.session_id
            with self.lock:
                self._weather_checked.add(sid)
            report("acquiring", "Downloading weather.")
            with self._write_lock():
                ok = acquire.supplement_weather(session, cache_dir=self.config.acquisition_cache,
                                                offline=False)
            if not ok and not supplement.is_file():
                self.store.write("weather-supplement", policy_key(sid), {"checked": True})
        else:
            return loaded
        revision = self.fingerprint(loaded.summary.session_id)
        if revision is None or revision == loaded.revision:
            return loaded
        return Loaded(session, loaded.summary, revision, loaded.markers, loaded.marker_note,
                      loaded.source)


# FastF1 has process-global cache state; switch it only while holding this lock.
_FASTF1_LOCK = RLock()
