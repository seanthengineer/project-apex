"""M08 prospective session selection (frozen in docs/research/m08/protocol.md section 4).

Greedy k-centre (maximin) on M06's frozen public descriptors, starting from the 18 circuits
already used in development; reserved circuits (M06 D1) are excluded before any draw. The
season of each selected circuit is the least-represented season (development set plus the
sessions already selected) in which its listed configuration held a qualifying session
before 30 November 2026; ties go to the most recent season. Deterministic; prints the table.

Run:  python scripts/m08_select.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FEAT = ["length_km", "street", "corners", "slow_corners", "longest_full_throttle_km"]
USED = {"suzuka", "baku", "marina_bay", "sakhir_outer", "jeddah", "montreal", "sochi",
        "paul_ricard", "mexico_city", "las_vegas", "portimao", "albert_park", "hockenheim",
        "zandvoort", "red_bull_ring", "silverstone", "yas_marina", "shanghai"}
DEV_SEASONS = {2019: 1, 2020: 2, 2021: 2, 2022: 1, 2023: 2, 2024: 4, 2025: 2, 2026: 6}
# seasons in which each candidate's listed configuration held a Grand Prix qualifying
# session before 30 Nov 2026 (public calendars; 2020 COTA cancelled, 2023 Imola cancelled)
SEASONS = {"cota": [2018, 2019, 2021, 2022, 2023, 2024, 2025, 2026],
           "losail": [2021, 2023, 2024, 2025, 2026], "miami": [2022, 2023, 2024, 2025, 2026],
           "nurburgring": [2020], "imola": [2020, 2021, 2022, 2024, 2025],
           "istanbul": [2020, 2021], "barcelona": [2023, 2024, 2025, 2026],
           "mugello": [2020], "sakhir": [2018, 2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]}
N_SELECT = 6


def order():
    d = pd.read_csv(ROOT / "docs/research/m06/selection/descriptors.csv")
    pool = d[~d.status.str.startswith("reserved")].sort_values("circuit_id").reset_index(
        drop=True)
    X = pool[FEAT].to_numpy(float)
    Z = (X - X.mean(0)) / X.std(0, ddof=0)
    chosen = [i for i in pool.index if pool.circuit_id[i] in USED]
    out = []
    while len(chosen) < len(pool):
        rest = [i for i in pool.index if i not in chosen]
        dist = [min(np.linalg.norm(Z[i] - Z[j]) for j in chosen) for i in rest]
        best = rest[int(np.argmax(dist))]
        out.append((pool.circuit_id[best], pool.event_name_hint[best], round(max(dist), 3)))
        chosen.append(best)
    return out


def seasons(selected):
    counts = dict(DEV_SEASONS)
    out = []
    for cid, event, _ in selected:
        cand = SEASONS[cid]
        y = sorted(cand, key=lambda s: (counts.get(s, 0), -s))[0]
        counts[y] = counts.get(y, 0) + 1
        out.append((cid, event, y))
    return out


if __name__ == "__main__":
    o = order()
    sel = seasons(o[:N_SELECT])
    for k, ((cid, event, dist), (_, _, y)) in enumerate(zip(o, sel + [(None,) * 3] * 9), 1):
        role = "selected" if k <= N_SELECT else "reserve"
        print(f"{k:2d} {cid:12s} {dist:5.3f} {role:8s} {y if role == 'selected' else ''} {event}")
