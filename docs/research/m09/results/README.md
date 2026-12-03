# M09 panel results

Development evidence only, under the frozen protocol v1.0 and amendments M09-A1 to M09-A4. Nothing here is independently validated. Corner-time differences and causal explanations are not findings, and the minimum-speed region is not a verified geometric apex.

Chapter report: [`../report.md`](../report.md). Figure gallery: [`../README.md`](../README.md).

## Contents

| File | What it holds |
|---|---|
| `sessions/<session>/summary.json` | Per-session status from the frozen runner: battles, deciding laps, cohort status, limitations |
| `sessions/<session>/manifest.json` | G.2 session manifest (M09.6): FastF1 version, cache provenance, deciding laps with official times, reference length and calibration laps per battle, registration methods, the head commits when the tables and the manifest were written, the SHA-256 of the protocol and implementation files with the freeze record they match, freeze-record hashes |
| `sessions/<session>/<battle>/*.csv` | Per-lap phases, deciding-lap A-minus-B comparisons, cohort verdicts, downstream profiles (every row carries the G.1 provenance fields) |
| `hypotheses.json` | H1 to H3 verdicts (cluster bootstrap, 10,000 resamples, seed 20261203) |
| `h1_items.csv`, `h2_items.csv`, `h3_items.csv` | The items each hypothesis was evaluated on |
| `h1_strata.csv`, `h2_strata.csv` | Descriptive stratifications of H1 (quantity, use, size and alignment class) and H2 (bracket width, event type and speed class); not tests |
| `evidence_counts.csv` | F.9 counts over every measurement, deciding-lap comparison and cohort contrast table, downstream included; withheld rows counted; cohort contrasts also counted as judged, separating and not judged; each row counted once |
| `evidence_summary.csv` | The M09.5 eligibility summary per session, source and use |
| `target_grid_audit.csv` | Review finding V6 audit: target-lap consensus flags under nine fixed grid origins (no flag changes) |
| `acquisition.csv` | Acquisition record of the panel, in the frozen order |
| `claims.json` | 638 traceable claims, each with source file and row, version, measurement status and eligibility |

Regenerate, in order (needs the cached panel sessions):
1. `scripts/m09_panel.py --stage analyse`;
2. `scripts/m09_panel.py --stage hypotheses`;
3. `scripts/m09_claims.py`, `scripts/m09_evidence.py`, `scripts/m09_manifest.py`, `scripts/m09_target_grid_audit.py`;
4. `scripts/m09_figures.py`.

## Panel

Six qualifying sessions, acquired in the frozen order (see [`../dataset-ledger.md`](../dataset-ledger.md)):

- 2020 Tuscan (Mugello);
- 2024 Bahrain;
- 2026 Spanish (Madrid);
- 2024 Singapore;
- 2021 Saudi Arabian;
- 2021 Mexico City, the pre-specified fallback after M07 rejected the 2019 Mexican session.

| Item | Outcome |
|---|---|
| Battles | 18 analysed, all `limited`: no FIA classification document is registered for these sessions |
| Cohorts | 1 complete (Madrid A), 10 limited, 7 unsupported (a driver with fewer than 3 eligible laps) |
| Target-lap integrity | every analysed lap (115) passes the per-lap check (Figure F) |

## Hypotheses (association only, development panel)

| | Verdict | Difference in proportions [95 % interval] | Items (class 1 vs 0) | Clusters |
|---|---|---|---|---|
| H1 robust deciding-lap differences repeat more often | PASS | +0.208 [+0.132, +0.275] | 338 vs 708 | 11 battles |
| H2 method disagreement beyond brackets is more frequent at low speed | PASS | +0.344 [+0.231, +0.430] | 2,604 vs 2,616 | 6 sessions |
| H3 separated exit speed followed by a +200 m speed separating in the same direction, against non-separated exits | NOT EVALUABLE | n/a | 3 vs 47 (needs 20 each) | 6 sessions |

**Caveats that bound the interpretation** (report section 6).
- **H1.**
  - Repeats are mostly gears (30 of the 74 robust repeats) and station speeds.
  - Of 462 location items, 2 repeat: one robust (Jeddah battle C, Z4 full-throttle point) and one within resolution.
  - The not-robust class is mostly differences within resolution (558 of 708). Without them the gap barely changes (robust 21.9 % against alignment-sensitive 2.7 %, 19.2 against 20.8 percentage points), so the strata neither show nor exclude that robustness adds information beyond difference size.
- **H2.**
  - Sampling brackets widen with speed (bracket width is about speed times sample interval), so the verdict is partly structural; the strata do not say how much.
  - Within each bracket-width band up to 20 m and within event types, low-speed events still disagree more often. Above 20 m neither class shows any disagreement.
- **Repetition is judged on the drivers' other laps** (deciding laps removed); `cohort_verdicts.csv` includes the deciding laps, so the two can differ.
- **R0.** The M06/M08 R0 question remains unresolved. It does not change any eligibility here, and no result here is validation evidence.

## Amendments after results were seen (disclosed)

- **M09-A2 (review cycle 1).**
  - The minimum-search domain, the derived readers and the G.1 provenance were corrected.
  - 260 minimum speeds and 260 gears now carry the limitation; 259 of each moved from supported to conditional (one of each was already conditional).
  - No hypothesis item or verdict changed.
- **M09-A3.** The G.1 provenance was completed on downstream reads and comparisons and on rows outside the gate. Provenance columns only.
- **M09-A4 (review cycle 2).** The 367 deciding-lap quantities not compared (one lap lacks the value) received their session, other lap, use, claim class, unit, basis and versions. Provenance columns of those rows only.

## Protocol F criteria

See [`../report.md`](../report.md) section 9.2 and [`../progress.md`](../progress.md) for the M09.6 assessment of F.1 to F.12.
