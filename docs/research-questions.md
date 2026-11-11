# Research questions and testable hypotheses

**Status:** Research proposals, not verified results.

## Primary research question: timed performance

How do observable differences in braking, corner speed and acceleration relate to lap-time performance through corners and subsequent track sections, and how robust are these relationships across laps, drivers, cars and circuits?

**Primary outcomes:** differences in elapsed time through well-defined corner and connected-track sections, and their downstream evolution, only where spatial/timing reconstruction has adequate validation.

## Secondary research question: observable cornering behaviour

How do braking-status timing, entry/minimum/exit speeds, throttle application, gear choices and measurable speed-profile characteristics differ across comparable laps and corner types?

These are descriptions of **observable behaviour**, not proof of intrinsic driver style, tire grip, line choice or driver intent. Public FastF1 lacks direct steering angle, pedal brake pressure and high-precision lateral racing-line information.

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

## Comparison and replication plan

- **Within-driver repeated laps:** Investigate variation with driver and car identity held fixed; remain alert to fuel, tire age and track evolution.
- **Comparable teammates:** Reduce, but do not eliminate, machinery differences.
- **Cross-team comparisons:** Explore larger vehicle-driver contrasts without attributing them solely to the person driving.
- **Across tracks and sessions:** Evaluate generalizability across corner types, cars and seasons.

Suzuka 2025 VER/NOR is an exploratory example, not a mandated baseline. Pick laps based on cleanliness, coverage and the question under test. Investigate whether time differences exceed local measurement uncertainty, not merely whether the official finishing gap is small.

## H5: Observable behaviour-performance relationships

Entry, braking, minimum speed and exit characteristics may have differing associations with complete corner-plus-downstream elapsed time. Test on repeated, appropriate lap groupings. Avoid causal language.

## H6: Repeatability

Behaviour-performance associations may vary within drivers, between teammates, across cars and across circuit geometry. Quantify driver/session clustering, preselection bias and sensitivity before generalizing.

**M02 research gate:** FastF1 is the selected data source. Claude's local M02a/M02a.1 summaries report limitations of 2025 Suzuka alignment and no measurable OpenF1 advantage. Method E, using shared position reference plus official sector constraints, is an **experimental prototype**, not a validated corner-level estimator. The locally reported approximately 48 ms (1 sigma) pairwise timing uncertainty is case-specific and cannot be treated as a universal corner precision threshold.
