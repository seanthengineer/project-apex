"""M09 corner-phase analysis of one prepared session (M09.3 + M09.4 orchestration).

    from apex.corner_analysis.pipeline import run_corner_analysis
    res = run_corner_analysis(2026, "Azerbaijan Grand Prix")       # cache only

Per battle (M03 definition, M07 deciding laps and circuit):
  laps             every corner-phase measurement of both deciding laps, qualified (gate)
  pair             deciding-lap A - B per quantity with the all-method direction rule (D.2)
  downstream_laps  qualified speeds at the following-straight stations of both laps
  downstream_pair  deciding-lap A - B per downstream station (D.2)
  cohort           the two drivers' eligible laps of the session (M05 rules, D.3)
  downstream_cohort  cohort contrasts, all-method verdicts and profile class per straight

Shared work (PreparedSession): the M07 run, the lap store, target-lap integrity of the
session's eligible laps, each lap's registration on the battle circuit, and each lap's phase
and downstream tables are computed once and reused by every component.
No corner-level time difference is produced; zone times stay in the M07 tables (unresolved).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from apex.corner_analysis.cohort import (
    M09_DESCRIPTORS,
    CohortResult,
    audit_laps,
    cohort_contrasts,
    descriptor_long,
    feasibility,
    lap_facts,
    variability,
)
from apex.corner_analysis.downstream import (
    cohort_profiles,
    coverage,
    lap_speeds,
    long_table,
    mask_unfit_speeds,
    pair_speeds,
    qualify_lap_speeds,
)
from apex.corner_analysis.phases import lap_table, pair_comparisons, qualify_lap
from apex.corner_analysis.session import DEFAULT_OUTPUT, PreparedSession, prepare_session


@dataclass
class BattleCornerAnalysis:
    battle: str
    title: str
    status: str                         # the M07 battle status (complete, limited, rejected)
    reasons: list = field(default_factory=list)
    keys: dict = field(default_factory=dict)            # role -> (driver, lap)
    laps: pd.DataFrame = field(default_factory=pd.DataFrame)
    pair: pd.DataFrame = field(default_factory=pd.DataFrame)
    downstream_laps: pd.DataFrame = field(default_factory=pd.DataFrame)
    downstream_pair: pd.DataFrame = field(default_factory=pd.DataFrame)
    cohort: CohortResult | None = None
    downstream_cohort: dict = field(default_factory=dict)


@dataclass
class CornerAnalysisResult:
    prepared: PreparedSession
    battles: dict = field(default_factory=dict)


# ------------------------------------------------------------------ shared per-lap work
def lap_phases(ps: PreparedSession, battle: str, key):
    ck = ("phases", battle, key)
    if ck not in ps.cache:
        ba = ps.analysis(battle)
        tel = ps.store.laps[key]
        t = lap_table(tel, ps.stations(battle, key), ba.zones)
        ps.cache[ck] = qualify_lap(t, ba.zones, key, ps.session_id,
                                   target=ps.target_for(key), ref_check=ba.reference_check,
                                   calibration=ba.calibration)
    return ps.cache[ck]


def lap_downstream(ps: PreparedSession, battle: str, key):
    ck = ("downstream", battle, key)
    if ck not in ps.cache:
        ba = ps.analysis(battle)
        sp = lap_speeds(ps.store.laps[key], ps.stations(battle, key), ba.zones)
        recs, ms = (qualify_lap_speeds(sp, key, ps.session_id, ref_check=ba.reference_check,
                                       target=ps.target_for(key))
                    if len(sp) else (pd.DataFrame(), {}))
        ps.cache[ck] = (sp, recs, ms)
    return ps.cache[ck]


def _deciding_keys(ba) -> dict:
    return {r: (str(t.meta.get("driver")), int(t.meta.get("lap_number")))
            for r, t in ba.pair.tel.items()}


# ------------------------------------------------------------------ cohort
def run_cohort(ps: PreparedSession, battle: str):
    """(CohortResult, downstream cohort dict) for the battle's two drivers."""
    ba = ps.analysis(battle)
    dk = _deciding_keys(ba)
    drivers = (dk["A"][0], dk["B"][0])
    facts = lap_facts(ps.discovery, ps.store, ps.context.get("rc", pd.DataFrame()),
                      ba.circuit, drivers)
    audit = audit_laps(facts)
    status, gate, reasons = feasibility(audit, drivers)
    res = CohortResult(battle, drivers, status, reasons, gate, audit)
    if status == "unsupported":
        res.reasons.append("no cohort contrasts: the M05 feasibility gate is not met")
        return res, {}
    elig = audit[audit.eligible]
    keys = [(r.driver, int(r.lap_number)) for r in elig.itertuples()]
    unusable = [k for k in keys if k not in ps.store.laps]
    if unusable:
        res.reasons.append("eligible but unusable after cleaning: "
                           + ", ".join(f"{d} lap {n}" for d, n in unusable))
    keys = [k for k in keys if k in ps.store.laps]
    res.keys = keys
    phases = {k: lap_phases(ps, battle, k) for k in keys}
    info = elig[["driver", "lap_number", "segment", "lap_start_s"]]
    res.descriptors = descriptor_long({k: p.table for k, p in phases.items()}, info)
    res.lap_records = pd.concat([p.records for p in phases.values()], ignore_index=True)
    res.contrasts, res.verdicts, res.exclusions = cohort_contrasts(
        res.descriptors, drivers, descriptors=M09_DESCRIPTORS, lap_records=res.lap_records,
        session=ps.session_id)
    res.variability = variability(res.contrasts)

    ds = {k: lap_downstream(ps, battle, k) for k in keys}
    long = long_table({k: v[0] for k, v in ds.items() if len(v[0])}, info)
    recs = [v[1] for v in ds.values() if len(v[1])]
    out = dict(long=long, lap_records=pd.concat(recs, ignore_index=True) if recs
               else pd.DataFrame(), coverage=coverage(long))
    if len(long) and len(out["lap_records"]):
        masked, excl = mask_unfit_speeds(long, out["lap_records"])
        ct, ver, prof = cohort_profiles(masked, drivers, ba.zones)
        out.update(contrasts=ct, verdicts=ver, profiles=prof, exclusions=excl,
                   variability=variability(ct) if len(ct) else ct)
    return res, out


# ------------------------------------------------------------------ battle and session
def analyse_battle(ps: PreparedSession, battle: str, *, cohort: bool = True
                   ) -> BattleCornerAnalysis:
    br = ps.battle(battle)
    reasons = [f"{r.severity}: {r.code}: {r.message}" for r in br.reasons]
    out = BattleCornerAnalysis(battle, br.title, br.status, reasons)
    ba = br.analysis
    if ba is None:
        out.reasons.append("no deciding-lap analysis from M07: nothing measured")
        return out
    dk = _deciding_keys(ba)
    out.keys = dk
    pa, pb = lap_phases(ps, battle, dk["A"]), lap_phases(ps, battle, dk["B"])
    out.laps = pd.concat([pa.records.assign(role="A"), pb.records.assign(role="B")],
                         ignore_index=True)
    out.pair = pair_comparisons(pa, pb, ba.zones, target_a=ps.target_for(dk["A"]),
                                target_b=ps.target_for(dk["B"]))
    da, db = lap_downstream(ps, battle, dk["A"]), lap_downstream(ps, battle, dk["B"])
    if len(da[1]) and len(db[1]):
        out.downstream_laps = pd.concat([da[1].assign(role="A"), db[1].assign(role="B")],
                                        ignore_index=True)
        out.downstream_pair = pair_speeds(da[2], db[2], dk["A"], dk["B"],
                                          target_a=ps.target_for(dk["A"]), target_b=ps.target_for(dk["B"]),
                                          recs_a=da[1], recs_b=db[1])
    if cohort:
        out.cohort, out.downstream_cohort = run_cohort(ps, battle)
    return out


def run_corner_analysis(year: int, event, battles=("A", "B", "C"), *,
                        prepared: PreparedSession | None = None, cohort: bool = True,
                        log=print) -> CornerAnalysisResult:
    """Prepare the session once (unless given) and analyse each requested battle."""
    ps = prepared or prepare_session(year, event, log=log)
    res = CornerAnalysisResult(ps)
    for b in battles:
        try:
            ps.battle(b)
        except KeyError:
            continue
        res.battles[b] = analyse_battle(ps, b, cohort=cohort)
        log(f"M09 | {ps.session_id} {b}: {res.battles[b].status}")
    return res


def write_outputs(res: CornerAnalysisResult, out_dir: Path | None = None) -> Path:
    """CSV tables per battle and a summary JSON (scratch area, git-ignored by default)."""
    ps = res.prepared
    out = Path(out_dir) if out_dir else DEFAULT_OUTPUT / str(ps.year) / ps.session_id
    out.mkdir(parents=True, exist_ok=True)
    summary = dict(session=ps.session_id, battles={})
    for b, r in res.battles.items():
        d = out / b
        d.mkdir(exist_ok=True)
        tables = dict(phase_laps=r.laps, phase_pair=r.pair, downstream_laps=r.downstream_laps,
                      downstream_pair=r.downstream_pair)
        if r.cohort is not None:
            c = r.cohort
            tables |= dict(cohort_audit=c.audit, cohort_lap_records=c.lap_records,
                           cohort_contrasts=c.contrasts, cohort_verdicts=c.verdicts,
                           cohort_exclusions=c.exclusions, cohort_variability=c.variability)
            for k, v in r.downstream_cohort.items():
                tables[f"downstream_cohort_{k}"] = v
        for name, t in tables.items():
            if isinstance(t, pd.DataFrame) and len(t):
                t.to_csv(d / f"{name}.csv", index=False)
        summary["battles"][b] = dict(
            title=r.title, status=r.status, keys={k: list(v) for k, v in r.keys.items()},
            eligibility=(r.laps.eligibility.value_counts().to_dict() if len(r.laps) else {}),
            pair=(r.pair.comparison.value_counts().to_dict() if len(r.pair) else {}),
            cohort=r.cohort.summary() if r.cohort is not None else None)
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=str))
    return out
