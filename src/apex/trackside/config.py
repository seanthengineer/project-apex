"""Environment configuration for private Trackside development and processing."""
import os
import stat
from tempfile import TemporaryFile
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
    # Units of decoded-session capacity: every decoded session in memory (loading, resident,
    # or still used by a job after eviction) holds one; a recovery load holds two. See
    # apex.trackside.residency.
    decoded_sessions: int = 4
    # Online FastF1 acquisition. Hosts that cannot reach the F1 archive (or must never wait
    # on an interactive F1 TV sign-in) set TRACKSIDE_FASTF1_ONLINE=0: cached FastF1 sessions
    # are still read offline, and TracingInsights then OpenF1 supply new sessions.
    fastf1_online: bool = True
    tracinginsights: bool = True
    tracinginsights_workers: int = 6
    tracinginsights_dir: Path | None = None
    production: bool = False

    def validate_paths(self):
        roots = (self.storage, self.input_cache, self.fia_dir, self.acquisition_cache,
                 self.tracinginsights_cache)
        if not all(path.is_absolute() for path in roots):
            raise ValueError("Production Trackside paths must be absolute.")
        state, inputs, fia, acquisition, archive = (path.resolve() for path in roots)
        for readonly in (inputs, fia):
            if (not readonly.is_dir() or readonly.is_relative_to(state)
                    or state.is_relative_to(readonly)):
                raise ValueError("Provide separate existing input and FIA directories.")
        if (acquisition.is_relative_to(archive) or archive.is_relative_to(acquisition)
                or not all(path.is_relative_to(state) for path in (acquisition, archive))):
            raise ValueError("Keep separate acquisition caches under TRACKSIDE_STORAGE.")
        for directory in (state, acquisition, archive):
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            if os.name == "posix":
                info = directory.stat()
                # Local writers able to replace a lock file can defeat file-based
                # exclusion. The state and its provider caches are service-private.
                if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) & 0o077:
                    raise ValueError("Production state directories must be owned by the "
                                     "service user and have mode 0700.")
            with TemporaryFile(dir=directory):
                pass

    @property
    def tracinginsights_cache(self) -> Path:
        return self.tracinginsights_dir or self.storage / "tracinginsights"

    @classmethod
    def from_env(cls):
        mode = os.getenv("TRACKSIDE_ENV", "development")
        if mode not in {"development", "production"}:
            raise ValueError("Invalid TRACKSIDE_ENV.")
        production = mode == "production"

        def flag(name, default):
            value = os.getenv("TRACKSIDE_" + name, default)
            if value not in ("0", "1"):
                raise ValueError(f"TRACKSIDE_{name} requires 0 or 1.")
            return value == "1"

        def bounded(name, default, maximum, convert=int):
            value = convert(os.getenv("TRACKSIDE_" + name, str(default)))
            if not 1 <= value <= maximum:
                raise ValueError(f"TRACKSIDE_{name} must be between 1 and {maximum}.")
            return value

        if production:
            for name in ("REAL_DATA", "ALLOW_ACQUISITION", "FASTF1_ONLINE", "STORAGE",
                         "INPUT_CACHE", "FIA_DIR"):
                if not os.getenv("TRACKSIDE_" + name):
                    raise ValueError(f"TRACKSIDE_{name} is required in production.")
            if not flag("REAL_DATA", "0") or flag("FASTF1_ONLINE", "1"):
                raise ValueError("Production requires REAL_DATA=1 and FASTF1_ONLINE=0.")
        here = Path.cwd()
        storage = Path(os.getenv("TRACKSIDE_STORAGE", here / "outputs" / "tmp" / "trackside"))
        inputs = Path(os.getenv("TRACKSIDE_INPUT_CACHE", here / "data" / "cache"))
        acquisition = Path(os.getenv("TRACKSIDE_ACQUISITION_CACHE", storage / "fastf1" / "cache"))
        fia = Path(os.getenv("TRACKSIDE_FIA_DIR", here / "data" / "reference" / "fia" / "local"))
        if inputs.resolve() == acquisition.resolve():
            raise ValueError("Use a separate writable directory for new acquisitions.")
        config = cls(storage, inputs, acquisition, fia, production=production,
                   real_data=flag("REAL_DATA", "0"),
                   allow_acquisition=flag("ALLOW_ACQUISITION", "1"),
                   workers=bounded("WORKERS", 2, 8),
                   max_pending=bounded("MAX_PENDING", 16, 128),
                   timeout=bounded("JOB_TIMEOUT", 600, 3600, float),
                   fastf1_online=flag("FASTF1_ONLINE", "1"),
                   tracinginsights=flag("TRACINGINSIGHTS", "1"),
                   tracinginsights_workers=bounded("TRACINGINSIGHTS_WORKERS", 6, 8),
                   decoded_sessions=bounded("DECODED_SESSIONS", 4, 8),
                   tracinginsights_dir=Path(os.environ["TRACKSIDE_TRACINGINSIGHTS_CACHE"])
                   if os.getenv("TRACKSIDE_TRACINGINSIGHTS_CACHE") else None)
        if config.decoded_sessions < 2:
            raise ValueError("TRACKSIDE_DECODED_SESSIONS must be between 2 and 8.")
        if production:
            config.validate_paths()
        return config
