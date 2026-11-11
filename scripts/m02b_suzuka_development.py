"""M02b development harness on 2025 Japanese GP qualifying (Suzuka, local cache).

INTERNAL DEVELOPMENT VALIDATION ONLY (docs/m02-validation-protocol.md): Suzuka is the
development session. Leave-one-team-out (LOTO) results are not independent validation.
No performance conclusions are drawn; lap pairs are used only to study resolvability.

Steps
 1. Alignment eligibility for every lap (no pace filter); exclusion counts.
 2. LOTO: per team, build the reference + timing-line stations from the other teams' laps.
 3. Held-out anchors: withhold S1 (then S2), predict the official crossing time, for
    methods A, B, C, D, E-time, E-dist, E-path.
 4. Uncertainty calibration (model-only and with the gap term).
 5. Parameter selection for E-path by LOTO cross-validation; one-at-a-time sensitivity.
 6. Pairwise statistics with driver-clustered bootstrap.
 7. Slow-corner artefact investigation on VER lap 16 vs NOR lap 14 (illustrative case only).

Run from the repository root:  python scripts/m02b_suzuka_development.py
"""

from __future__ import annotations

import logging
import pickle
import time
from dataclasses import replace
from pathlib import Path

import fastf1
import numpy as np
import pandas as pd

from apex.alignment.baselines import method_a, method_b, method_c, method_d
from apex.alignment.fastf1_adapter import lap_flags, raw_lap_from_fastf1
from apex.alignment.method_e import MethodEConfig, fit_method_e
from apex.alignment.quality import alignment_eligibility, section_quality
from apex.alignment.session import build_session_reference
from apex.alignment.types import RawLap

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs" / "generated" / "m02b"
OUT.mkdir(parents=True, exist_ok=True)
logging.getLogger("fastf1").setLevel(logging.ERROR)

BASE = MethodEConfig(path_model=True)
METHODS = {
    "A": lambda r, ref, ln, c: method_a(r, ref, ln, c),
    "B": lambda r, ref, ln, c: method_b(r, ref, ln, c),
    "C": lambda r, ref, ln, c: method_c(r, ref, ln, c),
    "D": lambda r, ref, ln, c: method_d(r, ref, ln, c),
    "E-time": lambda r, ref, ln, c: fit_method_e(r, ref, ln, replace(
        c, domain="time", path_model=False, compute_cov=False)),
    "E-dist": lambda r, ref, ln, c: fit_method_e(r, ref, ln, replace(c, path_model=False)),
    "E-path": lambda r, ref, ln, c: fit_method_e(r, ref, ln, c),
}


def withheld(raw: RawLap, which: str) -> RawLap:
    return RawLap(**{**raw.__dict__, "anchors": raw.anchors.withhold(which)})


def thinned(raw: RawLap, keep_every: int) -> RawLap:
    idx = np.arange(0, len(raw.pos_t), keep_every)
    return RawLap(**{**raw.__dict__, "pos_t": raw.pos_t[idx], "x": raw.x[idx],
                     "y": raw.y[idx], "z": raw.z[idx]})


def load():
    fastf1.Cache.configure(cache_dir=str(ROOT / "data" / "cache"))
    fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(2025, "Japanese Grand Prix", "Q")
    s.load(laps=True, telemetry=True, weather=False, messages=False)
    q1, q2, q3 = s.laps.split_qualifying_sessions()
    part = {}
    for name, qq in (("Q1", q1), ("Q2", q2), ("Q3", q3)):
        for i in (qq.index if qq is not None else []):
            part[i] = name
    rows, raws = [], {}
    for i, lap in s.laps.iterrows():
        key = (lap.Driver, int(lap.LapNumber))
        rec = dict(drv=lap.Driver, team=lap.Team, lap=int(lap.LapNumber), part=part.get(i, "?"),
                   lap_time=lap.LapTime.total_seconds() if pd.notna(lap.LapTime) else np.nan)
        try:
            raw = raw_lap_from_fastf1(lap)
            ok, reasons = alignment_eligibility(lap_flags(lap), raw)
        except Exception as e:  # noqa: BLE001 - record and exclude, never crash the audit
            ok, reasons, raw = False, [f"telemetry unavailable: {type(e).__name__}"], None
        rec.update(eligible=ok, reasons="; ".join(reasons))
        rows.append(rec)
        if ok:
            raws[key] = raw
    return s, pd.DataFrame(rows), raws


def build_folds(laps_df, raws, cfg):
    folds = {}
    for team in sorted(laps_df.team.unique()):
        calib = [raws[k] for k in raws if laps_df.set_index(["drv", "lap"]).loc[k, "team"] != team]
        folds[team] = build_session_reference(calib, cfg)
    return folds


def heldout(laps_df, raws, folds, cfg, methods, with_sd=True, subset=None):
    team_of = laps_df.set_index(["drv", "lap"]).team
    rows = []
    keys = list(raws) if subset is None else subset
    for key in keys:
        raw = raws[key]
        ref, lines = folds[team_of.loc[key]]
        for w, s_line, t_line in (("s1", lines.s1, raw.anchors.t_s1),
                                  ("s2", lines.s2, raw.anchors.t_s2)):
            r = withheld(raw, w)
            for name, fn in methods.items():
                c = cfg if (with_sd and name in ("E-dist", "E-path")) else replace(
                    cfg, compute_cov=False)
                try:
                    tr = fn(r, ref, lines, c)
                    pred = tr.time_at(np.array([s_line]))[0]
                except Exception as e:  # noqa: BLE001
                    rows.append(dict(drv=key[0], lap=key[1], line=w, method=name, err_ms=np.nan,
                                     note=type(e).__name__))
                    continue
                rec = dict(drv=key[0], lap=key[1], team=team_of.loc[key], line=w, method=name,
                           err_ms=1e3 * (pred - t_line), monotone=tr.monotone)
                if tr.cov is not None:
                    q = section_quality(raw, tr, s_line - 1.0, s_line + 1.0)
                    rec["sd_ms"] = 1e3 * tr.time_sd(np.array([s_line]))[0]
                    rec["gap_sd_ms"] = 1e3 * q["gap_sd_s"]
                    rec["gap_s"] = q["gap_s"]
                rows.append(rec)
    return pd.DataFrame(rows)


def cluster_boot_sd(df, col, n=2000, seed=0):
    """SD of col with a bootstrap over drivers (clusters). Returns (sd, lo, hi)."""
    rng = np.random.default_rng(seed)
    groups = [g[col].dropna().to_numpy() for _, g in df.groupby("drv")]
    est = np.std(np.concatenate(groups), ddof=1)
    bs = []
    for _ in range(n):
        pick = rng.integers(0, len(groups), len(groups))
        bs.append(np.std(np.concatenate([groups[i] for i in pick]), ddof=1))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return est, lo, hi


def summarise(H, label):
    out = []
    for m, g in H.groupby("method"):
        sd, lo, hi = cluster_boot_sd(g, "err_ms")
        e = g.err_ms.dropna()
        out.append(dict(config=label, method=m, n=len(e), mean=e.mean(), sd=sd, sd_lo=lo,
                        sd_hi=hi, med_abs=e.abs().median(), p90_abs=e.abs().quantile(.9),
                        max_abs=e.abs().max()))
    return pd.DataFrame(out)


def main():
    t0 = time.time()
    s, laps_df, raws = load()
    laps_df.to_csv(OUT / "suzuka_eligibility.csv", index=False)
    log = [f"Suzuka 2025 Q development run, FastF1 {fastf1.__version__}",
           f"lap rows {len(laps_df)}, alignment-eligible {int(laps_df.eligible.sum())}, "
           f"drivers {laps_df[laps_df.eligible].drv.nunique()}, teams "
           f"{laps_df[laps_df.eligible].team.nunique()}",
           "exclusion reasons: " + str(laps_df[~laps_df.eligible].reasons.str.split("; ")
                                       .explode().value_counts().to_dict())]
    el = laps_df[laps_df.eligible]
    log.append(f"eligible laps by part {el.part.value_counts().to_dict()}; lap time range "
               f"{el.lap_time.min():.3f}-{el.lap_time.max():.3f} s")

    folds_path = OUT / "suzuka_folds.pkl"
    if folds_path.exists():
        folds = pickle.loads(folds_path.read_bytes())
    else:
        folds = build_folds(laps_df, raws, BASE)
        folds_path.write_bytes(pickle.dumps(folds))
    log.append("LOTO references: lengths " + ", ".join(
        f"{t[:8]} {r.length:.1f}" for t, (r, _) in folds.items()))
    log.append("LOTO line stations S1/S2 spread: S1 " + f"{np.ptp([ln.s1 for _, ln in folds.values()]):.2f} m, S2 "
               f"{np.ptp([ln.s2 for _, ln in folds.values()]):.2f} m")
    print("\n".join(log), flush=True)

    # ---- 3/4. held-out anchors, all methods, default config
    H = heldout(laps_df, raws, folds, BASE, METHODS)
    H.to_csv(OUT / "suzuka_heldout_all_methods.csv", index=False)
    S = summarise(H, "default")
    log.append("\n[A] Held-out S1/S2 crossing-time error, LOTO, all eligible laps (ms; SD with "
               "driver-cluster bootstrap 95% CI):")
    log.append(S.round(1).to_string(index=False))
    for m in ("E-dist", "E-path"):
        g = H[(H.method == m)].dropna(subset=["sd_ms"])
        z_model = g.err_ms / g.sd_ms
        z_full = g.err_ms / np.hypot(g.sd_ms, g.gap_sd_ms)
        log.append(f"{m} calibration: model-only |z|<1 {np.mean(np.abs(z_model)<1):.2f} |z|<2 "
                   f"{np.mean(np.abs(z_model)<2):.2f}; with gap term |z|<1 "
                   f"{np.mean(np.abs(z_full)<1):.2f} |z|<2 {np.mean(np.abs(z_full)<2):.2f}; "
                   f"median model sd {g.sd_ms.median():.1f} ms; empirical SD {g.err_ms.std():.1f}"
                   f"; required inflation for 68% coverage "
                   f"{np.quantile(np.abs(g.err_ms / np.hypot(g.sd_ms, g.gap_sd_ms)), 0.68):.2f}")
    print("\n".join(log[-6:]), flush=True)

    # ---- 5. parameter selection (E-path, LOTO CV) and sensitivity (subset)
    keys = sorted(raws)
    sub = keys[::2]
    grid_rows = []
    only = {"E-path": METHODS["E-path"]}
    for lam_c in (1e5, 1e6, 1e7):
        for lam_n in (1e3, 1e4, 1e5):
            cfg = replace(BASE, lam_c=lam_c, lam_n=lam_n, compute_cov=False)
            h = heldout(laps_df, raws, folds, cfg, only, with_sd=False, subset=sub)
            grid_rows.append(dict(lam_c=lam_c, lam_n=lam_n, rms=np.sqrt(np.mean(h.err_ms**2)),
                                  sd=h.err_ms.std(), mean=h.err_ms.mean()))
            print(f"  grid lam_c={lam_c:g} lam_n={lam_n:g}: rms {grid_rows[-1]['rms']:.1f}",
                  flush=True)
    Gd = pd.DataFrame(grid_rows)
    Gd.to_csv(OUT / "suzuka_lambda_grid.csv", index=False)
    best = Gd.loc[Gd.rms.idxmin()]
    log.append("\n[B] E-path smoothing grid, LOTO held-out RMS on half the laps (ms):")
    log.append(Gd.round(1).to_string(index=False))
    log.append(f"Selected (development only): lam_c={best.lam_c:g}, lam_n={best.lam_n:g}")
    chosen = replace(BASE, lam_c=float(best.lam_c), lam_n=float(best.lam_n))

    sens = []
    variants = {
        "chosen": chosen,
        "s_g=0.5": replace(chosen, s_g=0.5), "s_g=2.0": replace(chosen, s_g=2.0),
        "s_tau=0.020": replace(chosen, s_tau=0.020), "s_tau=0.050": replace(chosen, s_tau=0.050),
        "lag=0.00": replace(chosen, lag=0.0), "lag=0.05": replace(chosen, lag=0.05),
        "lag=0.13": replace(chosen, lag=0.13), "lag=0.18": replace(chosen, lag=0.18),
        "window=60": replace(chosen, window=60.0), "window=150": replace(chosen, window=150.0),
        "u_step=2.5": replace(chosen, u_step=2.5), "u_step=10": replace(chosen, u_step=10.0),
        "no path model": replace(chosen, path_model=False),
    }
    for label, cfg in variants.items():
        h = heldout(laps_df, raws, folds, replace(cfg, compute_cov=False), only, with_sd=False,
                    subset=sub)
        sens.append(dict(variant=label, rms=np.sqrt(np.mean(h.err_ms**2)), sd=h.err_ms.std(),
                         mean=h.err_ms.mean(), max_abs=h.err_ms.abs().max()))
        print(f"  sens {label}: rms {sens[-1]['rms']:.1f}", flush=True)
    # reference built from ALL eligible laps (leaky) vs LOTO
    all_ref = build_session_reference(list(raws.values()), chosen)
    leaky = {t: all_ref for t in folds}
    h = heldout(laps_df, raws, leaky, replace(chosen, compute_cov=False), only, with_sd=False,
                subset=sub)
    sens.append(dict(variant="reference: all laps (leaky)", rms=np.sqrt(np.mean(h.err_ms**2)),
                     sd=h.err_ms.std(), mean=h.err_ms.mean(), max_abs=h.err_ms.abs().max()))
    # coverage: keep every 2nd position sample
    thin = {k: thinned(raws[k], 2) for k in sub}
    h = heldout(laps_df, thin, folds, replace(chosen, compute_cov=False), only, with_sd=False,
                subset=sub)
    sens.append(dict(variant="half the position samples", rms=np.sqrt(np.mean(h.err_ms**2)),
                     sd=h.err_ms.std(), mean=h.err_ms.mean(), max_abs=h.err_ms.abs().max()))
    Sv = pd.DataFrame(sens)
    Sv.to_csv(OUT / "suzuka_sensitivity.csv", index=False)
    log.append("\n[C] E-path one-at-a-time sensitivity (LOTO held-out, half the laps, ms):")
    log.append(Sv.round(1).to_string(index=False))

    # ---- 6. pairwise statistics (lap-level errors, driver-clustered)
    E = H[H.method == "E-path"].pivot_table(index=["drv", "lap"], columns="line",
                                            values="err_ms").dropna().reset_index()
    pairs = []
    for i in range(len(E)):
        for j in range(i + 1, len(E)):
            a, b = E.iloc[i], E.iloc[j]
            kind = ("within-driver" if a.drv == b.drv else "teammate"
                    if laps_df.set_index(["drv", "lap"]).loc[(a.drv, a.lap), "team"]
                    == laps_df.set_index(["drv", "lap"]).loc[(b.drv, b.lap), "team"]
                    else "cross-team")
            for w in ("s1", "s2"):
                pairs.append(dict(kind=kind, line=w, drv=a.drv, err_ms=a[w] - b[w]))
    Pp = pd.DataFrame(pairs)
    log.append("\n[D] Pairwise held-out split error (E-path), descriptive; SD CI by driver "
               "cluster (pairs share laps and drivers):")
    for kind, g in Pp.groupby("kind"):
        sd, lo, hi = cluster_boot_sd(g, "err_ms", n=500)
        log.append(f"  {kind:14s} n_pairs={len(g)//2:5d}  SD {sd:5.1f} ms [{lo:.1f}, {hi:.1f}]")

    # ---- 7. slow-corner investigation, VER16 vs NOR14 (reference excludes both teams)
    pair_keys = [("VER", 16), ("NOR", 14)]
    team_of = laps_df.set_index(["drv", "lap"]).team
    excl = {team_of.loc[k] for k in pair_keys}
    calib = [raws[k] for k in raws if team_of.loc[k] not in excl]
    ref, lines = build_session_reference(calib, chosen)
    tracks = {}
    for name, cfg in (("E-time", replace(chosen, domain="time", path_model=False)),
                      ("E-dist", replace(chosen, path_model=False)), ("E-path", chosen)):
        tracks[name] = [fit_method_e(raws[k], ref, lines, cfg) for k in pair_keys]
    grid = np.arange(0.0, lines.length, 5.0)
    # reference speed profile: median over calibration laps of station rate
    vprof = []
    for raw in calib[:30]:
        tr = fit_method_e(raw, ref, lines, replace(chosen, compute_cov=False))
        vprof.append(np.interp(grid, tr.sigma, tr.rate))
    vmed = np.median(vprof, axis=0)
    curves = {"grid": grid, "vmed": vmed}
    for name, (ta, tb) in tracks.items():
        d = (ta.time_at(grid) - ta.time_at(np.array([0.0]))[0]) - (
            tb.time_at(grid) - tb.time_at(np.array([0.0]))[0])
        curves[f"d_{name}"] = d
        if ta.cov is not None:
            zero = np.zeros_like(grid)
            curves[f"sd_{name}"] = np.sqrt(ta.interval_var(zero, grid)
                                           + tb.interval_var(zero, grid))
    np.savez(OUT / "suzuka_ver_nor_curves.npz", **curves,
             ref_xy=ref.xy, s1=lines.s1, s2=lines.s2)
    log.append("\n[E] VER16 vs NOR14 (illustrative; reference excludes both teams). Largest "
               "delta change over any 60 m window, and where:")
    k = 12
    for name in tracks:
        d = curves[f"d_{name}"]
        jumps = np.abs(d[k:] - d[:-k])
        i = int(np.argmax(jumps))
        log.append(f"  {name:7s} max 60 m change {1e3*jumps[i]:6.1f} ms at {grid[i]:6.0f}-"
                   f"{grid[i+k]:6.0f} m (median speed there {3.6*vmed[i:i+k].min():.0f} km/h); "
                   f"changes >50 ms: {int(np.sum(jumps > 0.05))} windows")
    # slow-zone sections: resolvability only (no performance interpretation)
    slow = vmed < 150 / 3.6
    edges = np.flatnonzero(np.diff(slow.astype(int)))
    zones = []
    for a_i, b_i in zip(edges[::2], edges[1::2]):
        zones.append((max(grid[a_i] - 150, 1.0), min(grid[b_i] + 150, lines.length - 1)))
    ta, tb = tracks["E-path"]
    rawa, rawb = (raws[k_] for k_ in pair_keys)
    from apex.alignment.delta import section_delta
    zrows = []
    for a_s, b_s in zones:
        dt, sd_full = section_delta(ta, tb, a_s, b_s, raw_a=rawa, raw_b=rawb)
        _, sd_model = section_delta(ta, tb, a_s, b_s)
        qa, qb = section_quality(rawa, ta, a_s, b_s), section_quality(rawb, tb, a_s, b_s)
        zrows.append(dict(start_m=a_s, end_m=b_s, vmin_kmh=3.6 * vmed[(grid >= a_s)
                                                                   & (grid <= b_s)].min(),
                          abs_delta_ms=abs(1e3 * dt), sd_model_ms=1e3 * sd_model,
                          sd_full_ms=1e3 * sd_full, resolved=abs(dt) > 2 * sd_full,
                          quality=f"{qa['status']}/{qb['status']}",
                          gap_s=max(qa["gap_s"], qb["gap_s"])))
    Z = pd.DataFrame(zrows)
    Z.to_csv(OUT / "suzuka_ver_nor_slow_sections.csv", index=False)
    log.append(f"  slow-zone sections (<150 km/h median, +/-150 m): {len(Z)}; resolved at 2 sigma "
               f"(model+gap): {int(Z.resolved.sum())}; median sigma {Z.sd_full_ms.median():.0f} "
               f"ms (model-only {Z.sd_model_ms.median():.0f} ms). Magnitudes withheld from "
               f"summary by design; see CSV for diagnostics.")
    log.append(f"\nruntime {time.time()-t0:.0f} s")
    (OUT / "suzuka_summary.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log[-20:]))


if __name__ == "__main__":
    main()
