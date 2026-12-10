"""Prepare selections and orchestrate established APEX scientific checks."""
import logging
from dataclasses import dataclass
from time import perf_counter

import pandas as pd

from apex.comparison.analysis import (GAPS, coverage_table, flag_exposure, mark_unevaluable,
                                      monotone_within_lap, split_consistency)
from apex.comparison.calibration import (CalibrationError, ReferenceDivergenceError,
                                         build_battle_circuit, calibration_for)
from apex.comparison.discovery import discover
from apex.comparison.engine import fia_reasons, lap_evidence_reasons
from apex.comparison.fastf1_adapter import official_classification
from apex.comparison.laps import prepare_laps
from apex.corner_analysis.evidence_gate import target_check
from apex.corners import fastf1_adapter as corners
from apex.corners.atlas import analyse_pair, consistency_report
from apex.corners.registration import (DEFAULT_CONFIG, METHODS, PRIMARY_METHOD, car_stations,
                                       register_all)
from apex.integrity.target import target_lap_integrity
from apex.qualifying import fastf1_adapter as qualifying
from apex.qualifying.numbers import car_number

from . import models as m
from . import intermediates, observations, series
from .jobs import ServiceError
from .openf1 import Historical, VERSION
from .storage import METHOD, stable_id

LOG = logging.getLogger(__name__)


def present(value):
    return None if value is None or pd.isna(value) or str(value) in ("", "nan", "<NA>") else value


def as_int(value):
    return int(value) if present(value) is not None else None


def timing_value(value, ref, *, verified=False):
    return m.TimingValue(value_ms=value, source_ref=ref,
                         source="fia_verified" if verified else "provider_reported"
                         ) if value is not None else m.TimingValue()


def timing_delta(roles):
    a, b = roles.get("A"), roles.get("B")
    if a is None or b is None:
        return None

    def diff(x, y):
        return x.value_ms - y.value_ms if x.value_ms is not None and y.value_ms is not None else None

    return m.TimingDelta(lap_ms=diff(a.timing.lap, b.timing.lap),
                         sector_ms=tuple(diff(x, y) for x, y in
                                         zip(a.timing.sectors, b.timing.sectors, strict=True)))


def segment(value):
    return value if isinstance(value, str) and value in ("Q1", "Q2", "Q3") else None


def cross_suspension(row, window):
    for start, resume in zip(window.get("suspended_utc", ()), window.get("resumed_utc", ())):
        if pd.notna(row.start_utc) and pd.notna(row.end_utc) and row.end_utc > start:
            if resume is None or pd.isna(resume) or row.start_utc < resume:
                return True
    return False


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
        report("selecting", "Checking driver identities, timing and lap validity.")
        self.details = self._details()

    @staticmethod
    def _fastf1_version():
        import fastf1
        return fastf1.__version__

    def _details(self):
        reason = None
        if self.historical:
            drivers = [
                m.Driver(driver_id=f"{self.sid}:{d['driver_number']}",
                         car_number=str(d["driver_number"]), code=d["name_acronym"],
                         name=d.get("full_name"), team=d.get("team_name"))
                for d in self.session.drivers]
            audit = self.session.audit
            analysis = self.session.analysis
            reasons = self.session.reasons
        else:
            drivers = [
                m.Driver(driver_id=f"{self.sid}:{car_number(d.DriverNumber)}",
                         car_number=car_number(d.DriverNumber), code=str(d.Abbreviation),
                         name=present(d.FullName), team=present(d.TeamName))
                for d in self.session.results.itertuples()
                if car_number(d.DriverNumber) is not None]
            try:
                self.discovery = discover(self.session, year=self.season,
                                          fia_dir=self.config.fia_dir)
            except (ValueError, KeyError, AttributeError):
                LOG.warning("Qualifying evidence unavailable: %s", self.sid, exc_info=True)
                reason = m.Reason(code="discovery_error",
                                  message="Session timing or lap validity could not be verified.")
            audit = self.discovery.audit if self.discovery else qualifying.laps_from_session(
                self.session).assign(valid=False, segment=None)
            analysis = self.discovery.analysis if self.discovery else None
            reasons = [] if reason is None else [reason]
            for _, row in self.session.laps.iterrows():
                if pd.notna(row["LapNumber"]):
                    key = (car_number(row["DriverNumber"]), int(row["LapNumber"]))
                    self._raw_rows[key] = row
        d_by_car = {d.car_number: d for d in drivers}
        rows = audit[audit.lap_number.notna() & audit.driver_number.isin(d_by_car)]
        unique = rows[~rows.duplicated(["driver_number", "lap_number"], keep=False)]
        laps = [self._lap(row, d_by_car[row.driver_number]) for row in unique.itertuples()]
        by_id = {lap.lap_id: lap for lap in laps}
        battles = [self._battle(b, by_id) for b in analysis.battles
                   if b.category in ("A", "B", "C")] if analysis else []
        modes = []
        if any(b.status != "rejected" for b in battles):
            modes.append("official")
        if len({lap.driver_id for lap in laps if lap.selectable}) >= 2:
            modes.append("free")
        summary = self.loaded.summary.model_copy(update={
            "modes": modes, "availability": "limited" if reasons or not modes else "ready",
            "reasons": reasons})
        return m.SessionDetails(session=summary, drivers=drivers, laps=laps,
                                battles=battles, provenance=self.provenance)

    def _lap(self, row, driver):
        lap_id = f"{driver.driver_id}:{int(row.lap_number)}"
        lap_ms = as_int(row.lap_time_ms)
        secs = tuple(as_int(getattr(row, f"sector{i}_ms")) for i in (1, 2, 3))
        reasons = []
        seg = segment(row.segment)
        known = pd.notna(row.start_utc) and pd.notna(row.end_utc) and row.start_utc < row.end_utc
        if lap_ms is None or lap_ms <= 0 or row.pit_in or row.pit_out:
            reasons.append(m.Reason(code="not_timed_flying_lap", message="No timed flying lap."))
        if not bool(row.valid):
            reasons.append(m.Reason(code="lap_validity_unresolved",
                                    message="Lap was removed or its validity is unresolved."))
        if not known or seg is None:
            reasons.append(m.Reason(code="lap_anchor_missing",
                                    message="Lap or qualifying segment clock is unavailable."))
        if self.discovery is not None:
            window = self.discovery.windows.get(seg, {})
            if cross_suspension(row, window) or (present(row.provider_segment) is not None
                                                and row.provider_segment != seg):
                reasons.append(m.Reason(code="lap_segment_conflict",
                                        message="Lap conflicts with the qualifying session timeline."))
            for d in self.discovery.deletions.itertuples():
                if (car_number(d.driver_number) != driver.car_number or d.action != "deleted"
                        or (pd.notna(row.start_utc) and d.message_utc < row.start_utc)):
                    continue
                if (d.match_method in ("ambiguous", "unmatched")
                        and (as_int(d.stated_time_ms) == lap_ms or as_int(d.rc_lap) == row.lap_number)
                        and lap_ms is not None):
                    reasons.append(m.Reason(code="lap_validity_unresolved",
                                            message="An unresolved deletion may refer to this lap."))
                    break
        availability = "unknown" if self.historical else (
            "available" if driver.car_number in self.session.car_data else "unavailable")
        self.choices[lap_id] = row
        return m.Lap(
            lap_id=lap_id, driver_id=driver.driver_id, lap_number=int(row.lap_number),
            segment=seg, selectable=not reasons, telemetry=availability,
            analysis_eligibility="restricted" if reasons or self.historical else "candidate",
            reasons=reasons,
            timing=m.Timing(lap=timing_value(lap_ms, self.source_ref),
                            sectors=tuple(timing_value(s, self.source_ref) for s in secs)),
            context=m.LapContext(track_status=present(row.track_status),
                                 tyre_compound=present(row.compound),
                                 tyre_life_laps=series.num(row.tyre_life)))

    def _battle(self, battle, by_id):
        reasons = []
        lap_ids = {}
        for role, selected in (("A", battle.lap_a), ("B", battle.lap_b)):
            lap_id = (f"{self.sid}:{selected.driver_number}:{selected.lap_number}"
                      if selected and selected.lap_number is not None else None)
            selected_lap = by_id.get(lap_id)
            lap_ids[role] = lap_id if selected_lap and selected_lap.selectable else None
        rejected = battle.status == "not_comparable" or not all(lap_ids.values())
        if rejected:
            reasons.append(m.Reason(code="lap_not_identified",
                                    message="Both counted qualifying laps could not be verified."))
        verified = False
        origin = "provider_reported"
        ref = self.source_ref
        if self.discovery is not None:
            fver = self.discovery.fia
            verified = fver is not None and fver.source is not None and fver.status == "agree"
            if verified:
                origin, ref = "fia_verified", fver.source.url
            provider_origin = official_classification(self.session)
            if provider_origin is not True and not verified:
                rejected = True
                origin = "unavailable"
                reasons.append(m.Reason(code="classification_unavailable",
                                        message="The provider classification is unverified."))
            reviewed = fia_reasons(fver) + lap_evidence_reasons(battle, self.discovery)
            if any(r.severity == "rejected" for r in reviewed):
                rejected = True
            reasons += [m.Reason(code=r.code, message=r.message) for r in reviewed
                        if r.severity in ("limited", "rejected")]
        elif self.historical:
            reasons += self.session.reasons
            if any(lap is None or lap.status != "matched" for lap in
                   (battle.lap_a, battle.lap_b)):
                rejected = True
        code = battle.category
        return m.Battle(
            battle_id=f"{self.sid}:{code}", code=code, title=battle.title, segment=battle.segment,
            status="rejected" if rejected else "limited" if reasons else "complete",
            lap_ids=lap_ids, reasons=reasons,
            classification=m.Classification(
                source_ref=ref, verification=origin, ranks={"A": battle.rank_a, "B": battle.rank_b},
                tie_break=battle.tie_resolution if battle.tie else None))

    def comparison(self, selection: m.Selection):
        by_id = {lap.lap_id: lap for lap in self.details.laps}
        battle = None
        if selection.mode == "official":
            battle = next((b for b in self.details.battles if b.code == selection.battle), None)
            if battle is None:
                raise ServiceError(422, "battle_unavailable", "Official Battle evidence is unavailable.")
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
                raise ServiceError(422, "lap_ineligible", "Choose two eligible laps from this session.")
            if roles["A"].driver_id == roles["B"].driver_id:
                raise ServiceError(422, "drivers_not_distinct", "Choose two different drivers.")
        accepted = all(roles.values())
        reasons = list(battle.reasons if battle else [])
        if not battle and self.historical:
            reasons += self.session.reasons
        ident = stable_id("cmp", [self.revision, self.sid, selection.model_dump(mode="json")])
        times = [lap.timing.lap.value_ms for lap in roles.values()
                 if lap and lap.timing.lap.value_ms]
        return m.Comparison(
            comparison_id=ident, session_id=self.sid, mode=selection.mode, roles=roles,
            battle_id=battle.battle_id if battle else None, reasons=reasons,
            status="limited" if accepted else "rejected", timing_delta=timing_delta(roles),
            classification=battle.classification if battle else None,
            elapsed_end_ms=max(times, default=None), provenance=self.provenance,
            availability={k: ("ready" if k == "timing" else "pending") if accepted else "unavailable"
                          for k in ("timing", "elapsed", "distance", "reference", "observations")})

    def _basic(self, lap, report):
        if lap.lap_id in self._feed:
            return self._feed[lap.lap_id]
        row = self.choices[lap.lap_id]
        if self.historical:
            samples = self.session.car(row.driver_number, report)
            result = series.from_historical(samples, row, self.season)
        else:
            result = series.from_fastf1(self.session,
                                        self._raw_rows[(row.driver_number, row.lap_number)],
                                        self.season)
        self._feed[lap.lap_id] = result
        return result

    def basic(self, comp, report):
        frames, reasons = {}, []
        for role, lap in comp.roles.items():
            if lap is not None:
                try:
                    frames[role] = self._basic(lap, report)
                except (ServiceError, KeyError, ValueError, AttributeError):
                    LOG.warning("Car samples unavailable for %s", lap.lap_id, exc_info=True)
                    reasons.append(m.Reason(code="car_samples_unavailable",
                                            message=f"Car samples unavailable for role {role}."))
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
        report("calibrating", "Checking independent calibration laps and the circuit layout.")
        if self._laps is None:
            started = perf_counter()
            _, raw = corners.all_lap_telemetry(self.session)
            self._laps = prepare_laps(raw)
            LOG.info("cleaned session %s %.3fs", self.sid, perf_counter() - started)
        choices = {role: self.choices[lap.lap_id] for role, lap in comp.roles.items()}
        keys = {role: (row.driver, row.lap_number) for role, row in choices.items()}
        if any(key not in self._laps.laps for key in keys.values()):
            return None, None, [m.Reason(code="position_or_anchor_unavailable",
                                        message="Reliable position or lap anchors are unavailable.")]
        for key in keys.values():
            raw = self._laps.raw[key]
            meta, a = raw.meta, raw.raw.anchors
            secs = [meta.get(f"sector{i}_ms") for i in (1, 2, 3)]
            if (any(x is None for x in secs) or sum(secs) != meta.get("lap_time_ms")
                    or not a.t_start < a.t_s1 < a.t_s2 < a.t_end):
                return None, None, [m.Reason(code="lap_anchor_missing",
                                             message="Sector timing could not verify registration.")]
        try:
            bundle = self._geometry({self._laps.team_of(key) for key in keys.values()})
        except (CalibrationError, ReferenceDivergenceError, ValueError):
            LOG.warning("Trackside reference unavailable for %s", self.sid, exc_info=True)
            return None, None, [m.Reason(code="reference_unavailable",
                                        message="The circuit reference did not pass calibration checks.")]
        if self.loaded.marker_note:
            reasons = [m.Reason(code="markers_unavailable",
                                message="Corner or marshal markers are unavailable.")]
        else:
            reasons = []
        return bundle, keys, reasons

    def register_pair(self, bundle, keys, frames, report):
        report("registering", "Registering both laps and checking reliable spatial coverage.")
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
                                            message="The registered pair failed consistency checks.")]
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
                                    message="Some registered coverage or descriptors are unavailable."))
        result = frames.copy()
        for role, key in keys.items():
            target = self.target(key)
            if target_check(target).outcome == "fail":
                reasons.append(m.Reason(code="target_position_integrity",
                                        message=f"Spatial coverage for role {role} failed integrity checks."))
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
        report("qualifying", "Applying the M09 measurement and comparison evidence gates.")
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
                notes.setdefault(int(row.zone_id), []).append("Local race-control flag exposure.")
        yield from observations.build(comp, bundle, records, target, notes)
        LOG.info("measurement evidence %s %.3fs", self.sid, perf_counter() - started)
