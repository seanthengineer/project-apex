# Corner Influence Model | Proposed specification

**Maturity:** Design proposal, not an implemented or validated physics-based estimator.

## Problem

Comparing the minimum speed in a corner does not show where the lap-time difference subsequently changes. An engineering analysis should distinguish **corner-local differences** from **changes accumulated after a defined exit**.

## Inputs (proposed)

- Two compatible lap/segment speed profiles over a justified common track reference.
- Explicit corner entry, minimum-speed landmark, operational exit and downstream endpoint.
- Session/lap provenance, quality flags, smoothing/alignment settings, relevant confounder notes.

## Baseline quantities

Let `DeltaT(s) = T_A(s) − T_B(s)`, positive when A is slower.

- **Corner segment:** `DeltaT(s_exit) − DeltaT(s_entry)` seconds.
- **Downstream segment:** `DeltaT(s_end) − DeltaT(s_exit)` seconds.
- **Total segment:** `DeltaT(s_end) − DeltaT(s_entry)` seconds.

These additive quantities are baseline descriptive statistics, **not** a causal attribution of downstream time to the corner.

## Candidate future model

Potentially summarize where downstream divergence grows, levels off or reverses after the corner. The measure must specify:
- exact definition and units;
- behavior under equal constant-speed traces;
- whether a larger value implies an advantage or disadvantage;
- numerical integration and alignment requirements;
- sensitivity to distance and exit-boundary choice;
- advantages over the plain cumulative time-difference curve.

## Acceptance gates

1. Match analytically solvable synthetic profiles.
2. Verify measurement/provenance constraints against real FastF1 data.
3. Check alignment and threshold sensitivity.
4. Benchmark against elementary `DeltaT` metrics.
5. Reproduce findings in more than one session/track case.
6. State unresolved confounding and external validity limitations.

Until these gates pass, this remains a specification, not a finished model.

## Research scope and interpretation, November 2026

The model is subordinate to APEX's **primary lap-time performance outcome**. Observable braking, speed, throttle and gear differences are a secondary explanatory analysis. The proposed metric must show value over standard elapsed-time segment decomposition across **multiple comparable laps and circuits**, not just the exploratory Suzuka VER/NOR example.

Do not claim that downstream divergence was *caused* by exit-speed technique, that a single lap reveals inherent driving style, or that variation between different cars isolates a driver effect. Require independent held-out timing tests and uncertainty smaller than the effects the model purports to explain. Method E is currently a provisional alignment prototype, not independent validation of this model.
