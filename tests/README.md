# Tests and validation

The repository has **303 automated tests**:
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
- 42 added in the M05 correction (26 Nov 2026, after an independent Codex audit). Each reproduces an audit finding on the 15 Nov code and checks the fix:
  - [`corners/test_c_gaps.py`](corners/test_c_gaps.py), 29 tests:
    - removed-sample bookkeeping and known-state sequences;
    - interpolation that never bridges removed or invalid samples;
    - brake brackets widened or "ambiguous" around hidden transitions, and the first release after brake-on (never a release between two OFF samples; release brackets that cover a hidden later pulse);
    - full-throttle starts judged against the zone-end crossing ("ambiguous" when a gap straddles it), unknown throttle tails, and last-event brackets clipped to their reference;
    - sustained full throttle across removed samples (the 0.75 s case), at the deadline, across long natural gaps, left-censored and truncated;
    - out-of-range throttle treated as unknown;
    - acceleration computed per block;
    - a minimum next to a gap;
    - the "no valid speed" status and the fixed table schema;
    - bridge bounds and stress profiles;
    - the published M04 path left unchanged;
  - [`repeatability/test_r_support.py`](repeatability/test_r_support.py), 5 tests: supported downstream speeds, profiles that need a supported exit, and all-method verdicts that need every method;
  - [`repeatability/test_r_correction_pipeline.py`](repeatability/test_r_correction_pipeline.py), 7 tests: cleaning before registration (including what registration receives), a single quality mask that needs a second pass, unusable laps, anchored station perturbations, interval-valued speeds and strict judgement;
  - 1 published-record test: the attribution reproduces the archived 15 Nov verdicts, and the corrected verdicts match the published tables.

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
