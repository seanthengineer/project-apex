# Research questions and testable hypotheses

**Status:** Research proposals, not verified results.

## Empirical research question

How do observed variations in corner-entry, mid-corner and exit kinematics relate to cumulative time differences over the subsequent section of a Formula 1 circuit, and how stable are conclusions to corner geometry, lap selection, spatial alignment and preprocessing?

## H1: Exit speed and downstream timing

Laps with higher exit speed, under reasonably comparable operating conditions, may exhibit a lower elapsed time over the following section.

**Test:** Compare distance-aligned exit speeds and downstream `DeltaT`; stratify or disclose known confounders. The association is **not a causal estimate**.

## H2: Corner-only versus connected-section ranking

The apparent ranking between laps may change when the analysis boundary extends beyond the corner exit.

**Test:** Compare segment `DeltaT` rankings at the exit and at downstream checkpoints; quantify reversals across replicated corners and sessions.

## H3: Processing sensitivity

Estimated corner metrics may materially vary under plausible alignment, smoothing and boundary choices.

**Test:** Repeat calculations across a documented parameter grid, report range/sign flips and uncertainty rather than hiding variability.

## H4: Possible downstream persistence metric

A reproducible metric may summarize the evolution of the time difference downstream.

**Test:** Define units, baseline behavior and sensitivity in advance; compare against simpler time-delta statistics. Do not name an observed effect until the model is tested.

For the physical theory, see [approved framework](../research/theoretical-framework/README.md). For implementation boundaries, see [methodology](methodology.md).
