# Methodology | Working research plan

**Status:** Design specification.
- **Established:** real Suzuka acquisition and exploratory figures; the M02a and M02a.1 diagnostics ([archived](research/m02-history/README.md)); the M02b alignment prototype and its development studies ([M02b](research/m02b/README.md)).
- **Pending:** validated alignment, corner extraction and empirical performance analysis.
- **Current research direction:** Decisive Qualifying Margins ([D-009](decision-log.md#d-009-decisive-qualifying-margins-11-november-2026)); see §9. Sections 1–8 describe the general analysis method, which still applies.

## 1. Select observations to answer two linked questions

The **primary outcome** is corner and connected-section elapsed time; observable braking, speeds, throttle and gear form the **secondary descriptive context**. Use repeated within-driver laps, same-team and cross-team comparisons, and multiple circuit types as appropriate. Do not treat Suzuka VER/NOR as mandatory. Record the year, event, session, driver, lap number and status, compound and stint (where available), weather and track conditions, and data-provider versions. Prefer clean laps under comparable circumstances. Identify traffic, pit activity, flags, degraded tires, differing cars, and energy deployment as confounders.

## 2. Inspect available measurements

Start with FastF1 Speed (km/h), Throttle (percent), Brake (boolean), nGear, RPM, available DRS if applicable, timestamps, and position X/Y/Z. Never assume all channels exist for all session years.

Convert speed to SI units: `v_m_s = Speed / 3.6`. Convert timestamps into consistent elapsed seconds.

## 3. Align laps spatially

For an initial numerical baseline, use a **common, strictly increasing distance grid** and positive speeds sampled on that grid. A generic lap's integrated driven distance is not necessarily a common circuit station across different racing lines. For comparisons, the track alignment must be independently justified.

Interpolation and filtering should be documented. Do not represent interpolated channels as new direct sensor readings.

## 4. Define corners operationally and describe driving behaviour

Use entry, minimum-speed, geometric/curvature proxies and exit as **distinct possible locations**. Specify explicit detection thresholds, a clear chosen exit reference and downstream interval. Validate visually and with manual reference cases before automatic segmentation claims. Extract documented behaviour descriptors (speed profiles, brake-on status, throttle progression and gear) but do not call them intrinsic driver style or measured forces.

## 5. Compute time differences

For a comparable spatial coordinate `s` and positive speed profiles:

```text
T_A(s) = integral from s0 to s of [1 / v_A(xi)] dxi
DeltaT(s) = T_A(s) - T_B(s)
```

Positive `DeltaT` means **A takes longer**. Approximate integrals numerically and compare against analytic constant-speed baselines. If different trajectories are evaluated by their own traveled arc lengths, additional alignment and path-length accounting are required.

## 6. Characterize downstream persistence

Evaluate segment time difference at operational corner exit and again at defined downstream checkpoints. A shift in the delta does not uniquely identify its physical cause. Compare against the simplest full-segment baseline and alternative segment boundaries.

## 7. Test sensitivity and uncertainty

Vary window boundaries, distance sampling, filtering and lap pairing. Report how much conclusions change, not merely the best-looking plot.

## 8. Interpret conservatively

Use "associated with" or "consistent with" unless a credible causal design supports stronger language. Estimate only quantities supported by observations. Report missing channels and uncontrolled confounders.

### Current implementation

The repository contains tested numerical utilities and the M02b alignment library, with synthetic tests and a Suzuka development study. These are **not validated corner-performance findings**. See the [M02b report](research/m02b/report.md) for what the implementation currently supports.

## M02 method and source decision, November 2026

Use **FastF1** as the primary provider. The reported M02a.1 comparison found matching sampled observations between OpenF1 and FastF1 for the initial two laps, so a second provider has no demonstrated independent measurement benefit.

**Method E remains provisional:** short-range timing shape informed by speed, shared spatial reference and official S1/S2/finish anchors. Official timing lines used as hard constraints are **calibration**, not independent validation. Validate using held-out lines/laps/sessions and independent synthetic geometry. Evaluate reference choice, correction stiffness, sparse samples, crossover branch selection and reported 100–200 ms slow-corner artifacts. Do not pretend provider X/Y can distinguish physical racing lines on the evidence now available, and do not force an integrated lap length to equal an official circuit length.

**Analysis design:** Relate valid behaviour features to validated segment-time outcomes across repeated laps. Account for correlated observations within driver/session/circuit when estimating confidence. Comparisons may show association; they cannot uniquely identify car versus driver causes.

**Precision boundary:** Claude's preliminary diagnostics reported approximately 48 ms (1 sigma) pairwise timing-alignment uncertainty between sector anchors for one Suzuka case. This is not an independently audited or universal error bar. Report local effects only where their uncertainty permits defensible interpretation.

**M02b update (development data only).** Method E was implemented and tested ([report](research/m02b/report.md)):
- On Suzuka, simpler Method D predicted withheld official timing lines more accurately: SD 33.5 vs 39.7 ms; paired difference +6.1 ms, 95% CI [+1.2, +10.1].
- E-path showed an unexplained −23 ms S2 bias.
- Its model uncertainty was under-stated about 4× until an empirical ~40 ms term was added.
- The driver-clustered pairwise held-out SD was about 54 ms.
- Slow-corner steps of 100–200 ms remain unresolved.

Neither method is validated, and the validation gate is not met.

## 9. Decisive Qualifying Margins (D-009, November 2026)

The approved research focus applies the method above to **consequential qualifying battles**. This section records design intent only; nothing here is implemented yet.

**Battle definition.**
- **Categories:**
  - A: pole, P1 vs P2 (Q3).
  - B: Q3 advancement, last through vs first out of Q2 (normally P10 vs P11).
  - C: Q2 advancement, last through vs first out of Q1 (normally P15 vs P16 with 20 entrants).
- **Positions** come from the official qualifying classification and session results, not post-penalty grids.
- **Laps** are the ones that set the deciding times in the relevant segment.
- **Season formats** (number of entrants and eliminations, sprint weekends) are handled by rule, not by hand.
- **Exclude and record** a battle when deciding laps are deleted, interrupted (red flag), affected by non-green status or missing telemetry.

**Two tiers of data.**
1. *Context and validation data:* many qualifying laps across sessions and circuits. Used to rank battles by margin, estimate alignment error and uncertainty from held-out timing lines, and describe variability.
2. *Detailed investigations:* selected battles, analysed section by section with resolved uncertainty.

**Selection integrity.** Battles are chosen by documented rules: margin, category, data quality. They are never chosen because a result looks interesting. Report every analysed battle.

**Analysis per battle.**
- Official lap and sector differences (exact).
- Aligned section ΔT with uncertainty (estimated), interpreted only where resolved.
- Observable behaviour around resolved sections (descriptive).
- Confounders: different cars, tyre age and freshness, track evolution between runs, tow and traffic, and the Q segment.

**Interpretation.**
- A small official gap does not show where the result was decided.
- Section differences are associations.
- Cross-team differences mix car and driver effects.
- Within-team battles reduce, but do not remove, machinery differences.

## Data gaps and unreliable samples (M05 correction, 26 Nov 2026)

**Rule.** Car samples judged unreliable (stale or frozen feed) are removed from every channel **before** registration. They stay unknown in every later step.

**Gap-aware rules** (`apex.corners.gaps`, opt-in `GapPolicy`):
- **Interpolation.** Speeds are interpolated only between time-adjacent retained samples.
- **Events.**
  - Transitions are found on each channel's known samples. Out-of-range throttle is unknown.
  - A bracket is widened wherever a removed or long (> 0.6 s) interval could hide a superseding transition.
  - An event that could be wholly hidden is reported as ambiguous.
- **Sustained states** need verified, contiguous support.
- **Derivatives** never span a gap.

**Bridging in registration.** The speed integral bridges each removed interval linearly in time; this is a model estimate. Its effect is stress-tested with extreme monotone histories (both directions, two acceleration limits, mixed all-gap scenarios). It is also compared with the position feed: a consistency check, not independent proof, because C and D still use car speed for projection and weights.

**M04.** These rules are opt-in, so published M04 results are reproduced unchanged.

**Details:** [M05 correction record](research/m05/correction-2026-11-26.md).
