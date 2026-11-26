"""M05 phases B-E (called by m05_repeatability.py --stage analyse; not run directly).

Uses the M04 battle-A circuit model and zones unchanged, the eligible laps from the Phase A
audit, and the rules in docs/research/m05/protocol.md, including amendment D (26 Nov 2026):

  * unreliable car samples (M04 stale rules + frozen frames, and any sample a second
    stale-rule pass flags on the cleaned lap) are removed BEFORE registration, so no
    registration method integrates a frozen speed (audit F1);
  * descriptors, downstream speeds and verdicts use the gap-aware rules (apex.corners.gaps,
    GapPolicy): nothing is interpolated or held across removed data (F3, F4), and a station
    descriptor needs all four methods to be supported (F7);
  * the bridge across each removed interval is a model estimate; its registration effect is
    bounded per lap and method by superposed single-gap stress tests, and verdicts are
    re-judged with interval-valued speeds (F1);
  * a station-perturbation sweep finds the smallest driver-specific shift that breaks each
    headline verdict (F5);
  * the published rules are re-run on the cleaned registration to attribute each change.
"""

from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from apex.corners.descriptors import lap_zone_table
from apex.corners.gaps import (
    GapPolicy,
    bridge_distance_bound,
    bridged_lap,
    interp_supported,
    removed_between,
    removed_intervals,
    speed_support,
)
from apex.corners.registration import (
    DEFAULT_CONFIG,
    METHODS,
    PRIMARY_METHOD,
    car_stations,
    register_all,
    stations_at,
)
from apex.corners.telemetry import (
    G0,
    drop_samples,
    suspect_samples,
    unreliable_samples,
)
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
GAPS = GapPolicy(max_dt_s=0.6)           # amendment D: cadence limit ~ p99 raw spacing
A_UP, A_DOWN = 1.5 * G0, 6.0 * G0        # bridge stress tests: monotone, |a| limits
SHIFTS_M = (1.0, 2.0, 3.0, 5.0, 8.0)     # F5 station-perturbation sweep


# ------------------------------------------------------------------ cleaning, registration
MIN_RETAINED = 3       # fewest car samples a cleaned lap needs (interpolation, integration)


def clean_laps(tels_raw: dict):
    """Remove unreliable car samples; repeat the M04 stale rules on the cleaned lap until no
    new sample is flagged (a checked fixed point: each pass removes at least one sample, so
    it ends within len(lap) passes), so that no NaN speed is left inside a cleaned lap (one
    quality mask, defined on the raw lap). A lap left with fewer than MIN_RETAINED samples is
    reported as unusable and not returned. Returns cleaned laps, raw masks and an audit."""
    clean, masks, rows = {}, {}, []
    for k, raw in tels_raw.items():
        n = len(raw.car_t)
        mask = unreliable_samples(raw).copy()
        first = int(mask.sum())
        passes, converged = 0, False
        while not converged:
            if passes > n:
                raise RuntimeError(f"quality mask did not converge for {k}")
            if int((~mask).sum()) < MIN_RETAINED:
                break
            extra = suspect_samples(drop_samples(raw, mask))
            converged = not extra.any()
            if not converged:
                mask[np.flatnonzero(~mask)[extra]] = True
                passes += 1
        usable = int((~mask).sum()) >= MIN_RETAINED
        rows.append(dict(driver=k[0], lap_number=k[1], samples=n, removed=int(mask.sum()),
                         first_pass=first, second_pass=int(mask.sum()) - first,
                         extra_passes=passes, usable=usable,
                         status="ok" if usable else f"unusable: < {MIN_RETAINED} samples left"))
        masks[k] = mask
        if usable:
            clean[k] = drop_samples(raw, mask)
    return clean, masks, pd.DataFrame(rows)


def clean_and_register(tels_raw: dict, circuit, keys):
    """Amendment D1: clean first, then register the CLEANED laps (never the raw ones).
    Returns cleaned laps, masks, audit, the usable keys, tracks and stations."""
    tels, masks, removal = clean_laps({k: tels_raw[k] for k in keys})
    usable = [k for k in keys if k in tels]
    tracks, stations = register_laps(tels, circuit, usable, label="(cleaned)")
    return tels, masks, removal, usable, tracks, stations


def register_laps(tels, circuit, keys, *, label=""):
    tracks, stations = {}, {}
    for key in keys:
        tracks[key] = register_all(tels[key], circuit.ref, circuit.lines, METHODS,
                                   DEFAULT_CONFIG)
        stations[key] = {m: car_stations(tracks[key][m], tels[key], DEFAULT_CONFIG.lag)
                         for m in METHODS}
    print("registered", len(keys), "laps", label, flush=True)
    return tracks, stations


def _speed(tel):
    return np.where(suspect_samples(tel), np.nan, tel.speed_kmh)


# ------------------------------------------------------------------ descriptors, downstream
def descriptor_table(tels, stations, zones, keys, eligible, *, gaps=GAPS):
    seg = eligible.set_index(["driver", "lap_number"])
    rows = []
    for key in keys:
        tel = tels[key]
        v = _speed(tel)
        ra = removed_between(tel)
        for m in METHODS:
            st = stations[key][m]
            d = lap_zone_table(tel, st, zones, gaps=gaps)
            refs = [z.entry_ref_m for z in zones]
            if gaps is None:
                appr, _ = speed_at(st, v, refs)
            else:
                appr, _, _, sup = speed_at(st, v, refs, removed_after=ra, return_support=True)
                d["approach_ref_support"] = sup
            d["approach_ref_speed_kmh"] = appr
            d["speed_drop_kmh"] = d["entry_speed_max_kmh"] - d["min_speed_kmh"]
            d["peak_decel_g"] = d["peak_decel_ms2"] / G0
            d.insert(0, "method", m)
            d["segment"] = seg.loc[key, "segment"]
            d["lap_start_s"] = seg.loc[key, "lap_start_s"]
            rows.append(d)
    return pd.concat(rows, ignore_index=True)


def downstream_table(tels, stations, zones, keys, eligible, *, gaps=GAPS, step_m=10.0,
                     max_bracket_m=None):
    """Long table: driver, lap, method, zone, d (m after reference exit), speed, support."""
    seg = eligible.set_index(["driver", "lap_number"])["segment"]
    rows = []
    for z in downstream_zones(zones):
        st = downstream_stations(z)
        d_max = st[-1][0] if st else 0.0
        grid = np.arange(0.0, d_max + 1e-9, step_m)
        summary_d = {d for d, _ in st}
        for key in keys:
            tel = tels[key]
            v = _speed(tel)
            ra = removed_between(tel)
            for m in METHODS:
                if gaps is None:
                    val, near = speed_at(stations[key][m], v, z.exit_ref_m + grid)
                    gap, sup = np.full(len(grid), np.nan), np.full(len(grid), "n/a")
                else:
                    val, near, gap, sup = speed_at(stations[key][m], v, z.exit_ref_m + grid,
                                                   removed_after=ra, return_support=True,
                                                   max_bracket_m=max_bracket_m)
                for d, x, nd, gp, sp in zip(grid, val, near, gap, sup):
                    rows.append(dict(driver=key[0], lap_number=key[1], segment=seg.loc[key],
                                     method=m, zone_id=z.zone_id, zone=z.name, d_m=float(d),
                                     station_m=z.exit_ref_m + d, speed_kmh=x,
                                     nearest_sample_m=nd, bracket_m=gp, support=sp,
                                     summary_station=float(d) in summary_d))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ verdicts
def judge(desc, ds, zones, *, strict=True):
    """Contrasts and verdicts for corner descriptors and downstream stations.
    strict (amendment D): all four methods must be supported for an all-method verdict, and
    a downstream profile needs a supported exit; otherwise the published rules."""
    req = len(METHODS) if strict else None
    zname = {z.zone_id: z.name for z in zones}
    ct = contrast_table(desc, STATION_DESC | VALUE_DESC, drivers=DRIVERS)
    ver = verdicts(ct, station_descriptors=tuple(STATION_DESC) + tuple(VALUE_DESC),
                   min_abs=MIN_ABS, required_methods=req)
    ver.insert(1, "zone", ver.zone_id.map(zname))
    summ = ds[ds.summary_station].copy()
    summ["dkey"] = summ["d_m"]
    dct = contrast_table(summ, {"speed": ("speed_kmh", None, None)}, drivers=DRIVERS,
                         group_cols=("zone_id", "dkey", "method"))
    dver = verdicts(dct.rename(columns={"dkey": "d_m"}), station_descriptors=("speed",),
                    key_cols=("zone_id", "d_m", "descriptor"), required_methods=req)
    dver.insert(1, "zone", dver.zone_id.map(zname))
    profiles = []
    for zid, g in dver.groupby("zone_id"):
        g = g.sort_values("d_m")
        if strict:
            seps = np.where(g.verdict == "exceeds", g.direction,
                            np.where(g.verdict == "overlapping", 0.0, np.nan))
        else:
            seps = np.where(g.verdict == "exceeds", g.direction, 0)
        sup = g[g.verdict.isin(["exceeds", "overlapping"])]
        d0 = g.iloc[0]
        far = sup.iloc[-1] if len(sup) else None
        sep_d = g.d_m[np.nan_to_num(np.asarray(seps, float)) != 0]
        profiles.append(dict(
            zone_id=zid, zone=zname[zid],
            classification=classify_profile(seps, require_exit=strict),
            delta_exit_kmh=d0.get("delta", np.nan),
            exit_verdict=d0.verdict,
            delta_far_kmh=far.delta if far is not None else np.nan,
            d_far_m=far.d_m if far is not None else np.nan,
            change_kmh=(far.delta - d0.get("delta", np.nan)) if far is not None else np.nan,
            last_separated_d_m=float(sep_d.max()) if len(sep_d) else np.nan,
            unsupported_stations=" ".join(f"{d:g}" for d in
                                          g.d_m[~g.verdict.isin(["exceeds", "overlapping"])])))
    return ct, ver, dct, dver, pd.DataFrame(profiles)


def add_strata(ver, desc):
    prim = desc[desc.method == PRIMARY_METHOD]
    strat = []
    for v in ver.itertuples():
        col = STATION_DESC.get(v.descriptor, VALUE_DESC.get(v.descriptor))[0]
        s = stratified_signs(prim[prim.zone_id == v.zone_id], col, drivers=DRIVERS)
        same = sum(np.sign(x) == np.sign(v.delta) for x in s.values()) \
            if np.isfinite(v.delta) else 0
        strat.append(dict(segments_tested=len(s), segments_same_sign=int(same),
                          segment_deltas=" ".join(f"{k}:{x:+.1f}" for k, x in s.items())))
    ver = pd.concat([ver.reset_index(drop=True), pd.DataFrame(strat)], axis=1)
    ver["objective"] = ver["descriptor"].map({d: o for o, ds in OBJECTIVE.items() for d in ds})
    ver["segment_status"] = np.where(
        ver.verdict != "exceeds", "",
        np.where(ver.segments_same_sign == ver.segments_tested, "all segments agree",
                 np.where(ver.segments_same_sign == 0, "segment-confounded",
                          "segments disagree")))
    return ver


def verdict_keys(ver, dver):
    """Headline set: corner contrasts that exceed and separated downstream stations."""
    a = {("corner", int(r.zone_id), r.descriptor) for r in ver.itertuples()
         if r.verdict == "exceeds"}
    b = {("downstream", int(r.zone_id), float(r.d_m)) for r in dver.itertuples()
         if r.verdict == "exceeds"}
    return a | b


def verdict_lookup(ver, dver):
    out = {}
    for r in ver.itertuples():
        out[("corner", int(r.zone_id), r.descriptor)] = (r.verdict, getattr(r, "direction", 0))
    for r in dver.itertuples():
        out[("downstream", int(r.zone_id), float(r.d_m))] = (r.verdict,
                                                              getattr(r, "direction", 0))
    return out


# ------------------------------------------------------------------ F1 bridge audit, bands
def gap_audit(tels_raw, masks, tracks, tels):
    """Per interior removed interval: neighbours, speeds, pedal states, kinematic and hold
    bounds, and the distance the independent position feed (C, D) shows across the gap
    against the linear speed bridge. A baseline of the same comparison over gap-free windows
    of similar duration in the same lap gives the size of the disagreement without gaps."""
    lag = DEFAULT_CONFIG.lag
    rows, base = [], []
    for k, raw in tels_raw.items():
        if k not in tracks:
            continue
        for g in removed_intervals(raw, masks[k]):
            if g["i_prev"] is None or g["i_next"] is None:
                continue
            ip, inx = g["i_prev"], g["i_next"]
            T = g["t_next"] - g["t_prev"]
            v0, v1 = g["v_prev_kmh"] / 3.6, g["v_next_kmh"] / 3.6
            lin = 0.5 * (v0 + v1) * T
            r = dict(driver=k[0], lap_number=k[1], n_removed=g["n_removed"], gap_s=T,
                     v_prev_kmh=g["v_prev_kmh"], v_next_kmh=g["v_next_kmh"],
                     throttle_prev=raw.throttle_pct[ip], throttle_next=raw.throttle_pct[inx],
                     brake_prev=bool(raw.brake[ip]), brake_next=bool(raw.brake[inx]),
                     station_D_m=float(stations_at(tracks[k]["D"],
                                                   np.array([g["t_prev"] + lag]))[0]),
                     linear_bridge_m=lin,
                     baseline_matched=bool(0.5 <= T <= 2.5),
                     hold_bound_m=bridge_distance_bound(v0, v1, T, np.inf, np.inf),
                     kinematic_bound_m=bridge_distance_bound(v0, v1, T, A_UP, A_DOWN))
            for m in ("C", "D"):
                s = stations_at(tracks[k][m], np.array([g["t_prev"], g["t_next"]]) + lag)
                r[f"position_progress_{m}_m"] = float(s[1] - s[0])
                r[f"residual_{m}_m"] = float(s[1] - s[0] - lin)
            rows.append(r)
        # baseline: gap-free windows of 0.5-2.5 s between retained samples
        tel = tels[k]
        ra = removed_between(tel)
        t, v = tel.car_t, tel.raw.speed_ms
        csum = np.concatenate([[0], np.cumsum(ra)])
        for i in range(0, len(t) - 1, 3):
            for j in range(i + 2, min(i + 12, len(t))):
                T = t[j] - t[i]
                if T < 0.5 or T > 2.5 or csum[j] - csum[i] > 0:
                    continue
                lin = 0.5 * (v[i] + v[j]) * T            # same two-point bridge, no gap
                s = stations_at(tracks[k]["D"], np.array([t[i], t[j]]) + lag)
                base.append(dict(driver=k[0], lap_number=k[1], dt_s=T,
                                 residual_D_m=float(s[1] - s[0] - lin)))
    return pd.DataFrame(rows), pd.DataFrame(base)


LIMITS = {"kinematic": dict(a_up=A_UP, a_down=A_DOWN),
          "hold": dict(a_up=np.inf, a_down=np.inf)}


def bridge_bands(tels_raw, masks, tels, tracks, circuit):
    """Bridge-uncertainty ENVELOPE per lap and method: a station half-width at every retained
    car sample. Each removed interval is re-bridged on its own with BOTH extreme monotone
    histories ('early' and 'late') under each limit (kinematic: +1.5 g / -6 g; hold:
    unlimited); the half-width is the sum over gaps of the larger |station change| of the
    two (independent gap variation, worst direction per target). The envelope is checked
    against mixed all-gap scenarios (all early, all late, alternating) re-registered at once;
    any excess is reported, so the envelope is a scenario sensitivity, not a proven bound."""
    lag = DEFAULT_CONFIG.lag
    bands = {name: {} for name in LIMITS}
    check = []
    for k, tel in tels.items():
        gl = [g for g in removed_intervals(tels_raw[k], masks[k])
              if g["i_prev"] is not None and g["i_next"] is not None]
        tq = tel.car_t + lag
        base = {m: stations_at(tracks[k][m], tq) for m in METHODS}
        for name in LIMITS:
            bands[name][k] = {m: np.zeros(len(tq)) for m in METHODS}
        if not gl:
            continue

        def shift(modes, lim):
            tr = register_all(bridged_lap(tel, gl, modes, **lim), circuit.ref, circuit.lines,
                              METHODS, DEFAULT_CONFIG)
            return {m: np.nan_to_num(stations_at(tr[m], tq) - base[m]) for m in METHODS}

        for name, lim in LIMITS.items():
            for gi in range(len(gl)):
                resp = []
                for mode in ("early", "late"):
                    modes = [None] * len(gl)
                    modes[gi] = mode
                    resp.append(shift(modes, lim))
                for m in METHODS:
                    bands[name][k][m] += np.maximum(np.abs(resp[0][m]), np.abs(resp[1][m]))
            for scen, modes in (("all early", ["early"] * len(gl)),
                                ("all late", ["late"] * len(gl)),
                                ("alternating", ["early" if i % 2 == 0 else "late"
                                                 for i in range(len(gl))])):
                d = shift(modes, lim)
                for m in METHODS:
                    check.append(dict(driver=k[0], lap_number=k[1], limit=name, scenario=scen,
                                      method=m, gaps=len(gl),
                                      max_halfwidth_m=float(bands[name][k][m].max()),
                                      max_scenario_shift_m=float(np.abs(d[m]).max()),
                                      max_excess_over_envelope_m=float(np.max(
                                          np.abs(d[m]) - bands[name][k][m]))))
        print("bridge bands", k, flush=True)
    return bands["kinematic"], bands["hold"], pd.DataFrame(check)


def interval_speed(tel, st, half, target, max_dist_m=60.0):
    """Range [lo, hi] of supported speed over all times whose station band [st - half,
    st + half] covers the target station: from the time the upper band edge reaches the
    target to the time the lower edge does (band edges made monotone). NaN if that time
    interval touches any unsupported stretch (removed or invalid samples)."""
    v = _speed(tel)
    F, okF = speed_support(v, removed_between(tel))
    t = np.asarray(tel.car_t, float)
    st, half = np.asarray(st, float), np.asarray(half, float)
    ok = np.isfinite(st) & np.isfinite(half)
    if ok.sum() < 2 or F.size == 0:
        return np.nan, np.nan
    sF = st[F][np.isfinite(st[F])]
    if sF.size == 0 or np.min(np.abs(sF - target)) > max_dist_m:   # protocol 60 m rule
        return np.nan, np.nan
    up = np.maximum.accumulate(st[ok] + half[ok])
    dn = np.maximum.accumulate(st[ok] - half[ok])
    if not (dn[0] <= target <= up[-1]):
        return np.nan, np.nan
    t_lo = float(np.interp(target, up, t[ok]))
    t_hi = float(np.interp(target, dn, t[ok]))
    t_lo, t_hi = min(t_lo, t_hi), max(t_lo, t_hi)
    tf = t[F]
    inside = (tf > t_lo) & (tf < t_hi)
    q = np.r_[t_lo, tf[inside], t_hi]
    vq, _ = interp_supported(tf, v[F], okF, q)
    j0 = int(np.searchsorted(tf, t_lo, side="right")) - 1
    j1 = int(np.searchsorted(tf, t_hi, side="left"))
    pairs = okF[max(j0, 0):max(min(j1, len(okF)), 0)]
    if not np.all(np.isfinite(vq)) or (pairs.size and not pairs.all()):
        return np.nan, np.nan
    return float(vq.min()), float(vq.max())


def banded_verdicts(tels, stations, bands, zones, keys, eligible):
    """Station-read speeds as intervals under the bridge bands; separation judged on the
    intervals (brackets, conservative) under all four methods."""
    seg = eligible.set_index(["driver", "lap_number"])["segment"]
    rows = []
    targets = []
    for z in zones:
        targets += [("corner", z.zone_id, "approach_ref_speed_kmh", z.entry_ref_m),
                    ("corner", z.zone_id, "exit_ref_speed_kmh", z.exit_ref_m),
                    ("corner", z.zone_id, "end_speed_kmh", z.end_m)]
    for z in downstream_zones(zones):
        for d, s in downstream_stations(z):
            targets.append(("downstream", z.zone_id, float(d), s))
    for key in keys:
        for m in METHODS:
            st, half = stations[key][m], bands[key][m]
            for kind, zid, name, s in targets:
                lo, hi = interval_speed(tels[key], st, half, s)
                rows.append(dict(kind=kind, zone_id=zid, name=name, driver=key[0],
                                 lap_number=key[1], segment=seg.loc[key], method=m,
                                 lo=lo, hi=hi, mid=0.5 * (lo + hi)))
    long = pd.DataFrame(rows)
    out = []
    for (kind, zid, name), g in long.groupby(["kind", "zone_id", "name"]):
        ct = contrast_table(g, {"x": ("mid", "lo", "hi")}, drivers=DRIVERS,
                            group_cols=("zone_id", "method"))
        v = verdicts(ct, station_descriptors=("x",), required_methods=len(METHODS))
        r = v.iloc[0]
        out.append(dict(kind=kind, zone_id=zid, name=name, verdict=r.verdict,
                        direction=r.get("direction", 0), delta=r.get("delta", np.nan),
                        methods_separated=r.get("methods_separated", np.nan)))
    return long, pd.DataFrame(out)


# ------------------------------------------------------------------ F5 station perturbations
def perturbed(stations, keys, driver, delta, pattern, lines, length):
    """Stations of `driver` shifted by delta (m): 'const' everywhere, or 'tent', which is
    zero at the anchored lines (start, S1, S2, finish) and delta midway between them."""
    anchors = np.array([0.0, lines.s1, lines.s2, length])
    mid = 0.5 * (anchors[:-1] + anchors[1:])
    xs = np.r_[anchors, mid]
    ys = np.r_[np.zeros(len(anchors)), np.ones(len(mid))]
    o = np.argsort(xs)
    xs, ys = xs[o], ys[o]
    out = {}
    for key in keys:
        out[key] = {}
        for m, st in stations[key].items():
            if key[0] != driver:
                out[key][m] = st
            elif pattern == "const":
                out[key][m] = st + delta
            else:
                out[key][m] = st + delta * np.interp(np.mod(st, length), xs, ys)
    return out


def perturbation_sweep(tels, stations, zones, keys, eligible, circuit, headline):
    rows = []
    for pattern in ("const", "tent"):
        for driver in DRIVERS:
            for sign in (+1, -1):
                for d in SHIFTS_M:
                    st = perturbed(stations, keys, driver, sign * d, pattern, circuit.lines,
                                   circuit.lines.length)
                    desc = descriptor_table(tels, st, zones, keys, eligible)
                    ds = downstream_table(tels, st, zones, keys, eligible)
                    _, ver, _, dver, _ = judge(desc, ds, zones)
                    look = verdict_lookup(ver, dver)
                    for h in headline:
                        vv = look.get(h, ("missing", 0))
                        rows.append(dict(pattern=pattern, shifted=driver, shift_m=sign * d,
                                         kind=h[0], zone_id=h[1], item=h[2],
                                         verdict=vv[0], direction=vv[1]))
                print("sweep", pattern, driver, sign, flush=True)
    return pd.DataFrame(rows)


def breaking_shift(sweep, base_look):
    """Smallest |shift| at which each headline verdict stops being 'exceeds' in its base
    direction, per pattern and shifted driver (NaN: survives every tested shift)."""
    rows = []
    for (pattern, drv, kind, zid, item), g in sweep.groupby(
            ["pattern", "shifted", "kind", "zone_id", "item"]):
        base = base_look.get((kind, zid, item), ("", 0))
        bad = g[~((g.verdict == "exceeds") & (g.direction == base[1]))]
        rows.append(dict(pattern=pattern, shifted=drv, kind=kind, zone_id=zid, item=item,
                         base_verdict=base[0],
                         breaks_at_abs_shift_m=float(bad.shift_m.abs().min()) if len(bad)
                         else np.nan))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ timing
def zone_time_summary(zct, zname, sigma_ms):
    rows = []
    for zid, g in zct.groupby("zone_id"):
        ok = g[g.status == "ok"]
        p = ok[ok.method == PRIMARY_METHOD]
        if len(ok) < len(METHODS) or p.empty:
            rows.append(dict(zone_id=zid, zone=zname[zid], status="unsupported",
                             methods_supported=len(ok)))
            continue
        p = p.iloc[0]
        thr = section_threshold_ms(int(ok.n_a.min()), int(ok.n_b.min()), sigma_ms)
        seps = ok.separation.to_numpy(float)
        signs = np.sign(ok.delta.to_numpy(float))
        supported = bool(np.all(seps == seps[0]) and seps[0] != 0
                         and np.all(signs == signs[0]) and ok.delta.abs().min() > thr)
        rows.append(dict(zone_id=zid, zone=zname[zid], delta_D_ms=p.delta,
                         delta_min_ms=ok.delta.min(), delta_max_ms=ok.delta.max(),
                         s_w_D_ms=p.s_w, range_a_D_ms=p.range_a, range_b_D_ms=p.range_b,
                         methods_separated=int(np.sum(seps != 0)), threshold_ms=thr,
                         methods_supported=len(ok),
                         status="supported (bounded)" if supported else "unresolved"))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ main stage
def stage_analyse(session, m04, out: Path):
    a = pickle.loads((out / "audit_bundle.pkl").read_bytes())
    feas = json.loads((out / "feasibility.json").read_text())
    if feas["outcome"] not in ("A", "B"):
        raise SystemExit(f"feasibility gate failed ({feas['outcome']}): analysis not run")
    audit, tels_all = a["audit"], a["tels"]
    circuit, zones = m04["circuit"], m04["zones"]
    zname = {z.zone_id: z.name for z in zones}
    sigma_ms = 1e3 * m04["provenance"]["sigma_eps_s"]
    elig = audit[audit.eligible].sort_values(["driver", "lap_number"]).reset_index(drop=True)
    keys = [(r.driver, int(r.lap_number)) for r in elig.itertuples()]
    tels_raw = {k: tels_all[k] for k in keys}

    # ---- cleaning and registration (F1: removal BEFORE registration)
    tels, masks, removal, keys, tracks, stations = clean_and_register(tels_raw, circuit, keys)
    elig = elig[[(r.driver, int(r.lap_number)) in set(keys)
                 for r in elig.itertuples()]].reset_index(drop=True)
    tracks_raw, stations_rawreg = register_laps(tels_raw, circuit, keys,
                                                label="(raw, as published 15 Nov)")
    stations_raw = {k: {m: car_stations(tracks[k][m], tels_raw[k], DEFAULT_CONFIG.lag)
                        for m in METHODS} for k in keys}
    frozen = []
    for k in keys:
        raw = tels_raw[k]
        m04_rule = suspect_samples(raw)
        for i in np.flatnonzero(masks[k]):
            frozen.append(dict(driver=k[0], lap_number=k[1], t=raw.car_t[i],
                               station_D=stations_raw[k][PRIMARY_METHOD][i],
                               speed_kmh=raw.speed_kmh[i], rpm=raw.rpm[i],
                               throttle_pct=raw.throttle_pct[i], brake=bool(raw.brake[i]),
                               m04_rule=bool(m04_rule[i])))
    frozen = pd.DataFrame(frozen)
    frozen.to_csv(out / "unreliable_samples.csv", index=False)
    removal.to_csv(out / "removal_audit.csv", index=False)
    reg_change = []
    for k in keys:
        if not masks[k].any():
            continue
        for m in METHODS:
            zt0, zt1 = zone_times(tracks_raw[k][m], zones), zone_times(tracks[k][m], zones)
            s0 = car_stations(tracks_raw[k][m], tels[k])
            reg_change.append(dict(
                driver=k[0], lap_number=k[1], method=m,
                max_zone_time_change_ms=float(1e3 * np.nanmax(np.abs(zt1 - zt0))),
                max_station_change_m=float(np.nanmax(np.abs(stations[k][m] - s0)))))
    reg_change = pd.DataFrame(reg_change)
    reg_change.to_csv(out / "registration_change_f1.csv", index=False)

    # ---- Phase B: descriptors (gap-aware); Phase C: verdicts; Phase D: downstream
    desc = descriptor_table(tels, stations, zones, keys, elig)
    desc.to_csv(out / "descriptors_all_laps.csv", index=False)
    sens = []
    for e in STATION_DESC:
        piv = desc.pivot_table(index=["driver", "lap_number", "zone_id"], columns="method",
                               values=f"{e}_m")
        sp = (piv.max(axis=1) - piv.min(axis=1)).rename("spread_m").reset_index()
        sp["event"] = e
        sens.append(sp)
    sens = pd.concat(sens, ignore_index=True)
    sens.to_csv(out / "event_method_spread.csv", index=False)
    support = (desc.melt(id_vars=["driver", "lap_number", "zone_id", "method"],
                         value_vars=[c for c in desc.columns if c.endswith("_support")],
                         var_name="event", value_name="support")
               .groupby(["event", "support", "driver"]).size().rename("n").reset_index())
    support.to_csv(out / "event_support_summary.csv", index=False)
    ds = downstream_table(tels, stations, zones, keys, elig)
    ds.to_csv(out / "downstream_long.csv", index=False)
    ct, ver, dct, dver, profiles = judge(desc, ds, zones)
    ver = add_strata(ver, desc)
    ct.to_csv(out / "contrasts_all_methods.csv", index=False)
    ver.to_csv(out / "verdicts.csv", index=False)
    dct.to_csv(out / "downstream_contrasts_all_methods.csv", index=False)
    dver.to_csv(out / "downstream_verdicts.csv", index=False)
    profiles.to_csv(out / "downstream_profiles.csv", index=False)
    pc = ct[(ct.method == PRIMARY_METHOD) & (ct.status == "ok")]
    multiplicity = dict(contrasts=int(len(pc)),
                        separated_primary=int((pc.separation != 0).sum()),
                        expected_if_exchangeable=float(pc.p_separation.sum()),
                        exceeds=int((ver.verdict == "exceeds").sum()),
                        unsupported=int((ver.verdict == "unsupported").sum()))

    # ---- attribution: published rules on the raw registration (reproduces 15 Nov) and on
    # the cleaned registration (F1 alone)
    mask15 = {k: unreliable_samples(tels_raw[k]) for k in keys}
    tl15 = {k: drop_samples(tels_raw[k], mask15[k]) for k in keys}
    st_variants = {
        "published rules, raw registration (15 Nov)":
            {k: {m: s[~mask15[k]] for m, s in stations_rawreg[k].items()} for k in keys},
        "published rules, cleaned registration (F1 only)":
            {k: {m: car_stations(tracks[k][m], tl15[k]) for m in METHODS} for k in keys}}
    variants = {}
    for name, st in st_variants.items():
        dsc = descriptor_table(tl15, st, zones, keys, elig, gaps=None)
        dss = downstream_table(tl15, st, zones, keys, elig, gaps=None)
        _, v1, _, dv1, pr1 = judge(dsc, dss, zones, strict=False)
        variants[name] = (v1, dv1, pr1)
    variants["corrected (amendment D)"] = (ver, dver, profiles)
    comp = []
    for name, (v1, dv1, pr1) in variants.items():
        for r in v1.itertuples():
            comp.append(dict(variant=name, kind="corner", zone_id=r.zone_id,
                             zone=zname[r.zone_id], item=r.descriptor, verdict=r.verdict,
                             direction=getattr(r, "direction", 0),
                             delta=getattr(r, "delta", np.nan)))
        for r in dv1.itertuples():
            comp.append(dict(variant=name, kind="downstream", zone_id=r.zone_id,
                             zone=zname[r.zone_id], item=f"{r.d_m:g} m", verdict=r.verdict,
                             direction=getattr(r, "direction", 0),
                             delta=getattr(r, "delta", np.nan)))
        for r in pr1.itertuples():
            comp.append(dict(variant=name, kind="profile", zone_id=r.zone_id,
                             zone=zname[r.zone_id], item="class", verdict=r.classification,
                             direction=0, delta=np.nan))
    comp = pd.DataFrame(comp)
    comp.to_csv(out / "original_vs_corrected_long.csv", index=False)

    # ---- F1: bridge audit and bands, interval-valued re-judgement
    gaud, gbase = gap_audit(tels_raw, masks, tracks, tels)
    gaud.to_csv(out / "gap_audit.csv", index=False)
    gbase.to_csv(out / "gap_audit_baseline.csv", index=False)
    kin, hold, lin = bridge_bands(tels_raw, masks, tels, tracks, circuit)
    lin.to_csv(out / "bridge_band_summary.csv", index=False)
    band_rows = []
    for name, bands in (("kinematic (monotone, +1.5 g / -6 g)", kin),
                        ("hold (monotone, unlimited acceleration)", hold)):
        _, bv = banded_verdicts(tels, stations, bands, zones, keys, elig)
        bv.insert(0, "bridge_band", name)
        band_rows.append(bv)
    banded = pd.concat(band_rows, ignore_index=True)
    banded["zone"] = banded.zone_id.map(zname)
    banded.to_csv(out / "bridge_banded_verdicts.csv", index=False)

    # ---- F5: station-perturbation sweep on the corrected headline set, plus the published
    # headline items so that their fate is visible
    base_look = verdict_lookup(ver, dver)
    v15, dv15, _ = variants["published rules, raw registration (15 Nov)"]
    headline = sorted(verdict_keys(ver, dver) | verdict_keys(v15, dv15),
                      key=lambda h: (h[0], h[1], str(h[2])))
    sweep = perturbation_sweep(tels, stations, zones, keys, elig, circuit, headline)
    sweep.to_csv(out / "station_perturbation_sweep.csv", index=False)
    brk = breaking_shift(sweep, base_look)
    brk["zone"] = brk.zone_id.map(zname)
    brk.to_csv(out / "station_perturbation_breaks.csv", index=False)

    # ---- sensitivity: downstream bracket-spacing caps; flagged-lap exclusion
    cap_rows = []
    for cap in (60.0, 40.0):
        dsc = downstream_table(tels, stations, zones, keys, elig, max_bracket_m=cap)
        _, _, _, dvc, _ = judge(desc, dsc, zones)
        for r in dvc.itertuples():
            cap_rows.append(dict(max_bracket_m=cap, zone_id=r.zone_id, zone=zname[r.zone_id],
                                 d_m=r.d_m, verdict=r.verdict,
                                 direction=getattr(r, "direction", 0)))
    pd.DataFrame(cap_rows).to_csv(out / "downstream_bracket_cap_sensitivity.csv", index=False)
    flagged = desc.copy()
    ent = flagged.entry_window_gaps.fillna(0) > 0
    mng = flagged.min_gap_adjacent.fillna(False).astype(bool)
    flagged.loc[ent | mng, ["entry_speed_max_kmh", "speed_drop_kmh"]] = np.nan
    flagged.loc[mng, ["min_speed_kmh", "min_speed_m", "min_speed_lo_m",
                      "min_speed_hi_m"]] = np.nan
    _, verf, _, _, _ = judge(flagged, ds, zones)
    verf.to_csv(out / "verdicts_flagged_laps_excluded.csv", index=False)

    # ---- downstream association (within driver, exploratory)
    summ = ds[ds.summary_station]
    assoc = []
    sp = summ[summ.method == PRIMARY_METHOD].pivot_table(
        index=["driver", "lap_number", "zone_id"], columns="d_m", values="speed_kmh")
    zone_d = {z.zone_id: {d for d, _ in downstream_stations(z)}
              for z in downstream_zones(zones)}
    for (drv, zid), g in sp.groupby(level=[0, 2]):
        if 0.0 not in g.columns:
            continue
        for d in [c for c in g.columns if c > 0 and c in zone_d.get(zid, ())]:
            gain = g[d] - g[0.0]
            assoc.append(dict(driver=drv, zone_id=zid, zone=zname[zid], d_m=d,
                              n=int(gain.notna().sum()),
                              spearman_exit_vs_speed=spearman(g[0.0], g[d]),
                              spearman_exit_vs_gain_coupled=spearman(g[0.0], gain)))
    assoc = pd.DataFrame(assoc)
    assoc.to_csv(out / "downstream_association.csv", index=False)

    # ---- Phase E: timing (exact sectors unchanged; zone times from cleaned registration)
    lt = elig[["driver", "lap_number", "segment", "lap_start_s", "lap_time_ms", "sector1_ms",
               "sector2_ms", "sector3_ms"]].copy()
    for c in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
        lt[c] = lt[c].astype(float)
    lt["method"] = "official"
    lt["zone_id"] = 0
    secs = {c: (c, None, None) for c in ("sector1_ms", "sector2_ms", "sector3_ms",
                                         "lap_time_ms")}
    sct = contrast_table(lt, secs, drivers=DRIVERS)
    sver = verdicts(sct, primary="official")
    sver["segment_deltas"] = [" ".join(f"{k}:{x:+.0f}" for k, x in stratified_signs(
        lt, d, drivers=DRIVERS).items()) for d in sver.descriptor]
    trend = []
    for drv, g in lt.groupby("driver"):
        for c in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
            trend.append(dict(driver=drv, quantity=c, n=len(g), theil_sen_ms_per_min=60 *
                              theil_sen(g.lap_start_s, g[c])))
    trend = pd.DataFrame(trend)
    adj = lt.copy()
    t_ref = float(np.median(adj.lap_start_s))
    for c in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
        slope = trend[trend.quantity == c].theil_sen_ms_per_min.mean() / 60.0
        adj[c] = adj[c] - slope * (adj.lap_start_s - t_ref)
    aver = verdicts(contrast_table(adj, secs, drivers=DRIVERS), primary="official")
    aver["segment_deltas"] = [" ".join(f"{k}:{x:+.0f}" for k, x in stratified_signs(
        adj, d, drivers=DRIVERS).items()) for d in aver.descriptor]
    aver.to_csv(out / "sector_verdicts_evolution_adjusted.csv", index=False)
    loff = line_offsets(tracks, {k: tels[k].raw.anchors for k in tracks}, circuit.lines)
    loff.to_csv(out / "line_offsets.csv", index=False)
    loff_sum = (loff.groupby(["method", "line", "driver"])["offset_m"]
                .agg(median_m="median", min_m="min", max_m="max", n="count").reset_index())
    loff_sum.to_csv(out / "line_offsets_summary.csv", index=False)
    prim = desc[desc.method == PRIMARY_METHOD]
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
    zsum = zone_time_summary(zct, zname, sigma_ms)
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
                                        for d in DRIVERS},
                second_pass_samples=int(removal.second_pass.sum()),
                gap_policy=dict(max_dt_s=GAPS.max_dt_s),
                bridge_limits_ms2=dict(up=A_UP, down=A_DOWN),
                registration="cleaned laps (amendment D, 26 Nov 2026)")
    (out / "analysis_meta.json").write_text(json.dumps(meta, indent=2, default=float))
    bundle = dict(audit=audit, elig=elig, tels=tels, tracks=tracks, stations=stations,
                  tels_raw=tels_raw, stations_raw=stations_raw, masks=masks, unreliable=frozen,
                  desc=desc, contrasts=ct, verdicts=ver, downstream=ds, dverdicts=dver,
                  profiles=profiles, assoc=assoc, sectors=lt, sector_verdicts=sver,
                  trend=trend, zone_times=zt, zone_summary=zsum, method_offsets=moff,
                  method_offsets_by_driver=moff_drv, sector_verdicts_adj=aver,
                  line_offsets=loff, line_offsets_summary=loff_sum, m04_ranks=ranks,
                  event_spread=sens, meta=meta, circuit=circuit, zones=zones,
                  provenance=m04["provenance"], variants=variants, comparison=comp,
                  gap_audit=gaud, bridge_bands=dict(kinematic=kin, hold=hold),
                  banded=banded, sweep=sweep, breaks=brk, verdicts_flagged=verf,
                  registration_change=reg_change)
    (out / "analysis_bundle.pkl").write_bytes(pickle.dumps(bundle))
    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print("\nmultiplicity:", multiplicity)
        print(ver[ver.verdict == "exceeds"][["zone", "descriptor", "delta", "s_w", "n_a", "n_b",
                                             "methods_separated", "segment_status",
                                             "segment_deltas"]].to_string(index=False))
        print("\nprofiles:\n", profiles.to_string(index=False))
        print("\ndownstream separated:\n",
              dver[dver.verdict == "exceeds"][["zone", "d_m", "delta"]].to_string(index=False))
        print("\nzone times:\n", zsum.to_string(index=False))
        print("\nbreaks:\n", brk.to_string(index=False))
