# Research questions and hypotheses

I investigate the engineering differences between qualifying laps that decide **pole position, advancement to Q3 and advancement to Q2**. The aim is to learn what observed braking, speed, throttle and corner-exit behavior can explain descriptively without mistaking a model estimate for an official timing measurement.

## Primary question

How do observable differences in braking, corner speed, throttle application and acceleration relate to performance differences between Formula One qualifying laps at critical competitive boundaries?

The comparison pairs come from the official qualifying classification and the correct rules for the season, not later grid penalties. I identify the actual counted deciding lap for each driver.

## Research outcomes and measurement scope

**Original timing objective:** investigate elapsed-time differences through defined corner and downstream sections. Official laps and sectors supply factual reference durations; reconstructed local times remain estimates. [M06](m06/README.md) and [M08](m08/README.md) establish why precise corner-time allocation is not resolved by the available evidence.

**Observable performance descriptors:** braking status, approach/minimum/exit speeds, throttle, gears and sampled downstream speed differences. I do not treat these channels as direct measurements of steering, tyre force, brake pressure or intent.

## Original research hypotheses

| Hypothesis | Prediction to investigate | Test and safeguard |
|---|---|---|
| **H1: Uneven margin distribution** | A narrow official qualifying margin may accumulate in a small number of sections | Compare section differences and their uncertainty with a uniform-accumulation reference; do not interpret unresolved sections |
| **H2: Offsetting sections** | A small lap gap may coexist with larger gains and losses of opposite signs | Report separately supported positive and negative section differences rather than using the lap total alone |
| **H3: Control-channel associations** | Supported performance differences may coincide with braking, speed or throttle descriptors | Examine associations across many battles with the confounders identified; avoid causal attribution |
| **H4: Battle type** | Pole and knockout-boundary battles may show different descriptive patterns | Stratify by qualifying segment, circuit and season; do not treat the categories as equivalent samples |

These are original research questions, not established findings. The [M09 panel](m09/README.md) specifies its own pre-registered hypotheses, tests and outcomes.

## Generalization and confounders

The study requires many sessions, circuits, teams and qualifying contexts to test whether a pattern recurs. Track evolution, tyre state, traffic, car performance and strategy can differ between the drivers. Repeated laps share stints and conditions, so they do not automatically count as independent observations.

I use [M03](m03/README.md) to define the official margins, [M04](m04/README.md) for observable corner behavior, [M05](m05/README.md) for repeatability, and [M06](m06/README.md) for timing accuracy. The [theoretical framework](theoretical-framework/README.md) explains the physical assumptions.
