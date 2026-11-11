# Track-section sensitivity analysis

**Maturity:** Numerical sensitivity baseline planned/prototyped; no real-session sensitivity results yet.

## Question

If the operational corner exit shifts by a small distance, or the downstream evaluation window length changes, do reported time advantages or rankings change?

## Procedure

1. Fix two positive speed profiles on a compatible spatial grid.
2. Evaluate candidate entry, exit and endpoint distances.
3. Calculate time differences over corner and downstream intervals.
4. Record signs, magnitude range and ranking changes relative to a chosen baseline.
5. Repeat later with alternative smoothing, interpolation and lap choices.
6. Identify whether differences exceed numerical error and are practically important.

## Important caution

A shifted endpoint **changes what segment is being measured**; it is not automatically measurement uncertainty. Separate boundary-definition sensitivity from statistical uncertainty.

## Acceptance tests

- Identical speeds yield zero for all boundaries.
- Constant speeds reproduce analytical results.
- Segment totals are additive within numerical tolerance.
- Invalid boundaries are rejected.
- Real-session examples remain pending.

## Relevance after M02b and D-009

- **Alignment, not boundary choice, currently limits section analysis.** M02b found that section ΔT in slow zones can change by 100–200 ms within about 100 m, depending on the alignment method ([M02b report §6.6](research/m02b/report.md#66-slow-corner-investigation-ver-lap-16-vs-nor-lap-14-illustrative-only)). Boundary sensitivity must therefore be evaluated *together with* alignment uncertainty. Otherwise a boundary placed inside a slow zone can produce apparent ranking changes that are really artefacts.
- **For qualifying battles ([D-009](decision-log.md#d-009-decisive-qualifying-margins-11-november-2026))**, the sensitivity analysis is applied to the deciding lap pair, and its results are reported alongside the resolved/unresolved status of each section.
