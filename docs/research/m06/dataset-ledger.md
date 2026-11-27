# M06 dataset ledger

Permanent record of every session used in M06. **A row is written before the download it describes** (assignment §4). Caches live in `data/cache/` (git-ignored) and are never committed.

## Existing development sessions (no download)

| # | Circuit | Season / event | Session | Tier | Purpose | Status |
|---|---|---|---|---|---|---|
| E1 | Suzuka | 2025 Japanese GP | Q | Development (M02b) | Stage 0 harness, R-repro, E1, E2 | Cached since M02b (42 MB) |
| E2 | Baku | 2026 Azerbaijan GP | Q | Development (M03–M05) | Stage 0 harness, R-repro, E1, E2 | Cached since M03 (44 MB) |

## Reserved sessions (never downloaded in M06 unless released)

| Tier | Sessions | Status |
|---|---|---|
| Validation | 2025 Italian GP Q (Monza), Hungarian GP Q, Belgian GP SQ and Q | Not downloaded. Release requires every condition of assignment §5 |
| Sealed | 2025 Monaco GP Q, São Paulo GP Q | **Inaccessible throughout M06** (guard refuses unconditionally) |

## Stage 1 acquisitions (attempted after a conditional numerical R-adopt pass on 26 Nov 2026, while gate 0b had failed; F1 frozen order; rows written BEFORE download)

Authority as recorded at the time: G1 adoption had passed numerically on both development sessions (R-adopt) and the owner pre-authorised conditional acquisition (assignment §4; D8). **Correction (Codex cycle 1, finding 2; cycle 2, finding 14): this authority was not valid, because gate 0b had failed (R-canary for E-path), and the gate table requires 0b before any experiment. The attempt was a process error; it obtained no data.** Season chosen by F1 §4 ("most recent season with a Q session in the listed configuration before 26 Nov 2026") from the FastF1 event schedule (metadata only). All four pass `assert_access(purpose="development")`.

| # | Circuit / configuration | Season / event | Session | Tier | Research purpose | Selection criterion | Expected contribution | Availability / quality assumptions | Est. storage / processing | Why existing data is insufficient | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A1 | Marina Bay, 2023 layout | 2026 Singapore GP (sprint weekend) | Q (2026-10-10) | Development | RQ2 (candidate vs frozen D), RQ3/H9 bands, RQ4/H8 heterogeneity, G2 | F1 k-centre #1 | Very slow street circuit, many slow corners; tests whether D's duration distortion and C's advantage persist at low line speeds | FastF1 position + car data expected (2018+); night race, dry expected but unverified; quality gates F1 §5; wet rule applies | ~45 MB; ~20–25 min scoring | Neither development circuit is a slow, corner-dense street circuit | **Attempted 26 Nov 2026 20:50 CST: FAILED, no data obtained** (see below) |
| A2 | Sakhir Outer | 2020 Sakhir GP | Q (2020-12-05) | Development | As A1 | F1 k-centre #2 | Very short (~3.5 km), fast lap: different anchor spacing and line speeds; 2020 feed/season contrast | 2020 data expected in FastF1; ~20 cars; gates F1 §5 | ~35 MB; ~15 min | No short-lap or 2020-era session | **Attempted 26 Nov 2026 20:50 CST: FAILED, no data obtained** (see below) |
| A3 | Jeddah | 2025 Saudi Arabian GP | Q (2025-04-19) | Development | As A1 | F1 k-centre #3 | Fast street circuit with many high-speed corners | Dry expected; gates F1 §5 | ~45 MB; ~20–25 min | No fast street circuit | **Attempted 26 Nov 2026 20:50 CST: FAILED, no data obtained** (see below) |
| A4 | Montreal | 2026 Canadian GP (sprint weekend) | Q (2026-05-23) | Development | As A1 | F1 k-centre #4 | Stop-go semi-street layout, heavy braking, chicanes | Weather historically variable: the wet rule (≥ 20 % intermediate/wet laps) → previous season (2025) is pre-registered | ~45 MB; ~20 min | No stop-go chicane layout | **Attempted 26 Nov 2026 20:50 CST: FAILED, no data obtained** (see below) |

Total ≈ 0.17 GB (disk free 326 GB). No reserved circuit; no reserved session; development leakage: none (circuit-grouped, LOCO).

### Outcome of the Stage 1 attempt (26 Nov 2026, 20:50–20:51 CST)

- FastF1 3.9.2 tried to sign in to a Formula 1 account ("No F1 account credentials entered") and every live-timing feed (session info, timing, car, position) failed. A direct request to `https://livetiming.formula1.com/static/2025/Index.json` returned **HTTP 401 Unauthorized**.
- Nothing was downloaded: four **empty** cache directories were created (2020 Sakhir, 2025 Saudi Arabian, 2026 Canadian, 2026 Singapore Q); no file.
- **Blocker:** new sessions require the owner's F1 account authentication. The coding assistant must not request, read or handle credentials (the project instructions §11), and switching to another source (e.g. OpenF1) would change the frozen single-source rule (the project instructions §4; F1 §1) and needs owner approval. **Stage 1/3 acquisition is therefore blocked**; G2 (≥ 6 circuits) cannot be evaluated.
- **To resume, two independent conditions must both be met:** (1) gate 0b resolved by an owner decision on the R-canary disagreement (report §17), then G1 re-evaluated; (2) the owner authenticates FastF1 on this machine (FastF1's own login flow; the coding assistant must not handle credentials). The rows above remain the pre-registered selection; no replacement circuit is substituted.

### Stage 1 acquisition, second attempt (recorded 27 Nov 2026 BEFORE download)

**Authority:**
- Gate 0b passes under amendment A1. The harness was verified for E's anchor path; the frozen E canary failure is a method property (`progress.md`, P1).
- G1 adoption (frozen R-adopt) passes on both development sessions, and also passes under line-only anchors (P3). It is **not robust** to the pre-registered offset range at Baku (P2): reported, and pre-registered as non-blocking.
- Owner approval: assignment §4 / D8, and the owner's instruction of 27 Nov 2026 to resume the frozen selection and conditional acquisition rules.
- FastF1 authentication was renewed by the owner. Status was verified without displaying credentials.

**Sessions and rules:**
- Sessions: A1–A4 above, unchanged (frozen F1 order and season rule). No other session is touched.
- Replacement: per F1 §4, a session that fails a quality gate or is wet (≥ 20 % INTERMEDIATE/WET timed laps) is replaced by the previous season of the same configuration. A replacement row is written here before its download.
- Every session first passes `assert_access(purpose="development")`.

**Expected contribution:** G2 needs ≥ 6 circuits, and these four bring the pool to six. Each new session also gets the P2 offset grid and the P3 line-only test, to see whether Baku's offset sensitivity is typical. Existing data cannot answer this, because two circuits cannot estimate between-circuit variation.

**Cost:** about 0.17 GB, plus about 20–30 min of scoring per session.

| # | Outcome |
|---|---|
| A1 | **Acquired 27 Nov 2026** (guard role development; 363 laps, 258 timed, 22 drivers / 11 teams; dry: 0 % INTERMEDIATE/WET; S1/S2 times on 100 % of timed laps; car + position data present; cache 42 MB) |
| A2 | **Acquired 27 Nov 2026** (334 laps, 234 timed, 20 / 10; dry; 100 %; data present; cache 95 MB) |
| A3 | **Acquired 27 Nov 2026** (289 laps, 185 timed, 20 / 10; dry; 100 %; data present; cache 43 MB) |
| A4 | **Acquired 27 Nov 2026** (456 laps, 365 timed, 22 / 11; dry, so the pre-registered wet replacement does not apply; 100 %; data present; cache 40 MB) |

The F1 §5 quality gates (cohort ≥ 40 laps, ≥ 8 teams, cadence ≤ 0.35 s) are evaluated in each session run and recorded in its manifest.

## Stage 2 acquisitions (recorded 27 Nov 2026 BEFORE download)

**Authority:**
- G2 passed on six circuits (frozen R-G2; `progress.md`).
- F1 §6 schedules circuits 5–10 after G2, with G2 re-evaluated on the enlarged pool before the F2 freeze.
- Owner pre-authorisation of conditional acquisition (assignment §4; 27 Nov instruction).

**Selection:**
- The F1 frozen order (k-centre on public descriptors, frozen 26 Nov 2026 before any download or result).
- Seasons by the F1 §4 rule (most recent Q in the listed configuration before 26 Nov 2026), from the FastF1 event schedule (metadata only).
- Replacement per F1 §4: wet (≥ 20 % INTERMEDIATE/WET timed laps) or a failed quality gate → the previous season of the same configuration. The replacement row is written here before its download.

**Why existing data are insufficient:** G2 on six circuits rests on one circuit (leave Montréal out → mean improvement 3.4 ms). Proposal §4.4 sets a 10–12 circuit development budget, and the six-circuit pool lacks these layouts (see each row).

**Common to every row:**
- Tier: development.
- Research purpose: G2 re-evaluation; RQ2–RQ4; H8; band transfer (H9); P2/P3 per circuit.
- Data assumptions: position and car data expected (FastF1, 2018+); quality gates F1 §5.
- Estimated cost: about 45 MB and 20–40 min of scoring per session (≈ 0.3 GB in total).

| # | Circuit | Season / event | Session | Selection | Expected contribution | Status |
|---|---|---|---|---|---|---|
| B1 | Sochi | 2021 Russian GP | Q | F1 #5 | Slow 90° corners, long straights | **Downloaded 27 Nov 2026; WET (92 % of 300 timed laps INTERMEDIATE/WET) → excluded by the F1 §4 wet rule, not analysed**; replaced by B1r |
| B2 | Paul Ricard | 2022 French GP | Q | F1 #6 | Fast, flat, wide run-off; long Mistral straight | **Acquired** (262 laps, 140 timed, 20 / 10; dry; S1/S2 times 99.3 %) |
| B3 | Mexico City | 2026 Mexico City GP | Q | F1 #7 | High altitude (low downforce/drag), slow stadium section | **Acquired** (366 / 239, 22 / 11; dry; 100 %) |
| B4 | Las Vegas | 2026 Las Vegas GP | Q (21 Nov 2026 UTC) | F1 #8 | Very long straights, slow street corners, night/cold | **Acquired** (395 / 317, 22 / 11; dry; 100 %) |
| B5 | Portimão | 2021 Portuguese GP | Q | F1 #9 | Elevation and blind crests | **Acquired** (364 / 268, 20 / 10; dry; 100 %) |
| B6 | Albert Park | 2026 Australian GP | Q | F1 #10 | Fast street/park layout (2022+ configuration) | **Acquired** (353 / 248, 20 drivers / 11 teams; dry; 100 %) |

| B1r | Sochi | 2020 Russian GP | Q | F1 §4 replacement for B1 (wet), recorded 27 Nov 2026 BEFORE download | As B1 | **Acquired** (273 laps, 157 timed, 20 / 10; dry; 100 %) |

No reserved circuit, and no use of the reserved sessions. Each session passes `assert_access(purpose="development")` before any request.

## Final completion (27 Nov 2026)

No further session was downloaded. The LC test, the Codex R0 review and the figure gallery used only the 12 development sessions above. **Validation panel: never downloaded** (R0 not resolved). Sealed test: never touched.
