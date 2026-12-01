# M08 protocol: timing integrity and prospective evaluation

**Version 1.0. Status: FROZEN on 30 November 2026, before any prospective session was downloaded.** The SHA-256 of this file is recorded in [`protocol.sha256`](protocol.sha256). I never edit the frozen text. Deviations and amendments are appended in §13 with a date and a reason, and never rewrite a rule above them.

**What was known at the freeze.** The position-integrity methods (§5) were designed on the 20 development sessions cached before M08, and their development gates P1 and P2 were computed before this freeze. They are reported as development evidence, not as prospective results. The label-error counterfactual (§6) was implemented and run on development sessions in parallel with the writing of this protocol, but its decision rule, threshold and controls are fixed here before I examined any absorption estimate. No prospective session had been selected for download, downloaded or opened.

## 1. Questions

1. Can I detect and correct unreliable position samples before they distort the circuit reference?
2. Can I establish whether information from official timing labels leaks into the predictors or into the evaluation (M06 R0)?
3. Do the revised methods show reliable improvements on previously unopened sessions, with rules fixed before those sessions are seen?
4. Which accuracy, limitations and claims can I defend after independent review?

The objective is measurement integrity. A higher completion rate is not evidence of better timing accuracy, and an accurate sector duration is not evidence of an accurate corner-level allocation.

## 2. Evidence used to set the thresholds

| Source | Fact | Used for |
|---|---|---|
| M07 report §11 (Hockenheim 2019) | the pooled reference grew from 4,568 m (seed lap) to 5,069 m against a published 4,574 m; removing two calibration laps gave 4,573.1 m | the problem; diagnostic case only |
| M08 survey of 2,948 eligible laps, 20 development sessions ([`results/position/survey_by_session.csv`](results/position/survey_by_session.csv)) | position at the official start or finish within **22.5 m** of the cross-lap consensus point on every lap of 17 sessions; Hockenheim 2019 up to 442 m (19 laps above 50 m), Montréal 2026 up to 58 m, Mexico City 2026 up to 99 m | anchor threshold 50 m (more than twice the clean maximum) |
| same survey | speed-position drift over 4 s windows at most 40 m on every lap of the 14 sessions from 2019–2025 other than Hockenheim; car-feed gaps (removed frozen frames) produce spurious drift | drift threshold 100 m with gap-aware windows |
| `MethodEConfig.window` (M02) | the reference builder projects each sample within ±100 m of its speed-predicted station | drift threshold equal to the projection window |
| M08 diagnosis (§5.1) | the Hockenheim fault is a position stream displaced **in time** at the line: on the circuit, invisible to a geometric test | the anchor and kinematic screens |
| M06 §7.1 | smallest effect of interest: K0 − D on common-success laps, −7.8 ms | absorption limit (§6.4) |
| M06 §8.3 P3, LC | interior candidates set 24–92 % of anchors; line-only end differences up to −280 ms; LC used ±150 ms | counterfactual error range |
| M06 §8.1, F2 | frozen band σ_t = 0, σ_m = 2.4283 m; coverage target [0.90, 0.98] | band test T3 |
| M06 F1 §5 | quality gates and the wet rule | prospective exclusions |

## 3. Hypotheses

| ID | Hypothesis | Falsified if |
|---|---|---|
| HP1 | A general screen detects planted position faults of 100 m or more of every type, without flagging clean laps | sensitivity < 0.95 for any type at ≥ 100 m, or false flags > 1 % (development, synthetic) |
| HP2 | Excluding flagged calibration laps restores the reference when faulty laps are present | screened length more than 5 m from the clean reference in > 5 % of planted cases |
| HP3 | On unopened sessions the screen removes few laps and does not degrade timing | prospective gates P4–P6 fail |
| HR1 | A provider error in the sector values of a lap is not absorbed by the start/finish-only predictions of K0 or D | the absorption slope β (§6.4) exceeds 0.05 in magnitude |
| HR2 | A predictor whose boundaries never see interior messages (line-only, "-LO") is invariant to the target lap's sector values by construction | any LO boundary differs between standard and counterfactual derivations |
| HT1 | K0's advantage over frozen D (M06 G2) replicates on unopened circuits | gate T1 |
| HT2 | K0 does not depend on how the lap boundaries were derived; D does | gate T2 |
| HT3 | M06's frozen speed-only band is calibrated on unopened circuits | gate T3 |

## 4. Dataset roles

| Role | Sessions | Use |
|---|---|---|
| Development | The 20 Q sessions cached before M08 (M02b–M07; listed in [`dataset-ledger.md`](dataset-ledger.md)) | design, debugging, synthetic contamination bases, R0 development counterfactuals (M06's 12-circuit panel) |
| Synthetic and semi-synthetic | Faults planted into real development laps; synthetic figure-eight laps in the tests | detection and impact studies (development) |
| Prospective (this protocol) | Six Q sessions selected in §4.2, never opened before the freeze | one run of the frozen methods (§7) |
| M06 validation panel | 2025 Monza, Hungaroring, Spa (SQ and Q) | **never accessed in M08** (owner instruction); the firewall is unchanged |
| M06 sealed test | 2025 Monaco, Interlagos | **never accessed** |

The firewall (`apex.validation.catalogue.assert_access`, purpose "development") runs on event metadata before every data request and refuses Monza, Hungaroring, Spa, Monaco and Interlagos in every season. M08 does not change the guard, the frozen F2 hash or any release record, and no release record exists. Prospective development data is **not** validation on M06's protected panel, and I do not describe it as such.

### 4.1 Selection rule (frozen before any prospective download)

1. **Pool:** the non-reserved circuits of M06's frozen descriptor table ([`../m06/selection/descriptors.csv`](../m06/selection/descriptors.csv)) that are not among the 18 circuits already used in development.
2. **Order:** greedy k-centre on the same five z-scored public descriptors, starting from the 18 development circuits (`scripts/m08_select.py`, deterministic).
3. **Take** the first six in that order; the rest are ordered reserves.
4. **Season:** for each selected circuit in order, the season whose qualifying session in the listed configuration took place before 30 November 2026 and whose season is least represented in the development set plus the sessions already selected. Ties go to the most recent season. This spreads the evaluation over feed eras rather than repeating 2024–2026.
5. **Replacement:** a session that is wet (≥ 20 % of timed laps on INTERMEDIATE or WET), fails M06's quality gates (≥ 40 cohort laps, ≥ 8 teams, interior times on ≥ 90 % of timed laps, median position cadence ≤ 0.35 s) or cannot be acquired is replaced by the same circuit's next season under rule 4. If no season remains, the next reserve circuit is used. Every replacement is recorded in the ledger **before** its download.

### 4.2 Resulting selection

| # | Circuit (k-centre order) | Maximin distance | Season (rule 4) | Event |
|---|---|---|---|---|
| 1 | Circuit of the Americas | 1.395 | 2018 | United States Grand Prix |
| 2 | Losail | 1.180 | 2025 | Qatar Grand Prix |
| 3 | Miami | 0.941 | 2022 | Miami Grand Prix |
| 4 | Nürburgring | 0.910 | 2020 | Eifel Grand Prix |
| 5 | Imola | 0.859 | 2022 | Emilia Romagna Grand Prix |
| 6 | Istanbul | 0.713 | 2021 | Turkish Grand Prix |
| Reserves | Barcelona (2023 layout), Mugello, Sakhir (GP layout) | 0.667, 0.506, 0.475 | rule 4 | |

Season counts before selection (development): 2019: 1, 2020: 2, 2021: 2, 2022: 1, 2023: 2, 2024: 4, 2025: 2, 2026: 6.

## 5. Position integrity (Q1)

### 5.1 Methods compared

| Method | Definition (`apex.integrity.position`) |
|---|---|
| **none** (original) | the M02–M07 reference builder on every calibration lap |
| **anchor** | exclude a lap whose interpolated position at its official start or finish lies more than 50 m from the cross-lap median point of that event |
| **kinematic** | exclude a lap on which, over any 4 s window that contains no car-feed gap longer than 1 s, the position path length and the speed-integrated distance differ by more than 100 m |
| **consensus** | exclude a lap with any position sample whose 3 × 3-cell neighbourhood (10 m cells) is crossed by fewer than half of the other laps' kinematically consistent paths |
| **combined** (M08 primary) | exclude a lap flagged by any of the three |
| consensus-samples | remove unsupported samples, keep the lap (sample-removal variant) |
| trim | robust fit: the M02 builder, leaving out pooled samples more than 25 m from the current reference at every refinement (`robust_session_reference`) |

No rule knows a circuit, a driver, a lap number or a circuit length. The thresholds live in `ScreenConfig` and are frozen with this protocol: `anchor_dev_m = 50`, `window_s = 4`, `drift_abs_m = 100`, `max_car_gap_s = 1.0`, `cell_m = 10`, `min_support = 0.5`, `min_laps = 5`, and `max_lateral_m = 25` for trim.

In LOTO folds the screen is applied to each fold's own calibration laps, so a held-out team's laps never vote on which calibration laps are kept. In the M07 backend the screen is opt-in (`position_screen=True`), and the default reproduces M07 exactly.

### 5.2 Gates

| Gate | Data | Criterion | Status at freeze |
|---|---|---|---|
| P1 detection | development, synthetic (6 circuits × 4 fault types × 6 sizes × 10 replicates) | combined sensitivity ≥ 0.95 for every fault type at sizes ≥ 100 m; false flags ≤ 1 % of clean laps | computed before the freeze (development evidence) |
| P2 impact | development, synthetic (k ∈ {1, 3} faulty laps; off-circuit run 300 m, time-displaced 400 m) | combined reference within 5 m of the clean reference in ≥ 95 % of cases; the original outside 5 m in ≥ 50 % (the test has teeth) | being computed at the freeze |
| P3 Hockenheim | development diagnostic | all three M07 battles pass the 2 % reference check with the screen | diagnostic, never generalisation evidence |
| P4 retention | **prospective** | the screen excludes ≤ 5 % of each session's calibration laps in at least 5 of 6 sessions; a session above 5 % is examined and reported, never re-screened | prospective |
| P5 no harm | **prospective** | circuit-weighted R-fail RMS difference (screened − original folds) for K0 and for D within ±2 ms, with the 95 % circuit-bootstrap CI inside ±5 ms; when nothing is excluded the result is reported as "identical (uninformative)" | prospective |
| P6 failures | **prospective** | fold reference failures (FoldError, length outside 1 % of the fold median) with the screen ≤ without | prospective |

Additional measurements reported without a gate: reference length against the median raw path and the published length; positional consistency (median and 99th percentile lateral offset of unflagged laps); timing-line station shifts; calibration-lap retention; sensitivity by fault size; registration and corner-descriptor changes in M07 battles with and without the screen.

## 6. Timing integrity: the R0 question (Q2)

### 6.1 Source audit

I trace the complete pathway, from the raw TimingData messages through FastF1 3.9.2 (`_api._laps_data_driver`, `_api._align_laps`, `core.Session._load_laps_data`, `_check_lap_accuracy`, `_set_laps_deleted_from_rcm`) to the APEX masking, slicing, eligibility, fold and scoring code. Every place a sector value, an interior receipt time or a quantity derived from them can influence a boundary, a flag, a cohort, a fold or a label is listed and classified in the report (§6 of [`report.md`](report.md)).

### 6.2 Counterfactual streams

Each lap's S1 value message is paired with the same car's next S2 value message, and the pair is attached to the FastF1 lap that carries those exact values inside its time window. Every pair receives an independent error e drawn uniformly from {−150, −50, −20, +20, +50, +150} ms (seed 20261130). FastF1 then re-derives the laps from the rewritten stream with its own parser.

| Mode | Rewrite | Tests |
|---|---|---|
| identity | values rewritten through the same formatter, e = 0 | the machinery: every boundary and prediction must be bit-identical |
| consistent | S1T − e, S2T + e, receipt times fixed | **the label-error pathway M06's review identified** |
| s2only | S2T + e, receipt times fixed | inconsistent provider errors (selection through FastF1's checks) |
| physical | S1T + e, S2T − e, S1 message e later | corrected LC: per-lap shifts, so no common shift can cancel |

The identity and consistent modes run on all 12 sessions of M06's panel. The s2only and physical modes run on Sochi 2020, Portimão 2021, Suzuka 2025 and Baku 2026, which span the feed eras.

### 6.3 Conditions and methods

| Condition | Target lap | Folds |
|---|---|---|
| std | standard derivation | standard LOTO folds (M06, cached) |
| cf_target | counterfactual derivation | standard folds: **target-lap pathway only** |
| cf_full | counterfactual derivation | folds rebuilt from counterfactual calibration laps: **full pipeline** |

The methods are K0 and frozen D (start and finish only), plus K0-LO and D-LO, whose boundaries are re-derived by FastF1 from the same stream without any S1/S2 message, separately for each condition. There are two positive controls:
- **D-all** uses the S1 and S2 anchors and must absorb the error;
- **D-leak** is a deliberately leaky implementation whose end anchor carries the label (end + S2T − median S2T) and passes through the real pipeline.

There are two planted power checks: K0's own prediction change plus λ·e, for λ = 0.05 and 0.10.

### 6.4 Statistic and threshold

The absorption slope β is the OLS slope, with intercept, of the predicted-duration change on the applied error (ms per ms): 0 means the prediction ignores a label error and 1 means it absorbs the error completely. The CI is a 95 % percentile bootstrap that resamples whole circuits when pooled and whole fold teams within a session, never laps.

**Threshold |β| ≤ 0.05.** With label errors up to 150 ms, an absorption of 0.05 can move a duration by at most 7.5 ms. That is below M06's smallest effect of interest, the 7.8 ms common-success difference, so an absorption within the limit cannot manufacture that effect.

### 6.5 Validity and power conditions (all required)

1. **identity:** every prediction, boundary and raw input is bit-identical on every session.
2. **consistent:** among paired laps whose label stays available, the label moves by the applied error within 1 ms on ≥ 95 %. Otherwise the session is invalid for HR1.
3. **D-all:** pooled β ≥ 0.90.
4. **Planted λ = 0.05:** detected, meaning the CI lower bound > 0. If not, the |β| ≤ 0.05 conclusion is **not evaluable**, because the CI is too wide.
5. **Line-only boundaries:** identical between the standard and counterfactual derivations (HR2).

### 6.6 R0 decision rule (pre-registered)

The R0 verdict is given per method:

- **RESOLVED** only if all of these hold:
  - (a) the source audit classifies every pathway;
  - (b) the pooled development β of the method, for consistent errors, lies with its whole CI inside [−0.05, +0.05] in both cf_target and cf_full, with §6.5 satisfied;
  - (c) the same holds on the six prospective sessions (consistent mode, both conditions);
  - (d) the selection pathway (laps leaving the cohort or the calibration pool because of label errors) is measured and reported;
  - (e) the independent review finds no unresolved pathway.
- **REDUCED** if (a)–(d) hold but the review names a pathway that the experiments do not test.
- **NOT RESOLVED** otherwise, with the exact missing evidence named.

R0 concerns the M06 *development* scoring. Whatever the verdict, M08 does not release or open the M06 validation panel: the owner's instruction forbids it, F2's code identity is already stale, and any future release would need a new freeze and a new owner decision.

## 7. Prospective evaluation (Q3)

### 7.1 Procedure

1. Write each session's ledger row (purpose, source, firewall role), then download it through FastF1, development purpose only.
2. Apply the wet rule and M06's quality gates (§4.1, rule 5).
3. Run `scripts/m08_prospective.py` once with the frozen code:
   - M06 preparation;
   - the frozen `score_lap` for K0 and D;
   - K0-LO and D-LO;
   - the per-fold screen (K0-scr, D-scr);
   - the position survey.
4. Run `scripts/m08_timing_counterfactual.py` once per session, in identity and consistent modes, for HR1 (c).
5. Analyse with `scripts/m08_prospective_analyse.py` and `scripts/m08_r0_analyse.py`.

### 7.2 Scoring and statistics (M06's frozen definitions)

- **Error:** the withheld S1→S2 duration error, e = (t̂₂ − t̂₁) − (S2ST − S1ST), in ms.
- **R-fail:** a failed lap stays in the cohort with error 2 × D's largest |e| on that circuit, and laps failed by every method are removed (`apex.validation.stats.apply_rfail`).
- **Weighting:** per-session RMS, then an equal-weight mean over circuits.
- **Unit of evidence:** the circuit. Laps, samples and drivers are never treated as independent experiments.
- **Uncertainty:** circuit-bootstrap 95 % CI of the circuit-weighted difference (4,000 resamples), and the per-circuit sign count. With six circuits the smallest attainable two-sided sign-test p is 1/32, and I do not report p-values below what six units can support.

### 7.3 Gates

| Gate | Criterion | Verdict |
|---|---|---|
| T1 (HT1) | the CI of circuit-weighted RMS(K0) − RMS(D) lies entirely below 0 **and** K0 is lower on ≥ 5 of 6 circuits | PASS; FAIL if the CI lies entirely above 0 or K0 is lower on ≤ 2 circuits; otherwise INCONCLUSIVE |
| T1c | the same on laps where both succeed (no penalty) | reported with the same rule |
| T2 (HT2) | \|RMS(K0-LO) − RMS(K0)\| ≤ 0.5 ms on every circuit; D-LO's RMS above D's on ≥ 4 of 6 circuits | PASS or FAIL per clause |
| T3 (HT3) | circuit-weighted coverage of K0's errors by the frozen F2 95 % band (σ_t = 0, σ_m = 2.4283 m, with K0's own crossing rates) within [0.90, 0.98] | PASS or FAIL; per-circuit coverage reported |
| T4 | K0's per-circuit RMS against M06's B50 level (17.68 ms) | orientation only; no corner claim follows |
| P4–P6 | §5.2 | |
| R0 (c) | §6.6 | |

## 8. Software and regression gates

| Gate | Criterion |
|---|---|
| G1 | the full `python -m pytest -q` passes; `python -m ruff check .` passes |
| G2 | the prospective runner reproduces M06's published scores exactly on a development session (dry run, Sochi 2020) |
| G3 | M07 runs without the screen reproduce the published evidence-matrix statuses on every re-run session |
| G4 | the M07 default path is unchanged: `position_screen=False` leaves records byte-identical (tests) |
| G5 | GitHub CI passes on the pushed M08 commit |

## 9. Failure categories

Every non-success is classified:
- position-feed fault (anchor, kinematic or consensus);
- car-feed gap or removed frozen frames;
- R-cross failure;
- anchor outside the cleaned coverage (D);
- fold or reference failure;
- cohort exclusion (label unavailable, flags);
- acquisition failure;
- wet or quality-gate replacement.

## 10. Stopping conditions and post-evaluation corrections

- Each prospective session is run once with the frozen code.
- If a defect is found afterwards, I reproduce it, fix it test-first, and report both the original and the corrected results. The corrected result is labelled post-evaluation and, where reserves remain, is re-evaluated on an untouched reserve session.
- I do not change thresholds after seeing prospective results.
- If acquisition fails for a session and every reserve, the evaluation continues on fewer circuits and the gates are evaluated as written (T1 needs at least 5 circuits; otherwise it is NOT EVALUABLE).

## 11. What M08 cannot establish

- **Corner-level accuracy:** none. A correct sector duration bounds nothing inside the sector (M06 §8.5).
- **Validation status:** prospective development evidence is not validation on M06's protected panel.
- **Independence:** six circuits are six units, and the claims are limited to that.

## 12. Reproduction

The commands, environment and seeds are in [`report.md`](report.md) §13 and [`README.md`](README.md).

## 13. Amendments and deviations

None at the freeze.

### Amendment A1 (30 November 2026, during the prospective run; no method or threshold changed)

- **Trigger.** On the first prospective session, 2018 United States GP Q (COTA), the frozen M06 fold builder (`apex.validation.harness.build_folds`) raised `FoldError`. Its ten leave-one-team-out references measured between 6,801 and 9,754 m against a published lap of 5,513 m, and eight lay outside 1 % of the median. The frozen runner had no handler for this documented failure category (§9), so it stopped before scoring, and gate P6 (fold failures with and without the screen) could not be evaluated.
- **Change.** In `scripts/m08_prospective.py` only:
  - the frozen builder is called unchanged;
  - a `FoldError` is recorded (`fold_failure.json`), and every method on the original folds (K0, D, K0-LO, D-LO) is scored as failed with the reason "fold failure", which is the frozen pipeline's outcome;
  - the same folds are rebuilt with the same seed rule but without the raising check. They serve only for length diagnostics and as the base of the per-fold screen;
  - the screened folds pass through the same 1 % check, and fail the same way if they break it.
- **Scope.** Nothing in `apex.integrity`, `apex.validation` or any threshold changed, and no prospective score existed when the change was made. COTA is re-run once with the amended runner. Sessions without a `FoldError` give identical results under both versions.
- **Consequence for the gates.** COTA's original-fold methods fail on every lap, so under R-fail (laps failed by every FAIL_SET method are removed) COTA contributes no circuit to T1, T1c and T2. P4–P6 evaluate it as written.

### Amendment A2 (30 November 2026, after the first independent review; before any prospective score, prospective gate result or prospective R0 result was examined)

The review found implementation defects in the analysis and runners. Each was fixed in code before the prospective results were analysed. **No threshold, method, gate, hypothesis or dataset changed.**

- **Prospective analysis (`scripts/m08_prospective_analyse.py`).**
  - Gate thresholds are applied literally as frozen: T1 needs K0 lower on at least 5 circuits; P4 needs at least 5 sessions within 5 %. Fewer evaluable circuits than a rule needs gives NOT EVALUABLE.
  - Each comparison uses one named circuit panel for its CI, its sign count and its leave-one-circuit-out values.
  - R-fail is applied separately to the original-fold and screened-fold method families, so a session whose original reference failed keeps its screened results.
  - P4 uses the exclusions the per-fold screen actually applied.
  - P5 is evaluated where both references exist, and a circuit without an original reference is listed separately.
  - P6 also counts screened build errors.
  - The summary is written without tuple keys.
- **R0 analysis (`scripts/m08_r0_analyse.py`).**
  - Laps are evaluated in the scored cohort of both derivations, not the larger predictive-eligible set.
  - Per-lap value provenance is checked: the kept S1T and S2T must change exactly as applied, and LapTime must be unchanged where the mode keeps the sector sum.
  - Clock movement is compared absolutely (1 ms). **This fixes a defect:** the earlier relative tolerance hid movements smaller than about 30 ms late in a session.
  - The identity control compares complete keyed tables, including both crossings and every failure reason.
  - Development and prospective panels are pooled separately.
  - A verdict table enforces every §6.5 control and names the missing evidence.
  - Sign-split slopes, tails, the share of moved predictions and a joint slope on the previous lap's error are reported as diagnostics, never as gates.
- **R0 runner (`scripts/m08_timing_counterfactual.py`).** These changes affect only runs made after this amendment, which means every prospective R0 run:
  - scored-cohort keys;
  - D-leak recentred on the standard median in every condition;
  - a calibration-only condition (standard target lap, counterfactual folds);
  - raw-input equality including z;
  - an outer-join line-only check;
  - calibration-pool turnover.

  The development R0 runs made before A2 keep their predictions. Their D-leak control used per-condition medians, and they have no calibration-only condition.
- **Fold cache (amendment A1 follow-up).** Diagnostic folds rebuilt after a `FoldError` no longer stay in the validated fold cache, and the failure marker belongs to its own preparation. The COTA run made before this fix had its diagnostic fold file renamed by hand to `*.unchecked.pkl`, so no other consumer can read it as validated.
- **M07 opt-in.** A screened run now writes to its own folder (`<event>-position-screen`), and combining the screen with the legacy M04 replay is refused. The default path and records are unchanged.
- **The R0 decision rule is unchanged.** The review did not resolve R0, and condition (e) of §6.6 is therefore not met at this point.

### Amendment A3 (1 December 2026, after the prospective results and the second independent review; post-evaluation corrections under §10)

Every item below was found **after** the prospective results were seen. As §10 requires, each is fixed test-first (`tests/integrity/test_m08_analysis.py`), and the original and corrected results are both reported in [`report.md`](report.md). **No threshold, method, hypothesis, gate or dataset changed**, and no prospective session was re-run.

- **T3 band (verified defect).**
  - The analysis used |e| ≤ 1.96σ. The frozen F2 definition (M06 `F2-validation-amendment.md`, V3) is |e| ≤ 2σ, with failed laps entering at their R-fail penalty error.
  - Corrected: 2σ under frozen R-fail. R-fail removes the laps every method failed, so COTA 2018, whose original folds failed, contributes no laps, as it already does for T1, T1c and T2 (A1).
  - Original 0.954, corrected **0.955** on five circuits. Reading COTA's failures as uncovered instead gives 0.796 over six sessions. Both readings are reported, because the frozen text does not say which applies when a whole circuit fails.
- **P5.** "Identical (uninformative)" now requires observed equality on every circuit, not only zero rebuilt folds. The result is unchanged.
- **Prospective roster.** The analysis refuses any panel other than the six frozen sessions, except in dry runs. The result is unchanged.
- **R0 identity control (verified defect).**
  - The identity verdict now requires all of: both counterfactual conditions present with unique keys; keyed crossings and failures equal; raw predictor inputs identical on every evaluated lap; predictive key sets recorded as equal; line-only boundaries identical.
  - The nine development identity runs made before A2 had no key-set record, so identity mode alone was re-run on them with the A2 runner. Identity is a control: it rebuilds no folds and changes no consistent, s2only or physical prediction. The earlier outputs are kept outside the analysis tree.
  - Each pooled estimate and each control must now include every session of its panel.
- **s2only mechanism (verified defect in the text).** The saved records show that FastF1 kept LapTime on most negatively perturbed laps. The scored cohorts collapsed through later stages. A per-stage transition table by error sign is now published, and the report describes only the observed outcome.
- **G2.** The comparison now rejects duplicate keys and reports bit-exactness separately. The result is reproduction to within 3 × 10⁻¹⁴ ms (floating point), not bit-exact equality.
- **Fold cache (verified defect, no effect on completed runs; narrowed, not closed).**
  - Before preparation, the prospective runner moves out of the cache any fold file in a session folder that has no completion record.
  - The frozen preparation (`scripts/m06_session.py`, unchanged) still writes diagnostic folds to the validated path before the runner can move them. A concurrent reader could load them in that window.
  - A stale completion record makes the guard skip the whole folder.
  - The guard builds its path from the command-line event name.
  - Closing this needs diagnostic folds written outside the validated namespace from their first write, which the frozen code does not allow. The completed prospective runs are unaffected: COTA's diagnostic folds were moved by hand before any other run.
- **Post-hoc diagnostic.** The COTA target-lap split (`target_lap_faults.csv`) is labelled exploratory, and laps missing from the survey are reported as unmatched.
- **Manifest.** The survey table committed with the freeze is now hashed in `results/MANIFEST.json`.
- **Discrepancy present at the freeze (recorded, not changed).** §5.1 describes 4 s windows. The frozen code, unchanged since the freeze hash, judges sampled windows that span 3 to 4 s and skips windows containing a car-feed gap over 1 s. The results are those of the frozen code.

**Further corrections after the third review (1 December 2026, also post-evaluation, test-first).**
- **T3 band.** It now follows the frozen F2 computation exactly: R-fail errors, penalties included, are compared with the band; a missing or invalid crossing-rate variance takes the circuit median. No reported fraction changed.
- **Identity.** It now also requires the prediction tables to cover every evaluated lap, with at least one lap. All 17 sessions still pass.
- **Roster and inputs.** Duplicate prospective session tags count as extra. The target-lap survey join must be many-to-one. G2 fails on empty tables and on non-finite mismatches.
- **Gate dispositions.** These are now stated by the literal frozen wording, with the measured result beside them:
  - T3 full panel: NOT EVALUABLE, because the frozen rule does not cover a whole-circuit pipeline failure;
  - G2: exact reproduction not met (numerical agreement to 3 × 10⁻¹⁴ ms);
  - G4: byte identity not met for 2 of 80 files, which differ only in run metadata.

**Before and after A3 (every affected result):**

| Item | Before A3 | After A3 |
|---|---|---|
| T3 coverage, five circuits | 0.954 (1.96σ, failed laps masked) | 0.955 (2σ, F2 penalty rule) |
| T3 disposition | PASS | full panel NOT EVALUABLE; five-circuit coverage inside [0.90, 0.98]; 0.796 over six if COTA's failures count as uncovered |
| §6.5 identity, development | passed on keyed predictions; nine sessions lacked key-set records | passed on 17 of 17 with all A3 checks, after identity-only re-runs |
| R0 (a) | marked met | not met (audit routes missing) |
| R0 verdict | NOT RESOLVED | NOT RESOLVED (unchanged) |
| P5 | identical (uninformative) | unchanged |
| s2only mechanism (text) | "LapTime dropped on every perturbed lap" | positive errors mostly drop LapTime; IsAccurate fails for both signs |
| G2 | "reproduces exactly" | numerical agreement; exact reproduction not met |
| G4 | evidenced by a serialisation test | byte comparison: 78 of 80 identical, 2 differ in run metadata |

**Reserve re-evaluation (§10): outstanding.** §10 asks for a corrected result to be re-evaluated on an untouched reserve session where one remains. No reserve (Barcelona, Mugello, Sakhir GP layout) has been opened. The re-evaluation of T3 under the corrected computation is therefore outstanding.
