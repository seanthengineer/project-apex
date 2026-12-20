"""Cache-first orchestration and progressive publication for Trackside."""
import logging
import traceback
from collections import OrderedDict
from contextlib import contextmanager
from threading import RLock
from urllib.parse import quote, urlencode

from filelock import FileLock

from apex.alignment.smoothing import banded_open_fits

from . import models as m
from . import series
from .jobs import ANONYMOUS, Jobs, PartialResult, ServiceError, is_control
from .provider import Provider, _discard
from .residency import Residency
from .science import Prepared
from .storage import Store, comparison_id, policy_key, stable_id

LOG = logging.getLogger(__name__)
ROOT = "/api/trackside/v1"
# The job time limit reached after the timing was published: the comparison keeps what is
# ready, says why, and a later request processes it again (owner decision, 16 Dec 2026).
SPATIAL_TIMEOUT = "spatial_timeout"
SPATIAL_TIMEOUT_MESSAGE = ("The circuit map took longer than the time limit. "
                           "Request the comparison again.")
# Details served while an archive load still reads the lap telemetry (always the last reason).
TELEMETRY_PENDING = m.Reason(code="telemetry_pending",
                             message="Lap telemetry is still being checked.")


RETRYABLE = {
    SPATIAL_TIMEOUT, "processing_incomplete", "car_samples_unavailable",
    "reference_processing_failed", "registration_incomplete", "observations_unavailable",
    "zone_publication_incomplete", "elapsed_unavailable", "distance_unavailable",
    *(f"{axis}_role_{role}_unavailable" for axis in ("elapsed", "distance") for role in "AB"),
}


def unfinished(comp) -> bool:
    """Transient processing failures are retried. Evidence limitations remain final."""
    return any(reason.code in RETRYABLE for reason in comp.reasons)


def _time_limit(error) -> bool:
    return isinstance(error, ServiceError) and error.detail.code == "processing_timeout"


class Service:
    def __init__(self, config):
        self.config = config
        self.store = Store(config.storage)
        self.provider = Provider(config, self.store)
        self.jobs = Jobs(config.workers, config.max_pending, config.timeout)
        self.guard = RLock()
        self.sessions = OrderedDict()
        # Decoded sessions in memory, capped by reserved units (apex.trackside.residency).
        self.residency = Residency(config.decoded_sessions)
        self.session_locks = {}
        self.partial: dict[str, m.Comparison] = {}
        # Provisional details of a load still reading lap telemetry, by session; in memory
        # only and removed when that load ends, whatever its outcome.
        self.previews: dict[str, m.SessionDetails] = {}
        self.preview_source: dict[str, tuple] = {}    # sid: (offering job, catalogue entry)
        self.file_lock = FileLock(config.storage / "service.lock", timeout=0)

    def start(self):
        self.config.storage.mkdir(parents=True, exist_ok=True)
        self.file_lock.acquire()

    def close(self):
        self.jobs.shutdown()
        self.file_lock.release()

    def _session_lock(self, sid):
        with self.guard:
            return self.session_locks.setdefault(sid, RLock())

    @contextmanager
    def _held(self, sid, report):
        """The session's lock, waited for cancellably (`report()` between 0.1 s attempts, and
        once more after acquisition). Reentrant, as before."""
        lock = self._session_lock(sid)
        while not lock.acquire(timeout=0.1):
            report()
        try:
            report()
            yield
        finally:
            lock.release()

    # ------------------------------------------------------- decoded-session ownership
    # A Prepared holds one capacity token from its construction until it is neither resident
    # in self.sessions nor pinned by a running job. Every way of leaving the cache goes
    # through _discard_locked; every pin ends in _unpin. Lock order: guard -> residency.
    def _discard_locked(self, prepared):
        prepared._resident = False
        if prepared._pins == 0:
            prepared._token.release()

    def _unpin(self, prepared):
        if not hasattr(prepared, "_token"):     # not owned by this service (test doubles)
            return
        with self.guard:
            prepared._pins -= 1
            if prepared._pins == 0 and not prepared._resident:
                prepared._token.release()

    def _evict_idle(self, shortfall):
        """Drop up to `shortfall` resident sessions no job is using, least recently used
        first; their units become reclaimable. Called by Residency with no lock held."""
        released = 0
        with self.guard:
            for sid, prepared in list(self.sessions.items()):
                if released >= shortfall:
                    break
                if prepared._pins == 0:
                    del self.sessions[sid]
                    self._discard_locked(prepared)
                    released += 1
        return released

    def _resident(self, sid, revision):
        """The resident Prepared for `sid` at `revision`, pinned before the guard is released,
        or None. A stale resident is discarded here and never returned or kept in a frame."""
        with self.guard:
            existing = self.sessions.get(sid)
            if existing is None:
                return None
            if existing.revision == revision:
                self.sessions.move_to_end(sid)
                existing._pins += 1
                return existing
            del self.sessions[sid]
            self._discard_locked(existing)
            return None

    def refresh(self):
        def run(report):
            with self.jobs.acquisition(report):
                self.provider.refresh(report)
            return f"{ROOT}/catalog"
        return self.jobs.submit("catalogue", "catalogue", None, run)

    def _final_details(self, sid):
        """The stored details of the session's current revision, or None."""
        if self.provider.weather_supplement_pending(sid):
            return None
        revision = self.provider.fingerprint(sid)
        if revision is None:
            return None
        return self.store.read("session-details", policy_key(revision), m.SessionDetails)

    def details(self, sid):
        current = self._final_details(sid)
        if current is not None:
            return current
        with self.guard:
            early, source = self.previews.get(sid), self.preview_source.get(sid)
        if early is not None and self._preview_current(sid, *source):
            return early
        raise ServiceError(409, "session_pending", "Prepare this session to see its laps.",
                           retryable=True)

    def _preview_current(self, sid, owner, entry):
        """Provisional details stand only while the job that offered them is live and the
        catalogue entry they were built from is still the session's."""
        return ((owner is None or self.jobs.live(owner))
                and self.provider.summaries.get(sid) == entry)

    def _staged(self, sid, report, staged):
        """The provider's preview callback for one load of `sid`: provisional details from
        the provisional session, or (None) their withdrawal. `staged(details | None)` tells
        the job. A session with no selectable lap yet is not previewed."""
        owner = self.jobs.current()          # the loading job's thread builds the callback

        def offer(loaded):
            if loaded is None:
                with self.guard:
                    withdrawn = self.previews.pop(sid, None) is not None
                    self.preview_source.pop(sid, None)
                if withdrawn and staged is not None:
                    staged(None)
                return
            try:
                # Only the cancellation check: the job's stage stays the load's own.
                prepared = Prepared(loaded, self.config, lambda *_a, **_k: report(), self.store)
                details = prepared.details
            except Exception as error:  # noqa: BLE001 - the load itself decides the outcome
                if is_control(error):
                    raise
                LOG.warning("Provisional details unavailable: %s", sid, exc_info=True)
                return
            finally:
                prepared = loaded = None
            if not any(lap.selectable for lap in details.laps):
                return
            summary = details.session.model_copy(
                update={"reasons": [*details.session.reasons, TELEMETRY_PENDING]})
            entry = self.provider.summaries.get(sid)
            with self.guard:
                self.previews[sid] = details.model_copy(update={"session": summary})
                self.preview_source[sid] = (owner, entry)
            if staged is not None:
                staged(self.previews[sid])
        return offer

    @contextmanager
    def _using(self, sid, report, staged=None):
        """The prepared session, pinned for exactly the duration of the block."""
        prepared = self._prepare(sid, report, staged)
        try:
            yield prepared
        finally:
            self._unpin(prepared)

    def _prepare(self, sid, report, staged=None):
        """A pinned Prepared for `sid` (the caller owns the pin; jobs use _using, which
        releases it): the resident one, or a new load. A load first reserves
        the decoded-session units its plan needs, waiting (cancellably) for capacity; the
        global acquisition lock is taken inside the provider, around FastF1 and OpenF1 only.
        An online archive load serves provisional details (`details`) until it ends."""
        with self._held(sid, report):
            if (not self.provider.weather_supplement_pending(sid)
                    and not self.provider.recovery_due(sid)):
                found = self._resident(sid, self.provider.fingerprint(sid))
                if found is not None:
                    return found
            try:
                return self._load(sid, report, staged)
            finally:
                with self.guard:                 # the final details, or none, from here
                    self.previews.pop(sid, None)
                    self.preview_source.pop(sid, None)

    def _load(self, sid, report, staged):
        """`_prepare`'s load, with `sid`'s session lock held."""
        plan = self.provider.plan(sid)
        with self.residency.reserve(plan.units, report, self._evict_idle) as reservation:
            loaded = None
            try:
                loaded = self.provider.load(sid, report, plan=plan,
                                            serial=lambda: self.jobs.acquisition(report),
                                            preview=self._staged(sid, report, staged))
                prepared = Prepared(loaded, self.config, report, self.store)
            except BaseException as error:
                loaded = None                # this frame is still running: drop it here
                _discard(error)              # freed before its units are given back
                raise
            del loaded
            prepared._pins = 1
            prepared._resident = False
            try:
                # Until assign() completes the token is still the reservation's, so an
                # interruption anywhere from here is released by one owner or the other.
                reservation.assign(prepared)
                report()
                self.store.write("session-details", policy_key(prepared.revision),
                                 prepared.details)
                self.store.write("session-current", policy_key(sid), {
                    "revision": prepared.revision,
                    "summary": prepared.details.session.model_dump(mode="json")})
                self._insert(sid, prepared)
            except BaseException as error:
                with self.guard:             # an interrupted _insert may have cached it
                    prepared._resident = self.sessions.get(sid) is prepared
                self._unpin(prepared)
                del prepared                 # a retained traceback must not keep it
                traceback.clear_frames(error.__traceback__)
                raise
        return prepared

    def _insert(self, sid, prepared):
        """Make `prepared` the resident session for `sid`; whatever it replaces or pushes out
        is discarded, and no reference to it outlives this call's frame."""
        with self.guard:
            replaced = self.sessions.pop(sid, None)
            if replaced is not None and replaced is not prepared:
                self._discard_locked(replaced)
            self.sessions[sid] = prepared
            prepared._resident = True
            while len(self.sessions) > self.config.session_limit:
                self._discard_locked(self.sessions.popitem(last=False)[1])

    def prepare(self, sid, holder=ANONYMOUS):
        self.provider.get(sid)
        if not self.provider.recovery_due(sid):
            current = self._final_details(sid)   # never provisional details: the load runs
            if current is not None:
                return current
        url = f"{ROOT}/sessions/{quote(sid)}"

        def run(report):
            def staged(details):
                # Provisional details are readable at the session URL while the load runs.
                report("acquiring", "Reading lap telemetry.",
                       result_url=None if details is None else url)
            with self._using(sid, report, staged) as prepared:
                report("publishing", "Publishing session.",
                       revision=prepared.revision)
            return url
        return self.jobs.submit(f"session:{sid}", "session", sid, run,
                                revision=self.provider.fingerprint(sid), holder=holder)

    @staticmethod
    def _id(sid, revision, selection):
        return comparison_id(revision, sid, selection)

    def comparison(self, sid, selection):
        if not self.provider.weather_supplement_pending(sid):
            revision = self.provider.fingerprint(sid)
            if revision is not None:
                key = self._id(sid, revision, selection)
                with self.guard:
                    preview = self.partial.get(key)
                if preview is not None:
                    return preview
                final = self.store.read("comparison-final", key, m.Comparison)
                if final is not None and not self.store.read("damaged", key):
                    if (final.reference_id and self.store.read(
                            "reference", final.reference_id, m.Reference) is None):
                        self.store.write("damaged", key, True)
                    else:
                        return final
        raise ServiceError(409, "comparison_pending", "Request this comparison to prepare it.",
                           retryable=True)

    def request(self, sid, selection, holder=ANONYMOUS):
        self.provider.get(sid)
        try:
            ready = self.comparison(sid, selection)
            if ready is not None and all(value != "pending" for value in ready.availability.values()):
                final = self.store.read("comparison-final", ready.comparison_id, m.Comparison)
                if final and not unfinished(final) and not self.provider.recovery_due(sid):
                    return ready
        except ServiceError as error:
            if error.detail.code != "comparison_pending":
                raise
        key = stable_id("job", [sid, selection.model_dump(mode="json")])
        query = urlencode(selection.model_dump(exclude_none=True, mode="json"))
        url = f"{ROOT}/sessions/{quote(sid)}/comparison?{query}"

        def run(report):
            # Serialise mutations of the shared cleaned session and reference cache.
            with self._held(sid, report), self._using(sid, report) as prepared:
                comp = prepared.comparison(selection)
                final = self.store.read("comparison-final", comp.comparison_id, m.Comparison)
                if (final and not unfinished(final)
                        and not self.store.read("damaged", comp.comparison_id)):
                    return url
                try:
                    if final is not None:
                        # A cancelled retry must never expose the old manifest over new parts.
                        self.store.write("damaged", comp.comparison_id, True)
                    self._process(prepared, comp, report, url)
                finally:
                    with self.guard:
                        self.partial.pop(comp.comparison_id, None)
                if any(reason.code == SPATIAL_TIMEOUT for reason in comp.reasons):
                    return PartialResult(url)
            return url
        job = self.jobs.submit(key, "comparison", sid, run,
                               revision=self.provider.fingerprint(sid), holder=holder)
        # The comparison needs the session: a load in progress stays wanted with it.
        self.jobs.attach(f"session:{sid}", holder)
        return job

    def _preview(self, comp, report, stage, message, url):
        report()
        # Store a deep copy because the worker continues updating the live description.
        with self.guard:
            self.partial[comp.comparison_id] = comp.model_copy(deep=True)
        report(stage, message, comparison_id=comp.comparison_id,
               availability=comp.availability.copy(), result_url=url,
               revision=comp.provenance.input_fingerprint)

    @staticmethod
    def _note(comp, code, message):
        if code not in {reason.code for reason in comp.reasons}:
            comp.reasons.append(m.Reason(code=code, message=message))

    def _merge(self, comp, reasons):
        for reason in reasons:
            self._note(comp, reason.code, reason.message)

    def _attempt(self, comp, part, call, code, message):
        """Run one optional component. Its failure is logged with its traceback and recorded
        as one short reason; it never affects another component. Cancellation and the time
        limit still stop the job."""
        try:
            return True, call()
        except Exception as error:  # noqa: BLE001 - isolation boundary
            if is_control(error):
                raise
            LOG.warning("%s unavailable for %s", part, comp.comparison_id, exc_info=True)
            self._note(comp, code, message)
            return False, None

    def _publish_series(self, comp, frames, axis, season):
        role_values = {}
        for role in ("A", "B"):
            role_values[role] = None
            if role not in frames or (axis == "distance" and comp.alignment[role] == "unavailable"):
                continue
            ok, value = self._attempt(
                comp, f"{axis} series for role {role}",
                lambda role=role: series.payload(frames[role], comp.roles[role].lap_id, axis),
                f"{axis}_role_{role}_unavailable",
                f"{axis.capitalize()} data for role {role} is unavailable.")
            role_values[role] = value if ok else None
        available = any(r is not None and any(r.coverage[k] for k in series.COLUMNS)
                        for r in role_values.values())
        if available:
            channels = series.channel_info(role_values, comp.provenance, season=season)
            data = m.Series(comparison_id=comp.comparison_id, axis=axis, roles=role_values,
                            reference_id=comp.reference_id, channels=channels,
                            provenance=comp.provenance)
            self.store.write("series", f"{comp.comparison_id}:{axis}", data)
            if axis == "elapsed":
                comp.channels = channels
        comp.availability[axis] = "ready" if available else "unavailable"
        if any(c.availability_by_role["A"] == "partial" or
               c.availability_by_role["B"] == "partial" for c in comp.channels
               if c.key == "speed_kmh"):
            self._note(comp, "telemetry_gaps", "Samples are missing between retained points.")

    def _publish(self, comp, axis, frames, season):
        """Publish one series axis. A failure marks only that axis unavailable."""
        ok, _ = self._attempt(comp, f"{axis} series", lambda: self._publish_series(
            comp, frames, axis, season), f"{axis}_unavailable", f"The {axis} view is unavailable.")
        if not ok:
            comp.availability[axis] = "unavailable"

    def _process(self, prepared, comp, report, url):
        if comp.status == "rejected":
            report("publishing", "Publishing comparison.", comparison_id=comp.comparison_id,
                   availability=comp.availability.copy(), result_url=url,
                   revision=comp.provenance.input_fingerprint)
            self.store.write("comparison-final", comp.comparison_id, comp)
            self.store.write("damaged", comp.comparison_id, False)
            return
        self._preview(comp, report, "selecting", "Processing comparison.", url)
        if prepared.historical:
            with self.jobs.acquisition(report):
                frames, basic_reasons = prepared.basic(comp, report)
        else:
            frames, basic_reasons = prepared.basic(comp, report)
        self._merge(comp, basic_reasons)
        self._publish(comp, "elapsed", frames, prepared.season)
        try:
            self._spatial(prepared, comp, frames, report, url)
        except ServiceError as error:
            if not _time_limit(error):
                raise
            # The timing is published; the time limit stops only the spatial stages. Keep what
            # is ready, say why, and let a later request process the comparison again.
            stopped = [key for key, value in comp.availability.items() if value == "pending"]
            for key in stopped:
                comp.availability[key] = "unavailable"
            if stopped:
                LOG.warning("Time limit reached in the spatial stages of %s; publishing %s",
                            comp.comparison_id, comp.availability)
                self._note(comp, SPATIAL_TIMEOUT, SPATIAL_TIMEOUT_MESSAGE)
                comp.status = "limited"
            self._current(comp.session_id, comp.provenance.input_fingerprint)
        if prepared.retry_processing:
            self._note(comp, "processing_incomplete",
                       "Some data could not be processed. Request the comparison again.")
            comp.status = "limited"
            with self.guard:
                if self.sessions.get(comp.session_id) is prepared:
                    del self.sessions[comp.session_id]
                    self._discard_locked(prepared)
        self.store.write("comparison-final", comp.comparison_id, comp)
        self.store.write("damaged", comp.comparison_id, False)

    def _spatial(self, prepared, comp, frames, report, url):
        """Reference, alignment, distance series and corner measurements, then the final
        publication report. Each report call may raise the time limit. Open track fits use
        the banded solver (apex.alignment.smoothing): the same system, solved in O(m)."""
        with banded_open_fits():
            self._spatial_stages(prepared, comp, frames, report, url)

    def _spatial_stages(self, prepared, comp, frames, report, url):
        self._preview(comp, report, "calibrating", "Building circuit reference.", url)
        bundle = keys = reg = None
        ok, spatial = self._attempt(
            comp, "circuit reference", lambda: prepared.prepare_spatial(comp, report),
            "reference_processing_failed", "The circuit reference could not be processed.")
        if ok:
            bundle, keys, reasons = spatial
            self._merge(comp, reasons)
        if bundle is not None:
            ok, _ = self._attempt(
                comp, "circuit reference", lambda: self._store_reference(comp, bundle),
                "reference_processing_failed", "The circuit reference could not be saved.")
            if not ok:
                bundle = None
        if bundle is not None:
            self._preview(comp, report, "registering", "Circuit reference is ready.", url)
            ok, registered = self._attempt(
                comp, "distance alignment",
                lambda: prepared.register_pair(bundle, keys, frames, report),
                "registration_incomplete", "Distance alignment is unavailable.")
            if ok:
                reg = registered
                frames = reg.frames
                comp.alignment.update(reg.alignment)
                self._merge(comp, reg.reasons)
        else:
            comp.availability["reference"] = "unavailable"
        aligned = any(tier != "unavailable" for tier in comp.alignment.values())
        if aligned:
            self._publish(comp, "distance", frames, prepared.season)
        else:
            comp.availability["distance"] = "unavailable"
        if comp.reference_id is not None:
            self._publish(comp, "elapsed", frames, prepared.season)
        self._preview(comp, report, "qualifying", "Calculating corner measurements.", url)
        if aligned and reg is not None:
            ok, zones_written = self._attempt(
                comp, "corner measurements",
                lambda: self._store_observations(prepared, comp, bundle, reg, report),
                "observations_unavailable", "Corner measurements are unavailable.")
            comp.availability["observations"] = "ready" if ok and zones_written else "unavailable"
        if comp.availability["observations"] == "pending":
            comp.availability["observations"] = "unavailable"
        if not comp.reasons and all(v == "ready" for v in comp.availability.values()):
            comp.status = "complete"
        self._current(comp.session_id, comp.provenance.input_fingerprint)
        report("publishing", "Publishing comparison.", comparison_id=comp.comparison_id,
               availability=comp.availability.copy(), result_url=url,
               revision=comp.provenance.input_fingerprint)

    def _store_reference(self, comp, bundle):
        self.store.write("reference", bundle.reference.reference_id, bundle.reference)
        comp.reference_id = bundle.reference.reference_id
        comp.availability["reference"] = "ready"

    def _store_observations(self, prepared, comp, bundle, reg, report):
        written, failed = 0, 0
        for item in prepared.observations(comp, bundle, reg, report):
            report()
            try:
                self.store.write("observations", f"{comp.comparison_id}:{item.zone_id}", item)
            except (OSError, ValueError):
                LOG.warning("Zone %s could not be stored for %s", item.zone_id, comp.comparison_id,
                            exc_info=True)
                failed += 1
            else:
                written += 1
        if failed:
            self._merge(comp, [m.Reason(code="zone_publication_incomplete",
                                         message="Some corner measurements could not be saved.")])
        return written

    def _current(self, sid, prior):
        if self.provider.fingerprint(sid) != prior:
            raise ServiceError(409, "stale_revision", "Input data changed. Refresh the selection.",
                               retryable=True)

    def reference(self, ident):
        reference = self.store.read("reference", ident, m.Reference)
        if reference is None:
            raise ServiceError(404, "reference_not_found", "The circuit reference is unavailable.")
        self._current(reference.session_id, reference.provenance.input_fingerprint)
        return reference

    def _published(self, ident):
        with self.guard:
            preview = self.partial.get(ident)
        if preview is not None:
            return preview
        if self.store.read("damaged", ident):
            raise ServiceError(503, "package_incomplete",
                               "This comparison needs processing again.", retryable=True)
        return self.store.read("comparison-final", ident, m.Comparison)

    def _part(self, ident, part, namespace, key, schema):
        comp = self._published(ident)
        if comp is None:
            raise ServiceError(404, "comparison_not_found", "The comparison is unavailable.")
        self._current(comp.session_id, comp.provenance.input_fingerprint)
        status = comp.availability[part]
        if status == "pending":
            raise ServiceError(409, "component_pending", "This comparison part is still processing.",
                               retryable=True)
        if status == "unavailable":
            raise ServiceError(422, "component_unavailable",
                               "This comparison part did not meet its requirements.")
        data = self.store.read(namespace, key, schema)
        if data is None:
            self.store.write("damaged", ident, True)
            raise ServiceError(503, "package_incomplete",
                               "This comparison part needs to be processed again.", retryable=True)
        return data

    def series(self, ident, axis):
        return self._part(ident, axis, "series", f"{ident}:{axis}", m.Series)

    def observations(self, ident, zone):
        comp = self._published(ident)
        if comp is not None and comp.reference_id:
            reference = self.reference(comp.reference_id)
            if not any(z.zone_id == zone for z in reference.zones):
                raise ServiceError(404, "zone_not_found", "This reference has no such zone.")
        return self._part(ident, "observations", "observations", f"{ident}:{zone}", m.Observations)
