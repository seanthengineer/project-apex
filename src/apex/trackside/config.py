"""Environment configuration for private Trackside development and processing."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    storage: Path
    input_cache: Path
    acquisition_cache: Path
    fia_dir: Path
    real_data: bool = False
    allow_acquisition: bool = True
    workers: int = 2
    max_pending: int = 16
    timeout: float = 600
    start_year: int = 2018
    last_year: int | None = None
    session_limit: int = 2
    # Online FastF1 acquisition. Hosts that cannot reach the F1 archive (or must never wait
    # on an interactive F1 TV sign-in) set TRACKSIDE_FASTF1_ONLINE=0: cached FastF1 sessions
    # are still read offline, and TracingInsights then OpenF1 supply new sessions.
    fastf1_online: bool = True
    tracinginsights: bool = True
    tracinginsights_workers: int = 6
    tracinginsights_dir: Path | None = None

    @property
    def tracinginsights_cache(self) -> Path:
        return self.tracinginsights_dir or self.storage / "tracinginsights"

    @classmethod
    def from_env(cls):
        here = Path.cwd()
        storage = Path(os.getenv("TRACKSIDE_STORAGE", here / "outputs" / "tmp" / "trackside"))
        inputs = Path(os.getenv("TRACKSIDE_INPUT_CACHE", here / "data" / "cache"))
        acquisition = Path(os.getenv("TRACKSIDE_ACQUISITION_CACHE", storage / "fastf1" / "cache"))
        fia = Path(os.getenv("TRACKSIDE_FIA_DIR", here / "data" / "reference" / "fia" / "local"))
        if inputs.resolve() == acquisition.resolve():
            raise ValueError("Use a separate writable directory for new acquisitions.")
        return cls(storage, inputs, acquisition, fia,
                   real_data=os.getenv("TRACKSIDE_REAL_DATA") == "1",
                   allow_acquisition=os.getenv("TRACKSIDE_ALLOW_ACQUISITION", "1") == "1",
                   workers=max(1, int(os.getenv("TRACKSIDE_WORKERS", "2"))),
                   max_pending=max(1, int(os.getenv("TRACKSIDE_MAX_PENDING", "16"))),
                   timeout=max(1, float(os.getenv("TRACKSIDE_JOB_TIMEOUT", "600"))),
                   fastf1_online=os.getenv("TRACKSIDE_FASTF1_ONLINE", "1") == "1",
                   tracinginsights=os.getenv("TRACKSIDE_TRACINGINSIGHTS", "1") == "1",
                   tracinginsights_workers=max(1, int(os.getenv(
                       "TRACKSIDE_TRACINGINSIGHTS_WORKERS", "6"))),
                   tracinginsights_dir=Path(os.environ["TRACKSIDE_TRACINGINSIGHTS_CACHE"])
                   if os.getenv("TRACKSIDE_TRACINGINSIGHTS_CACHE") else None)
