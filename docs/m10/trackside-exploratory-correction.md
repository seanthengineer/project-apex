# Trackside exploratory correction: checkpoint

Owner assignment of 11 December 2026: "PROJECT APEX | Trackside Architectural Correction". This file is the persistent, provider-independent checkpoint. Read it first when resuming, then inspect both worktrees.

## Branches and recovery points

| Item | Value |
| --- | --- |
| Frontend branch | `feat/trackside-frontend` (primary checkout), recovery checkpoint `5c3f059` |
| Backend branch | `feat/trackside-backend` (worktree `outputs/tmp/trackside-backend`), recovery checkpoint `a214a67` |
| Main baseline | `663e2fe` |
| Integration rule | Backend commits land on `feat/trackside-backend` first, then are cherry-picked onto `feat/trackside-frontend` (as `2cdde87` and `9dcac59` were). |
| Authority | Local commits authorised. No push, no merge into main, no deployment. |

## Policy

Trackside is an exploratory telemetry product. Research Lab keeps its scientific acceptance criteria. Trackside reuses research computations but never inherits their acceptance gates as access prerequisites. Retained boundaries: mathematics (no interpolation across removed samples, no invented values), source integrity (frozen car-feed frames removed before registration, provider identity checks), security (loopback, access key, proxy), provider access and A1 redistribution.

General disclaimer, shown once: "Telemetry and comparative measurements may be approximate due to source sampling and alignment limitations."

## Restriction inventory (audit of 11 December 2026)

Status legend: **remove** (research gate, not needed for exploration), **tier** (keep the research path, add an exploratory fallback), **keep** (genuine boundary).

| # | Location | Restriction | Effect | Decision |
| --- | --- | --- | --- | --- |
| R1 | `trackside/provider.py` `protected()` | M06 reserved circuits (Monza, Hungaroring, Spa, Monaco, Interlagos) in every season, plus Barcelona/Spanish GP (no documented basis; M08A says Barcelona is not protected) | 52 of 196 catalogue entries "restricted", 403 | remove |
| R2 | `comparison/fastf1_adapter.open_session` | Calls the M06 guard before loading | Trackside cannot open reserved circuits even if R1 is removed | remove for Trackside: own loader; research adapter unchanged |
| R3 | `trackside/openf1.py` | `protected_session` 403 at three points | Same as R1 on the OpenF1 path | remove; keep `historical_identity_unverified` (source identity) |
| R4 | handover startup docs | `TRACKSIDE_ALLOW_ACQUISITION=0` | Uncached sessions return `missing_offline_session` | remove: acquisition on for authorised private use |
| R5 | `science._details` | `discover()` failure (e.g. 2023 British GP `duplicate official positions: [15]`) leaves every lap `valid=False, segment=None` | Every lap unselectable, no Free Comparison, no battles | tier: strict discovery, then tolerant inventory and provider-based battles |
| R6 | `science._lap` | `selectable = not reasons` (no lap time, pit lap, deleted or unresolved validity, missing segment clock, segment conflict, unresolved deletion) | Out/in/deleted/unverified/incomplete laps unselectable | remove gate: these become lap kind, validity and notes |
| R7 | `science._details` | Drivers only from `session.results`; laps of other drivers dropped; duplicate (driver, lap) rows dropped entirely | Drivers or laps silently missing | remove: union of results, laps and car data; keep the first duplicate with a note |
| R8 | `science._battle` | Unverified provider classification rejects the battle; `lap_evidence_reasons` REJECTED severities reject it | Official Battle unavailable without FIA verification | tier: identified deciding laps stay comparable with notes; only an unidentifiable pair is ambiguous |
| R9 | `science.comparison` | Free pair requires `selectable` research laps; rejected battle sets every component unavailable | All-or-nothing comparison | remove: only distinct drivers and existing usable laps |
| R10 | `series.from_fastf1` | Requires `LapStartTime` and `Time` | Incomplete laps have no elapsed telemetry | tier: coverage-bounded end when no lap end |
| R11 | `science.prepare_spatial` | Historical (OpenF1) sessions get no registration; lap must be research-eligible (`alignment_eligibility`: IsAccurate, not deleted, all green, not pit, all four timing events, position near events, no zero-fill) and sectors must sum to the lap time | No circuit or distance for most laps | tier |
| R12 | `comparison/calibration` | `calibration_for` needs at least 3 other teams and 2 laps; `ReferenceDivergenceError` above 2 % length disagreement | No circuit reference | tier: research reference, then `atlas.build_circuit` with relaxed lap sets |
| R13 | `science.register_pair` | Any BLOCKING consistency failure rejects both roles; target integrity fail drops that role's stations | No distance telemetry | tier: method fallback D, then C (position projection), then B (speed-scaled); per-role independence |
| R14 | `trackside/observations.serialize` | Member values shown only if eligibility supported or conditional; exploratory pairs show a range only | Approximate measurements withheld | tier: exploratory values shown as approximate; disqualified (removed samples) stays unavailable; within resolution and reversed keep no direction |
| R15 | `trackside/observations.build` | Corner time always unavailable | No duration at all | tier: role estimates from unambiguous supported boundary crossings. Signed pair estimates require a common alignment method and a difference of at least one display step. |
| R16 | `service._process` | Rejected comparison publishes nothing; spatial exception marks reference and distance unavailable together; observations all-or-nothing | Cascading unavailability | remove: per-component and per-zone isolation |
| R17 | Stored records | `session-details`, `session-current`, `comparison-final` and the catalogue persist old rejected and restricted states | Old rejections keep blocking | version: policy version in keys; reference and lap-track intermediates reused |
| R18 | Frontend `store.blocked()` | `restricted` and `unavailable` sessions never requested | Restricted sessions blocked | remove for restricted; keep for genuine `unavailable` |
| R19 | Frontend `Selectors` | `disabled={!lap.selectable}`, "not selectable" labels, quickest selectable prefill | Laps disabled | follow the new lap kinds and validity |
| R20 | Frontend store `rejected` and `failRun` | Same message copied to every pane | Repeated failures | one comparison-level message; pane-specific states |
| R21 | Frontend copy | Evidence labels on every value, long scientific warnings, verbatim job messages | Overwhelming | one disclaimer, short notes, plain status language, detail in Find Out More |

Kept: frozen-frame removal before registration and no bridging (M05 rule), the 600 ms elapsed gap break, value range checks in `series._values`, provider identity checks, two distinct drivers for a comparison, the loopback proxy and access key, A1.

## Architecture

Backend modules (all Trackside-owned; research modules unchanged):

- `trackside/acquire.py`: FastF1 session opening without the M06 guard (Trackside only), with the existing identity checks (season, event, "Qualifying").
- `trackside/inventory.py`: tolerant session inventory. Each step is independently guarded: drivers (results, laps, car data), laps (`laps_from_session`, then a direct `session.laps` fallback), segments (windows, then provider segment, then none), deletions and validity (`match_deletions` and `validity_audit`, then provider flags).
- `trackside/battles.py`: tier 1 `discover()` battles (FIA verified where registered); tier 2 provider-based battles from `classification_from_session` when strict discovery fails, never resolving duplicate or missing boundary positions (those battles are ambiguous).
- `trackside/spatial.py`: reference tiers (research calibration, relaxed `build_circuit`) and per-role registration tiers (research D with consistency, then C, then B), recorded per role.
- `trackside/observations.py`: exploratory serialization and zone-time estimate.
- `service.py`: per-component and per-zone isolation; never lets one failure erase independent parts.

Contract (v1, additive, regenerated by `scripts/trackside_contract.py`):

- `Lap.kind`: `timed`, `out_lap`, `in_lap`, `no_time`. `Lap.validity`: `valid`, `deleted`, `unverified`. `Lap.reasons` are short notes, not gates. `Lap.selectable` is true when the lap has timing or car samples.
- `Battle.derivation`: `discovery` or `provider_fallback`. `Battle.status` `rejected` means the pair is ambiguous or unidentified.
- `Comparison.alignment`: per role `research`, `approximate`, `speed_scaled` or `unavailable`. `Comparison.durations`: per role `{value_ms, basis: lap_time | telemetry_coverage}` or null.
- `Measurement` `corner_time` may carry an exploratory estimate.
- `SessionSummary.availability` keeps its enum; `restricted` is no longer emitted.

Frontend status language: Loading, Downloading telemetry, Processing comparison, Available, Partially available, Temporarily unavailable, Source data unavailable.

## Validation plan

- Deterministic regression fixtures for every R-row that changes behaviour.
- Catalogue-wide audit: every entry, no exclusion by policy.
- Cached sessions: 2023 British (duplicate positions), Canada 2025, Suzuka 2025, Bahrain 2025, Baku 2026, 2018 United States, 2020 Tuscan.
- New acquisitions (non-2025 seasons only, see note): Monaco, Monza, Spa, Hungaroring, Interlagos.
- Research Lab: full pytest and the research regression suites unchanged.
- Authentic browser runs through the real proxy.

Note: the 2025 Monza, Hungaroring and Spa qualifying sessions are the M06 validation sessions, and 2025 Monaco and Interlagos are sealed tests. The project rules forbid downloading them before the protocol is frozen. Trackside no longer blocks them (owner instruction), but this assignment's validation does not open them. Opening them through Trackside would expose the sealed data; that is an owner decision.

## Status

- [x] Audit and inventory (11 December 2026)
- [x] B1 backend access, inventory, battles, comparison, series, versioning (backend `ef706f9`, cherry-picked to frontend as `60e30a7`). Tier-2 battles B and C use the slowest advancing segment time against the fastest eliminated segment time, built from the provider classification, never final positions. Trackside 117 tests pass; full pytest 1203 passed, plus the 3 environmental Baku errors already present at baseline.
  - Source limitations: when the race-control audit cannot run, unflagged laps are `unverified`. The optional OpenF1 historical fallback carries timing and elapsed telemetry without a Trackside circuit reference, distance alignment or tier-2 battles.
- [x] Offline catalogue audit on B1 code (11 December 2026, no acquisition during the audit).
  - All 196 catalogue entries (2018 to 2026) are `discoverable`; none are restricted.
  - All 43 locally cached sessions prepare without error, and every lap is selectable (14,298 laps: 13,929 valid, 369 deleted).
  - Research discovery fails on 4 sessions, which become `limited` with provider-built battles:
    - 2019 Mexico: clock anchors disagree by 8.1 s.
    - 2022 Emilia Romagna.
    - 2023 British: duplicate P15.
    - 2024 Monaco: duplicates at P14 and P15.
  - Battle C is rejected with one sentence in 2023 British and 2024 Monaco.
  - Tier-1 rejection in 2023 Canada, Battle A: VER laps 24 and 25 carry identical provider lap times and timestamp spans (1:25.858). This is a source ambiguity: no official lap identity is invented, and both laps stay in Free Comparison.
  - Battle totals across the cached sessions: 59 complete and 57 limited from discovery; 10 limited from the provider fallback; 3 rejected.
- [x] Previously restricted circuits acquired for validation, using non-2025 seasons (the 2025 validation and sealed sessions are left unopened): 2024 Monaco, 2023 Italian, 2022 Belgian, 2024 Hungarian, 2019 Brazilian. Each downloaded in 16 to 24 s.
- [x] B2 backend spatial tiers, observations and zone time (backend `c0a9d69`, integrated as `91c13eb`). Published role readings use that role's registration. Qualified research values retain their evidence level. Approximate role alignments retain method sensitivity without displaying a point delta on different operands. Missing position can fall back to speed-scaled alignment on genuine car samples and known start/end anchors. The research adapters retain their strict defaults. Comparison cache policy `spatial-1` invalidates B1 results while reusing compatible session records, references and lap tracks.
- [x] Synchronized v1 synthetic fixture (backend `b9c4bc2`, integrated as `493aca2`). Swapped roles reverse signed observations. Relaxed-zone responses carry the correct reference ID. Elapsed-only position gaps remain explicit. The committed fixture and the browser copy have identical SHA-256 hashes.
- [x] Independent review timing safeguards (backend `59116cc`, integrated as `a8f3d4f`). The current synthetic fixture covers the mixed-method case without a signed zone-time comparison.
- [x] F1 frontend selection, progressive display, status and disclaimer. Retain independently usable telemetry and offer actionable retries. The local frontend correction commit includes the generated client artifacts and delivery handover.
- [x] Integration and local verification. Cold and warm provider evidence, catalogue audit, historical comparisons, desktop and mobile captures, and regression results are recorded below. Owner review and independent provider review are recorded in the continuation checkpoint.

## Continuation

The recovered B2 and F1 work is in the existing worktrees. Review reproduced a missing replay control in elapsed-only mode, suppressed recovery actions for limited sessions, stale registered replay data, and late previews overriding a final result. The frontend retains elapsed data through a failed enrichment request. Part retry reprocesses the comparison if its cached package is incomplete. Backend review also verified cache versioning, publication failure isolation and the strict defaults of shared inputs.

## Private integration evidence

The production browser opened Monza 2024 qualifying from a cold provider cache. Preparation returned HTTP 202 and progressed through acquisition, timing, registration and observations. The completed comparison appeared about 107 seconds after navigation. A repeat POST returned HTTP 200 for the same comparison in 25 ms. The corrected backend subsequently prepared a replacement derived package from the cached source in 15.1 s, with a 10 ms repeat POST.

Silverstone 2023 displayed a reason for ambiguous Battle C and opened Free Comparison without losing the session. A deleted Verstappen lap and a Norris out lap completed in 17.7 s after session preparation. The UI labelled the out lap's duration as a telemetry span. The selected zone showed 27 approximate readings and 10 downstream readings. A reference-only 503 was injected over the authentic comparison. Elapsed replay continued, and retry restored the circuit. The warm comparison POST took 28 ms.

Monaco 2024 Official Battle A completed from its cached provider session in about 156 s while other validation ran. Its warm POST took 18 ms. The inspected zone showed 32 available readings, including nine approximate values, and 14 downstream readings. The authenticated stack rejected direct FastAPI requests without the local access key. The logs retain the exact stages, status codes and timing.

The ignored `outputs/tmp/trackside-exploratory-validation/` directory holds provider telemetry validation, browser captures and logs. The private cache is shared between feature worktrees. The cold run used the configured provider and the subsequent checks ran with acquisition disabled.

## Regression and historical evidence

- A cached sweep delivered 24 comparisons across 12 sessions, with one Official Battle and one Free Comparison per session. It covered Silverstone 2023, Monaco 2024, Monza 2023, Spa 2022, Hungaroring 2024, Interlagos 2019, Canada 2025, Suzuka 2025, Bahrain 2025, Baku 2026, Austin 2018 and Mugello 2020. The original diagnostic contains the first 11 cases in `tiers.log`. The single unfinished case was resumed separately in `tuscan.log`. The catalogue audit verifies eligibility across its whole inventory. These comparisons verify availability only for the sessions exercised.
- All three registration outcomes were observed with authentic telemetry. Monaco and Monza had research registration. The Silverstone deleted lap used position projection and the out lap used speed-scaled alignment. Austin used a relaxed circuit reference. Observations with missing input, inadequate bracketing, competing directions or unresolved pair operands remain explicit.
- The production recapture used already-prepared packages after a fresh service start. The browser replayed the Silverstone, Monaco and Monza comparisons. Warm repeat POSTs measured 38–160 ms while other checks ran. The updated Silverstone inspector kept research diagnostics in Find Out More and displayed readable measurement labels at 1440 px and 390 px. The mobile document stayed within its viewport. See `review/report.json` and the private desktop and mobile captures alongside it.
- The backend worktree passed 216 Trackside tests, followed by five contract tests after the synthetic fixture follow-up. The focused shared adapter and Research Lab regression set passed 43 tests. Ruff passed. The recovered full Python run recorded 1,291 passed, 13 skipped and 3 expected failures, with three existing M09 Baku tests blocked at FastF1 schedule lookup. A shared-cache retry reproduced those setup errors. The authentic Baku Trackside cases completed using cached observations.
- Frontend verification includes lint over tracked code and new Trackside source, TypeScript, a production build and 316 Vitest tests. The general lint entry point also sees the pre-existing local `zz-raf.spec.ts` scratch file, which has five lint errors. The scratch file remains outside the deliverable.
- The production Playwright run had 130 passes, 3 project-specific skips and 7 failures. Six inspector failures used stale fixture assumptions after the generated contract supplied real synthetic zone estimates and matching comparison rows. One attempted to observe a short entrance after it settled. The corrected tests assert the same product behavior and detect the entrance at its onset. All 26 focused desktop and mobile reruns passed, including the seven cases and the earlier circuit and battle setup failures. See `release-playwright.json` and `focused-playwright.json`.
- Automated axe checks found zero violations in the authentic Silverstone workstation or technical detail at 1440 px and 390 px. See `accessibility/report.json`.
- Local code, Python, React, TypeScript and validation reviewers checked the recovered implementation. The coding assistant also reviewed the tracked source independently. Its findings led to gating progressive distance on matching alignment metadata, requiring an unambiguous crossing even when a sample lands exactly on the boundary, and withholding a signed zone-time estimate for mixed methods or differences below the display step. Independently supported role estimates remain available. Policy `spatial-2` refreshes affected comparison packages and retains compatible raw and intermediate caches.
- The independent review follow-up passed all 69 affected Python tests, scoped Ruff and frontend lint, TypeScript, the production build, and all 22 targeted desktop and mobile Playwright cases. See `pytest-ind-review-final.log`, `ind-review-web-build.log` and `ind-review-playwright.json`.
- The final private production run regenerated the versioned comparisons from existing cached inputs and intermediates. Silverstone Free Comparison took 12.4 s, Monaco Official Battle A took 33.0 s and Monza Official Battle A took 19.7 s. Warm POSTs took 18–50 ms. All eight inspected Silverstone zones retained both role timing estimates and withheld the signed mixed-method timing difference. Elapsed replay again survived and recovered from an injected reference-only failure. See `final-review/report.json` and the desktop and mobile captures alongside it.

M10 A1 still blocks public redistribution. Provider timing, channels and circuit references remain subject to actual source availability. Trackside's approximate alignment and zone times carry their limitations into the inspector and are not scientific conclusions.

For local review, use the existing `feat/trackside-frontend` and `feat/trackside-backend` tips. The frontend already contains the backend correction and fixture commits. Use the shared private acquisition cache and the startup settings in the handover. [Local startup](trackside-frontend.md#local-startup) · [API contract](trackside-contract.md)

## Weather integration checkpoint (13 December 2026)

- **Contract and timestamp association.** Additive `LapWeather` (`air_temp_c`, `track_temp_c`, `humidity_pct`, `pressure_mbar`, `wind_speed_ms`, `wind_direction_deg`, `rainfall`) on `LapContext.weather` (`schema_version: 1` preserved). `src/apex/trackside/weather.py` associates each lap with the first FastF1 `session.weather_data` observation inside its session-time window `[start, end]` (`LapClock.window` for incomplete/out/in laps, or `LapStartTime`/`Time`), falling back to the most recent observation within 300 s before the lap. No circular wind angles are averaged, no samples are interpolated, and no future observation is extrapolated backward. FastF1 `conv(0)` missing-key artifacts (`0 mbar` pressure, `0 %` humidity, and all-zero corrupt rows) are rejected as `None`, while valid `0.0 °C` temperatures and `0°`–`360°` integer wind directions are retained.
- **Caching, supplementation and satellite preservation.** `POLICY` advances to `exploratory-2` to refresh pre-weather `session-details` and `comparison-final` records while `METHOD` (`trackside-v1-m07-m09.1`) and `Store.fingerprint` for sessions that already carry `weather_data.ff1pkl` stay unchanged, preserving every spatial `reference-inputs`, `lap-tracks`, and exact satellite `reference_id` registration (verified: Suzuka 2025 Battle A retains `ref-01b2f7106302286b5ad6b3ba54e74d85` and `/trackside/imagery/ref-01b2f7106302286b5ad6b3ba54e74d85` returns HTTP 200). For the 18 legacy M01–M06 folders in read-only `data/cache` cached without `weather_data.ff1pkl`, offline mode (`TRACKSIDE_ALLOW_ACQUISITION=0`) degrades cleanly to `weather: null` (`–` dashes), whereas `TRACKSIDE_ALLOW_ACQUISITION=1` supplements `weather_data.ff1pkl` into `TRACKSIDE_ACQUISITION_CACHE` without modifying `data/cache`, persisting a negative-cache marker when upstream genuinely lacks weather so restarts never loop on `409`.
- **Frontend Conditions tab.** `web/lib/trackside/workstation.ts` (`weatherRows`) and `web/components/trackside/LapOverview.tsx` render all seven FastF1 rows (`Air temperature`, `Track temperature`, `Humidity`, `Atmospheric pressure`, `Wind speed`, `Wind direction`, `Rainfall`) with U+2212 minus and units (`°C`, `%`, `mbar`, `m/s`, `°`, `Yes`/`No`), displaying unavailable measurements as `–` (`aria-label="Unavailable"`).
- **Live authentic verification (`outputs/tmp/trackside-weather-validation/`).** Verified through the production Next.js server, FastAPI proxy, and headless Chrome (0 console/page errors, 0 horizontal overflow at 1440 px and 390 px, 0 axe-core WCAG A/AA violations):
  - Cached session (`2025_Japanese_Grand_Prix`, Battle A): VER (`14.4 °C`, `28.8 °C`, `61.0 %`, `1013.2 mbar`, `3.2 m/s`, `121°`, `No`) vs NOR (`14.4 °C`, `28.7 °C`, `60.0 %`, `1013.2 mbar`, `3.6 m/s`, `149°`, `No`), matching raw `lap.get_weather_data()`.
  - Cached wet/dry Free Comparison (`2024_British_Grand_Prix`): RUS wet lap (`Rainfall: Yes`, `19.0 °C` track) vs HAM incomplete out lap (`Rainfall: No`, `23.9 °C` track) associated via `LapClock`.
  - Partial cache offline -> online supplement (`2025_Saudi_Arabian_Grand_Prix`): rendered `–` dashes across all seven rows offline, then automatically supplemented `weather_data.ff1pkl` into `acquisition_cache` (`data/cache` untouched) and rendered `31.1 °C`, `36.9 °C`, `45.0 %`, `1006.6 mbar`, `0.5 m/s`, `147°`, `No` offline thereafter.
  - Newly acquired cold session (`2024_Austrian_Grand_Prix`, Battle A): acquired 10 FastF1 files in 56.45 s and rendered `31.0 °C`, `44.5 °C`, `39.0 %`, `938.2 mbar`, `1.2 m/s`, `7°`, `No` in Chrome, matching raw `lap.get_weather_data()`.
- **Checks and review.** Trackside + satellite Python suite: 239 passed (including 9 new weather tests and 6 contract tests); `ruff check .` passed across both worktrees; frontend `typecheck`, tracked `eslint`, production `next build`, 337 Vitest unit tests, and 137 Playwright Trackside E2E tests (desktop and mobile) passed with 0 failures. Independent ECC code/scientific review findings (D1, D2, M1, M2) were fixed test-first. Backend-owned edits landed on `feat/trackside-backend` (`8b2f459`) and were cherry-picked onto `feat/trackside-frontend` (`b7a0d77`), followed by the frontend Conditions tab and checkpoint commit.
