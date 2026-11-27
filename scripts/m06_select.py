"""M06 F1 circuit selection (outcome-independent; proposal §4.3-4.4, frozen in selection/F1.md).

Greedy k-centre (maximin) on z-scored public descriptors, starting from the existing
development circuits; reserved circuits (D1) are excluded before any draw. Deterministic:
ties broken by circuit_id. Prints the full ordered list (the order IS the selection rule).

Run:  python scripts/m06_select.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FEAT = ["length_km", "street", "corners", "slow_corners", "longest_full_throttle_km"]

d = pd.read_csv(ROOT / "docs/research/m06/selection/descriptors.csv")
pool = d[~d.status.str.startswith("reserved")].sort_values("circuit_id").reset_index(drop=True)
X = pool[FEAT].to_numpy(float)
Z = (X - X.mean(0)) / X.std(0, ddof=0)
chosen = list(pool.index[pool.status == "development-existing"])
order = []
while len(chosen) < len(pool):
    rest = [i for i in pool.index if i not in chosen]
    dist = [min(np.linalg.norm(Z[i] - Z[j]) for j in chosen) for i in rest]
    best = rest[int(np.argmax(dist))]
    order.append((pool.circuit_id[best], round(max(dist), 3)))
    chosen.append(best)
print("start:", list(pool.circuit_id[pool.status == "development-existing"]))
for k, (c, dd) in enumerate(order, 1):
    print(f"{k:2d} {c:14s} maximin distance {dd}")
