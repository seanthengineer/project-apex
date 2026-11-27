"""M06 Stage 0e (E2): semi-synthetic recovery on a REAL development reference (R-E2).

Generating reference: the first LOTO fold reference of the session's M06 run (folds.pkl).
Speed profiles: the fastest cohort lap of each driver, registered with D using all four
anchors (frozen D config), speed vs station. Line positions: that fold's S1/S2 fractions.
Design and the fold-calibration deviation: apex.validation.semisynthetic and progress.md.

Run (after scripts/m06_session.py for the session):
  python scripts/m06_e2.py <year> "<event>" <session> [--sessions 20]
"""

from __future__ import annotations

import argparse
import json
import pickle
import time
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.banded import use_banded
from apex.validation import fastf1_adapter as va
from apex.validation.harness import build_cohort, frozen_d_config
from apex.validation.heldout import anchor_list, c_trajectory, candidates_from_c, masked_anchors
from apex.validation.semisynthetic import Spec, analyse_session, simulate_session

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = ([("G-shift", a) for a in (25.0, -25.0, 50.0, -50.0, 0.0)]
            + [("G-metre", 1.0), ("G-metre", 2.0), ("G-line", 1.0), ("G-path", 3.0),
               ("G-lag", 0.05), ("G-mix", 1.0), ("G-shift-mixed", 50.0)])
RANDOM_SIGN = {"G-metre", "G-line", "G-lag", "G-mix"}


def profiles_from_session(s, folds, cfg):
    lab = va.labels(s.laps)
    pred, notes = va.predictive_laps(va.mask_interior(s.laps))
    cohort, ptels = build_cohort(lab, pred, notes)
    co = cohort[cohort.cohort].merge(lab, on=["driver", "lap_number"], suffixes=("", "_l"))
    team0 = sorted(folds)[0]
    ref, lines = folds[team0]
    lab_i = lab.set_index(["driver", "lap_number"])
    profs, used = [], []
    co = co.assign(lt=[ptels[(r.driver, r.lap_number)].meta["lap_time"] for r in co.itertuples()])
    for drv, g in co.sort_values("lt").groupby("driver"):
        r = g.iloc[0]
        key = (r.driver, int(r.lap_number))
        raw = ptels[key].raw
        lr = lab_i.loc[key]
        tc, sc = c_trajectory(raw, ref, cfg)
        anc = anchor_list(masked_anchors(raw.anchors.t_start, raw.anchors.t_end, lr.t_s1,
                                         lr.t_s2, "all"), lines)
        td, sd = candidates_from_c(tc, sc, anc, cfg)[0]["D"]
        sig_car = np.interp(raw.car_t + cfg.lag, td, sd)
        m = (sig_car >= 0) & (sig_car < ref.length) & np.r_[True, np.diff(sig_car) > 0]
        grid = np.arange(0.0, ref.length, 2.0)
        v = np.interp(grid, sig_car[m], raw.speed_ms[m])
        profs.append((grid, v))
        used.append(key)
    return ref, lines, profs, used


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("year", type=int)
    ap.add_argument("event")
    ap.add_argument("session")
    ap.add_argument("--sessions", type=int, default=20)
    a = ap.parse_args()
    cfg = frozen_d_config()
    s, meta = va.load_session_guarded(a.year, a.event, a.session, purpose="development",
                                      cache_dir=ROOT / "data" / "cache", offline=True)
    tag = f"{a.year}_{meta['event'].replace(' ', '_')}_{a.session}"
    sdir = ROOT / "outputs" / "generated" / "m06" / "sessions" / tag
    man = json.loads((sdir / "manifest.json").read_text())
    folds = pickle.loads((sdir / man["folds_file"]).read_bytes())
    out = ROOT / "outputs" / "generated" / "m06" / "e2"
    out.mkdir(parents=True, exist_ok=True)
    with use_banded():
        ref, lines, profs, used = profiles_from_session(s, folds, cfg)
    frac = (lines.s1 / lines.length, lines.s2 / lines.length)
    np.savez(out / f"profiles_{tag}.npz", grid=profs[0][0], v=np.vstack([p[1] for p in profs]),
             s1=lines.s1, s2=lines.s2, length=lines.length)
    print(f"{tag}: L={ref.length:.1f} m, lines {frac[0]:.3f}/{frac[1]:.3f}, "
          f"{len(profs)} profiles", flush=True)
    kappa = ref.curvature(np.arange(0, ref.length, 1.0))
    rows = []
    t0 = time.time()
    for gi, (gen, amp) in enumerate(SETTINGS):
        for k in range(a.sessions):
            seed = 20261126 + 1000 * gi + k
            sign = np.random.default_rng(seed + 7).choice([-1.0, 1.0])
            spec = Spec(gen, amp * sign if gen in RANDOM_SIGN else amp)
            laps = simulate_session(ref, kappa, profs, spec, frac, seed)
            with use_banded():
                R = analyse_session(laps, ref, cfg)
            for x in R:
                x.update(circuit=tag, generator=gen, setting=amp, amplitude=spec.amplitude,
                         sim=k, seed=seed)
            rows += R
        print(f"  {gen:8s} {amp:+7.3f}: {a.sessions} sessions ({time.time() - t0:.0f} s)",
              flush=True)
        pd.DataFrame(rows).to_csv(out / f"e2_{tag}.csv", index=False)
    (out / f"e2_{tag}_profiles.txt").write_text("\n".join(f"{d} {n}" for d, n in used))


if __name__ == "__main__":
    main()
