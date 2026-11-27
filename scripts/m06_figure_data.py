"""Extract compact, derived figure data for the M06 gallery (development sessions only).

For each selected circuit: the LOTO fold reference polyline and timing-line stations, and one
representative cohort lap (median |K0 duration error|) with its car channels and position
samples mapped to the K0 reconstructed station. Extras: a Las Vegas lap on which frozen D fails
("retained anchor outside the reconstructed time range"), and the Suzuka 2025 deciding laps
(VER lap 16, NOR lap 14; M01). Reconstructed stations are model outputs, not measurements.

Run: python scripts/m06_figure_data.py   ->  outputs/generated/m06/figdata/*.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m06_session import ROOT, prepare  # noqa: E402

from apex.alignment.banded import use_banded  # noqa: E402
from apex.validation.heldout import (  # noqa: E402
    anchor_list,
    c_trajectory,
    candidates_from_c,
    crossings,
    masked_anchors,
)

OUT = ROOT / "outputs" / "generated" / "m06" / "figdata"
V2 = ROOT / "outputs" / "generated" / "m06" / "sessions_v2"
CIRCUITS = [(2025, "Japanese Grand Prix"), (2026, "Azerbaijan Grand Prix"),
            (2026, "Las Vegas Grand Prix"), (2026, "Singapore Grand Prix")]


def _f(a):
    return [round(float(v), 4) for v in np.asarray(a, float)]


def lap_record(P, key, with_d=True):
    ref, lines = P["folds"][P["team_of"][key]]
    tel = P["ptels"][key]
    raw = tel.raw
    lr = P["lab_i"].loc[key]
    with use_banded():
        tc, sc = c_trajectory(raw, ref, P["cfg"])
        anc = anchor_list(masked_anchors(raw.anchors.t_start, raw.anchors.t_end, np.nan, np.nan,
                                         "sf"), lines)
        cand, _, fails = candidates_from_c(tc, sc, anc, P["cfg"], return_failures=True)
    st_car = np.interp(raw.car_t, tc, sc, left=np.nan, right=np.nan)
    st_pos = np.interp(raw.pos_t, tc, sc, left=np.nan, right=np.nan)
    h = crossings(tc, sc, lines)
    q = np.gradient(sc, tc)
    rec = dict(driver=key[0], lap_number=int(key[1]), team=P["team_of"][key],
               t_start=float(raw.anchors.t_start), t_end=float(raw.anchors.t_end),
               t_s1=float(lr.t_s1), t_s2=float(lr.t_s2), label_s2=float(lr.t_s2 - lr.t_s1),
               k0_s1=float(h[0]), k0_s2=float(h[1]),
               q_s1=float(np.interp(h[0], tc, q)), q_s2=float(np.interp(h[1], tc, q)),
               car_t=_f(raw.car_t), car_station=_f(st_car), speed_kmh=_f(raw.speed_ms * 3.6),
               throttle=_f(tel.throttle_pct), brake=[bool(b) for b in tel.brake],
               gear=[int(g) for g in tel.gear], pos_t=_f(raw.pos_t), pos_station=_f(st_pos),
               pos_x=_f(raw.x), pos_y=_f(raw.y),
               removed_car_t=_f(tel.meta.get("removed_car_t", ())),
               k0_t=_f(tc[::5]), k0_station=_f(sc[::5]), d_fail=fails.get("D", ""))
    if with_d and "D" in cand:
        td, sd = cand["D"]
        rec.update(d_t=_f(td[::5]), d_station=_f(sd[::5]))
    return rec


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for year, event in CIRCUITS:
        P = prepare(year, event, "Q", out_root=V2)
        tag, co = P["tag"], P["co"]
        teams = sorted(P["folds"])
        ref, lines = P["folds"][teams[0]]
        sc = pd.read_csv(V2 / tag / "scores.csv")
        sf = sc[(sc["mask"] == "sf") & (sc.method == "K0") & (sc.fail.fillna("") == "")]
        sf = sf.assign(a=sf.e_dur.abs()).sort_values("a")
        med = sf.iloc[len(sf) // 2]
        rec = dict(tag=tag, circuit=P["meta"]["location"], year=year,
                   ref_x=_f(ref.xy[:, 0]), ref_y=_f(ref.xy[:, 1]), ref_s=_f(ref.s),
                   length=float(lines.length), s1=float(lines.s1), s2=float(lines.s2),
                   fold_team=teams[0], cohort=int(len(co)),
                   lap=lap_record(P, (str(med.driver), int(med.lap_number))))
        allsf = sc[(sc["mask"] == "sf")]
        if year == 2026 and "Las Vegas" in event:
            dfail = allsf[(allsf.method == "D") & allsf.fail.fillna("").str.contains("anchor")]
            k = dfail.iloc[0]
            rec["d_failure_lap"] = lap_record(P, (str(k.driver), int(k.lap_number)),
                                              with_d=False)
        if year == 2025 and "Japanese" in event:
            rec["pair"] = [lap_record(P, ("VER", 16)), lap_record(P, ("NOR", 14))]
        (OUT / f"{tag}.json").write_text(json.dumps(rec))
        print("wrote", tag, flush=True)


if __name__ == "__main__":
    main()
