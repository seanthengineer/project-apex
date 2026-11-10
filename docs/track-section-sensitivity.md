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
