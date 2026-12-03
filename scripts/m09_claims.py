"""M09.5 traceable claims from the tracked panel results (docs/research/m09/results).

    python scripts/m09_claims.py      # after m09_panel.py --stage hypotheses

Three kinds, each with its source file, analysis version, measurement qualification,
inferential status and application eligibility (never raised above what the evidence gate
or apex.evidence.authorize derived):
  deciding   deciding-lap A-minus-B comparisons classified robust (protocol D.2): eligibility
             as recorded by the gate in phase_pair.csv
  cohort     cohort contrasts that separate under all four methods (D.3): eligibility as
             recorded in cohort_verdicts.csv
  hypothesis H1 to H3 verdicts (protocol A + M09-A1): authorize() on an association claim
Statements are descriptive (no time advantage, no cause). Output: results/claims.json.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "research" / "m09" / "results"
VERSION = "M09 protocol v1.0 + M09-A1 to M09-A4; apex.corner_analysis (M09.6)"
STATUS_TEXT = {"qualified": "qualified", "qualified_with_flags": "qualified with flags",
               "not_assessed": "not assessed", "disqualified": "disqualified"}


def rel(p: Path) -> str:
    return p.relative_to(ROOT).as_posix()


def _s(x) -> str:
    return x if isinstance(x, str) else ""


def deciding_claims(sid: str, b: str, f: Path) -> list[dict]:
    p = pd.read_csv(f)
    out = []
    for r in p[p.comparison == "robust"].itertuples():
        who = r.driver_a if r.direction > 0 else r.driver_b
        status = STATUS_TEXT.get(r.measurement_status, r.measurement_status)
        limits = "" if r.measurement_status == "qualified" else (
            f" Measurement {status}" + (f" ({_s(r.material)})" if _s(r.material) else "")
            + f"; eligibility {r.eligibility}.")
        out.append(dict(
            id=f"M09-{sid}-{b}-pair-Z{r.zone_id}-{r.quantity}", kind="deciding",
            statement=(f"{sid.replace('_', ' ')} battle {b}, deciding laps ({r.driver_a} lap "
                       f"{r.lap_a}, {r.driver_b} lap {r.lap_b}), Z{r.zone_id} {r.label}: "
                       f"{who} higher under all four registration methods; "
                       f"A-B {r.delta:+.1f} {r.unit} (range {r.delta_low:+.1f} to "
                       f"{r.delta_high:+.1f}). One lap pair, not repeatable behaviour."
                       f"{limits}"),
            claim_class="conditional_comparison", sessions=[sid], sources=[rel(f)],
            source_row=dict(file=rel(f), zone_id=int(r.zone_id), quantity=r.quantity),
            analysis_version=VERSION, measurement=r.measurement_status,
            verdict="DESCRIPTIVE", validation="development", eligibility=r.eligibility,
            restrictions=_s(r.material)))
    return out


def cohort_claims(sid: str, b: str, f: Path, summary: dict) -> list[dict]:
    from apex.corner_analysis.phases import QUANTITY
    v = pd.read_csv(f)
    drv = summary["battles"][b]["cohort"]["drivers"]
    out = []
    for r in v[v.verdict == "exceeds"].itertuples():
        q = QUANTITY[r.descriptor]
        who = drv[0] if r.direction > 0 else drv[1]
        flagged = "R3 measurement" in _s(r.binding)
        meas = ("qualified with flags (gate-fit laps only)" if flagged
                else "qualified (gate-fit laps only)")
        out.append(dict(
            id=f"M09-{sid}-{b}-cohort-Z{r.zone_id}-{r.descriptor}", kind="cohort",
            statement=(f"{sid.replace('_', ' ')} battle {b} cohort ({drv[0]} {int(r.n_a)} "
                       f"laps, {drv[1]} {int(r.n_b)} laps), Z{r.zone_id} {q.label}: every "
                       f"{who} lap lies beyond every lap of the other driver under all four "
                       f"registration methods; median difference {r.delta:+.1f} {q.unit} "
                       f"({drv[0]} minus {drv[1]}). One session; laps share runs and tyres."
                       + (" At least one included measurement carries a recorded limitation."
                          if flagged else "")),
            claim_class="conditional_comparison", sessions=[sid],
            sources=[rel(f), rel(f.parent.parent / "summary.json")],
            source_row=dict(file=rel(f), zone_id=int(r.zone_id), descriptor=r.descriptor),
            analysis_version=VERSION, measurement=meas,
            verdict="DESCRIPTIVE", validation="development", eligibility=r.eligibility,
            relabel_within_segments=getattr(r, "relabel_within_segments", None),
            laps_excluded=int(getattr(r, "laps_excluded", 0) or 0),
            restrictions=r.material if isinstance(r.material, str) else ""))
    return out


def hypothesis_claims(hyp: dict, f: Path) -> list[dict]:
    from apex.corner_analysis.evidence_gate import default_registry
    from apex.evidence.authorize import authorize
    from apex.evidence.model import (
        Claim,
        ClaimClass,
        MeasurementStatus,
        SoftwareStatus,
        Validation,
        Verdict,
    )
    deps = {"H1": ("tx.station_reads", "tx.event_locations"), "H2": ("tx.event_locations",),
            "H3": ("tx.station_reads",)}
    # the predictions as tested (protocol A; class 0 of H1 per amendment M09-A1, A1.4)
    text = {"H1": "deciding-lap differences classified robust under all four registration "
                  "methods are repeated in the drivers' other eligible laps more often than "
                  "differences classified alignment-sensitive or within resolution",
            "H2": "event locations whose registration methods disagree beyond their sampling "
                  "brackets are more frequent at below-median local speed than at or above it",
            "H3": "a separated cohort exit speed is followed by a +200 m speed that separates "
                  "in the same direction more often than a non-separated exit speed is "
                  "followed by a separated +200 m speed"}
    lead = {"PASS": "the panel shows the predicted association: ",
            "FAIL": "the panel shows the opposite association to the prediction that ",
            "INCONCLUSIVE": "the panel neither supports nor contradicts the prediction that ",
            "NOT EVALUABLE": "the prediction could not be evaluated (too few items): "}
    out = []
    for k, v in sorted(hyp["results"].items()):
        verdict = Verdict(v["verdict"])
        c = Claim(id=f"M09-{k}", chapter="M09", statement=text[k],
                  claim_class=ClaimClass.DERIVED_DESCRIPTOR, depends_on=deps[k],
                  sources=(rel(f),), analysis_version=VERSION,
                  software=SoftwareStatus.TESTED, measurement=MeasurementStatus.QUALIFIED,
                  verdict=verdict, validation=Validation.DEVELOPMENT,
                  sessions=tuple(hyp["sessions"]))
        a = authorize(c, default_registry())
        est = ("n/a" if v["estimate"] is None else
               f"{v['estimate']:+.3f} [{v['low']:+.3f}, {v['high']:+.3f}]"
               if v["low"] is not None else f"{v['estimate']:+.3f}")
        out.append(dict(
            id=c.id, kind="hypothesis",
            statement=(f"{k} (association, development panel of {len(hyp['sessions'])} "
                       f"sessions): {lead[v['verdict']]}{text[k]}. Verdict {v['verdict']}; "
                       f"difference in "
                       f"proportions {est}; {v['n_class1']} vs {v['n_class0']} items, "
                       f"{v['n_clusters']} clusters. {v['reason']}."),
            claim_class=c.claim_class.value, sessions=list(hyp["sessions"]),
            sources=[rel(f)], analysis_version=VERSION, measurement="qualified",
            verdict=v["verdict"], validation="development",
            eligibility=a.eligibility.value,
            restrictions="; ".join(f"{r.rule} {r.source}" for r in a.binding)))
    return out


def main() -> int:
    sys.path.insert(0, str(ROOT / "src"))
    claims = []
    for sdir in sorted((RES / "sessions").glob("*")):
        sid = sdir.name
        summary = json.loads((sdir / "summary.json").read_text())
        for bdir in sorted(p for p in sdir.iterdir() if p.is_dir()):
            if (bdir / "phase_pair.csv").exists():
                claims += deciding_claims(sid, bdir.name, bdir / "phase_pair.csv")
            if (bdir / "cohort_verdicts.csv").exists():
                claims += cohort_claims(sid, bdir.name, bdir / "cohort_verdicts.csv", summary)
    hp = RES / "hypotheses.json"
    if hp.exists():
        claims += hypothesis_claims(json.loads(hp.read_text()), hp)
    (RES / "claims.json").write_text(json.dumps(dict(version=VERSION, claims=claims),
                                                indent=1, default=str))
    by = pd.Series([c["eligibility"] for c in claims]).value_counts().to_dict()
    print(len(claims), "claims;", by)
    return 0


if __name__ == "__main__":
    sys.exit(main())
