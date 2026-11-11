# Comparative performance reports

**Maturity:** This document specifies what a future performance-comparison report must contain. M02b produced a published methods report and numerical diagnostics, but **no validated driver-performance comparison** exists yet.

## Minimum report

Every eventual report must include:
- Question, lap pair, session and processing versions.
- A clear track-section start, exit boundary and downstream endpoint.
- Units and sign convention: **positive `T_A−T_B` means A is slower**.
- Entry-to-exit, exit-to-downstream and full segment time differences.
- Data availability, quality flags, alignment and preprocessing.
- Sensitivity range and explicit non-causal interpretation.

## Baseline before advanced metrics

Use integrated inverse-speed difference over a **common spatial reference**. Compare against an unmodified elapsed-time baseline if available.

## Reports we will not make yet

No "driver X is better at braking", friction-utilization percentage, measured downforce, or specific source of performance difference without supporting instrumentation and controls.

See [Corner Influence Model specification](corner-influence-model.md) and [validation protocol](validation.md).

## Dual-purpose report requirement, November 2026

Every future analysis should explicitly separate:

1. **Behavioural evidence (secondary):** What speed, braking-state, throttle and gear features were actually observed, how they were defined and how stable they are to preprocessing.
2. **Timed performance (primary):** Validated differences in elapsed time through a specified corner / downstream section, with clear sign, local error and uncertainty.
3. **Association and interpretation:** Whether a replicated, appropriate set of lap comparisons links these quantities, while documenting car, driver, track and session confounding.

Use repeated clean laps, compare within-driver and same-team cases where appropriate, and challenge results on other circuits. The Suzuka 2025 VER/NOR pair is an example, **not** the required sample or sufficient evidence of general driving style. The provisional sector-constrained Method E must first pass independent accuracy tests before producing publishable corner-time conclusions.

## Qualifying battle reports (D-009, planned format)

Under [Decisive Qualifying Margins](decision-log.md#d-009-decisive-qualifying-margins-11-november-2026), a battle report adds the following to the minimum report above:

1. **Battle identity:** season, event, session, category (A pole / B Q3 cut / C Q2 cut), the two drivers and positions from the **official classification**, and the deciding laps and segment.
2. **Exact official layer:** lap and sector time differences as published, with their sign.
3. **Estimated layer:** aligned section ΔT with calibrated uncertainty. Each section is marked *resolved* or *unresolved*, and unresolved sections are not interpreted.
4. **Behaviour layer:** observable brake status, speeds, throttle and gear around resolved sections only.
5. **Context:** tyre age and freshness, time in segment (track evolution), tow and traffic flags, and the car/team difference.
6. **Explicit statement** of what the battle does *not* show: in particular, that a small total gap does not localise the cause.

**Maturity:** no battle report exists yet. M02b found that current alignment does not resolve corner-scale differences reliably ([M02b](research/m02b/README.md)).
