# Cross-circuit validation tests

I test the procedures used to score timing reconstruction errors against official timing lines without leaking protected target information into a prediction.

The checks cover session selection and data-access boundaries, analysis folds, known-error harness cases, timing-line scoring, leave-one-circuit-out summaries, sensitivity and diagnostic models.

A better score on the development circuits is not automatically evidence of independent accuracy. The separate scientific report explains where validation remains unresolved.

Run: `python -m pytest -q tests/validation`. See [M06](../../docs/research/m06/README.md) for circuit-level evidence and the measurement limits.
