"""Exit-to-straight speed profiles (M09.4; protocol B, D.1-D.3), promoted from M05.

Stations (apex.repeatability.downstream, unchanged): zones whose straight phase (reference
exit to zone end) is at least 300 m; stations at the reference exit + 0, 50, 100, 200, 400 and
800 m, kept only when at least 50 m before the zone end. Farther stations therefore exist only
where the straight is long enough; whether each is supported is decided by the data.

Speeds are read with the station rule (`reader`): "m07" (the M09 rule: two time-adjacent
retained samples at most 0.6 s apart, nothing removed between them) or "m05" (published
M05 reads, regression only). Nothing is interpolated across removed samples or extrapolated
past the last supported sample.

Outputs
  long            per lap, method, zone and station: speed, support label
  lap records     per lap, zone and station: the qualified measurement (evidence gate)
  pair            deciding laps, A - B per station with the all-method direction rule (D.2)
  cohort          contrasts, all-method verdicts and the M05 profile class per zone (D.3)
  coverage        support counts per zone, station, method and driver

A higher downstream speed is an observation; it does not establish that a corner-exit
difference caused it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from apex.comparison.analysis import GAPS, MIN_PHASE_LAPS, SPEED_RESOLUTION_KMH, speed_on
from apex.corner_analysis.contracts import Measurement, MeasurementKey, MethodReading
from apex.corner_analysis.evidence_gate import qualify_comparison, qualify_measurement, record
from apex.corner_analysis.phases import NO_CADENCE, _step_at
from apex.corners.registration import METHODS, PRIMARY_METHOD
from apex.evidence.model import Check
from apex.repeatability.downstream import (
    OFFSETS_M,
    classify_profile,
    downstream_stations,
    downstream_zones,
)
from apex.repeatability.stats import contrast_table, verdicts

MIN_STRAIGHT_M = 300.0
MARGIN_M = 50.0


def stations_for(zones, offsets=OFFSETS_M):
    """[(zone, [(d, station), ...])] for every zone that qualifies (reference geometry only)."""
    return [(z, downstream_stations(z, offsets, margin_m=MARGIN_M))
            for z in downstream_zones(zones, min_straight_m=MIN_STRAIGHT_M)]


def lap_speeds(tel, stations: dict, zones, *, reader: str = "m07",
               offsets=OFFSETS_M) -> pd.DataFrame:
    """One row per (method, zone, d): speed (km/h) and support label for one lap."""
    gp = GAPS if reader == "m07" else NO_CADENCE
    rows = []
    for z, st in stations_for(zones, offsets):
        if not st:
            continue
        targets = [s for _, s in st]
        for m in METHODS:
            v, sup = speed_on(tel, stations[m], targets, gp)
            for (d, s), x, lab in zip(st, v, sup):
                rows.append(dict(method=m, zone_id=z.zone_id, zone=z.name, d_m=float(d),
                                 station_m=float(s), straight_m=float(z.end_m - z.exit_ref_m),
                                 speed_kmh=float(x), support=str(lab),
                                 # G.1 spatial step v*dt (amendment M09-A3): provenance only
                                 step_m=_step_at(stations[m], float(s))))
    return pd.DataFrame(rows)


def long_table(speeds: dict, lap_info: pd.DataFrame) -> pd.DataFrame:
    info = lap_info.set_index(["driver", "lap_number"])
    out = []
    for key, t in speeds.items():
        d = t.copy()
        d["driver"], d["lap_number"] = key[0], int(key[1])
        d["segment"] = info.loc[key, "segment"]
        out.append(d)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def _measurement(t: pd.DataFrame, key, session: str, zone_id: int, d: float) -> tuple:
    g = t[(t.zone_id == zone_id) & (t.d_m == d)].set_index("method")
    reads = tuple(MethodReading(m, float(g.loc[m, "speed_kmh"])
                                if np.isfinite(g.loc[m, "speed_kmh"]) else None)
                  for m in METHODS)
    mk = MeasurementKey(session, key[0], int(key[1]), f"Z{zone_id}", f"speed_exit+{d:g}m")
    sups = {m: str(g.loc[m, "support"]) for m in METHODS}
    src = "apex.comparison.analysis.speed_on (M07 station-read rule)"
    labels = set(sups.values())
    detail = ", ".join(f"{m}={s}" for m, s in sups.items())
    if labels <= {"ok"}:
        cont = Check("car_feed_continuity", "pass", "time-adjacent retained bracket", src)
    elif labels & {"bridged", "cadence"}:
        cont = Check("car_feed_continuity", "fail", detail, src)
    else:
        cont = Check("car_feed_continuity", "not_assessed", detail, src)
    return Measurement(mk, "speed_at_station", "km/h", "km/h at a station on the session "
                       "reference", reads, SPEED_RESOLUTION_KMH), cont


def _ref_check(ref_check: dict | None, zone_id: int) -> Check:
    name, src = "position_reference_integrity", "apex.comparison.calibration.build_battle_circuit"
    if not ref_check:
        return Check(name, "not_assessed", "no reference check recorded", src)
    if not ref_check.get("passed", False):
        return Check(name, "fail", "reference length check failed", src)
    sup = (ref_check.get("phase_support") or {}).get(zone_id)
    if sup is not None and sup["exit_laps"] < MIN_PHASE_LAPS:
        return Check(name, "not_assessed", f"reference exit from {sup['exit_laps']} of "
                     f"{sup['laps']} calibration laps", src)
    return Check(name, "pass", f"reference length ratio {ref_check['length_ratio']:.4f}", src)


def qualify_lap_speeds(t: pd.DataFrame, key, session: str, *, ref_check=None,
                       target=None) -> tuple[pd.DataFrame, dict]:
    """(records, {(zone_id, d): (Measurement, checks)}) for one lap's downstream speeds."""
    rows, ms = [], {}
    for (zid, d), grp in t.groupby(["zone_id", "d_m"], sort=True):
        meas, cont = _measurement(t, key, session, int(zid), float(d))
        checks = (cont, _ref_check(ref_check, int(zid)))
        ms[(int(zid), float(d))] = (meas, checks)
        rec = record(qualify_measurement(meas, checks, target=target))
        row = dict(driver=key[0], lap=int(key[1]), zone_id=int(zid), d_m=float(d),
                   quantity="speed_at_station")
        row |= {k: v for k, v in rec.items() if k not in ("driver", "lap", "zone",
                                                           "quantity")}
        if row.get("spatial_step_m") is None and "step_m" in grp:   # G.1 (M09-A3)
            stp = grp.loc[grp.method == PRIMARY_METHOD, "step_m"]
            row["spatial_step_m"] = float(stp.iloc[0]) if len(stp) else None
        for r in meas.readings:
            row[f"value_{r.method}"] = r.value
        rows.append(row)
    return pd.DataFrame(rows), ms


def _steps(recs: pd.DataFrame | None) -> dict:
    if recs is None or not len(recs) or "spatial_step_m" not in recs:
        return {}
    return {(int(z), float(d)): s for z, d, s in zip(recs.zone_id, recs.d_m,
                                                     recs.spatial_step_m)}


def pair_speeds(ma: dict, mb: dict, key_a, key_b, *, target_a=None, target_b=None,
                recs_a: pd.DataFrame | None = None,
                recs_b: pd.DataFrame | None = None) -> pd.DataFrame:
    """Deciding laps: A - B at every downstream station (protocol D.2). recs_a / recs_b (the
    laps' qualify_lap_speeds records) supply the spatial step; the comparison row carries the
    G.1 provenance fields of its record (amendment M09-A3). Verdicts do not depend on them."""
    sa, sb = _steps(recs_a), _steps(recs_b)
    rows = []
    for k in sorted(set(ma) & set(mb)):
        (a, ca), (b, cb) = ma[k], mb[k]
        b = Measurement(MeasurementKey(b.key.session, b.key.driver, b.key.lap, a.key.zone,
                                       a.key.quantity), b.use, b.unit, b.basis, b.readings,
                        b.resolution)
        q = qualify_comparison(a, b, ca, cb, target_a=target_a, target_b=target_b)
        r = record(q)
        prov = {f: r[f] for f in ("session", "other", "use", "claim_class", "unit", "basis",
                                  "support_method", "alignment", "checks", "binding", "notes",
                                  "protocol_version", "analysis_version")}
        steps = [s for s in (sa.get(k), sb.get(k)) if s is not None and np.isfinite(s)]
        prov["spatial_step_m"] = max(steps) if steps else None
        rows.append(dict(zone_id=k[0], d_m=k[1], driver_a=key_a[0], lap_a=int(key_a[1]),
                         driver_b=key_b[0], lap_b=int(key_b[1]),
                         comparison=q.comparison.outcome, direction=q.comparison.direction,
                         delta_kmh=r["value"], delta_low=r["support_low"],
                         delta_high=r["support_high"], eligibility=r["eligibility"],
                         measurement_status=r["measurement_status"], material=r["material"])
                    | prov | {f"delta_{x.method}": x.low for x in q.comparison.per_method})
    return pd.DataFrame(rows)


def mask_unfit_speeds(long: pd.DataFrame, lap_records: pd.DataFrame):
    """Blank lap-station values whose measurement is not fit for use (all methods)."""
    fit = lap_records[lap_records.measurement_status.isin(("qualified",
                                                           "qualified_with_flags"))]
    ok = set(zip(fit.driver, fit.lap, fit.zone_id, fit.d_m))
    keys = list(zip(long.driver, long.lap_number, long.zone_id, long.d_m))
    keep = np.array([k in ok for k in keys])
    d = long.copy()
    d.loc[~keep, "speed_kmh"] = np.nan
    ex = d.loc[~keep & long.speed_kmh.notna(), ["driver", "lap_number", "zone_id", "d_m"]] \
        .drop_duplicates()
    return d, ex


def cohort_profiles(long: pd.DataFrame, drivers, zones) -> tuple:
    """(contrasts, verdicts, profiles): M05 judge for downstream stations (strict mode: all
    four methods must be supported; a profile needs a supported exit)."""
    zname = {z.zone_id: z.name for z in zones}
    s = long.copy()
    s["dkey"] = s["d_m"]
    ct = contrast_table(s, {"speed": ("speed_kmh", None, None)}, drivers=drivers,
                        group_cols=("zone_id", "dkey", "method"))
    if not len(ct):
        return ct, pd.DataFrame(), pd.DataFrame()
    ver = verdicts(ct.rename(columns={"dkey": "d_m"}), station_descriptors=("speed",),
                   key_cols=("zone_id", "d_m", "descriptor"), required_methods=len(METHODS))
    ver.insert(1, "zone", ver.zone_id.map(zname))
    prof = []
    for zid, g in ver.groupby("zone_id"):
        g = g.sort_values("d_m")
        seps = np.where(g.verdict == "exceeds", g.direction,
                        np.where(g.verdict == "overlapping", 0.0, np.nan))
        sup = g[g.verdict.isin(["exceeds", "overlapping"])]
        d0 = g.iloc[0]
        far = sup.iloc[-1] if len(sup) else None
        sep_d = g.d_m[np.nan_to_num(np.asarray(seps, float)) != 0]
        prof.append(dict(
            zone_id=zid, zone=zname[zid],
            classification=classify_profile(seps, require_exit=True),
            delta_exit_kmh=d0.get("delta", np.nan), exit_verdict=d0.verdict,
            delta_far_kmh=far.delta if far is not None else np.nan,
            d_far_m=far.d_m if far is not None else np.nan,
            last_separated_d_m=float(sep_d.max()) if len(sep_d) else np.nan,
            unsupported_stations=" ".join(f"{d:g}" for d in
                                          g.d_m[~g.verdict.isin(["exceeds", "overlapping"])])))
    return ct, ver, pd.DataFrame(prof)


def coverage(long: pd.DataFrame) -> pd.DataFrame:
    """Support-label counts per zone, station, method and driver (missing data is reported,
    never filled)."""
    if not len(long):
        return pd.DataFrame()
    return (long.groupby(["zone_id", "d_m", "method", "driver", "support"]).size()
            .rename("laps").reset_index())
