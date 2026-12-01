# M08A: Qualifying every claim by the evidence it depends on

## Question

M08 left a mixed record:
- verified software;
- some failed and some inconclusive research gates;
- an unresolved question about the provider's timing labels.

Treating a milestone as simply "accepted" or "not accepted" hides what that record actually supports. **Which APEX findings can be presented, and how precisely, given exactly what each one depends on?**

## What I built

- **A claim-level evidence framework** ([specification](../../engineering/evidence-governance.md)). Every finding carries four separate records: software verification, measurement qualification, the research verdict, and application eligibility.
  - **Dependency-local restriction.** An open problem restricts only the claims that depend on it, through a traceable path in a provenance graph.
  - **Machine-readable registry.** 41 findings from M01 to M08 are registered, and the eligibility of each is recomputed by the test suite.
- **Target-lap integrity diagnostics.** These measure each scored lap's own position feed, separately from the circuit reference. They add a feed-lag estimate that catches a time-shifted position stream the earlier drift test cannot see.
- **Fold-cache isolation.** A staged cache namespace closes the cache gap M08 had to leave open, without changing frozen code.
- **Supplementary verification for the two regression gates M08 failed as written.** For G2, it finds where the tiny numerical difference arose. For G4, it separates scientific outputs from run metadata.
- **More of the timing-label audit.** New executed tests run FastF1's own parser through the routes M08 had not isolated, and a fuller analysis of how label errors reach each predictor.

## What the evidence shows

- **The regression gaps were bookkeeping, not science.**
  - The M08 runner reproduces M06's original scores bit for bit. The 3 × 10⁻¹⁴ ms difference arose when M06's results were copied for publication.
  - The M07 backend's scientific outputs are identical with the screen disabled; only the run time and commit identity differ.
  - Both gates keep their original FAIL-as-written verdicts.
- **Position faults also corrupt the scored laps.**
  - At COTA 2018, after the reference was repaired, the largest errors were concentrated on laps whose position stream disagrees with the official line: K0 errs by 4.2 s RMS on those 13 laps and by 74 ms on the other 84.
  - Across all 2,948 M07-eligible laps in the 20 development sessions, the new diagnostics catch 16 of 17 displaced laps (all at Hockenheim), with a 1.6 % false-flag rate against that proxy.
  - They are recorded as metadata. They are not yet an exclusion rule.
- **The position feed and the official timing disagree at the line.** Where the position stream puts the car at the official line time tracks K0's error at that line (r ≈ 0.92). Both share their inputs, so this is a consistency check, not independent evidence, and which record is displaced is not known.
- **Timing labels reach method D far more than K0.**
  - When provider label errors are simulated, FastF1 re-derives lap boundaries. K0's target-lap prediction moves by at most 0.21 ms; D's follows the boundaries. At Portimão and Paul Ricard, D shifts by tens of milliseconds whatever the sign of the error, and pooling over circuits hides this.
  - New executed tests show labels can also move through S3 values and repeated messages.
  - The question R0 remains **NOT RESOLVED**.
- **The reserve re-evaluation could not run.** The F1 live-timing service began refusing unauthenticated requests (HTTP 401) after the M08 downloads, and I do not use credentials. The check is **NOT EVALUABLE** and remains outstanding.

## What may be presented

| Eligibility | Examples |
|---|---|
| Supported | official pole gap and tie decisions; cleaned speed traces; gear choice at Baku T16; minimum speeds read under the bracket rule; reproduction records |
| Conditional | single-session speed differences (M05); per-circuit K0 accuracy; Hockenheim battle A with the position screen |
| Exploratory | M06's K0-against-D result; the band calibration on unopened circuits |
| Prohibited | corner-level "time gained" claims; T1's winner; R0 resolved; every causal statement |

The planned M09 corner analysis can proceed on speeds, gears, minimum speeds and downstream speed retention, with per-lap integrity metadata. Event locations are conditional. Corner-level time gains remain prohibited as findings.

A future Race Radio interface may voice only supported or conditional claims, as a read-only consumer, with provenance and uncertainty-limited precision.

## Status

- **Implementation:** complete.
- **Software verification:** passed.
- **Research acceptance:** no new acceptance, and every historical verdict is unchanged.
- **Independent validation:** none.

The [report](../../docs/research/m08a/report.md) separates each of these, lists the residual risks and records the independent review.

## Further evidence

- [Technical report](../../docs/research/m08a/report.md)
- [Figure gallery](../../docs/research/m08a/README.md)
- [Evidence governance specification](../../engineering/evidence-governance.md)
- [Prospective specification v2.0](../../docs/research/m08a/protocol-v2.md)
- [Dataset ledger](../../docs/research/m08a/dataset-ledger.md)
- [Result tables](../../docs/research/m08a/results/)
