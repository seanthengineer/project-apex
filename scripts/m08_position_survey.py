"""M08 position-integrity survey of every eligible lap in the development sessions.

Per lap: the kinematic window drift (apex.integrity.position.window_drift) and the consensus
support of its position samples against the session's other eligible laps. Session-wide
screen (descriptive survey); the experiments apply the screen per calibration set.

Run:  python scripts/m08_position_survey.py   ->  outputs/generated/m08/survey/laps.csv
"""

from __future__ import annotations

import sys
import time

import pandas as pd
from m08_common import DEVELOPMENT, GEN, load_store, tag

from apex.integrity.position import ScreenConfig, screen_laps


def survey(year, event, cfg=ScreenConfig()):
    st = load_store(year, event)
    el = st.eligibility[st.eligibility.eligible]
    keys = [(r.driver, int(r.lap_number)) for r in el.itertuples()]
    res = screen_laps([st.laps[k].raw for k in keys], cfg)
    return pd.DataFrame([dict(session=tag(year, event), driver=k[0], lap_number=k[1],
                              team=st.team_of(k), **r.__dict__) for k, r in zip(keys, res)])


def main():
    sessions = DEVELOPMENT if len(sys.argv) < 2 else [(int(sys.argv[1]), sys.argv[2])]
    out = GEN / "survey"
    out.mkdir(parents=True, exist_ok=True)
    frames = []
    for y, e in sessions:
        t0 = time.time()
        d = survey(y, e)
        frames.append(d)
        print(f"{tag(y, e):34s} laps {len(d):4d}  kinematic {int(d.flagged_kinematic.sum()):3d}"
              f"  consensus {int(d.flagged_consensus.sum()):3d}  anchor {int(d.flagged_anchor.sum()):3d}  max drift "
              f"{d.max_drift_m.max():7.1f} m  ({time.time() - t0:.0f} s)", flush=True)
    pd.concat(frames).to_csv(out / "laps.csv", index=False)


if __name__ == "__main__":
    main()
