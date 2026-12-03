# M09.5 panel results

Development evidence only, under the frozen protocol v1.0 and amendment M09-A1. Nothing here is independently validated. Corner-time differences and causal explanations are not findings, and the minimum-speed region is not a verified geometric apex.

## Contents

| File | What it holds |
|---|---|
| `sessions/<session>/summary.json` | Per-session status: battles, deciding laps, cohort status, limitations |
| `sessions/<session>/<battle>/*.csv` | Per-lap phases, deciding-lap A-minus-B comparisons, cohort verdicts, downstream profiles |
| `hypotheses.json` | H1 to H3 verdicts (cluster bootstrap, 10,000 resamples, seed 20261203) |
| `h1_items.csv`, `h2_items.csv`, `h3_items.csv` | The items each hypothesis was evaluated on |
| `evidence_summary.csv` | Evidence eligibility counts per session, source and use (protocol F.9) |
| `claims.json` | 638 traceable claims, each with source file, version, measurement status and eligibility (`scripts/m09_claims.py`) |

Regenerate with `scripts/m09_panel.py --stage analyse`, `--stage hypotheses`, then `scripts/m09_claims.py` and `scripts/m09_figures.py` (needs the cached panel sessions).

## Panel

Six qualifying sessions, acquired in the frozen order (see [`../dataset-ledger.md`](../dataset-ledger.md)): 2020 Tuscan (Mugello), 2024 Bahrain, 2026 Spanish (Madrid), 2024 Singapore, 2021 Saudi Arabian, 2021 Mexico City (the pre-specified fallback after M07 rejected the 2019 Mexican session).

- **Battles:** 18 analysed, all `limited` (no FIA classification document registered for these sessions).
- **Cohorts:** 1 complete (Madrid A), 11 limited, 6 unsupported (a driver with fewer than 3 eligible laps).
- **Target-lap integrity:** every analysed lap passes the per-lap check (Figure F).

## Hypotheses (association only, development panel)

| | Verdict | Difference in proportions [95 % interval] | Items (class 1 vs 0) | Clusters |
|---|---|---|---|---|
| H1 robust deciding-lap differences repeat more often | PASS | +0.208 [+0.132, +0.275] | 338 vs 708 | 11 battles |
| H2 method disagreement beyond brackets is more frequent at low speed | PASS | +0.344 [+0.231, +0.430] | 2,604 vs 2,616 | 6 sessions |
| H3 separated exit speed followed by separated +200 m speed | NOT EVALUABLE | n/a | 3 vs 47 (needs 20 each) | 6 sessions |

**Caveats that bound the interpretation.**
- **H1.** Mostly gear (approach gear, gear at the minimum) and station speeds; no event location that was robust on the deciding laps repeats. The not-robust class is dominated by differences within resolution, so H1 partly restates that larger differences are more repeatable.
- **H2.** Sampling brackets widen with speed (bracket width is about speed times sample interval), so the verdict is partly structural: at high speed a wider bracket absorbs the same disagreement in metres.
- **R0.** The M06/M08 R0 question remains unresolved. It does not enter these within-session comparisons directly, but no result here is validation evidence.

## Protocol F criteria

| Criterion | Status |
|---|---|
| F.1 to F.7 (code, tests, determinism, gate use) | met; checked by the test suite and CI |
| F.8 panel coverage | met, with P2 counted as new as a configuration of a previously analysed venue (disclosed in the ledger) |
| F.9 evidence counts | met (`evidence_summary.csv`) |
| F.10 hypotheses | H1 PASS, H2 PASS, H3 NOT EVALUABLE |
| F.11 claims at or below the gate | met (`claims.json`: 634 conditional, 4 exploratory, none supported or above) |
| F.12 independent review | not evaluable yet (M09.6) |
