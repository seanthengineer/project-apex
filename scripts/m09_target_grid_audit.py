"""M09.6 audit of review finding V6: consensus-grid placement in the target-lap check.

    python scripts/m09_target_grid_audit.py     # after m09_panel.py --stage analyse

The frozen M08 consensus statistic (apex.integrity.position.consensus_support) places its
10 m grid at the minimum coordinate of all laps passed to it, so the target lap's own
coordinates can move the cell boundaries. This audit does NOT change that frozen code. For
every analysed lap of the M09 panel it recomputes only the consensus statistic with grid
origins that no lap can move (anchored at multiples of the cell, then shifted by 0, 1/3 and
2/3 of a cell in x and y: nine grids) and reports whether the consensus flag
(min support < TargetConfig.support_flag over the samples the screen uses) would differ from
the frozen result. The other target statistics (anchor, kinematic, feed lag) do not use the
grid. Output: docs/research/m09/results/target_grid_audit.csv. Diagnostic only; no
measurement, eligibility or verdict is changed by it.
"""

from __future__ import annotations

import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
GEN = ROOT / "outputs" / "generated" / "m09" / "panel"
RES = ROOT / "docs" / "research" / "m09" / "results"
OFFSETS = [(dx, dy) for dx in (0.0, 1 / 3, 2 / 3) for dy in (0.0, 1 / 3, 2 / 3)]


def _cells(xy, x0, y0, cell):
    return (((xy[:, 0] - x0) // cell).astype(np.int64), ((xy[:, 1] - y0) // cell).astype(np.int64))


def _coverage(paths, x0, y0, nx, ny, cell):
    count = np.zeros((nx, ny), np.int32)
    offs = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)]
    for p in paths:
        ix, iy = _cells(p, x0, y0, cell)
        cov = np.unique(np.concatenate([(ix + dx) * ny + (iy + dy) for dx, dy in offs]))
        np.add.at(count.reshape(-1), cov, 1)
    return count


def audit_session(sid: str) -> list[dict]:
    from apex.integrity.position import ScreenConfig, _consistent_path, used_samples
    from apex.integrity.target import TargetConfig
    cfg, tcfg = ScreenConfig(), TargetConfig()
    ps = pickle.loads((GEN / sid / "prepared.pkl").read_bytes())
    rec = pd.read_csv(GEN / sid / "records.csv", usecols=["driver", "lap"])
    analysed = sorted({(str(d), int(k)) for d, k in zip(rec.driver, rec.lap)})
    panel = ps._panel()
    praw = [ps.store.laps[k].raw for k in panel]
    ppath = [_consistent_path(r, cfg) for r in praw]
    out = []
    for key in analysed:
        if key not in ps.store.laps:
            continue
        frozen = ps.target_for(key)
        inside = key in panel
        raw = ps.store.laps[key].raw
        raws = praw if inside else praw + [raw]
        paths = ppath if inside else ppath + [_consistent_path(raw, cfg)]
        n = len(raws)
        if n < cfg.min_laps:
            continue
        allxy = np.vstack([np.column_stack([r.x, r.y]) for r in raws])
        lo, hi = allxy.min(0), allxy.max(0)
        use = used_samples(raw, cfg)
        mins = []
        for dx, dy in OFFSETS:
            x0 = np.floor(lo[0] / cfg.cell_m) * cfg.cell_m - 2 * cfg.cell_m + dx * cfg.cell_m
            y0 = np.floor(lo[1] / cfg.cell_m) * cfg.cell_m - 2 * cfg.cell_m + dy * cfg.cell_m
            nx = int((hi[0] - x0) // cfg.cell_m) + 3
            ny = int((hi[1] - y0) // cfg.cell_m) + 3
            count = _coverage(paths, x0, y0, nx, ny, cfg.cell_m)
            ix, iy = _cells(np.column_stack([raw.x, raw.y]), x0, y0, cfg.cell_m)
            sup = (count[ix, iy] - 1) / (n - 1)
            s = sup[use]
            s = s[np.isfinite(s)]
            mins.append(float(s.min()) if len(s) else np.nan)
        mins = np.array(mins)
        flags = np.isfinite(mins) & (mins < tcfg.support_flag)
        out.append(dict(
            session=sid, driver=key[0], lap=key[1], in_panel=inside, panel_laps=len(panel),
            frozen_min_support=None if frozen is None else frozen.min_support,
            frozen_flag_consensus=None if frozen is None else frozen.flag_consensus,
            frozen_flagged_any=None if frozen is None else frozen.flagged,
            fixed_grid_min_support_low=float(np.nanmin(mins)),
            fixed_grid_min_support_high=float(np.nanmax(mins)),
            fixed_grid_flags=int(flags.sum()), grids=len(OFFSETS)))
    return out


def main() -> int:
    st = json.loads((GEN / "state.json").read_text())
    rows = []
    for d in st["slots"].values():
        if d.get("session"):
            rows += audit_session(d["session"])
    t = pd.DataFrame(rows)
    t.to_csv(RES / "target_grid_audit.csv", index=False)
    changed = t[(t.fixed_grid_flags > 0) != t.frozen_flag_consensus.astype(bool)]
    print(len(t), "analysed laps;", int(t.frozen_flag_consensus.astype(bool).sum()),
          "frozen consensus flags;", int((t.fixed_grid_flags > 0).sum()),
          "flagged under any fixed grid;", len(changed), "laps whose flag would differ")
    print("lowest min support under fixed grids:", round(float(t.fixed_grid_min_support_low.min()), 3))
    return 0


if __name__ == "__main__":
    sys.exit(main())
