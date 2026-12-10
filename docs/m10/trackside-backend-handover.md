# Trackside backend handover

**Worktree** `outputs/tmp/trackside-backend` on `feat/trackside-backend`, based on `main@663e2fe`. The initial contract checkpoint was `7116970`. Integrate from the current backend branch tip. The primary checkout and its local agent configuration are outside the backend write scope.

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

## Frontend integration

The local `feat/trackside-backend` tip is the backend input. Keep the frontend interface work in its own worktree. The backend owns the API routes under `web/app/api/trackside/`, the proxy in `web/lib/server/trackside/`, and the shared contracts. The frontend owns `web/app/trackside/` and its client components and styles. [Ownership table](trackside-contract.md#loading-fixtures-and-ownership)

1. In the frontend worktree, check `git status --short` and `git worktree list`. Save any frontend edits on its feature branch. If `docs/m10/trackside-contract.md` is an untracked preparation draft, move that draft to an unused name in the ignored `outputs/tmp/` directory before switching branches. Leave the project-local agent configuration in place.
2. For a new frontend branch, start from the validated backend tip using `git switch -c feat/trackside-frontend feat/trackside-backend`. For an existing frontend branch based on `663e2fe` or the initial contract checkpoint, create a separate local integration branch from its committed tip using `git switch -c integration/trackside-local`. On that integration branch run `git merge --no-ff --no-commit feat/trackside-backend`. Review `git diff --cached --name-only` before committing the local integration. Compare any overlap against the ownership table before resolving it. This keeps both feature branch tips available for review.
3. For fixture development, use the committed `contracts/trackside/v1/fixtures/workstation.json` and its JSON Schemas. Use one client adapter for the real and fixture responses and label the synthetic source visibly. For live local development, run FastAPI from the backend worktree and Next.js from the frontend or integration worktree with the setup above. The browser uses relative URLs under `/api/trackside/v1`. The server-side proxy supplies the access key.
4. Refresh the catalogue with `POST /catalog/refresh` if the available seasons are incomplete. Prepare a selected session before enabling its driver and lap selectors. Submit a comparison with `POST /sessions/{session_id}/comparison`, treating 200 as the final package and 202 as a job. Poll the returned job and fetch only the parts marked ready, matching the active selection, revision and IDs. Use the final summary after successful completion. [API routes and states](trackside-contract.md#http-contract)
5. Run `npm run typecheck`, `npm run lint` and the frontend Trackside specs in the integration worktree. Exercise a fixture and a live cached comparison before review. Keep the servers on loopback and leave public data access gated by A1.

The [v1 API contract](trackside-contract.md) and [synthetic fixtures](../../contracts/trackside/v1/README.md) are the integration inputs. Generated provider data stays in the private runtime folder.

Use `python scripts/trackside_benchmark.py --refresh <session_id> ...` with the API environment above to exercise the service directly. `--free` checks an explicit pair outside the Official Battle on the first session and verifies the swapped order. It reports observed first-stage timestamps, preparation and warm retrieval times and response sizes. Run `python scripts/trackside_audit.py --benchmark-parity` against that package directory to verify checksums, SQLite consistency and the recorded benchmarks. The scripts run privately and print only operational metrics.

Run `python scripts/trackside_proxy_check.py 2025_Bahrain_Grand_Prix <private-output-dir>` to check the local HTTP bridge, private API boundary and Research Lab route with separate loopback server instances. The probe shuts down the processes it starts.

## Recovery checkpoint · 10 December 2026

- The local contract checkpoint, API/service code, tests and Next.js bridge survived the restart. Three newer staged source updates were copied back from the ignored staging directory.
- Four generated JSON documents passed schema validation where applicable and checksum verification. There were zero unfinished temporary writes and zero final comparison manifests. The interrupted Baku comparison had published timing, elapsed telemetry and its reference within its live job. A final comparison requires the remaining registration and evidence checks.
- FastF1's authenticated acquisition of 2025 Bahrain qualifying finished before the restart. Its separate cache contains ten parsed files. The acquisition reported 277 lap records, car/position feeds for 20 drivers and 15 circuit markers. Source incomplete-feed warnings remain subject to per-lap checks.
- The pre-restart run passed 13 Trackside tests and Ruff. Recovery found and fixed a missing downstream call argument, then resumed real-package validation. A further audit caught one calibration-cache checksum mismatch caused by numeric zone keys becoming strings in JSON. The writer now hashes the serialized shape. The audit repaired that generated record only after reproducing its original checksum exactly. Public-facing package values and raw telemetry were preserved.

## Local verification · 10 December 2026

FastF1's stored authentication was still valid after the restart. The 2025 Bahrain cache parsed successfully through the service on its first offline reuse and passed the timing, distance, elapsed, geometry and observation checks. The published FIA pole margin cross-checked the selected times. The API retains provider-reported classification provenance until the full document is available in the local FIA verification registry. [FIA document 36](https://www.fia.com/system/files/decision-document/2025_bahrain_grand_prix_-_final_qualifying_classification.pdf)

The catalogue refresh grew a 33-session seed to **196 qualifying entries** across 2018–2026 in 2.63 s, with 52 restricted entries. Scheduled entries outside the cache were discoverable, and the protected-session request returned 403. Catalogue refresh fetched schedule metadata only.

| Official Battle A | First preparation from raw cache | Prepared retrieval | Reference preparation | Gzip distance / elapsed |
| --- | ---: | ---: | ---: | ---: |
| Baku 2026 | 168.05 s | 8.5 ms | 123.92 s | 16.2 / 18.8 kB |
| Suzuka 2025 | 105.23 s | 11.6 ms | 85.14 s | 13.4 / 15.6 kB |
| Bahrain 2025 | 81.88 s | 9.8 ms | 62.51 s | 13.8 / 16.0 kB |

These are local observations, with one BLAS thread per worker. Session loading took about 4–6 s, cleaning about 4–6 s, lap registration about 2.2–3.2 s per deciding lap, target integrity about 3.7–7.4 s and corner evidence about 1.1–1.6 s. Browser payload tests included serialization and local transfer at about 52–70 ms per axis. Baku's additional free pair used the existing reference and finished in 19.45 s. Its swap reused the registered laps, finished in 1.44 s and inverted the signed official differences. In a fresh service process with acquisition disabled, all three official packages returned HTTP 200 on the initial retrieval in 25–79 ms. The sampled peak working set during the benchmark was about 529 MiB. Validated derived packages and reusable intermediates occupied 18.5 MB, excluding FastF1 source caches.

- The package audit validated 84 JSON records, both FastF1 SQLite caches, five completed comparisons, and zero incomplete writes. Baku reproduced the M03 deciding-lap identities and official times and the M07 sector values and zone boundaries. Suzuka and Bahrain matched their recorded official margins. Every inspected corner-time value remained unavailable. [Baku benchmark](../../tests/qualifying/data/baku2026_benchmark.json) · [M07 verification](../research/m07/results/verification_summary.csv)
- Direct FastAPI and live Next.js proxy checks passed against the cached Bahrain session. The backend returned 403 without the internal key and the bridge returned 403 for a foreign origin. Session preparation and discovery worked through the proxy and the M09 chapter returned HTTP 200. Next.js typecheck and lint passed. The production-build Research Lab and site integration suites passed all 164 browser checks across desktop and mobile.
- The full Python regression run passed 1,099 tests, with 16 skips and three expected failures. Runs in the dedicated worktree used the separate Trackside cache configuration, so legacy tests that require artifacts at their own default paths could still skip. The final Trackside run passed all 17 tests, including the cold-branch transition, cache recovery, source revision changes, cancellation, retries and unavailable measurement handling. Ruff passed.
- The authentic cold Bahrain download was completed through FastF1 before the restart, then processed and reused through the API after recovery. The acquisition itself was not timed. Canada subsequently closed the live cold-API validation gap.

## Final live validation · Canada 2025 qualifying

The checked primary cache and private acquisition cache initially had zero parsed files for this session. From discovery, the live loopback API accepted Official Battle A with HTTP 202 and acquired the session through authenticated FastF1. It saved ten parsed files (42.95 MB) in the private acquisition cache. The selected drivers' official times and the signed −160 ms difference cross-checked the published FIA qualifying classification. The full FIA transcription remains outside the local registry for this session, so the API keeps the classification provenance as provider-reported. [FIA Canada 2025 qualifying classification](https://www.fia.com/events/fia-formula-one-world-championship/season-2025/canadian-grand-prix/qualifying-classification)

| Retrieval level | Observed result |
| --- | --- |
| Uncached session | 119.41 s end to end, including about 22.7 s acquiring and loading from FastF1. Timing and elapsed samples were readable at about 23.8 s, circuit geometry at 107.7 s and distance telemetry at 117.8 s. All six operational zones had validated observations at completion. |
| Cached raw session | A different lap pair completed in 34.08 s after the API restarted with acquisition disabled. The calibrated reference was reused and the source files retained their sizes and modification times. |
| Prepared comparison | An identical request returned HTTP 200 with the same validated package in 13.08 ms. A fresh API process with acquisition disabled returned the same package in 12.60 ms. |

The cold run served 14 corner markers. Compressed responses were 11.2 kB for distance and 13.0 kB for elapsed telemetry. Both comparisons retained gaps and showed unavailable corner-time allocation in every zone. The audit validated all 29 Canada package records and both FastF1 SQLite caches, with zero incomplete writes. A clean regeneration matched all nine v1 schemas and the synthetic fixture. The live verifier is `scripts/trackside_live_check.py`. It requires a private store containing the historical catalogue and an uncached Canada session before starting the cold check. The completed Canada telemetry and packages remain available to cached verification.

## Baseline test reconciliation

The M10 baseline recorded 1,102 passes and three expected failures. Collection of `663e2fe` found all 1,105 baseline test IDs, and the final backend collection retained all of them and added 17 Trackside cases. The earlier 1,099-pass backend run contained 1,086 existing passes and 13 Trackside passes. Its 16 skips all had local Baku fixture conditions.

All 16 skipped checks passed when rerun with the original offline inputs, FIA transcriptions and M04/M05 bundles. This covered M03 evidence, FIA transcript parity, M04 legacy parity and M05/M09 scientific regressions. Across the reconciled runs, all 1,102 baseline passing cases and all 17 Trackside cases passed, and the three expected failures retained their classification. The original test files, scientific records and safeguards were preserved. [Baseline verification](HANDOVER.md)

Detailed machine logs and the provider caches stay under the ignored `outputs/tmp/trackside-runtime` directory. M10 A1 still governs public data use. Provider-backed browser serving is private and disabled by default, and real data carries the existing publication policy v2.0 restrictions. The optional historical OpenF1 path retains separate provenance and eligibility. [OpenF1 historical API documentation](https://openf1.org/docs/)
