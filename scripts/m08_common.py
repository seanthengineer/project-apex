"""Shared M08 helpers: dataset roles, lap stores and run identity (development scripts only).

Dataset roles (docs/research/m08/protocol.md section 4):
  DEVELOPMENT  the 20 sessions cached before M08 (M02b-M07); used to design and debug.
  PROSPECTIVE  sessions selected by the frozen rule before download (protocol section 4.3);
               opened only after the protocol freeze, and run once with frozen methods.
M06's validation (Monza, Hungaroring, Spa) and sealed (Monaco, Interlagos) sessions are
refused by apex.validation.catalogue.assert_access before any data request.
"""

from __future__ import annotations

import hashlib
import pickle
import platform
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "cache"
GEN = ROOT / "outputs" / "generated" / "m08"

DEVELOPMENT = (
    (2019, "German Grand Prix"), (2020, "Russian Grand Prix"), (2020, "Sakhir Grand Prix"),
    (2021, "Portuguese Grand Prix"), (2021, "Russian Grand Prix"), (2022, "French Grand Prix"),
    (2023, "Austrian Grand Prix"), (2023, "Dutch Grand Prix"), (2024, "Chinese Grand Prix"),
    (2024, "Canadian Grand Prix"), (2024, "British Grand Prix"), (2024, "Abu Dhabi Grand Prix"),
    (2025, "Japanese Grand Prix"), (2025, "Saudi Arabian Grand Prix"),
    (2026, "Australian Grand Prix"), (2026, "Canadian Grand Prix"),
    (2026, "Azerbaijan Grand Prix"), (2026, "Singapore Grand Prix"),
    (2026, "Mexico City Grand Prix"), (2026, "Las Vegas Grand Prix"),
)
# M06's 12-circuit timing panel (development; the R0 experiments run on these)
M06_PANEL = (
    (2025, "Japanese Grand Prix"), (2020, "Russian Grand Prix"), (2020, "Sakhir Grand Prix"),
    (2025, "Saudi Arabian Grand Prix"), (2026, "Azerbaijan Grand Prix"),
    (2026, "Singapore Grand Prix"), (2021, "Portuguese Grand Prix"),
    (2022, "French Grand Prix"), (2026, "Canadian Grand Prix"),
    (2026, "Australian Grand Prix"), (2026, "Mexico City Grand Prix"),
    (2026, "Las Vegas Grand Prix"),
)


def tag(year: int, event: str) -> str:
    return f"{year}_{event.replace(' ', '_')}"


def load_store(year: int, event: str, *, offline: bool = True, rebuild: bool = False):
    """M07 lap store (cleaned laps and eligibility) of a development session, cached as a
    git-ignored pickle. The firewall runs inside open_session before any data request."""
    from apex.comparison import fastf1_adapter as f1
    from apex.comparison.laps import prepare_laps
    from apex.corners import fastf1_adapter as cfa

    p = GEN / "stores" / f"{tag(year, event)}.pkl"
    if p.exists() and not rebuild:
        return pickle.loads(p.read_bytes())
    s = f1.open_session(year, event, cache_dir=CACHE, offline=offline)
    _, tels = cfa.all_lap_telemetry(s)
    store = prepare_laps(tels)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(pickle.dumps(store))
    return store


def git_state() -> dict:
    def run(*a):
        return subprocess.run(["git", *a], cwd=ROOT, capture_output=True, text=True).stdout
    return dict(commit=run("rev-parse", "HEAD").strip(),
                branch=run("branch", "--show-current").strip(),
                dirty_files=len(run("status", "--porcelain").splitlines()))


def environment() -> dict:
    import fastf1
    import numpy
    import pandas
    return dict(python=platform.python_version(), numpy=numpy.__version__,
                pandas=pandas.__version__, fastf1=fastf1.__version__,
                machine=platform.machine(), system=platform.system())


def file_sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()
