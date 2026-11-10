# Validation and testing protocol

**Status:** Protocol defined; the full physics model and real-session validation have not been completed.

## Numerical unit checks

- At constant speed `v` across length `S`, travel time must be `S / v`.
- When `v_A > v_B` everywhere on a common spatial grid, `T_A − T_B` must be negative.
- Identical speed profiles must yield zero delta.
- Reject non-finite and non-positive speeds, shape mismatches and non-increasing distance.
- Check trapezoidal integration against analytic constant-speed profiles and convergence on refined grids.

## Data checks before inference

- Validate unit conversions and consistent time origins.
- Inspect sampling gaps and duplicates.
- Document smoothing and interpolation settings.
- Confirm lap/session identity and selection criteria.
- Ensure that comparison windows align in track coordinates rather than merely in array index.

## Sensitivity protocol

Compare reasonable alternatives for corner entry, exit and downstream boundaries, sampling resolution and filtering parameters. Record whether effects change sign, ranking or practical magnitude.

## Acceptance before external claims

1. A numerical test suite with documented pass/fail evidence.
2. A real-session reproducible run with documented provenance.
3. At least one independent lap/segment baseline, not only self-consistency.
4. Sensitivity analysis and limitations alongside plots.
5. No causal attribution based only on observational telemetry.

Automated CI validates code-level checks, not real-world scientific validity by itself.
