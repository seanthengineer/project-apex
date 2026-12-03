"""Evaluation of the M09 hypotheses H1-H3 (protocol section A; operational details fixed by
amendment M09-A1 before any M09 panel session was acquired).

Decision rule (protocol A, unchanged): the statistic is a difference of two proportions; a
95 % percentile interval from a cluster bootstrap (10,000 resamples, seed 20261203; clusters
are battles for H1 and sessions for H2, H3; pooled proportions, ratio of summed counts);
PASS if the interval lies above zero, FAIL if below, INCONCLUSIVE if it contains zero;
NOT EVALUABLE with fewer than 8 battles (H1) or 4 sessions (H2, H3), or fewer than 20 items
in either class. M09-A1 adds: a resample in which a class is empty is undefined; if fewer
than 95 % of resamples are defined the verdict is NOT EVALUABLE.

Inputs (one row per item; built by the *_items functions)
  H1  deciding-lap comparisons of a quantity with an evidence use, both laps' measurements fit
      for use; class robust (1) vs alignment-sensitive or within resolution (0); outcome: the
      cohort contrast of the same zone and quantity, computed on the drivers' OTHER eligible
      laps (deciding laps removed), is 'exceeds' in the direction of the deciding-lap
      primary-method (D) difference. Comparisons whose cohort contrast is not judged
      ('too few laps', 'unsupported') or whose battle has no cohort are excluded.
  H2  event-location measurements of every analysed lap (deduplicated per session, driver,
      lap, zone and quantity) with all four methods supported and one event identity
      (alignment agree or spread_disclosed); class low (1) vs high (0) local event speed
      (below / at-or-above the session median); outcome: spread_disclosed.
  H3  cohort downstream profiles: zones whose exit station (+0 m) and +200 m station are
      both judged ('exceeds' or 'overlapping'); class exit separated (1) vs not (0);
      outcome: +200 m 'exceeds' (for separated exits: with the exit's direction).
All are associations; none is causal and none concerns time.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from apex.corner_analysis.cohort import M09_DESCRIPTORS, cohort_contrasts

N_BOOT = 10_000
SEED = 20261203
MIN_DEFINED = 0.95
RULES = {"H1": dict(cluster="battle", min_clusters=8, min_per_class=20),
         "H2": dict(cluster="session", min_clusters=4, min_per_class=20),
         "H3": dict(cluster="session", min_clusters=4, min_per_class=20)}
FIT = ("qualified", "qualified_with_flags")
NOT_ROBUST = ("alignment_sensitive", "within_resolution")


@dataclass(frozen=True)
class HypothesisResult:
    hypothesis: str
    verdict: str
    estimate: float | None
    low: float | None
    high: float | None
    n_clusters: int
    n_class1: int
    n_class0: int
    p_class1: float | None
    p_class0: float | None
    defined_fraction: float | None
    reason: str

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def cluster_bootstrap(items: pd.DataFrame, cluster: str, *, n_boot: int = N_BOOT,
                      seed: int = SEED):
    """(observed difference, low, high, defined fraction) of p(outcome | class 1) -
    p(outcome | class 0), resampling clusters with replacement (pooled proportions)."""
    keys = sorted(items[cluster].unique())
    g = {k: d for k, d in items.groupby(cluster)}
    K1 = np.array([g[k].outcome[g[k].cls == 1].sum() for k in keys], float)
    N1 = np.array([(g[k].cls == 1).sum() for k in keys], float)
    K0 = np.array([g[k].outcome[g[k].cls == 0].sum() for k in keys], float)
    N0 = np.array([(g[k].cls == 0).sum() for k in keys], float)
    obs = K1.sum() / N1.sum() - K0.sum() / N0.sum()
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(keys), size=(n_boot, len(keys)))
    s1, s0 = N1[idx].sum(1), N0[idx].sum(1)
    ok = (s1 > 0) & (s0 > 0)
    if not ok.any():
        return float(obs), None, None, 0.0
    diff = K1[idx].sum(1)[ok] / s1[ok] - K0[idx].sum(1)[ok] / s0[ok]
    lo, hi = np.percentile(diff, [2.5, 97.5])
    return float(obs), float(lo), float(hi), float(ok.mean())


def evaluate(name: str, items: pd.DataFrame) -> HypothesisResult:
    """Apply the protocol decision rule to an item table (columns cls, outcome, cluster)."""
    r = RULES[name]
    c = r["cluster"]
    n1 = int((items.cls == 1).sum()) if len(items) else 0
    n0 = int((items.cls == 0).sum()) if len(items) else 0
    nc = int(items[c].nunique()) if len(items) else 0
    p1 = float(items.outcome[items.cls == 1].mean()) if n1 else None
    p0 = float(items.outcome[items.cls == 0].mean()) if n0 else None

    def res(verdict, reason, est=None, lo=None, hi=None, frac=None):
        return HypothesisResult(name, verdict, est, lo, hi, nc, n1, n0, p1, p0, frac, reason)

    if nc < r["min_clusters"] or min(n1, n0) < r["min_per_class"]:
        return res("NOT EVALUABLE", f"{nc} {c}s (needs {r['min_clusters']}), {n1} vs {n0} "
                                    f"items (needs {r['min_per_class']} in each class)")
    est, lo, hi, frac = cluster_bootstrap(items, c)
    if frac < MIN_DEFINED or lo is None or hi is None:
        return res("NOT EVALUABLE", f"only {frac:.1%} of resamples define both classes",
                   est, lo, hi, frac)
    verdict = "PASS" if lo > 0 else "FAIL" if hi < 0 else "INCONCLUSIVE"
    return res(verdict, "decision rule applied", est, lo, hi, frac)


# ------------------------------------------------------------------ item tables
def h1_items(session: str, battle: str, pair: pd.DataFrame, laps: pd.DataFrame, cohort,
             deciding: dict) -> pd.DataFrame:
    """H1 items of one battle. pair: phases.pair_comparisons; laps: deciding-lap records;
    cohort: CohortResult (with descriptors and lap_records); deciding: role -> key."""
    cols = ["session", "battle", "zone_id", "quantity", "comparison", "cls", "outcome",
            "cohort_verdict"]
    if cohort is None or not len(cohort.descriptors) or not len(pair):
        return pd.DataFrame(columns=cols)
    drop = set(deciding.values())
    keep = [(d, int(n)) not in drop for d, n in zip(cohort.descriptors.driver,
                                                     cohort.descriptors.lap_number)]
    desc = cohort.descriptors[keep]
    lr = cohort.lap_records
    lr = lr[[(d, int(n)) not in drop for d, n in zip(lr.driver, lr.lap)]]
    if not len(desc):
        return pd.DataFrame(columns=cols)
    _, ver, _ = cohort_contrasts(desc, cohort.drivers, descriptors=M09_DESCRIPTORS,
                                 lap_records=lr, session=session)
    ver = ver.set_index(["zone_id", "descriptor"]).sort_index()
    idx = laps.set_index(["role", "zone_id", "quantity"]).sort_index()
    out = []
    for r in pair.itertuples():
        if r.quantity not in M09_DESCRIPTORS or r.comparison not in ("robust", *NOT_ROBUST):
            continue
        ka, kb = ("A", r.zone_id, r.quantity), ("B", r.zone_id, r.quantity)
        if ka not in idx.index or kb not in idx.index:
            continue
        if idx.loc[ka, "measurement_status"] not in FIT or \
                idx.loc[kb, "measurement_status"] not in FIT:
            continue
        if (r.zone_id, r.quantity) not in ver.index:
            continue
        v = ver.loc[(r.zone_id, r.quantity)]
        if v.verdict not in ("exceeds", "overlapping"):
            continue
        sign = np.sign(float(idx.loc[ka, "value_D"]) - float(idx.loc[kb, "value_D"]))
        rep = bool(v.verdict == "exceeds" and sign != 0 and int(v.direction) == int(sign))
        out.append(dict(session=session, battle=f"{session}:{battle}", zone_id=r.zone_id,
                        quantity=r.quantity, comparison=r.comparison,
                        cls=int(r.comparison == "robust"), outcome=int(rep),
                        cohort_verdict=v.verdict))
    return pd.DataFrame(out, columns=cols)


def h2_items(records: pd.DataFrame) -> pd.DataFrame:
    """H2 items from qualified lap records of every analysed lap (all sessions)."""
    cols = ["session", "driver", "lap", "zone_id", "quantity", "event_speed_kmh",
            "session_median_kmh", "cls", "outcome"]
    r = records[(records.use == "event_location")
                & records.alignment.isin(["agree", "spread_disclosed"])
                & records.event_speed_kmh.notna()]
    r = r.drop_duplicates(["session", "driver", "lap", "zone_id", "quantity"])
    if not len(r):
        return pd.DataFrame(columns=cols)
    med = r.groupby("session").event_speed_kmh.transform("median")
    return pd.DataFrame(dict(session=r.session, driver=r.driver, lap=r.lap,
                             zone_id=r.zone_id, quantity=r.quantity,
                             event_speed_kmh=r.event_speed_kmh, session_median_kmh=med,
                             cls=(r.event_speed_kmh < med).astype(int),
                             outcome=(r.alignment == "spread_disclosed").astype(int)),
                        columns=cols)


def h3_items(session: str, battle: str, verdicts: pd.DataFrame) -> pd.DataFrame:
    """H3 items from one battle's cohort downstream verdicts (zone, d_m, verdict, direction)."""
    cols = ["session", "battle", "zone_id", "cls", "outcome"]
    out = []
    if verdicts is None or not len(verdicts):
        return pd.DataFrame(columns=cols)
    for zid, g in verdicts.groupby("zone_id"):
        g = g.set_index("d_m")
        if 0.0 not in g.index or 200.0 not in g.index:
            continue
        e, f = g.loc[0.0], g.loc[200.0]
        if e.verdict not in ("exceeds", "overlapping") or \
                f.verdict not in ("exceeds", "overlapping"):
            continue
        sep = e.verdict == "exceeds"
        rep = f.verdict == "exceeds" and (not sep or int(f.direction) == int(e.direction))
        out.append(dict(session=session, battle=f"{session}:{battle}", zone_id=int(zid),
                        cls=int(sep), outcome=int(rep)))
    return pd.DataFrame(out, columns=cols)
