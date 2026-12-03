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
| [M08: Timing integrity](m08/README.md) | Whether position-feed faults or timing-label errors can mislead the measurements | Fault screens tested on planted faults, label counterfactuals, and a frozen evaluation on six unopened circuits |
| [M08A: Claim-level evidence](m08a/README.md) | Which findings can be presented, and how precisely, given what each depends on | Evidence governance with dependency-local restrictions, target-lap integrity diagnostics, regression and cache remediation, further label-pathway tests |
| [M09: Advanced corner analysis](m09/README.md) | What braking, corner speed, throttle and gear say about decisive qualifying battles across sessions | Six-phase corner measurements under four registration methods, an evidence gate, repeated-lap cohorts, three pre-registered hypotheses on a six-session panel |

**M07 outcome:** I closed the verified software and engineering implementation while recording that the research acceptance benchmark was **not met** (36/41 complete, 87.8%, against 90%). The research chapter preserves the original assessment and prospective checks alongside the final result. Earlier published results remain accessible in their chapter folders.

**M08 outcome:**
- **Measurement problems found.** I identified and screened a position-feed timing fault that had corrupted the Hockenheim circuit references. I also measured how timing-label errors move through FastF1.
- **Prospective evaluation.** Six unopened circuits were evaluated under a frozen protocol.
  - The position screen's gates passed where they could be judged; its no-harm gate was uninformative.
  - The uncertainty band's coverage was inside its target on the five circuits whose original pipeline worked. The gate is not evaluable on the full panel.
  - The K0 against D comparison was inconclusive.
- **R0.** The provider-label question (R0) remains formally unresolved.
- **Status.** This is development evidence, not validation on the protected sessions.

**M08A outcome:**
- **Claim-level qualification.** Every registered finding now carries separate software, measurement, inference and application records. An open problem restricts only the claims that depend on it ([evidence governance](../engineering/evidence-governance.md)).
- **Measurements.** COTA 2018's largest errors after reference repair are concentrated on laps whose own position stream disagrees with the official timing line. M08's G2 gap was a serialization effect (checked on Sochi 2020) and its G4 gap run metadata (offline default runs without figures, Hockenheim 2019 and Suzuka 2025). The provider-label question R0 is still unresolved.
- **Reserve check.** It could not run: FastF1 failed to load the reserve without signing in, and a later unauthenticated request to a previously acquired session returned HTTP 401. All M08 verdicts are unchanged.

**M09 outcome:**
- **Corner measurements.** About a quarter of deciding-lap corner comparisons hold one direction under all four registration methods. Across each pair's laps, the repeats are speeds and gears; no braking, lift, pickup or full-throttle location separates in any cohort.
- **Hypotheses.** H1 and H2 PASS as associations on the development panel; H3 is not evaluable.
- **Publication.** I released M09 into `main` through [PR #9](https://github.com/seanthengineer/project-apex/pull/9) as an owner-approved engineering milestone. Results are labelled by evidence level under [publication policy v2.0](../engineering/publication-policy.md), with [measurement-specific uncertainty](../engineering/measurement-uncertainty.md). The earlier independent review findings remain recorded, and the results are development evidence, not independently validated. No corner-time gain or causal explanation is presented as a finding.
- **R0.** The provider-label question is retired, still unresolved ([record](../docs/research/archive/r0-retired.md)).

## Engineering archive

Superseded approaches, retired investigations, earlier policy versions and review records are indexed in the [engineering archive](../docs/research/archive/README.md). The chapters above present the current research.

## Questions and evidence

My [research questions and hypotheses](questions-and-hypotheses.md) define what the observations are intended to test and which interpretations need independent evidence.

## Shared scientific foundation

The [theoretical framework](theoretical-framework/README.md) explains the vehicle dynamics, kinematics and measurement assumptions that support these experiments. The [methodology](../engineering/methodology.md) describes how I separate observations, derived signals, alignment models and interpretation.

## Research conventions

I identify the season, Grand Prix, session, drivers and deciding laps for each real-data result. Tables and figures include units, uncertainty and source information. I distinguish exact official timing from model-based estimates; I never promote a corner-time difference that the alignment data cannot resolve.
