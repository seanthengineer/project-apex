# M06 research proposal: cross-circuit registration accuracy and resolving power

**Status:** planning document for the owner and ChatGPT. **Draft, revised after independent Codex review; not approved.** Nothing in it is an M06 result, and no M06 code, data or experiment exists.

**Date:** 26 Nov 2026. **Basis:** repository at `main` = `e50398b` (M05 closed, M05 correction merged).

**Authority:** owner assignment "M06 Research Design and Independent Review". It authorizes reading, design and this proposal only. It does not authorize implementation, telemetry downloads, reserved sessions, commits, pushes, pull requests or merges. The standing rule that **M06 implementation is not authorized** remains in force until the owner decides on §13.

**Labels used throughout:**

| Label | Meaning |
|---|---|
| **[Fact]** | Verified in the repository: a published table, the code, or a measurement made during this planning work (stated as such) |
| **[Calc]** | Arithmetic from stated inputs; reproducible by hand |
| **[Hyp]** | A hypothesis to be tested; not a finding |
| **[Prop]** | What I propose to do, subject to owner approval |
| **[Unk]** | Unknown at the time of writing |

---

## Contents

1. [Executive summary and scientific motivation](#1-executive-summary-and-scientific-motivation)
2. [Current evidence and limitations, M02b to M05](#2-current-evidence-and-limitations-m02b-to-m05)
3. [Research questions and hypothesis matrix](#3-research-questions-and-hypothesis-matrix)
4. [Cross-circuit sampling and data-split strategy](#4-cross-circuit-sampling-and-data-split-strategy)
5. [Candidate method designs](#5-candidate-method-designs)
6. [Benchmark and validation framework](#6-benchmark-and-validation-framework)
7. [Uncertainty and resolving-power framework](#7-uncertainty-and-resolving-power-framework)
8. [Computational architecture and budget](#8-computational-architecture-and-budget)
9. [Sequential implementation plan](#9-sequential-implementation-plan)
10. [Predefined acceptance and stopping criteria](#10-predefined-acceptance-and-stopping-criteria)
11. [Risks, limitations and alternative outcomes](#11-risks-limitations-and-alternative-outcomes)
12. [Independent Codex review: findings and responses](#12-independent-codex-review-findings-and-responses)
13. [Decisions requiring owner approval](#13-decisions-requiring-owner-approval)
- [Appendix A. Planning measurements made for this proposal](#appendix-a-planning-measurements-made-for-this-proposal)
- [Appendix B. Stale statements found during the audit](#appendix-b-stale-statements-found-during-the-audit)

---

## 1. Executive summary and scientific motivation

**The problem.** Project APEX asks where decisive qualifying margins are won and lost: corner entry, corner exit and the straight that follows. Official timing gives exact crossing times at three physical lines per lap: start/finish, S1 and S2. Everything between them is **reconstructed** by registering telemetry to a common track coordinate. Four milestones have shown that this registration is what limits the project:

- the best single-lap error at withheld official lines is about 34 ms at Suzuka and about 50 ms at Baku;
- the method ranking changes between the two circuits;
- at slow corners the methods disagree by 10–23 m;
- some of the error is systematic and differs between drivers (M05).

**What M06 must decide.** How accurate and how well calibrated the registration methods are **at the only places with ground truth**: official timing checkpoints, scored as withheld sector durations and line crossings, on circuits not used for tuning. M06 also reports whether the method carried into validation reaches an owner-chosen **checkpoint benchmark** (B50: sector-duration RMS ≤ 17.68 ms). B50 has no stated implication for corners.

**M06 makes no corner-level claim either way.** Checkpoints cannot detect an error that vanishes at every timing line, so corner claims stay prohibited until between-line ground truth exists. Corner results appear only as labelled sensitivity analysis.

**Corner claims need duration accuracy, not crossing-time accuracy** [Calc]. A corner comparison uses an **elapsed time** between two stations on the same lap. Errors that shift a whole lap's trajectory in time cancel in elapsed times. Errors in **station** (metres) that differ between the two ends of a section do not cancel, and they are amplified at low speed (δt = δσ / v: 1 m is 12 ms at 300 km/h and 40 ms at 90 km/h).

Earlier milestones scored **point crossing times** at one withheld line. That is not the quantity a corner claim depends on. M06 therefore makes a **duration** error its primary real-data metric: the error in the official S1→S2 sector time, predicted from a fit that uses neither S1 nor S2.

**What the existing data already show** [Fact, exploratory; Appendix A.2–A.3]. Method C uses no fitted timing anchors, so its S1 and S2 errors in the published Suzuka table come from the same trajectory. Their difference is C's error on the S1→S2 duration:

| C at Suzuka (100 laps) | Point error at S1 | Point error at S2 | S1→S2 duration error |
|---|---|---|---|
| RMS | 48.5 ms | 46.1 ms | **34.9 ms** |

**What this implies:**
- There is a shared per-lap component (within-lap correlation +0.67). It cancels in the duration.
- About **35 ms** of duration error over Suzuka's middle sector is **not** a lap-level time shift.
- So a pure clock-offset correction cannot reduce C's duration error. Whatever limits corner timing for C is mainly non-shift (spatial or time-varying) error.
- This is one session and a long sector. How it scales to 100–400 m corner sections is unknown [Unk].

**Recommended design** [Prop]:
1. **Stage 0, no new data.** Use Suzuka and Baku:
   - an audit of official-time fields and feed clocks;
   - a minimal held-out harness with masked inputs and leakage tests;
   - pre-registered experiments that try to **break** two simple explanations (a per-lap time shift, H1; a constant station offset, H3) on real lines and on semi-synthetic laps from several competing error generators;
   - a profile of where computation goes before any optimisation.
2. **New development circuits only if Stage 0 passes its gate** (§10), chosen by a frozen procedure that spans engineering characteristics, evaluated by nested leave-one-circuit-out (LOCO).
3. **Protocol amendment**, frozen with the owner before any protected data is touched.
4. **Reserved validation once, then sealed test once,** each as a small fixed panel with limited claims.
5. **Full-calendar application last.**

**Every outcome is reportable,** including "no tested method reaches the checkpoint benchmark" (§11).

## 2. Current evidence and limitations, M02b to M05

### 2.1 What the code actually does (inspected)

| Component | What it does | Source |
|---|---|---|
| A | Speed integral u(t), anchored at lap start | [`baselines.py`](../../../src/apex/alignment/baselines.py) |
| B | A rescaled so the finish lands on the reference length | same |
| C | Position samples projected onto the reference (100 m continuity window, seeded by the lap start time and the lagged speed integral), smoothed **in time**. **No fitted timing anchors** | same; [`method_e.py`](../../../src/apex/alignment/method_e.py) `project_lap` |
| D | C plus a station correction (metres) at each official event, **interpolated linearly in time** between events. D is exact to first order wherever the true correction is piecewise linear in time. A time shift τ of the position feed needs a correction of v(t)·τ, which follows the speed profile and is generally not piecewise linear | `baselines.py` lines 58–63 |
| E-dist / E-path | σ(t) = u(t) + c(u) (+ path term), c smooth in **distance**; position weights s_g = 1 m, s_τ = 33 ms; near-hard anchors (1 ms) | `method_e.py` |
| Lag | One fixed car-feed lag of 0.09 s, from an M02a comparison of the two feeds for two drivers | `MethodEConfig.lag` |
| Line stations | Median, over calibration laps (other teams, same session), of the telemetry station at each official event time | [`session.py`](../../../src/apex/alignment/session.py) |
| Numerics | `penalized_fit` assembles a banded (open) or **cyclic**-banded (periodic reference) system, then solves and inverts it **densely**. E-path solves a dense 2m-parameter system with a dense integration operator. Projection is a per-sample Python loop. `time_at` inverts a cumulative-maximum station array, so a finite crossing time can hide non-monotonicity | `smoothing.py`, `geometry.py`, `method_e.py` |
| M04/M05 registration | B, C, D, E-path; D primary by convention; frozen frames removed before registration since 26 Nov (M05). M04 keeps its historical processing | [`registration.py`](../../../src/apex/corners/registration.py) |

**Not in the code** [Fact]:
- clock or drift terms;
- driver or car bias terms;
- per-session lag;
- a session-agnostic held-out harness;
- a reserved-session guard;
- a published per-event Baku table (only aggregates were saved).

### 2.2 Evidence by milestone

| Milestone | Evidence [Fact] | Status |
|---|---|---|
| **M02b** (Suzuka 2025 Q, 100 laps, LOTO) | Held-out **point** SD: D 33.5 [28.6, 38.2] ms, E-path 39.7, C 42.8, B 71.6. E-path − D paired: SD +6.1 [+1.2, +10.1], RMS +8.0 [+3.6, +12.2]. E-path S2 bias −22.6 ms. Error correlation D–E 0.18, E–C 0.90 | Development, internal |
| | Model SD ≈ 9 ms covered 30% at 2σ. An added σ_ε of 35–50 ms gave 92–98% in a soft-anchor follow-up on half the laps | Empirical inflation |
| | One-at-a-time variants moved held-out RMS by ≤ ~1 ms (42.9–44.3 against 43.5 ms; s_τ = 50 ms gave 42.9). The λ grid spanned 43.5–46.7 ms; no path term gave 45.4 ms | Tuning is not the main lever |
| | Synthetic E-path RMS 7.7 ms. The simulator has lag and jitter but **no per-lap clock offset**, and its ranking did not transfer | Conditional on simulator |
| **M03** (Baku 2026) | Exact official margins: 837, 92, 264 and 1 ms | Exact |
| **M04** (Baku 2026 Q, 169 laps, 11 folds) | Point SD: C 50.2, E-path 50.2, D 56.9 (bias +21 ms), B 119.3 ms. RMS derived from the published n, mean and SD (computed by Codex): **C 50.6, E-path 52.2, D 60.7, B 207.8 ms**. Under RMS, C ranks first at Baku | Development, after Suzuka tuning |
| | Methods disagree by 10–23 m in the slow sector; 60 m ΔT steps of 147–274 ms are registration artefacts | Station error dominates at slow corners |
| **M05** (Baku, 15 laps) | Repeatable, driver-associated method offsets (E-path − D at T4: RUS −59.5, LEC +24.7 ms); a ~3 m driver difference for C at S2; D within-driver zone ranges 144–501 ms | Partly systematic error |

### 2.3 What is and is not established

- **Established:** at two development circuits, point errors at withheld lines are 34–61 ms (RMS) for the anchored or projected methods. The ranking is circuit- and metric-dependent, and model uncertainty is under-stated about 4×.
- **Not established:**
  - accuracy of elapsed times between lines;
  - the physical sources of error;
  - generalisation to unseen circuits;
  - corner-level resolution.
- **Tension, not resolved here.** M05 found driver-associated offsets at Baku. The Suzuka line errors show no detectable driver or team clustering (point estimates; see A.2 for the limits of that statement).

## 3. Research questions and hypothesis matrix

### 3.1 Research questions, scoped to what the data can identify

| RQ | Question, as scoped after review | Priority |
|---|---|---|
| **RQ1** | Which error signatures (lap-level time shift, constant station offset, line-station error, path or speed-scale error, gap error) are **consistent or inconsistent** with held-out line and sector-duration errors, under explicit model restrictions? I will report design rank, conditioning and leverage. Where alternatives are not separable with three lines, I will say so | **1** |
| **RQ2** | Does a candidate predict withheld sector durations and line crossings better than **frozen D**, with a same-session calibration fleet (the deployed setting), on circuits not used for selection? | 2 |
| **RQ3** | Are **checkpoint** uncertainty bands (at lines and for withheld sectors) calibrated on held-out circuits? | 2 |
| **RQ4** | Exploratory: how do checkpoint errors associate with circuit and session characteristics in the sampled conditions? | 3 |
| **RQ5** | What resolution is achieved **at checkpoints** (lines, withheld sectors)? Under explicitly conditional scenarios, what would it imply for corners? | 3 |
| **RQ6** | What implementation gives **equivalent** results at a cost that makes multi-circuit work feasible, measured on real workloads? | 1 (enabling) |

**Dependencies:** RQ1 and RQ6 first; RQ2/RQ3 share one model; RQ4 needs circuits; RQ5 synthesises. Physical mechanism attribution, adoption of a method, and corner resolution are **three separate decisions** (§10).

### 3.2 Identifiability: what three lines can and cannot separate

**[Calc, following Codex finding 1.]** At a known crossing j on lap ℓ, a first-order station residual is

  r_ℓj = q_ℓj·τ_ℓ + b_ℓj + p_ℓj − d_j + ε_ℓj

| Symbol | Meaning |
|---|---|
| q | reference-station rate at the crossing |
| τ | position-to-official time offset |
| b | spatial (station) bias |
| p | path or speed-integral error |
| d | line-station error |

**What this means for the design:**
- With unrestricted b and p, any τ can be traded for a speed-shaped change in b + p, so the terms are **not identifiable** in general.
- They become distinguishable only under stated restrictions: for example, b constant in metres per lap or driver, d constant per line and session, and p smooth. They also need **within-line speed variation** across laps, or across lines and circuits.
- Start and finish are two crossings of the **same** physical line.
- The design therefore reports which restrictions each conclusion relies on. It tests competing restricted models by **out-of-sample prediction**, not by in-sample fit.

### 3.3 Hypothesis matrix

**Definitions:**
- Point error at a withheld line: e = t̂ − t_official.
- Duration error: e_dur = (t̂_S2 − t̂_S1) − (t_S2 − t_S1).
- Interpolation over retained anchors: I.
- Reference-station rate: q.

**Table A: mechanism, prediction and falsification**

| ID | Hypothesis | Explanation | Observable prediction | Falsified (or not supported) if |
|---|---|---|---|---|
| **H0** | **Null:** the tested methods do not reach the **checkpoint benchmark B50**: an owner-chosen accuracy level, **not** a necessary condition for corner resolution (changed after cycle 3) | Feed resolution, snapped X/Y and unexplained error | The B50 method's per-lap withheld-sector duration RMS exceeds 50 / (2·√2) = 17.68 ms (unrounded) on at least one primary validation circuit (§10.1, R-B50) | B50 met on every primary validation circuit. **B50 has no stated implication for corners in either direction:** sector error can exceed it while a corner duration is accurate, and checkpoints cannot see errors that vanish at the lines (§7.2) |
| **H1** | A **per-lap time shift τ** between the position feed and the official clock | Separate systems; per-lap latency | (a) C: e ≈ −τ at both lines, so C's duration error is unaffected. (b) D: **e ≈ τ·(I q_i / q_j − 1)** (sign corrected after review), informative only where \|1 − I q_i / q_j\| ≥ 0.15. (c) τ fitted from start/finish predicts S1 and S2 point errors jointly | The mechanism gate in §10.1 fails (**M1 and M2 decide; M3 is supporting only**); **or** E2 shows the gate is non-diagnostic (R-E2) |
| **H2** | The offset drifts within a lap | Clock-rate mismatch | Duration errors trend with sector duration | No LOCO improvement from a drift term (deferred until H1 is supported) |
| **H3** | A **constant station offset** (metres) per lap, driver or car | Antenna or transponder reference point; driven line against snapped X/Y | A constant-metre term predicts withheld errors as well as or better than τ. Clustering by driver or team in **metres** | Constant-metre term no better than the zero-correction control; ICC upper CI < 0.10 in metres across ≥ 6 sessions |
| **H4** | Line-station error d_j | Line station is a median of telemetry stations | A common bias at each line and session, differing by method | Cross-fitted line means do not predict held-out errors. (A zero mean after another correction is **not** evidence, because that correction may have absorbed d) |
| **H5** | Path-length or speed-scale error | Driven line ≠ reference; speed calibration | C and B duration error grows with sector length and integrated curvature | No association across circuits. (Two-line withholding also changes leverage, so this is exploratory) |
| **H6** | Gaps and frozen frames | Integration over unobserved intervals | Error grows with gap duration near lines and in sectors | No association across ≥ 6 sessions |
| **H7** | **Simple is enough** | Error is dominated by a few low-dimensional terms | The best simple model (zero, τ or constant-metre) is within 3 ms of any richer model | A richer model beats the best simple model by ≥ 5 ms circuit-weighted duration RMS under nested LOCO |
| **H8** | The ranking depends on the circuit | Line placement, speed profile and sampling differ (already seen: C first at Baku under RMS, D first at Suzuka) | Between-circuit SD of paired differences > their mean | Paired differences have the same sign on ≥ 80% of circuits |
| **H9** | Checkpoint uncertainty is predictable from speed, gaps and anchor distance | Components scale with known quantities | A speed-only band beats a constant band on interval score, with 90–98% coverage on held-out circuits | Coverage outside 85–99%, or no interval-score gain over constant |
| **H10** | Car-feed lag (or car-to-position relative lag) varies by session | Feed processing | An anchor-free relative-lag diagnostic varies between sessions and predicts error | Flat relative lag and flat line sensitivity |
| **H11** (added after review) | **Crossing definition:** the official crossing is triggered at the transponder, while telemetry refers to another car point | Fixed along-car offset; geometry-dependent at curved lines | A constant metre offset at each line, the same for all laps and drivers of a car design; varying with line curvature across circuits | No line-level metre offset after cross-fitting |
| **H12** (added) | **Timestamp processing:** derived or interpolated official times, padding or feed merging | FastF1 processing; duplicated boundaries | Errors concentrate at run boundaries, at laps with reconstructed times, or depend on sample-grid phase | No association in the field audit (Stage 0a) |

**Table B: data, experiment, baseline, metric, confounders and cost**

| ID | Data | Experiment | Comparator | Metric | Confounders | Cost |
|---|---|---|---|---|---|---|
| H0 | All | Synthesis (§7, §10) | Official sectors only | Checkpoint resolution; conditional scenarios | Off-line error structure | — |
| H1 | Suzuka, Baku; then development | E1 joint prediction; E2 semi-synthetic recovery | Cross-fitted line mean; zero-correction | Held-out squared-error reduction; signed slope | H3, H4, H11 aliasing; speed-proxy error (car speed vs q) | Minutes |
| H3/H11 | Same | Constant-metre and line-offset models | Same | Same; ICC in metres with CIs | Run, tyre set, team | Minutes |
| H4 | Same | Cross-fitted line means | Zero | Held-out prediction | H1, H11 | Minutes |
| H5/H6 | ≥ 6 circuits | Regression of duration error on length, curvature, gaps | No covariate | Slope with circuit-clustered CI | Line placement | Negligible |
| H7 | Development pool | Nested LOCO | Best simple model | Duration RMS | Selection | Included |
| H8 | ≥ 6 circuits | Circuit effects | Fixed effect | Between-circuit SD | Season, format | Included |
| H9 | ≥ 6 circuits | Constant, then speed-only bands, nested | Constant σ | Coverage, interval score | Heavy tails | Minutes |
| H10 | Development | Anchor-free relative-lag diagnostic | 0.09 s | Variation; held-out error | τ, H11 | Minutes |
| H12 | Suzuka, Baku | Official-field and timestamp audit | — | Inconsistency counts | — | Minutes |

## 4. Cross-circuit sampling and data-split strategy

### 4.1 Binding constraints [Fact]

From [`m02-validation-protocol.md`](../../m02-validation-protocol.md) (a draft, not frozen):
- **Development:** Suzuka 2025 Q. Baku 2026 Q has since been used for development (M03–M05).
- **Validation:** 2025 Monza Q, Hungaroring Q, Spa SQ + Q, evaluated once after freezing, with at most one documented revision.
- **Sealed test:** 2025 Monaco Q, Interlagos Q, opened once.
- **Splits by whole session.**
- **Nothing reserved is downloaded** until the four §9 gate conditions hold and the protocol is approved.
- **Undecided:** whether these roles carry forward under D-009.

**I have not downloaded, opened or inspected any reserved session.** Only the Suzuka 2025 Q and Baku 2026 Q caches exist locally (directory listing only).

### 4.2 Units, leakage and availability

**Hierarchy:** season → event (circuit, configuration, year) → session → team → driver → run → lap → line event.

**The cross-circuit replication unit is the circuit.** Results are **circuit-weighted**: sessions of the same circuit are averaged first.

**Deployed setting.** In battle analysis, the reference and line stations are always built from the **same session's** other laps. M06 claims are therefore scoped to prediction **with a same-session calibration fleet**. They are not claims of portable geometry, or of prediction when a whole line is unavailable.

**Availability table** [Prop, frozen with F0 before Stage 0 implementation, §10.1]. For each method, the table lists the inputs available when scoring a target:
- anchors by mask;
- other teams' laps for the reference and line stations;
- the driver's other runs, past only or all;
- car and position samples, with padding limits.

**Leakage controls:**

| Path | Control |
|---|---|
| Target team in reference or line stations | LOTO (existing), kept for every session |
| Target line, or an **equivalent field**, in the fit | **All interior fields of the scored lap are masked together:** `Sector1SessionTime`, `Sector2SessionTime`, `Sector1Time`, `Sector2Time`, `Sector3Time`. Start and finish give the lap time, so any retained outer-sector duration would reconstruct the target. Masking happens **upstream**, before the adapter output, cohort selection and feature construction. The **perturbation test** replaces the masked fields with random values at that point and asserts that the cohort, the fitted trajectory and every predictive feature are bit-identical |
| Cohort conditioned on the target | **Label availability and predictive eligibility are separate.** Label availability: both interior session times present, and consistent with `Sector2Time` to ≤ 1 ms. Predictive eligibility: M02 alignment eligibility, with the position-proximity check applied **only to the retained anchors** (start, finish), plus M05 cleaning. The scored cohort is the intersection, fixed before any method runs and identical for all methods |
| Target line deliberately included | Canary **only for methods that use that anchor near-hard** (D, near-hard E): it must give ≈ 0 error. Not applicable to A, B or C at interior lines, or to soft-anchor E |
| Padding across adjacent laps or runs | Padding limited to the target lap's own data, or its extent recorded; adjacent-lap samples never come from another run |
| Features computed at the true target time (speed or gap at t_official) | Allowed for retrospective diagnostics only. **Predictive** bands use only features available at the predicted crossing |
| Same circuit, other years | Splits grouped by circuit. Reserved circuits are excluded from development in every year (decision D1) |
| Reconfigured circuits | A configuration ID is recorded, and references are never pooled across configurations |
| Hyperparameters, method choice, bias correction, variance calibration | **All fitted inside each outer LOCO fold** (nested). No protected circuit informs any choice |
| Driver-history terms (if ever used) | Past runs only, stated in the availability table |
| Overlapping LOTO calibration sets | Treated as dependence: inference clusters at circuit level |
| Caches | Keyed by raw-input identity, cleaning mode, fold, configuration and anchor mask |
| Outcome-driven selection | Frozen selection procedure (§4.4); failures reported in place for protected tiers |

### 4.3 Representing circuits

**Before selection** [Prop]. Freeze F1 (before any Stage 1 download) fixes the eligible calendar, data sources, descriptor definitions, missing-descriptor rules, scaling, strata and replacement rules. Public descriptors:
- lap length;
- street or permanent;
- configuration and year of last change;
- corner count and approximate slow-corner count;
- longest full-throttle section;
- sector-line placement where official maps show it.

**Previous-season pole speed is only a pace proxy.** It is a poor proxy for speed at S1 and S2.

**After download** (covariates only, never for re-selection):
- fraction of lap below 100 / 150 km/h;
- braking events;
- **speed at each line**;
- line spacing;
- cadence, gaps, frozen-frame prevalence;
- eligible-lap yield;
- weather and track status.

**Actual line-speed support is reported.** Strata with no slow lines are declared unsupported.

### 4.4 Tiers, selection order and looks

**Selection order** [Prop]:
1. Freeze the procedure.
2. Exclude the fixed reserved panels, which are **not** drawn. Under Option B only, draw the internal-holdout circuits at random within strata.
3. Then choose development circuits greedily (k-centre / maximin) from the remainder.
4. Record everything in the decision log before any download.

**Option A (recommended).** No internal holdout tier. Development uses nested LOCO, and every result is labelled development.

**Option B.** An internal holdout of about 4 circuits, drawn at random within strata **before** development selection and **frozen before first access**. One look. If its result is used to revise anything, it is reclassified as development and the revised method faces only the reserved panel.

I recommend **Option A**. Option B adds one look of modest value (about four circuits) at the cost of complexity and an easy-to-misuse revision path.

| Tier | Contents | Use | Looks |
|---|---|---|---|
| Development | Suzuka, Baku, then up to ~10 non-reserved circuits | Implementation, nested LOCO selection and calibration | Recorded |
| (Internal holdout) | Option B only | One pre-validation check | 1, then development if used |
| **Validation (unchanged)** | 2025 Monza Q, Hungaroring Q, Spa SQ + Q: **3 circuits, 4 sessions**. **Primary result: the three Q sessions.** Spa SQ is reported separately as secondary | One-shot confirmation; circuit-weighted; claims limited to this fixed panel | 1 (+1 documented revision, as the existing draft allows) |
| **Sealed test (unchanged)** | 2025 Monaco Q, Interlagos Q | Final, once | 1 |
| Application | Remaining calendar | Descriptive atlas; battle analysis with frozen methods | After the sealed test |

**What happens after validation** (pre-registered):
- **Validation pass:** the method is frozen, and the sealed test is opened once. **Adoption requires the sealed test to pass the same criteria** (§10, V1–V3).
- **Validation fail:** the method is **not adopted**, and the failure is published.
- **One documented revision is permitted** (existing draft rule). The revised method is evaluated on the sealed test only. It is adopted only if the sealed test passes V1–V3, and it is labelled "adopted after one revision; validation failed".
- **Quality failures in protected tiers** are reported in place, never replaced.

**Representativeness without substitution.** The development pool should cover the characteristic ranges of the reserved circuits (very slow street, slow twisty, very fast, long mixed, short with elevation) using other circuits. These are coverage analogues only. They never replace or stand in for a reserved session. Excluding reserved circuits in every year may remove unique combinations of speed, layout and line placement. That loss is **unknown** and will be reported as unsupported strata.

**How many circuits** [Calc, corrected after review]:
- Assume a between-circuit SD of 8 ms for a paired difference (itself unmeasured [Unk]). The standard error is 8/√k: **2.41 ms at k = 11**, so the 2-SE half-width is about **4.8 ms** (corrected after cycle 2). A 5 ms effect then sits at the edge of resolution, with only about 50% power.
- 80% power at two-sided 5% needs about **21** circuits [(1.96 + 0.84)² × (8/5)² ≈ 20.1]. A 2.5 ms half-width would need about 41.
- **Conclusion.** 10–12 development circuits is a **development budget**, not a confirmatory design. Confirmatory claims rest on the fixed reserved panel and are limited accordingly.

### 4.5 Seasons, formats, conditions

- FastF1 position and car data are documented from 2018 [local availability unverified]. Season is a covariate, and 2026 regulations differ.
- Q primary, SQ secondary (separate).
- Wet or mixed sessions are analysed separately.
- Every session builds its own LOTO references.

### 4.6 Acquisition, storage and quality gates [Prop; nothing acquired]

**Acquisition sequence:**

| Step | Sessions | Size [Calc: ~45 MB per Q session; measured 42 / 44 MB] | Gate |
|---|---|---|---|
| 0 | None | 0 | — |
| 1 | 4 development | ~0.2 GB | G1 + owner |
| 2 | +4–6 development | ~0.3 GB | G2 + owner |
| 3 | Validation | ~0.2 GB | Amendment frozen + owner |
| 4 | Sealed | ~0.1 GB | Validation complete |
| 5 | Calendar 2018–2026 (~230 sessions) | ~10 GB | Sealed complete + owner |

Disk has 326 GB free [Fact]. Caches stay git-ignored, and only reviewed summaries are published.

**Development-session quality gates** (pre-specified; development replacements follow the frozen list and are recorded):
- ≥ 40 alignment-eligible laps and ≥ 8 teams;
- timing events on ≥ 90% of laps;
- median cadence ≤ 0.35 s;
- frozen-frame prevalence reported;
- line-station spread across LOTO folds reported, never used for selection.

## 5. Candidate method designs

**Simplest first.** Richer models are built only when a simpler one fails a **specific** prediction. All are opt-in. **Legacy reproduction paths (M04 historical processing; M05 cleaned registration) stay separate from M06 paths**, and M06 always removes frozen frames before registration.

**Definitions under any anchor mask.** Let m_k = σ_k − s_C(t_k) be C's station mismatch at each retained anchor k, q_k the reference-station rate of the C trajectory at t_k, and w_k = 1 / (s_g² + (q_k·s_τ)²).

| ID | Candidate | Exact definition | Role |
|---|---|---|---|
| **K0** | Zero correction | C as is | Control **and** adoption candidate ("simple wins") |
| **K1a** | Time shift | τ̂ = Σ w_k m_k q_k / Σ w_k q_k². Prediction: the C trajectory **translated exactly** in time by −τ̂ (not a first-order v·τ adjustment, not refitted) | Mechanism tests only. Under any mask it **ties K0 on durations by construction**, so it is not an adoption candidate for the primary metric |
| **K1b** | Constant-metre shift | b̂ = Σ w_k m_k / Σ w_k. Prediction: the C stations shifted by +b̂ | Tests H3/H11; adoption candidate |
| **K1c** | Time shift, then D | Apply D's linear-in-time station correction to the **K1a-translated** trajectory, using its residual mismatches at the retained anchors | Tests whether D's correction distorts durations; adoption candidate |
| **D-res** | D decomposition | D's correction split into its time-shift and residual parts | **Diagnostic only; never adopted** |
| **E-dist, E-path** | Existing (M04/M05 configuration, λ_c = 10⁷) | Path-term ablation and current E | Comparators |

**Frozen D** is defined as:
- the [`registration.py`](../../../src/apex/corners/registration.py) `DEFAULT_CONFIG` (lag 0.09 s, smoothing as published);
- frozen frames removed before registration (M06 path);
- per-session LOTO references built by `build_session_reference` with its published defaults (two iterations, 2.5 m grid, λ = 200).

**Why K1a alone cannot improve C's durations** [Calc]. A pure time shift moves C's trajectory along the time axis and leaves elapsed times between fixed stations unchanged. K1a can only improve point crossing times. For durations, the question is whether **anchored** methods (D) **distort** durations when they absorb a time shift with a linear-in-time station correction.

**Illustration** [Calc, first order]. Suppose τ = 30 ms, and the reference-station rate at both bracketing anchors is about 60 m/s. D's correction through a corner between them is then nearly constant, at about 1.8 m. A constant station shift δ changes a section's duration by δ·(1/v₂ − 1/v₁): about **49.5 ms** from 80 m/s at entry to 25 m/s at the apex. The sign depends on the direction of the shift. K1c tests this. D and K1c coincide when the **estimated** shift τ̂ is zero; a small true shift alone does not guarantee it.

**Deferred** until a simpler model fails a specific prediction:
- drift terms (H2);
- the E-τ hybrid (the old "K2"; soft anchors do not reproduce D's time interpolation, and a flexible c(u) can absorb a speed-shaped column);
- driver or car bias fields (the old "K3");
- banded path-term augmentation.

**Identifiability is checked, not assumed.** Each candidate reports design rank, condition number and leverage on the scored contrasts.

**K4, checkpoint uncertainty (H9)** [Prop]:
- Compare a **constant** band, then a **speed-only** band (σ² = σ_t² + (σ_m / v)²), on coverage **and** interval score.
- Richer variance models are added only if both fail.
- All variance parameters are fitted inside each outer LOCO fold.
- K4 is never a fallback deliverable if it fails its own gate.

**Teammates.** Teammates share a car **design** (same team), not a car. Car-level hypotheses are tested at team level with this caveat.

## 6. Benchmark and validation framework

### 6.1 Metrics fixed before any new result

**Primary metric: held-out sector-duration error** [Prop]. The scoring contract:
- **Fit:** each lap with **start and finish only** as anchors. All interior fields are masked upstream (§4.2).
- **Label:** `Sector2SessionTime − Sector1SessionTime`. Laps where this differs from `Sector2Time` by more than 1 ms are excluded from the cohort before scoring, identically for all methods, and counted.
- **Prediction:** t̂(σ_S2) − t̂(σ_S1) at the fold's line stations, using the raw (not cumulative-maximum) station trajectory.
- **Cohort:** the common cohort of §4.2, fixed before any method runs.
- **Aggregate:** per-session RMS over the cohort, then the mean of the sessions within a circuit, then the equal-weight mean over circuits.
- **Paired difference:** computed on the identical cohort, with the **same** circuit resamples for every method.

**Failures:** defined and scored by rule R-fail in §10.1, the only failure rule in this proposal.

**Why this is primary.** It is the only real ground truth of the **elapsed-time** type that corner claims depend on. It is harsher than deployment, because the anchor spacing is a full lap rather than about a third. I report that explicitly.

**Primary comparison.** Paired against **frozen D** (the published M04/M05 configuration), with the same anchor mask.
- Circuit-level cluster bootstrap with a fixed seed and 4,000 resamples.
- With few circuits, I also report named circuit effects and leave-one-circuit-out sensitivity.

**Key secondary metric: point crossing error** at a single withheld line (S1, then S2; M02b design), as RMS, bias, SD and tails, by line.

**Other secondary metrics:**
- station-equivalent error (e·q_line, m);
- coverage and 95% interval score of the checkpoint bands;
- delta roughness;
- non-monotone and failure counts. Because `time_at` uses a cumulative maximum, monotonicity is reported separately.

**Comparators:**
- **frozen D** (incumbent);
- **matched-tuned D and C**, with the same pre-declared search space and total selection budget as candidates;
- **C** (anchor-free);
- **E-path** (current E configuration) and **E-dist** (path ablation);
- the historical A, B and E-time once, for continuity.

Under the start/finish-only mask, every comparator is defined: A (start), B (start and finish), C (start seed only), D, E-dist and E-path (start and finish anchors), and K0–K1c as in §5. All are scored at the same two fold-level line stations.

"Official sectors only" is the **battle-level** baseline. It abstains from corner allocation and cannot enter a withheld-line ranking.

**Failures and abstentions** are scored **only** by the single failure rule in §10.1 (R-fail).

### 6.2 Test suite

| Test | Establishes | Does not establish |
|---|---|---|
| Real withheld sectors and lines (LOTO, masked inputs) | Checkpoint accuracy with same-session calibration | Accuracy inside corners |
| **Semi-synthetic, multiple generators**: real development references and **several real speed profiles per circuit**; generators preregistered (per-lap time shift; clock-free constant metre offset; line shifts; path and speed-scale error; car/position relative lag; gaps; frozen frames; mixtures) | Recovery and identifiability **under each generator**. Whether real-data tests can discriminate them | Real-data accuracy |
| **Adversarial generator**: a smooth station error that is **zero at all timing lines** and peaks in corners | Shows what checkpoint tests **cannot** detect | — |
| Simulator check | If any measured signatures inform generator settings, **omitted** diagnostics and circuits are checked without retuning | Not a licence to transfer |
| Official-field and clock audit (H11, H12) | Field consistency, reconstructed times, run boundaries, relative lag | — |
| Driver and team diagnostics | ICC in **metres** with CIs; line-specific effects; run and fold dependence | Driver skill |
| Gap stress | Error against gap duration and location | Absolute accuracy in gaps |
| Station perturbation | Section-time sensitivity (M05 sweep generalised) | — |
| Negative controls | ΔT_AA = 0; antisymmetry; τ̂ ≈ 0 under clock-free generators; target-perturbation invariance; anchor canary (where applicable); shuffled anchors | — |

**Reproducibility.** Every run writes a manifest: commit, FastF1 version, session roles, configuration hash, masks, seeds and reference hashes. Results are deterministic.

**Separating tuning from evaluation.** Tuning is nested LOCO only, and settings are frozen in the amendment before protected access.

**What I will not claim.** Checkpoint accuracy is not corner accuracy. Registered stations are not racing lines.

## 7. Uncertainty and resolving-power framework

### 7.1 Sources

| Source | Example | Estimation |
|---|---|---|
| Measurement | Jitter, quantisation | Model covariance |
| Model | Smoothing, path term, linearisation | Method spread; semi-synthetic error by generator |
| Systematic | τ, d, b, crossing-definition offset | Restricted models, cross-fitted; bracketed when not identifiable |
| Missing data | Gaps, removed frames | Gap terms; bridge stress tests |

### 7.2 Resolution

**For a section duration difference between laps A and B:**

  Var(u_A − u_B) = s_A² + s_B² − 2·Cov(u_A, u_B)

Each u is itself the difference of two endpoint errors.
- A constant time offset cancels within a lap.
- A constant **station** bias does not cancel, because the endpoint speeds differ.
- A **fixed differential bias** between drivers shifts the mean and is estimated or bracketed separately; it is not folded into a variance.
- The project's "2·SD" rule is a resolution convention with no stated detection power. M06 reports both the convention and the power for the pre-specified 50 ms effect.

| Tier | What it is | Label |
|---|---|---|
| **R1. Checkpoint** | Measured: withheld-sector duration errors and line errors | "measured at timing lines" |
| **R2. Conditional corner scenarios** | Checkpoint-calibrated components, propagated to corner sections under **stated** assumptions about the error structure (time shift; constant metre offset; smooth p). Shown as sensitivity to covariance and bias, **including the adversarial scenario** that checkpoints cannot see | "conditional scenario, not a measurement" |
| **R3. Bound** | Model-free statements of narrow scope (below) | "bound, narrow scope" |

**R3 bounds:**
- **Station disagreement.** If two methods place the **same sample** δ metres apart in the same coordinates, at least one is wrong by ≥ δ/2. This says nothing about the incumbent, about shared bias, or about durations.
- **Within-driver repeatability** is **descriptive only**. Var(T̂) = Var(T) + Var(u) + 2·Cov(T, u), and registration error can covary negatively with true time, so it is not an upper bound unless a non-negative covariance is justified.

**No corner claims in M06** (decided after cycle 2).
- An error that is zero at every timing line and peaks in a corner is invisible to every checkpoint test. Its plausible amplitude cannot be bounded from these data, so no data-driven pass gate for corner claims exists.
- M06 therefore reports corner-level results only as a **sensitivity analysis**: R2 scenario tables across an adversarial amplitude grid of 0, 0.5, 1 and 2 m peak station error. These carry no pass or fail decision.
- The only finite related test is **checkpoint benchmark B50** (R-B50): an owner-chosen accuracy level for sector durations, with **no implication for corners in either direction**. Corner claims stay prohibited until a future milestone obtains between-line ground truth.
- M06 will also not declare slow corners "unresolvable".

**Station arithmetic** [Calc] (single-lap time error from δσ):

| δσ \ speed | 300 km/h | 200 km/h | 120 km/h | 90 km/h | 70 km/h |
|---|---|---|---|---|---|
| 0.5 m | 6 ms | 9 ms | 15 ms | 20 ms | 26 ms |
| 1 m | 12 ms | 18 ms | 30 ms | 40 ms | 51 ms |
| 2 m | 24 ms | 36 ms | 60 ms | 80 ms | 103 ms |

## 8. Computational architecture and budget

### 8.1 Machine and measured costs

**Machine** [Fact]: Lenovo IdeaPad Slim 3 15AMN8, AMD Ryzen 3 7320U (4 cores, 8 threads), 7.3 GB RAM visible, 326 GB free disk, Python 3.13, numpy with OpenBLAS.

**Planning micro-benchmark** (Appendix A.1; one synthetic 5,504 m lap, best of 3; scratch code, not repository code):

| Method | Time per fit |
|---|---|
| B | < 1 ms |
| C | 0.31 s |
| D | 0.47 s |
| E-dist | 0.26 s |
| E-path | 0.81 s (2.03 s with covariance) |

**Dense against banded solve** of an identical **open** pentadiagonal system: 115 ms against 0.14 ms at m = 1,250, and 363 ms against 0.26 ms at m = 2,400, agreeing to 2e-11.

**What this does not cover:**
- the periodic reference fit is **cyclic**-banded (wrap-around entries);
- E-path solves a dense 2m system: a 4,800 × 4,800 float64 matrix is about **176 MiB** before copies;
- projection, reference building, I/O and tuning are not included.

**Historical** [Fact]: the M02b Suzuka run took 2,847 s (about 4,000 fits plus 12 references, a different method mix).

### 8.2 Budget [Calc; exact under stated assumptions]

**Assumptions:** L = 100–170 laps, K = 6 methods, W = 4 masks, so L·K·W = 2,400–4,080 fits per session.

| Time per fit | Per session | 12 sessions | 230 sessions |
|---|---|---|---|
| 0.7 s (current, approximate) | 28.0–47.6 min | 5.6–9.5 h | 107–183 h |
| 0.05 s (target, **unverified**) | 2.0–3.4 min | 0.40–0.68 h | 7.7–13.0 h |

**Excluded:** reference builds, tuning grids, K4 fits, sensitivities, failures and I/O.

**Savings available without new numerics:**
- B and C do not depend on the anchor mask, so they are computed once per lap;
- D reuses C's projection and smoothing.

**Memory.** Workers are limited by measured peak RAM, not assumed. The starting point is one worker; more are added only if profiling shows room.

### 8.3 Architecture [Prop]

**Opt-in modules**, separate from the legacy paths:

| Module | Purpose |
|---|---|
| `apex.validation.catalogue` | Session roles, configuration IDs, a **reserved-session guard** that refuses access unless the amendment is marked frozen and the step authorised |
| `apex.validation.masking` | The availability table, field masking, target-perturbation test |
| `apex.validation.splits` | LOTO, nested LOCO |
| `apex.validation.heldout` | Per-event and per-sector tables: line speed, q, gaps, anchor distances, run, team, failures |
| `apex.registration.shift` | K1a–K1c |
| `apex.alignment.banded` | Only after profiling: banded and cyclic-banded fits with selected inversion. Tests cover periodic boundaries, projection ties and wraparound, monotonicity, crossing times and interval covariance. numpy-only unless decision D6 approves scipy |
| `scripts/m06_*.py` | Thin drivers writing to `outputs/generated/m06/` |

## 9. Sequential implementation plan

| Stage | Work | New data | Compute |
|---|---|---|---|
| **0a** | **Official-field and clock audit** (H11, H12): LapStartTime against the previous Time; sector session times against durations; reconstructed or duplicated timestamps; relative car/position lag on disjoint windows | None | Minutes |
| **0b** | **Smallest dense harness:** catalogue and guard, masking and availability table, target-perturbation test, LOTO, per-event and per-sector tables. Reproduce the published Suzuka per-event table (≤ 0.5 ms) and the published Baku aggregates (the per-event Baku comparator must be regenerated) | None | ~1 h |
| **0c** | **Profile** a full development session: reference, fits, covariance, peak RAM | None | ~1 h |
| **0d, E1** | Pre-registered joint tests on Suzuka and Baku: H1 (corrected sign, leverage filter), H3/H11 constant-metre and line offsets, H4 cross-fitted line means; K0, K1a–c, D-res; primary duration metric | None | ~1 h |
| **0e, E2** | Semi-synthetic, multiple generators including clock-free and adversarial; recovery thresholds (§10) | None | < 1 h |
| **G1** | §10 | — | — |
| **1** | +4 development circuits (frozen selection); nested LOCO; K4 constant/speed bands; H8 | ~0.2 GB | ~1–2 h |
| **1b** | Banded kernel, only if 0c shows it is needed for Stage 2 | None | — |
| **G2** | §10 | — | — |
| **2** | +4–6 development circuits; amendment drafted with a rule-by-rule crosswalk; owner freeze | ~0.3 GB | ~2–4 h |
| **3** | Reserved validation, once | ~0.2 GB | < 1 h |
| **4** | Sealed test, once | ~0.1 GB | < 1 h |
| **5** | Calendar application | ~10 GB | Measured first |

## 10. Predefined acceptance and stopping criteria

**Adoption, mechanism and corner output are decided separately.** All terms in this table are defined in §10.1.

| Gate | Pass condition | If it fails |
|---|---|---|
| **0b** | R-repro, R-canary and R-perturb all pass | Fix the harness before any experiment |
| **E2** (before interpreting E1) | R-E2 passes for every circuit and amplitude | Mechanism tests are reported as **non-diagnostic**. This does **not** block the adoption path |
| **G1, mechanism** | R-mech: "supported" on both development sessions | "Not supported" or "inconclusive" (R-mech). Mechanism not attributed. **Does not block acquisition** |
| **G1, adoption** | R-adopt passes on **each** development session | **No new data for method development.** Report the Stage 0 result to the owner with options (stop or redesign) |
| **Stage 1 acquisition** | G1 adoption passes **and** owner approval (D8) | — |
| **G2** (≥ 6 circuits) | R-G2 (i)–(iv) | Stop method development. Frozen D stays the convention; bands are reported only if (iv) passed |
| **Stage 2 additions** | Any circuit added, or any revision made, after G2 means **G2 is re-evaluated on the enlarged pool** before the F2 freeze | Same as G2 |
| **Validation, then sealed** (one look each) | R-V (V1–V3), with the panel dispositions in R-V | Not adopted; published as is. Revision rules in §4.4 and R-V |
| **Corner output** | **No pass gate** (§7.2). Benchmark B50 reported as met or not met (R-B50), plus sensitivity tables | Corner claims remain prohibited |

### 10.1 Operational definitions (frozen as part of F0, §13)

**Freezes:**
- **F0** = this section, §4.2 (availability and masking) and §6.1 (scoring contract), frozen when the owner authorises Stage 0;
- **F1** = selection procedure, eligible calendar and descriptor table, frozen before any Stage 1 download;
- **F2** = protected-access amendment, frozen before validation.

#### Scoring and failures

**R-cross: crossing time.**
- Each method's **raw** station array must be strictly increasing on [σ_S1 − 50 m, σ_S2 + 50 m].
- The crossing time of station s is the linear interpolation of (σ, t) at the unique bracketing pair.
- Any other case is a failure.

**R-fail: failures.**
- **Definition.** A failure is an exception, missing coverage of either station, or an R-cross violation.
- **Fixed method set** for failure accounting: {frozen D, K0, K1b, K1c, E-path, E-dist}.
- **Scoring.** A failed lap stays in the cohort, and its error is set to **2 × the largest absolute error of frozen D** on that circuit's cohort. If D succeeds on no lap of the circuit, the penalty is 2 × the largest absolute error among the other methods in the set on that circuit.
- **Exclusions.** A lap on which every method in the set fails is removed for all methods. A circuit on which no method succeeds on any lap is removed and reported.
- **Failure comparison** (per session): a candidate's failure count must be ≤ frozen D's. The denominator is the cohort size.

#### Inference

**R-boot: bootstrap convention.**
- Percentile 95% intervals, 4,000 resamples, seed 20261126.
- **Circuit-cluster bootstrap** for cross-circuit statistics: circuits resampled with replacement; the statistic is the equal-weight circuit mean of (candidate − D) duration RMS, with the same resamples for all methods.
- **Driver-cluster bootstrap** within a session for M2/M3.
- A resample in which the statistic is undefined (for example zero predictor variance) is discarded and counted. If > 5% are discarded, the result is "inconclusive".

#### Mechanism (H1)

**R-mech.** Sign convention: m_k = σ_k − s_C(t_k), and τ̂ is the K1a estimator. A C trajectory that runs *a* seconds late gives τ̂ ≈ +a and C point errors ≈ +a. In §3.3's convention τ = −τ̂. (Signs corrected after cycle 3.)

| Test | Definition |
|---|---|
| **M1** | **Response:** C's point errors at S1 and S2 (C is mask-independent). **Predictor:** **+τ̂**, from the start and finish anchors only. **Comparator:** for a target lap of team T, the mean C error at that line over all **other teams'** laps, each evaluated with **team T's fold reference** (built without T), so no information from team T enters. **Statistic:** 1 − SSE(predictor) / SSE(comparator), pooled over S1 and S2. **Pass:** ≥ 0.25 |
| **M2** | **Statistic:** OLS slope (with intercept) of the M1 response on +τ̂, with an R-boot driver-cluster CI. **Pass:** the CI lies inside [0.5, 1.5] |
| **M3** (supporting; cannot overturn M1–M2) | D under single-line withholding. τ̂ from the three retained anchors of that mask. Predictor **τ̂·(1 − I q_i / q_j)**, where q_i is the C-trajectory rate at each retained anchor's official time, I is linear interpolation in time to the C-predicted crossing of line j, and q_j is the C-trajectory rate there. Contrasts with \|1 − I q_i / q_j\| ≥ 0.15 only; same slope rule |

**Inclusion and outcome:**
- Laps with an R-cross failure in C or D are excluded from M1–M3 and counted.
- **Per session:** "supported" if M1 and M2 pass. "Inconclusive" if < 30 laps, < 8 driver clusters, or R-boot is inconclusive. Otherwise "not supported".
- **Overall:** "supported" only if supported on both sessions. "Not supported" if not supported on either. Otherwise "inconclusive".

#### Semi-synthetic recovery (E2)

**R-E2: generators.**

| Generator | Injection |
|---|---|
| G-shift | τ ∈ {0, ±25, ±50} ms, applied to synthetic **position timestamps before projection** |
| G-metre | Constant station offset ∈ {±1, ±2} m |
| G-line | Line-station shift ±1 m |
| G-path | Speed scale 1.002–1.006 and lateral offset 0–3 m |
| G-lag | Car-to-position relative lag ±50 ms |
| G-mix | 25 ms shift + 1 m offset |

**Session construction:**
- Each simulated session has 10 teams × 2 drivers × 5 laps on one development circuit's reference.
- Speed profiles are drawn from that circuit's eligible real laps.
- LOTO references are built exactly as for real data.
- 20 sessions per generator, amplitude and circuit, with fixed seeds.

**Thresholds:**
- **Recovery** applies per signed amplitude **and** per circuit: median |τ̂ − τ_true| ≤ 10 ms and ≥ 90% correct sign.
- **False positives** apply per clock-free generator (G-metre, G-line, G-path, G-lag) **and** per circuit: ≤ 1 of 20 sessions "supported" under R-mech. Inconclusive sessions count as not supported.
- G-mix is reported as an identification limit, not gated.

#### Harness checks (0b)

**R-repro.**
- **Suzuka:** the historical single-line path (raw registration, M02b configuration) reproduces **every** published per-event error to ≤ 0.5 ms.
- **Baku:** the historical path reproduces the published `baku_heldout_summary.csv` per method: n exact; mean, SD, p90 and max to ≤ 0.5 ms.
- The M06 cleaned path is separate and is not compared with these.

**R-canary.** With the target line deliberately included, \|e\| ≤ 1 ms for ≥ 99% of events, for frozen D and near-hard E only.

**R-perturb.**
- **Labels** are computed in a separate, pristine branch from unperturbed fields.
- In the **predictive** branch, the masked fields are replaced with random values before adaptation. The predictive-eligibility set, trajectories and features must be bit-identical.
- Provider flags (`IsAccurate`, `Deleted`, `TrackStatus`, pit flags) are **used as given** and treated as label-availability conditions, identical for all methods.
- **Calibration laps** use full M02 alignment eligibility (all four events).
- **Padding** is the same session feed up to 6 s before start and after finish, excluding any sample from a different run.

#### Adoption and progression

**R-adopt.**
- **Candidate set:** {K0, K1b, K1c}.
- **Choice:** the simplest candidate (K0 < K1b < K1c) whose session duration RMS is within 1 ms of the set's lowest.
- **Pass on a session:** its duration RMS is ≥ 5 ms lower than frozen D's, **and** it passes the R-fail failure comparison.

**R-G2:**
- **Candidate choice:** inside each outer LOCO fold, chosen by R-adopt on the inner circuits.
- **Weighting:** sessions are averaged within a circuit, then circuits are weighted equally.
- **(i)** The circuit-weighted improvement over D is ≥ 5 ms, and the R-boot circuit-cluster CI upper bound is < 0.
- **(ii)** No circuit is worse than D by > 10%.
- **(iii)** R-fail comparison passes per session.
- **(iv) Bands** on the **duration** quantity only:
  - constant σ, against speed-only σ² = σ_t² + σ_m²·(1/q_S1² + 1/q_S2²), with q from the method's own trajectory at its predicted crossings and endpoints treated as independent;
  - parameters by Gaussian maximum likelihood on inner-fold residuals;
  - coverage = fraction of cohort laps with \|e\| ≤ 2σ̂;
  - interval score at α = 0.05;
  - both circuit-weighted;
  - **pass:** coverage in [0.90, 0.98] **and** a speed-only interval score lower than constant. Otherwise the constant band is reported if its coverage is in range.

**R-V** (validation, then sealed):
- **V1.** The circuit-weighted improvement over frozen D is ≥ 5 ms.
- **V2.** No circuit is worse than D.
- **V3.** Band coverage (R-G2 (iv) definition) is in [0.90, 0.98] on **each** circuit.
- Primary = Q sessions. Spa SQ is secondary.
- **Panel disposition:** if any primary circuit is missing, fails quality gates or is wet, the panel is **"inconclusive"**, not passed. The method is not adopted at that step, and the owner decides.
- **Sealed:** opened only after validation passes, or after one documented, owner-approved revision following a validation failure.

#### Corner benchmark

**R-B50.**
- **Method:** the one carried into validation, or frozen D if none.
- **Criterion:** its per-circuit duration RMS on each primary validation circuit, compared with 50 / (2·√2) = 17.68 ms, unrounded.
- **Report:** "met" only if met on every primary circuit. No corner implication is drawn.

### 10.2 Forking paths and compute

**Forking paths:**
- at most **3 shift/offset candidates** plus D-res and K4;
- **2 documented revisions** before G2;
- every variant reported.

**Compute.** Decisions on banded work and workers are gated on **measured** wall time and peak RAM from Stage 0c.

## 11. Risks, limitations and alternative outcomes

| Risk | Mitigation |
|---|---|
| No ground truth inside corners | R1/R2/R3 labelling; adversarial scenario shown explicitly |
| Three lines, few slow lines | Report identification limits and line-speed support; no R2 below the validated speed range |
| Fitted τ is a stand-in for something else | Separate mechanism gate; clock-free generators; constant-metre control |
| Simulator circularity | Multiple preregistered generators; omitted-diagnostic checks; results conditional on generator |
| Few circuits; small validation panel | Development-budget framing; named circuit effects; limited claims |
| Reserved-circuit exclusion leaves coverage gaps | Unsupported strata reported |
| Leakage through derived fields, padding or features | Availability table; masking; perturbation test |
| Feed or season differences | Covariates; stratified reporting |
| RAM | Profiling before parallelism |

**Alternative outcomes, all reportable:**
1. **A time shift exists and D distorts durations.** K1c improves durations over D in development and becomes the **candidate** to replace D. D is retired only if the candidate passes validation and sealed (R-V).
2. **Simple wins.** C (K0) is as good as anything (it already ranks first at Baku under RMS).
3. **Heterogeneity.** No single method is best, and the answer is per circuit characteristic.
4. **Null (H0).** No tested method reaches checkpoint benchmark B50 (duration RMS ≤ 17.68 ms on every primary validation circuit). Project APEX reports exact sector margins and repeatable observable behaviour as primary evidence, and says so prominently. Even if the condition **is** met, corner claims stay prohibited until between-line ground truth exists.

**Fixed limitations:**
- FastF1 is the only source.
- X/Y appear snapped to a model path.
- Brake is boolean, and throttle is not torque.
- Car, driver and conditions remain confounded in battles.

## 12. Independent Codex review: findings and responses

**Cycle 1** (job `task-mwy22qzl-r9u006`, read-only, 26 Nov 2026). Verdict: **"NOT READY"**. Codex reproduced the Suzuka correlations and ICCs, and confirmed most quoted numbers. It did not inspect the scratch benchmark or the machine measurements.

| # | Finding (Codex) | Severity · class | My assessment | Response |
|---|---|---|---|---|
| 1 | RQ1 under-identified: τ, b, p and d trade off with three lines | Blocking · methodological | **Agree** (algebra checked) | §3.1 rescoped; §3.2 identifiability statement; restricted models compared out of sample |
| 2 | H1(b) had the wrong sign; absolute-correlation gate could pass with the wrong sign | Blocking · verified defect | **Agree; my error** (re-derived: D's station at t_j is σ_j + τ(v_j − v_lin), so the crossing is early) | Sign corrected; signed slope, leverage filter, q instead of car speed |
| 3 | D's negative S1/S2 correlation arises from reciprocal withholding **without** any clock offset; correlations are weakly diagnostic; ICC in ms, not m | Important · methodological | **Agree; my reading in the first draft was wrong** (covariance −μ·Var(a) − λ·Var(b) < 0 checked) | A.2 corrected; joint start/finish fits; ICC in metres with CIs |
| 4 | Leakage via same-line other-team times, derived fields, padding, target-time features, future runs | Blocking · methodological | **Agree** | §4.2: deployed-setting scope, availability table, masking, perturbation test, scoped canary |
| 5 | Frozen incumbent, equal information, full comparator set, failure costs, monotonicity | Important · methodological | **Agree** | §6.1 |
| 6 | k = 11 (not 10) for the half-width; ~21 for 80% power; 8 ms is not a heterogeneity estimate; maximin is not a probability sample; validation is 3 circuits | Blocking · methodological | **Agree; my arithmetic error on k** | §4.4: development-budget framing, frozen selection order, circuit weighting, limited claims |
| 7 | Checkpoint point SD cannot give corner MDD; a time offset cancels within a lap; the H0 gate over-reached | Blocking · verified defect | **Agree** | **Primary metric changed to withheld-sector duration error**; R2 made conditional; universal H0 declaration removed; new A.3 |
| 8 | R3: disagreement bound valid only for the worst method's station; repeatability is not an upper bound | Important · verified defect | **Agree** | §7.2 rescoped |
| 9 | K2/K3/K4 premature; E-τ column only on position rows; "teammates share cars" wrong; K4 must be nested | Important · methodological | **Agree** | §5: simplest-first set; deferrals; wording fixed |
| 10 | Simulator check circular | Important · methodological | **Agree** | §6.2: multiple generators, adversarial generator, omitted-diagnostic checks |
| 11 | Budget excludes most pipeline costs; cyclic reference; E-path dense 2m; RAM | Important · verified defect | **Agree** | §8: exact figures, exclusions, profiling first, banded work gated |
| 12 | Freeze and one-look contradictions; replacement is selection; amendment crosswalk; legacy paths; Baku per-event comparator missing | Blocking · documentation | **Agree** | §4.4 Option A/B and pre-registered post-validation rules; §9 0b; §13 D4 |
| Num. | "Sensitivity flat ±1 ms" not confirmed as written | Documentation | **Agree** | §2.2 corrected |

**My own addition after the review** (Appendix A.3). C's S1→S2 duration error from the published Suzuka table is 34.9 ms RMS. So a per-lap time shift, even if real, does not explain C's duration error. I used it to set the primary metric's motivation. It is exploratory and from one session.

**Disagreements.** None. Codex's alternative thresholds (E2 recovery, the G1 mechanism gate, the 5 ms adoption threshold) are adopted as written.

**Cycle 2** (job `task-mwy2f8pt-jis0d1`, bounded verification of the revision). Verdict: **"NOT READY"**.

**Status of the cycle-1 findings:**
- **Resolved:** 1, 2, 8, 9, 10, 11.
- **Partly resolved:** 3, 4, 5, 6, 7, 12.

**Codex also verified independently:**
- A.3, from the published CSV: RMS 48.521 / 46.134 ms; duration mean −2.197, SD 35.032, RMS 34.926 ms;
- that C's S1 and S2 errors come from one trajectory (same fold reference; C ignores interior anchors). I had checked this separately in `scripts/m02b_suzuka_development.py`;
- the time-shift and 49.5 ms illustration claims, with first-order caveats.

| # | New finding (cycle 2) | Severity | Response |
|---|---|---|---|
| N1 | The scorer-side perturbation cannot detect upstream leakage. The existing eligibility filter checks position proximity at the **true** interior times. The label field is ambiguous | Blocking | §4.2: all interior fields masked upstream; label availability separated from predictive eligibility (proximity checked only at retained anchors); label defined as the session-time difference, with a ≤ 1 ms consistency rule (§6.1) |
| N2 | Primary score underdefined: estimators, correction order, frozen D configuration, E-path missing, failure cost could be undefined | Blocking | §5: exact estimators and order; frozen D pinned; D-res diagnostic only. §6.1: full scoring contract; deterministic failure rule; E-path listed |
| N3 | G1 not reproducible: K1a ties K0 on durations; K1b was its own control; M-gate response, cross-fit, cluster unit and q undefined | Blocking | §10: M1–M3 fully specified, with inconclusive rules. Adoption set {K0, K1b, K1c} with a deterministic simplest-within-1-ms choice. K1a mechanism-only |
| N4 | The corner gate has no finite pass condition; adversarial amplitude unbounded | Blocking | **Agree; design change:** no corner claims in M06; corner output is sensitivity analysis only; H0 recast as a finite necessary condition (§3.3, §7.2, §10). *Later relabelled as checkpoint benchmark B50 after cycle 3* |
| N5 | Protected-tier rules incomplete (draws, post-revision adoption, "where the sample supports", Spa SQ) | Important | §4.4: reserved panels not drawn; adoption needs sealed V1–V3; G2 CI always required (≥ 6 circuits); primary = Q sessions, SQ separate |
| N6 | Precision arithmetic: 2.41 ms at k = 11 is the SE (2-SE ≈ 4.8 ms); 2.5 ms half-width needs ~41 | Important | **Agree; my error.** §4.4 corrected |
| Partial 3 | "Is mechanical" overstated | — | A.2: "can arise mechanically; not diagnostic" |

**Cycle 3** (job `task-mwy2melk-v00qqy`, final cycle). Verdict: **"READY AFTER CHANGES"**.

**Status after cycle 2:**
- **Resolved:** N4, N6, 3 and 6.
- **Partly resolved:** N1, N2, N3, N5, 4, 5, 7 and 12. All of these were operational-definition gaps that could let two implementers reach different decisions.
- **Re-verified by Codex:** the A.3 values (34.926 ms) and the Baku RMS values.

**The bound of three cycles is now used.** I resolved the items below in the final text. **They have not been re-reviewed by Codex,** and the owner may request one bounded verification.

| Cycle 3 item | Response |
|---|---|
| **H1 predictor signs reversed in M1 and M3** (Codex: for K1a's estimator, a late C trajectory gives τ̂ ≈ +a and error +a) | **Agree; my error, verified algebraically.** M1 predictor is **+τ̂**; M3 predictor is **τ̂·(1 − I q_i / q_j)**; the convention is stated in R-mech |
| Two conflicting failure penalties; undefined crossing rule, method set, denominator, all-fail circuit | One rule, **R-fail**; **R-cross** defined; the 99th-percentile rule deleted |
| Coverage and band calculation undefined | R-G2 (iv): duration quantity, constant against speed-only, ML in inner folds, coverage and interval score definitions |
| M1–M3 details (mask for M3, q, comparator leakage via other folds, bootstrap, degenerate resamples, M3 role, session combination) | **R-mech** and **R-boot**. The comparator uses team T's fold reference for every other team's lap; M3 is supporting only |
| E2 under-specified | **R-E2**: generators, injection point, session construction, per-amplitude, per-generator and per-circuit thresholds, inconclusive handling |
| 0b: Baku requirement inconsistent; perturbation and label conflict; derived flags; padding | **R-repro**, **R-canary**, **R-perturb** (pristine label branch; provider flags used as given; padding rule) |
| G2 inner candidate set, weighting, CI, Stage 2 re-evaluation | **R-G2**; the gate table requires G2 again after any addition or revision |
| V1–V3 dispositions for missing, unusable or wet circuits; sealed after failure; §11 retiring D too early | **R-V** ("inconclusive" panel; sealed only after a pass or an owner-approved revision); §11 corrected |
| Acquisition when adoption passes but mechanism or E2 fails | The gate table: mechanism and E2 do not block acquisition; adoption does |
| Freeze order | **F0** (Stage 0), **F1** (Stage 1 selection), **F2** (protected access); D7, D10 and D4 updated |
| Minor: sensitivity range 42.9–44.3 ms; A/B values are duration biases | Corrected |

**Disagreement raised by Codex, now resolved in its favour.** Codex disagreed with calling 17.7 ms a **necessary** condition for corner resolution. Error elsewhere in a sector can push the sector duration over the threshold while a corner's duration is accurate, so no stated relation makes it necessary.

**I agree.** The threshold is relabelled as an owner-chosen **checkpoint benchmark (B50)** with no corner implication (§3.3, §7.2, R-B50, D12). Both agents agree that corner claims are withheld and the conditional scenarios are published.

**Outstanding disagreements: none.**

## 13. Decisions requiring owner approval

| # | Decision | Recommendation |
|---|---|---|
| D1 | Reserved circuits are excluded from development **in every season and configuration** (a tightening) | Approve |
| D2 | The 2025 validation and sealed roles carry forward under D-009 into M06 | Approve, unchanged |
| D3 | Internal holdout: **Option A** (none; nested LOCO) or **Option B** (frozen before first access; reclassified as development if used to revise) | Option A |
| D4 | An **M06 amendment** to the M02 protocol, with a rule-by-rule crosswalk (tuning scope, roles and circuit grouping, primary metric, inference, quality rules, resolution rule, availability table, post-validation rules), frozen before protected access | Approve drafting at Stage 2 |
| D5 | Primary metric: circuit-weighted RMS of withheld S1→S2 duration error, paired against frozen D; point error key secondary | Approve |
| D6 | Declare scipy for banded and sparse algebra in `src/`, only if profiling shows the need, or keep numpy-only | Decide at Stage 1b |
| D7 | Authorise Stage 0 (no new data): 0a–0e, with **freeze F0** (§4.2, §6.1, §10.1) taking effect at authorisation | Approve |
| D8 | Stage 1 acquisition after G1 | Decide at G1 |
| D9 | Seasons 2018–2026; Q primary, SQ secondary; wet sessions separate | Approve |
| D10 | **Freeze F1**: selection procedure, eligible calendar and descriptor table, before any download | Decide at Stage 1 |
| D12 | **B50 benchmark**: confirm 50 ms (sector-duration RMS ≤ 17.68 ms) as the owner-chosen checkpoint benchmark, or choose another value before F0 | Approve 50 ms, or set another |
| D11 | After implementation is authorised, update the stale "M06 not authorized" lines (Appendix B) | Owner's choice |

---

## Appendix A. Planning measurements made for this proposal

These are planning diagnostics, **not M06 results**. Nothing was written to the repository except this proposal.

### A.1 Computational micro-benchmark

- **Code and data:** scratch code outside the repository, run once on 26 Nov 2026. One synthetic lap from `apex.alignment.synthetic`: 5,504 m, 364 car and 363 position samples, speed scale 1.004, lag 0.09 s. Best of 3.
- **Banded check:** `scipy.linalg.solveh_banded` (benchmark reference only) against `numpy.linalg.solve` on the identical **open** pentadiagonal system. Maximum difference 1.7e-12 (m = 1,250) and 2.1e-11 (m = 2,400).
- **Not benchmarked:** cyclic reference fits, E-path banded reformulation, projection, I/O.

### A.2 Published Suzuka held-out table: correlations and ICC

**Source:** [`suzuka_heldout_all_methods.csv`](../m02b/results/suzuka_heldout_all_methods.csv) (100 laps, 20 drivers, 10 teams). Codex reproduced these values independently.

| Method | ICC driver (S1 / S2) | ICC team (S1 / S2) | Within-lap corr(e_S1, e_S2) |
|---|---|---|---|
| C | −0.08 / −0.08 | −0.03 / −0.04 | +0.67 |
| D | −0.17 / −0.02 | −0.08 / −0.02 | −0.58 |
| E-path | −0.06 / +0.02 | −0.01 / +0.03 | +0.82 |

**Corrected reading** (after Codex findings 3 and cycle 2):
- **D's negative correlation can arise mechanically** under reciprocal withholding, even with independent errors. It is therefore **not diagnostic** of H1. The CSV alone cannot say how much of the observed value is mechanical.
- **The C and E-path correlations show a shared per-lap component.** Its source is not identified: shared projection, smoothing, reference, event processing or a time shift could all produce it.
- **The ICCs do not exclude meaningful driver, run or driver-by-line effects.** They are point estimates (negative means none detected), on errors in milliseconds rather than metres.

### A.3 C's S1→S2 duration error from the same table

C uses no fitted timing anchors, so its S1 and S2 errors come from one trajectory, and e_S2 − e_S1 is its sector-2 duration error.

| Method | n | Point RMS S1 / S2 | Duration error: mean, SD, RMS | corr(e_S1, e_S2) |
|---|---|---|---|---|
| C | 100 | 48.5 / 46.1 ms | −2.2, 35.0, **34.9 ms** | +0.67 |

**Reading:**
- The shared per-lap component cancels in the duration, but about 35 ms of duration error remains over Suzuka's middle sector.
- A time-shift correction cannot reduce it.
- **Exploratory, one session, one long sector.**
- A and B also use the start anchor. Their large **mean duration errors** on the same S1→S2 quantity (−142 and −125 ms) reflect speed-integral scale error. They are not used here.

## Appendix B. Stale statements found during the audit

These are historical records. I have **not** edited them, and the restriction they state on M06 **implementation** remains operative until the owner decides (§13):
- [`CLAUDE.md`](../../../CLAUDE.md), current phase: "The milestone after M05 (M06) is not authorized."
- [`decision-log.md`](../../decision-log.md), M05 correction entry: "M06 remains unauthorized."

The owner's assignment of 26 Nov 2026 authorises **planning only**. These lines are not wrong about implementation. They are only incomplete about planning.
