# Tests and validation

The repository has **167 automated tests**:
- 57 added during the M02b alignment study. They cover numerical correctness, units, input validation, synthetic known-answer cases, timing consistency, alignment quality and edge cases.
- 90 added in M03 ([`qualifying/`](qualifying/)) for battle discovery. They cover formats, exact-millisecond margins, independent segment ranking, ties, multiple no-time drivers (FIA 2026 Sporting Regulations, B2.4.3(a)(v)), missing times, deleted laps, conflicting evidence and deterministic outputs.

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
