"""Analysis of the M06 continuation experiments P1-P3 (decision rules pre-registered in
docs/research/m06/progress.md, 27 Nov 2026). Reads outputs/generated/m06/followup/<tag>/ and
writes outputs/generated/m06/analysis/followup_*.json|csv.

  python scripts/m06_followup_analyse.py <canary|offsets|lineonly> <tag> [<tag> ...]
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from apex.validation.stats import apply_rfail, r_adopt, session_table

ROOT = Path(__file__).resolve().parents[1]
FU = ROOT / "outputs" / "generated" / "m06" / "followup"
SESS = Path(os.environ.get("M06_SESS", ROOT / "outputs" / "generated" / "m06" / "sessions"))
OUT = Path(os.environ.get("M06_OUT", ROOT / "outputs" / "generated" / "m06" / "analysis"))
P_MS = 65.0                       # pre-registered plausible range (progress.md, P computed)
SIX = ("K0", "K1b", "K1c", "D", "E-path", "E-dist")


def _circuit(tag):
    return json.loads((SESS / tag / "manifest.json").read_text())["meta"]["location"]


def canary(tags):
    res = {}
    for tag in tags:
        s = json.loads((FU / tag / "canary_dose.json").read_text())
        for m in ("E-path", "E-dist"):
            g = {k.split("|", 1)[1]: v for k, v in s.items() if k.startswith(m + "|")}
            stiff, mid, froz, bump = g["1e-05|+0"], g["0.0001|+0"], g["0.001|+0"], g["1e-05|+5"]
            mono = stiff["median_abs"] <= mid["median_abs"] <= froz["median_abs"]
            res[f"{tag}|{m}"] = dict(
                frozen=froz, s1e4=mid, s1e5=stiff, negative_control=bump,
                stiff_pass=bool(stiff["within_1ms"] >= 0.99), monotone=bool(mono),
                control_fails=bool(bump["within_1ms"] < 0.5),
                verified=bool(stiff["within_1ms"] >= 0.99 and mono
                              and bump["within_1ms"] < 0.5))
    res["harness_verified_all"] = all(v["verified"] for k, v in res.items()
                                      if isinstance(v, dict))
    _write("followup_canary.json", res)


def _table(df, value="e_dur"):
    df = df.rename(columns={value: "e"}).copy()
    df["fail"] = df["fail"].fillna("")
    scored, rep = apply_rfail(df[["circuit", "session", "driver", "lap_number", "method",
                                  "e", "fail"]])
    return session_table(scored), rep


def offsets(tags):
    rows, res = [], {}
    for tag in tags:
        g = pd.read_csv(FU / tag / "offset_grid.csv")
        g["session"], g["circuit"] = tag, _circuit(tag)
        for d, gd in g.groupby("delta_ms"):
            st, rep = _table(gd)
            st["delta_ms"] = d
            rows.append(st)
    st = pd.concat(rows)
    st.to_csv(OUT / "followup_offsets_session.csv", index=False)
    for tag, gs in st.groupby("session"):
        piv = gs.pivot_table(index="delta_ms", columns="method", values="rms")
        fails = gs.pivot_table(index="delta_ms", columns="method", values="failures")
        adopt, rank = {}, {}
        for d, gd in gs.groupby("delta_ms"):
            core = gd[gd.method.isin(("K0", "K1b", "K1c", "D"))]
            adopt[int(d)] = r_adopt(core)
            if gd.method.nunique() == 6:
                rank[int(d)] = list(gd.sort_values("rms").method)
        margin_k0 = piv["D"] - piv["K0"]
        inP = piv.index[(piv.index >= -P_MS) & (piv.index <= P_MS)]
        survive = all(adopt[int(d)]["passed"] for d in inP)
        dstar = int(piv["D"].idxmin())

        def crossing(series, level):
            s = series.sort_index()
            out = []
            for (d0, v0), (d1, v1) in zip(s.items(), list(s.items())[1:]):
                if (v0 - level) * (v1 - level) < 0:
                    out.append(round(d0 + (level - v0) * (d1 - d0) / (v1 - v0), 1))
            return out

        res[tag] = dict(
            rms_by_delta=piv.round(2).to_dict(orient="index"),
            failures_by_delta={int(k): v for k, v in fails.fillna(0).astype(int)
                               .to_dict(orient="index").items()},
            r_adopt_by_delta=adopt, ranking_by_delta=rank,
            k0_minus_d_margin_crossings={"5ms": crossing(margin_k0, 5.0),
                                         "0ms": crossing(margin_k0, 0.0)},
            r_adopt_passes_all_delta_in_P=bool(survive),
            failing_deltas_in_P=[int(d) for d in inP if not adopt[int(d)]["passed"]],
            oracle_delta_for_D_ms=dstar, rms_D_at_oracle=float(piv.loc[dstar, "D"]),
            k0_margin_at_oracle=float(piv.loc[dstar, "D"] - piv.loc[dstar, "K0"]),
            r_adopt_at_oracle=adopt[dstar])
    res["P_ms"] = P_MS
    res["survives_offsets_all_sessions"] = all(res[t]["r_adopt_passes_all_delta_in_P"]
                                               for t in tags)
    _write("followup_offsets.json", res)


def lineonly(tags):
    res, allrows = {}, []
    for tag in tags:
        d = FU / tag
        sc = pd.read_csv(d / "lineonly_scores.csv")
        sc = sc[sc["mask"] == "sf"].copy()
        sc["session"], sc["circuit"] = tag, _circuit(tag)
        # paired laps: present in every variant
        nvar = sc.groupby(["driver", "lap_number"]).variant.nunique()
        keep = set(nvar[nvar == sc.variant.nunique()].index)
        sc = sc[[k in keep for k in zip(sc.driver, sc.lap_number)]]
        out = {}
        for v, gv in sc.groupby("variant"):
            st, rep = _table(gv)
            st["variant"] = v
            allrows.append(st)
            out[v] = dict(rms=st.set_index("method").rms.round(2).to_dict(),
                          failures=st.set_index("method").failures.to_dict(),
                          r_adopt=r_adopt(st[st.method.isin(("K0", "K1b", "K1c", "D"))]))
        base = out["standard"]["rms"]
        for v in ("line_only", "line_only_centred"):
            out[v]["rms_change_vs_standard"] = {m: round(out[v]["rms"][m] - base[m], 2)
                                                for m in SIX}
        c = out["line_only_centred"]
        same_adopt = (c["r_adopt"]["choice"] == out["standard"]["r_adopt"]["choice"]
                      and c["r_adopt"]["passed"] == out["standard"]["r_adopt"]["passed"])
        out["no_material_leakage_rule"] = dict(
            max_abs_rms_change_centred=float(max(abs(x) for x in
                                                 c["rms_change_vs_standard"].values())),
            r_adopt_unchanged=bool(same_adopt),
            passed=bool(same_adopt and all(abs(x) <= 2.0 for x in
                                           c["rms_change_vs_standard"].values())))
        # reproduction: rescored standard vs the published session scores (same code path)
        pub = pd.read_csv(SESS / tag / "scores.csv")
        pub = pub[(pub["mask"] == "sf") & pub.method.isin(SIX)][["driver", "lap_number",
                                                                  "method", "e_dur"]]
        std = sc[sc.variant == "standard"][["driver", "lap_number", "method", "e_dur"]]
        j = std.merge(pub, on=["driver", "lap_number", "method"], suffixes=("", "_pub"))
        out["standard_reproduces_published_max_abs_ms"] = float(
            (j.e_dur - j.e_dur_pub).abs().max())
        out["paired_laps"] = len(keep)
        # boundary structure and association with the label and with D's error
        b = pd.read_csv(d / "lineonly_boundaries.csv")
        b = b[b.in_cohort]
        b = b.merge(std[std.method == "D"][["driver", "lap_number", "e_dur"]],
                    on=["driver", "lap_number"], how="left")
        lo_d = sc[(sc.variant == "line_only") & (sc.method == "D")][["driver", "lap_number",
                                                                       "e_dur"]]
        b = b.merge(lo_d.rename(columns={"e_dur": "e_dur_lo"}), on=["driver", "lap_number"],
                    how="left")
        info = json.loads((d / "lineonly_info.json").read_text())
        z = b.dropna(subset=["d_end_ms", "e_dur", "e_dur_lo"])
        out["boundaries"] = dict(
            cohort_laps=int(len(b)), d_end_zero_frac=float((b.d_end_ms.abs() < 0.5).mean()),
            d_end_q=dict(zip(("q05", "q50", "q95", "min"),
                             np.round([b.d_end_ms.quantile(0.05), b.d_end_ms.median(),
                                       b.d_end_ms.quantile(0.95), b.d_end_ms.min()], 1)
                             .tolist())),
            start_end_equal_frac=float(((b.d_start_ms - b.d_end_ms).abs() < 0.5).mean()),
            corr_d_end_vs_D_error_standard=float(np.corrcoef(z.d_end_ms, z.e_dur)[0, 1]),
            corr_d_end_vs_D_error_change=float(np.corrcoef(z.d_end_ms,
                                                           z.e_dur_lo - z.e_dur)[0, 1]),
            median_d_end_used_for_centring=info["median_d_end_ms"],
            cohort_info={k: dict(cohort=v["cohort"], lost=len(v["lost"]),
                                 gained=len(v["gained"]))
                         for k, v in info.items() if isinstance(v, dict)})
        res[tag] = out
    pd.concat(allrows).to_csv(OUT / "followup_lineonly_session.csv", index=False)
    res["no_material_leakage_all_sessions"] = all(res[t]["no_material_leakage_rule"]["passed"]
                                                  for t in tags)
    _write("followup_lineonly.json", res)


def _write(name, obj):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / name).write_text(json.dumps(obj, indent=1, default=float))
    print(json.dumps(obj, indent=1, default=float)[:6000])


if __name__ == "__main__":
    what, tags = sys.argv[1], sys.argv[2:]
    {"canary": canary, "offsets": offsets, "lineonly": lineonly}[what](tags)
