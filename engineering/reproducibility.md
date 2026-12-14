# Reproducibility

[Project APEX](../README.md) · [Engineering index](README.md)

Published figures and result tables can be inspected without downloading session telemetry. Synthetic numerical experiments and tests provide independent entry points to the code.

## Reference environment

Python 3.13 is used in [continuous integration](../.github/workflows/ci.yml). The package declares Python 3.11 or newer in [pyproject.toml](../pyproject.toml); CI evidence applies to 3.13. Dependencies are declared as version ranges. The [CI reference constraints](../requirements/ci-reference.txt) record the package versions installed in the successful 10 December 2026 Linux/Python 3.13 run. They are a reference snapshot, not a complete cross-platform lock. To request those versions, run `python -m pip install -c requirements/ci-reference.txt -e ".[dev]"` from the repository root. The snapshot has not been independently reinstalled.

From the repository root on Windows PowerShell:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

On macOS or Linux, create the environment with `python3.13 -m venv .venv` and use `.venv/bin/python` in place of the Windows executable.

## Synthetic experiment

With the environment active, run:

```bash
python -m pytest -q tests/test_time_delta.py
python scripts/m02b_synthetic_study.py
python scripts/m02b_figures.py
```

The synthetic study needs no live session data. See [M02](../research/m02/README.md) and its [technical report](../docs/research/m02b/report.md) for the methods and recorded outcomes. Figure generation may require the additional recorded inputs described in the chapter.

## Real-session research

Start with the [research index](../research/README.md). Each chapter identifies the event, session, selected laps, data requirements, method settings and linked results. See [data acquisition](acquisition.md) for source and cache requirements.

Raw session caches, credentials and regenerable scratch outputs remain local. Published tables, provenance records, synthetic fixtures and figures are retained with their research chapters.

## Verification

The recorded Python 3.13 reference result on 10 December 2026 was successful. Since workflow-run histories can be deleted, consult the [current Python workflow](https://github.com/seanthengineer/project-apex/actions/workflows/ci.yml) and [web workflow](https://github.com/seanthengineer/project-apex/actions/workflows/web-ci.yml) for live verification. Some tests depend on local session data and can skip in CI. The [testing guide](testing.md) distinguishes synthetic correctness, integration behaviour, regression coverage and independent scientific validation.

[Data dictionary](data-dictionary.md) · [Testing](testing.md) · [Research limitations](limitations.md)
