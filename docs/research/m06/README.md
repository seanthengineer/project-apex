# M06: Cross-Circuit Registration Accuracy and Resolving Power

**Milestone M06 · Project APEX · 26–27 Nov 2026**

**Status:** completed as a **development-only** milestone on **12 circuits**. **Not independently validated:** validation is blocked for a documented scientific reason (the R0 leakage question below). No reserved or sealed test session was ever downloaded.

**Navigation:** [Technical report](report.md) · [Approved proposal](proposal.md) · [Execution record](progress.md) · [Dataset ledger](dataset-ledger.md) · [Circuit selection (F1)](selection/F1.md) · [Frozen validation plan (F2, unused)](F2-validation-amendment.md) · [Results tables](results/) · [Figure gallery](#figure-gallery) · Code: [`src/apex/validation/`](../../../src/apex/validation/) · Tests: [`tests/validation/`](../../../tests/validation/)

---

## The question, in plain English

When two drivers' qualifying laps differ by a few hundredths of a second, I want to know **where** on the lap the time went. The official timing only splits a lap into three sectors.
- To say anything finer, I have to rebuild each car's position along the track from FastF1 telemetry: speed every ~0.25 s and a rough position trace. Then I read off when the car crossed any point.
- I call that rebuilt position the **station**: metres from the finish line along a shared reference path.
- Turning raw samples into stations is **registration**.

M06 asks how accurate that reconstruction is, **on many different circuits**. I test it where the answer is known:
1. Hide the official time at the two interior timing lines (S1 and S2).
2. Rebuild the lap from telemetry plus only the lap's start and finish times.
3. Predict how long the car took from the S1 line to the S2 line.
4. Compare that prediction with the official sector time.

If the prediction is off by tens of milliseconds, comparisons inside a sector cannot be trusted to that level.

**Why it matters in F1.** Pole positions are often decided by under 0.1 s. A telemetry analysis that claims "driver A gained 30 ms in Turn 7" is only meaningful if the method's error is well below 30 ms, and if that error has been measured honestly, on circuits the method was not tuned on.

## How I tested it

| Term | Meaning |
|---|---|
| **Frozen D** | The project's published registration method: it bends a smooth trajectory to hit the official lap start and finish times |
| **K0** | Plain "Method C": the same trajectory **without** bending it to the official start and finish times |
| **K1b, K1c, E-path, E-dist** | Other published or candidate variants, kept as comparators |
| **Primary score** | The error of the predicted S1→S2 duration, in milliseconds, averaged so that every circuit counts equally |
| **LOTO** | Leave-one-team-out. Each car's reference path and line positions are built only from *other teams'* laps, so a lap never helps calibrate itself |
| **Gates** | Pass/fail rules written **before** the results (G1, G2, R-canary and others), so I could not move the goalposts afterwards |

I used 12 circuits (one qualifying session each), chosen by a frozen, outcome-independent rule that spreads circuits across layouts and speeds. The five circuits reserved for validation and sealed testing were excluded from development in every season.

## Main results

- **On 12 circuits, plain C (K0) predicts sector durations better than frozen D.**
  - Circuit-weighted RMS error: 61.5 ms against 91.1 ms. K0 is better on 10 of 12 circuits.
  - The frozen G2 gate passes: a 29.6 ms improvement, 95 % CI [−50.3, −11.5].
- **Much of that margin is D failing outright.** When frozen telemetry frames are removed near the finish line, D's anchor sits outside the data and D cannot run (26 of 215 laps at Las Vegas). On laps where both methods work, K0 is still better, by 7.8 ms (CI [−13.2, −2.6]).
- **The formal 50 ms benchmark was not evaluated.** On development circuits, sector-duration errors are 33–197 ms RMS per circuit, roughly 2–11 × the benchmark's implied 17.68 ms RMS reference. The formal R-B50 decision requires the protected validation panel, which was not opened. A correct sector time also says nothing about individual corners ([M06-18](#m06-18-why-a-correct-sector-time-does-not-prove-correct-corner-times-synthetic)).
- **K0's advantage depends on an unmeasured timing quantity.** If the official start/finish times were about 30 ms earlier relative to the calibration fleet, K0's margin at Baku would fall below the adoption threshold ([M06-07](#m06-07-anchor-clock-offset-sensitivity)).
- **Validation is blocked, honestly.** FastF1 builds each lap's start and finish from messages that also carry the sector times. A test I designed showed that a *consistent* change of the sector split never reaches the predictor. An independent review then found an untested route: if the provider's sector times are themselves *wrong*, that error could reach both the label and the prediction. I therefore did **not** open the reserved validation sessions ([M06-16](#m06-16-falsification-checks-gate-0b-and-r0)).

## Representative figures

[![M06-08 cross-circuit result](figures/m06_08_cross_circuit.png)](figures/m06_08_cross_circuit.png)

[![M06-11 driver comparison](figures/m06_11_driver_comparison.png)](figures/m06_11_driver_comparison.png)

---

## Figure gallery

All figures are generated by [`scripts/m06_figures.py`](../../../scripts/m06_figures.py) (M06-01 to M06-08) and [`scripts/m06_gallery.py`](../../../scripts/m06_gallery.py) (M06-09 to M06-19) from verified M06 outputs. Click any image for full resolution.

**Status labels:**
- *real telemetry, development*: FastF1 data from the 12 development circuits;
- *synthetic*: an injected, known error.

No figure uses validation or sealed-test data.

### A. Circuits and telemetry

#### M06-09 Circuit atlas
[![M06-09 circuit atlas](figures/m06_09_circuit_atlas.png)](figures/m06_09_circuit_atlas.png)
1. **Shows:** four circuits with the official S1, S2 and finish lines, the speed at which a representative lap crossed each, and slow, medium and fast sections.
2. **Data:** real telemetry, development. The circuit shape is the LOTO reference fitted from other teams' FastF1 position samples; speeds come from one cohort lap.
3. **Why it matters:** a 1 m error in where I think the car is costs 1/v seconds. A line crossed at 140 km/h is 2.3 × harder than one crossed at 320 km/h.
4. **Notice:** Baku's and Las Vegas's interior lines sit in slow sections; Suzuka's and Marina Bay's sit on fast straights.
5. **Cannot prove:** the exact physical position of the lines (they are estimated from timing data), or any driver's racing line.

#### M06-10 Anatomy of a reconstruction failure
[![M06-10 failure anatomy](figures/m06_10_failure_anatomy.png)](figures/m06_10_failure_anatomy.png)
1. **Shows:** one Las Vegas lap: where position samples exist, which car-feed samples were removed as frozen frames, synchronised speed, throttle, brake and gear, and why D cannot be built at the lap finish.
2. **Data:** real telemetry, development (Las Vegas 2026, ALO lap 2).
3. **Why it matters:** this is how most of D's large failure count arises; it is an operational weakness, not a statistical fluke.
4. **Notice:** in panel (c), the official finish time lies about 1 s beyond the last usable car sample.
5. **Cannot prove:** that K0 is accurate on this lap, or that every removed sample was wrong.

#### M06-11 Two deciding laps: VER vs NOR, Suzuka 2025
[![M06-11 driver comparison](figures/m06_11_driver_comparison.png)](figures/m06_11_driver_comparison.png)
1. **Shows:** the pole-deciding laps (VER lap 16 against NOR lap 14, 0.012 s apart), with speed, throttle, brake and gear against reconstructed station, and the official and K0-predicted S1→S2 times.
2. **Data:** real telemetry, development. Driver colours are the official live-timing team colours.
3. **Why it matters:** it is the kind of comparison APEX ultimately wants to make, with its uncertainty shown.
4. **Notice:** the official S1→S2 difference is 54 ms; K0's difference is 83 ms, with a ±116 ms 2σ band. The sector difference is **not resolved** by the reconstruction.
5. **Cannot prove:** where either driver gained time inside the sector.

### B. Method comparison

#### M06-08 Cross-circuit result: K0 vs D
[![M06-08 cross-circuit](figures/m06_08_cross_circuit.png)](figures/m06_08_cross_circuit.png)
1. **Shows:** per-circuit S1→S2 error for K0 and D (with D's failures marked), the circuit-weighted difference with its CI, and uncertainty-band coverage per circuit.
2. **Data:** real telemetry, development, 1,746 laps.
3. **Why it matters:** this is the G2 gate result.
4. **Notice:** large gaps occur where D fails (Las Vegas, Albert Park, Montréal); K0 is worse at Marina Bay.
5. **Cannot prove:** accuracy on unseen circuits (no validation), or corner accuracy.

#### M06-12 Method ranking by circuit
[![M06-12 ranking](figures/m06_12_method_ranking.png)](figures/m06_12_method_ranking.png)
1. **Shows:** the RMS error and rank of six methods on every circuit.
2. **Data:** real telemetry, development.
3. **Why it matters:** no method wins everywhere, so a single-circuit study would have picked a different "best" method.
4. **Notice:** E-path has the lowest mean (60.1 ms) but ranks 5th at Portimão. K0 (61.5 ms) is the frozen candidate.
5. **Cannot prove:** which method would rank first elsewhere.

#### M06-13 Error distributions on common-success laps
[![M06-13 distributions](figures/m06_13_error_distributions.png)](figures/m06_13_error_distributions.png)
1. **Shows:** every lap's error for K0 and D, using only laps where both succeeded, with D's failures counted beside each row.
2. **Data:** real telemetry, development.
3. **Why it matters:** it separates "D fails" from "D is less accurate when it works".
4. **Notice:** K0's spread is narrower at most circuits, and both have 100–300 ms tails.
5. **Cannot prove:** the accuracy of any single lap comparison.

#### M06-01, M06-02 Stage 0 (two circuits)
[![M06-01](figures/m06_01_primary_duration_rms.png)](figures/m06_01_primary_duration_rms.png) [![M06-02](figures/m06_02_paired_k0_vs_d.png)](figures/m06_02_paired_k0_vs_d.png)
1. **Shows:** the first two-circuit result (Suzuka, Baku) by method, and per-lap K0 against D.
2. **Data:** real telemetry, development (26 Nov).
3. **Why it matters:** this is where the K0 > D pattern first appeared, before cross-circuit testing.
4. **Notice:** the two circuits agree in direction.
5. **Cannot prove:** generality (two circuits only).

### C. Uncertainty and sensitivity

#### M06-14 Is the uncertainty honest?
[![M06-14 calibration](figures/m06_14_uncertainty_calibration.png)](figures/m06_14_uncertainty_calibration.png)
1. **Shows:** observed |error| against the predicted σ from a speed-only band, and coverage by σ bin.
2. **Data:** real telemetry, development. The band is fitted on the other 11 circuits for each circuit (nested LOCO).
3. **Why it matters:** an uncertainty number is only useful if errors actually fall inside it at the stated rate.
4. **Notice:** coverage is about right overall, but per circuit it ranges from 0.87 to 1.00 (M06-08).
5. **Cannot prove:** calibration on the validation panel, or for sub-sector intervals.

#### M06-07 Anchor-clock offset sensitivity
[![M06-07 offsets](figures/m06_07_offset_sensitivity.png)](figures/m06_07_offset_sensitivity.png)
1. **Shows:** what happens to each method if the official start/finish times were shifted by δ (±65 ms, pre-registered range).
2. **Data:** real telemetry, development. δ is a what-if input, not a measurement.
3. **Why it matters:** D's answer depends on a timing quantity no one measures.
4. **Notice:** K0 is flat; D and K1b slope steeply, and at Baku the adoption rule fails at δ = −30 ms.
5. **Cannot prove:** the true offset.

#### M06-15 Station shifts, missing samples and the lap-boundary derivation
[![M06-15 sensitivity](figures/m06_15_sensitivity.png)](figures/m06_15_sensitivity.png)
1. **Shows:**
   - (a) the time cost of a 1 m position error at each circuit's line speed;
   - (b) the effect of thinned or missing samples;
   - (c) how much each method changes when FastF1 times the lap without its sector messages.
2. **Data:** real telemetry, development; (b) uses injected thinning and gaps.
3. **Why it matters:** these are the main error sources I could manipulate.
4. **Notice:** a 2 s gap at S1 raises K0's error 1.7–2.1 ×. D moves by up to 95 ms in (c); K0 does not (Portimão's K0 bar is a failure penalty, as annotated).
5. **Cannot prove:** the size of real station errors, or that (c) is leakage.

#### M06-16 Falsification checks: gate 0b and R0
[![M06-16 falsification](figures/m06_16_falsification.png)](figures/m06_16_falsification.png)
1. **Shows:**
   - (a) that the Method E "canary" failure disappears when E's anchors are made stiff, and that a planted 5 ms error is caught;
   - (b) the leakage evidence: removing messages moves D, while a consistent label change leaves every predictor input bit-identical.
2. **Data:** real telemetry, development, 12 sessions.
3. **Why it matters:** these are the two checks that decided whether validation could be opened.
4. **Notice:** the title of (b): R0 is **not resolved**, because an untested label-**error** pathway remains.
5. **Cannot prove:** that no label information reaches the predictor.

#### M06-03, M06-04, M06-06 Mechanism and lag diagnostics
[![M06-03](figures/m06_03_mechanism_h1.png)](figures/m06_03_mechanism_h1.png) [![M06-04](figures/m06_04_relative_lag.png)](figures/m06_04_relative_lag.png) [![M06-06](figures/m06_06_e2_mechanism_gate.png)](figures/m06_06_e2_mechanism_gate.png)
1. **Shows:** the per-lap time-shift test (H1), the car/position lag diagnostic, and the semi-synthetic test showing the H1 test cannot tell mechanisms apart.
2. **Data:** real telemetry, development; M06-06 uses synthetic laps on real references.
3. **Why it matters:** these figures record negative findings: the cause of the error is **not identified**.
4. **Notice:** in M06-06, true 25 ms shifts are detected in 0 of 80 simulated sessions.
5. **Cannot prove:** any physical cause.

#### M06-19 The 50 ms benchmark in context
[![M06-19 B50](figures/m06_19_b50_context.png)](figures/m06_19_b50_context.png)
1. **Shows:** each development circuit's K0 and D sector-duration error against the implied 17.68 ms RMS reference for B50. This reference is 50 / (2√2), the per-lap error level corresponding to a 50 ms 2σ difference between two laps under the benchmark assumptions. Formal R-B50 evaluation was not performed because the protected validation panel remained blocked.
2. **Data:** real telemetry, development. B50 is formally defined only on the (unopened) validation panel.
3. **Why it matters:** it puts the errors on the project's own accuracy yardstick.
4. **Notice:** every point is 2–11 × the B50 level.
5. **Cannot prove:** anything about corners; B50 is a sector-duration benchmark.

### D. Scientific limitations

#### M06-18 Why a correct sector time does not prove correct corner times (synthetic)
[![M06-18 sector vs corner](figures/m06_18_sector_vs_corner.png)](figures/m06_18_sector_vs_corner.png)
1. **Shows:** a **synthetic** ±1 m position error that is zero at both timing lines. It causes −24 ms and +49 ms errors at two corners, but exactly 0 ms over the whole sector.
2. **Data:** synthetic error injected on a real Suzuka speed profile.
3. **Why it matters:** every M06 test compares sector totals, so this kind of error is invisible to all of them.
4. **Notice:** the slower the corner, the larger the timing error for the same position error.
5. **Cannot prove:** that such errors exist in real data, or how large they are.

#### M06-17 Plausible but wrong
[![M06-17 plausible but wrong](figures/m06_17_plausible_but_wrong.png)](figures/m06_17_plausible_but_wrong.png)
1. **Shows:**
   - (a) a fold reference that silently became 35.9 km long and turned a gate result into a false FAIL;
   - (b) D giving different answers for the same laps depending only on how FastF1 timed the lap boundary.
2. **Data:** real telemetry, development (Albert Park 2026; Portimão 2021).
3. **Why it matters:** both errors produced numbers that looked reasonable until checked.
4. **Notice:** K0 stays on the diagonal in (b).
5. **Cannot prove:** that the remaining pipeline is free of similar errors, only that these two were detected and bounded.

#### M06-05 Line-invisible corner errors (conditional scenario)
[![M06-05](figures/m06_05_adversarial_scenario.png)](figures/m06_05_adversarial_scenario.png)
1. **Shows:** how large entry-to-apex errors would be at the slowest development apexes for a given hidden position error.
2. **Data:** arithmetic on real speed profiles (conditional scenario).
3. **Why it matters:** it bounds what checkpoint tests can and cannot see.
4. **Notice:** 1 m at about 72 km/h gives about 50 ms.
5. **Cannot prove:** the real size of hidden errors.

---

## What M06 shows, and what it does not

| Shows (development, 12 circuits) | Does not show |
|---|---|
| K0 has lower sector-duration error than frozen D with FastF1's anchors, both through D's failures and on common-success laps | That K0 should replace D (no validation, no sealed test) |
| D depends on the anchor derivation and an unmeasured clock offset; K0 does not | The cause of D's offset sensitivity |
| A consistent sector-split change never reaches the predictor | That provider label **errors** cannot reach it (R0 unresolved) |
| A speed-only uncertainty band calibrated on average | Per-circuit calibration or validation-panel results |
| Development errors of 33–197 ms per circuit | Any corner-level timing accuracy |

## Limitations and lessons learned

The full table is in [report §17](report.md#17-research-limitations-and-lessons-learned). In short:
1. **Masking is not masking if a library derived other fields first.** FastF1's lap boundaries carry sector-message timing.
2. **My first leakage test confused anchor quality with leakage, and my second missed provider errors.** The independent review caught it.
3. **Two circuits, or six, can mislead.** The six-circuit result rested on one circuit.
4. **Intermediate products need physical sanity checks.** A 35.9 km lap reference nearly passed unnoticed.
5. **Accurate sector totals cannot validate corners.**

## Reproduce

Commands are listed in [report §6](report.md#6-reproducible-commands). Data: FastF1 3.9.2 cache (git-ignored), 13 development sessions. Results: [`results/`](results/) (derived errors only, no raw telemetry).
