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
| R15 | `trackside/observations.build` | Corner time always unavailable | No duration at all | tier: exploratory zone time from registered boundaries where gap-free, else unavailable |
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
- [ ] B1 backend access, inventory, battles, comparison, series, versioning
- [ ] B2 backend spatial tiers, observations, zone time
- [ ] F1 frontend selection, status language, messages, disclaimer
- [ ] Integration on real backend, validation, reviews, report

## Continuation

Resume from the first unchecked status item. Each stage records its commits here.
