"""M06 Stage 5 analysis under the frozen F2 rules (docs/research/m06/F2-validation-amendment.md;
written and dry-run on DEVELOPMENT data before any reserved access).

  python scripts/m06_validation_analyse.py            # validation panel (sessions_val)
  python scripts/m06_validation_analyse.py --dry-run <dev tags...>   # code check on dev data

F2 rules: primary = the three 2025 Q sessions (Monza, Hungaroring, Spa), Spa SQ secondary.
Panel inconclusive if a primary session is missing, fails a quality gate, is wet, has a
FoldError/failed run, or fails R-perturb. V1 circuit-weighted K0 improvement over D >= 5 ms;
V2 no primary circuit worse than D; V3 coverage of |e| <= 2 sigma in [0.90, 0.98] on each
primary circuit with the FROZEN speed-only band (sigma_t = 0, sigma_m = 2.4283 m, q from K0's
own crossing rates; failed laps keep their R-fail penalty error). R-B50: K0 per-circuit RMS
<= 50 / (2 sqrt 2) ms on every primary circuit. Everything else is descriptive.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from apex.validation.stats import apply_rfail, driver_boot, rms, session_table

ROOT = Path(__file__).resolve().parents[1]
SIGMA_T_MS, SIGMA_M_M = 0.0, 2.4283           # frozen in F2 section 5
B50 = 50.0 / (2.0 * np.sqrt(2.0))
PRIMARY = {"2025_Italian_Grand_Prix_Q": "Monza", "2025_Hungarian_Grand_Prix_Q": "Hungaroring",
           "2025_Belgian_Grand_Prix_Q": "Spa"}
SECONDARY = {"2025_Belgian_Grand_Prix_SQ": "Spa (SQ)"}
METHODS = ("D", "K0", "K1b", "K1c", "E-path", "E-dist")


def _session(root, tag):
    d = root / tag
    if not (d / "manifest.json").exists():
        return None
    man = json.loads((d / "manifest.json").read_text())
    sc = pd.read_csv(d / "scores.csv")
    sc["fail"] = sc["fail"].fillna("")
    sf = sc[(sc["mask"] == "sf") & sc.method.isin(METHODS)].copy()
    sf["session"], sf["circuit"] = tag, man["meta"]["location"]
    return man, sf


def _evaluate(tag, man, sf):
    gates = man["quality_gates"]
    chk = man.get("checks", {})
    perturb = bool(chk.get("perturb_same_cohort") and chk.get("perturb_same_raw")
                   and chk.get("perturb_same_scores"))
    scored, rep = apply_rfail(sf.rename(columns={"e_dur": "e"})[
        ["circuit", "session", "driver", "lap_number", "method", "e", "fail"]])
    st = session_table(scored).set_index("method")
    k0 = scored[scored.method == "K0"].merge(
        sf[sf.method == "K0"][["driver", "lap_number", "q_s1", "q_s2"]],
        on=["driver", "lap_number"], how="left")
    x = 1 / k0.q_s1 ** 2 + 1 / k0.q_s2 ** 2
    x = x.fillna(x.median())
    sig = np.sqrt(SIGMA_T_MS ** 2 + (SIGMA_M_M * 1e3) ** 2 * x)        # ms
    cov_speed = float(np.mean(np.abs(k0.e_scored) <= 2 * sig))
    # common-success laps (descriptive): laps on which every METHOD succeeded
    okl = sf.groupby(["driver", "lap_number"]).fail.apply(lambda f: (f == "").all())
    keep = set(okl[okl].index)
    cs = sf[[k in keep for k in zip(sf.driver, sf.lap_number)]]
    p = cs.pivot_table(index=["driver", "lap_number"], columns="method", values="e_dur")
    lo, hi, _ = (driver_boot(p.reset_index(), lambda d: rms(d["K0"]) - rms(d["D"]))
                 if len(p) else (np.nan, np.nan, 0))
    return dict(
        session=tag, circuit=man["meta"]["location"], cohort=man["cohort"],
        quality_gates=gates, gates_passed=bool(gates["passed"]), r_perturb_pass=perturb,
        rms={m: round(float(st.loc[m, "rms"]), 2) for m in METHODS if m in st.index},
        bias={m: round(float(st.loc[m, "bias"]), 2) for m in METHODS if m in st.index},
        failures={m: int(st.loc[m, "failures"]) for m in METHODS if m in st.index},
        rfail_penalty_ms=rep["penalty_ms"],
        k0_minus_d=round(float(st.loc["K0", "rms"] - st.loc["D", "rms"]), 2),
        v3_coverage_speed=round(cov_speed, 4),
        b50_met=bool(st.loc["K0", "rms"] <= B50),
        common_success=dict(laps=int(len(p)),
                            rms={m: round(rms(p[m]), 2) for m in METHODS if m in p},
                            k0_minus_d=round(rms(p["K0"]) - rms(p["D"]), 2) if len(p) else None,
                            driver_ci=[lo, hi]))


def main():
    args = sys.argv[1:]
    dry = "--dry-run" in args
    if dry:
        root = Path(os.environ.get("M06_SESS", ROOT / "outputs/generated/m06/sessions_v2"))
        tags = [a for a in args if a != "--dry-run"]
        primary = {t: t for t in tags}
        secondary = {}
        out = ROOT / "outputs" / "generated" / "m06" / "analysis_val_dryrun.json"
    else:
        root = ROOT / "outputs" / "generated" / "m06" / "sessions_val"
        primary, secondary = PRIMARY, SECONDARY
        out = ROOT / "outputs" / "generated" / "m06" / "analysis_val" / "validation.json"
    res = dict(dry_run=dry, frozen=dict(sigma_t_ms=SIGMA_T_MS, sigma_m_m=SIGMA_M_M,
                                        b50_ms=B50), sessions={}, inconclusive_reasons=[])
    for tag in list(primary) + list(secondary):
        got = _session(root, tag)
        if got is None:
            res["sessions"][tag] = dict(missing=True)
            if tag in primary:
                res["inconclusive_reasons"].append(f"{tag}: missing or failed run")
            continue
        ev = _evaluate(tag, *got)
        res["sessions"][tag] = ev
        if tag in primary:
            g = ev["quality_gates"]
            if not ev["gates_passed"]:
                res["inconclusive_reasons"].append(f"{tag}: quality gate failed ({g})")
            if g.get("wet_frac", 0) >= 0.20:
                res["inconclusive_reasons"].append(f"{tag}: wet")
            if not ev["r_perturb_pass"]:
                res["inconclusive_reasons"].append(f"{tag}: R-perturb failed")
    prim = [res["sessions"][t] for t in primary if not res["sessions"][t].get("missing")]
    if prim:
        res["circuit_weighted"] = {m: round(float(np.mean([s["rms"][m] for s in prim])), 2)
                                   for m in METHODS}
        imp = -float(np.mean([s["k0_minus_d"] for s in prim]))
        res["V1_improvement_ms"] = round(imp, 2)
        res["V1"] = bool(imp >= 5.0)
        res["V2"] = bool(all(s["k0_minus_d"] <= 0 for s in prim))
        res["V3"] = bool(all(0.90 <= s["v3_coverage_speed"] <= 0.98 for s in prim))
        res["B50"] = "met" if all(s["b50_met"] for s in prim) else "not met"
    if res["inconclusive_reasons"] or len(prim) < len(primary):
        res["outcome"] = "INCONCLUSIVE"
    else:
        res["outcome"] = "PASS" if (res["V1"] and res["V2"] and res["V3"]) else "FAIL"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
