"""M09.6 evidence counts (protocol F.9) and descriptive hypothesis strata.

    python scripts/m09_evidence.py      # after m09_panel.py --stage hypotheses

Reads the generated panel tables (outputs/generated/m09/panel/<session>/tables/<battle>/) and
writes, to docs/research/m09/results/:

  evidence_counts.csv  every row of every session, battle, source (deciding laps, cohort laps),
                       table (corner phases, downstream stations) and use, at three levels:
                       measurements, deciding-lap comparisons and cohort contrasts (verdict
                       rows, with judged / separating / not-judged counts). Rows are counted by
                       eligibility, with withheld rows (not assessed, unsupported, not
                       applicable, not judged) counted, not dropped. This is the F.9 table;
                       evidence_summary.csv (written by the frozen panel runner) covers the
                       corner-phase measurement rows only.
  h1_strata.csv        H1 items by quantity and alignment class, and by the size of the
                       method-D deciding-lap difference: descriptive only (Codex cycle 1, M1)
  h2_strata.csv        H2 items by method-D bracket width and by event type: descriptive only

The strata do not change, re-test or replace the frozen H1 to H3 verdicts (protocol A,
amendment M09-A1). They show what the pooled statistics are made of.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
GEN = ROOT / "outputs" / "generated" / "m09" / "panel"
RES = ROOT / "docs" / "research" / "m09" / "results"
ELIG = ("supported", "conditional", "exploratory", "prohibited", "not applicable")
TABLES = (  # (file, level, source, table)
    ("phase_laps", "measurement", "deciding", "corner phases"),
    ("cohort_lap_records", "measurement", "cohort", "corner phases"),
    ("downstream_laps", "measurement", "deciding", "downstream stations"),
    ("downstream_cohort_lap_records", "measurement", "cohort", "downstream stations"),
    ("phase_pair", "comparison", "deciding", "corner phases"),
    ("downstream_pair", "comparison", "deciding", "downstream stations"),
    # cohort contrasts (M09.6 cycle 2, V5): every judged and unjudged contrast row
    ("cohort_verdicts", "cohort contrast", "cohort", "corner phases"),
    ("downstream_cohort_verdicts", "cohort contrast", "cohort", "downstream stations"),
)
JUDGED = ("exceeds", "overlapping")


def _use(d: pd.DataFrame, table: str) -> pd.Series:
    """Evidence use of each row; cohort verdict tables carry a descriptor instead."""
    if "use" in d:
        return d["use"]
    if "descriptor" in d and table == "corner phases":
        from apex.corner_analysis.phases import QUANTITY
        return d["descriptor"].map(lambda q: QUANTITY[q].use if q in QUANTITY else "")
    if table == "downstream stations" and "verdict" in d:
        return pd.Series("speed_at_station", index=d.index)
    return pd.Series("", index=d.index)


def sessions() -> list[str]:
    st = json.loads((GEN / "state.json").read_text())
    return [d["session"] for d in st["slots"].values() if d.get("session")]


def _read(f: Path) -> pd.DataFrame:
    return pd.read_csv(f) if f.exists() and f.stat().st_size > 2 else pd.DataFrame()


def evidence_counts(sids: list[str]) -> pd.DataFrame:
    rows = []
    for sid in sids:
        for bdir in sorted(p for p in (GEN / sid / "tables").iterdir() if p.is_dir()):
            for name, level, source, table in TABLES:
                d = _read(bdir / f"{name}.csv")
                if not len(d):
                    continue
                use = _use(d, table).fillna("").replace("", "derived or not observed")
                vd = d["verdict"].fillna("") if "verdict" in d else None
                # downstream cohort contrasts carry no eligibility (no gate is applied to
                # them; they are H3 inputs): counted as not applicable, never dropped
                el = (d["eligibility"].fillna("") if "eligibility" in d else
                      pd.Series("", index=d.index)).replace("", "not applicable")
                st = d["measurement_status"].fillna("") if "measurement_status" in d else \
                    pd.Series("", index=d.index)
                ob = d["observation"].fillna("") if "observation" in d else \
                    pd.Series("", index=d.index)
                for u in sorted(use.unique()):
                    k = use == u
                    r = dict(session=sid, battle=bdir.name, level=level, source=source,
                             table=table, use=u, rows=int(k.sum()))
                    r |= {e: int((el[k] == e).sum()) for e in ELIG}
                    r["not_assessed"] = int((st[k] == "not_assessed").sum())
                    r["disqualified"] = int((st[k] == "disqualified").sum())
                    r["unsupported_observation"] = int((ob[k] == "unsupported").sum())
                    if vd is not None:      # cohort contrasts: judged, separating, not judged
                        r["judged"] = int(vd[k].isin(JUDGED).sum())
                        r["separating"] = int((vd[k] == "exceeds").sum())
                        r["not_judged"] = int((~vd[k].isin(JUDGED)).sum())
                    rows.append(r)
    out = pd.DataFrame(rows)
    assert (out[list(ELIG)].sum(axis=1) == out.rows).all(), "every row is counted once"
    return out


def _rate(g: pd.DataFrame) -> pd.Series:
    return pd.Series(dict(items=len(g), outcome=int(g.outcome.sum()),
                          rate=float(g.outcome.mean()) if len(g) else np.nan))


def h1_strata(sids: list[str]) -> pd.DataFrame:
    from apex.corner_analysis.phases import QUANTITY
    h1 = pd.read_csv(RES / "h1_items.csv")
    deltas = []
    for sid in sids:
        for bdir in (GEN / sid / "tables").iterdir():
            p = _read(bdir / "phase_pair.csv")
            if len(p):
                deltas.append(p.assign(battle=f"{sid}:{bdir.name}")[
                    ["battle", "zone_id", "quantity", "delta_D"]])
    h1 = h1.merge(pd.concat(deltas), on=["battle", "zone_id", "quantity"], how="left")
    h1["use"] = h1.quantity.map(lambda q: QUANTITY[q].use)
    h1["abs_delta_D"] = h1.delta_D.abs()
    edges = {"speed_at_station": [0, 2, 5, 10, 20, np.inf], "minimum_speed":
             [0, 2, 5, 10, 20, np.inf], "gear_at_station": [-0.5, 0.5, np.inf],
             "event_location": [0, 10, 25, 50, 100, np.inf]}
    h1["size_bin"] = [
        str(pd.cut([a], edges[u], include_lowest=True)[0]) if np.isfinite(a) else "n/a"
        for a, u in zip(h1.abs_delta_D, h1.use)]
    parts = []
    for by, label in ((["quantity", "comparison"], "quantity x alignment"),
                      (["use", "size_bin", "comparison"], "use x |delta D| x alignment"),
                      (["comparison"], "alignment")):
        g = h1.groupby(by, dropna=False).apply(_rate, include_groups=False).reset_index()
        parts.append(g.assign(stratum=label))
    return pd.concat(parts, ignore_index=True)


def h2_strata(sids: list[str]) -> pd.DataFrame:
    h2 = pd.read_csv(RES / "h2_items.csv")
    rec = pd.concat([pd.read_csv(GEN / s / "records.csv", usecols=lambda c: c in (
        "session", "driver", "lap", "zone_id", "quantity", "low_D", "high_D"))
        for s in sids], ignore_index=True).drop_duplicates(
        ["session", "driver", "lap", "zone_id", "quantity"])
    h2 = h2.merge(rec, on=["session", "driver", "lap", "zone_id", "quantity"], how="left")
    h2["bracket_D_m"] = h2.high_D - h2.low_D
    h2["width_bin"] = pd.cut(h2.bracket_D_m, [0, 10, 15, 20, np.inf], include_lowest=True
                             ).astype(str)
    h2["speed_class"] = np.where(h2.cls == 1, "low (below session median)", "high")
    parts = []
    for by, label in ((["width_bin", "speed_class"], "bracket width x speed class"),
                      (["quantity", "speed_class"], "event type x speed class"),
                      (["speed_class"], "speed class")):
        g = h2.groupby(by, dropna=False).apply(_rate, include_groups=False).reset_index()
        parts.append(g.assign(stratum=label))
    return pd.concat(parts, ignore_index=True)


def main() -> int:
    sys.path.insert(0, str(ROOT / "src"))
    sids = sessions()
    ev = evidence_counts(sids)
    ev.to_csv(RES / "evidence_counts.csv", index=False)
    h1_strata(sids).to_csv(RES / "h1_strata.csv", index=False)
    h2_strata(sids).to_csv(RES / "h2_strata.csv", index=False)
    extra = [c for c in ("judged", "separating", "not_judged") if c in ev]
    tot = ev.groupby(["level", "table"])[list(ELIG) + ["rows"] + extra].sum()
    print(tot.to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
