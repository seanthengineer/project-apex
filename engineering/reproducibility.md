# Reproducibility

I make APEX's numerical procedures, source requirements and expected outputs inspectable. The recorded research tables and figures can be reviewed without repeating expensive session downloads. Real-data reproduction requires the relevant source cache and access rights.

## Requirements

- Python 3.11 or newer, with Python 3.13 used by the repository's continuous-integration workflow.
- Git and Python packages defined in `pyproject.toml`.
- FastF1 session data for real qualifying experiments.
- Local disk space for generated data and figure outputs.

## Environment

From a terminal in the repository root:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

On macOS or Linux, use `python3 -m venv .venv` and `.venv/bin/python`.

## Reproduce the synthetic alignment study

```bash
python scripts/m02b_synthetic_study.py
python scripts/m02b_figures.py
```

The synthetic study does not require Formula One session downloads. I document the expected numerical behavior and comparison with real telemetry in [M02](../research/m02/README.md).

## Reproduce a published qualifying comparison

The full commands differ by research chapter. An experiment records its season, event, session, exact selected lap IDs, quality rules, method settings, source versions and output directory. Begin with the appropriate [research chapter](../research/README.md).

For example, the earlier M03 and M04 scripts use the Baku qualifying development session and its registered local data. Later integrated analysis is provided on the separate M07 implementation branch until scientific review completes.

## Data management

I keep raw telemetry caches, credentials and regenerable scratch outputs out of the Git repository. Research tables, provenance summaries, synthetic fixtures and approved figures remain available where their rights and accuracy allow publication.

A reproducible workflow must record its source, assumptions, sample exclusions, uncertainty and software version. CI passing establishes software checks on available fixtures, not independent empirical timing validation.
