# APEX M02a.1: OpenF1 vs FastF1 Data Audit

> **Archived research record (preserved November 2026, M02b closeout).** This is the report as delivered, unedited apart from this note.
> - **Figure:** preserved at [`figures/m02a1_openf1_diagnostics.png`](figures/m02a1_openf1_diagnostics.png).
> - **Not preserved:** the raw OpenF1 API responses (third-party data, not redistributed) and the local audit scripts (local workspace paths).
> - **Superseded by M02b:** the leakage-free held-out numbers here used M02a-era prototype code.

**Session:** 2025 Japanese GP Qualifying, Suzuka
**Laps:** VER lap 16 (1:26.983), NOR lap 14 (1:26.995), plus 94 green, accurate quick laps from 20 drivers for the population tests
**Tools:** FastF1 3.9.2 (local cache, offline mode); OpenF1 public API (no authentication), fetched 2026-11-11
**Status:** Read-only audit. No project source code or research documents were changed.
**Files:**
- scripts and raw API responses: `outputs/generated/m02a1_openf1/`
- figure: `outputs/generated/m02a1_openf1_diagnostics.png`

---

## Verdict

1. **OpenF1's car and position telemetry is the same data FastF1 provides.** For both laps every car sample and every position sample has a one-to-one partner in FastF1 within 1 ms. All channels have identical values (Speed, Throttle, Brake, nGear, RPM, DRS, X, Y, Z), the sample counts match, and the gaps fall in the same places.
2. **The official lap timing is also identical:** lap times, all sector times and all speed traps, across every lap present in both.
3. **The only substantive difference is the lap-boundary timestamp.** OpenF1's `date_start` sits 0 to +200 ms after FastF1's `LapStartDate` (mean +75 ms) and is never earlier. It is **less** consistent with the telemetry: per-line SD 62–65 ms against 43–44 ms for FastF1. It is also inconsistent with OpenF1's own lap durations (SD 95 ms).
4. **Held-out test:** Method E anchored with OpenF1 timestamps predicts the withheld S2 crossing **worse**: SD 58.6 ms against 34.2 ms. The difference is +24.4 ms, 95% bootstrap CI [+16.7, +31.5] ms.
5. **No improvement from OpenF1 was demonstrated.** Recommendation: **FastF1 only.** Method E can proceed unchanged with respect to data source, though the open issues from M02a still apply.

---

## 1. Endpoints, session identifiers and lap identification

**Endpoints** (base `https://api.openf1.org/v1`):

| Purpose | Query | Records |
|---|---|---|
| Session discovery | `/sessions?year=2025&country_name=Japan` | 5 |
| Laps (all drivers) | `/laps?session_key=10002` | 292 |
| Drivers | `/drivers?session_key=10002` | 20 |
| Session results | `/session_result?session_key=10002` | 20 |
| VER car data | `/car_data?session_key=10002&driver_number=1&date>=2025-04-05T07:07:00&date<=2025-04-05T07:08:38` | 364 |
| VER location | `/location?...driver_number=1&date>=…07:07:00&date<=…07:08:38` | 370 |
| NOR car data | `/car_data?...driver_number=4&date>=…07:06:16&date<=…07:07:54` | 367 |
| NOR location | `/location?...driver_number=4&date>=…07:06:16&date<=…07:07:54` | 369 |

- **Requests:** 8 requests in total, throttled to 1.5 s apart, with no rate-limit responses. Raw JSON and the URL of every request are stored under `m02a1_openf1/raw/`.
- **Identifiers:** session_key 10002 (Qualifying, 2025-04-05 06:00–07:00 UTC, Suzuka) and meeting_key 1256.

**Lap identification.** Every field below was checked before any sample was compared:

| | VER | NOR |
|---|---|---|
| driver_number / lap_number | 1 / 16 | 4 / 14 |
| lap_duration (OpenF1) vs LapTime (FastF1) | 86.983 / 86.983 | 86.995 / 86.995 |
| Sectors (OpenF1 = FastF1) | 30.387 / 39.355 / 17.241 | 30.358 / 39.301 / 17.336 |
| I1 / I2 / ST speed (OpenF1 = FastF1) | 288 / 298 / 295 | 287 / 300 / 295 |
| FastF1 LapStartDate (UTC) | 07:07:05.373 | 07:06:21.248 |
| OpenF1 date_start (UTC) | 07:07:05.543 (+170 ms) | 07:06:21.305 (+57 ms) |

The telemetry windows run from about 5 s before lap start to about 5 s after lap end, in UTC.

---

## 2. Quantitative comparison

### 2.1 Sample-level comparison

Matching was done on timestamps (nearest neighbour, both directions), never on array index.

| | VER car | VER pos | NOR car | NOR pos |
|---|---|---|---|---|
| Samples in window, FastF1 / OpenF1 | 364 / 364 | 370 / 370 | 367 / 367 | 369 / 369 |
| Matched within 0.5 ms | 180 | 194 | 182 | 185 |
| Matched within 1 ms | **364 (100%)** | **370 (100%)** | **367 (100%)** | **369 (100%)** |
| Unmatched (either direction, 1 ms) | 0 | 0 | 0 | 0 |
| Timestamp offset OpenF1 − FastF1 | −1.000 … 0.000 ms | −1.000 … 0.000 ms | −1.000 … 0.000 ms | −1.000 … 0.000 ms |
| Δt min / median / p95 / max (s), FastF1 | 0.159 / 0.240 / 0.401 / 1.040 | 0.060 / 0.259 / 0.421 / 1.001 | 0.159 / 0.240 / 0.400 / 1.040 | 0.020 / 0.260 / 0.421 / 0.820 |
| Same, OpenF1 | 0.160 / 0.240 / 0.401 / 1.040 | 0.060 / 0.260 / 0.421 / 1.001 | 0.159 / 0.240 / 0.400 / 1.040 | 0.020 / 0.260 / 0.421 / 0.820 |
| Gaps > 0.5 s (FastF1 / OpenF1) | 6 / 6 | 4 / 4 | 5 / 5 | 4 / 4 |
| Values identical, every channel | **100%** | **100%** | **100%** | **100%** |
| Nulls / zero-filled rows in OpenF1 | 0 / – | 0 / 0 | 0 / – | 0 / 0 |
| In-lap samples (FastF1 = OpenF1) | 323 | 329 | 323 | 330 |
| First sample after lap start, FastF1 / OpenF1 | 0.106 / 0.105 s | 0.102 / 0.101 s | **0.430 / 0.430 s** | 0.048 / 0.047 s |

**Channel ranges** (identical in both providers):

| Channel | VER | NOR |
|---|---|---|
| Speed (km/h) | 77–325 | 74–320 |
| Throttle (%) | 0–100 | 0–100 |
| Brake | FastF1 bool ×100 = OpenF1 0/100 | same |
| nGear | 3–8 | 2–8 |
| RPM | 5,500–12,165 | 6,410–12,414 |
| DRS | 8–14 | 8–14 |
| X (raw units) | −13,757…5,957 | −13,789…5,961 |
| Y (raw units) | −7,009…3,136 | −7,008…3,137 |
| Z (raw units) | 542…945 | 543…945 |

**Coordinates and timestamps:**
- X/Y/Z are the same integers. FastF1 documents them as 1/10 m (`fastf1/_api.py:1134`). OpenF1 documents no unit and says the origin "appears to be arbitrary" and the data "lacks details about lateral placement". No rescaling is applied by either provider.
- Neither provider has sub-millisecond timestamp precision. FastF1 explicitly rounds `Date` to ms (`core.py:2760`). OpenF1's −1…0 ms offset is consistent with truncation instead of rounding; that is an inference.

### 2.2 Lap-table comparison (all 292 laps; joined on driver_number + lap_number; 0 unmatched rows)

| Field | Both present | Identical | Present only in OpenF1 | Present only in FastF1 |
|---|---|---|---|---|
| Lap duration | 185 | 185 | **73** | 0 |
| Sector 1 / 2 / 3 time | 201 / 286 / 278 | all | 0 | 0 |
| I1 / I2 / ST speed | 291 / 286 / 285 | all | – | – |
| Lap start timestamp | 292 | 3 exactly equal | – | – |

**The 73 extra OpenF1 lap durations** are all pit-out laps (`is_pit_out_lap = true`, and FastF1 PitOutTime set), lasting 155–1,647 s. None is within 107% of pole. They are irrelevant to M02.

---

## 3. Provenance assessment

| Statement | Status | Evidence |
|---|---|---|
| OpenF1 car_data and location carry the same observations as FastF1 | **Confirmed (empirically)** | 100% one-to-one timestamp match ≤ 1 ms and 100% identical values on 1,470 samples; identical gap structure |
| Both derive from the F1 live-timing streams (CarData.z and Position.z) | **Strong inference** | FastF1 reads these streams directly (`_api.py:992, 1156`). Bit-identical integer samples from an independent measurement system are implausible. OpenF1's documentation does not name its source. |
| The two APIs are independent measurements | **Rejected** | As above. Agreement between them carries no validation value. |
| Official lap, sector and speed-trap values come from the same timing source | **Confirmed (empirically)** | Identical on every lap present in both |
| OpenF1 `date_start` comes from raw timing-message timestamps, including transmission latency | **Inference** | It is always ≥ FastF1 (min −1 ms, max +200 ms). OpenF1 calls it "approximate". It is inconsistent with its own lap durations (start(n+1) − start(n) − duration(n): median −29 ms, SD 95 ms, range −201…+219 ms over 100 consecutive clean lap pairs). |
| FastF1 lap boundaries are post-processed to the lowest-latency estimate | **Confirmed (code)** | `_api.py:647-671`: "take earliest one -> most exact because can't trigger too early". Gap-to-leader alignment is in `_api.py:254-350`. Lap boundaries are made consistent with lap times by construction (max residual 0.000 ms). |
| OpenF1 sector timestamps are independent of its lap start | **Rejected** | OpenF1 provides one timestamp per lap; sector events can only be formed as date_start + durations. FastF1 provides separate (post-processed) Sector1/2/3SessionTime. |

---

## 4. Timestamp and position diagnostics

**4.1 Lap-boundary timestamps against the identical telemetry** (94 clean laps). Each provider's crossing time is evaluated against the telemetry station along the M02a fused reference. Each provider gets its own median line station, so a constant offset between providers is not penalised.

| Timing line | FastF1 SD | OpenF1 SD | FastF1 p90 \|e\| | OpenF1 p90 \|e\| |
|---|---|---|---|---|
| Finish line (start and end, n = 188) | 43.1 ms | 63.3 ms | 117.5 ms | 112.6 ms |
| S1 (n = 94) | 43.0 ms | 64.8 ms | 72.8 ms | 106.9 ms |
| S2 (n = 94) | 44.1 ms | 62.3 ms | 70.5 ms | 104.3 ms |

- OpenF1 − FastF1 at the same event: mean +75.0 ms, SD 58.0 ms, min −1 ms, max +200 ms. The value is the same at FL, S1 and S2 because OpenF1 has only one timestamp per lap.
- The figure's middle panel pools all lines, which gives SD 53 vs 64 ms; the per-line values above are the cleaner comparison.

**4.2 Position data.** Coordinates are identical, so every M02a position finding carries over unchanged:
- lateral collapse onto a common path (median 0.08 m);
- along-track jitter of about 2.3 m RMS;
- Z failing to separate the Suzuka crossover;
- gaps of up to 1.04 s.

OpenF1 offers no alternative positional processing. Its own documentation states that location "lacks details about lateral placement".

**4.3 Mini-sectors.**
- OpenF1 gives 26 segments per lap (S1 9, S2 11, S3 6, with some S3 arrays shorter) as **status codes only**:

  | Code | Count |
  |---|---|
  | 2048 | 3,934 |
  | 2049 | 2,759 |
  | 2064 (pit lane) | 438 |
  | 2051 | 326 |
  | null | 25 |
  | 0 | 2 |

- There are no segment times or timestamps, and OpenF1 warns the codes "may not always align perfectly with the colors shown on TV".
- They give **no elapsed-time constraint** and can't serve as Method E anchors. At most they could be used qualitatively, which is not proposed.

---

## 5. Test of improvement

**Design:**
- Method E is fitted per lap with anchors at lap start, S1 and finish.
- **S2 is withheld** and its crossing time predicted.
- Timing-line stations are estimated **leave-one-lap-out**, which fixes the leakage flagged in M02a.
- Telemetry is identical for both runs; only the anchor timestamps change.
- The S2 timestamps are used only as held-out targets, never as calibration for the lap being tested.

| Anchors | Mean error | SD | Median \|e\| | p90 \|e\| | Max \|e\| |
|---|---|---|---|---|---|
| FastF1 (target: FastF1 S2) | −1.5 ms | **34.2 ms** | 24.1 ms | 54.5 ms | 79.6 ms |
| OpenF1 (target: OpenF1 S2) | −1.1 ms | **58.6 ms** | 46.5 ms | 91.0 ms | 152.3 ms |

- **Difference in SD (OpenF1 − FastF1):** +24.4 ms, 95% paired bootstrap CI [+16.7, +31.5] ms. OpenF1 is better on 31 of 94 laps.
- **Side result:** with leave-one-lap-out stations, the FastF1 result (34.2 ms) is essentially the same as the M02a figure (34.1 ms). The leakage concern raised in M02a has a negligible effect.

**Conclusion: no improvement. OpenF1 timing anchors make Method E measurably worse.**

---

## 6. Limitations and unresolved questions

- **Coverage of the sample comparison:** done for the two target laps only (1,470 samples). The lap-table comparison covers the whole session, and the boundary and held-out tests cover 94 laps. The other drivers' OpenF1 telemetry was not downloaded, to keep request volume low. Given 100% identity on the samples tested, a wider pull is unlikely to change the conclusion, but that remains untested.
- **One session.** Other sessions or seasons could differ, for example in OpenF1 back-fill or reprocessing.
- **Unconfirmed provenance.** OpenF1's exact source and processing are not documented, so its provenance is inferred, not confirmed.
- **The telemetry-consistency test is not ground truth.** It measures agreement with the telemetry clock, which itself has ~33 ms jitter. The held-out test is the stronger evidence, and the two agree.
- **FastF1's boundary post-processing is a heuristic.** It is better than raw message timestamps here, but it is not ground truth. The ±43 ms residual still dominates the error budget.
- **Unresolved from M02a, not affected by this audit:**
  - physical cause of the lateral collapse;
  - the lap-length shortfall against the published 5,807 m;
  - Z at the crossover;
  - the ±48 ms two-lap registration uncertainty between timing lines.

---

## 7. Recommendation

**FastF1 only.**

- OpenF1 adds no original observations, no extra coverage, no finer timestamps and no different positional data.
- Its one distinct field, `date_start`, is worse for our purpose.
- Its mini-sectors have no timing content.

Using OpenF1 as a "second source" would give a false impression of independent confirmation. If the project ever needs a non-Python or no-cache route to the same data, OpenF1 could serve as a **documented mirror of the same feed**, with its lap boundaries explicitly excluded. No such need exists today.

## 8. Method E status

**Proceed unchanged with respect to the data source** (FastF1 telemetry and FastF1 post-processed lap/sector timestamps as anchors). This audit doesn't resolve the M02a open questions, and the reviewer decisions requested in M02a still stand:
- approval of the method;
- handling of the ±48 ms registration limit;
- network access for circuit corner data;
- a citable circuit length.
