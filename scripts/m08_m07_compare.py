"""M08: M07 battles with and without the position screen, against the published M07 record.

Reads outputs/generated/m08/m07runs/{off,on}/ (python -m apex.comparison --no-figures, with
--position-screen for 'on') and docs/research/m07/results/evidence_matrix.csv.

  status table   per battle: published status (M07 A1), unscreened re-run, screened run,
                 reference length and ratio, excluded calibration laps
  corner deltas  per battle with excluded laps: change of every speed and station value in
                 corner_summary.csv between the two runs (downstream corner descriptors)

Run:  python scripts/m08_m07_compare.py  ->  outputs/generated/m08/m07_compare_*.csv
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd
from m08_common import GEN, ROOT

RUNS = GEN / "m07runs"


def battles(mode):
    out = {}
    for f in glob.glob(str(RUNS / mode / "*" / "*" / "*" / "battle.json")):
        p = Path(f)
        b = json.loads(p.read_text())
        s = b.get("summary", {})
        rc, cal = s.get("reference_check", {}), s.get("calibration", {})
        excl = (cal.get("position_screen") or {}).get("excluded", [])
        out[(int(p.parts[-4]), p.parts[-3].replace("-position-screen", ""), b["battle"])] = dict(
            status=b["status"], dir=p.parent,
            limits=";".join(r["code"] for r in b.get("reasons", [])
                            if r["severity"] != "note"),
            reference_m=rc.get("reference_length_m"), ratio=rc.get("length_ratio"),
            geometry_laps=cal.get("geometry_laps"), excluded=len(excl),
            excluded_laps=";".join(f"{e['driver']} {e['lap_number']}" for e in excl))
    return out


def main():
    off, on = battles("off"), battles("on")
    em = pd.read_csv(ROOT / "docs/research/m07/results/evidence_matrix.csv")
    em["slug"] = em.event.str.lower().str.replace(" ", "-")
    pub = {(int(r.year), r.slug, r.battle): r.status for r in em.itertuples()}
    rows, deltas = [], []
    for k in sorted(set(off) | set(on)):
        a, b = off.get(k, {}), on.get(k, {})
        rows.append(dict(year=k[0], event=k[1], battle=k[2], published=pub.get(k),
                         unscreened=a.get("status"), screened=b.get("status"),
                         reproduces_published=(None if a.get("status") is None
                                               else pub.get(k) == a.get("status")),
                         limits_unscreened=a.get("limits"), limits_screened=b.get("limits"),
                         reference_unscreened_m=a.get("reference_m"),
                         reference_screened_m=b.get("reference_m"),
                         ratio_screened=b.get("ratio"), geometry_laps_unscreened=a.get(
                             "geometry_laps"), geometry_laps_screened=b.get("geometry_laps"),
                         excluded=b.get("excluded"), excluded_laps=b.get("excluded_laps")))
        if a.get("status") in (None, "rejected") or b.get("status") in (None, "rejected"):
            continue
        ca = pd.read_csv(a["dir"] / "corner_summary.csv")
        cb = pd.read_csv(b["dir"] / "corner_summary.csv")
        num = [c for c in ca.columns if c in cb.columns and pd.api.types.is_numeric_dtype(ca[c])
               and not pd.api.types.is_bool_dtype(ca[c])
               and c not in ("zone_id",)]
        key = [c for c in ("zone_id", "phase", "quantity", "metric") if c in ca.columns]
        m = ca.merge(cb, on=key, suffixes=("_off", "_on"))
        same_zones = len(ca) == len(cb) and (ca.zone == cb.zone).all()
        verdicts = [c for c in ca.columns if c.endswith("_verdict") or c == "zone_time_status"]
        vchg = int(sum((m[f"{c}_on"].astype(str) != m[f"{c}_off"].astype(str)).sum()
                       for c in verdicts))
        deltas.append(dict(year=k[0], event=k[1], battle=k[2], column="(verdicts)",
                           excluded=b.get("excluded"), n=int(len(m) * len(verdicts)),
                           changed=vchg, same_zones=bool(same_zones)))
        for c in num:
            if c in key:
                continue
            d = (m[f"{c}_on"] - m[f"{c}_off"]).abs()
            deltas.append(dict(year=k[0], event=k[1], battle=k[2], column=c,
                               excluded=b.get("excluded"), n=int(d.notna().sum()),
                               max_abs_change=float(d.max()) if d.notna().any() else np.nan,
                               changed=int((d > 1e-9).sum())))
    S = pd.DataFrame(rows)
    S.to_csv(GEN / "m07_compare_status.csv", index=False)
    pd.DataFrame(deltas).to_csv(GEN / "m07_compare_corner_deltas.csv", index=False)
    print(S.drop(columns=["excluded_laps", "limits_unscreened", "limits_screened"]).to_string())


if __name__ == "__main__":
    main()
