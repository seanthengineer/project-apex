# Tests and validation

The repository has **77 automated tests**, including 57 added during the M02b alignment study. They cover numerical correctness, units, input validation, synthetic known-answer cases, timing consistency, alignment quality and edge cases.

Run the checks from the repository root:

```powershell
python -m pytest -q
python -m ruff check .
```

See the [M02b report](../docs/research/m02b/report.md) for the experiment behind the alignment tests and the [validation guide](../docs/validation.md) for the standards required before scientific claims.

Passing tests shows that the implemented code meets its stated checks. **It does not establish that Method E accurately measures corner-level time differences in real F1 telemetry.**
