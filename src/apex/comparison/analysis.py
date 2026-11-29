"""Corner-by-corner analysis of one battle (no FastF1 imports).

Pipeline per battle: the two deciding laps (already verified against the official time) and a
circuit model built from other teams' laps go through the existing M04 pair analysis
(apex.corners.atlas.analyse_pair: registration with B, C, D and E-path, zone descriptors,
bracketed event comparison, exact official sector deltas, model zone deltas). In the default
mode the laps are cleaned before registration and the M05 gap-aware descriptor rules apply.

This module then arranges the results by corner phase. Every quantity carries its kind:
  measured                 a sampled channel value (speed, gear, brake status, throttle)
  registration-dependent   a station (m) or a speed read at a fixed station; depends on the
                           registration method, so the four methods are reported side by side
  derived                  computed from measured samples (acceleration); never judged here
Single-lap comparison rules (one lap per driver; nothing here is a repeatability statement):
  speeds      "A higher"/"B higher" only if every method gives a supported value, all
              differences have the same sign and the smallest |difference| is at least the
              resolution (2 km/h = two 1 km/h quantisation steps; the minimum speed adds both
              laps' between-sample indicators); otherwise "within resolution", or
              "method-dependent" when signs differ, or "unsupported"
  stations    an order is reported only if the two event brackets are disjoint under every
              method (M04 rule); otherwise "unresolved" or "unsupported"
  gear        "differs" / "same" from the sampled gear (method D zone membership)
  durations   brake-duration brackets [lo, hi] (s) must not overlap
Sign convention (project-wide): A is the higher-ranked driver in the battle segment;
delta = A - B for values and times (positive = A larger / A slower); station delta = A - B
(positive = A's event further along the lap, i.e. later).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apex.alignment.quality import SectionThresholds, alignment_eligibility
from apex.corners.atlas import analyse_pair, consistency_report
from apex.corners.circuit import marshal_sector_spans
from apex.corners.descriptors import EventThresholds
from apex.corners.flags import exposure_table, sector_flag_intervals
from apex.corners.gaps import GapPolicy, removed_between
from apex.corners.registration import METHODS, PRIMARY_METHOD, register_all
from apex.corners.telemetry import G0, LapTelemetry, sampling_summary, suspect_samples
from apex.corners.timing import SIGMA_EPS_S
from apex.repeatability.downstream import (
    classify_profile,
    downstream_stations,
    downstream_zones,
    speed_at,
)

GAPS = GapPolicy(max_dt_s=0.6)              # M05 amendment D cadence limit
SPEED_RESOLUTION_KMH = 2.0
DOWNSTREAM_OFFSETS_M = (0.0, 50.0, 100.0, 200.0)
MIN_STRAIGHT_M = 300.0                      # M05: reference straight long enough to follow
DOWNSTREAM_MARGIN_M = 50.0                  # stay this far before the next braking zone
MIN_PHASE_LAPS = 3                          # calibration laps behind a reference entry / exit
FLAG_CHECK_UNAVAILABLE = "not checked: no marshal-sector markers"
REMOVED_FRACTION_LIMIT = 0.10               # more removed in-lap samples: limited
MAX_GAP_LIMIT_S = SectionThresholds().gap_fail_s   # 1.5 s, the M02 alignment gap-fail rule
                                            # (raw in-lap car gaps reach 1.24 s at Baku)

# (phase, quantity, source, unit, kind, rule)
QUANTITIES = (
    ("entry", "approach speed at reference entry", "@entry", "km/h",
     "registration-dependent", "speed"),
    ("entry", "highest sampled speed before deceleration", "entry_speed_max_kmh", "km/h",
     "measured", "speed"),
    ("entry", "final lift (last full-throttle sample)", "lift", "m",
     "registration-dependent", "station"),
    ("entry", "braking onset (brake on)", "brake_on", "m", "registration-dependent",
     "station"),
    ("entry", "deceleration onset (lift or brake)", "decel_onset", "m",
     "registration-dependent", "station"),
    ("entry", "braking duration", "brake_duration", "s", "measured", "duration"),
    ("entry", "gear at reference entry", "@entry_gear", "gear", "measured", "gear"),
    ("entry", "peak deceleration", "peak_decel_g", "g", "derived", "derived"),
    ("cornering", "minimum sampled speed", "min_speed_kmh", "km/h", "measured", "min_speed"),
    ("cornering", "minimum-speed location", "min_speed", "m", "registration-dependent",
     "station"),
    ("cornering", "gear at minimum speed", "gear_at_min", "gear", "measured", "gear"),
    ("cornering", "lowest gear in zone", "min_gear", "gear", "measured", "gear"),
    ("cornering", "brake-on time share in zone", "brake_share", "fraction", "measured",
     "share"),
    ("cornering", "full-throttle time share in zone", "full_throttle_share", "fraction",
     "measured", "share"),
    ("exit", "throttle pickup", "pickup", "m", "registration-dependent", "station"),
    ("exit", "full throttle", "full_throttle", "m", "registration-dependent", "station"),
    ("exit", "speed at reference exit", "@exit", "km/h", "registration-dependent", "speed"),
    ("exit", "exit acceleration (1 s after minimum)", "exit_accel_ms2", "m/s²", "derived",
     "derived"),
    ("straight", "speed at zone end", "@end", "km/h", "registration-dependent", "speed"),
    ("straight", "highest sampled speed from the minimum to the zone end",
     "straight_speed_max_kmh",
     "km/h", "measured", "speed"),
)


@dataclass
class BattleAnalysis:
    pair: object                        # apex.corners.atlas.PairAnalysis
    circuit: object
    zones: list
    calibration: dict
    reference_check: dict
    calibration_events: pd.DataFrame
    corner_long: pd.DataFrame
    corner_summary: pd.DataFrame
    downstream: pd.DataFrame
    downstream_profiles: pd.DataFrame
    flag_exposure: pd.DataFrame
    flag_intervals: pd.DataFrame
    consistency: pd.DataFrame
    lap_quality: pd.DataFrame
    raw: dict                           # role -> raw LapTelemetry (for figures)
    masks: dict                         # role -> removal mask on the raw samples
    sigma: dict
    gaps: GapPolicy | None
    coverage: pd.DataFrame = field(default_factory=pd.DataFrame)  # coverage_table
    extra: dict = field(default_factory=dict)


# ------------------------------------------------------------------ reading helpers
def speed_on(tel: LapTelemetry, stations, targets, gaps):
    """(speed km/h, support labels) at target stations.

    With a gap policy (default mode) a value is supported only if its two bracketing samples
    are time-adjacent retained samples with nothing removed between them (speed_at) AND at
    most gaps.max_dt_s apart in time (Codex plan review, finding 9: a natural feed gap is not
    bridged either); otherwise NaN with support 'bridged' or 'cadence'. Exact sample hits are
    always supported. Legacy mode keeps the published M04 reading."""
    v = np.where(suspect_samples(tel), np.nan, tel.speed_kmh)
    targets = np.atleast_1d(np.asarray(targets, float))
    if gaps is None:
        val, _ = speed_at(stations, v, targets)
        return val, np.where(np.isfinite(val), "ok", "unsupported").astype(object)
    val, _, _, sup = speed_at(stations, v, targets, removed_after=removed_between(tel),
                              return_support=True)
    s = np.asarray(stations, float)
    t = np.asarray(tel.car_t, float)
    F = np.flatnonzero(np.isfinite(s) & np.isfinite(v))
    o = F[np.argsort(s[F], kind="stable")]
    for i, x in enumerate(targets):
        if sup[i] != "ok" or not np.isfinite(val[i]):
            continue
        j = np.searchsorted(s[o], x)
        if j < len(o) and s[o][j] == x:
            continue                                    # exact sample hit
        if 0 < j < len(o) and abs(t[o[j]] - t[o[j - 1]]) > gaps.max_dt_s:
            val[i], sup[i] = np.nan, "cadence"
    return val, sup


def state_on(tel: LapTelemetry, stations, values, target, gaps=GAPS) -> float:
    """A discrete channel (gear) at a station: the shared value of the two time-adjacent
    retained samples that bracket it, with nothing removed between them and (with a gap
    policy) at most gaps.max_dt_s apart; NaN otherwise (a transition, or unobserved data).
    An exact sample hit returns that sample."""
    s = np.asarray(stations, float)
    t = np.asarray(tel.car_t, float)
    vals = np.asarray(values, float)
    ra = removed_between(tel)
    hit = np.flatnonzero(s == target)
    if hit.size:
        return float(vals[hit[0]])
    for k in range(len(s) - 1):
        a, b = s[k], s[k + 1]
        if np.isfinite(a) and np.isfinite(b) and a < target < b:
            slow = gaps is not None and (t[k + 1] - t[k]) > gaps.max_dt_s
            if not ra[k] and not slow and vals[k] == vals[k + 1]:
                return float(vals[k])
            return float("nan")
    return float("nan")


# ------------------------------------------------------------------ verdict rules
def speed_verdict(deltas, resolution: float = SPEED_RESOLUTION_KMH) -> str:
    d = np.asarray(deltas, float)
    if d.size == 0 or not np.all(np.isfinite(d)):
        return "unsupported"
    if not (np.all(d > 0) or np.all(d < 0)):
        return "method-dependent" if np.any(np.abs(d) >= resolution) else "within resolution"
    if np.max(np.abs(d)) < resolution:
        return "within resolution"
    if np.min(np.abs(d)) < resolution:
        return "method-dependent"          # clears the resolution under some methods only
    return "A higher" if d[0] > 0 else "B higher"


def categorical_verdict(pairs) -> str:
    """Gear and other discrete states, one (A, B) pair per registration method: 'differs' or
    'same' only when every method has both values and all methods agree."""
    if not pairs or any(not (np.isfinite(a) and np.isfinite(b)) for a, b in pairs):
        return "unsupported"
    if len({(float(a), float(b)) for a, b in pairs}) > 1:
        return "method-dependent"          # the reported pair is not the pair of every method
    a, b = pairs[0]
    return "differs" if a != b else "same"


def duration_verdict_all(per_method) -> str:
    """Brake-duration brackets (a_lo, a_hi, b_lo, b_hi) per method; a direction only when every
    method gives the same one."""
    each = {duration_verdict(*q) for q in per_method}
    if "unsupported" in each:
        return "unsupported"
    return each.pop() if len(each) == 1 else "method-dependent"


def profile_label(seps) -> str:
    """classify_profile with the M05 strict exit rule, plus the number of offsets that were
    unsupported (dropped by the classifier), so a sparse profile never reads as complete."""
    s = np.asarray(seps, float)
    k = int(np.isnan(s).sum())
    note = f" ({k} of {len(s)} stations unsupported or method-dependent)" if k else ""
    if len(s) - k < 2:                     # Codex cycle 3, finding 5
        return ("unsupported" if k == len(s) else "insufficient support") + note
    return classify_profile(s, require_exit=True) + note


def station_verdict(rows: pd.DataFrame) -> str:
    """rows: one per method with lo/hi brackets for A and B."""
    if len(rows) < len(METHODS) or rows[["lo_a", "hi_a", "lo_b", "hi_b"]].isna().any().any():
        return "unsupported"
    later = rows.lo_a > rows.hi_b
    earlier = rows.hi_a < rows.lo_b
    if later.all():
        return "A later"
    if earlier.all():
        return "A earlier"
    return "unresolved"


def duration_verdict(a_lo, a_hi, b_lo, b_hi) -> str:
    if not np.all(np.isfinite([a_lo, a_hi, b_lo, b_hi])):
        return "unsupported"
    if a_lo > b_hi:
        return "A longer"
    if b_lo > a_hi:
        return "B longer"
    return "overlapping"


# ------------------------------------------------------------------ corner table
def _value(desc_row, src):
    if src == "peak_decel_g":
        return desc_row.get("peak_decel_ms2", np.nan) / G0
    return desc_row.get(src, np.nan)


def corner_tables(pa, zones, gaps, phase_support=None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(long table: zone x quantity with A, B, per-method deltas and verdicts;
    summary: one row per zone with the headline quantities)."""
    D = pa.descriptors.set_index(["role", "method", "zone_id"])
    rows = []
    for z in zones:
        reads = {}
        at = {"@entry": z.entry_ref_m, "@exit": z.exit_ref_m, "@end": z.end_m}
        for r in ("A", "B"):
            for m in METHODS:
                st = pa.stations[r][m]
                tel = pa.tel[r]
                reads[(r, m)] = {}
                for key, x in at.items():
                    if np.isfinite(x):
                        v, sup = speed_on(tel, st, [x], gaps)
                        reads[(r, m)][key] = (float(v[0]), str(sup[0]))
                    else:
                        reads[(r, m)][key] = (np.nan, "no reference station")
                reads[(r, m)]["@entry_gear"] = (state_on(tel, st, tel.gear, z.entry_ref_m,
                                                         gaps)
                                                if np.isfinite(z.entry_ref_m) else np.nan)
        for phase, qname, src, unit, kind, rule in QUANTITIES:
            rec = dict(zone_id=z.zone_id, zone=z.name, phase=phase, quantity=qname, unit=unit,
                       kind=kind, rule=rule)
            per_m = {}
            for m in METHODS:
                vals = {}
                for r in ("A", "B"):
                    row = D.loc[(r, m, z.zone_id)]
                    if src in ("@entry", "@exit", "@end"):
                        vals[r] = reads[(r, m)][src][0]
                    elif src == "@entry_gear":
                        vals[r] = reads[(r, m)]["@entry_gear"]
                    elif rule == "station":
                        vals[r] = (row.get(f"{src}_m", np.nan), row.get(f"{src}_lo_m", np.nan),
                                   row.get(f"{src}_hi_m", np.nan))
                    elif rule == "duration":
                        vals[r] = (row.get("brake_duration_lo_s", np.nan),
                                   row.get("brake_duration_hi_s", np.nan))
                    else:
                        vals[r] = _value(row, src)
                per_m[m] = vals
            p = per_m[PRIMARY_METHOD]
            if rule == "station":
                rec.update(value_a=p["A"][0], value_b=p["B"][0], lo_a=p["A"][1],
                           hi_a=p["A"][2], lo_b=p["B"][1], hi_b=p["B"][2])
                mm = pd.DataFrame([dict(lo_a=per_m[m]["A"][1], hi_a=per_m[m]["A"][2],
                                        lo_b=per_m[m]["B"][1], hi_b=per_m[m]["B"][2])
                                   for m in METHODS])
                deltas = [per_m[m]["A"][0] - per_m[m]["B"][0] for m in METHODS]
                rec["verdict"] = station_verdict(mm)
                sa = D.loc[("A", PRIMARY_METHOD, z.zone_id)].get(f"{src}_support", None)
                sb = D.loc[("B", PRIMARY_METHOD, z.zone_id)].get(f"{src}_support", None)
                rec["support_a"], rec["support_b"] = sa, sb
            elif rule == "duration":
                rec.update(lo_a=p["A"][0], hi_a=p["A"][1], lo_b=p["B"][0], hi_b=p["B"][1],
                           value_a=np.nanmean(p["A"]) if np.isfinite(p["A"]).any() else np.nan,
                           value_b=np.nanmean(p["B"]) if np.isfinite(p["B"]).any() else np.nan)
                deltas = [np.nan]
                rec["verdict"] = duration_verdict_all([(*per_m[m]["A"], *per_m[m]["B"])
                                                       for m in METHODS])
            else:
                rec.update(value_a=p["A"], value_b=p["B"])
                deltas = [per_m[m]["A"] - per_m[m]["B"] for m in METHODS]
                if rule in ("speed", "min_speed"):
                    res = SPEED_RESOLUTION_KMH
                    if rule == "min_speed":
                        ind = 0.0
                        for r in ("A", "B"):
                            row = D.loc[(r, PRIMARY_METHOD, z.zone_id)]
                            par = row.get("min_speed_parabola_kmh", np.nan)
                            if np.isfinite(par):
                                ind += abs(row["min_speed_kmh"] - par)
                        res += ind
                        rec["resolution"] = res
                    else:
                        rec["resolution"] = res
                    rec["verdict"] = speed_verdict(deltas, res)
                    sup = (phase_support or {}).get(z.zone_id)
                    key = {"@entry": "entry_laps", "@exit": "exit_laps"}.get(src)
                    if sup is not None and key and sup[key] < MIN_PHASE_LAPS:
                        rec["verdict"] = "unsupported"      # thin reference station
                        rec["note"] = (f"reference station from {sup[key]} of {sup['laps']} "
                                       "calibration laps")
                    if src in ("@entry", "@exit", "@end"):
                        rec["support_a"] = reads[("A", PRIMARY_METHOD)][src][1]
                        rec["support_b"] = reads[("B", PRIMARY_METHOD)][src][1]
                        rec["station_m"] = at[src]
                elif rule == "gear":
                    rec["verdict"] = categorical_verdict([(per_m[m]["A"], per_m[m]["B"])
                                                          for m in METHODS])
                    sup = (phase_support or {}).get(z.zone_id)
                    if (src == "@entry_gear" and sup is not None
                            and sup["entry_laps"] < MIN_PHASE_LAPS):
                        rec["verdict"] = "unsupported"      # thin reference station
                        rec["note"] = (f"reference station from {sup['entry_laps']} of "
                                       f"{sup['laps']} calibration laps")
                else:
                    rec["verdict"] = "not judged"
            fin = np.asarray(deltas, float)
            rec["delta"] = fin[METHODS.index(PRIMARY_METHOD)] if len(fin) == len(METHODS) \
                else np.nan
            rec["delta_min"] = np.nanmin(fin) if np.isfinite(fin).any() else np.nan
            rec["delta_max"] = np.nanmax(fin) if np.isfinite(fin).any() else np.nan
            for m, d in zip(METHODS, fin if len(fin) == len(METHODS) else [np.nan] * 4):
                rec[f"delta_{m}"] = d
            rows.append(rec)
    long = pd.DataFrame(rows)
    zs = pa.zone_delta_summary.set_index("zone_id")
    summ = []
    for z in zones:
        g = long[long.zone_id == z.zone_id].set_index("quantity")

        def pick(q, col="delta"):
            return g.loc[q, col] if q in g.index else np.nan
        zrow = zs.loc[z.zone_id] if z.zone_id in zs.index else None
        summ.append(dict(
            zone_id=z.zone_id, zone=z.name, start_m=z.start_m, end_m=z.end_m,
            entry_ref_m=z.entry_ref_m, apex_ref_m=z.apex_ref_m, exit_ref_m=z.exit_ref_m,
            v_min_ref_kmh=z.v_min_ref_kmh,
            min_speed_a_kmh=pick("minimum sampled speed", "value_a"),
            min_speed_b_kmh=pick("minimum sampled speed", "value_b"),
            min_speed_delta_kmh=pick("minimum sampled speed"),
            min_speed_verdict=pick("minimum sampled speed", "verdict"),
            approach_delta_kmh=pick("approach speed at reference entry"),
            approach_verdict=pick("approach speed at reference entry", "verdict"),
            brake_on_delta_m=pick("braking onset (brake on)"),
            brake_on_verdict=pick("braking onset (brake on)", "verdict"),
            exit_delta_kmh=pick("speed at reference exit"),
            exit_verdict=pick("speed at reference exit", "verdict"),
            full_throttle_delta_m=pick("full throttle"),
            full_throttle_verdict=pick("full throttle", "verdict"),
            gear_at_min_a=pick("gear at minimum speed", "value_a"),
            gear_at_min_b=pick("gear at minimum speed", "value_b"),
            zone_time_delta_ms_D=np.nan if zrow is None else zrow["primary_delta_ms"],
            zone_time_min_ms=np.nan if zrow is None else zrow["min_delta_ms"],
            zone_time_max_ms=np.nan if zrow is None else zrow["max_delta_ms"],
            zone_time_status=None if zrow is None else zrow["status"],
            descriptors_ok=bool((pa.descriptors[pa.descriptors.zone_id == z.zone_id]
                                 .status == "ok").all())))
    return long, pd.DataFrame(summ)


# ------------------------------------------------------------------ downstream
def downstream_tables(pa, zones, gaps, phase_support=None
                      ) -> tuple[pd.DataFrame, pd.DataFrame]:
    rows, prof = [], []
    for z in downstream_zones(zones, min_straight_m=MIN_STRAIGHT_M):
        sup = (phase_support or {}).get(z.zone_id)
        thin = sup is not None and sup["exit_laps"] < MIN_PHASE_LAPS
        st = downstream_stations(z, DOWNSTREAM_OFFSETS_M, margin_m=DOWNSTREAM_MARGIN_M)
        if not st:
            continue
        seps = []
        for d, sta in st:
            rec = dict(zone_id=z.zone_id, zone=z.name, d_m=d, station_m=sta,
                       straight_m=z.end_m - z.exit_ref_m)
            deltas = []
            for m in METHODS:
                va, sa = speed_on(pa.tel["A"], pa.stations["A"][m], [sta], gaps)
                vb, sb = speed_on(pa.tel["B"], pa.stations["B"][m], [sta], gaps)
                rec[f"speed_a_{m}"], rec[f"speed_b_{m}"] = float(va[0]), float(vb[0])
                rec[f"support_a_{m}"], rec[f"support_b_{m}"] = str(sa[0]), str(sb[0])
                deltas.append(float(va[0] - vb[0]))
                rec[f"delta_{m}"] = deltas[-1]
            rec["delta_kmh"] = deltas[METHODS.index(PRIMARY_METHOD)]
            fin = np.asarray(deltas)
            rec["delta_min"] = np.nanmin(fin) if np.isfinite(fin).any() else np.nan
            rec["delta_max"] = np.nanmax(fin) if np.isfinite(fin).any() else np.nan
            rec["verdict"] = "unsupported" if thin else speed_verdict(deltas)
            # M05 strict mapping: only an all-method 'no difference' counts as 0; methods
            # disagreeing in sign leave the station unresolved (NaN), never 'not separated'
            seps.append({"A higher": 1.0, "B higher": -1.0, "within resolution": 0.0}
                        .get(rec["verdict"], np.nan))
            rows.append(rec)
        sub = [r for r in rows if r["zone_id"] == z.zone_id]
        acc = {}
        for r_ in ("A", "B"):
            v0 = sub[0][f"speed_{r_.lower()}_{PRIMARY_METHOD}"] / 3.6
            v1 = sub[-1][f"speed_{r_.lower()}_{PRIMARY_METHOD}"] / 3.6
            dd = sub[-1]["d_m"] - sub[0]["d_m"]
            acc[r_] = (v1 ** 2 - v0 ** 2) / (2 * dd) if dd > 0 else np.nan
        prof.append(dict(zone_id=z.zone_id, zone=z.name, exit_ref_m=z.exit_ref_m,
                         straight_m=z.end_m - z.exit_ref_m,
                         offsets_m=" ".join(f"{r['d_m']:g}" for r in sub),
                         deltas_kmh=" ".join(f"{r['delta_kmh']:+.1f}" for r in sub),
                         verdicts=" | ".join(r["verdict"] for r in sub),
                         classification=profile_label(seps),
                         mean_accel_a_ms2=acc["A"], mean_accel_b_ms2=acc["B"],
                         accel_window_m=sub[-1]["d_m"] - sub[0]["d_m"]))
    return pd.DataFrame(rows), pd.DataFrame(prof)


# ------------------------------------------------------------------ lap quality, flags
def lap_quality(raw: dict, used: dict, masks: dict, selected: dict) -> pd.DataFrame:
    rows = []
    for r in ("A", "B"):
        tel_r, tel_u = raw[r], used[r]
        # Track status is judged by LOCAL flag exposure for compared laps (M04/M05): the
        # session-wide status records a yellow anywhere on the circuit.
        flags = {k: tel_r.meta.get(k) for k in ("is_accurate", "deleted", "track_status",
                                                 "pit_in", "pit_out")}
        ok, why = alignment_eligibility(dict(flags, track_status="1"), tel_r.raw)
        a = tel_r.raw.anchors
        in_lap = (tel_r.car_t >= a.t_start) & (tel_r.car_t <= a.t_end)
        mask = masks.get(r, np.zeros(len(tel_r.car_t), bool))
        t_in = tel_u.car_t[(tel_u.car_t >= a.t_start) & (tel_u.car_t <= a.t_end)]
        edges = np.concatenate([[a.t_start], t_in, [a.t_end]])
        samp = sampling_summary(tel_r)
        rows.append(dict(role=r, driver=tel_r.meta.get("driver"),
                         lap_number=tel_r.meta.get("lap_number"),
                         team=tel_r.meta.get("team"), compound=tel_r.meta.get("compound"),
                         tyre_life=tel_r.meta.get("tyre_life"),
                         track_status=tel_r.meta.get("track_status"),
                         is_accurate=tel_r.meta.get("is_accurate"),
                         alignment_eligible=ok, eligibility_reasons="; ".join(why),
                         in_lap_car_samples=int(in_lap.sum()),
                         removed_in_lap=int((mask & in_lap).sum()),
                         removed_fraction=float((mask & in_lap).sum() / max(in_lap.sum(), 1)),
                         max_in_lap_gap_s=float(np.max(np.diff(edges))),
                         raw_median_dt_s=samp["car_median_dt_s"],
                         pos_median_dt_s=samp["pos_median_dt_s"],
                         throttle_out_of_range=samp["throttle_out_of_range"],
                         **{f"official_{k}": v for k, v in selected[r].items()}))
    return pd.DataFrame(rows)


def flag_exposure(pa, circuit, rc: pd.DataFrame, *, split_wrapped: bool = True
                  ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Local yellow-flag exposure of both laps (M04 rule; race-control sector messages)."""
    intervals = sector_flag_intervals(rc)
    spans = marshal_sector_spans(circuit.marshal_sectors, circuit.length, widen=True)
    lo = min(pa.tel[r].raw.anchors.t_start for r in ("A", "B")) - 5
    hi = max(pa.tel[r].raw.anchors.t_end for r in ("A", "B")) + 5
    near = intervals[(intervals.off_s >= lo) & (intervals.on_s <= hi)]
    if not len(spans):              # Codex cycle 3, finding 2: not checked is not "no flags"
        return pd.DataFrame([dict(status=FLAG_CHECK_UNAVAILABLE,
                                  flag_intervals_near_laps=int(len(near)))]), near
    if not len(near):
        return pd.DataFrame([dict(status="no sector flags during either lap")]), near
    parts = [spans]
    if split_wrapped:
        # a span across the finish line is passed twice per lap (lap end and lap start);
        # M04 checked only the first passage found (Codex final check)
        L = circuit.length
        wrap = spans[(spans.end_m > L) | (spans.start_m < 0)]
        first = spans.copy()
        first.loc[first.end_m > L, "end_m"] = L
        first.loc[first.start_m < 0, "start_m"] = 0.0
        second = wrap.assign(start_m=np.where(wrap.end_m > L, 0.0, L + wrap.start_m),
                             end_m=np.where(wrap.end_m > L, wrap.end_m - L, L))
        parts = [first, second] if len(wrap) else [first]
    exp = pd.concat([exposure_table(pa.tracks[r][PRIMARY_METHOD], sp,
                                    near[near.sector.isin(sp.number)], circuit.length,
                                    driver=pa.labels[r])
                     for sp in parts if len(sp) for r in ("A", "B")], ignore_index=True)
    return exp, near


def exposed(exp: pd.DataFrame) -> list[str]:
    if "exposed" not in exp:
        return []
    e = exp[exp["exposed"].fillna(False).astype(bool)]
    return sorted({f"{r.driver}: MS{int(r.sector)} {r.flag}" for r in e.itertuples()})


# ------------------------------------------------------------------ timing, consistency
def unresolved_zone_summary(zs: pd.DataFrame) -> pd.DataFrame:
    """M07 zone-time rule (after Codex plan review, finding 8): model zone time differences
    are reported with their method range and sign agreement, and ALWAYS as 'unresolved'. The
    M04 4-sigma heuristic is not applied: the held-out check measures error at timing lines,
    one line at a time, and establishes neither the error at corner boundaries nor the error
    covariance the heuristic assumes (M06 R0 is also unresolved). Legacy mode keeps M04."""
    out = zs.drop(columns=[c for c in ("indicative_sd_ms", "status") if c in zs.columns])
    return out.assign(status="unresolved",
                      rule="model estimate between official timing lines; not resolved")


# consistency_report checks whose failure invalidates the analysis (rejected), by prefix
BLOCKING_CHECKS = ("official sectors sum", "zones partition", "zone deltas sum",
                   f"{PRIMARY_METHOD} reproduces official", f"{PRIMARY_METHOD} registration "
                   "monotone")


def coverage_table(pa, length: float) -> pd.DataFrame:
    """Per lap and method: the reference stations the registration covers and the length it
    misses at the start and at the finish (0 when the whole lap is covered)."""
    rows = []
    for r, tracks in pa.tracks.items():
        for m, tr in tracks.items():
            lo, hi = float(np.nanmin(tr.sigma)), float(np.nanmax(tr.sigma))
            rows.append(dict(role=r, lap=pa.labels[r], method=m, covers_from_m=lo,
                             covers_to_m=hi, missing_start_m=max(0.0, lo),
                             missing_end_m=max(0.0, length - hi)))
    return pd.DataFrame(rows)


def mark_unevaluable(cons: pd.DataFrame, cov: pd.DataFrame) -> pd.DataFrame:
    """A whole-lap check of a method whose registration does not cover the whole lap cannot
    be evaluated: it is marked not evaluable (column evaluable) instead of failed, and the
    battle carries partial_coverage instead of internal_inconsistency."""
    cons = cons.copy()
    cons["evaluable"] = True
    short = set(cov.method[(cov.missing_start_m > 0) | (cov.missing_end_m > 0)])
    for m in short:
        hit = cons.check.str.startswith(("zone deltas sum", f"{m} reproduces official")) & (
            cons.check.str.contains(f"({m})", regex=False)
            | cons.check.str.startswith(f"{m} reproduces official"))
        cons.loc[hit & ~cons.passed, "evaluable"] = False
    return cons


def monotone_within_lap(cons: pd.DataFrame, pa) -> pd.DataFrame:
    """Evaluate the primary registration's monotonicity over the official lap [start, finish].

    The M04 check uses the whole padded window, about 1 s either side of the lap. The padding
    exists only so the registration reaches the lines; nothing beyond them is analysed. At
    Montreal 2026 (BOR lap 11) a smoothing end effect 0.5 to 0.65 s after the finish line
    receded by 0.1 m and failed the whole-window check. A failure inside the lap still fails;
    one outside it is reported in the detail (M07 remediation, default mode only)."""
    cons = cons.copy()
    for r, tracks in pa.tracks.items():
        tr = tracks[PRIMARY_METHOD]
        anc = pa.tel[r].raw.anchors
        row = cons.check == f"{PRIMARY_METHOD} registration monotone ({pa.labels[r]})"
        if not row.any() or bool(cons.loc[row, "passed"].all()):
            continue
        inside = (tr.t >= anc.t_start) & (tr.t <= anc.t_end)
        ok = bool(np.all(np.diff(tr.sigma[inside]) > 0))
        back = np.flatnonzero(np.diff(tr.sigma) <= 0)
        when = tr.t[back] - anc.t_end
        cons.loc[row, "passed"] = ok
        cons.loc[row, "detail"] = (
            "evaluated over the official lap; " + ("monotone" if ok else "NOT monotone")
            + f" inside it; outside it {len(back)} non-increasing steps "
            f"({when.min():+.2f} to {when.max():+.2f} s relative to the finish)")
    return cons


def split_consistency(cons: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(blocking failures, local failures) of apex.corners.atlas.consistency_report; checks
    marked not evaluable (partial coverage) are neither."""
    if "evaluable" in cons.columns:
        cons = cons[cons.evaluable.astype(bool)]
    bad = cons[~cons.passed]
    block = bad[bad.check.map(lambda c: c.startswith(BLOCKING_CHECKS))]
    return block, bad.drop(block.index)


# ------------------------------------------------------------------ registration coverage
class RegistrationCoverageError(ValueError):
    """A registration method does not reconstruct the whole reference lap for a lap."""


def coverage_gaps(laps: dict, circuit, methods=METHODS) -> list[str]:
    """'<lap>: method <m> covers <lo> to <hi> m of 0 to L' for every lap and method whose
    reconstructed station history does not span the reference lap (M06 failure mode: the
    official start or finish falls outside the cleaned telemetry)."""
    from apex.corners.registration import DEFAULT_CONFIG

    out = []
    for r, tel in laps.items():
        try:
            tracks = register_all(tel, circuit.ref, circuit.lines, methods, DEFAULT_CONFIG)
        except Exception as e:  # noqa: BLE001 - the registration itself failed
            out.append(f"{tel.label}: registration failed ({type(e).__name__}: {e})")
            continue
        for m, tr in tracks.items():
            lo, hi = float(np.nanmin(tr.sigma)), float(np.nanmax(tr.sigma))
            if lo > 0.0 or hi < circuit.length:
                out.append(f"{tel.label}: method {m} covers {lo:.0f} to {hi:.0f} m of 0 to "
                           f"{circuit.length:.0f} m")
    return out


# ------------------------------------------------------------------ the battle
def analyse_battle(lap_a: LapTelemetry, lap_b: LapTelemetry, circuit, zones, *, raw: dict,
                   masks: dict, selected: dict, race_control: pd.DataFrame, sigma: dict,
                   calibration: dict, reference_check: dict, calibration_events,
                   legacy: bool = False) -> BattleAnalysis:
    gaps = None if legacy else GAPS
    try:
        pa = analyse_pair(lap_a, lap_b, circuit, zones,
                          sigma_eps_s=sigma.get("sigma_eps_s", SIGMA_EPS_S), gaps=gaps,
                          thr=EventThresholds(), partial=not legacy)
    except ValueError as e:
        if "outside reconstructed coverage" not in str(e):
            raise
        gaps_found = coverage_gaps({"A": lap_a, "B": lap_b}, circuit)
        raise RegistrationCoverageError("; ".join(gaps_found) or str(e)) from e
    if not legacy:
        pa.zone_delta_summary = unresolved_zone_summary(pa.zone_delta_summary)
    long, summ = corner_tables(pa, zones, gaps,
                               phase_support=reference_check.get("phase_support"))
    ds, profiles = downstream_tables(pa, zones, gaps,
                                     phase_support=reference_check.get("phase_support"))
    exp, near = flag_exposure(pa, circuit, race_control, split_wrapped=not legacy)
    cons = consistency_report(pa, zones, circuit.length)
    cov = coverage_table(pa, circuit.length)
    cons = mark_unevaluable(cons, cov)
    if not legacy:
        cons = monotone_within_lap(cons, pa)
    q = lap_quality(raw, {"A": lap_a, "B": lap_b}, masks, selected)
    return BattleAnalysis(pair=pa, circuit=circuit, zones=zones, calibration=calibration,
                          reference_check=reference_check,
                          calibration_events=calibration_events, corner_long=long,
                          corner_summary=summ, downstream=ds, downstream_profiles=profiles,
                          flag_exposure=exp, flag_intervals=near, consistency=cons,
                          lap_quality=q, raw=raw, masks=masks, sigma=sigma, gaps=gaps,
                          coverage=cov)
