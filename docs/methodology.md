# Methodology | Working research plan

**Status:** Design specification. Real Suzuka acquisition and exploratory figures are established; M02a/M02a.1 diagnostics were reported locally by the coding assistant. Validated alignment, corner extraction and empirical performance analysis remain pending.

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

Small generic numerical utilities may support the workflow before FastF1 session ingestion. These are **not yet empirical F1 findings**.

## M02 method and source decision, November 2026

Use **FastF1** as the primary provider. The reported M02a.1 comparison found matching sampled observations between OpenF1 and FastF1 for the initial two laps, so a second provider has no demonstrated independent measurement benefit.

**Method E remains provisional:** short-range timing shape informed by speed, shared spatial reference and official S1/S2/finish anchors. Official timing lines used as hard constraints are **calibration**, not independent validation. Validate using held-out lines/laps/sessions and independent synthetic geometry. Evaluate reference choice, correction stiffness, sparse samples, crossover branch selection and reported 100–200 ms slow-corner artifacts. Do not pretend provider X/Y can distinguish physical racing lines on the evidence now available, and do not force an integrated lap length to equal an official circuit length.

**Analysis design:** Relate valid behaviour features to validated segment-time outcomes across repeated laps. Account for correlated observations within driver/session/circuit when estimating confidence. Comparisons may show association; they cannot uniquely identify car versus driver causes.

**Precision boundary:** Preliminary diagnostics reported approximately 48 ms (1 sigma) pairwise timing-alignment uncertainty between sector anchors for one Suzuka case. This is not an independently audited or universal error bar. Report local effects only where their uncertainty permits defensible interpretation.
