# Trackside backend handover

**Worktree** `outputs/tmp/trackside-backend` on `feat/trackside-backend`, based on `main@663e2fe`. The frontend checkpoint is `7116970`. The primary checkout and its Claude Code configuration are outside the backend write scope.

## Setup

Install Python and web dependencies in the backend worktree. From its root, run `python -m pip install -e ".[dev,trackside]"`. From `web/`, run `npm ci`. Use the checked-in lockfile. The same-origin Next.js API bridge forwards only the Trackside v1 routes.

Set the following in the shell running the API. Use the original absolute telemetry and FIA paths and a writable, ignored working directory for new data.

| Variable | Value |
| --- | --- |
| `TRACKSIDE_INPUT_CACHE` | Existing input checkout's absolute `data/cache` path |
| `TRACKSIDE_FIA_DIR` | Existing input checkout's absolute `data/reference/fia/local` path |
| `TRACKSIDE_STORAGE` | Private generated package directory, for example `outputs/tmp/trackside` |
| `TRACKSIDE_ACQUISITION_CACHE` | Optional writable FastF1 cache for new sessions. Defaults under `TRACKSIDE_STORAGE`. |
| `TRACKSIDE_REAL_DATA` | Set to `1` only for authorized private local processing. |
| `TRACKSIDE_ACCESS_KEY` | Generate a random local secret and supply it to both server processes. |
| `TRACKSIDE_ALLOW_ACQUISITION` | Set to `0` to use only local caches. |
| `TRACKSIDE_WORKERS`, `TRACKSIDE_MAX_PENDING`, `TRACKSIDE_JOB_TIMEOUT` | Default to two workers, sixteen active/queued jobs and 600 seconds after a job starts. Stages check cancellation and deadlines cooperatively. |
| `OPENBLAS_NUM_THREADS` | Set before Python startup. Use one BLAS thread per job as the initial local setting. |

Start FastAPI with `python -m uvicorn apex.trackside.api:create_app --factory --host 127.0.0.1 --port 8765`. Use one API process per storage directory. FastF1 uses its normal configured F1 account for uncached sessions. Keep authentication outside Git. The optional OpenF1 historical fallback has separate provenance and withholds advanced registration where the required sector clocks are unavailable.

For the local site, set `TRACKSIDE_BACKEND_URL=http://127.0.0.1:8765`, `TRACKSIDE_LOCAL_REAL_DATA=1` and the same access key. Start with `npm.cmd run dev -- --hostname 127.0.0.1` from `web/`. Keep both services bound to loopback. Provider access is disabled by default. M10 A1 governs any redistribution.

## Integration

See the [v1 API contract](trackside-contract.md) and [synthetic fixtures](../../contracts/trackside/v1/README.md). Trigger catalogue refresh once to discover schedule coverage beyond the input inventory. A prepared selection returns HTTP 200. For HTTP 202, poll the job and fetch the matching ready components using its result URL. Preserve the current selection and revision checks. Synthetic fixtures work without a live service.

Use `python scripts/trackside_benchmark.py --refresh <session_id> ...` with the API environment above to exercise the service directly. `--free` checks an explicit pair outside the Official Battle and verifies the swapped order. It reports observed first-stage timestamps, cold and warm retrieval times and response sizes. The benchmark runs privately against local telemetry and only prints operational metrics.

## Recovery checkpoint · 10 December 2026

- The local contract checkpoint, API/service code, tests and Next.js bridge survived the restart. Three newer staged source updates were copied back from the ignored staging directory.
- Four generated JSON documents passed schema validation where applicable and checksum verification. There were zero unfinished temporary writes and zero final comparison manifests. The interrupted Baku comparison had published timing, elapsed telemetry and its reference within its live job. A final comparison requires the remaining registration and evidence checks.
- FastF1's authenticated acquisition of 2025 Bahrain qualifying finished before the restart. Its separate cache contains ten parsed files. The acquisition reported 277 lap records, car/position feeds for 20 drivers and 15 circuit markers. Source incomplete-feed warnings remain subject to per-lap checks.
- The pre-restart run passed 13 Trackside tests and Ruff. Remaining verification includes Baku, Suzuka and Bahrain package benchmarks, a new cache miss through the API, the existing Python regression suite, Next.js TypeScript checks and real proxy integration.
