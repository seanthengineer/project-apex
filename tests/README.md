# Automated tests

[Project APEX](../README.md) · [Testing methodology](../engineering/testing.md) · [Reproducibility](../engineering/reproducibility.md)

I use these tests to make the numerical procedures and scientific safeguards inspectable. Each group targets a distinct failure mode. The suite runs with `python -m pytest -q`; source lint runs with `python -m ruff check .`.

| Area | What I test | Guide |
|---|---|---|
| Core math and data quality | Units, signs, integration, invalid samples | `test_time_delta.py`, `test_data_quality.py` |
| Track alignment | Common station, synthetic truth, timing events, smoothing, uncertainty | [Alignment](alignment/README.md) |
| Qualifying | Sporting format, position cutoffs, deciding laps, deletions and ties | [Qualifying](qualifying/README.md) |
| Corners | Circuit geometry, braking and throttle events, sample masks, sector timing | [Corner analysis](corners/README.md) |
| Repeatability | Cohort inclusion, stability, downstream profiles and corrections | [Repeated laps](repeatability/README.md) |
| Validation | Dataset boundaries, error scoring, folds, sensitivity and negative controls | [Cross-circuit tests](validation/README.md) |
| Integrated comparisons | Session comparison and output contracts | [Comparison](comparison/) |
| Integrity | Position and timing diagnostics | [Integrity](integrity/) |
| Evidence | Claim eligibility, dependencies and provenance | [Evidence](evidence/) |
| Advanced corners | Corner phases and repeated-lap measurement rules | [Corner analysis](corner_analysis/) |

[Python CI](../.github/workflows/ci.yml) runs Ruff and pytest. [Browser checks](../web/tests/) are separate from scientific tests.

Some tests require local FastF1 caches or other nonredistributable session evidence and may skip in CI. These skips are explicit. A passing test suite does not establish that a local corner-time estimate is independently validated.
