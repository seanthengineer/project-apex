"""M05 phases B-E (called by m05_repeatability.py --stage analyse; not run directly).

Uses the M04 battle-A circuit model and zones unchanged, the eligible laps from the Phase A
audit, and the rules in docs/research/m05/protocol.md.
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from apex.corners.descriptors import lap_zone_table
from apex.corners.registration import (
    DEFAULT_CONFIG,
    METHODS,
    PRIMARY_METHOD,
    car_stations,
    register_all,
)
from apex.corners.telemetry import G0, drop_samples, suspect_samples, unreliable_samples
from apex.repeatability.downstream import (
    OFFSETS_M,
    classify_profile,
    downstream_stations,
    downstream_zones,
    speed_at,
)
from apex.repeatability.stats import (
    contrast_table,
    spearman,
    stratified_signs,
    theil_sen,
    verdicts,
)
from apex.repeatability.timing import (
    line_offsets,
    method_offsets,
    section_threshold_ms,
    zone_times,
)

DRIVERS = ("RUS", "LEC")
STATION_DESC = {e: (f"{e}_m", f"{e}_lo_m", f"{e}_hi_m") for e in
                ("lift", "brake_on", "decel_onset", "brake_off", "min_speed", "pickup",
                 "full_throttle")}
VALUE_DESC = {k: (k, None, None) for k in
              ("approach_ref_speed_kmh", "entry_speed_max_kmh", "speed_drop_kmh",
               "min_speed_kmh", "gear_at_min", "peak_decel_g", "exit_ref_speed_kmh",
               "exit_accel_ms2", "end_speed_kmh")}
OBJECTIVE = {
    "1 entry": ["approach_ref_speed_kmh", "entry_speed_max_kmh", "lift", "brake_on",
                "decel_onset", "speed_drop_kmh", "peak_decel_g"],
    "2 cornering": ["min_speed_kmh", "min_speed", "gear_at_min"],
    "3 exit": ["brake_off", "pickup", "full_throttle", "exit_ref_speed_kmh", "exit_accel_ms2"],
    "4 downstream": ["end_speed_kmh"],
}
MIN_ABS = {"min_speed_kmh": 2.0}         # protocol: 1 km/h quantisation


def register_laps(tels, circuit, eligible):
    tracks, stations = {}, {}
    for r in eligible.itertuples():
        key = (r.driver, int(r.lap_number))
        tracks[key] = register_all(tels[key], circuit.ref, circuit.lines, METHODS,
                                   DEFAULT_CONFIG)
        stations[key] = {m: car_stations(tracks[key][m], tels[key], DEFAULT_CONFIG.lag)
                         for m in METHODS}
        print("registered", key, flush=True)
    return tracks, stations


def descriptor_table(tels, stations, zones, eligible):
    rows = []
    for r in eligible.itertuples():
        key = (r.driver, int(r.lap_number))
        tel = tels[key]
        v = np.where(suspect_samples(tel), np.nan, tel.speed_kmh)
        for m in METHODS:
            d = lap_zone_table(tel, stations[key][m], zones)
            appr, _ = speed_at(stations[key][m], v, [z.entry_ref_m for z in zones])
            d["approach_ref_speed_kmh"] = appr
            d["speed_drop_kmh"] = d["entry_speed_max_kmh"] - d["min_speed_kmh"]
            d["peak_decel_g"] = d["peak_decel_ms2"] / G0
            d.insert(0, "method", m)
            d["segment"] = r.segment
            d["lap_start_s"] = r.lap_start_s
            rows.append(d)
    return pd.concat(rows, ignore_index=True)


def downstream_table(tels, stations, zones, eligible, step_m=10.0):
    """Long table: driver, lap, method, zone, d (m after reference exit), speed, nearest."""
    rows = []
    for z in downstream_zones(zones):
        st = downstream_stations(z)
        d_max = st[-1][0] if st else 0.0
        grid = np.arange(0.0, d_max + 1e-9, step_m)
        summary_d = {d for d, _ in st}
        for r in eligible.itertuples():
            key = (r.driver, int(r.lap_number))
            tel = tels[key]
            v = np.where(suspect_samples(tel), np.nan, tel.speed_kmh)
            for m in METHODS:
                val, near = speed_at(stations[key][m], v, z.exit_ref_m + grid)
                for d, x, nd in zip(grid, val, near):
                    rows.append(dict(driver=r.driver, lap_number=int(r.lap_number),
                                     segment=r.segment, method=m, zone_id=z.zone_id,
                                     zone=z.name, d_m=float(d), station_m=z.exit_ref_m + d,
                                     speed_kmh=x, nearest_sample_m=nd,
                                     summary_station=float(d) in summary_d))
    return pd.DataFrame(rows)


def stage_analyse(session, m04, out: Path):
    a = pickle.loads((out / "audit_bundle.pkl").read_bytes())
    feas = json.loads((out / "feasibility.json").read_text())
    if feas["outcome"] not in ("A", "B"):
        raise SystemExit(f"feasibility gate failed ({feas['outcome']}): analysis not run")
    audit, tels = a["audit"], a["tels"]
    circuit, zones = m04["circuit"], m04["zones"]
    sigma_ms = 1e3 * m04["provenance"]["sigma_eps_s"]
    elig = audit[audit.eligible].sort_values(["driver", "lap_number"]).reset_index(drop=True)
    tracks, stations_raw = register_laps(tels, circuit, elig)
    # Frozen car-feed frames (M05 review, protocol correction B6): every car channel of these
    # samples is unknown. Registration (zone times) keeps the raw lap; descriptors, downstream
    # speeds and figures use the lap with the unreliable car samples removed.
    tels_raw = {k: tels[k] for k in stations_raw}
    tels, stations, frozen = {}, {}, []
    for k, st in stations_raw.items():
        bad = unreliable_samples(tels_raw[k])
        tels[k] = drop_samples(tels_raw[k], bad)
        stations[k] = {m: s[~bad] for m, s in st.items()}
        for i in np.flatnonzero(bad):
            frozen.append(dict(driver=k[0], lap_number=k[1], t=tels_raw[k].car_t[i],
                               station_D=st[PRIMARY_METHOD][i],
                               speed_kmh=tels_raw[k].speed_kmh[i], rpm=tels_raw[k].rpm[i],
                               throttle_pct=tels_raw[k].throttle_pct[i],
                               brake=bool(tels_raw[k].brake[i]),
                               m04_rule=bool(suspect_samples(tels_raw[k])[i])))
    frozen = pd.DataFrame(frozen)
    frozen.to_csv(out / "unreliable_samples.csv", index=False)

    # ---- Phase B: descriptors per lap, zone and method
    desc = descriptor_table(tels, stations, zones, elig)
    desc.to_csv(out / "descriptors_all_laps.csv", index=False)
    # registration sensitivity of station events: per lap, spread across methods
    sens = []
    for e in STATION_DESC:
        piv = desc.pivot_table(index=["driver", "lap_number", "zone_id"], columns="method",
                               values=f"{e}_m")
        sp = (piv.max(axis=1) - piv.min(axis=1)).rename("spread_m").reset_index()
        sp["event"] = e
        sens.append(sp)
    sens = pd.concat(sens, ignore_index=True)
    sens.to_csv(out / "event_method_spread.csv", index=False)

    # ---- Phase C: within vs between driver
    ct = contrast_table(desc, STATION_DESC | VALUE_DESC, drivers=DRIVERS)
    ct.to_csv(out / "contrasts_all_methods.csv", index=False)
    # every descriptor must separate under all four methods (station membership and
    # reference-station interpolation both depend on registration)
    ver = verdicts(ct, station_descriptors=tuple(STATION_DESC) + tuple(VALUE_DESC),
                   min_abs=MIN_ABS)
    prim = desc[desc.method == PRIMARY_METHOD]
    strat = []
    for v in ver.itertuples():
        col = STATION_DESC.get(v.descriptor, VALUE_DESC.get(v.descriptor))[0]
        s = stratified_signs(prim[prim.zone_id == v.zone_id], col, drivers=DRIVERS)
        same = sum(np.sign(x) == np.sign(v.delta) for x in s.values()) \
            if np.isfinite(v.delta) else 0
        strat.append(dict(segments_tested=len(s), segments_same_sign=int(same),
                          segment_deltas=" ".join(f"{k}:{x:+.1f}" for k, x in s.items())))
    ver = pd.concat([ver, pd.DataFrame(strat)], axis=1)
    ver["objective"] = ver["descriptor"].map({d: o for o, ds in OBJECTIVE.items() for d in ds})
    ver["segment_status"] = np.where(
        ver.verdict != "exceeds", "",
        np.where(ver.segments_same_sign == ver.segments_tested, "all segments agree",
                 np.where(ver.segments_same_sign == 0, "segment-confounded",
                          "segments disagree")))
    zname = {z.zone_id: z.name for z in zones}
    ver.insert(1, "zone", ver.zone_id.map(zname))
    ver.to_csv(out / "verdicts.csv", index=False)
    pc = ct[(ct.method == PRIMARY_METHOD) & (ct.status == "ok")]
    multiplicity = dict(contrasts=int(len(pc)),
                        separated_primary=int((pc.separation != 0).sum()),
                        expected_if_exchangeable=float(pc.p_separation.sum()),
                        exceeds=int((ver.verdict == "exceeds").sum()))

    # ---- Phase D: downstream
    ds = downstream_table(tels, stations, zones, elig)
    ds.to_csv(out / "downstream_long.csv", index=False)
    summ = ds[ds.summary_station].copy()
    summ["dkey"] = summ["d_m"]
    dct = contrast_table(summ, {"speed": ("speed_kmh", None, None)}, drivers=DRIVERS,
                         group_cols=("zone_id", "dkey", "method"))
    dct.to_csv(out / "downstream_contrasts_all_methods.csv", index=False)
    dver = verdicts(dct.rename(columns={"dkey": "d_m"}), station_descriptors=("speed",),
                    key_cols=("zone_id", "d_m", "descriptor"))
    dver.insert(1, "zone", dver.zone_id.map(zname))
    profiles = []
    for zid, g in dver.groupby("zone_id"):
        g = g.sort_values("d_m")
        seps = np.where(g.verdict == "exceeds", g.direction, 0)
        d0 = g.iloc[0]
        far = g[g.verdict != "too few laps"].iloc[-1]
        profiles.append(dict(zone_id=zid, zone=zname[zid], classification=classify_profile(
            seps), delta_exit_kmh=d0.delta, delta_far_kmh=far.delta, d_far_m=far.d_m,
            change_kmh=far.delta - d0.delta,
            last_separated_d_m=float(g.d_m[seps != 0].max()) if np.any(seps != 0)
            else np.nan))
    profiles = pd.DataFrame(profiles)
    dver.to_csv(out / "downstream_verdicts.csv", index=False)
    profiles.to_csv(out / "downstream_profiles.csv", index=False)
    assoc = []
    sp = summ[summ.method == PRIMARY_METHOD].pivot_table(
        index=["driver", "lap_number", "zone_id"], columns="d_m", values="speed_kmh")
    for (drv, zid), g in sp.groupby(level=[0, 2]):
        for d in [c for c in g.columns if c > 0]:
            gain = g[d] - g[0.0]
            assoc.append(dict(driver=drv, zone_id=zid, zone=zname[zid], d_m=d,
                              n=int(gain.notna().sum()),
                              spearman_exit_vs_speed=spearman(g[0.0], g[d]),
                              spearman_exit_vs_gain_coupled=spearman(g[0.0], gain)))
    assoc = pd.DataFrame(assoc)
    assoc.to_csv(out / "downstream_association.csv", index=False)

    # ---- Phase E: timing
    lt = elig[["driver", "lap_number", "segment", "lap_start_s", "lap_time_ms", "sector1_ms",
               "sector2_ms", "sector3_ms"]].copy()
    for c in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
        lt[c] = lt[c].astype(float)
    lt["method"] = "official"
    lt["zone_id"] = 0
    sct = contrast_table(lt, {c: (c, None, None) for c in ("sector1_ms", "sector2_ms",
                                                            "sector3_ms", "lap_time_ms")},
                         drivers=DRIVERS)
    sver = verdicts(sct, primary="official")
    sver["segment_deltas"] = [" ".join(f"{k}:{x:+.0f}" for k, x in stratified_signs(
        lt, d, drivers=DRIVERS).items()) for d in sver.descriptor]
    trend = []
    for drv, g in lt.groupby("driver"):
        for c in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
            trend.append(dict(driver=drv, quantity=c, n=len(g), theil_sen_ms_per_min=60 *
                              theil_sen(g.lap_start_s, g[c])))
    trend = pd.DataFrame(trend)
    # POST-HOC sensitivity (protocol amendment 3): remove a common track-evolution trend,
    # the mean of the two drivers' Theil-Sen slopes, referenced to the session-median time
    adj = lt.copy()
    t_ref = float(np.median(adj.lap_start_s))
    for c in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
        slope = trend[trend.quantity == c].theil_sen_ms_per_min.mean() / 60.0
        adj[c] = adj[c] - slope * (adj.lap_start_s - t_ref)
    act = contrast_table(adj, {c: (c, None, None) for c in ("sector1_ms", "sector2_ms",
                                                            "sector3_ms", "lap_time_ms")},
                         drivers=DRIVERS)
    aver = verdicts(act, primary="official")
    aver["segment_deltas"] = [" ".join(f"{k}:{x:+.0f}" for k, x in stratified_signs(
        adj, d, drivers=DRIVERS).items()) for d in aver.descriptor]
    aver.to_csv(out / "sector_verdicts_evolution_adjusted.csv", index=False)
    loff = line_offsets(tracks, {k: tels[k].raw.anchors for k in tracks}, circuit.lines)
    loff.to_csv(out / "line_offsets.csv", index=False)
    loff_sum = (loff.groupby(["method", "line", "driver"])["offset_m"]
                .agg(median_m="median", min_m="min", max_m="max", n="count").reset_index())
    loff_sum.to_csv(out / "line_offsets_summary.csv", index=False)
    ranks = []
    m04_laps = {"RUS": 25, "LEC": 22}
    for (zid, drv), g in prim.groupby(["zone_id", "driver"]):
        x = g.set_index("lap_number")
        for dsc in ("min_speed_kmh", "entry_speed_max_kmh", "exit_ref_speed_kmh",
                    "end_speed_kmh"):
            v = x[dsc].dropna()
            if m04_laps[drv] in v.index:
                ranks.append(dict(zone_id=zid, zone=zname[zid], driver=drv, descriptor=dsc,
                                  m04_lap=m04_laps[drv], m04_value=v[m04_laps[drv]],
                                  driver_median=v.median(), driver_min=v.min(),
                                  driver_max=v.max(), n=len(v),
                                  rank_from_top=int((v > v[m04_laps[drv]]).sum()) + 1))
    ranks = pd.DataFrame(ranks)
    ranks.to_csv(out / "m04_lap_in_distribution.csv", index=False)
    zt = []
    for r in elig.itertuples():
        key = (r.driver, int(r.lap_number))
        for m in METHODS:
            for z, t in zip(zones, zone_times(tracks[key][m], zones)):
                zt.append(dict(driver=r.driver, lap_number=int(r.lap_number),
                               segment=r.segment, method=m, zone_id=z.zone_id, zone=z.name,
                               time_s=t))
    zt = pd.DataFrame(zt)
    zt["time_ms"] = 1e3 * zt.time_s
    zct = contrast_table(zt, {"zone_time_ms": ("time_ms", None, None)}, drivers=DRIVERS)
    rows = []
    for zid, g in zct.groupby("zone_id"):
        ok = g[g.status == "ok"]
        thr = section_threshold_ms(int(ok.n_a.min()), int(ok.n_b.min()), sigma_ms)
        seps = ok.separation.to_numpy(float)
        signs = np.sign(ok.delta.to_numpy(float))
        supported = bool(len(ok) == len(METHODS) and np.all(seps == seps[0]) and seps[0] != 0
                         and np.all(signs == signs[0]) and ok.delta.abs().min() > thr)
        p = ok[ok.method == PRIMARY_METHOD].iloc[0]
        rows.append(dict(zone_id=zid, zone=zname[zid], delta_D_ms=p.delta,
                         delta_min_ms=ok.delta.min(), delta_max_ms=ok.delta.max(),
                         s_w_D_ms=p.s_w, range_a_D_ms=p.range_a, range_b_D_ms=p.range_b,
                         methods_separated=int(np.sum(seps != 0)), threshold_ms=thr,
                         status="supported (bounded)" if supported else "unresolved"))
    zsum = pd.DataFrame(rows)
    moff = method_offsets(zt)
    moff_drv = method_offsets(zt, by_driver=True)
    lap_spread = (zt.pivot_table(index=["driver", "lap_number", "zone_id"], columns="method",
                                 values="time_ms").pipe(lambda p: p.max(axis=1) - p.min(axis=1))
                  .rename("method_spread_ms").reset_index())
    for name, df in (("sector_contrasts", sct), ("sector_verdicts", sver),
                     ("track_evolution", trend), ("zone_times", zt),
                     ("zone_time_contrasts", zct), ("zone_time_summary", zsum),
                     ("method_offsets", moff), ("method_offsets_by_driver", moff_drv),
                     ("zone_time_method_spread", lap_spread)):
        df.to_csv(out / f"{name}.csv", index=False)

    meta = dict(feasibility=feas, multiplicity=multiplicity, sigma_eps_ms=sigma_ms,
                methods=list(METHODS), primary=PRIMARY_METHOD, offsets_m=list(OFFSETS_M),
                eligible_laps={d: elig[elig.driver == d].lap_number.tolist() for d in DRIVERS},
                unreliable_samples={d: int((frozen.driver == d).sum()) for d in DRIVERS},
                unreliable_by_m04_rule={d: int(frozen[frozen.driver == d].m04_rule.sum())
                                        for d in DRIVERS})
    (out / "analysis_meta.json").write_text(json.dumps(meta, indent=2, default=float))
    bundle = dict(audit=audit, elig=elig, tels=tels, tracks=tracks, stations=stations,
                  tels_raw=tels_raw, stations_raw=stations_raw, unreliable=frozen,
                  desc=desc, contrasts=ct, verdicts=ver, downstream=ds, dverdicts=dver,
                  profiles=profiles, assoc=assoc, sectors=lt, sector_verdicts=sver,
                  trend=trend, zone_times=zt, zone_summary=zsum, method_offsets=moff,
                  method_offsets_by_driver=moff_drv, sector_verdicts_adj=aver,
                  line_offsets=loff, line_offsets_summary=loff_sum, m04_ranks=ranks,
                  event_spread=sens, meta=meta, circuit=circuit, zones=zones,
                  provenance=m04["provenance"])
    (out / "analysis_bundle.pkl").write_bytes(pickle.dumps(bundle))
    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print("\nmultiplicity:", multiplicity)
        print(ver[ver.verdict == "exceeds"][["zone", "descriptor", "delta", "s_w", "n_a", "n_b",
                                             "methods_separated", "segment_status",
                                             "segment_deltas"]].to_string(index=False))
        print("\nsectors:\n", sver[["descriptor", "verdict", "delta", "s_w", "n_a", "n_b",
                                    "segment_deltas"]].to_string(index=False))
        print("\ntrend:\n", trend.to_string(index=False))
        print("\nsectors, evolution-adjusted (post hoc):\n", aver[[
            "descriptor", "verdict", "delta", "s_w", "segment_deltas"]].to_string(index=False))
        print("\nline offsets:\n", loff_sum.to_string(index=False))
        print("\nzone times:\n", zsum.to_string(index=False))
        print("\nprofiles:\n", profiles.to_string(index=False))
