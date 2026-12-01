# M08: Timing integrity and prospective evaluation

## Abstract

Every corner comparison in Project APEX rests on two measurement foundations:
- a **circuit reference** built from many cars' position samples, on which each lap is registered;
- the **official timing labels** (sector times) against which I score how well a registration predicts time.

M08 asks whether either foundation can mislead me without my noticing. I designed the methods on development data, froze a protocol and its numerical gates before opening any new session, evaluated the frozen methods on six previously unopened qualifying sessions, and had the work reviewed independently in three rounds. Amendment A3 records the corrections made after the prospective results were seen, with each affected result shown before and after.

**What I found:**
- **The Hockenheim fault.** The samples behind M07's Hockenheim rejection lie on the circuit. Their disagreement between position and speed is consistent with a position stream displaced in time at the timing line.
- **A general screen.** It knows no circuit or driver.
  - It flagged every tested planted fault of 100 m or more.
  - It was stable on laps it had already passed (0 of 41,760 repeated screenings flagged).
  - It left the reference unchanged on sessions where it flagged nothing.
  - At Hockenheim it gives a 4,570.6 m reference against a published 4,574 m.
- **Label errors.** Fixtures run through FastF1's own parser show how a provider error in a sector time can move the derived lap boundaries.
  - Pooled over 12 development and 5 prospective circuits, every tested method's fitted linear absorption of such an error lies within ±5 % of its size.
  - K0 stays within that limit on every circuit.
  - The frozen method D does not: on two circuits it absorbs about a sixth of the error, with opposite signs.
- **On six circuits never opened before:**
  - the screen let one session's folds pass a consistency check they had failed, and changed nothing on the other five;
  - M06's frozen uncertainty band covered 0.955 of K0's errors on the five circuits whose original pipeline worked;
  - K0's advantage over D was inconclusive.

**What I did not establish:**
- **R0.** The provider-label question stays formally unresolved. The source audit is not shown to be complete, one prospective session could not be tested, and the review names routes that remain untested.
- **Corner-level times.** Nothing here resolves a corner-level time.
- **Validation.** Nothing here is validation on M06's protected sessions, which were never opened.

## Milestone closure

Three statuses, kept separate:

- **Software verification: complete, within stated limits.**
  - The methods, runners, analyses and figures are tested, linted and reproducible.
  - Two regression gates fall short of their literal wording. The prospective runner matches M06's published scores to within 3 × 10⁻¹⁴ ms rather than exactly. The M07 default path matches the base commit byte for byte except for run metadata.
  - One cache-isolation window in frozen preparation code is narrowed, not closed.
- **Research acceptance: not met.**
  - The position-integrity gates passed where they could be judged, and the no-harm gate was uninformative.
  - K0 against D was inconclusive on new circuits.
  - The uncertainty-band gate is not evaluable on the full panel: its coverage is inside the target on the five circuits whose pipeline worked.
  - R0 remains NOT RESOLVED for all four methods.
- **Independent scientific validation: none.** M06's protected panel was never opened, and the prospective sessions are development evidence.

The milestone closes as a measurement-integrity study with documented negative and unresolved results. It does not deliver a validated method.

## The engineering problem

**A reference that quietly grows.** In M07, all three Hockenheim 2019 battles were rejected because the circuit reference measured about 5,069 m against a published 4,574 m. M07 attributed this to "position-feed spikes" in two calibration laps.

When I looked closer, the samples were not off the circuit at all. On many laps the position stream already places the car up to about 500 m past the timing line at the official lap start, then stalls for several seconds until the car catches up. The reference builder predicts where each sample should be from the car's integrated speed, starting at the line, so it projects those samples onto the wrong part of the track. The 265–340 m "spikes" were the sideways offsets of that projection. The geometric test I built did not flag these laps; the tests that compare position with speed did.

**A label that might leak.** M06 scored registration methods by withholding the official S1 and S2 times and predicting them from the lap's start and finish. FastF1, however, derives those start and finish times partly from the same sector messages. M06's independent review asked whether a provider error in a sector time could reach both the prediction and the label it is scored against, which would make held-out errors look better than they are. That question, R0, was left unresolved.

## Research questions

1. Can I detect and correct unreliable position samples before they distort the circuit reference?
2. Can I establish whether information from official timing labels leaks into the predictors or the evaluation?
3. Do revised methods show reliable improvements on sessions opened only after the rules were fixed?
4. Which accuracy, limitations and claims survive independent review?

## Method

### Evidence that cannot be tuned after the fact

| Evidence | Sessions | Role |
|---|---|---|
| Development | 20 qualifying sessions, 2019–2026, already cached | design and debugging |
| Planted faults | faults inserted into real development laps | detection and impact, with known truth |
| Prospective | 2018 COTA, 2025 Losail, 2022 Miami, 2020 Nürburgring, 2022 Imola, 2021 Istanbul | one evaluation of the frozen methods (COTA re-run once after a recorded fold failure) |
| Protected (M06) | Monza, Hungaroring, Spa, Monaco, Interlagos | never opened |

- **Selection.** I chose the prospective sessions with a fixed rule before any download: the circuits that differ most from those already studied, each in its least-represented season.
- **Freeze.** The protocol was frozen with a SHA-256 hash before the first of them was requested.
- **Amendments.** Three later amendments were appended. They recorded a failure-handling change, implementation fixes found by the first review before any result was examined, and post-evaluation corrections found by the second review. None changed a method, threshold or dataset. One corrected the uncertainty-band multiplier to the frozen definition after the results were seen; both values are reported.

### Position integrity

I built three general screens. None of them knows a circuit, a driver, a lap or a circuit length.

- **Anchor.** Every car crosses the same timing line, so its recorded position at the official lap start and finish should lie near the same point as every other car's. More than 50 m away flags the lap.
- **Kinematic.** Over sampled windows of 3 to 4 seconds, the distance along the position path must agree with the distance the car travelled by its own speed, within the builder's 100 m projection window. Windows that contain a gap of more than 1 s in the speed feed are not judged.
- **Consensus.** Every sample's neighbourhood (3 × 3 cells of 10 m) must be crossed by at least half of the other laps. This is aimed at samples off the circuit.

A calibration lap that fails any screen is excluded before the reference is built. I compared this against the original builder and against a robust fit that drops samples far from the current reference.

### Timing integrity

I rewrote the raw timing message stream. In the main ("consistent") mode, each matched pair of S1 and S2 messages received a known error, with every message's arrival time fixed. I then let FastF1 re-derive everything with its own code and re-ran the M06 pipeline through to the predictions:
- the lap boundaries;
- masking;
- telemetry slicing;
- the leave-one-team-out circuit references;
- the predictions;
- the scores.

The **absorption** β is the fitted linear slope of the prediction change on the applied error: 0 means no linear association, 1 means the prediction copies the error. I pre-registered a limit of |β| ≤ 0.05. With label errors up to 150 ms, a proportional absorption within that limit moves a duration by at most 7.5 ms, below the smallest effect M06 cared about (7.8 ms). A response that is not proportional to the error, or that differs between circuits, is not bounded by this slope.

Positive controls (a predictor that deliberately uses the labels, and a deliberately leaky boundary) show that the test responds to those leaks. I also ran FastF1's lap parser on synthetic message streams, so key steps of the map of where a label can travel rest on executed code, not on reading alone.

## Results

### The circuit reference

**Survey.** On 2,948 laps from 20 development sessions, the screens flagged:
- 33 of 97 laps at Hockenheim 2019;
- 12 of 1,071 laps in the 2026 sessions;
- none of the 1,780 laps in the other sessions from 2019 to 2025.

No lap anywhere failed the off-circuit test.

[![Position-integrity survey of 2,948 laps in 20 development sessions](../../docs/research/m08/figures/m08_02_position_survey.png)](../../docs/research/m08/figures/m08_02_position_survey.png)

**Planted faults.** I planted 1,440 faults of four types and six sizes into real laps on six circuits, so the truth is known.
- The combined screen caught every tested fault of 100 m or more.
- It flagged none of 41,760 repeated screenings of non-injected laps. Those laps were drawn from laps it had already passed, so this shows stability, not a false-flag rate on fresh data.
- With one or three faulty laps in a calibration set, the original builder missed the clean reference by 3.5 m to 2.9 km, and by more than 5 m in 23 of 24 cases. The screen stayed within 0.3 m in all 24, and the robust fit did equally well.

[![Reference length error with one or three faulty calibration laps](../../docs/research/m08/figures/m08_04_reference_impact.png)](../../docs/research/m08/figures/m08_04_reference_impact.png)

**Real references.** On the 19 development sessions other than Hockenheim, the screen changed the reference length by at most 0.01 m and the timing-line stations by at most 0.69 m. It changed references only where it flagged laps.

**M07 battles.** Re-running 21 M07 battles without the screen reproduced all 21 published statuses. With the screen, only the three Hockenheim battles changed status. Where laps were excluded:
- measured minimum-speed differences did not move;
- registration-dependent quantities did (braking-onset stations by up to 5.6 m);
- 1 of 864 corner verdicts changed.

The screen is not neutral when it acts. It is an opt-in. M07's default path is unchanged: on Suzuka 2025 it writes byte-identical records to the M07 base commit, apart from timestamps and commit metadata.

### Hockenheim 2019, revisited

[![Hockenheim 2019: the position stream at the official lap start, and the battle A reference with and without the screen](../../docs/research/m08/figures/m08_01_hockenheim_mechanism.png)](../../docs/research/m08/figures/m08_01_hockenheim_mechanism.png)

M07's published result stands: all three battles rejected. With the M08 screen, all three references measure 4,570.6 m against a published 4,574 m:
- battle C becomes complete;
- battles A and B become limited, for unrelated telemetry reasons.

A leave-one-lap-out study shows why M07's targeted removal of two laps worked. Two laps alone shortened the reference by 485 m and 450 m. The general screen cannot know which laps matter, so it removes every lap that fails its rules: 21 to 29 of a battle's 72 to 77 calibration laps.

This is a development diagnostic. Hockenheim motivated the screen, so it cannot also be evidence that the screen generalises.

### Can a timing label leak?

[![Where a timing-label error can travel through FastF1 and the M06 pipeline](../../docs/research/m08/figures/m08_13_r0_pathway_map.png)](../../docs/research/m08/figures/m08_13_r0_pathway_map.png)

**The mechanism is real.** When a sector time carries an error, FastF1 can move the derived lap end with it. I demonstrated this by running FastF1's parser on synthetic messages. In that fixture the pathway is **sign-asymmetric**:
- the negative error moved the lap end and the label together;
- the positive error moved only the label, because FastF1 then took the end from the previous lap plus the lap time.

On real sessions, a consistent label error moved the lap end on 42 to 83 % of laps.

**The fitted pooled slopes were small for the tested intervention.** Against the pre-registered limit of |β| ≤ 0.05, on 12 development and 5 prospective circuits:

| Method | Development β, full pipeline [95 % CI] | Prospective β, full pipeline [95 % CI] |
|---|---|---|
| K0 | −0.008 [−0.014, −0.003] | −0.002 [−0.015, +0.007] |
| D | −0.013 [−0.047, +0.032] | −0.011 [−0.037, +0.006] |
| Deliberately leaky control | 0.42 [0.24, 0.62] | 0.39 [0.25, 0.55] |

[![Absorption slope per session and pooled against the pre-registered limit](../../docs/research/m08/figures/m08_08_r0_absorption_forest.png)](../../docs/research/m08/figures/m08_08_r0_absorption_forest.png)

- **K0 barely responds to its own lap's label error.** With ordinary folds fixed, it moves by at most 0.21 ms.
- **D moves by up to 432 ms, but not in proportion to the error on average.** On single circuits it does absorb the label: about +0.18 at Portimão and −0.16 at Paul Ricard. These cancel in the pooled slope, so a pooled slope alone cannot clear D.
- **An S2-only error on every lap emptied the scored cohort on all four circuits tested.** FastF1 dropped the lap time mainly when the error was positive, and its accuracy check failed for both signs. That shows selection under this intervention. It does not show that sparser inconsistent errors cannot bias a score.

**Verdict: R0 is not resolved, for all four methods.** The frozen rule needs:
- a complete source audit, and the second review found routes it had missed;
- the same evidence on all six prospective sessions, and COTA 2018 could not be tested because its frozen pipeline fails;
- an independent review that finds no untested route, and the three recorded review rounds identified several.

The pooled linear label pathway is bounded. R0 is not closed.

### The frozen methods on six unopened circuits

[![Per-circuit duration errors of the frozen methods on six unopened circuits, and the K0 minus D comparison](../../docs/research/m08/figures/m08_09_prospective_circuits.png)](../../docs/research/m08/figures/m08_09_prospective_circuits.png)

| Gate (frozen) | Result | Verdict |
|---|---|---|
| T1: K0 better than D, CI below 0 and K0 lower on ≥ 5 circuits | −1.2 ms [−10.7, +13.2], K0 lower on 4 of 5 | **INCONCLUSIVE** |
| T1c: the same on laps both complete | −6.2 ms [−10.7, −1.6], 4 of 5 | **INCONCLUSIVE** |
| T2: boundaries re-derived without sector messages | K0 changes by ≤ 0.009 ms; D worse on 5 of 5 | **PASS** |
| T3: M06's frozen band (\|e\| ≤ 2σ) covers 0.90–0.98 | 0.955 on the five circuits with working original folds (0.954 before the A3 correction); 0.796 over six if COTA's failures count as uncovered | **NOT EVALUABLE** on the full panel (the frozen rule leaves a whole-circuit failure unspecified); five-circuit coverage inside the range |
| P4: screen excludes ≤ 5 % in ≥ 5 of 6 sessions | 0 % on 5; COTA's worst fold 47.6 % | **PASS** (panel rule; large loss at COTA) |
| P5: screened against original, no harm | identical on the five sessions where nothing was excluded; no original reference at COTA | **NOT EVALUABLE** |
| P6: fold failures with screen ≤ without | COTA: 8 of 10 folds fail without the screen, 0 of 10 with it | **PASS** |

- **K0's advantage did not replicate cleanly.**
  - K0's RMS was lower on four circuits and on the laps both methods complete. The common-success estimate has the same direction as M06's development result and a similar size.
  - At Istanbul, one lap with an 882 ms K0 error, which is also D's only failed lap, reversed the all-laps comparison.
  - Under the frozen rule the result is inconclusive, not a pass.
- **COTA 2018 is the most instructive failure.**
  - 43 of its 97 laps fail the same tests that flag the Hockenheim laps.
  - The frozen M06 fold builder failed outright, with references of 6.8 to 9.8 km against a published 5.5 km. With the screen, every fold measured 5,508.8 m and passed the consistency check.
  - The scored laps are still registered from their own positions. Second-scale errors remained on many flagged laps after fold screening, and four unflagged laps also exceeded 200 ms. The cause of the remaining errors is unresolved.
  - The screen addresses the reference, not the lap.
- **Line-only boundaries.** With boundaries re-derived without the target lap's sector messages, K0's circuit RMS changed by at most 0.009 ms, while D's rose on all five circuits.

## Verification

- **Tests and lint.** The full test suite and Ruff pass. The M08 additions include tests that run FastF1's own parser on synthetic messages, and regression tests written before every correction made after review.
- **Regression.**
  - Unscreened M07 re-runs reproduce all 21 published battle statuses tested.
  - The prospective runner reproduces M06's published per-lap scores numerically (160 rows, maximum difference 3 × 10⁻¹⁴ ms).
- **Frozen artefacts.**
  - The frozen protocol text, the frozen method code and M06's frozen F2 record are byte-for-byte unchanged since their freezes.
  - Three amendments were appended. One records post-evaluation corrections, with every affected result shown before and after.
- **Protected data.** No protected session was ever requested. The local caches contain none.
- **Provenance.** Every published table carries a SHA-256 in `MANIFEST.json`, and each analysis reproduces byte for byte when re-run.
- **Independent review.** Three read-only review rounds recomputed the key results. They led to corrections in code and text. The final round did not confirm closure: it asked for the literal gate wording now used, and for the cache window now disclosed. Details are in the [technical report](../../docs/research/m08/report.md#8-independent-review).
- **Continuous integration.** GitHub Actions passed on the M08 commit `d1b39cf` (lint clean; 581 tests passed, 10 cache-dependent tests skipped): [run](https://github.com/seanthengineer/project-apex/actions/runs/46654193757).

## What remains unresolved

- **R0.** It remains open. The work still needed:
  - a complete source audit;
  - receipt-only S1 and S2 errors;
  - S3 errors;
  - errors on incomplete, repeated or imputed sector writes;
  - FastF1's per-driver time alignment and red-flag starts;
  - deletion matching;
  - the scoring pathway through failure penalties;
  - a sign-, size- and circuit-specific bound for D;
  - a counterfactual on a session like COTA 2018;
  - a fresh independent review.
- **Faulty scored laps.** The screen addresses the reference, not a scored lap with the same fault. At COTA 2018, second-scale errors remained on some laps after fold screening. Target laps need their own screen, frozen and tested on new sessions.
- **COTA 2018 stays poor even after screening.** On unflagged laps, K0's median error is 62.6 ms against 13.7 to 32.3 ms elsewhere, and its 90th percentile is 153 ms against 42 to 90 ms. The cause is unresolved.
- **K0 against D.** The comparison stays open after the frozen inconclusive result. More circuits would sharpen it. So would understanding the single 882 ms K0 error at Istanbul.
- **Corner-level times.** All timing evidence is at sector level. Registration accuracy inside a sector remains the binding constraint for corner claims.
- **Validation.** M06's protected panel was not opened, and any release needs a new frozen protocol and a resolved R0.

## Reproduce

```bash
python scripts/m08_select.py                      # the frozen prospective selection
python scripts/m08_position_survey.py             # 20-session position survey
python scripts/m08_reference_experiments.py detect|impact|real|influence
python scripts/m08_timing_counterfactual.py <year> "<event>" --modes identity,consistent
python scripts/m08_r0_analyse.py
python scripts/m08_prospective.py <year> "<event>" [--online]
python scripts/m08_prospective_analyse.py <session tags>
python scripts/m08_m07_compare.py
python scripts/m08_figures.py
python -m apex.comparison --year 2019 --event "German Grand Prix" --position-screen
```

Environment: Python 3.13, FastF1 3.9.2, numpy 2.5.4, pandas 2.3.3; no new dependency. The full commands, seeds and runtimes are in the [technical report](../../docs/research/m08/report.md#13-reproduction-and-provenance).

## Further evidence

- [Technical report](../../docs/research/m08/report.md)
- [Figure gallery](../../docs/research/m08/README.md)
- [Frozen protocol and amendments](../../docs/research/m08/protocol.md)
- [Dataset ledger](../../docs/research/m08/dataset-ledger.md)
- [Result tables](../../docs/research/m08/results/)
