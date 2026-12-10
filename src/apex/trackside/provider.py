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
from apex.validation.catalogue import session_role

from .config import Config
from .jobs import ServiceError
from .models import Catalogue, Provenance, Reason, SessionSummary
from .storage import METHOD, Store, digest

LOG = logging.getLogger(__name__)
NEEDED = {"_extended_timing_data.ff1pkl", "car_data.ff1pkl"}
CANONICAL_CACHE_DATE = 11


def protected(year: int, event: str, location: str) -> bool:
    loc = location.casefold()
    barcelona = ((year <= 2025 and event == "Spanish Grand Prix")
                 or any(name in loc for name in ("barcelona", "montmel", "catalunya")))
    return barcelona or session_role(year, event, location, "Q") != "development"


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
        self.uncovered = set(range(config.start_year, (config.last_year or date.today().year) + 1))
        self._inventory()
        prior = self.store.read("catalogue", "schedule", Catalogue)
        if prior:
            self.summaries.update((s.session_id, s) for s in prior.sessions)
            self.uncovered = set(prior.uncovered_seasons)

    @staticmethod
    def summary(year, event, round_number, location, session_date):
        restricted = protected(year, event, location)
        return SessionSummary(
            session_id=session_id(year, event), season=year, event=event, round=round_number,
            circuit_label=location or event, date=session_date,
            availability="restricted" if restricted else "discoverable",
            modes=[] if restricted else ["official", "free"],
            reasons=[Reason(code="protected_session", message="This session is reserved.")]
            if restricted else [])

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
                details = self.store.read("session-current", key)
                if (details and original.availability != "restricted"
                        and details.get("revision") == self.fingerprint(key)):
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
        if item.availability == "restricted":
            raise ServiceError(403, "protected_session", "This qualifying session is reserved.")
        return item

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
            report("loading", "Reading the cached session and validating its timing feeds.")
            try:
                with _FASTF1_LOCK:
                    return self._load_fastf1(item, source[0], offline=True)
            except (adapter.SessionUnavailableError, OSError):
                LOG.warning("Cached session could not be loaded: %s", key, exc_info=True)

        from .openf1 import OpenF1
        alternative = OpenF1(self.store, self.config, self.fingerprint)
        if self.store.read("alternate-index", key) is not None:
            report("loading", "Reading the cached historical timing and telemetry.")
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
        report("acquiring", "Requesting timing and telemetry through FastF1.")
        try:
            with _FASTF1_LOCK, self._write_lock():
                result = self._load_fastf1(item, self.config.acquisition_cache, offline=False)
            with self.lock:
                self.failed.pop(key, None)
            return result
        except adapter.ReservedAccessError:
            raise ServiceError(403, "protected_session", "This circuit is reserved.") from None
        except (adapter.SessionUnavailableError, OSError):
            LOG.warning("FastF1 acquisition unavailable: %s", key, exc_info=True)

        if item.season >= 2023:
            try:
                report("acquiring", "Checking documented OpenF1 historical coverage.")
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
        session = adapter.open_session(item.season, item.event, cache_dir=cache, offline=offline)
        if not offline and not adapter.has_telemetry(session):
            raise adapter.SessionUnavailableError("Acquisition did not supply car and position data.")
        metadata = adapter.event_info(session)
        if (metadata["year"] != item.season or metadata["event"] != item.event
                or session.name != "Qualifying"):
            raise adapter.SessionUnavailableError("Provider returned a different session.")
        if protected(item.season, item.event, metadata["location"]):
            raise adapter.ReservedAccessError("The circuit is reserved.")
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


# FastF1 has process-global cache state; switch it only while holding this lock.
_FASTF1_LOCK = RLock()
