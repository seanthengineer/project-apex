"""Cache-first orchestration and progressive publication for Trackside."""
import logging
from collections import OrderedDict
from threading import RLock
from urllib.parse import quote, urlencode

from filelock import FileLock
from numpy.linalg import LinAlgError

from . import models as m
from . import series
from .jobs import Jobs, ServiceError
from .provider import Provider
from .science import Prepared
from .storage import Store, stable_id

LOG = logging.getLogger(__name__)
ROOT = "/api/trackside/v1"


class Service:
    def __init__(self, config):
        self.config = config
        self.store = Store(config.storage)
        self.provider = Provider(config, self.store)
        self.jobs = Jobs(config.workers, config.max_pending, config.timeout)
        self.guard = RLock()
        self.sessions = OrderedDict()
        self.session_locks = {}
        self.partial: dict[str, m.Comparison] = {}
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

    def refresh(self):
        def run(report):
            self.provider.refresh(report)
            return f"{ROOT}/catalog"
        return self.jobs.submit("catalogue", "catalogue", None, run)

    def details(self, sid):
        revision = self.provider.fingerprint(sid)
        if revision is not None:
            current = self.store.read("session-details", revision, m.SessionDetails)
            if current is not None:
                return current
        raise ServiceError(409, "session_pending", "Prepare this session to see verified laps.",
                           retryable=True)

    def _prepare(self, sid, report):
        with self._session_lock(sid):
            report()
            revision = self.provider.fingerprint(sid)
            with self.guard:
                existing = self.sessions.get(sid)
                if existing is not None and existing.revision == revision:
                    self.sessions.move_to_end(sid)
                    return existing
            loaded = self.provider.load(sid, report)
            prepared = Prepared(loaded, self.config, report, self.store)
            report()
            self.store.write("session-details", prepared.revision, prepared.details)
            self.store.write("session-current", sid, {
                "revision": prepared.revision,
                "summary": prepared.details.session.model_dump(mode="json")})
            with self.guard:
                self.sessions[sid] = prepared
                self.sessions.move_to_end(sid)
                while len(self.sessions) > self.config.session_limit:
                    self.sessions.popitem(last=False)
            return prepared

    def prepare(self, sid):
        self.provider.get(sid)
        try:
            return self.details(sid)
        except ServiceError as error:
            if error.detail.code != "session_pending":
                raise

        def run(report):
            prepared = self._prepare(sid, report)
            report("publishing", "Publishing verified session details.",
                   revision=prepared.revision)
            return f"{ROOT}/sessions/{quote(sid)}"
        return self.jobs.submit(f"session:{sid}", "session", sid, run,
                                revision=self.provider.fingerprint(sid))

    @staticmethod
    def _id(sid, revision, selection):
        return stable_id("cmp", [revision, sid, selection.model_dump(mode="json")])

    def comparison(self, sid, selection):
        revision = self.provider.fingerprint(sid)
        if revision is not None:
            key = self._id(sid, revision, selection)
            final = self.store.read("comparison-final", key, m.Comparison)
            if final is not None and not self.store.read("damaged", key):
                return final
            with self.guard:
                preview = self.partial.get(key)
            if preview is not None:
                return preview
        raise ServiceError(409, "comparison_pending", "Request this comparison to prepare it.",
                           retryable=True)

    def request(self, sid, selection):
        self.provider.get(sid)
        try:
            ready = self.comparison(sid, selection)
            if ready is not None and all(value != "pending" for value in ready.availability.values()):
                if self.store.read("comparison-final", ready.comparison_id, m.Comparison):
                    return ready
        except ServiceError as error:
            if error.detail.code != "comparison_pending":
                raise
        key = stable_id("job", [sid, selection.model_dump(mode="json")])
        query = urlencode(selection.model_dump(exclude_none=True, mode="json"))
        url = f"{ROOT}/sessions/{quote(sid)}/comparison?{query}"

        def run(report):
            # Serialise mutations of the shared cleaned session and reference cache.
            with self._session_lock(sid):
                report()
                prepared = self._prepare(sid, report)
                comp = prepared.comparison(selection)
                final = self.store.read("comparison-final", comp.comparison_id, m.Comparison)
                if final and not self.store.read("damaged", comp.comparison_id):
                    return url
                try:
                    self._process(prepared, comp, report, url)
                finally:
                    with self.guard:
                        self.partial.pop(comp.comparison_id, None)
            return url
        return self.jobs.submit(key, "comparison", sid, run,
                                revision=self.provider.fingerprint(sid))

    def _preview(self, comp, report, stage, message, url):
        report()
        # Store a deep copy because the worker continues updating the live description.
        with self.guard:
            self.partial[comp.comparison_id] = comp.model_copy(deep=True)
        report(stage, message, comparison_id=comp.comparison_id,
               availability=comp.availability.copy(), result_url=url,
               revision=comp.provenance.input_fingerprint)

    def _publish_series(self, comp, frames, axis, season):
        role_values = {role: series.payload(frames[role], comp.roles[role].lap_id, axis)
                       if role in frames else None for role in ("A", "B")}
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
            reason = m.Reason(code="telemetry_gaps", message="Samples are missing between retained points.")
            if reason not in comp.reasons:
                comp.reasons.append(reason)

    def _process(self, prepared, comp, report, url):
        if comp.status == "rejected":
            report("publishing", "Publishing the qualifying evidence and rejection reasons.",
                   comparison_id=comp.comparison_id, availability=comp.availability.copy(),
                   result_url=url, revision=comp.provenance.input_fingerprint)
            self.store.write("comparison-final", comp.comparison_id, comp)
            self.store.write("damaged", comp.comparison_id, False)
            return
        self._preview(comp, report, "selecting", "Verified lap timing is available.", url)
        frames, basic_reasons = prepared.basic(comp, report)
        comp.reasons += basic_reasons
        self._publish_series(comp, frames, "elapsed", prepared.season)
        self._preview(comp, report, "calibrating", "Checking spatial reference availability.", url)

        bundle = pair = keys = None
        try:
            bundle, keys, reasons = prepared.prepare_spatial(comp, report)
            comp.reasons += [r for r in reasons if r.code not in {n.code for n in comp.reasons}]
            if bundle is not None:
                comp.reference_id = bundle.reference.reference_id
                self.store.write("reference", comp.reference_id, bundle.reference)
                comp.availability["reference"] = "ready"
                self._preview(comp, report, "registering", "The qualified circuit is available.", url)
                pair, frames, reasons = prepared.register_pair(bundle, keys, frames, report)
                comp.reasons += reasons
        except (ValueError, KeyError, ArithmeticError, LinAlgError):
            LOG.warning("Spatial processing unavailable for %s", comp.comparison_id, exc_info=True)
            comp.reasons.append(m.Reason(code="registration_incomplete",
                                         message="Spatial registration did not pass its checks."))
        if bundle is None:
            comp.availability["reference"] = "unavailable"
        if pair is None:
            comp.availability["distance"] = "unavailable"
        else:
            self._publish_series(comp, frames, "distance", prepared.season)
        if comp.reference_id is not None:
            self._publish_series(comp, frames, "elapsed", prepared.season)
        self._preview(comp, report, "qualifying", "Checking corner measurement eligibility.", url)
        if pair is not None:
            try:
                for item in prepared.observations(comp, bundle, pair, keys, report):
                    report()
                    self.store.write("observations", f"{comp.comparison_id}:{item.zone_id}", item)
                comp.availability["observations"] = "ready"
            except (ValueError, KeyError, TypeError, ArithmeticError):
                LOG.warning("Corner evidence unavailable for %s", comp.comparison_id, exc_info=True)
                comp.reasons.append(m.Reason(code="observations_unavailable",
                                             message="Corner evidence is currently unavailable."))
        if comp.availability["observations"] == "pending":
            comp.availability["observations"] = "unavailable"
        if not comp.reasons and all(v == "ready" for v in comp.availability.values()):
            comp.status = "complete"
        self._current(comp.session_id, comp.provenance.input_fingerprint)
        report("publishing", "Publishing the validated comparison.", comparison_id=comp.comparison_id,
               availability=comp.availability.copy(), result_url=url,
               revision=comp.provenance.input_fingerprint)
        self.store.write("comparison-final", comp.comparison_id, comp)
        self.store.write("damaged", comp.comparison_id, False)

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

    def _part(self, ident, part, namespace, key, schema):
        comp = self.store.read("comparison-final", ident, m.Comparison)
        if comp is None:
            with self.guard:
                comp = self.partial.get(ident)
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
        comp = self.store.read("comparison-final", ident, m.Comparison)
        if comp is not None and comp.reference_id:
            reference = self.reference(comp.reference_id)
            if not any(z.zone_id == zone for z in reference.zones):
                raise ServiceError(404, "zone_not_found", "This reference has no such zone.")
        return self._part(ident, "observations", "observations", f"{ident}:{zone}", m.Observations)
