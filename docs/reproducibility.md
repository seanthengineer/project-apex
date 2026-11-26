# Reproducibility guide

**Maturity:**
- Environment and code-level checks can be reproduced.
- The M01 exploratory figures and the M02b development studies can be reproduced from documented commands (below).
- No validated empirical F1 finding exists yet.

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

**Current status:**
- Live FastF1 retrieval works for 2025 Japanese GP qualifying.
- No validated end-to-end empirical report exists yet.

### Reproduce M02b (alignment research)

From the repository root with the environment above. The details, expected outputs and run times are in [M02b report §11](research/m02b/report.md#11-reproducibility).

```powershell
python -m pytest -q                          # 77 tests
python scripts/m02b_synthetic_study.py       # no F1 data needed; deterministic
python scripts/m02b_suzuka_development.py    # needs the cached 2025 Japanese GP Q; ~47 min
python scripts/m02b_anchor_noise.py
python scripts/m02b_figures.py
```

Outputs go to the git-ignored `outputs/generated/m02b/`. The reviewed result tables, complete report and research figures are preserved in the [M02b archive](research/m02b/README.md); figures can be viewed there without rerunning the experiment.

## Data practices

- Save FastF1 caches and large processed datasets locally, not in Git history.
- Specify fetch dates and any upstream changes.
- Track small fixtures or synthetic examples for numerical tests.
- Never commit tokens, private credentials or unexplained raw data dumps.

## Scientific verification

Code passing `pytest` and `ruff` does **not** establish the accuracy of a vehicle dynamics model. Use [validation](validation.md) and [limitations](limitations.md) before reporting findings.

### Reproduce M05 (repeated-lap analysis, including the 26 Nov 2026 correction)

**Prerequisites:** the local Baku 2026 Q FastF1 cache and the M04 battle A bundle (`python scripts/m04_corner_atlas.py --battle A`).

**Commands** (from the repository root):

```bash
python scripts/m05_repeatability.py --stage audit     # eligibility and feasibility gate
python scripts/m05_repeatability.py --stage analyse   # corrected analysis and sensitivity checks (~4-8 min)
python scripts/m05_review_checks.py --publish         # relabelling references, segment pairs, audits
python scripts/m05_figures.py --publish               # seven figures and tables -> docs/research/m05/
```

**Outputs.**
- **Scratch:** `outputs/generated/m05/` (git-ignored).
- **Published:** `docs/research/m05/results/` (including `correction/` and `review/`).
- **Archived 15 Nov record:** `docs/research/m05/archive/2026-11-15-original/`. The code that produced it is in commit `2464abc`.
