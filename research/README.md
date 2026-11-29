# Project APEX research

I use experiments to determine which Formula One telemetry comparisons are defensible. Each investigation begins with a precise question, describes its data and methods, shows measured results and explains uncertainty. An unresolved or negative result remains part of the evidence.

## Investigations

| Chapter | Focus | Evidence |
|---|---|---|
| [M01: Exploring telemetry](m01/README.md) | Qualifying speed, brake, throttle and gear channels | Exploratory charts and source provenance |
| [M02: Track and timing alignment](m02/README.md) | Common circuit references and timing error | Synthetic checks and real-session diagnostics |
| [M03: Qualifying battle discovery](m03/README.md) | Pole, Q3 and Q2 cutoffs | Official classification, lap selection, ranked comparisons |
| [M04: Two-driver corner atlas](m04/README.md) | Entry, minimum speed, exit and downstream profiles | Full-circuit maps and corner-level figures |
| [M05: Repeatability](m05/README.md) | Variation across qualifying laps | Multi-lap figures and sensitivity tests |
| [M06: Registration accuracy](m06/README.md) | Reconstructing sector duration across circuits | Error distributions, uncertainty and falsification tests |
| [M07: Multi-season qualifying backend](m07/README.md) | Verifiable pole and knockout-cutoff comparisons across sessions | Official FIA classification checks, 20-session evaluation, 87.8% completion against a 90% target |

**M07 outcome:** I closed the verified software and engineering implementation while recording that the research acceptance benchmark was **not met** (36/41 complete, 87.8%, against 90%). The research chapter preserves the original assessment and prospective checks alongside the final result. Earlier published results remain accessible in their chapter folders.

## Questions and evidence

My [research questions and hypotheses](questions-and-hypotheses.md) define what the observations are intended to test and which interpretations need independent evidence.

## Shared scientific foundation

The [theoretical framework](theoretical-framework/README.md) explains the vehicle dynamics, kinematics and measurement assumptions that support these experiments. The [methodology](../engineering/methodology.md) describes how I separate observations, derived signals, alignment models and interpretation.

## Research conventions

I identify the season, Grand Prix, session, drivers and deciding laps for each real-data result. Tables and figures include units, uncertainty and source information. I distinguish exact official timing from model-based estimates; I never promote a corner-time difference that the alignment data cannot resolve.
