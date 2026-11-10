# Reproducibility guide

**Maturity:** Environment and code-level checks can be reproduced. Real F1 session analyses have not yet been demonstrated.

## Requirements

- Python 3.13 recommended (tested locally in the initial import smoke check)
- Git and an internet connection when retrieving session data
- Windows PowerShell commands below; use `python3` and `.venv/bin/python` on Linux/macOS

## Setup

```powershell
git clone https://github.com/seanthengineer/project-apex.git
cd project-apex
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check .
```

**Private repository:** GitHub authentication is required to clone.

## Reproduce a result

A future report must provide exact year/event/session, lap IDs, FastF1 and dependency versions, channel availability, preprocessing steps, spatial reference, segment boundaries, code version, and the command that generated the report.

**Current limitation:** The first live FastF1 data retrieval and end-to-end empirical report are still pending.

## Data practices

- Save FastF1 caches and large processed datasets locally, not in Git history.
- Specify fetch dates and any upstream changes.
- Track small fixtures or synthetic examples for numerical tests.
- Never commit tokens, private credentials or unexplained raw data dumps.

## Scientific verification

Code passing `pytest` and `ruff` does **not** establish the accuracy of a vehicle dynamics model. Use [validation](validation.md) and [limitations](limitations.md) before reporting findings.
