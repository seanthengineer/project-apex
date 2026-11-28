# Testing and verification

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

## Run the checks

```bash
python -m pytest -q
python -m ruff check .
```

Some real-session checks require locally cached FastF1 data and may skip in hosted CI. I never describe a skipped integration test as a completed real-data verification.

## Levels of evidence

1. **Synthetic tests** use known inputs and known answers to find arithmetic or algorithm errors.
2. **Integration tests** verify the whole path from source records to structured outputs.
3. **Regression tests** protect previously published numerical results against accidental changes.
4. **Cross-circuit studies** reveal variation across observed conditions and designs.
5. **Independent validation** requires a separate defensible evaluation protocol. It is not established simply by repeating the development analysis.
