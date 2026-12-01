"""M08A claim-level qualification matrix from the evidence registry.

Reads docs/research/m08a/evidence/registry.json (apex.evidence), authorizes every claim and
writes docs/research/m08a/results/claims/:
  claims.csv              one row per claim: the four qualification dimensions, the derived
                          eligibility, the binding reasons and the communication decision
  dependency_matrix.csv   claims x concerns: the ceiling each concern imposes (blank = the
                          concern does not reach the claim), with the dependency path
  claims.md               the same as a Markdown table for the documentation

Run:  python scripts/m08a_claims.py
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from apex.evidence.authorize import authorize  # noqa: E402
from apex.evidence.communication import callout_decision, callout_record  # noqa: E402
from apex.evidence.registry import load_registry  # noqa: E402

REG = ROOT / "docs" / "research" / "m08a" / "evidence" / "registry.json"
OUT = ROOT / "docs" / "research" / "m08a" / "results" / "claims"


def main():
    r = load_registry(REG, root=ROOT)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, dep, records = [], [], []
    for c in r.claims.values():
        a = authorize(c, r)
        d = callout_decision(c, a, numeric=c.uncertainty is not None)
        records.append(callout_record(d))
        rows.append(dict(
            claim=c.id, chapter=c.chapter, statement=c.statement, claim_class=c.claim_class.value,
            software=c.software.value, measurement=c.measurement.value,
            measurement_use=c.measurement_use, inference=c.verdict.value,
            original_verdict=c.original_verdict, validation=c.validation.value,
            eligibility=a.eligibility.value,
            binding="; ".join(f"{x.rule} {x.source}" for x in a.binding),
            conditions="; ".join(a.conditions),
            downstream_callout=("permitted (structured record in callouts.json)"
                                if d.allowed else f"suppressed ({d.reason})")))
        reached = {x.source.split(":", 1)[1]: x for x in a.reasons if x.rule == "R6"}
        rec = dict(claim=c.id)
        for k in r.concerns:
            x = reached.get(k)
            rec[k] = "" if x is None else f"{x.ceiling.value} via {' > '.join(x.path)}"
        dep.append(rec)
    # the downstream record: the complete structured decision, never the research statement
    (OUT / "callouts.json").write_text(json.dumps(records, indent=1, ensure_ascii=False) + "\n",
                                       encoding="utf-8")
    for name, data in (("claims.csv", rows), ("dependency_matrix.csv", dep)):
        with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0]))
            w.writeheader()
            w.writerows(data)
    lines = ["| Claim | Class | Software | Measurement | Inference | Eligibility | Binding |",
             "|---|---|---|---|---|---|---|"]
    for x in rows:
        lines.append(f"| `{x['claim']}`: {x['statement']} | {x['claim_class'].replace('_', ' ')}"
                     f" | {x['software'].replace('_', ' ')} | {x['measurement'].replace('_', ' ')}"
                     f" | {x['inference']} | **{x['eligibility']}** | {x['binding']} |")
    (OUT / "claims.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    counts = {}
    for x in rows:
        counts[x["eligibility"]] = counts.get(x["eligibility"], 0) + 1
    print(f"{len(rows)} claims: {counts}")


if __name__ == "__main__":
    main()
