"""Spatial tiers for Trackside: the circuit reference and each lap's distance alignment.

Trackside reuses the research computations but never makes their acceptance gates a
precondition for showing a circuit or a distance axis. Each stage therefore has an ordered
set of tiers, tries them in order, and records the tier it reached.

Circuit reference (`first_tier`)
  research     apex.comparison.calibration.calibration_for (laps of other teams, at least
               three teams) then build_battle_circuit, with its 2 % length check.
  relaxed      the alignment-eligible cleaned laps of ALL teams.
  relaxed_any  every cleaned lap with finite start and end anchors and position samples near
               them, whatever its eligibility.
  Relaxed tiers screen multi-team calibration panels and reject divergent lengths.
  Markers that cannot be placed on the reference are dropped with a note.

Distance alignment per lap (`assign`), independent for each role
  research     the lap is in the research store, the reference is the research tier, method D
               passes the blocking consistency checks for that lap, and target-lap position
               integrity does not fail.
  approximate  method C on the cleaned lap (finite start anchor), accepted when its stations
               increase strictly over the lap.
  speed_scaled method B (finite start and end anchors): speed-integrated distance scaled to
               the reference length. No position samples are used.
  unavailable  elapsed telemetry only.
A failure downgrades only the lap it belongs to. Frozen car-feed frames are removed before any
registration (apex.comparison.laps.prepare_laps); stations are never interpolated across
removed samples (the series and zone-time rules use apex.corners.gaps).
"""
import ast
import inspect
import logging
from dataclasses import dataclass, field
from typing import Callable, Literal

import numpy as np
import pandas as pd

from apex.alignment.quality import alignment_eligibility
from apex.comparison.analysis import (GAPS, coverage_table, mark_unevaluable,
                                      monotone_within_lap, split_consistency)
from apex.comparison.calibration import (MIN_CALIBRATION_TEAMS, REF_LENGTH_TOL,
                                         ReferenceDivergenceError, build_battle_circuit,
                                         calibration_for, screen_calibration, seed_first)
from apex.comparison.laps import clean_lap, prepare_laps
from apex.corner_analysis.evidence_gate import target_check
from apex.corners.atlas import analyse_pair, build_circuit, consistency_report, select_calibration
from apex.corners.fastf1_adapter import lap_telemetry_from_fastf1
from apex.corners.registration import (DEFAULT_CONFIG, METHODS, PRIMARY_METHOD, car_stations,
                                       register)

from . import models as m
from . import series
from .jobs import is_control

LOG = logging.getLogger(__name__)

Tier = Literal["research", "relaxed", "relaxed_any"]
TIERS: tuple[Tier, ...] = ("research", "relaxed", "relaxed_any")
# Constants of the research checks, read from them so they are never copied here.
_ANCHOR_TOL_S = inspect.signature(alignment_eligibility).parameters["anchor_tol"].default
_CHECKPOINT_TOL_MS = inspect.signature(consistency_report).parameters["tol_ms"].default
# locate_markers' error text; the labels follow as a Python list.
_UNPLACED = "markers too far from the reference"
_MARKER_GROUPS = ("corners", "marshal_sectors")


class ReferenceUnavailable(Exception):
    """No tier could build a circuit reference. `failures` maps each tier to what went wrong."""

    def __init__(self, failures: dict):
        self.failures = failures
        super().__init__("; ".join(f"{tier}: {why}" for tier, why in failures.items())
                         or "no reference tier available")


@dataclass
class Built:
    """One tier's circuit model with the record of how it was built."""
    tier: Tier
    circuit: object
    zones: list
    calibration: dict
    check: dict
    notes: list = field(default_factory=list)


# ------------------------------------------------------------------ reference tiers
def _carried(calibration, store):
    teams = sorted({store.team_of(k) for k in calibration["geometry"]})
    return dict(calibration, teams=teams, drivers=sorted({k[0] for k in calibration["geometry"]}),
                n_geometry=len(calibration["geometry"]), n_profile=len(calibration["profile"]))


def relaxed_calibration(store) -> dict:
    """Calibration laps of every team: the research selection without the team exclusion and
    without the three-team minimum. The M06 seed rule still applies."""
    geometry, profile = select_calibration(store.eligibility, [])
    seed = {}
    if not store.legacy:
        geometry, seed = seed_first(geometry, store)
    return _carried(dict(geometry=geometry, profile=profile, excluded_teams=[], **seed), store)


def any_lap_calibration(store) -> dict:
    """Calibration laps of any eligibility: cleaned laps with finite start and end anchors and
    a position sample near each, the position test of alignment_eligibility. The pace filter
    that selects the speed-profile laps is the research one (select_calibration)."""
    keys = []
    for key, tel in store.laps.items():
        a, pos_t = tel.raw.anchors, tel.raw.pos_t
        if (pos_t.size and np.isfinite([a.t_start, a.t_end]).all() and a.t_end > a.t_start
                and all(np.min(np.abs(pos_t - t)) <= _ANCHOR_TOL_S for t in (a.t_start, a.t_end))):
            keys.append(key)
    if len(keys) < 2:
        raise ValueError("fewer than two laps with position data at the start and the end")
    chosen = {(d, int(n)) for d, n in keys}
    elig = store.eligibility
    rows = elig[[(d, int(n)) in chosen for d, n in zip(elig.driver, elig.lap_number)]]
    geometry, profile = select_calibration(rows.assign(eligible=True), [])
    if not profile:
        profile = list(geometry)        # no lap time to rank by: every lap shapes the profile
    seed = {}
    if not store.legacy:
        geometry, seed = seed_first(geometry, store)
    return _carried(dict(geometry=geometry, profile=profile, excluded_teams=[], **seed), store)


def _unplaced_labels(error) -> list | None:
    """Labels named by a marker-placement error; [] when unreadable; None for other errors."""
    text = str(error)
    if not text.startswith(_UNPLACED):
        return None
    try:
        labels = ast.literal_eval(text[text.index("["):])
    except (ValueError, SyntaxError):
        return []
    return [str(x) for x in labels] if isinstance(labels, list) else []


def _without(markers, labels):
    out = dict(markers)
    for key in _MARKER_GROUPS:
        frame = markers[key]
        out[key] = frame[~frame["label"].isin(labels)] if labels else frame.iloc[0:0]
    return out


def _fit(tier, store, calibration, markers, profile_method=None):
    if tier == "research":
        circuit, zones, _, check = build_battle_circuit(store, calibration, markers, gaps=GAPS)
        return circuit, zones, check
    median = calibration.get("median_path_m")
    checked = median is not None and np.isfinite(median) and median > 0

    def length_rule(length):
        # The research tier's rule (M07): a reference whose length departs from the laps' own
        # measured path is not a map of the circuit. The tier fails; the next one runs. It is
        # applied as soon as the geometry fit gives the length, so a divergent fit never
        # registers its profile laps (2018 United States Q, TracingInsights relaxed_any: ~19 of
        # its ~26 minutes).
        if checked and not length_consistent({"length_ratio": length / median}):
            raise ReferenceDivergenceError(
                f"{tier} reference length {length:.1f} m vs median calibration path "
                f"{median:.1f} m (ratio {length / median:.3f}, tolerance {REF_LENGTH_TOL:.0%})")

    circuit, zones, _ = build_circuit([store.laps[k] for k in calibration["geometry"]],
                                      [store.laps[k] for k in calibration["profile"]],
                                      markers, gaps=GAPS, profile_method=profile_method,
                                      reference_check=length_rule)
    check = {"reference_length_m": circuit.length}
    if checked:
        ratio = circuit.length / median
        check.update(median_path_length_m=median, length_ratio=ratio, tolerance=REF_LENGTH_TOL,
                     passed=length_consistent({"length_ratio": ratio}))
        LOG.info("%s reference length %.1f m vs median path %.1f m", tier, circuit.length, median)
        length_rule(circuit.length)
    return circuit, zones, check


def length_consistent(check: dict) -> bool:
    """False only when a recorded reference length departs from the median calibration path by
    more than REF_LENGTH_TOL, the research tier's rule. A record without a ratio is unchecked."""
    ratio = check.get("length_ratio")
    return ratio is None or bool(abs(float(ratio) - 1.0) <= REF_LENGTH_TOL)


def screened_tracks(calibration, key, tracks):
    """A screened-out lap cannot use its suspect positions even on a recovered map."""
    excluded = calibration.get("position_screen", {}).get("excluded", [])
    if any((row["driver"], row["lap_number"]) == key for row in excluded):
        return {"B": tracks["B"]} if "B" in tracks else {}
    return tracks


def build_tier(tier: Tier, store, teams, markers, *, profile_method: str | None = None) -> Built:
    """Build the circuit reference of one tier. Raises when the tier cannot. `profile_method`
    registers the relaxed tiers' speed-profile laps (None: the research method); the research
    tier always uses its own calibration."""
    if tier == "research":
        calibration = calibration_for(store, teams)
    elif tier == "relaxed":
        calibration = relaxed_calibration(store)
    elif tier == "relaxed_any":
        calibration = any_lap_calibration(store)
    else:
        raise ValueError(f"unknown reference tier {tier!r}")
    notes = []
    if tier != "research" and len(calibration.get("teams", [])) >= MIN_CALIBRATION_TEAMS:
        screened = screen_calibration(store, calibration)
        count = len(screened["position_screen"]["excluded"])
        if count:
            calibration = screened
            if not calibration["profile"]:
                raise ValueError("No speed profile laps remain after position screening.")
            notes.append(m.Reason(code="position_screen", message=(
                f"Excluded {count} calibration laps with suspect positions. "
                "The circuit is approximate. Local positions remain unverified.")))
    retries = len(_MARKER_GROUPS)
    while True:
        try:
            circuit, zones, check = _fit(tier, store, calibration, markers, profile_method)
            break
        except ValueError as error:
            labels = _unplaced_labels(error)
            if labels is None or retries == 0:
                raise
            reduced = _without(markers, labels)
            if all(len(reduced[group]) == len(markers[group]) for group in _MARKER_GROUPS):
                raise
            LOG.info("Dropping markers that cannot be placed on the reference: %s", error)
            markers = reduced
            retries -= 1
    if retries < len(_MARKER_GROUPS):
        notes.append(m.Reason(code="markers_unplaced",
                              message="Some corner markers could not be placed on the circuit."))
    return Built(tier, circuit, zones, calibration, check, notes)


@dataclass(frozen=True)
class TierFailure:
    """A tier that failed on these inputs, as remembered by `first_tier`'s caller."""
    message: str


def inherent_failure(error: BaseException) -> bool:
    """True for a failure the same inputs always give: the data refusing the tier (ValueError,
    including the length rule's ReferenceDivergenceError). Memory, disk and worker errors may
    not recur, so they are never remembered."""
    return isinstance(error, ValueError)


def first_tier(store, teams, markers, *, lookup: Callable | None = None,
               keep: Callable | None = None, failed: Callable | None = None, tiers=TIERS,
               transient: Callable | None = None,
               profile_method: str | None = None):
    """The first tier that yields a reference. `lookup(tier)` may return a stored result, or a
    TierFailure, which skips the tier without building it; `keep(tier, built)` receives each
    newly built one and returns what to use in its place (for example the same reference with
    its published record); `failed(tier, message)` receives each new failure that the same
    inputs would repeat (inherent_failure). Cancellation and the time limit are never treated
    as a tier failure."""
    failures = {}
    for tier in tiers:
        built = lookup(tier) if lookup is not None else None
        if isinstance(built, TierFailure):
            failures[tier] = built.message
            LOG.info("Reference tier %s failed before on these inputs: %s", tier, built.message)
            continue
        if built is None:
            try:
                built = build_tier(tier, store, teams, markers, profile_method=profile_method)
            except Exception as error:  # noqa: BLE001 - the next tier is the fallback
                if is_control(error):
                    raise
                failures[tier] = f"{type(error).__name__}: {error}"
                LOG.warning("Reference tier %s unavailable: %s", tier, error, exc_info=True)
                if failed is not None and inherent_failure(error):
                    failed(tier, failures[tier])
                elif transient is not None and not inherent_failure(error):
                    transient()
                continue
            if keep is not None:
                built = keep(tier, built)
        return built
    raise ReferenceUnavailable(failures)


def reference_tiers(interpolated: bool) -> tuple[Tier, ...]:
    """Reference tiers a session may use. The research tier and its calibration need original
    car-feed and position samples, so merged (interpolated) telemetry starts at `relaxed`; the
    research alignment, target-lap integrity and research measurements follow the research
    reference only, so they are withheld with it."""
    return TIERS[1:] if interpolated else TIERS


def reference_profile_method(interpolated: bool) -> str | None:
    """Registration of the relaxed reference's speed-profile laps: the research method (None)
    for original samples; C, the approximate fallback, for merged telemetry, where D is not run
    (INTERPOLATED_METHODS). Controlled Suzuka 2025 Q comparison (development data): the two
    choices gave the same length and zone bounds within one 5 m grid step."""
    return "C" if interpolated else None


def tier_note(tier: Tier) -> m.Reason | None:
    if tier == "relaxed":
        return m.Reason(code="reference_relaxed",
                        message="Circuit shape built from the laps of all teams.")
    if tier == "relaxed_any":
        return m.Reason(code="reference_relaxed_any",
                        message="Circuit shape built from every lap with position data.")
    return None


def lap_telemetry(session, problems: list | None = None) -> dict:
    """Telemetry of every lap that builds, keyed (driver, lap number). One unreadable row or
    a missing lap number never stops the others; the first of a repeated lap is kept.

    Memory and disk errors stop the preparation: a lap dropped under pressure would change the
    calibration, and a tier failure on these inputs is remembered (first_tier). Errors that
    are not the lap's own data (ValueError, LookupError) are appended to `problems` as
    (key, error type), so the caller keeps nothing built from this session beyond the process."""
    tels = {}
    for _, lap in session.laps.iterrows():
        key = None
        try:
            key = (str(lap["Driver"]), int(lap["LapNumber"]))
            if key not in tels and series.has_telemetry(session, lap):
                tels[key] = lap_telemetry_from_fastf1(lap, allow_missing_position=True)
        except (MemoryError, OSError):
            raise
        except Exception as error:  # noqa: BLE001 - this lap simply has no telemetry
            if is_control(error):
                raise
            if problems is not None and not isinstance(error, (ValueError, LookupError)):
                problems.append((key, type(error).__name__))
            LOG.debug("No telemetry for one lap", exc_info=True)
    return tels


def prepare_session_laps(session, problems: list | None = None):
    """Clean all car feeds. Only laps with position observations enter research eligibility.
    `problems` receives laps lost to unexpected errors (lap_telemetry)."""
    raw = lap_telemetry(session, problems)
    positioned = {key: tel for key, tel in raw.items() if tel.raw.pos_t.size}
    store = prepare_laps(positioned)
    car_only_audit = []
    for (driver, number), tel in raw.items():
        if tel.raw.pos_t.size:
            continue
        key = (driver, number)
        cleaned, mask, audit = clean_lap(tel)
        store.raw[key] = tel
        store.masks[key] = mask
        car_only_audit.append(dict(driver=driver, lap_number=number, **audit))
        if cleaned is not None:
            store.laps[key] = cleaned
    if car_only_audit:
        store.cleaning = pd.concat([store.cleaning, pd.DataFrame(car_only_audit)], ignore_index=True)
    return store


# ------------------------------------------------------------------ distance alignment
Alignment = Literal["research", "approximate", "speed_scaled", "unavailable"]


def usable(track) -> bool:
    """A registration that can carry a distance axis: finite times, stations and start."""
    return bool(len(track.t) >= 2 and np.isfinite(track.t).all()
                and np.isfinite(track.sigma).all() and np.isfinite(track.t_start))


# Merged, interpolated telemetry (apex.trackside.tracinginsights) keeps only the registrations
# its alignment tiers can use: C (approximate) and B (speed-scaled). D, the research method,
# and E-path are calibrated on original position samples, so they are not run there.
INTERPOLATED_METHODS = ("B", "C")


def role_tracks(tel, circuit, cfg=DEFAULT_CONFIG, methods=METHODS, *, transient=None) -> dict:
    """Every registration method in `methods` that works for the lap. Each is tried on its
    own, so a method that cannot run (a missing anchor, a degenerate fit) removes only itself."""
    tracks = {}
    methods = methods if tel.raw.pos_t.size else ("B",)
    for method in methods:
        try:
            track = register(tel, circuit.ref, circuit.lines, method, cfg)
        except Exception as error:  # noqa: BLE001 - the other methods may still work
            if is_control(error):
                raise
            if transient is not None and not isinstance(error, (ValueError, LookupError)):
                transient()
            LOG.info("Registration %s unavailable for %s: %s", method, tel.label, error)
            continue
        if usable(track):
            tracks[method] = track
    return tracks


def method_stations(tel, tracks) -> dict:
    """Station of every retained car sample under each method. A method without a registration
    is all NaN: the measurement code then reads it as unsupported, never as a value."""
    return {method: (car_stations(tracks[method], tel, DEFAULT_CONFIG.lag) if method in tracks
                     else np.full(len(tel.car_t), np.nan)) for method in METHODS}


def monotone_inside(track, anchors) -> bool:
    """Whether the station strictly increases over the lap: the test of
    apex.comparison.analysis.monotone_within_lap, which has no tolerance. The lap end is open
    when the lap has no recorded end."""
    inside = track.t >= anchors.t_start
    if np.isfinite(anchors.t_end):
        inside &= track.t <= anchors.t_end
    sigma = track.sigma[inside]
    return bool(len(sigma) > 1 and np.all(np.diff(sigma) > 0))


def role_failures(tel, tracks, circuit) -> list[str]:
    """Why the research path cannot vouch for one lap: its own part of the blocking checks of
    apex.corners.atlas.consistency_report. They are written per lap so a failure can be
    attributed to one role (the pair report compares the two laps)."""
    a, meta = tel.raw.anchors, tel.meta
    out = []
    sectors = [meta.get(f"sector{i}_ms") for i in (1, 2, 3)]
    if (meta.get("lap_time_ms") is None or any(x is None for x in sectors)
            or sum(sectors) != meta["lap_time_ms"]):
        out.append("sector times do not sum to the lap time")
    if not a.t_start < a.t_s1 < a.t_s2 < a.t_end:
        out.append("timing events are missing or out of order")
    track = tracks.get(PRIMARY_METHOD)
    if track is None:
        return [*out, f"method {PRIMARY_METHOD} did not register"]
    if not monotone_inside(track, a):
        out.append(f"method {PRIMARY_METHOD} is not monotone over the lap")
    lines = circuit.lines
    for name, station, t in (("S1", lines.s1, a.t_s1), ("S2", lines.s2, a.t_s2),
                             ("finish", lines.length, a.t_end)):
        # A line the registration does not cover cannot be evaluated; it is not a failure.
        if np.isfinite(t) and track.covers(station):
            error_ms = 1e3 * (float(track.time_at(np.array([station]))[0]) - t)
            if abs(error_ms) >= _CHECKPOINT_TOL_MS:
                out.append(f"method {PRIMARY_METHOD} misses the official {name} by "
                           f"{error_ms:+.1f} ms")
    return out


def pair_check(tel, tracks, built) -> tuple[bool, list]:
    """The research pair consistency report of two laps. (passed, notes): a blocking failure
    or an error fails it; partial coverage is only noted."""
    circuit = built.circuit
    try:
        pair = analyse_pair(tel["A"], tel["B"], circuit, built.zones, gaps=GAPS, partial=True,
                            registered_tracks=tracks)
        cov = coverage_table(pair, circuit.length)
        cons = monotone_within_lap(
            mark_unevaluable(consistency_report(pair, built.zones, circuit.length), cov), pair)
    except Exception as error:  # noqa: BLE001 - the laps then fall back to approximate
        if is_control(error):
            raise
        LOG.warning("Research consistency check could not run", exc_info=True)
        return False, []
    block, local = split_consistency(cons)
    notes = []
    if len(local) or (cov.missing_start_m > 0).any() or (cov.missing_end_m > 0).any():
        notes.append(m.Reason(code="partial_coverage",
                              message="Some corner coverage is unavailable."))
    if len(block):
        LOG.info("Research consistency failed: %s", "; ".join(block.check))
    return len(block) == 0, notes


@dataclass
class RoleInput:
    """One role's cleaned lap, its working registrations and whether the research store holds
    it (alignment-eligible). `tel` is None when the lap has no usable telemetry."""
    tel: object | None
    tracks: dict
    in_store: bool = False


@dataclass
class Assignment:
    tiers: dict                    # role -> Alignment
    published: dict                # role -> the StationTrack behind the distance axis, or None
    reasons: list = field(default_factory=list)


def _target_failed(role, target) -> bool:
    try:
        return target_check(target(role)).outcome == "fail"
    except Exception as error:  # noqa: BLE001 - an unassessable lap is not a failed one
        if is_control(error):
            raise
        LOG.info("Position integrity could not be assessed for role %s", role, exc_info=True)
        return False


def _research_roles(inputs, built, target, reasons) -> set:
    """The roles that stay on the research path.

    Two candidate laps are judged by the research pair report, as before. When it fails, the
    laps' own checks (`role_failures`) say which of them it is: only those are downgraded, and
    both are when the failure cannot be attributed. A lone candidate is judged by its own
    checks. Target-lap position integrity then applies to each remaining lap."""
    if built.tier != "research":
        return set()
    candidates = [role for role, x in inputs.items()
                  if x.in_store and x.tel is not None and set(x.tracks) == set(METHODS)]
    failing = {}
    if len(candidates) == 2:
        passed, notes = pair_check({r: inputs[r].tel for r in candidates},
                                   {r: inputs[r].tracks for r in candidates}, built)
        reasons.extend(notes)
        if not passed:
            failing = {r: role_failures(inputs[r].tel, inputs[r].tracks, built.circuit)
                       for r in candidates}
            if not any(failing.values()):
                failing = {r: ["the pair report failed"] for r in candidates}
    else:
        failing = {r: role_failures(inputs[r].tel, inputs[r].tracks, built.circuit)
                   for r in candidates}
    for role, why in failing.items():
        if why:
            LOG.info("Role %s leaves the research path: %s", role, "; ".join(why))
    survivors = [r for r in candidates if not failing.get(r)]
    return {role for role in survivors if not _target_failed(role, target)}


def _fallback(x: RoleInput):
    if x.tel is None:
        return "unavailable", None
    anchors = x.tel.raw.anchors
    c = x.tracks.get("C")
    if c is not None and monotone_inside(c, anchors):
        return "approximate", c
    b = x.tracks.get("B")
    if b is not None and np.isfinite([anchors.t_start, anchors.t_end]).all():
        return "speed_scaled", b
    return "unavailable", None


_ALIGNMENT_NOTES = {
    "approximate": "Distance for role {role} is approximate.",
    "speed_scaled": "Distance for role {role} is estimated from speed only.",
    "unavailable": "Distance alignment is unavailable for role {role}.",
}


def assign(inputs: dict, built: Built, target: Callable) -> Assignment:
    """Choose each role's alignment tier. `target(role)` returns that lap's position-integrity
    record (apex.integrity.target) and is only called for a lap that otherwise stays on the
    research path."""
    reasons = []
    research = _research_roles(inputs, built, target, reasons)
    tiers, published = {}, {}
    for role, x in inputs.items():
        if role in research:
            tiers[role], published[role] = "research", x.tracks[PRIMARY_METHOD]
            continue
        tier, track = _fallback(x)
        tiers[role], published[role] = tier, track
        reasons.append(m.Reason(code=f"alignment_{tier}_{role}",
                                message=_ALIGNMENT_NOTES[tier].format(role=role)))
    return Assignment(tiers, published, reasons)


@dataclass
class Registration:
    """The outcome of aligning the selected laps: the frames with stations where a role has
    them, each role's tier, and what later stages need (cleaned laps, every working
    registration, the registration behind each distance axis)."""
    alignment: dict
    frames: dict
    reasons: list
    keys: dict
    tel: dict
    tracks: dict
    published: dict
