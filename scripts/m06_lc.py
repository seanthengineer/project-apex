"""M06 LC: label-counterfactual invariance test (pre-registered in docs/research/m06/progress.md,
27 Nov 2026). Development sessions only.

For x in {+0.150, -0.150} s every lap's S1 crossing is moved x later in the raw TimingData
stream (S1T + x, S2T - x, S1 message x later; apex.validation.fastf1_adapter.
counterfactual_split_stream). FastF1 re-derives the laps; the masked PREDICTIVE branch must be
bit-identical to the standard one (boundaries, provider flags, eligibility, raw inputs), while
the LABEL must change by exactly -x (validity control). A planted leaky branch
(Time + 0.01 * (S2T - median S2T)) must fail (negative control).

Run: python scripts/m06_lc.py <year> "<event>" Q   ->  outputs/generated/m06/lc/<tag>.json
"""

from __future__ import annotations

import json
import sys
from dataclasses import astuple
from pathlib import Path

import numpy as np

from apex.validation import fastf1_adapter as va
from apex.validation.harness import build_cohort

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
OUT = ROOT / "outputs" / "generated" / "m06" / "lc"
FIELDS = ("LapStartTime", "Time", "IsAccurate", "Deleted", "TrackStatus", "PitInTime",
          "PitOutTime", "LapTime")
SHIFTS = (0.150, -0.150)


def _key(laps):
    return laps.assign(Driver=laps["Driver"].astype(str),
                       LapNumber=laps["LapNumber"].astype(int)).set_index(["Driver",
                                                                            "LapNumber"])


def _same(a, b, col):
    x, y = a[col], b[col]
    both_na = x.isna() & y.isna()
    return bool(((x == y) | both_na).all())


def _predictive(laps, lab):
    pred, notes = va.predictive_laps(va.mask_interior(laps))
    return build_cohort(lab, pred, notes)


def _raw_equal(t1, t2):
    if set(t1) != set(t2):
        return False
    for k in t1:
        r1, r2 = t1[k].raw, t2[k].raw
        for f in ("car_t", "speed_ms", "pos_t", "x", "y"):
            if not np.array_equal(getattr(r1, f), getattr(r2, f), equal_nan=True):
                return False
        if not np.array_equal(np.array(astuple(r1.anchors)), np.array(astuple(r2.anchors)),
                              equal_nan=True):
            return False
    return True


def main():
    year, event, session = int(sys.argv[1]), sys.argv[2], sys.argv[3]
    s, meta = va.load_session_guarded(year, event, session, purpose="development",
                                      cache_dir=CACHE, offline=True)
    tag = f"{year}_{meta['event'].replace(' ', '_')}_{session}"
    std = _key(s.laps)
    lab = va.labels(s.laps)
    coh0, tel0 = _predictive(s.laps, lab)
    res = dict(tag=tag, laps=int(len(std)), cohort=int(coh0.cohort.sum()), shifts={})
    for x in SHIFTS:
        cf_laps = va.derived_laps(year, meta["event"], session, cache_dir=CACHE, offline=True,
                                  transform=lambda r, x=x: va.counterfactual_split_stream(r, x),
                                  messages=True, telemetry=True)
        cf = _key(cf_laps)
        same_index = bool(std.index.equals(cf.index))
        fields = {c: _same(std, cf.reindex(std.index), c) for c in FIELDS}
        coh1, tel1 = _predictive(cf_laps, lab)            # labels fixed: predictive branch only
        same_elig = bool((coh0.pred_eligible.to_numpy() == coh1.pred_eligible.to_numpy()).all())
        same_raw = _raw_equal(tel0, tel1)
        # validity control: the counterfactual LABEL moves by -x
        lab1 = va.labels(cf_laps).set_index(["driver", "lap_number"]).reindex(
            lab.set_index(["driver", "lap_number"]).index)
        l0 = lab.set_index(["driver", "lap_number"])
        ok = l0.label_available.to_numpy() & lab1.label_available.fillna(False).to_numpy(bool)
        d = (lab1.label_duration - l0.label_duration).to_numpy()[ok]
        label_moved = float(np.mean(np.abs(np.round(d * 1000) - round(-x * 1000)) <= 1))

        def leaky(lt):              # negative control: a branch that sees the label
            s2 = lt["Sector2Time"].dt.total_seconds()
            return lt["Time"].dt.total_seconds() + 0.01 * (s2 - s2.median())
        neg_detects = bool(((leaky(std) - leaky(cf.reindex(std.index))).abs() > 1e-9).any())
        passed = bool(same_index and all(fields.values()) and same_elig and same_raw)
        res["shifts"][f"{x:+.3f}"] = dict(
            same_lap_index=same_index, fields_identical=fields, eligibility_identical=same_elig,
            raw_inputs_identical=same_raw, lc_pass=passed, label_moved_frac=label_moved,
            label_control_ok=bool(label_moved >= 0.90), negative_control_detects=neg_detects,
            label_available_laps=int(ok.sum()))
        print(tag, f"{x:+.3f}", "LC", passed, "label", round(label_moved, 3), "neg", neg_detects,
              flush=True)
    res["lc_pass_all"] = all(v["lc_pass"] for v in res["shifts"].values())
    res["controls_ok"] = all(v["label_control_ok"] and v["negative_control_detects"]
                             for v in res["shifts"].values())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{tag}.json").write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if k != "shifts"}), flush=True)


if __name__ == "__main__":
    main()
