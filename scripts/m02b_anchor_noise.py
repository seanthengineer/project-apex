"""M02b follow-up: are official timing events exact on the telemetry clock?

Hypothesis: each official timing event disagrees with the telemetry clock by a random
~tens of ms (M02a.1 measured ~43 ms SD of telemetry position at timing-line crossings).
Near-hard anchors (s_anchor = 1 ms) then force the fit through that noise, and the held-out
target itself carries the same noise, so the model SD (~9 ms) under-states the error ~4x.

Test (Suzuka development data, LOTO references, every second eligible lap):
  E-path with s_anchor in {0.001, 0.02, 0.035, 0.05} s. For each, held-out S1/S2 error and
  coverage of sd_total = sqrt(sd_model^2 + gap_term^2 + s_anchor^2): the last term is the
  withheld target's own event noise, assumed equal to the anchor noise. Baseline D included.

Run from the repository root AFTER m02b_suzuka_development.py (reuses its fold cache).
"""

from __future__ import annotations

import pickle
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m02b_suzuka_development import (  # noqa: E402
    METHODS,
    OUT,
    cluster_boot_sd,
    heldout,
    load,
)
from apex.alignment.method_e import MethodEConfig  # noqa: E402

CHOSEN = MethodEConfig(path_model=True, lam_c=1e7, lam_n=1e4)


def main():
    _, laps_df, raws = load()
    folds = pickle.loads((OUT / "suzuka_folds.pkl").read_bytes())
    sub = sorted(raws)[::2]
    rows, log = [], []
    hd = heldout(laps_df, raws, folds, CHOSEN, {"D": METHODS["D"]}, with_sd=False, subset=sub)
    sd, lo, hi = cluster_boot_sd(hd, "err_ms", n=1000)
    log.append(f"D (reference): n={len(hd)} mean {hd.err_ms.mean():+.1f} SD {sd:.1f} "
               f"[{lo:.1f}, {hi:.1f}] ms")
    for s_a in (0.001, 0.02, 0.035, 0.05):
        cfg = replace(CHOSEN, s_anchor=s_a)
        h = heldout(laps_df, raws, folds, cfg, {"E-path": METHODS["E-path"]}, subset=sub)
        tot = np.sqrt(h.sd_ms**2 + h.gap_sd_ms**2 + (1e3 * s_a) ** 2)
        z = h.err_ms / tot
        sd, lo, hi = cluster_boot_sd(h, "err_ms", n=1000)
        rows.append(dict(s_anchor_ms=1e3 * s_a, n=len(h), mean=h.err_ms.mean(), sd=sd,
                         sd_lo=lo, sd_hi=hi, median_pred_sd=tot.median(),
                         cover1=np.mean(np.abs(z) < 1), cover2=np.mean(np.abs(z) < 2)))
        print(rows[-1], flush=True)
    R = pd.DataFrame(rows)
    R.to_csv(OUT / "suzuka_anchor_noise.csv", index=False)
    log.append("E-path with soft anchors (held-out S1/S2, LOTO, half the laps):")
    log.append(R.round(2).to_string(index=False))
    (OUT / "suzuka_anchor_noise.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))


if __name__ == "__main__":
    main()
