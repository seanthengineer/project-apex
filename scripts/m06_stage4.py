"""M06 Stage 4: checkpoint uncertainty (K4) and conditional corner scenarios (R2), development.

  K4  constant band vs speed-only band  sigma^2 = s_t^2 + s_m^2 (1/q_S1^2 + 1/q_S2^2)  on the
      primary duration errors; parameters by Gaussian ML on the OTHER circuits (leave-one-
      circuit-out; with two circuits this is a two-fold exchange, reported as such);
      coverage = fraction |e| <= 2 sigma_hat; 95 % interval score.
  R2  adversarial scenario: a smooth station error that is ZERO at every timing line and peaks
      at a corner apex with amplitude A in {0, 0.5, 1, 2} m. It is invisible to every
      checkpoint test by construction. Single-lap time error of an entry->apex section is
      ~ A / v_apex; a two-lap difference can reach 2 A / v_apex if the laps' errors have
      opposite signs. CONDITIONAL SCENARIO, NOT A MEASUREMENT; no pass/fail.

Run:  python scripts/m06_stage4.py <method> <tag> [<tag> ...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
G = ROOT / "outputs" / "generated" / "m06"
AMPS = (0.0, 0.5, 1.0, 2.0)


def interval_score(e, sig, alpha=0.05):
    z = 1.959963984540054
    lo, hi = -z * sig, z * sig
    w = hi - lo
    return w + (2 / alpha) * (np.maximum(lo - e, 0) + np.maximum(e - hi, 0))


def fit_constant(e):
    return float(np.sqrt(np.mean(e * e)))


def fit_speed(e, x):
    """ML for sigma^2 = st^2 + sm^2 x over a coarse-to-fine grid (x = 1/q1^2 + 1/q2^2)."""
    best = (np.inf, None)
    tot = np.mean(e * e)
    for st2 in np.linspace(0, tot * 1.5, 61):
        for sm2 in np.linspace(0, 1.5 * tot / max(np.mean(x), 1e-12), 61):
            v = st2 + sm2 * x
            if np.any(v <= 0):
                continue
            nll = np.sum(np.log(v) + e * e / v)
            if nll < best[0]:
                best = (nll, (st2, sm2))
    return best[1]


def k4(method, tags):
    rows = []
    for tag in tags:
        sc = pd.read_csv(G / "sessions" / tag / "scores.csv")
        es = pd.read_csv(G / "sessions" / tag / "estimates.csv")
        man = json.loads((G / "sessions" / tag / "manifest.json").read_text())
        d = sc[(sc["mask"] == "sf") & (sc.method == method)].merge(
            es[["driver", "lap_number", "v_s1", "v_s2"]], on=["driver", "lap_number"])
        d = d[d.fail.fillna("") == ""].dropna(subset=["e_dur", "v_s1", "v_s2"])
        d["x"] = 1 / d.v_s1 ** 2 + 1 / d.v_s2 ** 2          # q from the method's C trajectory
        d["circuit"] = man["meta"]["location"]
        rows.append(d)
    D = pd.concat(rows)
    out = []
    for c in D.circuit.unique():
        tr, te = D[D.circuit != c], D[D.circuit == c]
        sc_c = fit_constant(tr.e_dur.to_numpy())
        st2, sm2 = fit_speed(tr.e_dur.to_numpy(), tr.x.to_numpy())
        sig_s = np.sqrt(st2 + sm2 * te.x.to_numpy())
        e = te.e_dur.to_numpy()
        out.append(dict(held_out=c, n=len(e), sigma_const=sc_c,
                        cov_const=float(np.mean(np.abs(e) <= 2 * sc_c)),
                        is_const=float(np.mean(interval_score(e, sc_c))),
                        st=float(np.sqrt(st2)), sm=float(np.sqrt(sm2)),
                        cov_speed=float(np.mean(np.abs(e) <= 2 * sig_s)),
                        is_speed=float(np.mean(interval_score(e, sig_s)))))
    return pd.DataFrame(out)


def corners(grid, v, prom=15 / 3.6):
    """Apexes: local speed minima with >= prom m/s rise on both sides (simple scan)."""
    out = []
    n = len(v)
    for i in range(1, n - 1):
        if v[i] <= v[i - 1] and v[i] < v[i + 1]:
            left = v[max(0, i - 150):i].max() if i > 0 else v[i]
            right = v[i + 1:min(n, i + 150)].max()
            if left - v[i] >= prom and right - v[i] >= prom:
                if not out or grid[i] - out[-1][0] > 60:
                    out.append((grid[i], v[i]))
    return out


def r2(tags):
    rows = []
    for tag in tags:
        p = np.load(G / "e2" / f"profiles_{tag}.npz")
        v = np.median(p["v"], axis=0)
        for s, va in corners(p["grid"], v):
            rec = dict(session=tag, apex_station_m=round(float(s)), v_apex_kmh=round(va * 3.6, 1))
            for A in AMPS:
                rec[f"single_lap_ms_A{A:g}"] = round(1e3 * A / va, 1)
                rec[f"two_lap_worst_ms_A{A:g}"] = round(2e3 * A / va, 1)
            rows.append(rec)
    return pd.DataFrame(rows)


def _main():
    method, tags = sys.argv[1], sys.argv[2:]
    out = G / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    K = k4(method, tags)
    K.to_csv(out / f"k4_{method}.csv", index=False)
    print(K.round(3).to_string(index=False))
    R = r2(tags)
    R.to_csv(out / "r2_adversarial.csv", index=False)
    print(R.to_string(index=False))
    for t in tags:
        print(t, missing(t).to_dict())


def missing(tag, n_laps=40):
    """Missing-observation sensitivity on REAL cohort laps (development): thin the position
    feed (keep every 2nd / 3rd sample) or open a 2 s gap in BOTH feeds centred on the
    predicted S1 crossing; recompute start/finish-only K0 and D durations."""
    import pickle
    from dataclasses import replace

    from apex.alignment.banded import use_banded
    from apex.validation import fastf1_adapter as va
    from apex.validation.harness import build_cohort, frozen_d_config
    from apex.validation.heldout import (anchor_list, c_trajectory, candidates_from_c,
                                         crossings, masked_anchors)

    man = json.loads((G / "sessions" / tag / "manifest.json").read_text())
    folds = pickle.loads((G / "sessions" / tag / man["folds_file"]).read_bytes())
    m = man["meta"]
    s, _ = va.load_session_guarded(m["year"], m["event"], m["session"], purpose="development",
                                   cache_dir=ROOT / "data" / "cache", offline=True)
    lab = va.labels(s.laps)
    pred, notes = va.predictive_laps(va.mask_interior(s.laps))
    cohort, ptels = build_cohort(lab, pred, notes)
    co = cohort[cohort.cohort]
    rng = np.random.default_rng(20261126)
    keys = [tuple(k) for k in co[["driver", "lap_number"]].to_numpy()]
    keys = [keys[i] for i in rng.choice(len(keys), min(n_laps, len(keys)), replace=False)]
    li = lab.set_index(["driver", "lap_number"])
    cfg = frozen_d_config()
    rows = []
    with use_banded():
        for key in keys:
            tel = ptels[key]
            ref, lines = folds[tel.meta["team"]]
            raw = tel.raw
            lr = li.loc[key]
            anc = anchor_list(masked_anchors(raw.anchors.t_start, raw.anchors.t_end, np.nan,
                                             np.nan, "sf"), lines)
            tc0, sc0 = c_trajectory(raw, ref, cfg)
            t_s1_hat = crossings(tc0, sc0, lines)[0]
            variants = {"full": raw}
            for k in (2, 3):
                idx = np.arange(0, len(raw.pos_t), k)
                variants[f"pos_thin_{k}"] = replace(raw, pos_t=raw.pos_t[idx], x=raw.x[idx],
                                                    y=raw.y[idx], z=raw.z[idx])
            kp = np.abs(raw.pos_t - t_s1_hat) > 1.0
            kc = np.abs(raw.car_t - t_s1_hat) > 1.0
            variants["gap_2s_at_S1"] = replace(raw, pos_t=raw.pos_t[kp], x=raw.x[kp],
                                               y=raw.y[kp], z=raw.z[kp], car_t=raw.car_t[kc],
                                               speed_ms=raw.speed_ms[kc])
            for name, rv in variants.items():
                try:
                    tc, sc = c_trajectory(rv, ref, cfg)
                    cand = candidates_from_c(tc, sc, anc, cfg)[0]
                except Exception as ex:  # noqa: BLE001
                    cand, why = {}, type(ex).__name__
                for mth in ("K0", "D"):
                    try:
                        if mth not in cand:
                            raise RuntimeError(why if not cand else "candidate failed")
                        h = crossings(*cand[mth], lines)
                        rows.append(dict(driver=key[0], lap_number=key[1], variant=name,
                                         method=mth, e_dur=1e3 * ((h[1] - h[0])
                                                                  - (lr.t_s2 - lr.t_s1))))
                    except Exception as ex:  # noqa: BLE001
                        rows.append(dict(driver=key[0], lap_number=key[1], variant=name,
                                         method=mth, fail=type(ex).__name__))
    R = pd.DataFrame(rows)
    R.to_csv(G / "analysis" / f"missing_{tag}.csv", index=False)
    ok = R.dropna(subset=["e_dur"])
    return ok.groupby(["variant", "method"]).e_dur.apply(
        lambda x: float(np.sqrt(np.mean(x * x)))).round(2)


if __name__ == "__main__":
    _main()
