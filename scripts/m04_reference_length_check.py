"""Why is the Baku reference line 5,960.5 m when the published circuit length is 6,003 m?

Offline, cache-only diagnostic (no new downloads). Run from the repository root after
m04_corner_atlas.py (it reuses that run's reference line and calibration-lap list):
    python scripts/m04_reference_length_check.py [--suzuka]

Independent per-lap distance estimates over the 130 geometry-calibration laps:
  speed-integrated   trapezoid of the car Speed channel between the official lap start and
                     finish (wheel-speed sensor; no coordinates involved)
  position chord     polyline through raw X/Y (and X/Y/Z) samples between the same times
  projected progress station gain of the projected samples over the lap
Reference-fit sensitivity: refit x(sigma), y(sigma) to the pooled samples over the smoothing
lambda and grid step. Elevation: 3-D length increment of the median Z profile. Turning: total
absolute heading change of the reference.
--suzuka repeats the length/turning comparison on the cached 2025 Suzuka development session
(M02b data; published length 5,807 m) as a cross-circuit plausibility check.
Published lengths are FIA centreline lengths (formula1.com circuit pages).
"""

from __future__ import annotations

import argparse
import importlib.util
import logging
import pickle
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.geometry import build_reference
from apex.alignment.method_e import integrate_speed, project_lap
from apex.alignment.session import build_session_reference
from apex.corners import fastf1_adapter as fa
from apex.corners.registration import DEFAULT_CONFIG as CFG

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "outputs" / "generated" / "m04" / "reference_length"
PUBLISHED_M = {"Baku": 6003.0, "Suzuka": 5807.0}


def lap_distances(raw, ref):
    a = raw.anchors
    tg, u, _ = integrate_speed(raw, CFG.lag, CFG.dt)
    u_lap = np.interp(a.t_end, tg, u) - np.interp(a.t_start, tg, u)
    m = (raw.pos_t > a.t_start) & (raw.pos_t < a.t_end)
    t = np.concatenate([[a.t_start], raw.pos_t[m], [a.t_end]])
    xyz = np.column_stack([np.interp(t, raw.pos_t, c) for c in (raw.x, raw.y, raw.z)])
    d2 = float(np.sum(np.hypot(*np.diff(xyz[:, :2], axis=0).T)))
    d3 = float(np.sum(np.linalg.norm(np.diff(xyz, axis=0), axis=1)))
    tp, sp, lat = project_lap(raw, ref, tg, u, CFG.window)
    prog = float(np.interp(a.t_end, tp, sp) - np.interp(a.t_start, tp, sp))
    return dict(speed_integrated_m=u_lap, pos_xy_chord_m=d2, pos_xyz_chord_m=d3,
                projected_progress_m=prog, median_abs_lateral_m=float(np.median(np.abs(lat)))), \
        (tp, sp)


def total_turning(ref, smooth=10.0):
    g = np.arange(0.0, ref.length, 1.0)
    return float(np.sum(np.abs(ref.curvature(g, smooth=smooth))))


def baku():
    b = pickle.loads((ROOT / "outputs/generated/m04/A/bundle.pkl").read_bytes())
    ref = b["circuit"].ref
    L = ref.length
    cal = pd.read_csv(ROOT / "outputs/generated/m04/A/calibration_laps.csv")
    keys = [(d, int(n)) for d, n, g in zip(cal.driver, cal.lap_number, cal.geometry_calibration)
            if bool(g)]
    s = fa.load_session(2026, "Azerbaijan Grand Prix", "Q", cache_dir=CACHE, offline=True)
    _, tels = fa.all_lap_telemetry(s)
    rows, S, X, Y, Z = [], [], [], [], []
    for k in keys:
        raw = tels[k].raw
        d, (tp, sp) = lap_distances(raw, ref)
        rows.append(dict(driver=k[0], lap=k[1], **d))
        m = (raw.pos_t >= tp[0]) & (raw.pos_t <= tp[-1])
        S.append(sp)
        X.append(raw.x[m])
        Y.append(raw.y[m])
        Z.append(raw.z[m])
    laps = pd.DataFrame(rows)
    S_, X_, Y_, Z_ = (np.concatenate(v) for v in (S, X, Y, Z))
    sens = pd.DataFrame([dict(lam_m3=lam, step_m=st, length_m=build_reference(
        S_, X_, Y_, period=L, step=st, lam=lam).length)
        for lam in (5.0, 20.0, 50.0, 200.0, 800.0, 3200.0) for st in (1.0, 2.5, 5.0)])
    drv = sorted({k[0] for k in keys})
    halves = []
    for half in (drv[::2], drv[1::2]):
        idx = [i for i, k in enumerate(keys) if k[0] in half]
        halves.append(build_reference(*(np.concatenate([v[i] for i in idx]) for v in (S, X, Y)),
                                      period=L, step=2.5, lam=200.0).length)
    # elevation: median Z per 5 m station bin -> 3-D length increment along the reference
    bins = np.arange(0.0, L + 5.0, 5.0)
    zi = pd.Series(Z_).groupby(np.digitize(np.mod(S_, L), bins)).median()
    zc = np.full(len(bins), np.nan)
    zc[zi.index.values - 1] = zi.values
    ok = np.isfinite(zc)
    zc = np.interp(bins, bins[ok], zc[ok])
    extra3d = float(np.sum(np.sqrt(25.0 + np.diff(zc) ** 2) - 5.0))
    return L, laps, sens, halves, extra3d, total_turning(ref), float(np.ptp(zc))


def suzuka():
    spec = importlib.util.spec_from_file_location(
        "m02b_dev", ROOT / "scripts" / "m02b_suzuka_development.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    _, _, raws = mod.load()
    keys = list(raws)[:: max(1, len(raws) // 40)]
    ref, _ = build_session_reference([raws[k] for k in keys], CFG)
    u = []
    for k in keys:
        r = raws[k]
        tg, uu, _ = integrate_speed(r, CFG.lag, CFG.dt)
        u.append(np.interp(r.anchors.t_end, tg, uu) - np.interp(r.anchors.t_start, tg, uu))
    return ref.length, float(np.median(u)), total_turning(ref), len(keys)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--suzuka", action="store_true")
    args = ap.parse_args()
    logging.disable(logging.WARNING)
    OUT.mkdir(parents=True, exist_ok=True)
    L, laps, sens, halves, extra3d, turn, zrange = baku()
    laps.to_csv(OUT / "baku_length_per_lap.csv", index=False)
    sens.to_csv(OUT / "baku_reference_fit_sensitivity.csv", index=False)
    P = PUBLISHED_M["Baku"]
    rows = [
        ("Baku", "reference_length", L, "m", "M04 session reference (130 laps, lam 200, 2.5 m)"),
        ("Baku", "published_centreline_length", P, "m", "formula1.com circuit page"),
        ("Baku", "shortfall", P - L, "m", f"{100 * (P - L) / P:.2f} % of published"),
        ("Baku", "speed_integrated_median", laps.speed_integrated_m.median(), "m",
         "wheel-speed channel, no coordinates; per-lap IQR "
         f"{laps.speed_integrated_m.quantile(.25):.1f}-{laps.speed_integrated_m.quantile(.75):.1f}"),
        ("Baku", "position_xy_chord_median", laps.pos_xy_chord_m.median(), "m",
         "raw X/Y polyline, ~4 Hz"),
        ("Baku", "position_xyz_chord_median", laps.pos_xyz_chord_m.median(), "m",
         "raw X/Y/Z polyline"),
        ("Baku", "projected_progress_median", laps.projected_progress_m.median(), "m",
         "station gain over the lap"),
        ("Baku", "ratio_position_xy_to_speed_integrated",
         float(np.median(laps.pos_xy_chord_m / laps.speed_integrated_m)), "-", "per-lap median"),
        ("Baku", "median_abs_lateral_offset", laps.median_abs_lateral_m.median(), "m",
         "raw samples from the reference (common model path, M02a)"),
        ("Baku", "reference_length_fit_min", sens.length_m.min(), "m",
         "lam 5-3200 m^3, step 1-5 m"),
        ("Baku", "reference_length_fit_max", sens.length_m.max(), "m",
         "lam 5-3200 m^3, step 1-5 m"),
        ("Baku", "reference_length_driver_half_1", halves[0], "m", "alternate drivers"),
        ("Baku", "reference_length_driver_half_2", halves[1], "m", "alternate drivers"),
        ("Baku", "elevation_range", zrange, "m", "median Z profile"),
        ("Baku", "elevation_3d_increment", extra3d, "m", "3-D minus 2-D reference length"),
        ("Baku", "total_abs_turning", turn, "rad", "reference heading change, 10 m smoothing"),
        ("Baku", "shortfall_2d_per_radian", (P - L - extra3d) / turn, "m/rad",
         "(shortfall - elevation) / turning"),
    ]
    if args.suzuka:
        Ls, us, ts, n = suzuka()
        Ps = PUBLISHED_M["Suzuka"]
        rows += [
            ("Suzuka", "reference_length", Ls, "m", f"{n} eligible laps, development data"),
            ("Suzuka", "published_centreline_length", Ps, "m", "formula1.com circuit page"),
            ("Suzuka", "shortfall", Ps - Ls, "m", f"{100 * (Ps - Ls) / Ps:.2f} % of published"),
            ("Suzuka", "speed_integrated_median", us, "m", "wheel-speed channel"),
            ("Suzuka", "total_abs_turning", ts, "rad", "10 m smoothing"),
            ("Suzuka", "shortfall_2d_per_radian", (Ps - Ls) / ts, "m/rad",
             "elevation not removed (M02a: 3-D adds ~4 m)"),
        ]
    out = pd.DataFrame(rows, columns=["circuit", "quantity", "value", "unit", "note"])
    out.to_csv(OUT / "reference_length_check.csv", index=False)
    print(out.to_string(index=False))


if __name__ == "__main__":
    main()
