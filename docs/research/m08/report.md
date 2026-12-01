# M08: Timing integrity and prospective evaluation, technical report

I investigate whether two measurement foundations of Project APEX can be trusted:
- the circuit reference that every corner comparison is registered to;
- the official timing labels that every held-out timing error is scored against.

I designed the methods on development data, froze a protocol before opening any new session, evaluated the frozen method definitions on six previously unopened qualifying sessions, and had the work reviewed independently in three rounds (§8). COTA 2018's first run stopped at a fold failure and was re-run once under amendment A1. The gate analysis includes the corrections of amendments A2 and A3, and one diagnostic labelled exploratory. Every number below comes from real FastF1 telemetry, except where a figure or table says that a fault was planted.

**Navigate:** [research overview](../../../research/m08/README.md) · [figure gallery](README.md) · [frozen protocol and amendments](protocol.md) · [dataset ledger](dataset-ledger.md) · [result tables](results/)

## Contents

1. Summary of findings
2. Questions and design
3. Data and dataset roles
4. Position integrity and the circuit reference
5. Hockenheim 2019 under the M08 methods
6. Timing integrity: the R0 question
7. Prospective evaluation of the frozen methods
8. Independent review
9. Verification and regression
10. Scientific acceptance
11. Limitations and open questions
12. Recommendations
13. Reproduction and provenance

---

## 1. Summary of findings

**Status:**
- **Software:** the suite, Ruff, G3 and CI pass (§9). G2 agrees numerically to 3 × 10⁻¹⁴ ms but is not exact, and G4's records match except for run metadata, so both fall short of their literal wording.
- **Research:** not accepted as a whole. Two frozen prospective gates are inconclusive, two are not evaluable on the full panel (P5, T3), and R0 is not resolved (§10).
- **Independent validation:** none. M06's protected panel was never opened, and prospective development sessions are not validation.

**Position integrity (Q1)**
- **What actually went wrong at Hockenheim.** The samples behind M07's Hockenheim rejection lie on the circuit. Their disagreement between position and speed is consistent with a position stream **displaced in time at the timing line**, and the geometric (consensus) test did not flag them.
- **Three general screens.** I built three screens (anchor, kinematic, consensus) that know no circuit, driver, lap or length. On faults planted in real laps, the combined screen:
  - caught every tested fault of 100 m or more;
  - flagged none of 41,760 repeated screenings of non-injected laps. Those base laps were drawn from laps the screen had already passed;
  - kept the reference within 0.3 m in all 24 impact cases. The original builder missed by 3.5 m to 2.9 km, and by more than 5 m in 23 of 24 (P1, P2 PASS).
- **Effect on real references.** On 19 development sessions the screen moves the reference by at most 0.01 m. At Hockenheim it restores 4,570.6 m against a published 4,574 m, and all three M07 battles pass the reference check (P3 PASS, development diagnostic).
- **M07 is preserved.** Without the screen, the backend reproduces every published M07 status (21 of 21 re-run battles). M07's published outcome of 36/41 = 87.8 % against an unmet 90 % target is unchanged.
- **On the six prospective sessions:**
  - the screen excluded nothing on five;
  - at COTA 2018, where 43 of 97 laps fail the anchor or kinematic test, it excluded up to 47.6 % of a fold's laps. The screened folds then passed the fold consistency check that had broken M06's frozen pipeline (P4, P6 PASS);
  - it did not repair COTA's scored laps. Errors stayed at seconds on many flagged laps, and four unflagged laps also exceeded 200 ms.

**Timing integrity, R0 (Q2)**
- **How a label error moves inside FastF1.** Fixtures executed through FastF1 3.9.2's own parser show that a provider error in the sector values can move the derived lap boundary. In the fixture the pathway is **sign-asymmetric**, and it can carry into the neighbouring lap.
- **Counterfactual streams.** Pooled over 12 development circuits, and separately over 5 prospective circuits, every method's fitted linear absorption of a consistent label error has its CI within the pre-registered |β| ≤ 0.05:
  - K0's target-lap prediction changed by at most 0.2 ms, and K0 stays inside the limit on every circuit;
  - D moves by more than 1 ms on about half the laps. On single circuits it absorbs up to 0.18 of the error, with opposite signs that cancel in the pooled estimate.
- **Selection.** An S2-only error on every lap emptied the scored cohort and calibration pool on all four circuits tested. FastF1 kept LapTime on most negatively perturbed laps, and the laps left at later checks (§6.3).
- **Verdict.** R0 remains **NOT RESOLVED** for all four methods under the frozen rule:
  - the source audit is not shown to be complete (condition a);
  - COTA could not be counterfactualised (condition c);
  - the independent review names pathways the experiments do not isolate (condition e).

  The pooled linear label pathway is bounded. R0 is not closed.

**Prospective evaluation (Q3)**
- **K0 against D.** K0 was lower than D on 4 of 5 evaluable circuits, but the circuit-weighted difference of −1.2 ms has a CI of [−10.7, +13.2] ms. On laps both methods complete, the difference is −6.2 ms [−10.7, −1.6], also with 4 of 5. Both are **INCONCLUSIVE** under the frozen rule.
- **Boundaries.** With boundaries re-derived without sector messages, K0's circuit RMS changed by at most 0.009 ms, while D's rose by 0.5 to 50 ms on all five circuits (T2 PASS).
- **Uncertainty band.** M06's frozen F2 band (|e| ≤ 2σ) covers 0.955 of K0's errors on the five circuits with working original folds (0.954 before the A3 correction), inside the target range. Counting COTA's failed laps as uncovered over all six sessions gives 0.796. The frozen rule does not say which reading applies, so T3 is not evaluable on the full panel.

**Scope.** Every timing result is a sector duration. No corner-level time difference is resolved.

## 2. Questions and design

M08 asks four questions (protocol §1):

1. Can I detect and correct unreliable position samples before they distort the circuit reference?
2. Can I establish whether information from the official timing labels leaks into the predictors or the evaluation? This is M06's unresolved R0 question.
3. Do revised methods show reliable improvements on unopened sessions, with the rules fixed before those sessions are seen?
4. Which accuracy, limitations and claims survive independent review?

The design separates four kinds of evidence. **Development evidence** comes from the 20 sessions cached before M08, which I used to design and debug the methods. **Planted-fault evidence** comes from real development laps with faults I inserted, so the truth is known. **Prospective evidence** comes from six sessions selected by a frozen rule and opened after the freeze. Each was evaluated once; COTA was re-run once under A1. **Independent review** is a read-only technical review of the code, the statistics and the claims. M06's protected validation and sealed sessions were never requested (§3).

The protocol was frozen as version 1.0 before any prospective download (commit `0b4baab`, SHA-256 `b6c59da5…` of the frozen text). Three amendments were appended later, each with its trigger, and none changed a method, threshold, gate or dataset:
- **A1:** recording a fold-reference failure;
- **A2:** implementation corrections after the first review, made before any prospective result was examined;
- **A3:** post-evaluation corrections after the second review, including the T3 band multiplier. Both original and corrected results are reported.

## 3. Data and dataset roles

The full record is in the [dataset ledger](dataset-ledger.md).

| Role | Sessions | Use |
|---|---|---|
| Development | 20 qualifying sessions, 2019–2026, cached before M08 | survey, design, the Hockenheim diagnosis, planted-fault bases, R0 counterfactuals (M06's 12-circuit panel) |
| Prospective | 2018 COTA, 2025 Losail, 2022 Miami, 2020 Nürburgring, 2022 Imola, 2021 Istanbul | one run of the frozen methods |
| Protected (M06) | 2025 Monza, Hungaroring, Spa (validation); 2025 Monaco, Interlagos (sealed) | never accessed |

- **Selection.** I selected the prospective sessions before any download, with greedy k-centre ordering on M06's frozen public circuit descriptors. The order started from the 18 circuits already in development use. Each circuit's season was the one least represented in the existing data, which spread the panel over five seasons from 2018 to 2025.
- **Firewall.** The firewall (`apex.validation.catalogue.assert_access`) ran on event metadata before every request. A positive control confirmed it still returns `validation` for 2025 Monza.
- **Quality gates.** All six selected sessions were acquired, and every one passed the wet rule and M06's quality gates (97 to 147 cohort laps, 10 teams, interior times on every timed lap, median position cadence 0.22 to 0.30 s), so no reserve circuit was opened. Imola 2022 had 16.9 % of its timed laps on intermediate or wet tyres, below the frozen 20 % threshold, so it was kept as selected.

## 4. Position integrity and the circuit reference

### 4.1 What actually went wrong at Hockenheim

M07 reported that two calibration laps at Hockenheim 2019 contained "position-feed spikes … 265 to 340 m from the circuit". The pooled reference grew from 4,568 m to 5,069 m, and all three battles were rejected.

**M08 corrects that description.** The samples are not off the circuit ([figure M08-01](figures/m08_01_hockenheim_mechanism.png)).
- On many Hockenheim laps the position stream places the car up to about 500 m **past the line at the official lap start**. It then stalls for several seconds until the car catches up, and afterwards it stays in step.
- Every displaced sample lies on the circuit: support from the other laps is at least 0.89 on every sample of every development lap.
- The reference builder (M02) predicts each sample's station from the integrated car speed, starting from station 0 at the official start, and projects it within ±100 m of that prediction. A sample that is really 500 m further on is therefore projected onto the wrong part of the circuit with a large sideways offset. The 265–340 m M07 reported were those offsets, not distances from the track.

The observed signature is consistent with a **time displacement of the position stream relative to the timing line**. The geometric consensus test did not flag it, and the tests of consistency between speed and position (anchor, kinematic) did. Which feed is wrong in absolute time is not established.

### 4.2 Methods

Three general screens and one robust fit, none of which knows a circuit, driver, lap or length (`apex.integrity.position`; thresholds frozen in protocol §5.1):

| Screen | Test | Catches |
|---|---|---|
| anchor | the position at the official start and finish must lie within 50 m of the cross-lap median point | a stream displaced in time at the line (the Hockenheim fault) |
| kinematic | over sampled windows spanning 3 to 4 s that contain no car-feed gap above 1 s, the position path and the speed-integrated distance must agree within 100 m (the builder's projection window) | time displacement, stalls, out-and-back excursions |
| consensus | each sample's 3 × 3 neighbourhood of 10 m cells must be crossed by at least half of the other laps' consistent paths | off-circuit samples |
| combined (primary) | exclude a calibration lap flagged by any of the three | all of the above |
| trim (comparator) | the builder, leaving out samples more than 25 m from the current reference at each refinement | sample-level outliers |

**Development survey.** The thresholds were set on the 20-session survey of 2,948 eligible laps ([M08-02](figures/m08_02_position_survey.png), [table](results/position/survey_by_session.csv)).
- On every lap of 17 sessions the start or finish position lies within 22.5 m of the consensus point.
- On every lap of the 14 sessions from 2019–2025 other than Hockenheim, the drift is at most 40 m.
- No lap in any session fails the consensus test.
- The combined screen flags:
  - 33 of 97 laps at Hockenheim 2019;
  - 12 of 1,071 laps (1.1 %) in the 2026 sessions;
  - none of the 1,780 laps from the other 2019–2025 sessions.

### 4.3 Planted-fault evidence (development)

**Detection** ([M08-03](figures/m08_03_synthetic_detection.png), [table](results/position/synthetic_detection.csv)). I planted 1,440 faults in 30-lap calibration sets on six circuits: four fault types × six sizes × 10 replicates. Each base set was drawn from laps that the same screen had not flagged, and the reference seed lap was never perturbed.
- The combined screen flagged every planted fault of 100 m or more of every tested type.
- It flagged off-circuit faults from 25 m (95–98 %) and time displacement from 100 m.
- It flagged **none of the 41,760 repeated screenings of non-injected laps**. Because the bases were pre-screened, this measures stability of the screen when one lap changes, not a false-flag rate on unscreened data.
- The screens are complementary for the planted shapes tested. The anchor test did not flag the off-circuit faults, and the consensus test did not flag the time displacements.

**Gate P1 (development): PASS.**

**Impact on the reference** ([M08-04](figures/m08_04_reference_impact.png), [table](results/position/synthetic_impact.csv)). With one or three faulty laps (300 m off-circuit runs or 400 m time displacements), measured against the same set without faults:

| | Off-circuit, 1 lap | Off-circuit, 3 laps | Time-displaced, 1 lap | Time-displaced, 3 laps |
|---|---|---|---|---|
| Original builder: cases within 5 m | 0 / 6 | 0 / 6 | 1 / 6 | 0 / 6 |
| Original builder: median error | 316 m | 1,615 m | 23 m | 479 m |
| Combined screen: worst error | 0.11 m | 0.29 m | 0.06 m | 0.11 m |
| Robust trim: worst error | 0.04 m | 0.00 m | 0.07 m | 0.29 m |

**Gate P2 (development): PASS.** The screen kept 24 of 24 references within 5 m, and the original builder fell outside 5 m in 23 of 24, so the test has teeth. On these planted faults the robust trim did as well as the screen.

### 4.4 Real development references

On each of the 20 development sessions I drew up to 80 calibration laps, deliberately including every lap the screen flags (seed 20261132), and built the reference three ways: original, combined screen and robust trim ([table](results/position/real_references.csv)). Real data has no ground-truth reference, so I compare against the median raw position path, the published lap length and each other.

| Sessions | Laps flagged in the draw | Original reference | Screened or trimmed reference |
|---|---|---|---|
| Hockenheim 2019 | 33 of 80 | 5,160.6 m (1.128 × published); 99th-percentile lateral offset 105.6 m | screen 4,570.6 m, trim 4,570.8 m (0.999 × published); 99th-percentile offset 0.10 and 0.09 m; S1 and S2 stations move by 110 to 113 m |
| Five 2026 sessions (Albert Park, Montréal, Baku, Marina Bay, Mexico City) | 1 to 7 | 0.98 to 0.99 × published | length changes of 0.01 m or less; timing-line stations move by at most 0.69 m |
| The other 14 sessions | 0 | 0.98 to 1.00 × published | identical |

- **On these sessions the screen changed the reference only where it flagged laps.** Where the survey finds nothing, it changes nothing. Where it finds a few laps, it moves the reference by centimetres. Only at Hockenheim, where it flags 33 of the 80 laps drawn, does it change the reference materially. Those laps have a position and timing signature consistent with displacement.
- **Trim and screen agree at Hockenheim to 0.2 m, by different routes.** Trim keeps all 80 laps but discards their displaced samples; the screen discards 33 laps whole. This supports the 4,570 m reference, but both methods were designed on these sessions.
- **What this cannot show.** Agreement with the published length means the reference is the right size, not that each station is correctly placed. The published length is a centreline, and earlier milestones found references 0.5 to 2 % shorter than it on every circuit.

### 4.5 Effect on M07 battles and corner descriptors (development)

I re-ran the M07 backend with and without the screen ([table](results/position/m07_with_and_without_screen.csv)) on 7 sessions, 21 battles in all: Hockenheim 2019, the 2026 sessions where the survey flagged laps (Albert Park, Baku, Montréal, Marina Bay, Mexico City), and Suzuka 2025 as a negative control.

- **Regression (gate G3): PASS.** The unscreened re-runs reproduce the published M07 status on **21 of 21** battles.
- **Status changes.** With the screen, only the three Hockenheim battles change status (§5). In the other 18 battles the screen excluded 0 to 7 calibration laps, and no status changed.
- **Negative control.** In the 6 battles where the screen excluded nothing, references and descriptors are identical.
- **Corner descriptors.** These are the battles where laps were excluded ([table](results/position/m07_corner_deltas.csv)).
  - **Measured quantities do not move.** Minimum-speed differences are unchanged in every battle.
  - **Registration-dependent quantities move:**
    - zone boundaries by up to 50 m;
    - braking-onset station differences by up to 5.6 m;
    - full-throttle station differences by up to 6.6 m;
    - approach and exit speed differences by up to 1.1 and 4.6 km/h;
    - the model zone-time estimate (always unresolved under M07's rules) by up to 57 ms.
  - **Verdicts.** **1 of 864** corner verdicts changed: Marina Bay battle C, zone T8 exit speed, from "method-dependent" to "A higher".
- **Conclusion.** The screen is not neutral when it excludes laps. It changes the reference, and so the registered stations of both compared laps.

## 5. Hockenheim 2019 under the M08 methods

The M07 result stays as published: all three battles rejected. With the M08 screen (development diagnostic, gate P3):

| Battle | M07 (published) | M08 screen | Reference | Calibration laps excluded |
|---|---|---|---|---|
| A, HAM vs VER | rejected | limited (telemetry gaps) | 4,570.6 m | 29 of 77 |
| B, PER vs GIO | rejected | limited (partial coverage) | 4,570.6 m | 26 of 74 |
| C, KVY vs NOR | rejected | **complete** | 4,570.6 m | 21 of 72 |

**P3: PASS.** All three references pass the 2 % check, with a ratio of 1.008 to the median calibration path and 4,570.6 m against a published 4,574 m.

The leave-one-lap-out study ([M08-05](figures/m08_05_hockenheim_influence.png)) shows why removing two laps in M07 worked as a targeted fix but is not a general rule. On the battle A calibration set, the full reference measures 5,068.8 m. Two laps dominate the distortion. Removing **KUB lap 10** alone shortens the reference by 485 m, and removing **HUL lap 5** alone by 450 m. Most other laps, flagged or not, change it by about 107 m or less when removed one at a time.

This is why M07's removal of those two laps restored 4,573 m. The general screen cannot know in advance which two laps matter, so it removes all 29 laps of the set that fail its rules and keeps 48. The fault is common in this session (33 of 97 eligible laps flagged), so its retention cost is large.

Hockenheim was the diagnostic case that motivated the screen, so this is not evidence that the screen generalises. That evidence is the planted-fault study and the prospective sessions.

## 6. Timing integrity: the R0 question

### 6.1 Where a label can travel: the source audit

I traced the path from the raw TimingData messages through FastF1 3.9.2 to the APEX predictors, eligibility, folds and scores. The key FastF1 behaviour is now tested by executing FastF1's own parser on synthetic message streams ([`tests/integrity/test_fastf1_pathways.py`](../../../tests/integrity/test_fastf1_pathways.py)):

- **Lap end.** For complete inputs, the parser takes the earliest of four candidates: the lap-count message, the S3 receipt, the S2 receipt + S3T, and the S1 receipt + S2T + S3T. Receipt assignment, missing values, integrity guards and chaining can change this. Ends are chained through LapTime in both directions.
- **Shared pathway.** When the S1 candidate wins, a provider error in the sector values moves the lap end and the label together.
- **In the fixture, the shared pathway is sign-asymmetric (executed test).**
  - The *negative* error made the S1 candidate earliest, so the end moved by e and the label with it.
  - The *positive* error pushed that candidate later than the forward chain (previous end + LapTime), which then won. The end stayed where it was, and only the label moved.
- **Backward chaining (executed test).** A lap's start is the previous lap's end, and an earlier end moves the previous end too. A lap's start anchor can therefore carry the **neighbouring** lap's label error.
- **Selection.**
  - A sector sum that exceeds LapTime makes FastF1 drop the LapTime (executed test).
  - A sector sum that no longer matches LapTime fails FastF1's IsAccurate checks, so the lap can leave both calibration and scoring.
  - A lap time of 150 s or more is accepted at receipt only while the sector sum matches (executed test).

**Audited pathway table.**
- Rows marked *executed* are demonstrated by fixtures in `test_fastf1_pathways.py`. The others are exercised end to end by the counterfactual pipeline or, where stated, not isolated.
- Rows 23 to 27, and the reclassification of rows 12 and 22, were added after the second independent review found them missing. The audit is therefore **not shown to be complete**, which is condition (a) of §6.6.

| # | Stage (FastF1 3.9.2 or APEX) | Reads sector values or interior receipt times? | Reaches | Class | Tested by |
|---|---|---|---|---|---|
| 1 | `_api._laps_data_driver`: S1ST, S2ST set to the receipt time of the S1/S2 message | interior receipt times | labels | label construction | physical (LC2) |
| 2 | same, `LastLapTime` above 150 s kept only if it equals S1T + S2T + S3T | sector sum | LapTime (long laps only) | selection | s2only; executed |
| 3 | same, LapTime set to NaT when S1T + S2T + S3T > LapTime | sector sum | LapTime, then chain and IsAccurate | selection | s2only; executed |
| 4 | same, a missing sector imputed from LapTime and the other two when it equals the previous lap's value | sector values | sector values | label construction (rare) | not isolated; inside every derivation |
| 5 | same, lap end = earliest of lap-count message, S3 receipt, S2 receipt + S3T, **S1 receipt + S2T + S3T** | **S2T, S3T values; S1/S2 receipt** | **boundary (Time)** | **label-error pathway** | consistent, s2only; executed test |
| 6 | same, an end earlier than the previous end is skipped | derived end | boundary | boundary | consistent |
| 7 | same, backward chain: previous end = end − LapTime when earlier | derived end | **boundary (start of this lap)** | label-error pathway | consistent; executed |
| 8 | same, forward chain and S1ST = previous end + S1T, S2ST = previous end + S1T + S2T when earlier than receipt | sector values + derived end | **labels and boundary** | **shared pathway (label and boundary move together)** | consistent; executed (sign-asymmetric) |
| 9 | `_api._align_laps`: per-driver shift of Time from GapToLeader | derived ends | boundary | boundary | inside every derivation |
| 10 | `core._load_laps_data`: LapStartTime = previous Time; red-flag restart start = PitOutTime | derived ends | boundary | boundary | consistent |
| 11 | `core._check_lap_accuracy`: IsAccurate needs S1T, S2T, S3T present, their sum within 3 ms of LapTime, and Time − previous Time within 3 ms of LapTime | sector values + derived ends | **IsAccurate flag** | **selection pathway** | consistent, s2only |
| 12 | `core._set_laps_deleted_from_rcm` | LapTime, which a sector-sum error can null (row 3) | Deleted, then eligibility | selection (indirect) | not isolated |
| 13 | `Laps.split_qualifying_sessions` | LapStartTime | Q1/Q2/Q3 part | boundary (covariate only) | inside derivation |
| 14 | `Lap.get_car_data / get_pos_data` (pad, capped at ±6 s by APEX) | LapStartTime, Time | **telemetry window of the predictor** | boundary | consistent (raw inputs compared) |
| 15 | APEX `labels()`: label = S2ST − S1ST, available only within 1 ms of S2T | derived S1ST, S2ST, S2T | label and its availability | label construction + selection | consistent (label control), s2only |
| 16 | APEX `mask_interior` | replaces the five interior fields **after** 1–14 | predictive table | does not undo 5–14 | all modes |
| 17 | APEX predictive eligibility (`is_accurate`, start/finish proximity) | IsAccurate (11), boundaries | cohort | **selection pathway** | consistent, s2only (cohort changes) |
| 18 | APEX calibration branch: other teams' S1ST/S2ST as line anchors; their start/finish rotate the reference | other laps' labels and boundaries | fold reference, line stations | calibration pathway (not the target's own label) | cf_full vs cf_target |
| 19 | APEX fold seed rule (raw path between start and finish) | other laps' boundaries | fold reference | calibration pathway | cf_full |
| 20 | K0: C trajectory seeded at the lap start; telemetry window | target boundary | prediction | boundary | consistent (β) |
| 21 | D: K0 plus linear correction through the start and finish anchors | target boundary | prediction | boundary | consistent (β) |
| 22 | R-fail: a failed lap scored at 2 × D's largest error | D's errors, which are scored against the labels | every method's scored error | **scoring pathway** (the label enters every failed lap's penalty) | not isolated; contamination diagnostic only |
| 23 | S1 or S2 receipt-time changes alone, including changes that cross the message-to-lap assignment boundary | interior receipt times | boundaries, labels | label-error and boundary pathway | not isolated (physical mode moves a receipt time only together with the values) |
| 24 | S3T value errors and S3 receipt changes | S3T, S3 receipt | two end candidates | boundary pathway | not isolated |
| 25 | missing, repeated or late sector writes; imputation from the previous lap; pseudo-outlap removal and renumbering; terminal-lap retention and the PitInTime fallback | sector values and receipts | laps, boundaries, labels | construction and selection | not isolated |
| 26 | `_align_laps` GapToLeader offsets; red-flag restart and pit-out start overrides | derived ends | boundaries | boundary pathway | inside every derivation, not isolated |
| 27 | chaining across several laps (previous, next and more distant laps) | derived ends | neighbouring boundaries | label-error pathway | backward movement from a later lap executed; longer chains not isolated |

### 6.2 Counterfactual design

The counterfactual design is in protocol §6.2–6.5, with the corrections of amendment A2.
- **Rewriting.** I rewrite the raw stream and match each complete S1/S2 message pair to its FastF1 lap. The matching is heuristic (by value and time window) and is checked against the values each lap retains. Each lap gets an independent error from {±20, ±50, ±150} ms, and FastF1 re-derives everything with its own code.
- **Modes:**
  - consistent: S1T − e, S2T + e, receipt times fixed. This is the pathway M06's review named;
  - s2only: inconsistent;
  - physical: a corrected version of M06's LC, with per-lap shifts;
  - identity: the machinery control.
- **Conditions:**
  - target-lap pathway only: counterfactual target, standard folds;
  - full pipeline: the folds rebuilt from counterfactual calibration laps;
  - from A2 onward, calibration pathway only.
- **Statistic:** the absorption slope β, the fitted OLS slope of the prediction change on the applied error. 0 means no fitted signed linear association; 1 means complete absorption. It has a circuit-cluster CI and is judged against the frozen limit |β| ≤ 0.05. A response that depends on |e| or on the sign of e can have β ≈ 0.

The M06 LC defects are addressed as follows:
- pairing is by FastF1 lap, with retained-value provenance checked per lap. The kept S1T and S2T must change exactly as applied. This does not identify the final message writer or rule out a lap renumbering;
- the controls compare keyed predictions within the evaluated cohort, and since A3 they also require raw-input and key-set equality;
- per-lap errors replace a common shift;
- folds and predictions are rebuilt and re-run.

### 6.3 Results on the development panel

**Inside FastF1** ([M08-06](figures/m08_06_r0_pathways.png), [table](results/r0/pathways.csv)). With consistent label errors on M06's 12 development circuits:
- the label moved by exactly the applied error on 100 % of paired laps where it stayed available;
- the retained-value provenance check passed on every paired lap;
- the derived lap end moved on 42 to 79 % of laps, and the start on 42 to 80 %, through candidate selection and chaining. Which candidate won was not logged;
- no lap changed its IsAccurate flag or left the scored cohort;
- the line-only boundaries were identical in every session.

**The identity control** is exact on all 12 development circuits and all 5 prospective circuits. Each one met every part of the A3 rule:
- both counterfactual conditions present with unique keys;
- keyed crossings and failure strings equal to the standard branch;
- raw predictor inputs identical on every evaluated lap;
- predictive key sets equal;
- line-only boundaries identical.

The nine development identity runs made before A2 lacked the key-set record. Identity mode alone was re-run on them under A3, and the earlier outputs are kept. Identity rebuilds no folds, so the fold-rebuild machinery is exercised only by the counterfactual modes themselves.

**Absorption** ([M08-07](figures/m08_07_r0_absorption.png), [M08-08](figures/m08_08_r0_absorption_forest.png), [pooled](results/r0/absorption_pooled.csv), [per session](results/r0/absorption_by_session.csv)), consistent errors, pooled over 12 circuits:

| Method | Target-lap pathway β [95 % CI] | Full pipeline β [95 % CI] | Predictions moved > 1 ms (full) | 95th percentile \|Δ\| (full) |
|---|---|---|---|---|
| K0 | −0.000003 [−0.000010, +0.000005] (max \|Δ\| 0.21 ms) | −0.008 [−0.014, −0.003] | 93 % | 22.5 ms |
| D | −0.005 [−0.037, +0.040] | −0.013 [−0.047, +0.032] | 93 % | 49.7 ms |
| K0-LO | 0 (exact) | −0.008 [−0.014, −0.003] | 93 % | 22.5 ms |
| D-LO | 0 (exact) | −0.008 [−0.012, −0.006] | 91 % | 17.1 ms |
| *Positive control D-all (S1 and S2 anchors)* | *1.000* | *1.000* | | |
| *Positive control D-leak (label in the end anchor)* | *0.418 [0.238, 0.622]* | *0.417 [0.235, 0.616]* | | |
| *Planted K0 + 0.05 e* | *0.050* | *0.042 [0.036, 0.047]* | | |

- **The D-leak control is implemented in two versions.** The nine development runs made before A2 centred its leaked anchor on each condition's own median. The three later development runs and all prospective runs centre it on the standard median. It is detected under both versions, and the pooled development value mixes them.
- **K0 barely responds to its own lap's label error.** With ordinary folds fixed, its prediction moves by at most 0.21 ms, even though the lap's start moves on about half the laps. This is consistent with K0 timing the lines from the lap's own telemetry rather than from its boundaries.
- **D responds.**
  - D moves by more than 1 ms on 53 % of laps through the target pathway alone, with a 95th percentile of 52 ms and a maximum of 432 ms. The movement is not proportional to the error, so β stays near 0.
  - Its sign-group ratios, the mean change over the mean error within each sign (+0.005 for positive errors, −0.028 for negative), are diagnostics, not within-sign fits. They are consistent with the asymmetry seen in the FastF1 fixture.
  - This is exactly the kind of response the proportional limit cannot see (§11).
  - **Per circuit, D is not inside the limit** ([M08-08](figures/m08_08_r0_absorption_forest.png)).
    - Its per-session β lies outside ±0.05 at Portimão (+0.18 target, +0.17 full) and Paul Ricard (−0.15, −0.17), with CIs that exclude the band, and at Sochi in the full pipeline (−0.056).
    - Its CI leaves the band in at least one condition on 7 of 12 development circuits and on 2 of 5 prospective circuits (Nürburgring, Imola).
    - D's small pooled slope, which meets the frozen pooled criterion, coexists with large circuit-specific slopes of opposite sign.
    - For D, the honest reading is that **circuit-specific label absorption of up to about 0.2 is present and is not explained**.
  - K0 and K0-LO stay inside ±0.05 on every circuit in both conditions. D-LO touches the edge once (Sakhir 2020, full pipeline, lower bound −0.051).
- **The full pipeline moves every method by an RMS of 11 to 28 ms.**
  - For K0, the target-lap change is at most 0.21 ms, so this movement comes almost entirely from the rebuilt folds.
  - The calibration-only condition shows the same size where it exists. It covers only the three development circuits run after amendment A2, and all five prospective circuits; the other nine development circuits lack that isolation.
- **Contamination of the scores** ([table](results/r0/scoring_contamination.csv); a diagnostic, not a gate).
  - It scores each method's own successful laps against counterfactual labels, so predictions, labels and success sets change together.
  - Counterfactual RMS ranges from 97 to 164 ms across the four methods; the label error alone has an RMS of about 92 ms.
  - The mean K0−D contrast over the development circuits moves from −8.1 to −6.7 ms. It changes sign on Sakhir 2020 and Singapore 2026, both within ±5 ms of zero, and grows in magnitude on three circuits.
  - R-fail penalties and cohort changes are not recomputed, so this table does not bound contamination of the M06 method contrast.

**Other modes** (development, Sochi 2020, Portimão 2021, Suzuka 2025 and Baku 2026):
- **physical** (the corrected LC: S1T + e, S2T − e, the S1 message e later), on all four circuits (528 scored laps):
  - the S1 session time and the label moved exactly as applied on every paired lap;
  - the lap end never moved;
  - the line-only boundaries and the raw predictor inputs were identical.
  - Every method's target-lap β is exactly 0. In the full pipeline, β rounds to 0.000 for every method, with CIs inside [−0.006, +0.006].
  - The positive controls respond: D-all −1.000 (the label moves by −e), D-leak −0.62 [−0.91, −0.29], planted λ = 0.05 recovered as 0.050 [0.045, 0.056].
  - In this mode the S1 receipt shift (+e) and the S2T change (−e) cancel in the S1-derived end candidate when the lap assignment is unchanged. That is the design: a physically consistent per-lap timing shift. In the four runs the labels moved, no boundary moved by more than the 1 ms check, and the raw predictor inputs were identical. The mode does not isolate receipt-time effects (audit row 23). M06's common-shift LC could not show even this, because a common shift cancels.
- **s2only** (an inconsistent error in S2T only, on every paired lap):
  - On all four circuits the scored cohort fell from 80–180 laps to 0, and the calibration pool to 0, so the counterfactual folds could not be built.
  - The [transition table](results/r0/s2only_transitions.csv) shows where laps left (corrected under A3; the first version of this report said FastF1 dropped LapTime on every perturbed lap, which the records contradict):
    - **positive S2 errors** (sector sum above LapTime): FastF1 dropped LapTime on most laps (kept on 16 to 20 of 86 to 160 per circuit). The label was usually lost too, but six laps across the four circuits kept a label without a LapTime;
    - **negative S2 errors**: LapTime and the label were kept on nearly every lap (67 of 71, 127 of 127, 81 of 81, 144 of 144);
    - **both signs**: IsAccurate failed on every perturbed lap (0 kept), so no lap stayed in the scored cohort;
    - **calibration pool** (session totals, not split by sign): Sochi 80 → 0, Portimão 180 → 0, Suzuka 100 → 0, Baku 169 → 0.
  - With errors on every lap this intervention empties the cohort. It does not show that sparse or smaller inconsistent errors would remove laps without biasing anything.
  - The real rate of such errors is unknown.

### 6.4 Results on the prospective sessions

The identity and consistent counterfactuals ran once on each prospective session after its frozen run, with the runner as corrected in amendment A2. That runner adds the calibration-only condition ([table](results/r0/absorption_pooled.csv), panel "prospective").

- **Coverage: 5 of 6 sessions.** COTA 2018 could not be counterfactualised. Its frozen fold build fails (amendment A1), so there is no standard pipeline whose label pathway could be tested. This is the gap in condition (c) of §6.6.
- **Controls on the five sessions:**
  - identity: keyed predictions and failures equal in both conditions, raw predictor inputs identical, key sets equal;
  - labels moved as applied;
  - line-only boundaries identical;
  - D-all 1.000;
  - planted λ = 0.05 detected (full-pipeline CI [0.035, 0.057]).
- **D-leak** gives β = 0.39 [0.25, 0.55]: the deliberately leaky implementation is caught.

| Method (consistent errors, 5 circuits, 690 to 691 laps) | Target-lap pathway β [95 % CI] | Full pipeline β [95 % CI] | Calibration only β [95 % CI] |
|---|---|---|---|
| K0 | +0.000008 [+0.000003, +0.000014] | −0.002 [−0.015, +0.007] | −0.002 [−0.015, +0.007] |
| D | −0.008 [−0.025, +0.005] | −0.011 [−0.037, +0.006] | −0.003 [−0.015, +0.006] |
| K0-LO | 0 (exact) | −0.002 [−0.015, +0.007] | −0.002 [−0.015, +0.007] |
| D-LO | 0 (exact) | −0.003 [−0.016, +0.006] | −0.003 [−0.016, +0.006] |

Every method lies within |β| ≤ 0.05 with its whole CI, in every condition, on the five sessions.

The calibration-only rows show where the full-pipeline movement comes from. On these five circuits, K0's full-pipeline and calibration-only results agree to 0.1 ms, so nearly all of K0's movement comes from the rebuilt folds. That movement has an RMS of 20 ms and a maximum of 117 ms. K0's full-pipeline slope on the lap's own error is −0.0016, with a 95 % CI spanning zero.

### 6.5 R0 verdict

Under the pre-registered rule (protocol §6.6):

| Condition | K0 | D | K0-LO | D-LO |
|---|---|---|---|---|
| (a) every pathway classified by the source audit | **not met**: the review found routes missing (§6.1 rows 12 and 22–27, added afterwards); completeness not shown | not met | not met | not met |
| (b) development β inside ±0.05, target and full, with §6.5 | met (pooled; every panel session in every estimate; identity complete since A3) | met (pooled only; not per circuit) | met | met |
| (c) the same on the six prospective sessions | not met: 5 of 6 (COTA not testable) | not met | not met | not met |
| (d) selection pathway measured and reported | met | met | met | met |
| (e) the independent review finds no unresolved pathway | not met (§8) | not met | not met | not met |
| **Verdict** | **NOT RESOLVED** | **NOT RESOLVED** | **NOT RESOLVED** | **NOT RESOLVED** |

**Missing evidence, exactly:**
1. A counterfactual on COTA 2018, which needs a standard fold build that the frozen pipeline cannot produce there.
2. A complete source audit, and isolated tests of the routes in §6.1 rows 12 and 22–27:
   - receipt-only S1 and S2 changes, including assignment-boundary crossings;
   - S3T and S3-receipt errors;
   - missing, repeated, late or imputed sector writes, outlap and terminal-lap handling;
   - `_align_laps` offsets, red-flag restart and pit-out starts;
   - deletion matching after a LapTime change;
   - multi-lap chaining;
   - the R-fail scoring pathway.
3. A calibration-only condition on the nine development circuits run before A2.
4. A magnitude-, sign- and circuit-specific bound for D's response, which a pooled linear slope cannot provide.

Meeting (c) alone would still leave (a) and (e) open, so even then the verdict would not be RESOLVED.

**What the evidence does establish:**
- **The pooled linear pathway.** For a consistent provider error in the sector values with fixed receipt times, every method's pooled fitted absorption slope has its CI inside ±0.05 (12 development circuits; 5 prospective circuits). For K0 and K0-LO this also holds on every single circuit. For D it does not: Portimão about +0.18 and Paul Ricard about −0.16.
- **K0 and the line-only methods.** With ordinary folds fixed, K0's prediction changes by at most 0.21 ms, and K0-LO and D-LO do not change at all.
- **D does respond.** Its predictions move by tens to hundreds of milliseconds through the boundary pathway, but without tracking the error proportionally. The fitted slope measures only signed linear association under the tested perturbation. A pooled β near 0 does not show that D is unaffected.

**What R0 means for M06.** These results do not bound contamination of M06's method contrast ("K0 beats frozen D by 7.8 ms on common-success laps"). Pooled linear absorption is small, but D's circuit-specific absorption, its non-proportional movement, and the selection and scoring pathways could each move that contrast by milliseconds, in either direction.

As the protocol requires, M08 does not release or open M06's protected panel whatever the verdict. M06's frozen documents and K0's development status are unchanged.

## 7. Prospective evaluation of the frozen methods

Each prospective session was evaluated once under the frozen method definitions, and COTA was re-run once under A1 after its first run stopped at the fold failure ([M08-09](figures/m08_09_prospective_circuits.png), [M08-10](figures/m08_10_prospective_distributions.png); [session table](results/prospective/session_table.csv), [gates](results/prospective/gates.csv)). The error is the withheld S1→S2 duration error, in ms. R-fail is M06's frozen rule, applied separately to the original-fold and screened-fold families (amendment A2).

**Per circuit, RMS with R-fail (ms):**

| Circuit | Laps | D | K0 | D-LO | K0-LO | D-scr | K0-scr |
|---|---|---|---|---|---|---|---|
| COTA 2018 | 97 | all failed (FoldError) | all failed | all failed | all failed | 1,680 | 1,535 |
| Nürburgring 2020 | 128 | 91.8 | 90.6 | 142.1 | 90.6 | 91.8 | 90.6 |
| Istanbul 2021 | 140 | 59.6 | 85.8 | 79.8 | 85.8 | 59.6 | 85.8 |
| Imola 2022 | 134 | 87.2 | 76.1 | 90.7 | 76.1 | 87.2 | 76.1 |
| Miami 2022 | 142 | 72.6 | 61.1 | 73.1 | 61.1 | 72.6 | 61.1 |
| Losail 2025 | 147 | 72.1 | 64.0 | 82.4 | 64.0 | 72.1 | 64.0 |
| **Circuit-weighted** (5 circuits; screened 6) | | 76.7 | 75.5 | 93.6 | 75.5 | 344.0 | 318.8 |

### 7.1 Does K0's M06 advantage replicate? (T1, T1c)

- **T1, all laps with R-fail: INCONCLUSIVE.**
  - K0 is lower on 4 of the 5 evaluable circuits.
  - Mean difference −1.2 ms, 95 % circuit-bootstrap CI [−10.7, +13.2] ms.
  - The frozen PASS rule needs the CI entirely below 0 and K0 lower on at least 5 circuits.
- **What drives the result.** One circuit reverses it.
  - At Istanbul, K0's RMS is 85.8 ms against D's 59.6 ms. The median absolute errors are similar (K0 14.0 ms, D 12.6 ms), but one K0 lap carries an 882 ms error.
  - That lap (BOT lap 9) is also D's only failed lap. Under R-fail it is scored for D at 509 ms (twice D's largest error at Istanbul), less than K0's 882 ms, and it is absent from T1c.
  - Leaving Istanbul out gives a mean of −8.0 ms.
- **T1c, laps where both succeed: INCONCLUSIVE.**
  - K0 is lower on 4 of 5 circuits, by −6.2 ms, with a CI of [−10.7, −1.6] ms entirely below 0.
  - It misses PASS only on the sign count: Istanbul is +1.2 ms.
  - The point estimate has the same direction as, and a similar magnitude to, M06's development result (K0 better by 7.8 ms on common-success laps). It is not a pass under the frozen rule. With five circuits, a 4 of 5 sign count has a two-sided sign-test p of 0.375.
- **COTA** contributes no circuit to T1, T1c or T2. Its original folds failed (amendment A1), so every original-fold method failed every lap, and R-fail removes laps that every method failed.

### 7.2 Line-only boundaries (T2)

- **K0: PASS.** With boundaries re-derived without the target lap's S1 or S2 messages (K0-LO), K0's circuit RMS changes by at most 0.009 ms. This is the tested substitution only: the line-only derivation still uses S3, LapTime, the ordinary calibration stations and the ordinary flags.
- **D: PASS.** D-LO's RMS is higher than D's on 5 of 5 circuits, by 0.5 to 50 ms. D is sensitive to that substitution.

**T2: PASS** on both clauses.

### 7.3 Uncertainty band (T3) and level (T4)

- **T3: not evaluable on the full panel; inside the range on the five evaluable circuits (corrected under A3).**
  - The frozen F2 band (|e| ≤ 2σ, failed laps entering at their R-fail penalty error) covers 0.955 of K0's errors, circuit-weighted: Nürburgring 122/128, Istanbul 136/140, Imola 127/134, Miami 136/142, Losail 139/147 ([M08-11](figures/m08_11_band_coverage.png)).
  - M06 reported 0.948 on development data.
  - **Original analysis:** 0.954, using 1.96σ in place of F2's 2σ.
  - **COTA.** Frozen R-fail removes its laps, because every original-fold method failed them, so it contributes no laps, as for T1. The frozen text does not say how T3 treats a whole failed circuit. Counting COTA's 97 failures as uncovered gives 0.796 over six sessions, which would FAIL. The full-panel gate is therefore not evaluable, and the five-circuit result is a conditional estimate.
- **T4, orientation only (no gate).** K0's per-circuit RMS is 3.5 to 5.1 times M06's B50 checkpoint benchmark of 17.68 ms. No corner claim follows.

### 7.4 The position screen on new circuits (P4, P5, P6)

- **P4 retention: PASS as a panel gate (at least 5 of 6 sessions within 5 %), with a large retention loss at COTA.** The screen excluded nothing in 5 of 6 sessions. At COTA 2018 its worst fold excluded 47.6 % of its calibration laps (39 of 82). Across folds it kept 487 of 873 fold memberships, and 43 of 97 distinct laps are flagged in the session. As the protocol requires, this was examined and reported, never re-screened ([M08-12](figures/m08_12_failures_and_retention.png)).
- **P5 no harm: identical (uninformative) on five sessions; not evaluable at COTA.** On the five circuits where both references exist, the screen excluded nothing, and screened and original results are observed to be identical (0.000 ms, CI [0.000, 0.000]). Where the screen acted, at COTA, no original reference exists, so harm cannot be evaluated.
- **P6 fold failures: PASS.** At COTA, 8 of 10 original folds broke the 1 % length rule (6,801 to 9,754 m against a published 5,513 m). With the screen, 0 of 10 broke it, and every screened fold measured 5,508.7 to 5,508.8 m. The other sessions had no failure either way. Passing the consistency check does not verify that each station is correctly placed.

### 7.5 COTA 2018: a repaired reference is not a repaired lap

At COTA, 43 of 97 eligible laps fail the anchor or kinematic test, the same tests that flag the Hockenheim laps. Whether the cause is the same is not shown. The screened folds pass the consistency check, but the scored laps are still registered from their own positions ([table](results/prospective/target_lap_faults.csv); an exploratory diagnostic added after the results were seen, not a gate).

| Screened folds | Target lap unflagged (54 laps) | Target lap flagged (43 laps) |
|---|---|---|
| K0-scr: median \|e\|, 90th percentile, laps above 200 ms | 62.6 ms, 153 ms, 4 | 59.7 ms, 2,026 ms, 9 |
| D-scr: median \|e\|, 90th percentile, laps above 200 ms | 65.6 ms, 164 ms, 4 | 964 ms, 3,087 ms, 40 |

- **Even on unflagged target laps, COTA's errors are larger than elsewhere.**
  - COTA: K0-scr median 62.6 ms, 90th percentile 153 ms.
  - Elsewhere: K0 median 13.7 to 32.3 ms, 90th percentile 42 to 90 ms.
  - The screened reference removes the fold failure, but it does not bring COTA to the other circuits' accuracy. The cause of the remaining discrepancy is unresolved.
- **On flagged target laps, D is wrong by about a second on most laps.** Its start and finish anchors are read from the lap's own positions. K0 keeps a similar median but has a heavy tail.
- **Four unflagged laps also exceed 200 ms** for each method, producing an RMS of about 0.8 s.
- **Conclusion.** The screen addresses the reference, not the scored lap. Recommendation 2 (§12) follows directly.

### 7.6 What the prospective evidence supports

- **K0 against D.** K0's RMS was lower on four of five new circuits, and lower on laps both methods complete. The advantage is not established under the frozen rule, because one circuit reverses it.
- **Calibration.** The frozen F2 band covered 0.955 of K0's errors on the five circuits with working original folds. That says nothing about a circuit where the original pipeline fails.
- **The line-only substitution.** It changed K0's circuit RMS by at most 0.009 ms and raised D's on all five circuits.
- **The screen.** It changed nothing on the five sessions where it flagged no laps. On the one session where it acted, the folds then passed their consistency check. That session also shows its limits: the scored laps are not repaired, and accuracy stays well below the other circuits'.
- **Status.** All of this is prospective development evidence on six circuits. It is not validation on M06's protected panel.

## 8. Independent review

**Scope.** An independent, read-only technical review examined the code, the statistics, the published tables and the claims in three rounds: before any prospective result was examined, after the results, and as a closure check of the corrections. The reviewer was asked to challenge the work and to recompute key numbers independently.

**What the review reproduced.** From the published tables and the saved runs, the reviewer independently reproduced:
- the pooled absorption slopes for K0 and D on both panels, to within 3.3 × 10⁻¹³;
- T1, T1c, T2, P4, P5, P6;
- T3 on both denominators (0.955 and 0.796);
- the 17 identity checks;
- the s2only transitions;
- all 43 manifest hashes.

**Findings that changed the work.**
- **Before the results (amendment A2):** nine implementation defects in the analysis and runners, fixed before any prospective result was examined.
- **After the results (amendment A3):**
  - the T3 band multiplier, and its F2 failure rule;
  - incomplete identity evidence;
  - a wrong description of the s2only mechanism;
  - routes missing from the source audit;
  - a fold-cache window;
  - input validation (duplicate sessions, duplicate survey keys, empty or non-finite G2 tables);
  - overstated claims in all three documents.

  Each was fixed test-first or corrected in the text, and every affected result is listed before and after in protocol A3.
- **Gate dispositions.** The review held that T3, G2 and G4 should be judged by their literal frozen wording. §10 does so: T3 is not evaluable on the full panel, and G2 and G4 fall short of "exactly" and "byte-identical", with the measured agreement stated beside each.

**What the review left open**, all disclosed in §11 and §12:
- R0 conditions (a) and (e);
- the frozen preparation code's fold-cache window;
- message-level attribution: matching uses retained values and receipt windows, so the final message writer and lap renumbering are not identified;
- identity under a fold rebuild;
- seed and pool-membership turnover on the nine development runs made before A2;
- the R-fail scoring pathway;
- per-circuit sufficient statistics for an independent refit from the published tables alone;
- the outstanding reserve re-evaluation (§10 of the protocol).

**Final status from the review.**
- **R0:** NOT RESOLVED for K0, D, K0-LO and D-LO.
- **Closure:** not confirmed at the last round. Its blocking items were the gate wording for T3, G2 and G4, and the fold-cache window. The wording is corrected above. The fold-cache window can only be closed by changing frozen code, so it remains open and disclosed.
- No further review round was run after these final corrections.

## 9. Verification and regression

| Check | Evidence | Result |
|---|---|---|
| Full test suite (G1) | `python -m pytest -q` on the final tree | 591 passed (11 min 38 s locally); cache-dependent tests skip in CI |
| Lint (G1) | `python -m ruff check .` | all checks passed |
| M08 unit tests | `tests/integrity/` (position screens, planted faults, timing counterfactual, FastF1 parser fixtures, analysis regressions) and `tests/comparison/test_cmp_position_screen.py` | included in the suite |
| Runner reproduces M06 (G2) | `scripts/m08_g2_check.py`: Sochi 2020 dry run against M06's published per-lap scores | 160 rows, unique keys, no NaN mismatch, maximum difference 2.8 × 10⁻¹⁴ ms (not bit-exact) |
| M07 statuses (G3) | 21 battles in 7 sessions re-run without the screen | 21 of 21 published statuses |
| M07 default records (G4) | Suzuka 2025 default path at `a20fe46` and on this branch, same machine and cache | 78 of 80 files byte-identical; the other 2 differ only in timestamp, commit, branch, runtime and that run record's hash |
| Frozen code identity | SHA-256 of every method file listed in `protocol.sha256`, against the files at the end | all method and M06 files unchanged; only the runners and analysers changed (A1, A2, A3) |
| Frozen protocol | the v1.0 text in commit `0b4baab` | hash `b6c59da5…` matches; amendments appended only (no deleted line) |
| M06 F2 freeze | `F2.sha256` | OK, untouched |
| Protected data | firewall on every request; FastF1 cache and HTTP cache searched for protected events | no protected session folder, and no live-timing path for Monza, Hungaroring, Spa, Monaco or Interlagos among the 298 cached responses |
| Identity control (R0) | complete keyed tables, raw inputs, key sets, line-only, on 17 sessions | exact everywhere |
| Analysis reproducibility | prospective and R0 analyses each run twice on the same inputs (seeded bootstraps) | byte-identical `gates.csv`, `summary.json`, `absorption_pooled.csv` and `verdicts.csv` |
| Figures against tables | every number in the figure captions checked against the published tables; figures re-rendered after A3 | consistent |
| Provenance | `results/MANIFEST.json`: SHA-256, source path and row count of 43 published files | complete |
| GitHub CI (G5) | the pushed commit on `feat/m08-timing-integrity` | commit `d1b39cf`: success, Ruff clean, 581 passed and 10 skipped (cache-dependent) ([run](https://github.com/seanthengineer/project-apex/actions/runs/46654193757)); the documentation-only follow-up commit is checked the same way |

**What these checks establish.** The software does what the protocol says, reproduces the frozen M06 scores and the published M07 records, and the published numbers trace to their inputs. They establish **software verification**, not research acceptance or validation (§10).

## 10. Scientific acceptance

Each gate is judged by its frozen rule (protocol §5.2, §6.5–6.6, §7.3, §8), and the frozen verdict words are kept:
- **INCONCLUSIVE** is a frozen outcome that is neither PASS nor FAIL;
- **NOT EVALUABLE** means the evidence a rule needs does not exist.

No threshold was changed after any result was seen.

| Gate | Evidence type | Frozen criterion (short) | Result | Verdict |
|---|---|---|---|---|
| P1 detection | planted, development | sensitivity ≥ 0.95 at ≥ 100 m, every type; false flags ≤ 1 % | 1.00 every tested type; 0 of 41,760 screenings of non-injected, pre-screened laps | **PASS** (within the planted design) |
| P2 impact | planted, development | screen within 5 m in ≥ 95 %; original outside 5 m in ≥ 50 % | 24 of 24; 23 of 24 | **PASS** |
| P3 Hockenheim | development diagnostic | all three M07 battles pass the 2 % check with the screen | 3 of 3 (ratio 1.008) | **PASS** (diagnostic only) |
| P4 retention | prospective | ≤ 5 % excluded in ≥ 5 of 6 sessions | 5 of 6 at 0 %; COTA worst fold 47.6 % excluded, reported | **PASS** (panel rule; large loss at COTA) |
| P5 no harm | prospective | screened − original within ±2 ms, CI inside ±5 ms | five sessions: observed identical (0.000 ms); COTA: no original reference | **NOT EVALUABLE** (frozen wording "identical (uninformative)" on five; harm not evaluable where the screen acted) |
| P6 failures | prospective | fold failures with the screen ≤ without | COTA 0 against 8; others 0 against 0 | **PASS** |
| R0 (a) | source audit | every pathway classified | the review found routes missing; added afterwards (§6.1 rows 12, 22–27), completeness not shown | **FAIL** (not met) |
| §6.5 validity, development | development counterfactual | identity exact; labels move as applied ≥ 95 %; D-all ≥ 0.90; planted 0.05 detected; line-only identical | all recorded checks satisfied on all 12 circuits under the A3 identity rule (numerical equality after CSV parsing; standard folds reused, so no identity fold rebuild was exercised) | **PASS** on the recorded checks |
| §6.5 validity, prospective | prospective counterfactual | the same | satisfied on 5 of 6; COTA has no run | **NOT EVALUABLE** (5 of 6) |
| R0 (b) | development counterfactual | pooled β CI inside ±0.05, target and full, per method | K0, D, K0-LO, D-LO all inside, every session in every estimate; D outside on single circuits | **PASS** (pooled, all four methods) |
| R0 (c) | prospective counterfactual | the same on the six prospective sessions | inside on 5 of 6; COTA cannot be counterfactualised (FoldError) | **NOT EVALUABLE** (5 of 6 sessions) |
| R0 (d) | development counterfactual | selection pathway measured and reported | s2only: cohort and pool to 0 on all 4 circuits, transitions by sign published; consistent: no cohort change. Pool membership turnover was recorded only on runs after A2 | **PASS** (for the interventions run) |
| R0 (e) | independent review | the review finds no unresolved pathway | across the three recorded review rounds, the review process identified routes the experiments do not isolate (§6.1 rows 12, 22–27) | **FAIL** (not met) |
| **R0 verdict** | rule §6.6 | | (a), (c) and (e) not met | **NOT RESOLVED** for K0, D, K0-LO and D-LO |
| T1 | prospective | CI below 0 and K0 lower on ≥ 5 circuits | −1.2 [−10.7, +13.2] ms; 4 of 5 | **INCONCLUSIVE** |
| T1c | prospective | the same on laps both complete | −6.2 [−10.7, −1.6] ms; 4 of 5 | **INCONCLUSIVE** |
| T2 | prospective | \|K0-LO − K0\| ≤ 0.5 ms every circuit; D-LO above D on ≥ 4 | ≤ 0.009 ms; 5 of 5 | **PASS** |
| T3 | prospective | coverage in [0.90, 0.98] (F2 band, \|e\| ≤ 2σ) | full panel: the frozen rule does not cover a circuit whose original pipeline failed completely. Five evaluable circuits: 0.955, inside the range (0.954 before A3). All six with COTA's failures uncovered: 0.796, outside | **NOT EVALUABLE** (full panel); the five-circuit statistic lies inside the range |
| T4 | prospective | orientation only, no criterion | K0 RMS 3.5–5.1 × B50 | no verdict (orientation only, not a gate) |
| G1 | software | full pytest and Ruff pass | 591 tests pass; Ruff clean | **PASS** |
| G2 | software | runner reproduces M06's published scores (Sochi 2020 dry run) | 160 of 160 lap-method rows, unique keys, maximum difference 2.8 × 10⁻¹⁴ ms (floating point, not bit-exact) | **FAIL as written** (the frozen criterion says "exactly"); numerical agreement to 3 × 10⁻¹⁴ ms |
| G3 | software, development | M07 without the screen reproduces published statuses | 21 of 21 battle statuses | **PASS** |
| G4 | software | `position_screen=False` leaves records byte-identical | Suzuka 2025, default path at the base commit `a20fe46` and on this branch, same machine and cache: 78 of 80 files byte-identical; `session.json` differs only in runtime, and `manifest.json` in timestamp, commit, branch, dirty flag and the hash of `session.json`. Request serialisation tested | **FAIL as written** (byte identity of every record); output parity apart from run metadata |
| G5 | software | GitHub CI passes on the pushed commit | `d1b39cf`: success ([run](https://github.com/seanthengineer/project-apex/actions/runs/46654193757)) | **PASS** |

**Three different statuses, kept separate:**
- **Software verification.**
  - The test suite, Ruff, G3 and CI pass (§9).
  - G2 and G4 do not meet their literal "exactly" and "byte-identical" wording. G2 agrees numerically to 3 × 10⁻¹⁴ ms. G4's Suzuka outputs match except for run metadata.
  - The fold-cache guard narrows but does not close one window in the frozen preparation code.
  - The software is verified to the extent stated, not beyond.
- **Research acceptance.** M08 does **not** meet its research criteria as a whole.
  - **Position integrity.** P1 and P2 pass within the planted design. P3 passes as a diagnostic, P4 passes as a panel rule with a large retention loss at COTA, and P6 passes. P5 provides no evidence about harm, because the screen acted only where no original reference exists.
  - **The prospective comparison.** K0 against D is inconclusive (T1, T1c). T2 passes. T3 is not evaluable on the full panel: its five-circuit coverage of 0.955 is inside the range, and the six-session reading of 0.796 is not.
  - **R0** is not resolved.
- **Independent scientific validation.** None. M06's protected panel was not opened, and the prospective sessions are development evidence.

## 11. Limitations and open questions

**Position integrity**

- **Clean laps have no ground truth.** On real data I cannot prove that a flagged lap was faulty or that an unflagged lap is clean. Sub-threshold faults may escape the combined screen: displacements under about 50 m at the line, or slow drifts under 100 m per window. False-rejection rates are known only for planted faults.
- **The screen addresses the reference, not the scored lap.** A target or battle lap with the same fault is still registered from its own positions. At COTA 2018 this produced errors of seconds on part of the cohort, even after the screened folds passed their consistency check.
- **The consensus raster's assumptions.**
  - It assumes a clean majority, and it can densify across a car-feed gap.
  - The anchor median assumes most laps cross the line on time, with no minimum number of valid voters per endpoint.
  - Robustness is untested when a fold's displaced laps form the majority or control the anchor median. COTA has a large minority of flagged laps, not a majority.
- **Window sampling.** The kinematic window is sampled: a window is judged when it spans 3 to 4 s. Protocol §5.1 says 4 s; this discrepancy was present at the freeze and is recorded in A3.
- **The planted design.**
  - The synthetic time warp is an abrupt onset with half-speed recovery; real displacements may be shaped differently.
  - The reference seed lap is never perturbed, in the planted studies or in the Hockenheim leave-one-lap-out study.
  - The detection bases were pre-screened.
  - So P1 and P2 estimate recovery under these injections only.
- **Retention cost.** At Hockenheim 2019 and COTA 2018 the screen removes a third to almost half of the calibration laps. The reference is then built from the remaining laps. It passes the consistency checks but rests on fewer laps, and the session-level fault itself is not repaired.

**Timing integrity**

- **The absorption limit is weaker than its justification.**
  - |β| ≤ 0.05 bounds a fitted *linear* response, pooled over circuits.
  - A response that depends on the sign or magnitude of an error, which FastF1's `min()` produces in the fixture, can hide behind β ≈ 0 under symmetric errors.
  - So can circuit-specific responses of opposite sign: D absorbs +0.18 at Portimão and −0.16 at Paul Ricard.
  - Sign-group ratios, tails and moved shares are reported as diagnostics, not gates.
  - The planted check shifts the slope by 0.05 on the same rows, so it shows sensitivity to that linear alternative only.
- **Not every pathway is isolated.** §6.1 rows 12 and 22–27 are reachable but not isolated by an experiment.
- **Neighbour contamination.** A lap's start can carry a later lap's error (fixture). Own-lap β does not attribute this, and the joint slope on the previous lap's error is only a diagnostic.
- **The calibration pathway.** Rebuilt folds move predictions by an RMS of about 11–28 ms. The calibration-only condition exists for three development circuits and all five prospective circuits; nine development circuits lack it.
- **Few clusters.** Pooled CIs rest on 3 to 12 circuits. They are percentile intervals of a pooled lap-level slope over circuit resamples, so circuits with more laps or more variable errors carry more weight.
- **The contamination diagnostic** changes predictions, labels and success sets together, without recomputing R-fail. It does not bound contamination of the M06 method contrast.

**Prospective evaluation**

- **Six units, not validation.** Six circuits are six units, and the circuit bootstrap cannot be sharper than that. Prospective development sessions are not validation on M06's protected panel.
- **Two runner versions.** Losail and Miami ran under the runner from before A1. Their fold checks are recomputed from the recorded fold lengths by the same rule, and their scores are unaffected because no `FoldError` occurred.
- **T3 is conditional.** The frozen text does not say how T3 treats a circuit whose original pipeline fails completely. Under frozen R-fail, COTA contributes no laps, giving 0.955 on five circuits. Counting its failures as uncovered gives 0.796 over six.
- **Analyses changed after the results were seen.** A3 corrected the T3 band computation and tightened several analysis rules. The original and corrected five-circuit coverages (0.954 and 0.955) both lie inside the target range. Both are post-evaluation results, and the re-evaluation on an unopened reserve that protocol §10 asks for is outstanding.
- **Turnover records.** Calibration-pool membership and per-fold seed turnover were recorded only for runs made after A2. The nine earlier development runs show equal pool sizes, which does not establish unchanged membership.
- **P5 with failures.** P5 compares each family under its own R-fail penalty. No common-penalty sensitivity exists for a future comparison where the two families fail on different laps. That case did not arise.

**Scope**

- **Sector durations only.** Every timing number is a sector duration. None bounds a corner-level time (M06 §8.5), and no corner-level time difference is resolved.

## 12. Recommendations

1. **Adopt the position screen for circuit references, as an opt-in default for new work.** Keep M07's published default path unchanged. Every screened run should report its retention, and a session whose screen removes more than 5 % of a fold should be treated as a feed-level fault, not a routine exclusion.
2. **Screen target laps as well as calibration laps.** Report a battle or scored lap that fails the anchor or kinematic test as a limitation (for example `position_time_displaced`) and never register it silently. This needs its own frozen rule and prospective test.
3. **Keep R0 open with a precise remaining work list:**
   - receipt-only S1 and S2 interventions;
   - S3-value errors;
   - errors on incomplete pairs;
   - `_align_laps` isolation;
   - a sign- and magnitude-specific absorption bound, pre-registered as a gate rather than a diagnostic;
   - a per-circuit absorption bound, because D's pooled β hides +0.18 at Portimão and −0.16 at Paul Ricard, and an explanation of what differs on those circuits;
   - a calibration-only condition on the full development panel;
   - a fresh independent review.
4. **Do not open M06's protected panel on the strength of M08.** M08 is development evidence. Any release needs a new frozen amendment, a resolved R0 and an explicit owner decision.
5. **Treat COTA 2018 as a new diagnostic case.** It is the first session where the frozen M06 fold builder fails outright. It should enter the development set for the next method change, and no longer count as prospective evidence.
6. **Pre-register how every gate treats a circuit whose original pipeline fails completely.** T3's verdict depends on that reading (0.955 on five circuits against 0.796 on six), and the frozen text did not settle it.
7. **For corner-level claims, the binding constraint is still registration accuracy inside a sector.** M08 removes a reference failure mode and measures the label pathway, but it adds no corner-level evidence.

## 13. Reproduction and provenance

All commands run from the repository root with the Python 3.13 `.venv`.

**Environment:**
- FastF1 3.9.2, numpy 2.5.4, pandas 2.3.3, Windows 11.
- No new dependency, and no scipy in `src/`.
- The FastF1 cache (`data/cache/`) and every intermediate (`outputs/generated/m08/`) are git-ignored.

```
# selection and survey (development)
python scripts/m08_select.py
python scripts/m08_position_survey.py
python scripts/m08_reference_experiments.py detect      # planted faults
python scripts/m08_reference_experiments.py impact
python scripts/m08_reference_experiments.py influence   # Hockenheim
python scripts/m08_reference_experiments.py real        # 20 sessions
# M07 with and without the screen
python -m apex.comparison --year <y> --event "<event>" --no-figures [--position-screen]
python scripts/m08_m07_compare.py
# R0 counterfactuals (development panel, then prospective sessions)
python scripts/m08_timing_counterfactual.py <y> "<event>" --modes identity,consistent[,s2only,physical]
python scripts/m08_timing_counterfactual.py <y> "<event>" --modes identity,consistent --std-root outputs/generated/m08/prospective
python scripts/m08_r0_analyse.py
# prospective evaluation (download once with --online; the firewall runs first)
python scripts/m08_prospective.py <y> "<event>" [--online]
python scripts/m08_prospective_analyse.py <session tags>
# figures and published tables
python scripts/m08_figures.py
python scripts/m08_publish_results.py
```

**Seeds:**
- 20261130 for the counterfactual errors and planted faults;
- 20261126 for M06's frozen bootstrap;
- 20261131 and 20261132 for the impact and real-reference draws.

**Provenance:**
- **Result tables** in [`results/`](results/) carry SHA-256 hashes in [`MANIFEST.json`](results/MANIFEST.json). Every prospective session's own gate, fold and manifest files are under `results/prospective/sessions/`.
- **Raw data.** No raw telemetry, cache, `.pkl` or credential is committed.
- **Runtimes (Ryzen 3 7320U, up to seven concurrent processes):**
  - one development counterfactual with its folds rebuilt: 10–25 min;
  - one prospective session: about 20–35 min.

## Corrections after publication

**1 December 2026 (M08A).**
- **Review count.** This report first said the work was "reviewed independently twice", and its R0 (e) row said "both reviews". Both statements conflicted with §8, which records three read-only review rounds: before the prospective results, after them, and as a closure check. The two sentences now refer to the three recorded rounds, through which the review process identified pathways that remained unisolated at closure; rows 23 to 27 were identified in the second round (§6.1). No result, verdict or gate changed.
- **Later evidence.** The M08A amendment ([`../m08a/report.md`](../m08a/report.md)) adds supplementary evidence without changing any M08 verdict.
