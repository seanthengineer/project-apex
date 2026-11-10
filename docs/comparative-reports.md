# Comparative performance reports

**Maturity:** The report format and a synthetic-friendly baseline are being established. No genuine Formula 1 comparison report exists yet.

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
