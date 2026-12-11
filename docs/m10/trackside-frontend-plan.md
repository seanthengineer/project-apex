# Trackside Frontend Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete, locally operational Trackside workstation (entrance, identity, selection, circuit, replay, telemetry, inspector, explanation, takeaway) against the Trackside v1 backend, for owner review.

**Architecture:** A typed client adapter (`web/lib/trackside/`) speaks the v1 contract through one transport interface, served either by same-origin HTTP (`/api/trackside/v1`, proxied to the private FastAPI service) or by the committed synthetic fixture. One external store owns selection, progressive per-pane loading and stale-response protection; one playback clock owns time. Components under `web/components/trackside/` subscribe to both; per-frame work writes to the DOM, SVG and ECharts imperatively, never through React state.

**Tech Stack:** Next.js 16.5 App Router, React 19.3, TypeScript, CSS modules, Apache ECharts (tree-shaken `echarts/core`), d3-zoom and d3-selection with hand-built SVG, GSAP with `@gsap/react`, Vitest (unit), Playwright 1.65 (browser).

**Spec:** the owner's Trackside implementation brief of 10 December 2026 (24 sections, pasted in session; its decisions are restated in Global Constraints) · `docs/m10/trackside-contract.md` · `docs/m10/trackside-backend-handover.md` · `contracts/trackside/v1/*.schema.json` and `fixtures/workstation.json` · visual reference `design-references/m10/05_Trackside_Workstation_Reference.png` (composition only).

## Global Constraints

- Branch `feat/trackside-frontend` from `f187dda`. Local commits only, noreply identity: `git -c user.name="Sean Nathaniel" -c user.email="238682460+seanthengineer@users.noreply.github.com" commit -F <file>`. No push, no merge, no deployment.
- Frontend write scope: `web/app/trackside/**`, `web/components/trackside/**`, `web/lib/trackside/**`, `web/tests/trackside*.spec.ts`, `web/tests/trackside-helpers.ts`, `web/public/trackside/**`, `web/package.json`/lockfile, `web/vitest.config.ts`. Minimal coordinated edits only to `web/components/home/Destinations.tsx` (entrance hand-off). Never edit `src/apex/trackside/**`, `contracts/**`, `web/app/api/trackside/**`, `web/lib/server/trackside/**`.
- Palette: Mugello burgundy `#490A16` dominant; porcelain `#F5F1EB` type; machined satin silver `#C6C9CF` only for physical objects (logo, rods, the Hungaroring object); black `#000000`. Use existing tokens in `web/app/globals.css`. No glassmorphism, no decorative gradients, no generic rounded cards; radii stay `--radius-1` (2px).
- Retain the approved header (`SiteHeader`) unchanged and an `h1` reading exactly `Trackside`.
- No em dashes (U+2014) in any rendered text. Signed values use U+2212 minus.
- Sign convention: every difference is role A minus role B; negative means A is faster or lower. Never compute an observation difference in the browser: show only the backend's `scope: "pair"` record.
- Pair records: `value` non-null only when directional and measured; `value: null` with limitation "No resolved difference." means within resolution (show "Within resolution", no direction, no colour); exploratory pairs show only their range, labelled Exploratory; Unavailable shows the word "Unavailable", never 0.
- Corner-time allocation stays Unavailable. No station-based time differences, local passing-time readouts or progress percentages anywhere.
- Brake is binary (step, never smoothed); gear is discrete (step); `drs_code` only where the channel registry marks it available, labelled "DRS (provider code)"; never infer active aero or ERS.
- Interpolate continuous channels and replay positions only between adjacent points inside coverage, never across a `break_before` entry for that channel (or `position`), never across `null`.
- `Synthetic development data` label visible whenever any loaded payload has `provenance.data_kind === "synthetic"`.
- Timing provenance: show `fia_verified` vs `provider_reported` per value (a small, labelled mark, with full text in an accessible description).
- Identity: no driver photographs; vertical stack per driver: constructor logo beside team name, driver full name, oversized number. Number and name come from the session record. Logos only from legitimately licensed sources with a provenance record; otherwise team name without logo. Official F1 driver-number artwork is not used (no licence); numbers are typographic.
- Dual colour system: `identityColour` for number, constructor accent; `timingColour` for traces, markers, cursors, legends, driver timing values. Never alter an official colour; fix contrast with darker instrument wells, outlines and halos.
- Same constructor or ΔE(OKLab×100) < 15: role B dashed line, square marker, outlined; role A circle, solid (existing project rule, `src/apex/corners/style.py`). Driver codes always printed next to colour.
- Motion: purposeful, settles once the workstation is active; no continuous loops while idle; full GSAP cleanup on unmount; `prefers-reduced-motion` gives instant states.
- Network: relative URLs under `/api/trackside/v1` only; no requests inside animation frames; no secrets in browser code.
- Checks before any commit: from `web/`: `npm run lint`, `npm run typecheck`, `npx vitest run`, relevant Playwright specs. Ponytail stays disabled.

## Review Focus

1. **Switching selection while a 202 job is polling** (session, battle, swap, laps): the old job's progress or result must never appear on the new selection. Pinned in Task 2 (`stale job result is ignored after reselect`).
2. **Partial availability with a running job**: timing ready, reference pending, distance pending. Timing board and elapsed telemetry must show; map shows a stage message, not an empty frame or an error. Pinned in Task 5 spec (`progressive panes`).
3. **Rejected battle or 422 free selection**: the workstation keeps the previous layout, explains the reason text, offers other battles; nothing crashes on `roles.A === null`. Pinned in Task 5 spec (`rejected battle`).
4. **Gaps and early coverage end**: traces break, replay marker disappears inside a gap and shows "Finished" after the shorter lap ends; values read "Unavailable" at the cursor. Pinned in Tasks 3 (unit) and 6/7 specs.
5. **Backend disabled (403 `real_data_disabled`) in a production build**: page shows the unconnected state with disabled Season, Grand Prix, Session, Battle selectors and the sentence "Nothing on this page is sample data." (keeps `smoke.spec.ts` unchanged). Pinned in Task 5 spec.

---

## File Structure

| File | Responsibility |
| --- | --- |
| `web/lib/trackside/contract.gen.ts` | Types generated from the v1 JSON Schemas (`npm run trackside:types`). Never hand-edited. |
| `web/lib/trackside/contract.ts` | Friendly re-exports, `Envelope<T>`, `Role`, `Selection`, `ChannelKey`. |
| `web/lib/trackside/client.ts` | Transport interface, HTTP transport, typed client, error class, job polling. |
| `web/lib/trackside/fixtureTransport.ts` | Fixture transport simulating 200/202/jobs/errors from `fixtures/workstation.json`. |
| `web/lib/trackside/store.ts` | External store: selection orchestration, progressive panes, stale protection, URL sync. |
| `web/lib/trackside/clock.ts` | The one playback clock. |
| `web/lib/trackside/geometry.ts` | Reference line projection, station to point, series lookups with gap rules. |
| `web/lib/trackside/format.ts` | Time, delta, unit and unavailable formatting. |
| `web/lib/trackside/observations.ts` | Grouping zone measurements into inspector rows; downstream table. |
| `web/lib/trackside/takeaway.ts` | Deterministic key-takeaway text. |
| `web/lib/trackside/identity/*` | Constructor registry, colour table, logo provenance, resolution and pair styles. |
| `web/public/trackside/identity/logos/*` | Sanitised logo files. |
| `web/components/trackside/*` | UI components (one per instrument) and CSS modules. |
| `web/app/trackside/page.tsx` | Server page: metadata, `h1`, mounts `Workstation`. |
| `web/tests/trackside-helpers.ts` | Playwright route interception from the fixture, plus derived synthetic variants. |
| `docs/m10/trackside-frontend.md` | Final delivery notes: startup, provenance registry, limitations, evidence. |

---

### Task 1: Contract types, client adapter, fixture transport

**Files:** Create `web/lib/trackside/{contract.gen.ts,contract.ts,client.ts,fixtureTransport.ts,client.test.ts}`, `web/vitest.config.ts`. Modify `web/package.json` (scripts `trackside:types`, `test:unit`; devDeps `vitest`, `json-schema-to-typescript`).

**Interfaces (Produces):**
```ts
export type Envelope<T> = { schema_version: 1; revision: string; data: T };
export type Role = "A" | "B";
export type Selection = { mode: "official"; battle: "A" | "B" | "C" } | { mode: "free"; lap_a: string; lap_b: string };
export type Transport = (req: { method: "GET" | "POST" | "DELETE"; path: string; body?: unknown; signal?: AbortSignal }) => Promise<{ status: number; body: unknown }>;
export class TracksideError extends Error { status: number; code: string; retryable: boolean }
export type Outcome<T> = { kind: "ready"; envelope: Envelope<T> } | { kind: "job"; job: Job };
export function createClient(t: Transport): TracksideClient;
// TracksideClient: catalogue, refreshCatalogue, session, prepareSession, comparison, submitComparison,
// reference, series(comparisonId, axis), zone(comparisonId, zoneId), job, cancelJob. All take an optional AbortSignal.
export function selectionQuery(s: Selection): string; // "mode=official&battle=A" | "mode=free&lap_a=..&lap_b=.." (encodeURIComponent)
export function pollJob(client: TracksideClient, job: Job, o: { signal: AbortSignal; onProgress: (j: Job) => void }): Promise<Job>;
export const httpTransport: Transport; // fetch("/api/trackside/v1/" + path), JSON, cache "no-store"
export function fixtureTransport(f: FixtureFile, o?: { latencyMs?: number; asJobs?: boolean; failOnce?: string[] }): Transport;
export function defaultTransport(): Transport; // fixture when process.env.NEXT_PUBLIC_TRACKSIDE_FIXTURE === "1", else http
```

- [ ] Step 1: write `client.test.ts`: `parses envelopes`, `maps error envelope to TracksideError (status, code, retryable)`, `POST comparison 202 returns job outcome`, `pollJob waits retry_after_ms (clamped 400..4000) and resolves on succeeded|failed|cancelled`, `aborting pollJob stops polling and never sends DELETE`, `fixture transport serves every fixture key and 404 path_not_found otherwise`, `selectionQuery encodes lap ids`.
- [ ] Step 2: run `npx vitest run lib/trackside/client.test.ts`; expect failures.
- [ ] Step 3: generate types with json-schema-to-typescript from all nine schemas; implement modules.
- [ ] Step 4: tests pass; `npm run lint`, `npm run typecheck` pass.

### Task 2: Store (selection, progressive loading, stale protection)

**Files:** Create `web/lib/trackside/store.ts`, `store.test.ts`.

**Interfaces (Produces):**
```ts
export type PaneStatus = "idle" | "loading" | "ready" | "limited" | "unavailable" | "rejected" | "error";
export type Pane<T> = { status: PaneStatus; data: T | null; error: TracksideError | null; message: string | null };
export type TracksideState = {
  connection: "connecting" | "connected" | "disabled" | "error";
  catalogue: Pane<Catalogue>; sessionId: string | null; session: Pane<SessionDetails>;
  selection: Selection | null; comparison: Pane<Comparison>; job: Job | null;
  reference: Pane<Reference>; distance: Pane<Series>; elapsed: Pane<Series>;
  zoneId: number | null; zone: Pane<ZoneObservations>; inspection: [number, number] | null;
  synthetic: boolean; revision: string | null;
};
export function createTracksideStore(client: TracksideClient, o?: { initial?: Partial<UrlSelection> }): TracksideStore;
// TracksideStore: getState, subscribe, init(), selectSeason(y), selectSession(id), selectOfficial(code),
// selectFree(lapA, lapB), swapRoles(), selectZone(id | null), setInspection(range | null), retry(pane), dispose().
export function useTrackside<T>(store: TracksideStore, pick: (s: TracksideState) => T): T; // useSyncExternalStore
export type UrlSelection = { session: string; mode: "official" | "free"; battle?: "A" | "B" | "C"; lapA?: string; lapB?: string; zone?: number };
export function readUrlSelection(search: string): Partial<UrlSelection>; export function writeUrlSelection(s: TracksideState): string;
```
Rules: every selection bumps a generation token and aborts the previous `AbortController`; results apply only if generation, `revision`, `comparison_id`, `reference_id` and `axis` match. A running job's `availability` drives which panes fetch (`ready` parts fetched once each). 403 `real_data_disabled` sets `connection: "disabled"`. Default selection: URL, else newest season's first `ready` session, Official Battle A. Session `409 session_pending` triggers `prepareSession` and job polling. Abandoning polling never sends DELETE. `synthetic` is true if any loaded payload is synthetic.

- [ ] Step 1: tests: `init loads catalogue then default session and battle A`, `stale job result is ignored after reselect`, `stale series with wrong axis or comparison_id is dropped`, `progressive: timing visible while reference pending`, `rejected battle sets comparison rejected with reasons and clears panes`, `422 free selection surfaces reason`, `403 sets connection disabled`, `retryable failure then retry resubmits original request`, `swapRoles requests swapped lap order`, `zone fetch only on selectZone`, `url round trip`.
- [ ] Step 2–4: fail, implement, pass; lint, typecheck.

### Task 3: Clock, geometry, format, observations, takeaway

**Files:** Create `web/lib/trackside/{clock,geometry,format,observations,takeaway}.ts` and a `.test.ts` per module.

**Interfaces (Produces):**
```ts
// clock.ts
export type ClockSnapshot = { mode: "elapsed" | "distance"; playing: boolean; elapsedMs: number; durationMs: number; rate: number; stationM: number | null; hoverM: number | null };
// hover(stationM | null): pointer inspection shared by map and charts; changes no mode and starts no frame loop.
export function createClock(o?: { raf?: (cb: FrameRequestCallback) => number; caf?: (h: number) => void; now?: () => number }): PlaybackClock;
// PlaybackClock: getSnapshot, subscribe(fn) => unsubscribe, configure({ durationMs, lengthM }), play, pause, toggle,
// restart, seekElapsed(ms), setRate(0.25|0.5|1|2|4), scrubDistance(stationM) (pauses, mode "distance"), reset, dispose.
// geometry.ts
export type Projector = { toScreen(x: number, y: number): [number, number]; box: { w: number; h: number } };
export function makeProjector(line: RefPoint[], rotationDeg: number, box: { w: number; h: number; pad: number }): Projector;
export function stationToXY(line: RefPoint[], stationM: number): { x: number; y: number; heading: number } | null;
export function roleStationAt(s: LapSeries, elapsedMs: number): { stationM: number | null; finished: boolean };
export function valueAt(s: LapSeries, axisValue: number, key: ChannelKey, kind: "continuous" | "discrete"): number | boolean | null;
export function covered(s: LapSeries, key: ChannelKey | "position", at: number): boolean;
// format.ts
export function lapTime(ms: number | null): string;  // 71365 -> "1:11.365"; null -> "Unavailable"
export function sectorTime(ms: number | null): string; // 21407 -> "21.407"
export function signedMs(ms: number | null): string;  // -160 -> "−0.160", 0 -> "0.000", null -> "Unavailable"
export function measurement(v: number | null, unit: string, resolution: number | null): string;
// observations.ts
export type InspectorRow = { quantity: string; label: string; phase: string; unit: string; A: Measurement | null; B: Measurement | null; pair: Measurement | null };
export function inspectorRows(z: ZoneObservations): InspectorRow[]; // fixed phase order approach, braking, minimum, exit, recovery, straight, corner
export function downstreamRows(z: ZoneObservations): { offsetM: number; stationM: number | null; A; B; pair }[];
export function pairReading(p: Measurement | null): { kind: "directional" | "within" | "exploratory" | "unavailable"; text: string };
// takeaway.ts
export function takeaway(c: Comparison, names: Record<Role, { code: string; name: string }>, zone: ZoneObservations | null, zoneLabel: string | null): { headline: string; body: string[]; caveats: string[] };
```
- [ ] Tests: clock `one raf loop only while playing`, `stops at durationMs`, `scrubDistance pauses`, `dispose cancels frame`; geometry `stationToXY interpolates along line and wraps at length`, `roleStationAt null inside position gap and across break_before position`, `finished after coverage end`, `valueAt discrete uses previous sample, continuous never bridges null`; format exact strings above; observations `within resolution reads "Within resolution"`, `exploratory shows range only`, `unavailable never 0`, `corner_time row always Unavailable`; takeaway `uses official delta and names faster role`, `tie says level on official time`, `no directional claim from within-resolution pair`, `rejected comparison explains reason`, `no causal verbs (because, caused, due to)`.

### Task 4: Identity registry and assets (parallel with Tasks 1–3)

**Files:** Create `web/lib/trackside/identity/{constructors.ts,colours.ts,resolve.ts,provenance.ts,resolve.test.ts}`, `web/scripts/trackside-team-colours.py` (offline extraction from the local FastF1 cache, writes JSON to `outputs/generated/`), `web/public/trackside/identity/logos/*`, `docs/m10/trackside-identity-provenance.md`.

**Interfaces (Produces):**
```ts
export type Logo = { src: string; width: number; height: number; alt: string; sourceUrl: string; licence: string; trademark: string; retrieved: string; sha256: string };
export type ConstructorIdentity = { id: string; name: string; seasons: [number, number]; aliases: string[]; identityColour: string; timingColour: string; colourSource: string; logo: Logo | null; logoNote: string | null };
export type DriverIdentity = { driverId: string; code: string; name: string; carNumber: string; numberArtwork: null; team: string; constructor: ConstructorIdentity | null; identityColour: string; timingColour: string };
export type RoleStyle = { colour: string; dash: "solid" | "dashed"; marker: "circle" | "square"; outline: boolean };
export function constructorFor(season: number, team: string): ConstructorIdentity | null;
export function resolveIdentity(season: number, driver: Driver): DriverIdentity;
export function pairStyles(a: DriverIdentity, b: DriverIdentity): Record<Role, RoleStyle>;
export function contrast(fg: string, bg: string): number; export function deltaE(a: string, b: string): number;
```
Rules: 2026 colours exactly the owner table (identity and timing columns). 2018–2025 identity = timing = F1 live-timing `TeamColour` from cached sessions (one source session per season and team, recorded), aliases from cached `TeamName` strings (for example Force India, Racing Point, Toro Rosso, AlphaTauri, RB, Racing Bulls, Alfa Romeo, Kick Sauber, Renault, Alpine, Haas F1 Team). Gaps documented, not guessed. Unknown team: neutral fallback (porcelain solid A, porcelain dashed B), no logo. Logos: only Wikimedia Commons (or equivalent) files whose page states a free licence or public-domain status; record URL, licence, trademark note, retrieval date, SHA-256; sanitise SVG (no scripts, event handlers, foreignObject, external hrefs); render via `<img>` only. No formula1.com or press-kit assets.
- [ ] Tests: `2026 Red Bull identity #3671C6 timing #4781D7`, `2021 car 33 Verstappen resolves Red Bull Racing 2021 colour`, `AlphaTauri 2020 and Racing Bulls 2025 are distinct records`, `unknown team falls back without logo`, `team-mates get dashed square B`, `every timing colour reaches 3:1 against the instrument well colour`, `every logo file exists and matches sha256`.

### Task 5: Workstation shell, selectors, identity, timing, lap overview, states

**Files:** Rewrite `web/app/trackside/page.tsx`, `trackside.module.css`. Create `web/components/trackside/{Workstation,Selectors,DriverIdentity,TimingBoard,LapOverview,PaneState,SyntheticLabel,Announcer}.tsx` with CSS modules; `web/tests/trackside-helpers.ts`, `web/tests/trackside.spec.ts`.

Layout: upper (selectors; A identity | central timing board | B identity mirrored), central three columns 22 / 53 / 25 (lap overview | circuit slot | inspector slot), lower 77 / 23 (telemetry slot | takeaway slot), then the technical-detail slot. Slots render `PaneState` placeholders until Tasks 6–8. Tablet (768–1279 px): circuit full width, lap overview and inspector side by side, telemetry full width. Mobile (< 768 px): one column, identities side by side compact, no horizontal overflow. Free Comparison selectors: Driver A, Lap A, Driver B, Lap B (laps grouped by segment, with lap time, tyre and ineligibility reasons; unselectable laps disabled with reason), swap button. Official: Battle select with labels "A · Pole: P1 vs P2 (Q3)", "B · Q3 cut: P10 vs P11 (Q2)", "C · Q2 cut: P15 vs P16 (Q1)" adapted from `battle.title`/`segment`; rejected battles listed with their reason. Unconnected state keeps disabled Season, Grand Prix, Session, Battle selects and "Nothing on this page is sample data."
- [ ] Spec tests (desktop and mobile projects): `unconnected state when backend disabled`, `synthetic label visible with fixture`, `official battle A renders identities, timing and deltas matching fixture`, `rejected battle`, `free comparison and swap reverse signed deltas`, `progressive panes`, `retryable error then retry`, `keyboard reaches every selector in order with visible unobscured focus`, `no horizontal overflow at 390, 820, 1440`, `no em dashes`.

### Task 6: Circuit map and replay

**Files:** Create `web/components/trackside/{CircuitMap,ReplayBar,useClock}.tsx` + CSS; `web/tests/trackside-circuit.spec.ts`. Add deps `d3-zoom`, `d3-selection` (+ types).

SVG from `reference.line` via `makeProjector` (rotation applied), start/finish and timing lines (labelled by `label`; null station omitted), numbered markers from `markers` (label in a ring), zones as highlighted line segments with `zone.label` and corner labels, distinct from numbered markers. Zoom/pan (wheel, drag, pinch, +/−/0 keys, buttons Zoom in, Zoom out, Reset), Expand (full-viewport dialog, Escape closes, focus returns). Zones keyboard-focusable (roving tabindex, Enter selects). Driver markers: two role markers per `roleStationAt` (elapsed) or one shared station (distance) with perpendicular separation; hidden in gaps; finished state label. Replay bar: play/pause, restart, seek slider (elapsed, `aria-valuetext` "12.4 s of 1:11.525"), rate select 0.25×–4×, previous/next zone, elapsed/total, per-driver status (Running, Finished, No position data). Circuit draws in (stroke) once when a new reference arrives, instant under reduced motion. Overlap note: "Positions are registered to one common reference line; lateral racing lines are not measured."
- [ ] Spec tests: `map renders reference line, timing lines and zones from fixture`, `missing markers shows zone labels only`, `select zone by click and keyboard updates store and inspector slot`, `play advances both markers and stops at longer lap`, `shorter lap shows Finished`, `marker hidden inside gap`, `scrub pauses replay`, `zoom buttons and reset`, `expand dialog traps and restores focus`, `no animation frames while paused (rAF count)`.

### Task 7: Telemetry graphs

**Files:** Create `web/components/trackside/{Telemetry,ChannelToggles,echarts}.ts(x)` + CSS; `web/tests/trackside-telemetry.spec.ts`. Add dep `echarts` (import from `echarts/core` with `LineChart`, `GridComponent`, `AxisPointerComponent`, `DataZoomComponent`, `MarkAreaComponent`, `MarkLineComponent`, `CanvasRenderer`), loaded via dynamic import.

One chart instance, stacked grids per visible channel, shared x axis (Distance, reference metres; optional Time axis from elapsed series), `connectNulls: false`, step lines for discrete channels, brake as 0/1 step labelled On/Off, timing colours with role dash style, legend with driver codes, linked crosshair, synchronised `dataZoom` (inside + slider), selected zone `markArea`, replay cursors via `markLine` updated imperatively from the clock (throttled to the frame, no React re-render). Channel toggles: Speed, Throttle, Brake, Gear (default on), RPM, DRS (provider code) (default off; disabled with reason when unavailable). Readout row at the cursor with values per role and units, "Unavailable" in gaps. Accessible: chart `role="img"` with summary; a visually hidden table of values at the cursor.
- [ ] Spec tests: `series render with breaks at break_before`, `brake rendered as steps`, `toggles hide channels`, `DRS disabled when unavailable`, `zone selection sets zoom window to zone`, `hover cursor syncs map marker`, `readout says Unavailable inside gap`.

### Task 8: Corner inspector, key takeaway, technical detail

**Files:** Create `web/components/trackside/{CornerInspector,EvidenceMark,KeyTakeaway,TechnicalDetail,DownstreamChart}.tsx` + CSS; `web/tests/trackside-inspector.spec.ts`.

Inspector: zone select (prev/next), rows from `inspectorRows` in this order: approach maximum speed, lift onset, brake onset, reference entry speed, entry gear, sampled minimum speed, sampled minimum-speed location (labelled "Sampled minimum, not a geometric apex"), throttle pickup, full-throttle recovery, reference exit speed, downstream 0/50/100/200/400/800 m; columns A, B, Difference (A − B) with `pairReading`; evidence mark (filled, filled, ring, dashed ring per existing decision) plus text level; range and resolution in a detail disclosure. Takeaway from `takeaway()`. Find Out More: GSAP-controlled transition (the selected zone's path travels from map to the detail section header, 600 ms, instant under reduced motion), scroll and focus to `TechnicalDetail` (`id="trackside-detail"`). Detail sections: comparative telemetry (zone-window chart reusing Task 7), braking and approach, entry and minimum speed, throttle and acceleration, exit and downstream (DownstreamChart with ranges), uncertainty (range kind, resolution, per-method B/C/D/E-path), limitations, provenance (session, lap IDs, reference ID, source, method version, input fingerprint, claim ID). Return to Circuit restores scroll to the map and focus to the selected zone; replay position and inspection range unchanged.
- [ ] Spec tests: `inspector values equal fixture zone response`, `withheld observation reads Unavailable not 0`, `within resolution has no direction`, `corner time Unavailable`, `find out more and return preserve zone, range and replay time`, `takeaway text deterministic for fixture`.

### Task 9: Cinematic entrance

**Files:** Create `web/components/trackside/{Entrance,HungaroringSilhouette}.tsx` + CSS; modify `web/components/home/Destinations.tsx` (write `sessionStorage["apex:trackside-entrance"] = JSON.stringify({ t: Date.now(), rect })` at activation; nothing else); `web/tests/trackside-entrance.spec.ts`.

From the landing hand-over's end pose (face on, expanded), a fixed overlay draws the same OSM Hungaroring outline as machined silver (reuse `HUNGARORING` and the layered SVG stand-in treatment) at the stored rect, then GSAP: tilt toward the viewer and expand past the viewport while fading (≈ 700 ms), as workstation regions reveal in a short stagger (choreograph skill; ≈ 400 ms). The analytical circuit is never morphed from the Hungaroring: it draws in on its own when its reference arrives. Hand-off older than 4 s or absent: only the short reveal. Reduced motion: no overlay, instant. Overlay `pointer-events: none`, `aria-hidden`, killed on unmount or navigation; nothing runs after settle.
- [ ] Spec tests: `arrival from landing plays entrance and settles (no rAF after 1.5 s)`, `direct load has no overlay`, `reduced motion has no overlay`, `navigating away mid-entrance leaves no timeline or overlay`, plus `home.spec.ts` and `smoke.spec.ts` unchanged and passing.

### Task 10: Integration, refinement, review, delivery

- [ ] Start FastAPI from the backend worktree on 127.0.0.1:8765 with the handover environment (existing private storage, `TRACKSIDE_ALLOW_ACQUISITION=0`), and Next.js on 127.0.0.1 with `TRACKSIDE_LOCAL_REAL_DATA=1`. Exercise Official A/B/C and a free pair on prepared sessions; compare displayed timing, deltas and inspector values with raw API responses (scripted, values not saved to Git).
- [ ] Design passes (impeccable critique/polish, ui-ux-pro-max, taste, emil-design-eng, choreograph) on real screenshots at 1440×900, 1920×1080, 1024×768, 820×1180, 390×844; fix material findings.
- [ ] Reviews: a11y (ecc:a11y-architect plus axe), performance (rAF idle, bundle, ECharts lazy chunk), security (no key or provider data in client bundle, proxy boundary unchanged), ecc:react-reviewer, Codex review where available (max three cycles).
- [ ] Full regression: lint, typecheck, vitest, full Playwright (lab and site-only builds), `python -m pytest -q`, `python -m ruff check .`.
- [ ] Write `docs/m10/trackside-frontend.md` (startup, architecture, provenance registry link, limitations, evidence), update `docs/m10/HANDOVER.md` and `release-blockers.md` A2; screenshots to `outputs/generated/trackside/`.

---

## Decisions recorded for owner review

- React Bits and Kokonut UI: evaluated; Kokonut needs Tailwind and shadcn, which this codebase does not use, and React Bits' components are decorative text and background effects the brief excludes. Not adopted unless a specific component earns its place during refinement.
- Three.js / R3F: the landing's silver object already uses three.js; the entrance continues it as the matching layered SVG stand-in to avoid a second WebGL context on a data page. Revisit if the hand-off seam is visible.
- "Maximum speed" in the lap overview: the contract has no lap-level speed trap. The overview shows "Highest sampled speed (car feed)" only when the lap's speed coverage spans the full reference, else "Unavailable". Owner to confirm or remove.
- Driver-number artwork: official F1 number artwork has no usable licence; numbers are an intentional typographic treatment in the identity colour.

## Checkpoint log

| Date | Checkpoint | Commit |
| --- | --- | --- |
| 2026-12-10 | Branch `feat/trackside-frontend` created from `f187dda`; old contract draft moved to `outputs/tmp/trackside-contract-review-draft-2026-12-10.md`; plan written. | (pending) |
| 2026-12-11 | Recovered the frontend Task 7 checkpoint, completed Tasks 7–9, and validated authentic Canada comparisons and the production review build. The handover records the local owner-review checkpoint and outstanding independent review. | [Frontend handover](trackside-frontend.md) |
