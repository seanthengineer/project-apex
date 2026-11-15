"""M05 scientific-review checks (exploratory / calibration; no new data, no new figures).

Run from the repository root after m05_repeatability.py --stage analyse:
    python scripts/m05_review_checks.py [--publish]
Writes outputs/generated/m05/review/; --publish copies the summary tables to
docs/research/m05/results/review/.

1  chance calibration of the 'exceeds' count: exact permutation null distributions of the
   NUMBER of exceeding contrasts, applying each relabelling of the 15 laps to all 156
   contrasts and all four methods at once (dependence between zones / descriptors kept)
2  lap context: eligibility re-check, tyre stint position, track-evolution slope with a
   Sen 95 % interval
3  T16 gear / RPM: measured gear and RPM at the lowest-speed sample, effective overall
   ratios (RPM per km/h) per gear and driver, gear changes around T16
4  downstream robustness by segment and method at the separated stations
5  pre-T3 brake samples: sample-level audit (stale flags, timing, stations, RPM, throttle)
6  team-mate context (same cars, other drivers): gear at the T16 minimum and pre-T3 brake
   samples on their push laps; descriptive only
"""

from __future__ import annotations

import argparse
import logging
import pickle
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from apex.corners import fastf1_adapter as fa
from apex.corners.registration import METHODS, PRIMARY_METHOD, car_stations, register
from apex.corners.registration import DEFAULT_CONFIG as CFG
from apex.corners.telemetry import suspect_samples
from apex.repeatability.stats import relabelings, separation_under

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from m05_analysis import MIN_ABS, STATION_DESC, VALUE_DESC  # noqa: E402

OUT = ROOT / "outputs" / "generated" / "m05"
REV = OUT / "review"
PUB = ROOT / "docs" / "research" / "m05" / "results" / "review"
DRIVERS = ("RUS", "LEC")
PRE_T3 = (800.0, 1300.0)     # T2 reference exit + ~120 m to the T3 zone start (m)


# ------------------------------------------------------------------ 1 chance calibration
def calibration(b):
    desc, elig = b["desc"], b["elig"]
    laps = elig.sort_values(["driver", "lap_number"])[["driver", "lap_number", "segment"]]
    keys = list(zip(laps.driver, laps.lap_number))
    is_a = (laps.driver == DRIVERS[0]).to_numpy()
    strata = laps.segment.to_numpy()
    nulls = {"exchangeable (all 15 laps)": relabelings(is_a),
             "within segments (Q1/Q2/Q3 counts kept)": relabelings(is_a, strata)}
    descs = STATION_DESC | VALUE_DESC
    idx = {k: i for i, k in enumerate(keys)}
    arr = {}
    for (zid, m), g in desc.groupby(["zone_id", "method"]):
        for name, (col, lo, hi) in descs.items():
            v = np.full(len(keys), np.nan)
            L, H = v.copy(), v.copy()
            for r in g.itertuples(index=False):
                i = idx[(r.driver, int(r.lap_number))]
                rr = r._asdict()
                v[i] = rr[col]
                L[i] = rr[lo] if lo else rr[col]
                H[i] = rr[hi] if hi else rr[col]
            arr[(zid, name, m)] = (v, L, H)
    contrasts = sorted({(z, n) for z, n, _ in arr})
    rows, per = [], []
    for null_name, masks in nulls.items():
        obs_row = int(np.flatnonzero((masks == is_a).all(1))[0])
        count_d = np.zeros(len(masks), int)
        count_all = np.zeros(len(masks), int)
        p_d, p_all = {}, {}
        for (z, n) in contrasts:
            vD, LD, HD = arr[(z, n, PRIMARY_METHOD)]
            ok = np.isfinite(vD)
            if ok.sum() < 4 or (ok & is_a).sum() < 2 or (ok & ~is_a).sum() < 2:
                continue
            sD = separation_under(masks, LD, HD)
            same = sD.copy()
            for m in METHODS:
                if m == PRIMARY_METHOD:
                    continue
                s = separation_under(masks, *arr[(z, n, m)][1:])
                same = np.where(same == s, same, 0)
            if n in MIN_ABS:
                med = np.array([np.nanmedian(np.where(mk, vD, np.nan))
                                - np.nanmedian(np.where(~mk, vD, np.nan)) for mk in masks])
                same = np.where(np.abs(med) >= MIN_ABS[n], same, 0)
            count_d += sD != 0
            count_all += same != 0
            p_d[(z, n)] = float(np.mean(sD != 0))
            p_all[(z, n)] = float(np.mean(same != 0))
        rows.append(dict(
            null=null_name, relabellings=len(masks), contrasts=len(p_d),
            observed_separated_D=int(count_d[obs_row]),
            observed_exceeds=int(count_all[obs_row]),
            mean_separated_D=float(count_d.mean()), mean_exceeds=float(count_all.mean()),
            p95_exceeds=float(np.percentile(count_all, 95)), max_exceeds=int(count_all.max()),
            share_relabellings_ge_observed=float(np.mean(count_all >= count_all[obs_row])),
            sum_per_contrast_p_exceeds=float(sum(p_all.values()))))
        for (z, n), p in p_all.items():
            per.append(dict(null=null_name, zone_id=z, descriptor=n, p_separated_D=p_d[(z, n)],
                            p_exceeds=p))
        np.save(REV / f"null_counts_{'strat' if 'segment' in null_name else 'exch'}.npy",
                count_all)
    return pd.DataFrame(rows), pd.DataFrame(per)


# ------------------------------------------------------------------ 2 lap context
def sen_interval(x, y, z=1.96):
    x, y = np.asarray(x, float), np.asarray(y, float)
    sl = np.sort([(y[j] - y[i]) / (x[j] - x[i]) for i in range(len(x))
                  for j in range(i + 1, len(x)) if x[j] != x[i]])
    n, N = len(x), len(sl)
    c = z * np.sqrt(n * (n - 1) * (2 * n + 5) / 18.0)
    lo, hi = int(np.floor((N - c) / 2)), int(np.ceil((N + c) / 2))
    return float(np.median(sl)), float(sl[max(lo, 0)]), float(sl[min(hi, N - 1)])


def lap_context(b):
    a = b["audit"]
    rows = []
    for d in DRIVERS:
        g = a[a.driver == d].sort_values("lap_number")
        stint = (g.pit_out.astype(bool)).cumsum()
        for s, h in g.groupby(stint):
            pushes = h[h.push]
            for k, r in enumerate(pushes.itertuples(), start=1):
                rows.append(dict(driver=d, lap_number=r.lap_number, segment=r.segment,
                                 stint=int(s), push_on_set=k, tyre_life=r.tyre_life,
                                 set_new_at_stint_start=bool(r.fresh_tyre), compound=r.compound,
                                 eligible=bool(r.eligible), reasons=r.reasons or ""))
    ctx = pd.DataFrame(rows)
    e = b["elig"]
    tr = []
    for d in DRIVERS:
        g = e[e.driver == d]
        for q in ("lap_time_ms", "sector1_ms", "sector2_ms", "sector3_ms"):
            s, lo, hi = sen_interval(g.lap_start_s / 60.0, g[q].astype(float))
            tr.append(dict(driver=d, quantity=q, n=len(g), slope_ms_per_min=s,
                           sen95_lo=lo, sen95_hi=hi))
    return ctx, pd.DataFrame(tr)


# ------------------------------------------------------------------ 3 T16 gear and RPM
def ratio_table(tels, keys):
    rows = []
    for d in sorted({k[0] for k in keys}):
        rpm_kmh = {}
        for k in [k for k in keys if k[0] == d]:
            t = tels[k]
            ok = (~suspect_samples(t) & ~t.brake & (t.throttle_pct >= 98)
                  & (t.speed_kmh > 80))
            same = np.r_[False, t.gear[1:] == t.gear[:-1]] & np.r_[t.gear[:-1] == t.gear[1:],
                                                                     False]
            ok &= same
            for gear in np.unique(t.gear[ok]):
                sel = ok & (t.gear == gear)
                rpm_kmh.setdefault(int(gear), []).extend(t.rpm[sel] / t.speed_kmh[sel])
        for gear, v in sorted(rpm_kmh.items()):
            rows.append(dict(driver=d, gear=gear, n_samples=len(v),
                             rpm_per_kmh=float(np.median(v)),
                             iqr=float(np.subtract(*np.percentile(v, [75, 25])))))
    return pd.DataFrame(rows)


def gear_changes(gear, stations):
    ch = np.flatnonzero(np.diff(gear) != 0)
    return [(int(gear[i]), int(gear[i + 1]), float(stations[i]), float(stations[i + 1]))
            for i in ch]


def t16_table(b, tels, keys, label):
    z = next(z for z in b["zones"] if z.name == "T16")
    rows = []
    for k in keys:
        t = tels[k]
        s = b_station(b, k, t)
        v = np.where(suspect_samples(t), np.nan, t.speed_kmh)
        win = np.flatnonzero((s >= z.start_m) & (s <= z.exit_ref_m + 50) & np.isfinite(v))
        if win.size < 3:
            continue
        im = win[np.nanargmin(v[win])]
        ch = gear_changes(t.gear[win[0]:win[-1] + 1], s[win[0]:win[-1] + 1])
        downs = [c for c in ch if c[1] < c[0] and c[2] <= s[im]]
        ups = [c for c in ch if c[1] > c[0] and c[2] >= s[im] - 1]
        exit_seg = np.flatnonzero((s >= z.exit_ref_m) & (s <= z.exit_ref_m + 400))
        rows.append(dict(
            group=label, driver=k[0], lap_number=k[1], min_speed_kmh=float(v[im]),
            gear_at_min=int(t.gear[im]), rpm_at_min=float(t.rpm[im]),
            rpm_per_kmh_at_min=float(t.rpm[im] / v[im]), throttle_at_min=float(t.throttle_pct[im]),
            brake_at_min=bool(t.brake[im]), lowest_gear_in_zone=int(t.gear[win].min()),
            last_downshift=(f"{downs[-1][0]}->{downs[-1][1]} @ {downs[-1][2]:.0f}–"
                            f"{downs[-1][3]:.0f} m") if downs else "",
            first_upshift_after_min=(f"{ups[0][0]}->{ups[0][1]} @ {ups[0][2]:.0f}–"
                                     f"{ups[0][3]:.0f} m") if ups else "",
            rpm_before_first_upshift=float(t.rpm[np.flatnonzero(s == ups[0][2])[0]])
            if ups else np.nan,
            gear_at_exit_plus_400=int(t.gear[exit_seg[-1]]) if exit_seg.size else np.nan,
            max_rpm_exit_400=float(t.rpm[exit_seg].max()) if exit_seg.size else np.nan))
    return pd.DataFrame(rows)


def b_station(b, k, t):
    if k in b["stations"]:
        return b["stations"][k][PRIMARY_METHOD]
    return b["_extra_stations"][k]


# ------------------------------------------------------------------ 4 downstream by segment
def downstream_robustness(b):
    ds = b["downstream"]
    picks = [("T11–T12", 50.0), ("T11–T12", 200.0), ("T16", 400.0), ("T16", 0.0)]
    rows = []
    for zname, d in picks:
        g = ds[(ds.zone == zname) & (ds.d_m == d)]
        for m in METHODS:
            h = g[g.method == m]
            for seg in ("Q1", "Q2", "Q3", "all"):
                x = h if seg == "all" else h[h.segment == seg]
                a = x[x.driver == "RUS"].speed_kmh.dropna()
                c = x[x.driver == "LEC"].speed_kmh.dropna()
                if len(a) and len(c):
                    rows.append(dict(zone=zname, d_m=d, method=m, segment=seg, n_rus=len(a),
                                     n_lec=len(c), delta_median=a.median() - c.median(),
                                     rus_min=a.min(), rus_max=a.max(), lec_min=c.min(),
                                     lec_max=c.max(),
                                     separated=bool(a.min() > c.max() or a.max() < c.min())))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 5 pre-T3 brake samples
def brake_audit(b, tels, keys, label, raw=False):
    rows = []
    for k in keys:
        t = tels[k]
        s = b["stations_raw"][k][PRIMARY_METHOD] if raw else b_station(b, k, t)
        sus = suspect_samples(t)
        idx = np.flatnonzero(t.brake & (s >= PRE_T3[0]) & (s <= PRE_T3[1]))
        if idx.size == 0:
            rows.append(dict(group=label, driver=k[0], lap_number=k[1], brake_samples=0))
            continue
        i0, i1 = int(idx[0]), int(idx[-1])
        allm = ({m: b["stations_raw"][k][m][idx] for m in METHODS} if raw else {})
        nxt = next((j for j in range(i1 + 1, len(t.brake)) if t.brake[j]), None)
        rows.append(dict(
            group=label, driver=k[0], lap_number=k[1], brake_samples=int(idx.size),
            consecutive=bool(i1 - i0 + 1 == idx.size),
            station_D=f"{s[i0]:.0f}–{s[i1]:.0f}",
            station_range_all_methods=(f"{min(v.min() for v in allm.values()):.0f}–"
                                       f"{max(v.max() for v in allm.values()):.0f}"
                                       if allm else ""),
            duration_lo_s=float(t.car_t[i1] - t.car_t[i0]),
            duration_hi_s=float(t.car_t[min(i1 + 1, len(t.car_t) - 1)] - t.car_t[max(i0 - 1, 0)]),
            sample_gap_s=float(np.max(np.diff(t.car_t[max(i0 - 1, 0):i1 + 2]))),
            speed_before=float(t.speed_kmh[i0 - 1]), speed_during=float(t.speed_kmh[i0]),
            speed_after=float(t.speed_kmh[i1 + 1]),
            throttle_during=float(t.throttle_pct[i0]), throttle_before=float(t.throttle_pct[i0 - 1]),
            gear_during=int(t.gear[i0]), rpm_during=float(t.rpm[i0]),
            stale_flag=bool(sus[max(i0 - 1, 0):i1 + 2].any()),
            next_brake_on_station=float(s[nxt]) if nxt is not None else np.nan,
            gap_to_t3_braking_s=float(t.car_t[nxt] - t.car_t[i1]) if nxt is not None else np.nan))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ 6 team-mates
def teammates(b, session):
    res = session.results
    teams = {"Mercedes": None, "Ferrari": None}
    for r in res.itertuples():
        if r.TeamName in teams and r.Abbreviation not in DRIVERS:
            teams[r.TeamName] = r.Abbreviation
    _, tels = fa.all_lap_telemetry(session)
    keys, extra = [], {}
    for team, drv in teams.items():
        if drv is None:
            continue
        mine = {k: t for k, t in tels.items() if k[0] == drv}
        ok = {k: t for k, t in mine.items() if t.meta.get("lap_time_ms") and
              t.meta.get("is_accurate") and not t.meta.get("deleted") and
              not t.meta.get("pit_in") and not t.meta.get("pit_out")}
        if not ok:
            continue
        best = min(t.meta["lap_time_ms"] for t in ok.values())
        for k, t in ok.items():
            if t.meta["lap_time_ms"] <= 1.03 * best and "5" not in str(t.meta["track_status"]):
                tr = register(t, b["circuit"].ref, b["circuit"].lines, PRIMARY_METHOD, CFG)
                extra[k] = car_stations(tr, t, CFG.lag)
                keys.append(k)
    b["_extra_stations"] = extra
    return tels, sorted(keys), teams


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publish", action="store_true")
    args = ap.parse_args()
    logging.getLogger("fastf1").setLevel(logging.WARNING)
    REV.mkdir(parents=True, exist_ok=True)
    b = pickle.loads((OUT / "analysis_bundle.pkl").read_bytes())
    keys = sorted(b["stations"])
    cal, per = calibration(b)
    ctx, slopes = lap_context(b)
    ratios = ratio_table(b["tels"], keys)
    t16 = t16_table(b, b["tels"], keys, "M05 cohort")
    rob = downstream_robustness(b)
    brk = brake_audit(b, b["tels_raw"], keys, "M05 cohort (raw laps)", raw=True)
    unr = b["unreliable"].copy()
    unr["region_km"] = pd.cut(unr.station_D / 1000.0, [-1, 0, 0.6, 1.0, 1.3, 2.9, 3.1, 3.6, 4.7,
                                                           7.0],
                              labels=["outside lap", "0-0.6", "0.6-1.0", "1.0-1.3 (before T3)",
                                      "1.3-2.9", "2.9-3.1 (T11-T12 exit)", "3.1-3.6",
                                      "3.6-4.7", "4.7-6.0 (final straight)"])
    unr_sum = (unr.groupby(["region_km", "driver"], observed=True)
               .agg(samples=("t", "size"), laps=("lap_number", "nunique"),
                    caught_by_m04_rule=("m04_rule", "sum"), brake_true=("brake", "sum"))
               .reset_index())
    session = fa.load_session(2026, "Azerbaijan Grand Prix", "Q", cache_dir=ROOT / "data/cache",
                              offline=True)
    all_tels, mates, teams = teammates(b, session)
    t16m = t16_table(b, all_tels, mates, "team-mate context")
    brkm = brake_audit(b, all_tels, mates, "team-mate context")
    ratm = ratio_table(all_tels, mates)
    tables = dict(chance_calibration=cal, chance_calibration_per_contrast=per,
                  lap_context=ctx, track_evolution_sen=slopes, gear_ratios=ratios,
                  gear_ratios_teammates=ratm, t16_gear_rpm=pd.concat([t16, t16m]),
                  downstream_by_segment=rob, pre_t3_brake_audit=pd.concat([brk, brkm]),
                  unreliable_samples_by_region=unr_sum)
    for name, df in tables.items():
        df.to_csv(REV / f"{name}.csv", index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 40,
                           "display.max_colwidth", 40):
        print("team-mates:", teams)
        for name, df in tables.items():
            if name == "chance_calibration_per_contrast":
                continue
            print(f"\n== {name}\n", df.round(3).to_string(index=False))
    if args.publish:
        PUB.mkdir(parents=True, exist_ok=True)
        for name in tables:
            shutil.copy2(REV / f"{name}.csv", PUB / f"{name}.csv")
        print("published ->", PUB)


if __name__ == "__main__":
    main()
