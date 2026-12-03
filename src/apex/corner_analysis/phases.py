"""Per-lap corner-phase measurements (M09.3; protocol sections B, C and D.1-D.2).

One lap, one circuit reference and its zones, and the lap's registered stations under every
registration method (B, C, D, E-path) give a per-method table (`lap_table`): the M05
gap-aware zone descriptors (apex.corners.descriptors.lap_zone_table, GapPolicy 0.6 s) plus
speeds and gears read at the zone's reference stations. Nothing is redefined here.

Station reads (`reader`)
  "m07"  apex.comparison.analysis.speed_on / state_on with the 0.6 s cadence rule: the M09
         rule (protocol B) and the M07 corner table
  "m05"  the M05 published reads (no cadence rule; exit and zone-end speeds from the
         descriptor table): historical regression only

Every quantity of every zone becomes a contracts.Measurement with all four method readings
(value, sampling bracket, event identity = the bracketing sample times) and is qualified by
the frozen M09.2 evidence gate. Missing data, method disagreement, an event found at
different samples by different methods, and unreliable telemetry all become explicit
qualification outcomes; no value is invented. A minimum-speed location is not an apex.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from apex.comparison.analysis import GAPS, MIN_PHASE_LAPS, SPEED_RESOLUTION_KMH, speed_on, state_on
from apex.corner_analysis.contracts import (
    ANALYSIS_VERSION,
    PROTOCOL_VERSION,
    USE_CLASS,
    Measurement,
    MeasurementKey,
    MethodReading,
)
from apex.corner_analysis.evidence_gate import (
    qualify_comparison,
    qualify_measurement,
    record,
)
from apex.corners.descriptors import EventThresholds, lap_zone_table
from apex.corners.gaps import GapPolicy, removed_between
from apex.corners.registration import METHODS, PRIMARY_METHOD
from apex.corners.telemetry import G0
from apex.evidence.measurement import FLAG_PREFIX
from apex.evidence.model import Check, ClaimClass

NO_CADENCE = GapPolicy(max_dt_s=np.inf)        # M05 station reads (regression only)
OBSERVED = ("observed", "widened")              # event supports that locate an event


@dataclass(frozen=True)
class Quantity:
    name: str           # M09 id (the M05 descriptor name where one exists)
    phase: str          # approach, braking, minimum, recovery, exit, straight
    label: str
    use: str            # evidence use; "" = derived, no evidence use (protocol D.6)
    unit: str
    kind: str           # station, speed, max_speed, min_speed, gear, derived
    resolution: float = 0.0


QUANTITIES = (
    Quantity("approach_ref_speed_kmh", "approach", "approach speed at reference entry",
             "speed_at_station", "km/h", "speed", SPEED_RESOLUTION_KMH),
    Quantity("entry_speed_max_kmh", "approach", "highest sampled speed before deceleration",
             "speed_at_station", "km/h", "max_speed", SPEED_RESOLUTION_KMH),
    Quantity("approach_ref_gear", "approach", "gear at reference entry", "gear_at_station",
             "gear", "gear"),
    Quantity("lift", "braking", "final lift", "event_location", "m", "station"),
    Quantity("brake_on", "braking", "braking onset (brake on)", "event_location", "m",
             "station"),
    Quantity("decel_onset", "braking", "deceleration onset (lift or brake)", "event_location",
             "m", "station"),
    Quantity("peak_decel_g", "braking", "peak deceleration", "", "g", "derived"),
    Quantity("min_speed_kmh", "minimum", "minimum sampled speed", "minimum_speed", "km/h",
             "min_speed", SPEED_RESOLUTION_KMH),
    Quantity("min_speed", "minimum", "minimum-speed location", "event_location", "m",
             "station"),
    Quantity("gear_at_min", "minimum", "gear at minimum speed", "gear_at_station", "gear",
             "gear"),
    Quantity("pickup", "recovery", "throttle pickup", "event_location", "m", "station"),
    Quantity("full_throttle", "recovery", "full-throttle recovery", "event_location", "m",
             "station"),
    Quantity("exit_accel_ms2", "recovery", "exit acceleration (1 s after the minimum)", "",
             "m/s2", "derived"),
    Quantity("exit_ref_speed_kmh", "exit", "speed at reference exit", "speed_at_station",
             "km/h", "speed", SPEED_RESOLUTION_KMH),
    Quantity("end_speed_kmh", "straight", "speed at zone end", "speed_at_station", "km/h",
             "speed", SPEED_RESOLUTION_KMH),
)
QUANTITY = {q.name: q for q in QUANTITIES}
# reference station each station-read quantity depends on (phase support, protocol B)
REF_STATION = {"approach_ref_speed_kmh": "entry", "approach_ref_gear": "entry",
               "exit_ref_speed_kmh": "exit"}


# ------------------------------------------------------------------ per-method table
def lap_table(tel, stations: dict, zones, *, reader: str = "m07",
              thr: EventThresholds = EventThresholds(), gaps: GapPolicy = GAPS) -> pd.DataFrame:
    """One row per (method, zone): gap-aware descriptors plus reference-station reads."""
    if reader not in ("m07", "m05"):
        raise ValueError("reader must be 'm07' or 'm05'")
    sgaps = gaps if reader == "m07" else NO_CADENCE
    rows = []
    for m in METHODS:
        st = stations[m]
        d = lap_zone_table(tel, st, zones, thr, gaps=gaps)
        d.insert(0, "method", m)
        reads = {"approach_ref": [z.entry_ref_m for z in zones]}
        if reader == "m07":
            reads |= {"exit_ref": [z.exit_ref_m for z in zones],
                      "end": [z.end_m for z in zones]}
        for name, targets in reads.items():
            vals, sups = [], []
            for x in targets:
                if np.isfinite(x):
                    v, s = speed_on(tel, st, [x], sgaps)
                    vals.append(float(v[0]))
                    sups.append(str(s[0]))
                else:
                    vals.append(np.nan)
                    sups.append("no reference station")
            col = "end_speed" if name == "end" else f"{name}_speed"
            d[f"{col}_kmh"], d[f"{col}_support"] = vals, sups
            d[f"{name}_step_m"] = [_step_at(st, x) for x in targets]
        d["approach_ref_gear"] = [state_on(tel, st, tel.gear, z.entry_ref_m, sgaps)
                                  if np.isfinite(z.entry_ref_m) else np.nan for z in zones]
        d["speed_drop_kmh"] = d["entry_speed_max_kmh"] - d["min_speed_kmh"]
        d["peak_decel_g"] = d["peak_decel_ms2"] / G0
        # local event speed (km/h): mean of the two bracketing retained samples (their times
        # are sample times, so this reads measured values); the minimum-speed location uses
        # the sampled minimum. Used for H2 (amendment M09-A1), never for a verdict.
        t, v = tel.car_t, tel.speed_kmh
        for e in ("lift", "brake_on", "decel_onset", "pickup", "full_throttle"):
            lo, hi = d[f"{e}_t_lo"].to_numpy(float), d[f"{e}_t_hi"].to_numpy(float)
            ok = np.isfinite(lo) & np.isfinite(hi)
            sp = np.full(len(d), np.nan)
            if len(t) and ok.any():
                sp[ok] = 0.5 * (np.interp(lo[ok], t, v) + np.interp(hi[ok], t, v))
            d[f"{e}_speed_kmh"] = sp
        d["min_speed_speed_kmh"] = d["min_speed_kmh"]
        _domain_support(d, tel, st, zones, thr, gaps, mask_accel=reader == "m07")
        rows.append(d)
    return pd.concat(rows, ignore_index=True)


def _step_at(st, x) -> float:
    """Spatial step v * dt at station x (protocol G.1): the reference-metre distance between
    the two retained samples that bracket x. Provenance only; never used for a verdict."""
    s = np.asarray(st, float)
    fin = np.flatnonzero(np.isfinite(s))
    if not np.isfinite(x) or len(fin) < 2:
        return np.nan
    j = int(np.searchsorted(s[fin], x))
    if not 0 < j < len(fin):
        return np.nan
    return float(s[fin[j]] - s[fin[j - 1]])


def _spatial_step(q: Quantity, prim) -> float | None:
    """Spatial step (m) of a measurement under the primary method: the event or minimum
    bracket width for locations, minima and the gear at the minimum, the bracketing-sample
    distance for station reads; None for a window maximum or a derived quantity."""
    if q.kind == "station":
        lo, hi = _f(prim.get(f"{q.name}_lo_m")), _f(prim.get(f"{q.name}_hi_m"))
    elif q.kind == "min_speed" or q.name == "gear_at_min":
        lo, hi = _f(prim.get("min_speed_lo_m")), _f(prim.get("min_speed_hi_m"))
    else:
        col = {"approach_ref_speed_kmh": "approach_ref_step_m", "approach_ref_gear":
               "approach_ref_step_m", "exit_ref_speed_kmh": "exit_ref_step_m",
               "end_speed_kmh": "end_step_m"}.get(q.name)
        return _f(prim.get(col)) if col else None
    return None if lo is None or hi is None else hi - lo


def _domain_support(d: pd.DataFrame, tel, st, zones, thr: EventThresholds, gaps: GapPolicy,
                    *, mask_accel: bool) -> None:
    """Amendment M09-A2 (C.3, F.4), in place on one method's table:
      min_domain_partial  removed samples, or a sample interval over gaps.max_dt_s, inside the
                          minimum-search domain (the true minimum may lie in unobserved data)
      zone_end_gap        the zone end lies in an unobserved interval (a full-throttle sustain
                          'to the zone end' then rests on interpolated time)
      exit_accel_ms2      NaN (support 'bridged') when removed samples lie between the minimum
                          and the 1 s endpoint (M07 reader only; the M05 replay is unchanged)"""
    t = np.asarray(tel.car_t, float)
    s = np.asarray(st, float)
    ra = removed_between(tel)
    zone_end = {z.zone_id: z.end_m for z in zones}
    fin = np.flatnonzero(np.isfinite(s))
    part, zgap, acc = [], [], []
    for r in d.itertuples():
        ok = getattr(r, "status", "") == "ok"
        nrem = _f(getattr(r, "removed_intervals", None)) or 0.0
        mgap = _f(getattr(r, "max_gap_s", None)) or 0.0
        part.append(bool(ok and (nrem > 0 or mgap > gaps.max_dt_s)))
        e = zone_end.get(r.zone_id, np.nan)
        g = False
        if len(fin) > 1 and np.isfinite(e):
            j = int(np.searchsorted(s[fin], e))       # first finite station at/after the end
            ft_hi = _f(getattr(r, "full_throttle_t_hi", None))
            if 0 < j < len(fin) and ft_hi is not None:
                k0, k1 = int(fin[j - 1]), int(fin[j])
                unobs = bool(k1 - k0 > 1 or ra[k0:k1].any() or t[k1] - t[k0] > gaps.max_dt_s)
                # only when the sustain window reaches past the last sample before the end
                g = unobs and ft_hi + thr.sustain_s > t[k0]
        zgap.append(g)
        a = False
        tm = _f(getattr(r, "min_speed_t", None))
        if tm is not None and len(t) > 1:
            im = int(np.searchsorted(t, tm))
            jw = int(np.searchsorted(t, tm + thr.accel_window_s))
            a = bool(ra[im:min(jw, len(ra))].any())
        acc.append(a)
    d["min_domain_partial"] = part
    d["zone_end_gap"] = zgap
    if mask_accel and "exit_accel_ms2" in d:
        bad = np.asarray(acc, bool)
        d.loc[bad, "exit_accel_ms2"] = np.nan
        d.loc[bad, "exit_accel_support"] = "bridged"


# ------------------------------------------------------------------ readings
def _f(x) -> float | None:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return x if np.isfinite(x) else None


def _reading(q: Quantity, m: str, r) -> tuple[MethodReading, str]:
    """(reading, support label) of quantity q under method m from its table row r."""
    if q.kind == "station":
        sup = "observed" if q.name == "min_speed" else str(r.get(f"{q.name}_support", ""))
        if q.name == "min_speed":
            sup = "observed" if r.get("status") == "ok" else str(r.get("status"))
            ident = f"t={r['min_speed_t']:.3f}" if _f(r.get("min_speed_t")) is not None else ""
        else:
            tl, th = _f(r.get(f"{q.name}_t_lo")), _f(r.get(f"{q.name}_t_hi"))
            ident = f"t={tl:.3f}..{th:.3f}" if tl is not None and th is not None else ""
        v, lo, hi = (_f(r.get(f"{q.name}{s}")) for s in ("_m", "_lo_m", "_hi_m"))
        if v is None or lo is None or hi is None or sup not in OBSERVED:
            return MethodReading(m, None, identity=sup), sup
        try:
            return MethodReading(m, v, lo, hi, ident), sup
        except ValueError:                      # a bracket not containing its value
            return MethodReading(m, None, identity="invalid bracket"), "invalid bracket"
    if q.kind == "min_speed":
        v, par = _f(r.get("min_speed_kmh")), _f(r.get("min_speed_parabola_kmh"))
        ident = f"t={r['min_speed_t']:.3f}" if _f(r.get("min_speed_t")) is not None else ""
        if v is None:
            return MethodReading(m, None), str(r.get("status"))
        lo = min(v, par) if par is not None else v
        return MethodReading(m, v, lo, v, ident), "observed"
    if q.kind == "gear":
        v = _f(r.get(q.name))
        ident = (f"t={r['min_speed_t']:.3f}" if q.name == "gear_at_min"
                 and _f(r.get("min_speed_t")) is not None else "")
        return MethodReading(m, v, identity=ident), ("ok" if v is not None else "transition "
                                                                             "or unobserved")
    col_sup = {"approach_ref_speed_kmh": "approach_ref_speed_support",
               "exit_ref_speed_kmh": "exit_ref_speed_support" if "exit_ref_speed_support" in r
               else "exit_ref_support",
               "end_speed_kmh": "end_speed_support"}.get(q.name)
    v = _f(r.get(q.name))
    sup = str(r.get(col_sup, "ok" if v is not None else "unsupported")) if col_sup else \
        ("ok" if v is not None else "unsupported")
    return MethodReading(m, v), sup


def _any(rows: dict | None, col: str) -> bool:
    return bool(rows) and any(bool(r.get(col, False)) for r in rows.values())


def _continuity(q: Quantity, sups: dict, prim, rows: dict | None = None) -> list[Check]:
    """car_feed_continuity from the readers' support labels (M05 gap-aware, M07 station rule),
    plus the amendment M09-A2 domain flags (minimum search domain, zone end)."""
    out = _continuity_base(q, sups, prim)
    src = "apex.corner_analysis.phases (amendment M09-A2)"
    is_min = q.name in ("min_speed_kmh", "min_speed", "gear_at_min")
    if is_min and out[0].outcome == "pass" and _any(rows, "min_domain_partial"):
        out.append(Check(FLAG_PREFIX + "minimum-search domain partly unobserved (removed "
                         "samples or an interval over 0.6 s): the true minimum may lie in "
                         "unobserved data", "pass", "", src))
    if q.name == "full_throttle" and out[0].outcome == "pass" and _any(rows, "zone_end_gap"):
        out.append(Check(FLAG_PREFIX + "zone end lies in unobserved data: a sustain to the "
                         "zone end is not fully observed", "pass", "", src))
    return out


def _continuity_base(q: Quantity, sups: dict, prim) -> list[Check]:
    name, src = "car_feed_continuity", "apex.corners.descriptors (gap-aware) / M07 speed_on"
    labels = set(sups.values())
    if q.kind == "station":
        if labels <= {"observed"}:
            return [Check(name, "pass", "event observed under every method", src)]
        if labels <= set(OBSERVED):
            return [Check(name, "pass", "bracket widened across unobserved data", src),
                    Check(FLAG_PREFIX + "event bracket widened across unobserved data", "pass",
                          ", ".join(f"{m}={s}" for m, s in sups.items()), src)]
        return [Check(name, "not_assessed", ", ".join(f"{m}={s}" for m, s in sups.items()),
                      src)]
    if q.kind in ("min_speed", "gear") and q.name != "approach_ref_gear":
        if prim is None or prim.get("status") != "ok":
            return [Check(name, "not_assessed", "no valid zone samples", src)]
        out = [Check(name, "pass", "minimum sample and neighbours retained", src)]
        if bool(prim.get("min_gap_adjacent")):
            out = [Check(name, "pass", "minimum sample adjacent to removed data", src),
                   Check(FLAG_PREFIX + "minimum-speed sample adjacent to removed or invalid "
                         "data: the true minimum may lie in the unobserved interval", "pass",
                         "", src)]
        return out
    if q.kind == "max_speed":
        g = _f(prim.get("entry_window_gaps")) if prim is not None else None
        if g is None:
            return [Check(name, "not_assessed", "approach window undefined", src)]
        if g > 0:
            return [Check(name, "pass", f"{g:g} removed intervals in the window", src),
                    Check(FLAG_PREFIX + "removed samples inside the approach window", "pass",
                          "", src)]
        return [Check(name, "pass", "approach window fully observed", src)]
    if labels <= {"ok"}:
        return [Check(name, "pass", "time-adjacent retained bracket <= 0.6 s", src)]
    if labels & {"bridged", "cadence"}:
        return [Check(name, "fail", ", ".join(f"{m}={s}" for m, s in sups.items()), src)]
    return [Check(name, "not_assessed", ", ".join(f"{m}={s}" for m, s in sups.items()), src)]


def reference_checks(ref_check: dict | None, calibration: dict | None, q: Quantity,
                     zone_id: int) -> list[Check]:
    """position_reference_integrity from the M07 circuit check; a reference station resting
    on fewer than MIN_PHASE_LAPS calibration laps is not assessed (M07 rule)."""
    name, src = "position_reference_integrity", "apex.comparison.calibration.build_battle_circuit"
    if not ref_check:
        return [Check(name, "not_assessed", "no reference check recorded", src)]
    if not ref_check.get("passed", False):
        return [Check(name, "fail", f"length ratio {ref_check.get('length_ratio')}", src)]
    out = [Check(name, "pass", f"reference length ratio {ref_check['length_ratio']:.4f} "
                 f"(tolerance {ref_check.get('tolerance')})", src)]
    which = REF_STATION.get(q.name)
    sup = (ref_check.get("phase_support") or {}).get(zone_id)
    if which and sup is not None and sup[f"{which}_laps"] < MIN_PHASE_LAPS:
        out = [Check(name, "not_assessed", f"reference {which} station from "
                     f"{sup[f'{which}_laps']} of {sup['laps']} calibration laps", src)]
    if calibration and "position_screen" in calibration:
        out.append(Check("position_reference_screen", "pass", "M08 calibration screen applied",
                         "apex.comparison.calibration.screen_calibration"))
    return out


# ------------------------------------------------------------------ measurements
@dataclass
class LapPhases:
    key: tuple                      # (driver, lap_number)
    table: pd.DataFrame             # lap_table
    measurements: dict              # (zone_id, quantity) -> (Measurement | None, checks, note)
    records: pd.DataFrame           # qualified rows (evidence_gate.record + readings)


def build_measurements(table: pd.DataFrame, zones, key: tuple, session: str, *,
                       ref_check: dict | None = None, calibration: dict | None = None):
    """(zone_id, quantity) -> (Measurement or None, checks, observation)."""
    out = {}
    idx = table.set_index(["method", "zone_id"])
    for z in zones:
        rows = {m: idx.loc[(m, z.zone_id)] for m in METHODS}
        prim = rows[PRIMARY_METHOD]
        for q in QUANTITIES:
            if q.kind == "derived":
                out[(z.zone_id, q.name)] = (None, (), "derived")
                continue
            reads, sups = {}, {}
            for m in METHODS:
                reads[m], sups[m] = _reading(q, m, rows[m])
            if q.kind == "station" and set(sups.values()) == {"absent"}:
                out[(z.zone_id, q.name)] = (None, (), "absent")
                continue
            mk = MeasurementKey(session, key[0], int(key[1]), f"Z{z.zone_id}", q.name)
            meas = Measurement(mk, q.use, q.unit, "reference metres" if q.unit == "m"
                               else f"{q.unit} read on the session reference",
                               tuple(reads[m] for m in METHODS), q.resolution,
                               categorical=q.kind == "gear")
            checks = _continuity(q, sups, prim, rows) + reference_checks(ref_check, calibration, q,
                                                                    z.zone_id)
            obs = "measured" if meas.value is not None else "unsupported"
            out[(z.zone_id, q.name)] = (meas, tuple(checks), obs)
    return out


def _row(q: Quantity, zone, key, obs, meas, rec: dict | None, table_rows: dict) -> dict:
    base: dict = dict(session=rec["session"] if rec else "", driver=key[0], lap=int(key[1]),
                zone_id=zone.zone_id, zone=zone.name, phase=q.phase, quantity=q.name,
                label=q.label, observation=obs)
    if rec is None:
        prim = table_rows[PRIMARY_METHOD]
        v = _f(prim.get(q.name))
        base.update(use=q.use, unit=q.unit, value=v, eligibility=(
            "exploratory" if obs == "derived" else ""), measurement_status="not_applicable",
            notes=("protocol D.6: derived quantity, no evidence use" if obs == "derived"
                   else "event absent under every method"))
        # G.1 provenance of rows that never reach the gate (amendment M09-A3): a model-derived
        # quantity or an absent event is a derived descriptor; no check is run on either
        base.update(other="", claim_class=USE_CLASS.get(q.use, ClaimClass.DERIVED_DESCRIPTOR)
                    .value, basis=(f"{q.unit}, model-derived from sampled data (protocol D.6),"
                                   f" method {PRIMARY_METHOD}" if obs == "derived" else
                                   "no event under any registration method"),
                    support_low=None, support_high=None, support_method="",
                    spatial_step_m=None, alignment="", comparison="", checks="",
                    binding="", material="", protocol_version=PROTOCOL_VERSION,
                    analysis_version=ANALYSIS_VERSION)
        for m in METHODS:
            base[f"value_{m}"] = _f(table_rows[m].get(q.name)) if obs == "derived" else None
        return base
    base.update({k: v for k, v in rec.items() if k not in ("driver", "lap", "zone",
                                                           "quantity")})
    if base.get("spatial_step_m") is None:          # G.1 provenance (amendment M09-A2)
        base["spatial_step_m"] = _spatial_step(q, table_rows[PRIMARY_METHOD])
    if q.kind == "station":
        base["event_speed_kmh"] = _f(table_rows[PRIMARY_METHOD].get(f"{q.name}_speed_kmh"))
    for r in meas.readings:
        base[f"value_{r.method}"] = r.value
        base[f"low_{r.method}"] = r.low
        base[f"high_{r.method}"] = r.high
        base[f"identity_{r.method}"] = r.identity
    return base


def qualify_lap(table: pd.DataFrame, zones, key: tuple, session: str, *, target=None,
                ref_check: dict | None = None, calibration: dict | None = None) -> LapPhases:
    """Measurements of one lap, every one through the evidence gate."""
    ms = build_measurements(table, zones, key, session, ref_check=ref_check,
                            calibration=calibration)
    idx = table.set_index(["method", "zone_id"])
    rows = []
    for z in zones:
        trows = {m: idx.loc[(m, z.zone_id)] for m in METHODS}
        for q in QUANTITIES:
            meas, checks, obs = ms[(z.zone_id, q.name)]
            rec = None
            if meas is not None:
                rec = record(qualify_measurement(meas, checks, target=target))
            row = _row(q, z, key, obs, meas, rec, trows)
            if not row.get("session"):
                row["session"] = session
            rows.append(row)
    return LapPhases(key, table, ms, pd.DataFrame(rows))


def _prim(lp: LapPhases, zone_id: int):
    t = lp.table
    r = t[(t.method == PRIMARY_METHOD) & (t.zone_id == zone_id)]
    return r.iloc[0] if len(r) else None


def pair_comparisons(a: LapPhases, b: LapPhases, zones, *, target_a=None,
                     target_b=None) -> pd.DataFrame:
    """Single-lap-pair comparisons A - B of every measured quantity (protocol D.2): each side
    qualified, the direction required to hold under every registration method."""
    rows = []
    for z in zones:
        for q in QUANTITIES:
            ma, ca, oa = a.measurements[(z.zone_id, q.name)]
            mb, cb, ob = b.measurements[(z.zone_id, q.name)]
            base = dict(zone_id=z.zone_id, zone=z.name, phase=q.phase, quantity=q.name,
                        label=q.label, driver_a=a.key[0], lap_a=int(a.key[1]),
                        driver_b=b.key[0], lap_b=int(b.key[1]))
            if ma is None or mb is None:
                # G.1 identity and applicability of a withheld comparison (amendment M09-A4)
                sess = str(a.records.session.iloc[0]) if len(a.records) else ""
                rows.append(base | dict(
                    observation=f"A {oa}, B {ob}", comparison="", eligibility="", direction=0,
                    unit=q.unit, session=sess, other=f"{b.key[0]} lap {int(b.key[1])}",
                    use=q.use, claim_class=ClaimClass.CONDITIONAL_COMPARISON.value,
                    basis=f"A minus B of {q.label} ({q.unit})", support_method="",
                    alignment="", checks="", binding="", material="",
                    measurement_status="not_applicable",
                    notes=f"not compared: A {oa}, B {ob}",
                    protocol_version=PROTOCOL_VERSION, analysis_version=ANALYSIS_VERSION,
                    spatial_step_m=None))
                continue
            # the comparison is between the same quantity of the same zone
            mb = Measurement(MeasurementKey(mb.key.session, mb.key.driver, mb.key.lap,
                                            ma.key.zone, ma.key.quantity), mb.use, mb.unit,
                             mb.basis, mb.readings, mb.resolution, mb.categorical)
            qn = qualify_comparison(ma, mb, ca, cb, target_a=target_a, target_b=target_b)
            r = record(qn)
            per = {f"delta_{d.method}": (d.low + d.high) / 2 for d in qn.comparison.per_method}
            # G.1 provenance of the comparison row (amendment M09-A2: fields carried through)
            prov = {k: r[k] for k in ("session", "other", "use", "claim_class", "basis",
                                      "support_method", "alignment", "binding", "notes",
                                      "protocol_version", "analysis_version") if k in r}
            prov["spatial_step_m"] = max((x for x in (_spatial_step(q, a_row), _spatial_step(
                q, b_row)) if x is not None), default=None) if (
                a_row := _prim(a, z.zone_id)) is not None and (
                b_row := _prim(b, z.zone_id)) is not None else None
            rows.append(base | dict(observation="measured", comparison=qn.comparison.outcome,
                                    direction=qn.comparison.direction,
                                    delta=r["value"], delta_low=r["support_low"],
                                    delta_high=r["support_high"], unit=q.unit,
                                    eligibility=r["eligibility"],
                                    measurement_status=r["measurement_status"],
                                    checks=r["checks"], material=r["material"]) | prov | per)
    return pd.DataFrame(rows)
