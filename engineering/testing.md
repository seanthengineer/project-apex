# Testing and verification

[Project APEX](../README.md) · [Engineering index](README.md) · [Test catalogue](../tests/README.md)

I test numerical correctness, source handling, sporting rules, error propagation and reproducible outputs. A passing unit test establishes that code behaves as specified for its inputs; it does not automatically establish a valid physical inference.

## What I test

| Research area | Tests | Why they matter |
|---|---|---|
| Numeric foundations | [Core tests](../tests/README.md) | Correct units, signs, integration and invalid-input handling |
| Spatial alignment | [Alignment tests](../tests/alignment/README.md) | Same-location registration, known-answer geometry and sampling effects |
| Qualifying results | [Qualifying tests](../tests/qualifying/README.md) | The right drivers and laps at the actual qualifying cutoffs |
| Corner descriptions | [Corner tests](../tests/corners/README.md) | Braking/throttle event brackets, sample gaps and spatial station support |
| Repeatability | [Repeatability tests](../tests/repeatability/README.md) | Distinguish a recurring pattern from individual-lap variation |
| Cross-circuit accuracy | [Validation tests](../tests/validation/README.md) | Official timing-line reconstruction, holdouts and sensitivity |
| Integrated comparisons | [Comparison tests](../tests/comparison/) | Session analysis, structured outputs and classification consistency |
| Integrity and evidence | [Integrity tests](../tests/integrity/) · [Evidence tests](../tests/evidence/) | Fault diagnostics, provenance and qualification |
| Advanced corner analysis | [Corner-phase tests](../tests/corner_analysis/) | Phase measurements and repeated-lap comparisons |

## Run the checks

```bash
python -m pytest -q
python -m ruff check .
```

Some real-session checks require locally cached FastF1 data and may skip in hosted CI. I never describe a skipped integration test as a completed real-data verification.

## Continuous integration

- [Python quality and numerical tests](https://github.com/seanthengineer/project-apex/actions/workflows/ci.yml): Python 3.13, Ruff and pytest.
- [Web quality and smoke tests](https://github.com/seanthengineer/project-apex/actions/workflows/web-ci.yml): frontend quality checks and browser smoke tests.

A historical Python 3.13 reference result on 10 December 2026 recorded 1,086 passed, 16 skipped, 3 expected failures and 61 warnings. This is a dated verification record; consult the current workflow results for the commit being reviewed.

Check the [GitHub Actions results](https://github.com/seanthengineer/project-apex/actions) for the commit under review.

## Levels of evidence

1. **Synthetic tests** use known inputs and known answers to find arithmetic or algorithm errors.
2. **Integration tests** verify the whole path from source records to structured outputs.
3. **Regression tests** protect previously published numerical results against accidental changes.
4. **Cross-circuit studies** reveal variation across observed conditions and designs.
5. **Independent validation** requires a separate defensible evaluation protocol. It is not established simply by repeating the development analysis.
