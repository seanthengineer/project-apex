"""Prepare selections and orchestrate established APEX scientific checks."""
import logging
from dataclasses import dataclass, field
from time import perf_counter
from types import SimpleNamespace

from apex.comparison.analysis import flag_exposure
from apex.comparison.context import flag_regions
from apex.comparison.discovery import discover
from apex.corners import fastf1_adapter as corners
from apex.corners.registration import DEFAULT_CONFIG, METHODS, PRIMARY_METHOD, car_stations
from apex.integrity.target import target_lap_integrity

from . import models as m
from . import battles, intermediates, inventory, observations, series, spatial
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
    """A circuit reference in use: the published reference plus the model behind it."""
    reference: m.Reference
    circuit: object
    zones: list
    calibration: dict
    check: dict
    tier: str = "research"
    notes: list = field(default_factory=list)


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
        self._research = set()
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

    # ---------------------------------------------------------------- spatial tiers
    def _load_laps(self):
        """Clean every lap of the session once (frozen frames removed before registration)."""
        if self._laps is None:
            started = perf_counter()
            self._laps = spatial.prepare_session_laps(self.session)
            el = self._laps.eligibility
            self._research = {(r.driver, int(r.lap_number)) for r in el.itertuples()
                              if r.eligible}
            LOG.info("cleaned session %s %.3fs", self.sid, perf_counter() - started)
        return self._laps

    def _reference_key(self, tier, frozen):
        """Disk key of a stored reference. The research key is unchanged; relaxed references
        add their tier. The access policy is never part of it."""
        return stable_id("geometry", [self.revision, frozen if tier == "research" else tier])

    def _remembered(self, tier, frozen):
        memory = (tier, frozen) if tier == "research" else (tier,)
        if memory in self._references:
            return self._references[memory]
        previous = self.store.read("reference-inputs", self._reference_key(tier, frozen))
        if previous is None:
            return None
        try:
            model, zones, calibration, check = intermediates.read_geometry(previous)
            ref = m.Reference.model_validate(previous["reference"])
            result = Geometry(ref, model, zones, calibration, check, ref.tier,
                              intermediates.read_notes(previous))
        except (KeyError, TypeError, ValueError):
            LOG.warning("Cached circuit reference needs rebuilding: %s", self.sid)
            return None
        if result.tier != tier:
            return None
        self._references[memory] = result
        return result

    def _geometry(self, teams):
        """The circuit reference of the first tier that works (research, relaxed, relaxed_any),
        cached per tier. Raises spatial.ReferenceUnavailable when none does."""
        frozen = tuple(sorted(teams))

        def keep(tier, built):
            started = perf_counter()
            result = Geometry(self._reference(built, frozen), built.circuit, built.zones,
                              built.calibration, built.check, tier, built.notes)
            try:
                self.store.write("reference-inputs", self._reference_key(tier, frozen),
                                 intermediates.geometry_record(built.circuit, built.zones,
                                                               built.calibration, built.check,
                                                               result.reference, built.notes))
            except (OSError, ValueError):
                LOG.warning("Circuit reference could not be stored: %s", self.sid, exc_info=True)
            self._references[(tier, frozen) if tier == "research" else (tier,)] = result
            LOG.info("reference %s %s %.3fs", self.sid, tier, perf_counter() - started)
            return result

        return spatial.first_tier(self._load_laps(), set(teams), self.loaded.markers,
                                  lookup=lambda tier: self._remembered(tier, frozen), keep=keep)

    def _reference(self, built, frozen):
        model, calibration = built.circuit, built.calibration
        ident = stable_id("ref", [self.revision, frozen if built.tier == "research" else built.tier,
                                  calibration["geometry"], calibration["profile"], model.length])
        points = [m.ReferencePoint(station_m=s, x_m=x, y_m=y) for s, (x, y) in
                  zip(model.ref.s, model.ref.xy, strict=True)]
        points.append(points[0].model_copy(update={"station_m": model.length}))
        timing = [m.TimingLine(label="Start/finish", station_m=0, basis="reference_boundary")]
        timing += [m.TimingLine(label=label, station_m=station, basis="registered_timing_line")
                   for label, station in [("S1", model.lines.s1), ("S2", model.lines.s2)]]
        markers = [m.Marker(label=row.label, station_m=row.station_m, x_m=row.x_m, y_m=row.y_m,
                            offset_m=row.offset_m, source_ref="FastF1 CircuitInfo (MultiViewer)")
                   for row in model.corners.itertuples()]
        return m.Reference(
            reference_id=ident, session_id=self.sid, circuit_id=self.details.session.circuit_id,
            length_m=model.length, rotation_deg=model.rotation_deg, line=points, timing_lines=timing,
            markers=markers, provenance=self.provenance, tier=built.tier,
            zones=[m.Zone(zone_id=z.zone_id, label=z.name or f"Zone {z.zone_id}",
                          corner_labels=list(z.corners), start_m=z.start_m, end_m=z.end_m,
                          entry_m=series.num(z.entry_ref_m), min_speed_ref_m=z.apex_ref_m,
                          exit_m=series.num(z.exit_ref_m)) for z in built.zones])

    def _team(self, lap, key):
        raw = self._laps.raw.get(key)
        if raw is not None and raw.meta.get("team"):
            return str(raw.meta["team"])
        driver = next((d for d in self.details.drivers if d.driver_id == lap.driver_id), None)
        return driver.team if driver is not None else None

    def prepare_spatial(self, comp, report):
        """The circuit reference, and each role's lap key (None when the lap has no usable
        telemetry). The reference does not depend on the selected laps registering."""
        if self.historical:
            return None, None, [m.Reason(code="historical_registration_unverified",
                                        message=self.loaded.marker_note)]
        report("calibrating", "Building circuit reference.")
        laps = self._load_laps()
        keys, teams = {}, set()
        for role, lap in comp.roles.items():
            row = self.choices[lap.lap_id]
            key = (row.driver, int(row.lap_number))
            keys[role] = key if key in laps.laps else None
            teams.add(self._team(lap, key))
        try:
            bundle = self._geometry(teams - {None})
        except spatial.ReferenceUnavailable:
            LOG.warning("Trackside reference unavailable for %s", self.sid, exc_info=True)
            return None, keys, [m.Reason(code="reference_unavailable",
                                         message="The circuit reference is unavailable.")]
        reasons = list(bundle.notes)
        tier_note = spatial.tier_note(bundle.tier)
        if tier_note is not None:
            reasons.append(tier_note)
        if self.loaded.marker_note:
            reasons.append(m.Reason(code="markers_unavailable",
                                    message="Corner or marshal markers are unavailable."))
        return bundle, keys, reasons

    def _tracks_of(self, bundle, key, tel):
        """Every registration of one lap on this reference, reused from memory or disk."""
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
                restored = spatial.role_tracks(tel, bundle.circuit)
                if set(restored) == set(METHODS):
                    try:
                        self.store.write("lap-tracks", disk_key,
                                         intermediates.track_records(restored))
                    except ValueError:
                        LOG.warning("Registration is not reusable from disk: %s", self.sid)
                LOG.info("registered lap %s %.3fs", self.sid, perf_counter() - started)
            self._tracks[cached] = restored
        return self._tracks[cached]

    def register_pair(self, bundle, keys, frames, report):
        """Choose and apply each role's distance alignment (spatial.assign). A role that
        cannot be aligned keeps its elapsed telemetry; the other role is unaffected."""
        report("registering", "Aligning laps.")
        inputs = {}
        for role, key in keys.items():
            tel = self._laps.laps.get(key) if key is not None else None
            tracks = self._tracks_of(bundle, key, tel) if tel is not None else {}
            inputs[role] = spatial.RoleInput(tel, tracks, key in self._research)
        decided = spatial.assign(inputs, bundle, lambda role: self.target(keys[role]))
        result = frames.copy()
        tiers, published, reasons = {}, {}, list(decided.reasons)
        for role, tier in decided.tiers.items():
            track = decided.published[role]
            tel = inputs[role].tel
            if track is not None and role in result:
                try:
                    result[role] = series.with_stations(
                        result[role], self._laps.raw[keys[role]], tel,
                        car_stations(track, tel, DEFAULT_CONFIG.lag), bundle.circuit.length)
                except Exception as error:  # noqa: BLE001 - this role keeps elapsed time only
                    if is_control(error):
                        raise
                    LOG.warning("Stations could not be mapped for role %s", role, exc_info=True)
                    tier, track = "unavailable", None
                    reasons.append(m.Reason(code=f"alignment_unavailable_{role}", message=(
                        f"Distance alignment is unavailable for role {role}.")))
                else:
                    if not result[role]["station_m"].notna().any():
                        tier, track = "unavailable", None
                        reasons.append(m.Reason(code=f"alignment_unavailable_{role}", message=(
                            f"Distance alignment is unavailable for role {role}.")))
            tiers[role], published[role] = tier, track
        return spatial.Registration(
            alignment=tiers, frames=result, reasons=reasons, keys=keys,
            tel={role: x.tel for role, x in inputs.items()},
            tracks={role: x.tracks for role, x in inputs.items()}, published=published)

    def target(self, key):
        """Position-integrity record of one lap against the research panel, or None."""
        if self._target is None:
            el = self._laps.eligibility
            panel = [(r.driver, int(r.lap_number)) for r in el[el.eligible].itertuples()
                     if (r.driver, int(r.lap_number)) in self._laps.laps]
            try:
                records = (target_lap_integrity([self._laps.laps[k].raw for k in panel])
                           if panel else [])
            except Exception as error:  # noqa: BLE001 - integrity is then not assessed
                if is_control(error):
                    raise
                LOG.warning("Position integrity unavailable for %s", self.sid, exc_info=True)
                panel, records = [], []
            self._target = dict(zip(panel, records))
        if key not in self._target:
            panel = [self._laps.laps[k].raw for k in self._target if k != key]
            try:
                self._target[key] = (target_lap_integrity(panel + [self._laps.laps[key].raw])[-1]
                                     if panel else None)
            except Exception as error:  # noqa: BLE001 - integrity is then not assessed
                if is_control(error):
                    raise
                LOG.warning("Position integrity unavailable for lap %s", key, exc_info=True)
                self._target[key] = None
        return self._target[key]

    # ---------------------------------------------------------------- observations
    def _flag_context(self, bundle, reg):
        """Zone notes for sector flags near either lap. Needs both laps; never fatal."""
        roles = ("A", "B")
        if any(reg.published.get(role) is None for role in roles):
            return {}
        try:
            near = SimpleNamespace(
                tel={role: reg.tel[role] for role in roles},
                tracks={role: {PRIMARY_METHOD: reg.published[role]} for role in roles},
                labels={role: reg.tel[role].label for role in roles})
            exp, _ = flag_exposure(near, bundle.circuit, corners.race_control_frame(self.session))
            flagged = flag_regions(exp, bundle.zones, bundle.circuit.length)
        except Exception as error:  # noqa: BLE001 - flag context is optional
            if is_control(error):
                raise
            LOG.warning("Flag context unavailable for %s", self.sid, exc_info=True)
            return {}
        notes = {}
        if "zone_id" in flagged:
            for row in flagged.itertuples():
                notes.setdefault(int(row.zone_id), []).append("Flag shown nearby.")
        return notes

    def _measure(self, bundle, reg, role, research):
        """Phase and downstream records of one role, reused across comparisons."""
        key, tel = reg.keys[role], reg.tel[role]
        cache_key = (bundle.reference.reference_id, key, research)
        if cache_key not in self._measurements:
            target = self.target(key) if research else None
            self._measurements[cache_key] = observations.measurements(
                bundle, key, tel, spatial.method_stations(tel, reg.tracks[role]), target,
                self.sid, research=research)
        return self._measurements[cache_key]

    def observations(self, comp, bundle, reg, report):
        started = perf_counter()
        report("qualifying", "Calculating corner measurements.")
        records, research, times, targets, notes = {}, {}, {}, {}, []
        for role, tier in reg.alignment.items():
            if tier == "unavailable":
                notes.append(m.Reason(code=f"alignment_unavailable_{role}", message=(
                    f"Distance alignment is unavailable for role {role}.")))
                continue
            research[role] = tier == "research"
            try:
                records[role] = self._measure(bundle, reg, role, research[role])
                targets[role] = self.target(reg.keys[role]) if research[role] else None
            except Exception as error:  # noqa: BLE001 - one role never removes the other
                if is_control(error):
                    raise
                LOG.warning("Measurements unavailable for role %s of %s", role, comp.comparison_id,
                            exc_info=True)
                notes.append(m.Reason(code=f"measurements_unavailable_{role}", message=(
                    f"Measurements for role {role} are unavailable.")))
            try:
                times[role] = observations.zone_times(
                    reg.tel[role], car_stations(reg.published[role], reg.tel[role],
                                                DEFAULT_CONFIG.lag), bundle.zones)
            except Exception as error:  # noqa: BLE001 - zone time is optional
                if is_control(error):
                    raise
                LOG.warning("Zone time unavailable for role %s of %s", role, comp.comparison_id,
                            exc_info=True)
        yield from observations.build(comp, bundle, records, targets, self._flag_context(bundle, reg),
                                      zone_times=times, research=research, role_reasons=notes)
        LOG.info("measurement evidence %s %.3fs", self.sid, perf_counter() - started)
