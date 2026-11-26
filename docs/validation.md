# Validation and testing protocol

**Status:** Software checks are implemented, but scientific validation remains open. The [M02-specific protocol](m02-validation-protocol.md) is still a draft and has not been frozen. M02b was tested on synthetic cases and Suzuka development data only.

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

## M02 alignment and multi-lap research gates

- **FastF1 source:** OpenF1 and FastF1 appear to expose the same tested observations; provider agreement is not independent evidence.
- **Anchor leakage:** Official S1/S2/finish times used to fit Method E are constraints, not hold-out outcomes. Test at excluded timing lines and on independently selected laps/sessions.
- **Local uncertainty:** Claude's M02a report estimated roughly 48 ms (1 sigma) pairwise internal alignment uncertainty in the initial case. Investigate local accuracy, correction stiffness, reference selection, incomplete feeds and reported 100–200 ms slow-corner steps separately. Do not label those steps "within" a 48 ms band without actual calculations.
- **M02b outcome (development data, leave-one-team-out):** details in [M02b report](research/m02b/report.md).
  - Method D beat E-path at withheld official timing lines.
  - The E-path model uncertainty was under-stated about 4× on real data, despite good synthetic calibration.
  - Slow-corner steps persisted.
  - Validation sessions remain **undownloaded**, and the [protocol](m02-validation-protocol.md) gate is **not met**.
- **Geometry:** Test noisy samples, incomplete coverage, alternative trajectories and figure-eight crossover branch selection with synthetic known-answer tracks. Do not infer lateral racing lines from provider coordinates that appear track-snapped.
- **Behaviour feature validity:** Check that apparent braking onset, minimum-speed location and throttle changes survive reasonable sampling and interpolation changes. Boolean Brake is not pressure; throttle is not drive torque.
- **Analysis design:** Compare repeated within-driver, teammate, and cross-team laps, account for car/setup and condition confounding, and report clustering by driver/session/circuit. A pair of fast laps separated by 12 ms at the finish can have larger local differences, but only defensibly resolved differences can support empirical claims.
- **Replication:** At least one other session/track type should challenge the method before generalization. Benchmark any Corner Influence Model against ordinary segment deltas.

CI tests code, **not** the validity of inferred behaviour-performance relationships.

## Decisive Qualifying Margins: validation requirements (D-009)

1. **Battle definitions** are checked against the official qualifying classification: segment, positions, eliminated drivers and deleted laps. The checks must cover format edge cases, such as a different number of entrants and eliminations, or sprint weekends.
2. **The deciding laps' official lap and sector times are reproduced exactly** by the reconstruction. This is a consistency check, not evidence of accuracy between timing lines.
3. **Resolving power comes from many laps, not from the battle itself:**
   - a single battle is one lap pair;
   - alignment error and uncertainty coverage are estimated from held-out timing lines across many laps and sessions;
   - those estimates are then applied to the battle's sections.
4. **A section difference is "resolved" only when** it exceeds the calibrated uncertainty and both laps pass section quality. Otherwise it is reported as unresolved.
5. **Comparisons against baselines** (e.g. Method D and plain official sector deltas) are mandatory before any more complex method's battle-level result is preferred.
6. **Selection integrity:** battles are chosen by pre-stated rules, and every analysed battle is reported.
7. **Replication units (M05 correction, 26 Nov 2026).** Inferential claims about repeated laps need units that can be treated as independent:
   - laps of one run share a tyre set and conditions;
   - within one session, relabelling calculations are descriptive references, not tests.

   Replication across sessions, under a frozen validation protocol, is required for any inferential claim.
8. **Data gaps.** Any reported value must be traceable to supported measurements: no speed or event read may be interpolated, held or differentiated across removed samples. Values that bridge gaps are reported as unsupported.
   - **The one exception is the registration speed integral.** It must bridge removed intervals to place samples on the reference. That bridge is a model estimate, and it is reported with its stress tests, never as a measurement.
