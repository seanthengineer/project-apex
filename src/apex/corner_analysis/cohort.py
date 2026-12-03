"""Repeated-lap cohorts of one battle (M09.4; protocol D.3), promoted from scripts/m05_*.py.

Rules kept unchanged from M05 (docs/research/m05/protocol.md, amendment D):
  eligibility   apex.repeatability.eligibility.audit_laps R1-R8 (identity, validity, running,
                push pace 1.03, track status with local-yellow exposure, telemetry, incidents,
                majority compound) and the A/B/C feasibility gate (classify_feasibility)
  unit          the LAP: one value per lap and descriptor; a telemetry sample is never an
                observation
  contrasts     apex.repeatability.stats.contrast_table / verdicts: median difference, pooled
                within-driver SD, complete separation of lap values (brackets compared
                conservatively), leave-one-lap-out stability; 'exceeds' needs the same
                separation under ALL FOUR registration methods (required_methods=4) and, for
                the minimum speed, |delta| >= 2 km/h
  reference     exact relabelling: 2 / C(n_A + n_B, n_A) unrestricted, and the fraction of
                within-segment relabellings that separate. Descriptive only: laps share runs,
                tyre sets and session time, so they are not exchangeable and the reference is
                never a p-value
  strata        signs of the difference within each segment (runs are segment-bound)

M09 additions (protocol C, D.3): in the default `qualified` mode each lap's measurement first
passes the evidence gate, and a lap whose measurement is not fit for use (not assessed or
disqualified) is left out of that contrast and counted; a contrast is then qualified as a
conditional comparison (authorize, M08A registry) with the D.3 rule that only an 'exceeds'
verdict supports a directional statement. The M05 replication mode (qualified=False) applies
the published rules alone, for historical regression.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import comb, prod

import numpy as np
import pandas as pd

from apex.alignment.quality import alignment_eligibility
from apex.corner_analysis.contracts import USE_DEPENDENCIES
from apex.corner_analysis.evidence_gate import default_registry
from apex.corner_analysis.phases import QUANTITIES, QUANTITY
from apex.corners.circuit import marshal_sector_spans
from apex.corners.flags import exposure_table, sector_flag_intervals
from apex.corners.registration import DEFAULT_CONFIG, METHODS, PRIMARY_METHOD, register
from apex.corners.telemetry import sampling_summary
from apex.evidence.authorize import Reason, authorize
from apex.evidence.measurement import USE_REQUIREMENTS
from apex.evidence.model import (
    RANK,
    Check,
    Claim,
    ClaimClass,
    Eligibility,
    MeasurementStatus,
    SoftwareStatus,
    Validation,
    Verdict,
    most_restrictive,
)
from apex.qualifying.laps import incidents_during
from apex.repeatability.eligibility import (
    FeasibilityCriteria,
    audit_laps,
    classify_feasibility,
    cohort_counts,
)
from apex.repeatability.stats import (
    contrast_table,
    relabelings,
    separation_under,
    stratified_signs,
    verdicts,
)

E = Eligibility
STATION_EVENTS = ("lift", "brake_on", "decel_onset", "brake_off", "min_speed", "pickup",
                  "full_throttle")
# the published M05 descriptor set (16 per zone), for the replication mode
M05_DESCRIPTORS = ({e: (f"{e}_m", f"{e}_lo_m", f"{e}_hi_m") for e in STATION_EVENTS}
                   | {k: (k, None, None) for k in
                      ("approach_ref_speed_kmh", "entry_speed_max_kmh", "speed_drop_kmh",
                       "min_speed_kmh", "gear_at_min", "peak_decel_g", "exit_ref_speed_kmh",
                       "exit_accel_ms2", "end_speed_kmh")})
# M09: the quantities with an evidence use (protocol B); derived ones stay exploratory
M09_DESCRIPTORS = {q.name: ((f"{q.name}_m", f"{q.name}_lo_m", f"{q.name}_hi_m")
                            if q.kind == "station" else (q.name, None, None))
                   for q in QUANTITIES if q.use}
MIN_ABS = {"min_speed_kmh": 2.0}            # M05 protocol: 1 km/h quantisation
FIT = (MeasurementStatus.QUALIFIED.value, MeasurementStatus.QUALIFIED_WITH_FLAGS.value)
MAX_RELABELINGS = 250_000


# ------------------------------------------------------------------ lap facts, eligibility
def lap_facts(disc, store, rc: pd.DataFrame, circuit, drivers) -> pd.DataFrame:
    """One row per lap of `drivers` with every fact audit_laps needs (M05 lap_facts, from the
    prepared M07 session: discovery audit, race control, lap store, battle circuit).
    Local-yellow exposure is judged by registering the CLEANED lap (method D) against the
    marshal-sector spans; M05 registered the raw lap (the permanent rule since 26 Nov)."""
    a = disc.audit
    laps = a[a["driver"].isin(list(drivers))]
    intervals = sector_flag_intervals(rc) if len(rc) else pd.DataFrame(columns=["on_s", "off_s"])
    ms = getattr(circuit, "marshal_sectors", None)
    spans = (marshal_sector_spans(ms, circuit.length, widen=True)
             if ms is not None and len(ms) else None)
    rows = []
    for lp in laps.itertuples(index=False):
        key = (lp.driver, int(lp.lap_number))
        rec = dict(driver=lp.driver, lap_number=int(lp.lap_number), segment=lp.segment,
                   lap_time_ms=lp.lap_time_ms, sector1_ms=lp.sector1_ms,
                   sector2_ms=lp.sector2_ms, sector3_ms=lp.sector3_ms,
                   deleted=bool(lp.provider_deleted) or bool(lp.rc_deleted),
                   is_accurate=bool(lp.is_accurate), pit_in=bool(lp.pit_in),
                   pit_out=bool(lp.pit_out), track_status=str(lp.track_status),
                   compound=lp.compound, tyre_life=lp.tyre_life, fresh_tyre=lp.fresh_tyre,
                   incident=len(incidents_during(disc.incidents, lp.driver, lp.start_utc,
                                                 lp.end_utc)) > 0)
        tel = store.raw.get(key)
        if tel is None:
            rec.update(timing_issues="no telemetry", max_car_gap_s=np.nan, flag_exposed=None,
                       lap_start_s=np.nan)
            rows.append(rec)
            continue
        flags = dict(is_accurate=True, deleted=False, pit_in=False, pit_out=False,
                     track_status="1")              # R2, R3 and R5 are judged separately
        _, why = alignment_eligibility(flags, tel.raw)
        anc = tel.raw.anchors
        exposed = None
        if "2" in str(lp.track_status) and not why:
            near = intervals[(intervals.off_s >= anc.t_start - 5)
                             & (intervals.on_s <= anc.t_end + 5)] if len(intervals) else \
                intervals
            if len(near) == 0:
                exposed = False
            elif spans is not None and key in store.laps:
                track = register(store.laps[key], circuit.ref, circuit.lines, "D",
                                 DEFAULT_CONFIG)
                ex = exposure_table(track, spans, near, circuit.length,
                                    driver=f"{lp.driver} lap {int(lp.lap_number)}")
                exposed = (bool(ex["exposed"].fillna(False).astype(bool).any())
                           if "exposed" in ex else False)
        rec.update(timing_issues="; ".join(why),
                   max_car_gap_s=sampling_summary(tel)["car_max_gap_s"], flag_exposed=exposed,
                   lap_start_s=anc.t_start)
        rows.append(rec)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ descriptors, contrasts
def descriptor_long(tables: dict, lap_info: pd.DataFrame) -> pd.DataFrame:
    """Concatenate per-lap phase tables (phases.lap_table) with segment and lap start."""
    info = lap_info.set_index(["driver", "lap_number"])
    out = []
    for key, t in tables.items():
        d = t.copy()
        d["driver"], d["lap_number"] = key[0], int(key[1])
        d["segment"] = info.loc[key, "segment"]
        d["lap_start_s"] = info.loc[key, "lap_start_s"] if "lap_start_s" in info else np.nan
        out.append(d)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def mask_unfit(desc: pd.DataFrame, lap_records: pd.DataFrame, descriptors: dict):
    """Blank (all methods) every lap value whose measurement is not fit for use (gate status
    not qualified); returns (masked table, exclusion table)."""
    d = desc.copy()
    rec = lap_records.set_index(["driver", "lap", "zone_id", "quantity"])["measurement_status"]
    excl = []
    for name, cols in descriptors.items():
        cols = [c for c in cols if c]
        if cols[0] not in d:                        # descriptor not in this table
            continue
        for (drv, lap, zid), _ in d.groupby(["driver", "lap_number", "zone_id"]):
            st = rec.get((drv, int(lap), int(zid), name))
            if st in FIT:
                continue
            sel = (d.driver == drv) & (d.lap_number == lap) & (d.zone_id == zid)
            if d.loc[sel, cols[0]].notna().any():
                excl.append(dict(driver=drv, lap_number=int(lap), zone_id=int(zid),
                                 descriptor=name, status=st or "no measurement"))
            d.loc[sel, cols] = np.nan
    return d, pd.DataFrame(excl, columns=["driver", "lap_number", "zone_id", "descriptor",
                                          "status"])


def relabel_fraction(lo, hi, is_a, strata=None) -> float:
    """Fraction of label assignments (within strata) that give complete separation in either
    direction (exact enumeration; NaN if the enumeration would exceed MAX_RELABELINGS)."""
    is_a = np.asarray(is_a, bool)
    st = np.zeros(len(is_a), int) if strata is None else np.asarray(strata)
    n = prod(comb(int((st == s).sum()), int(is_a[st == s].sum())) for s in pd.unique(st))
    if n > MAX_RELABELINGS:
        return float("nan")
    masks = relabelings(is_a, st)
    return float(np.mean(separation_under(masks, lo, hi) != 0))


def _strata(ver: pd.DataFrame, desc: pd.DataFrame, descriptors: dict, drivers) -> pd.DataFrame:
    prim = desc[desc.method == PRIMARY_METHOD]
    out = []
    for v in ver.itertuples():
        col, lo, hi = descriptors[v.descriptor]
        z = prim[prim.zone_id == v.zone_id]
        s = stratified_signs(z, col, drivers=drivers)
        delta = getattr(v, "delta", np.nan)
        same = sum(np.sign(x) == np.sign(delta) for x in s.values()) \
            if np.isfinite(delta) else 0
        rec = dict(segments_tested=len(s), segments_same_sign=int(same),
                   segment_deltas=" ".join(f"{k}:{x:+.1f}" for k, x in s.items()))
        if v.verdict == "exceeds":
            # M05 review definition: every cohort lap is relabelled; a lap without a value
            # is ignored inside each relabelling (separation_under), never dropped from it
            zz = z[z.driver.isin(drivers)]
            lo_v = zz[lo] if lo else zz[col]
            hi_v = zz[hi] if hi else zz[col]
            is_a = (zz.driver == drivers[0]).to_numpy()
            rec["relabel_all"] = relabel_fraction(lo_v, hi_v, is_a)
            rec["relabel_within_segments"] = relabel_fraction(lo_v, hi_v, is_a,
                                                              zz.segment.astype(str))
        out.append(rec)
    ver = pd.concat([ver.reset_index(drop=True), pd.DataFrame(out)], axis=1)
    ver["segment_status"] = np.where(
        ver.verdict != "exceeds", "",
        np.where(ver.segments_same_sign == ver.segments_tested, "all segments agree",
                 np.where(ver.segments_same_sign == 0, "segment-confounded",
                          "segments disagree")))
    return ver


def _qualify_contrast(v, use: str, session: str, flagged: bool) -> tuple[str, str, str]:
    """(eligibility, binding, material) of a cohort contrast: a conditional comparison of
    laps whose measurements all passed the gate (authorize, M08A registry) plus rule D.3."""
    req = USE_REQUIREMENTS[use]
    checks = tuple(Check(n, "pass", "every included lap", "apex.corner_analysis.phases")
                   for n in req) + ((Check("flag:limitation on at least one included lap",
                                           "pass", "", "phases"),) if flagged else ())
    status = (MeasurementStatus.QUALIFIED_WITH_FLAGS if flagged else
              MeasurementStatus.QUALIFIED)
    claim = Claim(id=f"m09-cohort:{session}:{v.zone_id}:{v.descriptor}", chapter="M09",
                  statement="cohort contrast", claim_class=ClaimClass.CONDITIONAL_COMPARISON,
                  depends_on=USE_DEPENDENCIES[use], sources=("src/apex/corner_analysis/"
                                                             "cohort.py",),
                  analysis_version="M09.4", software=SoftwareStatus.TESTED, measurement=status,
                  verdict=Verdict.DESCRIPTIVE, validation=Validation.DEVELOPMENT,
                  sessions=(session,) if session else (), measurement_use=use, checks=checks)
    reasons = list(authorize(claim, default_registry()).reasons)
    d3 = {"overlapping": (E.PROHIBITED, "laps do not separate under every method; no "
                                        "directional statement (D.3)"),
          "unsupported": (E.EXPLORATORY, "a registration method lacks a valid contrast"),
          "too few laps": (E.EXPLORATORY, "fewer than 2 fit laps for a driver")}
    if v.verdict in d3:
        lvl, why = d3[v.verdict]
        reasons.append(Reason("D3", f"cohort:{v.verdict}", lvl, why))
    final = most_restrictive(*(r.ceiling for r in reasons))
    binding = "; ".join(f"{r.rule} {r.source}" for r in reasons if r.ceiling == final)
    mat = []
    for i, r in enumerate(reasons):
        rest = most_restrictive(*(x.ceiling for j, x in enumerate(reasons) if j != i))
        if RANK[rest] < RANK[final]:
            mat.append(f"{r.rule} {r.source}: {r.detail}")
    return final.value, binding, "; ".join(mat)


def cohort_contrasts(desc: pd.DataFrame, drivers, *, descriptors: dict, lap_records=None,
                     session: str = "", min_abs: dict = MIN_ABS):
    """(contrasts per method, verdicts, exclusions). lap_records (qualified mode): the gate
    rows of every cohort lap (phases.qualify_lap records)."""
    excl = pd.DataFrame()
    if lap_records is not None:
        desc, excl = mask_unfit(desc, lap_records, descriptors)
    ct = contrast_table(desc, descriptors, drivers=drivers)
    ver = verdicts(ct, station_descriptors=tuple(descriptors), min_abs=min_abs,
                   required_methods=len(METHODS))
    ver = _strata(ver, desc, descriptors, drivers)
    if lap_records is not None:
        recs = lap_records.set_index(["zone_id", "quantity"]).sort_index()
        el, bind, mat, n_ex = [], [], [], []
        for v in ver.itertuples():
            q = QUANTITY[v.descriptor]
            r = recs.loc[[(v.zone_id, v.descriptor)]] if (v.zone_id, v.descriptor) in \
                recs.index else recs.iloc[0:0]
            fit = r[r.measurement_status.isin(FIT)]
            flagged = bool((fit.measurement_status == FIT[1]).any())
            e_, b_, m_ = _qualify_contrast(v, q.use, session, flagged)
            el.append(e_)
            bind.append(b_)
            mat.append(m_)
            n_ex.append(int(((excl.zone_id == v.zone_id) & (excl.descriptor == v.descriptor))
                            .sum()) if len(excl) else 0)
        ver["laps_excluded"], ver["eligibility"] = n_ex, el
        ver["binding"], ver["material"] = bind, mat
    return ct, ver, excl


def variability(ct: pd.DataFrame) -> pd.DataFrame:
    """Within-driver variation under the primary method (per zone and descriptor)."""
    keep = ["zone_id", "dkey", "d_m", "descriptor", "n_a", "median_a", "range_a", "iqr_a",
            "n_b", "median_b",
            "range_b", "iqr_b", "s_w", "delta", "ratio", "status"]
    p = ct[ct.method == PRIMARY_METHOD]
    return p[[c for c in keep if c in p]].reset_index(drop=True)


# ------------------------------------------------------------------ result
@dataclass
class CohortResult:
    battle: str
    drivers: tuple
    status: str                         # complete (gate A), limited (gate B), unsupported
    reasons: list = field(default_factory=list)
    feasibility: dict = field(default_factory=dict)
    audit: pd.DataFrame = field(default_factory=pd.DataFrame)
    keys: list = field(default_factory=list)
    descriptors: pd.DataFrame = field(default_factory=pd.DataFrame)
    lap_records: pd.DataFrame = field(default_factory=pd.DataFrame)
    contrasts: pd.DataFrame = field(default_factory=pd.DataFrame)
    verdicts: pd.DataFrame = field(default_factory=pd.DataFrame)
    exclusions: pd.DataFrame = field(default_factory=pd.DataFrame)
    variability: pd.DataFrame = field(default_factory=pd.DataFrame)

    def summary(self) -> dict:
        v = self.verdicts
        counts = v.verdict.value_counts().to_dict() if len(v) else {}
        out = dict(battle=self.battle, drivers=list(self.drivers), status=self.status,
                   feasibility=self.feasibility.get("outcome"),
                   eligible_laps=self.feasibility.get("n", {}),
                   analysed_laps={d: int(sum(k[0] == d for k in self.keys))
                                  for d in self.drivers},
                   verdicts=counts, reasons=list(self.reasons))
        if len(v) and "eligibility" in v:
            out["eligibility"] = v.eligibility.value_counts().to_dict()
        return out


def feasibility(audit: pd.DataFrame, drivers, crit: FeasibilityCriteria = FeasibilityCriteria()
                ) -> tuple[str, dict, list]:
    """(status, gate, reasons): A -> complete, B -> limited (pilot), C -> unsupported."""
    gate = classify_feasibility(audit, drivers, crit)
    status = {"A": "complete", "B": "limited", "C": "unsupported"}[gate["outcome"]]
    reasons = [] if status == "complete" else [f"feasibility {gate['outcome']}: "
                                               f"{gate['reason']}"]
    gate = {k: v for k, v in gate.items() if k not in ("counts", "criteria")} | dict(
        counts=cohort_counts(audit, drivers).to_dict(), criteria=vars(crit))
    return status, gate, reasons


__all__ = ["CohortResult", "M05_DESCRIPTORS", "M09_DESCRIPTORS", "audit_laps",
           "cohort_contrasts", "descriptor_long", "feasibility", "lap_facts", "mask_unfit",
           "relabel_fraction", "variability"]
