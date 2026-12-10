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
                   timeout=max(1, float(os.getenv("TRACKSIDE_JOB_TIMEOUT", "600"))))
