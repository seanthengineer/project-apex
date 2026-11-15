# Tests and validation

The repository has **261 automated tests**:
- 57 added during the M02b alignment study. They cover numerical correctness, units, input validation, synthetic known-answer cases, timing consistency, alignment quality and edge cases.
- 90 added in M03 ([`qualifying/`](qualifying/)) for battle discovery. They cover formats, exact-millisecond margins, independent segment ranking, ties, multiple no-time drivers (FIA 2026 Sporting Regulations, B2.4.3(a)(v)), missing times, deleted laps, conflicting evidence and deterministic outputs.
- 55 added in M04 ([`corners/`](corners/)) for the two-driver corner atlas. They cover:
  - exact M03 lap identity, telemetry units and zero-row handling;
  - stale-sample rules and derived acceleration;
  - corner-zone definitions;
  - bracketed braking and throttle events, checked on hand-built laps and on synthetic known-truth laps with irregular sampling and outages;
  - registration against synthetic truth;
  - exact official deltas, the zone-partition invariant and the status rule;
  - yellow-flag exposure;
  - consistency checks, including tamper detection;
  - consistency of the published M04 tables, including the reference-length check;
  - driver identity colours: the registry, contrast-safe plot variants at constant hue, colour-vision separation and the team-mate fallback;
  - the flag-exposure summary behind the figure warnings;
  - separate publication folders for the primary and supplemental comparisons.

  Two Baku session tests need the local telemetry cache and skip in CI.
- 39 added in M05: 35 in [`repeatability/`](repeatability/) for multi-lap repeatability, and 4 frozen-frame tests in [`corners/test_c_frozen_frames.py`](corners/test_c_frozen_frames.py). They cover:
  - the lap eligibility rules R1–R8 with their recorded reasons, the per-driver pace reference and the majority compound;
  - the A/B/C feasibility gate, including empty cohorts;
  - bracket-aware separation and the exact permutation reference value;
  - leave-one-lap-out stability and small-sample behaviour;
  - the all-method verdict rule;
  - downstream station rules and sample-supported interpolation;
  - every profile class;
  - zone times, the section-time bound, per-driver method offsets and registration error at the official lines;
  - the analysis and figures refusing to run when the gate fails;
  - consistency of the published M05 tables. These skip until the chapter exists;
  - exact relabelling enumeration for the chance calibration, and the proof that complete separation implies leave-one-lap-out stability;
  - frozen car-feed frames: detection of 2-sample freezes, removal of every car channel, and removed samples treated as unknown in braking events.

**Baku 2026 benchmark tests** use minimal battle-level expectations ([`qualifying/data/baku2026_benchmark.json`](qualifying/data/baku2026_benchmark.json)):
- The three session tests need the local FastF1 cache and are skipped without it, as in CI.
- The full FIA cross-check also needs a local, git-ignored transcription of the official sheet.

Run the checks from the repository root:

```powershell
python -m pytest -q
python -m ruff check .
```

See the [M02b report](../docs/research/m02b/report.md) for the experiment behind the alignment tests and the [validation guide](../docs/validation.md) for the standards required before scientific claims.

Passing tests shows that the implemented code meets its stated checks. **It does not establish that Method E accurately measures corner-level time differences in real F1 telemetry.**
