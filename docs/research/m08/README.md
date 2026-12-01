# M08: Timing integrity and prospective evaluation, figure gallery

M08 tests two foundations of the project's measurements:
- whether the position samples that build every circuit reference can be trusted;
- whether the official timing labels used to score held-out timing errors can leak into the predictions they score (M06's R0 question).

The methods were designed on development data, frozen in a [protocol](protocol.md) before any new session was opened, and evaluated on six unopened qualifying sessions. COTA 2018 was re-run once under amendment A1 after its first run stopped at a fold failure, and the analysis includes the post-evaluation corrections of amendment A3.

This page shows every figure with what it measures, its source, its units and what it cannot establish. The argument is in the [chapter overview](../../../research/m08/README.md) and the full evidence in the [technical report](report.md).

**Read next:** [technical report](report.md) · [frozen protocol and amendments](protocol.md) · [dataset ledger](dataset-ledger.md) · [result tables](results/)

## Quick start

```python
from apex.integrity.position import apply_screen, screen_laps

flags = screen_laps(raw_laps)                    # per lap: anchor, kinematic, consensus
kept, idx, report = apply_screen(raw_laps, "combined")   # M08 primary screen
```

```bash
python -m apex.comparison --year 2019 --event "German Grand Prix" --position-screen   # opt-in
python scripts/m08_position_survey.py              # survey of the development sessions
python scripts/m08_timing_counterfactual.py 2025 "Japanese Grand Prix" --modes identity,consistent
```

Without `--position-screen`, the M07 default path is unchanged in its outputs. On Suzuka 2025, 78 of 80 output files match the M07 base commit byte for byte, and the other two differ only in run provenance, runtime and the corresponding hash. Unscreened re-runs matched all 21 published M07 battle statuses tested.

## How to read the figures

- **Evidence type.** Every footer states the kind of evidence:
  - development (sessions used to design the methods);
  - planted (faults inserted into real laps, so the truth is known);
  - prospective (sessions opened once after the freeze);
  - schematic.
- **Validation status.** Nothing here is validation on M06's protected panel, which was never opened.
- **Sector durations only.** Durations are official S1→S2 sector durations. An accurate sector duration says nothing about a corner inside it (M06 §8.5).

## Position integrity

[![Hockenheim 2019: where the position feed places each car at the official lap start, the cumulative disagreement between the position path and the speed distance, and the battle A reference with and without the screen](figures/m08_01_hockenheim_mechanism.png)](figures/m08_01_hockenheim_mechanism.png)

**M08-01. Hockenheim 2019: time-displaced positions, not off-track spikes** (development).
- **Measures:** where the position feed places each car at the official lap start; how far the position path falls behind the speed-integrated distance in the first seconds of a lap (m); and the battle A reference length.
- **Why it matters:** the samples M07 called spikes 265–340 m off the circuit lie on the circuit. The stream is ahead of the car at the line and then stalls, and the M02 builder's speed-predicted projection turns that into large sideways offsets. The signature is consistent with a timing displacement of the position stream, and the geometric (consensus) test did not flag it.
- **Notice:** the original reference is 5,069 m. After excluding laps that fail the anchor or kinematic test it is 4,571 m, against a published 4,574 m.
- **Cannot establish:** which feed is wrong in absolute time, or why 2019 Hockenheim is affected.

[![Position-integrity survey of 2,948 eligible laps in 20 development sessions: start/finish offset and window drift per lap, with thresholds](figures/m08_02_position_survey.png)](figures/m08_02_position_survey.png)

**M08-02. Survey of 2,948 laps in 20 development sessions** (development, metres on a log scale).
- **Notice:**
  - sessions without flagged laps sit below both thresholds;
  - Hockenheim 2019 is flagged on a third of its laps;
  - across the 2026 sessions the combined screen flags 12 of 1,071 laps;
  - no lap fails the off-circuit test.
- **Cannot establish:** that unflagged laps are free of faults smaller than the thresholds, which were set on these data.

[![Detection rate by fault type and planted size for the anchor, kinematic, consensus and combined screens](figures/m08_03_synthetic_detection.png)](figures/m08_03_synthetic_detection.png)

**M08-03. Planted faults: detection by type and size** (1,440 faults in real laps on 6 circuits).
- **Notice:**
  - every tested planted fault of 100 m or more is flagged;
  - off-circuit faults are caught from 25 m;
  - none of 41,760 repeated screenings of non-injected laps is flagged. The base laps were drawn from laps the screen had already passed, so this is stability, not a false-flag rate on unscreened data;
  - for these planted shapes the screens are complementary: the anchor test did not flag off-circuit faults, and the consensus test did not flag time displacements.
- **Cannot establish:** detection of fault types or shapes not planted here, or of faults on the reference seed lap, which was never perturbed.

[![Reference length error with one or three faulty calibration laps, for the original builder, the M08 screen and the robust trim](figures/m08_04_reference_impact.png)](figures/m08_04_reference_impact.png)

**M08-04. What a few faulty laps do to the reference** (planted faults, |length − clean reference| in m, log scale).
- **Notice:**
  - the original builder misses by 3.5 m to 2.9 km, and by more than 5 m in 23 of 24 cases;
  - the screen and the robust trim stay within 0.3 m in all 24 cases.
- **Cannot establish:** behaviour on unopened sessions; see M08-12.

[![Leave-one-lap-out influence of each Hockenheim calibration lap on the reference length, and the M07 battles re-run with the screen](figures/m08_05_hockenheim_influence.png)](figures/m08_05_hockenheim_influence.png)

**M08-05. Hockenheim: lap influence and the screened M07 battles** (development diagnostic).
- **Notice:** all three battles pass the 2 % reference check with the screen: one complete, two limited for unrelated telemetry reasons.
- **Cannot establish:** generalisation, because Hockenheim is the case that motivated the screen. The influence study deletes one non-seed lap at a time; the reference seed lap is never removed.

## Timing integrity (R0)

[![Schematic of the code paths by which a provider sector-value error or a receipt time can reach boundaries, labels, eligibility, folds, predictions and scores](figures/m08_13_r0_pathway_map.png)](figures/m08_13_r0_pathway_map.png)

**M08-13. Where a timing-label error can travel** (schematic of FastF1 3.9.2 and the M06 pipeline; not data).
- **Notice:** green routes are demonstrated by fixtures run through FastF1's own parser. Blue denotes stages reached by the counterfactual runs. The orange route is reachable but not isolated. Changes in R-fail penalties were not recomputed.
- **Cannot establish:** that no other route exists. The second review found routes the schematic omits; they are listed in the [technical report](report.md) §6.1, rows 12 and 22–27.

[![Share of laps whose FastF1 lap end, start and sector session times moved under a consistent label error, and the selection effect of each counterfactual mode](figures/m08_06_r0_pathways.png)](figures/m08_06_r0_pathways.png)

**M08-06. A label error inside FastF1** (development counterfactuals, with the five prospective sessions marked P).
- **Notice:**
  - a consistent error in the sector values moves the derived lap end on 42 to 83 % of laps, and the label with it;
  - an S2-only error on every lap emptied the scored cohort and the calibration pool on all four circuits tested. FastF1 dropped LapTime mainly on positive errors, and IsAccurate failed for both signs.
- **Cannot establish:** how large or frequent real provider errors are.

[![Prediction change against applied label error for K0, D, D-LO and the two positive controls, target-lap pathway and full pipeline](figures/m08_07_r0_absorption.png)](figures/m08_07_r0_absorption.png)

**M08-07. Does the prediction follow the label?** (development; ms against ms; dotted line = complete absorption).
- **Notice:**
  - with ordinary folds fixed, K0 changes by at most 0.21 ms and the label-free D-LO not at all;
  - frozen D moves by up to hundreds of milliseconds without following the error proportionally;
  - the deliberate positive controls are detected.
- **Cannot establish:** prediction accuracy.

[![Absorption slope per session and pooled for K0, K0-LO, D-LO and D, against the pre-registered limit](figures/m08_08_r0_absorption_forest.png)](figures/m08_08_r0_absorption_forest.png)

**M08-08. Absorption against the pre-registered limit |β| ≤ 0.05** (development, with the five prospective sessions marked P; consistent errors; 95 % CIs resample folds or circuits, never laps).
- **Notice:**
  - K0 and K0-LO sit inside the band on every circuit.
  - D's pooled estimate is inside, but on single circuits D's slope reaches +0.18 (Portimão) and −0.17 (Paul Ricard). Its small pooled slope coexists with these larger circuit-specific slopes of opposite sign.
- **Cannot establish:** the R0 verdict by itself. That also needs a complete source audit, all six prospective sessions and an independent review that finds no untested route. None of those is met.

## Prospective evaluation

[![Per-circuit duration error RMS of K0, D, their line-only variants and the screened folds, and the K0 minus D comparison with circuit-bootstrap CIs](figures/m08_09_prospective_circuits.png)](figures/m08_09_prospective_circuits.png)

**M08-09. The frozen methods on six unopened circuits** (prospective; withheld S1→S2 duration error, ms).
- **Notice:**
  - K0 is lower than D on 4 of 5 evaluable circuits. The circuit-weighted difference is −1.2 ms with a 95 % CI of [−10.7, +13.2] ms, so gate T1 is **INCONCLUSIVE**. Istanbul reverses the circuit-level sign. K0's 882 ms error there falls on the same lap as D's only failure.
  - On laps both methods complete, the difference is −6.2 ms [−10.7, −1.6], but still with 4 of 5, so T1c is also INCONCLUSIVE.
  - At COTA 2018 the frozen folds failed, and only the screened folds (dotted) produced scores: RMS 1.535 s for K0 and 1.680 s for D.
- **Cannot establish:** validation on M06's protected panel, or any corner-level accuracy. Six circuits are six units.

[![Per-lap duration error distributions for D, K0, D-LO and K0-LO on each prospective circuit](figures/m08_10_prospective_distributions.png)](figures/m08_10_prospective_distributions.png)

**M08-10. Per-lap errors** (prospective; ms; failed laps enter the RMS through R-fail but are not drawn).
- **Notice:**
  - On the five evaluable circuits, medians are small compared with the spread, so the spread sets the RMS.
  - Nürburgring and Istanbul are much tighter than Losail, Miami and Imola.
  - With boundaries derived without the target lap's sector messages, D-LO's RMS is higher than D's on all five circuits, while K0's changes by at most 0.009 ms (gate T2).
- **Cannot establish:** a per-lap uncertainty for a single battle. Laps share drivers, cars and the session clock.

[![Coverage of K0's duration errors by M06's frozen uncertainty band on each prospective circuit](figures/m08_11_band_coverage.png)](figures/m08_11_band_coverage.png)

**M08-11. Is M06's frozen band calibrated on new circuits?** (prospective; gate T3; share of K0 errors with |e| ≤ 2σ under the frozen F2 band).
- **Notice:**
  - Circuit-weighted coverage on the five circuits with working original folds is 0.955, inside the frozen [0.90, 0.98] range. M06's development value was 0.948.
  - The frozen rule does not say how a circuit whose original pipeline failed counts, so **T3 is not evaluable on the full panel**.
  - This is corrected under amendment A3: the first analysis used 1.96σ and gave 0.954.
  - COTA contributes no laps, because its original folds failed. Counting its failures as uncovered would give 0.796 over six sessions.
- **Cannot establish:** the uncertainty of any corner-level time, or calibration on a circuit where the original pipeline fails.

[![Failure causes by method and circuit, and the share of calibration laps the screen excluded](figures/m08_12_failures_and_retention.png)](figures/m08_12_failures_and_retention.png)

**M08-12. Failure anatomy and screen retention** (prospective; gates P4 and P6).
- **Notice:**
  - The only failures in five sessions are a single Istanbul lap, too small to see at this scale.
  - At COTA 2018 the frozen fold builder fails outright, so every original-fold method fails every lap.
  - The screen excludes nothing on five sessions and up to 47.6 % of a fold's calibration laps at COTA. With the screen, COTA's folds pass the fold consistency check (P6 passes).
  - P4 passes as a panel rule (5 of 6 sessions within 5 %), with a large retention loss at COTA. P5 is identical and uninformative on the five sessions, and harm cannot be evaluated at COTA.
  - The screen does not repair COTA's scored laps: see the [technical report](report.md) §7.5.
- **Cannot establish:** that an excluded lap was truly faulty. Real data has no ground truth.

## What M08 does not claim

- **No corner time claims:** no corner-level time difference is resolved, and sector accuracy bounds nothing inside a sector.
- **No validation:** M06's protected panel was never opened, so prospective development sessions are not validation.
- **R0 is not resolved.** It remains NOT RESOLVED for K0, D, K0-LO and D-LO under the frozen rule:
  - the source audit is not shown to be complete;
  - COTA 2018 could not be counterfactualised;
  - the independent review names routes the experiments do not isolate.

  The pooled linear absorption is bounded within ±0.05. That does not bound D's circuit-specific absorption, the non-proportional responses, or the selection and scoring pathways.
