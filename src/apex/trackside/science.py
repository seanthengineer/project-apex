"""Prepare selections and orchestrate established APEX scientific checks."""
import logging
from dataclasses import dataclass
from time import perf_counter


from apex.comparison.analysis import (GAPS, coverage_table, flag_exposure, mark_unevaluable,
                                      monotone_within_lap, split_consistency)
from apex.comparison.calibration import (CalibrationError, ReferenceDivergenceError,
                                         build_battle_circuit, calibration_for)
from apex.comparison.discovery import discover
from apex.comparison.laps import prepare_laps
from apex.corner_analysis.evidence_gate import target_check
from apex.corners import fastf1_adapter as corners
from apex.corners.atlas import analyse_pair, consistency_report
from apex.corners.registration import (DEFAULT_CONFIG, METHODS, PRIMARY_METHOD, car_stations,
                                       register_all)
from apex.integrity.target import target_lap_integrity

from . import models as m
from . import battles, intermediates, inventory, observations, series
from .inventory import as_int, timing_value
from .jobs import ServiceError, is_control
from .openf1 import Historical, VERSION
from .storage import METHOD, comparison_id, stable_id

LOG = logging.getLogger(__name__)
LAP_NOTE_CODES = {"lap_deleted", "lap_validity_unverified", "unresolved_deletion", "out_lap",
                  "in_lap", "no_lap_time"}


def timing_delta(roles):
    a, b = roles.get("A"), roles.get("B")
    if a is None or b is None:
        return None

    def diff(x, y):
        return x.value_ms - y.value_ms if x.value_ms is not None and y.value_ms is not None else None

    return m.TimingDelta(lap_ms=diff(a.timing.lap, b.timing.lap),
                         sector_ms=tuple(diff(x, y) for x, y in
                                         zip(a.timing.sectors, b.timing.sectors, strict=True)))


def has_timing(roles) -> bool:
    return any(value.value_ms is not None for lap in roles.values() if lap is not None
               for value in (lap.timing.lap, *lap.timing.sectors))


@dataclass
class Geometry:
    reference: m.Reference
    circuit: object
    zones: list
    calibration: dict
    check: dict


class Prepared:
    def __init__(self, loaded, config, report, store):
        self.loaded = loaded
        self.config = config
        self.store = store
        self.revision = loaded.revision
        self.sid = loaded.summary.session_id
        self.season = loaded.summary.season
        self.session = loaded.session
        self.historical = isinstance(self.session, Historical)
        self.discovery = None
        self.choices = {}
        self._raw_rows = {}
        self._feed = intermediates.Recent(32)
        self._laps = None
        self._clock = None
        self._references = intermediates.Recent(8)
        self._tracks = intermediates.Recent(24)
        self._target = None
        self._measurements = intermediates.Recent(24)
        self.source_ref = self.session.source_ref if self.historical else (
            f"https://livetiming.formula1.com{self.session.api_path}")
        self.provenance = m.Provenance(
            data_kind="provider", source=loaded.source,
            source_version=VERSION if self.historical else self._fastf1_version(),
            method_version=METHOD, input_fingerprint=self.revision, source_refs=[self.source_ref])
        report("selecting", "Preparing laps.")
        self.details = self._details()

    @staticmethod
    def _fastf1_version():
        import fastf1
        return fastf1.__version__

    def _details(self):
        if self.historical:
            inv = inventory.historical(self.session, self.sid)
            discovery = None
        else:
            inv = inventory.build(self.session, self.sid)
            discovery = self._discover()
            self._raw_rows = inv.raw_rows
        self.discovery = discovery
        notes = list(inv.notes)
        if self.historical:
            notes += list(self.session.reasons)
        pairs = inventory.lap_models(inv, sid=self.sid, source_ref=self.source_ref,
                                     research_available=discovery is not None, notes=notes)
        laps = [lap for lap, _ in pairs]
        self.choices = {lap.lap_id: row for lap, row in pairs}
        by_id = {lap.lap_id: lap for lap in laps}
        season = self.season
        round_number = self.loaded.summary.round
        official, extra = battles.build(
            self.sid, self.session, by_id, discovery, self.source_ref, season=season,
            round_number=round_number,
            historical=(self.session.analysis, self.session.reasons) if self.historical else None)
        notes += extra
        if any(b.derivation == "provider_fallback" for b in official):
            notes.append(m.Reason(code="battles_from_provider",
                                  message="Battles were built from the provider classification."))
        modes = []
        if any(b.status != "rejected" for b in official):
            modes.append("official")
        if len({lap.driver_id for lap in laps if lap.selectable}) >= 2:
            modes.append("free")
        if not any(lap.selectable for lap in laps):
            availability = "unavailable"
            notes.append(m.Reason(code="no_usable_laps",
                                  message="This session has no laps with a time or car samples."))
        else:
            availability = "limited" if notes or not modes else "ready"
        summary = self.loaded.summary.model_copy(update={
            "modes": modes, "availability": availability, "reasons": notes})
        return m.SessionDetails(session=summary, drivers=inv.drivers, laps=laps,
                                battles=official, provenance=self.provenance)

    def _discover(self):
        """Strict research discovery. Its failure only removes its own outputs."""
        try:
            return discover(self.session, year=self.season, fia_dir=self.config.fia_dir)
        except Exception:  # noqa: BLE001 - e.g. duplicate official positions
            LOG.warning("Research discovery unavailable: %s", self.sid, exc_info=True)
            return None

    def _duration(self, lap):
        value = lap.timing.lap.value_ms
        if value:
            return m.Duration(value_ms=value, basis="lap_time")
        row = self.choices.get(lap.lap_id)
        covered = as_int(getattr(row, "coverage_ms", None))
        return m.Duration(value_ms=covered, basis="telemetry_coverage") if covered else None

    def comparison(self, selection: m.Selection):
        by_id = {lap.lap_id: lap for lap in self.details.laps}
        battle = None
        if selection.mode == "official":
            battle = next((b for b in self.details.battles if b.code == selection.battle), None)
            if battle is None:
                raise ServiceError(422, "battle_unavailable", "This battle is unavailable.")
            roles = {role: by_id.get(lap_id) for role, lap_id in battle.lap_ids.items()}
            if battle.status == "rejected":
                roles = {"A": None, "B": None}
            elif battle.classification.verification == "fia_verified":
                roles = {role: lap.model_copy(update={"timing": lap.timing.model_copy(update={
                    "lap": timing_value(lap.timing.lap.value_ms, battle.classification.source_ref,
                                        verified=True)})}) for role, lap in roles.items()}
        else:
            roles = {"A": by_id.get(selection.lap_a), "B": by_id.get(selection.lap_b)}
            if any(lap is None or not lap.selectable for lap in roles.values()):
                raise ServiceError(422, "lap_ineligible", "Choose two laps from this session.")
            if roles["A"].driver_id == roles["B"].driver_id:
                raise ServiceError(422, "drivers_not_distinct", "Choose two different drivers.")
        accepted = all(roles.values())
        reasons = list(battle.reasons if battle else [])
        if not battle:
            for role, lap in roles.items():
                reasons += [m.Reason(code=n.code, message=f"Role {role}: {n.message}")
                            for n in lap.reasons if n.code in LAP_NOTE_CODES]
            if self.historical:
                reasons += self.session.reasons
        durations = {role: self._duration(lap) if lap else None for role, lap in roles.items()}
        ready = {"timing": "ready" if has_timing(roles) else "unavailable"}
        availability = {key: ready.get(key, "pending") if accepted else "unavailable"
                        for key in ("timing", "elapsed", "distance", "reference", "observations")}
        return m.Comparison(
            comparison_id=comparison_id(self.revision, self.sid, selection), session_id=self.sid,
            mode=selection.mode, roles=roles, battle_id=battle.battle_id if battle else None,
            reasons=reasons, status="limited" if accepted else "rejected",
            timing_delta=timing_delta(roles),
            classification=battle.classification if battle else None, durations=durations,
            elapsed_end_ms=max((d.value_ms for d in durations.values() if d), default=None),
            provenance=self.provenance, availability=availability)

    def _basic(self, lap, report):
        if lap.lap_id in self._feed:
            return self._feed[lap.lap_id]
        row = self.choices[lap.lap_id]
        if self.historical:
            samples = self.session.car(row.driver_number, report)
            result = series.from_historical(samples, row, self.season)
        else:
            if self._clock is None:
                self._clock = series.LapClock(self.session)
            result = series.from_fastf1(self.session,
                                        self._raw_rows[(row.driver_number, int(row.lap_number))],
                                        self.season, self._clock)
        self._feed[lap.lap_id] = result
        return result

    def basic(self, comp, report):
        frames, reasons = {}, []
        for role, lap in comp.roles.items():
            if lap is not None:
                try:
                    frames[role] = self._basic(lap, report)
                except Exception as error:  # noqa: BLE001 - one role never removes the other
                    if is_control(error):
                        raise
                    LOG.warning("Car samples unavailable for %s", lap.lap_id, exc_info=True)
                    reasons.append(m.Reason(code="car_samples_unavailable",
                                            message=f"Car samples are unavailable for role {role}."))
        return frames, reasons

    def _geometry(self, teams):
        frozen = tuple(sorted(teams))
        if frozen in self._references:
            return self._references[frozen]
        cache_key = stable_id("geometry", [self.revision, frozen])
        previous = self.store.read("reference-inputs", cache_key)
        if previous is not None:
            try:
                model, zones, calibration, check = intermediates.read_geometry(previous)
                ref = m.Reference.model_validate(previous["reference"])
                result = Geometry(ref, model, zones, calibration, check)
            except (KeyError, TypeError, ValueError):
                LOG.warning("Cached circuit calibration needs rebuilding: %s", self.sid)
            else:
                self._references[frozen] = result
                return result
        started = perf_counter()
        calibration = calibration_for(self._laps, teams)
        model, zones, _, check = build_battle_circuit(self._laps, calibration,
                                                      self.loaded.markers, gaps=GAPS)
        ident = stable_id("ref", [self.revision, frozen, calibration["geometry"],
                                  calibration["profile"], model.length])
        points = [m.ReferencePoint(station_m=s, x_m=x, y_m=y) for s, (x, y) in
                  zip(model.ref.s, model.ref.xy, strict=True)]
        points.append(points[0].model_copy(update={"station_m": model.length}))
        timing = [m.TimingLine(label="Start/finish", station_m=0, basis="reference_boundary")]
        timing += [m.TimingLine(label=label, station_m=station, basis="registered_timing_line")
                   for label, station in [("S1", model.lines.s1), ("S2", model.lines.s2)]]
        markers = [m.Marker(label=row.label, station_m=row.station_m, x_m=row.x_m, y_m=row.y_m,
                            offset_m=row.offset_m, source_ref="FastF1 CircuitInfo (MultiViewer)")
                   for row in model.corners.itertuples()]
        ref = m.Reference(
            reference_id=ident, session_id=self.sid, circuit_id=self.details.session.circuit_id,
            length_m=model.length, rotation_deg=model.rotation_deg, line=points, timing_lines=timing,
            markers=markers, provenance=self.provenance,
            zones=[m.Zone(zone_id=z.zone_id, label=z.name or f"Zone {z.zone_id}",
                          corner_labels=list(z.corners), start_m=z.start_m, end_m=z.end_m,
                          entry_m=series.num(z.entry_ref_m), min_speed_ref_m=z.apex_ref_m,
                          exit_m=series.num(z.exit_ref_m)) for z in zones])
        result = Geometry(ref, model, zones, calibration, check)
        self.store.write("reference-inputs", cache_key,
                         intermediates.geometry_record(model, zones, calibration, check, ref))
        LOG.info("reference %s %.3fs", self.sid, perf_counter() - started)
        self._references[frozen] = result
        return result

    def prepare_spatial(self, comp, report):
        if self.historical:
            return None, None, [m.Reason(code="historical_registration_unverified",
                                        message=self.loaded.marker_note)]
        report("calibrating", "Building circuit reference.")
        if self._laps is None:
            started = perf_counter()
            _, raw = corners.all_lap_telemetry(self.session)
            self._laps = prepare_laps(raw)
            LOG.info("cleaned session %s %.3fs", self.sid, perf_counter() - started)
        choices = {role: self.choices[lap.lap_id] for role, lap in comp.roles.items()}
        keys = {role: (row.driver, row.lap_number) for role, row in choices.items()}
        if any(key not in self._laps.laps for key in keys.values()):
            return None, None, [m.Reason(code="position_or_anchor_unavailable",
                                        message="Lap position data is unavailable.")]
        for key in keys.values():
            raw = self._laps.raw[key]
            meta, a = raw.meta, raw.raw.anchors
            secs = [meta.get(f"sector{i}_ms") for i in (1, 2, 3)]
            if (any(x is None for x in secs) or sum(secs) != meta.get("lap_time_ms")
                    or not a.t_start < a.t_s1 < a.t_s2 < a.t_end):
                return None, None, [m.Reason(code="lap_anchor_missing",
                                             message="Sector timing is missing for distance alignment.")]
        try:
            bundle = self._geometry({self._laps.team_of(key) for key in keys.values()})
        except (CalibrationError, ReferenceDivergenceError, ValueError):
            LOG.warning("Trackside reference unavailable for %s", self.sid, exc_info=True)
            return None, None, [m.Reason(code="reference_unavailable",
                                        message="The circuit reference is unavailable.")]
        if self.loaded.marker_note:
            reasons = [m.Reason(code="markers_unavailable",
                                message="Corner or marshal markers are unavailable.")]
        else:
            reasons = []
        return bundle, keys, reasons

    def register_pair(self, bundle, keys, frames, report):
        report("registering", "Aligning laps.")
        tel = {role: self._laps.laps[key] for role, key in keys.items()}
        tracks = {}
        for role, key in keys.items():
            cached = (bundle.reference.reference_id, key)
            if cached not in self._tracks:
                disk_key = stable_id("lap", cached)
                previous = self.store.read("lap-tracks", disk_key)
                restored = None
                if previous is not None:
                    try:
                        restored = intermediates.read_tracks(previous, METHODS)
                    except (KeyError, TypeError, ValueError):
                        LOG.warning("Cached lap registration needs rebuilding: %s", self.sid)
                if restored is None:
                    started = perf_counter()
                    restored = register_all(tel[role], bundle.circuit.ref, bundle.circuit.lines)
                    try:
                        self.store.write("lap-tracks", disk_key,
                                         intermediates.track_records(restored))
                    except ValueError:
                        LOG.warning("Partial registration is not reusable from disk: %s", self.sid)
                    LOG.info("registered lap %s %.3fs", self.sid, perf_counter() - started)
                self._tracks[cached] = restored
            tracks[role] = self._tracks[cached]
        registered = analyse_pair(tel["A"], tel["B"], bundle.circuit, bundle.zones,
                                  gaps=GAPS, partial=True, registered_tracks=tracks)
        cov = coverage_table(registered, bundle.circuit.length)
        cons = consistency_report(registered, bundle.zones, bundle.circuit.length)
        cons = monotone_within_lap(mark_unevaluable(cons, cov), registered)
        block, local = split_consistency(cons)
        if len(block):
            return None, frames, [m.Reason(code="internal_inconsistency",
                                            message="The aligned laps failed consistency checks.")]
        if self._target is None:
            started = perf_counter()
            el = self._laps.eligibility
            panel = [(r.driver, int(r.lap_number)) for r in el[el.eligible].itertuples()
                     if (r.driver, int(r.lap_number)) in self._laps.laps]
            records = target_lap_integrity([self._laps.laps[k].raw for k in panel]) if panel else []
            self._target = dict(zip(panel, records))
            LOG.info("position integrity %s %.3fs", self.sid, perf_counter() - started)
        reasons = []
        if len(local) or (cov.missing_start_m > 0).any() or (cov.missing_end_m > 0).any():
            reasons.append(m.Reason(code="partial_coverage",
                                    message="Some corner coverage is unavailable."))
        result = frames.copy()
        for role, key in keys.items():
            target = self.target(key)
            if target_check(target).outcome == "fail":
                reasons.append(m.Reason(code="target_position_integrity",
                                        message=f"Position data for role {role} failed its checks."))
                continue
            if role in result:
                result[role] = series.with_stations(
                    result[role], self._laps.raw[key], tel[role],
                    car_stations(tracks[role][PRIMARY_METHOD], tel[role], DEFAULT_CONFIG.lag),
                    bundle.circuit.length)
        return registered, result, reasons

    def target(self, key):
        if key not in self._target:
            panel = [self._laps.laps[k].raw for k in self._target if k != key]
            self._target[key] = (target_lap_integrity(panel + [self._laps.laps[key].raw])[-1]
                                 if panel else None)
        return self._target[key]

    def observations(self, comp, bundle, pair, keys, report):
        started = perf_counter()
        report("qualifying", "Calculating corner measurements.")
        target = {role: self.target(key) for role, key in keys.items()}
        records = {}
        for role, key in keys.items():
            cache_key = (bundle.reference.reference_id, key)
            if cache_key not in self._measurements:
                self._measurements[cache_key] = observations.measurements(
                    bundle, key, pair.tel[role], pair.stations[role], target[role], self.sid)
            records[role] = self._measurements[cache_key]
        exp, _ = flag_exposure(pair, bundle.circuit, corners.race_control_frame(self.session))
        from apex.comparison.context import flag_regions
        flagged = flag_regions(exp, bundle.zones, bundle.circuit.length)
        notes = {}
        if "zone_id" in flagged:
            for row in flagged.itertuples():
                notes.setdefault(int(row.zone_id), []).append("Flag shown nearby.")
        yield from observations.build(comp, bundle, records, target, notes)
        LOG.info("measurement evidence %s %.3fs", self.sid, perf_counter() - started)
