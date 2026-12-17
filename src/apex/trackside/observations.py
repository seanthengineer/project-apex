"""Serialize corner observations for Trackside and estimate zone times.

Trackside shows approximate values with their level instead of withholding them. A value that
the research gate qualified (eligibility supported or conditional, both laps on the research
alignment path) is `measured`; any other present value is `exploratory` and says so.
Measurements whose car-feed samples were removed or bridged stay `unavailable`, and a
direction that does not hold under every alignment method is never shown as a direction.

Zone time is a different kind of quantity: an estimate from registered positions, never a
measurement and never an official split (see `zone_times`).
"""
import logging
import math

import numpy as np
import pandas as pd

from apex.comparison.analysis import GAPS
from apex.corner_analysis.downstream import lap_speeds, pair_speeds, qualify_lap_speeds
from apex.corner_analysis.phases import QUANTITY, LapPhases, lap_table, pair_comparisons, qualify_lap
from apex.corners.gaps import removed_between
from apex.corners.registration import METHODS, PRIMARY_METHOD

from .jobs import is_control
from .models import Measurement, Observations, Reason, Samples
from .spatial import INTERPOLATED_METHODS

LOG = logging.getLogger(__name__)

ZONE_TIME_RESOLUTION_MS = 10.0
ZONE_TIME_LIMITATION = ("Estimated from aligned positions at the zone boundaries; "
                        "not an official timing split.")
APPROXIMATE = "Approximate."
ELIGIBLE = ("supported", "conditional")
DERIVED_RESOLUTIONS = {"peak_decel_g": 0.1, "exit_accel_ms2": 0.1}
MEMBER_METHODS = {"research": PRIMARY_METHOD, "approximate": "C", "speed_scaled": "B"}
# Quantities that depend on when the car feed was actually sampled: event locations (each
# bracketed by the samples either side of a state change), the peak deceleration (a
# sample-to-sample derivative) and the entry maximum speed (the highest sample up to the
# deceleration-onset sample). Merged, interpolated telemetry puts extra rows between the
# original samples and fills them in, so these lose their meaning there and are withheld.
# Controlled Suzuka 2025 Q comparison (development data: 98 laps, 6 zones, one reference,
# method C, merged rows against the original samples of the same laps): event locations moved
# by a median of 1.5-4.7 m (p95 up to 13 m, max 296 m) with brackets about half as wide (false
# precision); peak deceleration by more than 0.1 g in 33% of zones; entry maximum speed by more
# than 2 km/h in 8.6% (max 28 km/h). Speeds at reference stations and downstream, gears, the
# minimum speed and the exit acceleration exceeded their resolution in at most 1.2%.
SAMPLE_TIMED = frozenset({"lift", "brake_on", "decel_onset", "min_speed", "pickup",
                          "full_throttle", "peak_decel_g", "entry_speed_max_kmh"})
# Merged rows sit closer together than the original car feed, so the 0.6 s cadence rule cannot
# see a gap in it: on the same comparison 1.2% of station speeds and 5.9% of approach gears
# were read where the original samples refuse a value. Such values stay exploratory and say so.
MERGED_LIMITATION = "Merged telemetry: gaps in the original car feed cannot be seen."
# Zone times on merged telemetry, same controlled comparison: a zone time differed from the
# original-sample one by a median of 6.7 ms (p95 23 ms); across 19,716 pairs of laps in a zone,
# the difference between two laps differed by a median of 9.6 ms (p95 31 ms, max 82.5 ms), and
# 5.1% of 10-20 ms differences and 3.5% of 20-30 ms ones pointed the other way (under 0.1% from
# 50 ms). The 10 ms display step is not this resolving power; the values say so.
MERGED_ZONE_TIME = ("Merged telemetry: can differ from the original samples by about 23 ms "
                    "(95th percentile, development data).")
MERGED_ZONE_DIFFERENCE = ("Merged telemetry: a difference between two laps can differ by about "
                          "31 ms (95th percentile, development data); smaller differences may "
                          "change size or direction.")
# Owner decision (16 Dec 2026): on merged telemetry a zone-time difference under 50 ms is not
# shown. A conservative display rule from the same development comparison (under 0.1% of
# differences from 50 ms changed sign), not a validated resolving power; original FastF1
# samples keep the research display step.
MERGED_PAIR_DISPLAY_MS = 50.0
MERGED_DISPLAY_RULE = ("Merged telemetry: differences under 50 ms are not shown (a conservative "
                       "display rule from development data, not a validated threshold).")
WITHIN_RESOLUTION = "No resolved difference."


def _num(value):
    return None if value is None or pd.isna(value) or not np.isfinite(value) else float(value)


def _snap(value, resolution, direction=0):
    """Round to a multiple of the quantity resolution: to the nearest (direction 0), or
    outward for the ends of a range so it is never narrower than the data. A quantity without
    a resolution is unchanged."""
    if value is None or not resolution:
        return value
    scaled = value / resolution
    scaled = (math.floor(scaled + 0.5) if direction == 0 else
              math.floor(scaled) if direction < 0 else math.ceil(scaled))
    return float(scaled * resolution) + 0.0


def serialize(row, scope, provenance, exit_m=None, *, research=True, method=PRIMARY_METHOD,
              point_delta=True, interpolated=False):
    """One measurement record. `research` is False when the lap (or either lap of a pair) is
    not on the research alignment path: its values are then at most exploratory.
    `interpolated` marks merged telemetry without original samples: SAMPLE_TIMED quantities
    are then unavailable and only the registrations that ran are reported."""
    quantity = row.get("quantity", "speed_at_station")
    if interpolated and quantity in SAMPLE_TIMED:
        row = {k: v for k, v in row.items() if k in ("quantity", "unit", "spatial_step_m",
                                                     "d_m", "observation")}
        row["measurement_status"] = "original_samples_required"
    spec = QUANTITY.get(quantity)
    unit = row.get("unit", spec.unit if spec else "km/h")
    derived = row.get("observation") == "derived" and quantity in DERIVED_RESOLUTIONS
    status = row.get("measurement_status")
    bad = status == "disqualified" or (status == "not_applicable" and not derived)
    resolution = DERIVED_RESOLUTIONS[quantity] if derived else (spec.resolution if spec else 2.0)
    eligible = row.get("eligibility") in ELIGIBLE and not derived
    offset = _num(row.get("d_m"))
    member = scope in {"A", "B"}
    kind = "sampling" if member else "envelope"
    notes = []
    methods = {}
    if member:
        if method == PRIMARY_METHOD:
            value = _num(row.get("value"))
            lo, hi = (_num(row.get(k)) for k in ("support_low", "support_high"))
        else:
            value = _num(row.get(f"value_{method}"))
            lo, hi = (_num(row.get(f"{bound}_{method}")) for bound in ("low", "high"))
        admitted = not bad and value is not None
        level = "unavailable" if not admitted else "measured" if eligible else "exploratory"
        if admitted:
            methods = {m: _num(row.get(f"value_{m}")) for m in METHODS}
            if method != PRIMARY_METHOD:
                kind = "sampling"
            elif row.get("support_method") == "method_spread":
                kind = "method"
            elif row.get("support_method") not in (None, "", "sampling"):
                kind = "envelope"
        if level == "exploratory":
            notes.append(APPROXIMATE)
            if derived:
                notes.append("Derived from speed samples.")
    else:
        cmp = row.get("comparison")
        value = _num(row.get("delta_kmh" if offset is not None else "delta"))
        lo, hi = (_num(row.get(k)) for k in ("delta_low", "delta_high"))
        paired = any(_num(row.get(f"delta_{m}")) is not None for m in METHODS)
        paired = paired or any(x is not None for x in (value, lo, hi))
        if bad or not paired:
            level = "unavailable"
        elif cmp == "within_resolution":
            level, value = "measured", None
            if lo is None or hi is None or not lo <= 0 <= hi:
                lo = hi = None
            notes.append("No resolved difference.")
        elif cmp == "reversed":
            level, value = "exploratory", None
            notes.append("Direction differs between alignment methods.")
        elif cmp == "robust" and eligible:
            level = "measured"
            methods = {m: _num(row.get(f"delta_{m}")) for m in METHODS}
        else:
            level = "exploratory"
    if not member and not point_delta:
        value, methods = None, {}
        if lo is not None and hi is not None and level != "unavailable":
            notes.append("Range compares matching alignment methods.")
        elif level != "unavailable" and cmp not in ("within_resolution", "reversed"):
            level = "unavailable"
    if level == "measured" and not research:
        level = "exploratory"
        methods = methods if member else {}
        notes.append(APPROXIMATE)
    if level == "unavailable":
        value = lo = hi = None
        methods = {}
        notes = []
    if lo is None or hi is None:
        lo = hi = None
        kind = None
    if interpolated:
        methods = {k: v for k, v in methods.items() if k in INTERPOLATED_METHODS}
        if level != "unavailable":
            notes.append(MERGED_LIMITATION)
    # Plain notes come first; the research gate's own wording follows as detail.
    limitations = [str(v) for k in ("material", "notes", "checks") if
                   (v := row.get(k)) is not None and pd.notna(v) and v]
    missing = [] if level != "unavailable" else [
        str(row.get("measurement_status") or "measurement_unavailable")]
    return Measurement(
        quantity=quantity, label=spec.label if spec else "Downstream speed",
        phase=spec.phase if spec else "straight", scope=scope, unit=unit,
        value=_snap(value, resolution), range_low=_snap(lo, resolution, -1),
        range_high=_snap(hi, resolution, 1), range_kind=kind,
        per_method={k: _snap(v, resolution) for k, v in methods.items()},
        resolution=resolution,
        samples=Samples(n_a=1 if scope in ("A", "pair") else None,
                        n_b=1 if scope in ("B", "pair") else None,
                        spatial_step_m=_num(row.get("spatial_step_m"))),
        missing=missing, evidence_level=level, limitations=notes + limitations,
        provenance=provenance, offset_m=offset,
        station_m=exit_m + offset if exit_m is not None and offset is not None else None)


def _by_zone(zones, evaluate, failures, kind):
    try:
        return [evaluate(zones)]
    except Exception as error:  # noqa: BLE001 - check each zone in isolation after a batch failure
        if is_control(error):
            raise
        LOG.warning("Batch %s measurements failed, retrying per zone", kind, exc_info=True)
    results = []
    for zone in zones:
        try:
            results.append(evaluate([zone]))
        except Exception as error:  # noqa: BLE001 - other zones and measurements are independent
            if is_control(error):
                raise
            LOG.warning("%s measurements unavailable in zone %s", kind, zone.zone_id, exc_info=True)
            failures.setdefault(zone.zone_id, set()).add(kind)
    return results


def measurements(bundle, key, tel, stations, target, session_id, *, research=True):
    """Phase and downstream records of one lap. `research` is True only for a lap on the
    research alignment path: the reference check and calibration are then supplied to the
    gate. Without them (or without `target`) the gate marks those checks not assessed, so the
    lap's eligibility cannot reach supported or conditional."""
    check = bundle.check if research else None
    calibration = bundle.calibration if research else None
    def phase(zones):
        return qualify_lap(lap_table(tel, stations, zones), zones, key, session_id,
                           target=target, ref_check=check, calibration=calibration)

    def straight(zones):
        readings = lap_speeds(tel, stations, zones)
        return (qualify_lap_speeds(readings, key, session_id, ref_check=check, target=target)
                if len(readings) else (pd.DataFrame(), {}))

    failures = {}
    phases = _by_zone(bundle.zones, phase, failures, "corner")
    if len(phases) == 1:
        phase_records = phases[0]
    else:
        phase_records = LapPhases(
            key, pd.concat([p.table for p in phases], ignore_index=True) if phases else pd.DataFrame(),
            {k: v for p in phases for k, v in p.measurements.items()},
            pd.concat([p.records for p in phases], ignore_index=True) if phases else pd.DataFrame())
    speeds = _by_zone(bundle.zones, straight, failures, "downstream")
    table = pd.concat([t for t, _ in speeds], ignore_index=True) if speeds else pd.DataFrame()
    return phase_records, table, {k: v for _, rows in speeds for k, v in rows.items()}, failures


# ------------------------------------------------------------------ zone time
def _crossing(t, s, removed, x, max_dt):
    """Time (s) at which the lap passes station x, or None.

    A retained sample at exactly x is used as it is. Otherwise x must be bracketed by exactly
    one pair of ADJACENT retained samples, with nothing removed between them and at most
    `max_dt` apart, and the time is interpolated linearly in station between them. Unknown
    stations, several brackets (a station history that goes back) or a bracket across a gap
    all give None; nothing is bridged or extrapolated."""
    hit = np.flatnonzero(s == x)
    low, high = s[:-1], s[1:]
    finite = np.isfinite(low) & np.isfinite(high)
    forward = finite & (low < x) & (x < high)
    backward = finite & (high < x) & (x < low)
    if hit.size:
        return float(t[hit[0]]) if hit.size == 1 and not (forward | backward).any() else None
    found = np.flatnonzero(forward)
    if found.size != 1 or backward.any():
        return None
    k = int(found[0])
    if removed[k] or t[k + 1] - t[k] > max_dt + 1e-12:
        return None
    return float(t[k] + (x - low[k]) / (high[k] - low[k]) * (t[k + 1] - t[k]))


def zone_times(tel, stations, zones) -> dict:
    """{zone_id: milliseconds or None}: the time a lap takes from the start to the end of each
    zone, t(zone end) - t(zone start), from the lap's retained car samples and their registered
    stations. Both boundaries must be crossed within a retained interval (`_crossing`, with
    the 600 ms cadence limit of the gap-aware rules); otherwise the zone has no time for this
    lap. This is an estimate from a model alignment, not an official split."""
    t = np.asarray(tel.car_t, dtype=float)
    s = np.asarray(stations, dtype=float)
    removed = removed_between(tel)
    out = {}
    for zone in zones:
        begin = _crossing(t, s, removed, float(zone.start_m), GAPS.max_dt_s)
        end = _crossing(t, s, removed, float(zone.end_m), GAPS.max_dt_s)
        ok = begin is not None and end is not None and end > begin
        out[zone.zone_id] = 1e3 * (end - begin) if ok else None
    return out


def corner_time(comp, values, interpolated=False) -> list:
    """Zone-time estimates by role, with a descriptive A - B estimate for a common method.

    The numerical display step does not establish resolving power for local time differences.
    `interpolated`: merged telemetry, where each present estimate carries MERGED_LIMITATION and
    its measured sensitivity (MERGED_ZONE_TIME, MERGED_ZONE_DIFFERENCE); values are unchanged.
    """
    a, b = values.get("A"), values.get("B")
    mixed = a is not None and b is not None and comp.alignment["A"] != comp.alignment["B"]
    scoped = {"A": a, "B": b, "pair": None if a is None or b is None or mixed else a - b}
    items = []
    for scope, value in scoped.items():
        rounded = _snap(value, ZONE_TIME_RESOLUTION_MS)
        present = value is not None
        limitations = [ZONE_TIME_LIMITATION] if present else []
        missing = [] if present else ["corner_time_unavailable"]
        if scope == "pair" and mixed:
            missing = ["mixed_alignment"]
            limitations = ["Zone times use different alignment methods."]
        elif scope == "pair" and value is not None and abs(value) < ZONE_TIME_RESOLUTION_MS:
            rounded = None
            limitations += [WITHIN_RESOLUTION, "Difference is below the display step."]
        if (interpolated and scope == "pair" and value is not None and not mixed
                and abs(value) < MERGED_PAIR_DISPLAY_MS):
            rounded = None
            if WITHIN_RESOLUTION not in limitations:
                limitations.append(WITHIN_RESOLUTION)
            limitations.append(MERGED_DISPLAY_RULE)
        if interpolated and present:
            limitations += [MERGED_LIMITATION,
                            MERGED_ZONE_DIFFERENCE if scope == "pair" else MERGED_ZONE_TIME]
        items.append(Measurement(
            quantity="corner_time", label="Zone time (approximate)", phase="corner",
            scope=scope, unit="ms", value=rounded,
            resolution=ZONE_TIME_RESOLUTION_MS,
            samples=Samples(n_a=1 if scope in ("A", "pair") else None,
                            n_b=1 if scope in ("B", "pair") else None),
            missing=missing, evidence_level="exploratory" if present else "unavailable",
            limitations=limitations, provenance=comp.provenance))
    return items


def _withheld_corner_time(comp):
    return Measurement(quantity="corner_time", label="Zone time (approximate)", phase="corner",
                       scope="pair", unit="ms", missing=["corner_time_unavailable"],
                       evidence_level="unavailable", provenance=comp.provenance)


# ------------------------------------------------------------------ one zone
def _zone_pair(comp, zone, reasons, kind, compute):
    try:
        return compute()
    except Exception as error:  # noqa: BLE001 - individual readings remain available
        if is_control(error):
            raise
        LOG.warning("Zone %s %s comparison unavailable for %s", zone.zone_id, kind,
                    comp.comparison_id, exc_info=True)
        reasons.append(Reason(code=f"{kind}_pair_unavailable",
                              message=f"{kind.capitalize()} comparison is unavailable here."))
        return pd.DataFrame()


def _zone_measurements(comp, zone, records, targets, research, exit_m, reasons,
                       interpolated=False):
    roles = [role for role in ("A", "B") if role in records]
    phase = {role: records[role][0].records for role in roles}
    down = {role: records[role][1] for role in roles}
    flags = {role: research.get(role, True) for role in roles}
    failed = {role: records[role][3].get(zone.zone_id, set()) for role in roles}
    for role, kinds in failed.items():
        reasons.extend(Reason(code=f"{kind}_unavailable_{role}",
                              message=f"{kind.capitalize()} measurements for role {role} are unavailable here.")
                       for kind in sorted(kinds))
    if len(roles) == 2:
        a, b = records["A"], records["B"]

        def mine(ms):
            return {k: v for k, v in ms.items() if k[0] == zone.zone_id}

        if all("corner" not in kinds for kinds in failed.values()):
            phase["pair"] = _zone_pair(comp, zone, reasons, "corner", lambda: pair_comparisons(
                a[0], b[0], [zone], target_a=targets.get("A"), target_b=targets.get("B")))
        if all("downstream" not in kinds for kinds in failed.values()):
            down["pair"] = _zone_pair(comp, zone, reasons, "downstream", lambda: pair_speeds(
                mine(a[2]), mine(b[2]), a[0].key, b[0].key, target_a=targets.get("A"),
                target_b=targets.get("B"), recs_a=a[1], recs_b=b[1]))
        flags["pair"] = flags["A"] and flags["B"]

    selected = {role: MEMBER_METHODS.get(comp.alignment.get(role), PRIMARY_METHOD) for role in roles}
    def by_zone(tables):
        return [serialize(row, scope, comp.provenance, exit_m, research=flags.get(scope, True),
                          method=selected.get(scope, PRIMARY_METHOD),
                          point_delta=all(method == PRIMARY_METHOD for method in selected.values()),
                          interpolated=interpolated)
                for scope, table in tables.items() if "zone_id" in table
                for row in table.loc[table.zone_id.eq(zone.zone_id)].to_dict("records")]

    return by_zone(phase), by_zone(down)


def build(comp, bundle, records, targets, zone_flags, *, zone_times=None, research=None,
          role_reasons=(), interpolated=False):
    """The observation record of every zone. A failure inside one zone leaves that zone with
    only its zone time and one short reason; other zones are untouched.

    records     {role: (phases, downstream records, downstream measurements, zone failures)}
    zone_times  {role: {zone_id: ms or None}}; None keeps the zone time withheld
    research    {role: True when the lap is on the research alignment path}
    role_reasons  notes added to every zone (a role without alignment, for example)
    interpolated  merged telemetry without original samples (see `serialize`)"""
    research = research or {}
    for zone in bundle.zones:
        reasons = list(role_reasons)
        try:
            obs, down = _zone_measurements(comp, zone, records, targets, research,
                                           _num(zone.exit_ref_m), reasons, interpolated)
        except Exception as error:  # noqa: BLE001 - isolate the zone
            if is_control(error):
                raise
            LOG.warning("Zone %s measurements unavailable for %s", zone.zone_id,
                        comp.comparison_id, exc_info=True)
            obs, down = [], []
            reasons.append(Reason(code="zone_unavailable",
                                  message="Measurements for this zone are unavailable."))
        if zone_times is None:
            obs.append(_withheld_corner_time(comp))
        else:
            obs += corner_time(comp, {role: times.get(zone.zone_id)
                                      for role, times in zone_times.items()}, interpolated)
        reasons += [Reason(code="flag_context", message=s) for s in zone_flags.get(zone.zone_id, [])]
        yield Observations(comparison_id=comp.comparison_id, reference_id=comp.reference_id,
                           zone_id=zone.zone_id, observations=obs, downstream=down,
                           reasons=reasons)
