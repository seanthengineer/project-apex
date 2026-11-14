# M04 Research Report: Two-Driver Corner Atlas

**Milestone:** M04 (Project APEX, November 2026).

**Status:**
- Completed development milestone, published on GitHub (November 2026).
- Development data only: 2026 Azerbaijan GP qualifying (Baku), the M03 development session.
- **No independent validation has been performed.**
- **No cause and no driver ranking is claimed.**

**Authors:** implementation and analysis by an AI coding assistant. Research direction, reviews and decisions by the project owner and ChatGPT.

**Navigation:**
- [Gallery](README.md)
- [Results tables](results/)
- [M03 report](../m03/report.md)
- [M02b report](../m02b/report.md)
- [Decision log](../../decision-log.md)
- Code: [`src/apex/corners/`](../../../src/apex/corners/)
- Tests: [`tests/corners/`](../../../tests/corners/)

---

## Contents

1. [Research question](#1-research-question)
2. [Data provenance and selected laps](#2-data-provenance-and-selected-laps)
3. [Shared circuit representation](#3-shared-circuit-representation) (incl. [3.1 Reference length versus the published 6,003 m](#31-reference-length-versus-the-published-6003-m))
4. [Comparison coordinate and alignment methods](#4-comparison-coordinate-and-alignment-methods)
5. [Corner regions: definitions and boundary criteria](#5-corner-regions-definitions-and-boundary-criteria)
6. [Corner descriptors: mathematical definitions](#6-corner-descriptors-mathematical-definitions)
7. [Results: what the two laps show](#7-results-what-the-two-laps-show)
8. [Timing: official versus model-dependent differences](#8-timing-official-versus-model-dependent-differences)
9. [Sensitivity analyses](#9-sensitivity-analyses)
10. [Data-quality findings](#10-data-quality-findings)
11. [Limitations and negative findings](#11-limitations-and-negative-findings)
12. [Implementation, tests and reproducibility](#12-implementation-tests-and-reproducibility)
13. [Recommended next steps](#13-recommended-next-steps)

**Figures** (primary comparison, RUS vs LEC; all real FastF1 telemetry, development data):

| Figure | Title | Main use in this report |
|---|---|---|
| [M04-01](figures/m04_01_speed_maps.png) | Full-circuit speed comparison | §3, §7.1 |
| [M04-02](figures/m04_02_brake_throttle_accel_maps.png) | Braking, throttle and acceleration on the circuit | §6, §7.3 |
| [M04-03](figures/m04_03_full_lap_overlay.png) | Full-lap telemetry overlay | §4, §7.1, §10 |
| [M04-04](figures/m04_04_corner_deep_dive.png) | Corner deep dive (Z3, Z6, Z8, Z10) | §5, §7.2, §7.3 |
| [M04-05](figures/m04_05_corner_summary.png) | Corner behaviour summary | §7.2, §7.3, §9 |
| [M04-06](figures/m04_06_timing_limits.png) | Timing and measurement limits | §8 |
| [M04-07](figures/m04_07_corner_atlas.png) | Corner atlas, all ten zones | §5, §7 |

The [gallery](README.md) embeds all seven with captions. The same seven figures for the supplemental Lawson vs Bortoleto comparison are in the [supplemental gallery](supplemental/c-law-bor/README.md) (§7.5).

---

## 1. Research question

**Within D-009:** how did the two laps that decided the 2026 Baku pole behave through the same corners? That covers entry, braking, minimum speed, throttle recovery, exit and the following straight.

**How far can the observable differences be located and timed** with FastF1 telemetry and the M02 alignment methods?

M04 is a visual, descriptive milestone. It establishes three things:
- a reusable two-driver corner-analysis framework;
- a defensible common coordinate, with its sensitivity shown;
- the limit of what can be resolved.

It does not attempt the Corner Influence Model and makes no causal claims.

## 2. Data provenance and selected laps

**Source:** FastF1 3.9.2 (Formula 1 live-timing archive).
- **Session:** 2026 Azerbaijan Grand Prix qualifying, session key 11373.
- **Channels:** laps, car data (Speed, RPM, nGear, Throttle, Brake, DRS) and position data (X, Y, Z), plus track status and race-control messages.
- **Download:** car and position telemetry for **this session only**, authorised for M04. It is cached in `data/cache/` (git-ignored).
- **Circuit markers:** FastF1 `CircuitInfo`, fetched from the MultiViewer circuit API (20 corners, 21 marshal sectors, map rotation 357°).
- **Not downloaded:** any other session.

**Laps** come from M03's tracked results ([`selected_laps.csv`](../m03/results/selected_laps.csv)), battle A. They are never hard-coded:

| Role | Driver | Team | FastF1 lap | Official | S1 / S2 / S3 (ms) | Tyre | Speed traps I1 / I2 / FL / ST (km/h) |
|---|---|---|---|---|---|---|---|
| A | RUS | Mercedes | 25 | 1:42.526 | 36009 / 41659 / 24858 | Soft, 7 laps | 217 / 211 / 314 / 328 |
| B | LEC | Ferrari | 22 | 1:43.363 | 36079 / 42073 / 25211 | Soft, 5 laps | 214 / 213 / 310 / 325 |

**Identity check.** Each lap's FastF1 `LapTime` must equal the M03 official time **to the millisecond** (`find_lap(..., expected_lap_ms=...)`), and the three sectors must sum to the lap time. Both checks pass.

**Clock cross-check.** With telemetry loaded, FastF1 now provides `t0_date` = 11:47:14.091 UTC. M03 had estimated the session-clock origin from race-control pairs as 11:47:14.004. The two agree within 87 ms, inside M03's stated ±1 s.

**Sampling inside the timed lap:**

| Lap | Car samples | Median Δt | p95 Δt | Max gap | Position samples | Stale samples |
|---|---|---|---|---|---|---|
| RUS 25 | 388 | 0.240 s | 0.40 s | 1.12 s | 389 | 3 |
| LEC 22 | 392 | 0.240 s | 0.40 s | 0.92 s | 398 | 0 |

DRS reads 0 throughout (2026 cars have no DRS) and is not used.

**Track status and yellow flags.** Both laps carry track status "12" (green, then yellow during the lap). Race control shows YELLOW in marshal sectors 5 and 4 at 13:03:35–36 UTC, cleared at 13:03:47. `apex.corners.flags` converts these messages to session time and compares them with each car's passage through the (widened) marshal-sector span:

| Lap | Sector | In span (session s) | Flag (session s, ±1 s) | Result |
|---|---|---|---|---|
| RUS 25 | MS5 / MS4 | 4519.8–4531.1 / 4512.7–4525.2 | 4580.9–4592.9 | not exposed (≥ 48.8 s clear) |
| LEC 22 | MS5 / MS4 | 4562.7–4573.9 / 4555.6–4568.1 | 4580.9–4592.9 | not exposed (6.0 s clear) |

Because of this status, both laps fail the M02b alignment-*eligibility* rule ("green throughout"). That rule selects calibration laps; the compared laps are registered regardless, and this is recorded in [`calibration_summary.csv`](results/calibration_summary.csv).

## 3. Shared circuit representation

**Calibration laps:**
- alignment-eligible laps under M02b's rules: IsAccurate, not deleted, green throughout, no pit in or out, all timing events present, a position sample near each event, no zero-fill;
- from **teams other than Mercedes and Ferrari**, so neither compared lap shapes the geometry;
- result: 169 of 373 laps are eligible, and 130 laps from 18 drivers form the geometry set.

**Reference line.** Built with `apex.alignment.session.build_session_reference`:
- periodic penalised splines x(σ), y(σ) fitted to pooled projected positions;
- rotated so the finish line is σ = 0;
- length **L = 5,960.5 m**.

**Timing lines.** σ_S1 = 2,005.5 m and σ_S2 = 4,016.8 m: the median telemetry station at the official event times.

**Units and transformations.** FastF1 X/Y (1/10 m) are divided by 10. Station σ is metres of arc length along the reference. For display only, the maps are rotated by the provider's 357° map rotation.

**This is a track reference, not a racing line.** M02a found FastF1 positions snapped to a common model path, so the lateral position of a car is not observed.

### 3.1 Reference length versus the published 6,003 m

The reference line is 5,960.5 m long. Formula 1 lists the Baku City Circuit at 6.003 km, and FIA event notes state circuit lengths as **centreline** lengths. The gap is 42.5 m (0.71%).

The investigation is in [`scripts/m04_reference_length_check.py`](../../../scripts/m04_reference_length_check.py), with results in [`reference_length_check.csv`](results/reference_length_check.csv). It compares the reference with per-lap distances that do not depend on it, then refits the reference under different settings. All laps are the 130 geometry-calibration laps, offline, from the cache.

| Estimate (medians over 130 laps) | Length (m) | Depends on |
|---|---|---|
| Speed-integrated distance, official lap start → finish | 5,956.3 (IQR 5,948.9–5,962.0) | car Speed channel only, no coordinates |
| Raw position polyline, X/Y | 5,958.6 | position feed only |
| Raw position polyline, X/Y/Z | 5,960.4 | position feed only |
| Projected station progress over the lap | 5,961.1 | position feed + reference |
| Reference refitted, λ = 5–3,200 m³, grid 1–5 m | 5,959.7–5,961.1 | fit settings |
| Reference from alternate halves of the drivers | 5,960.4 / 5,960.5 | calibration subset |
| **Published (centreline)** | **6,003** | formula1.com |

**What the investigation rules out, within this data:**
- **Not reference construction or smoothing.** Refitting across a 640× range of the smoothing λ and three grid steps changes the length by at most 1.4 m. Independent driver subsets agree within 0.2 m.
- **Not projection.** Raw position samples lie a median 2.5 cm from the reference, so projecting them cannot shorten the path.
- **No scale inconsistency between the feeds.** The position-derived distance and the wheel-speed-derived distance come from different sensors. They agree to 0.05% (median ratio 1.0005), and both are about 45 m short of the published value. The ÷10 unit conversion is therefore consistent with the car's own speed integration.
- **Limit of this evidence.** Agreement between the two feeds supports the reconstruction, but it does not independently establish the true driven-path length or prove either sensor's calibration. A bias shared by both feeds would not be detected.

**What explains part of it:**
- **Elevation: 2.0 m.** The reference is two-dimensional. The median Z profile spans 26.8 m, and adding it lengthens the path by 2.0 m.

**Proposed explanation for the rest (a hypothesis, not established):**
- **The remaining 40.5 m (0.67%) is consistent with a definitional difference.** The published figure is measured along the track centreline. Cars, and the provider's model path that the position feed follows, take a line that cuts inside the centreline through corners.
- That would be 1.6 m per radian of the reference's 25.0 rad of total absolute turning.
- **Cross-check, Suzuka 2025 development data.** The same comparison gives a reference of 5,776.0 m and a speed-integrated distance of 5,778.8 m, both 31 m short of the published 5,807 m. That is 1.0 m per radian over 30.4 rad, elevation not removed. Same sign and order of magnitude, but not the same constant.
- This is **consistent with, not proof of,** a racing-line explanation. A calibration bias shared by the wheel-speed and positioning systems cannot be excluded without surveyed geometry. M02a's open item on the Suzuka shortfall therefore remains open; it now has a consistent second instance.

**Effect on M04: not material.**
- Every M04 quantity lives in this one reference frame: both laps, the corner markers, the zones and the timing lines. Every comparison is between two laps on the same reference.
- A uniform 0.7% scale factor would change a station *difference* by 0.7%, at most 0.3 m for the 6–41 m event differences reported in §7.3. That is far below the sampling brackets.
- Time differences are taken at matched stations, so they do not depend on how the reference's metres are scaled.
- **Absolute stations are "reference metres".** Measured from the finish line along the centreline, the same physical point could lie up to about 42 m further on by the end of the lap. The extra length would be concentrated in corners, not spread uniformly. M04 never converts stations to official distances, and the figures label the axis as station along the shared reference.
- **The reference was not stretched to 6,003 m.** There is no evidence that the difference is a uniform scale. Stretching would make stations disagree with both measured distances.

**Conclusion: no analysis error was found, and no escalation is needed.** The reference reproduces the distance along the provider's common path and agrees with the cars' own speed-integrated distance. The centreline explanation for the remaining gap is preserved as a **hypothesis**. Whatever the cause, every M04 comparison is made within the one reference frame, so the conclusions do not depend on it.

**Corner markers.** The provider's corner and marshal-sector points are projected onto the reference ([`corner_markers.csv`](results/corner_markers.csv)).

The corner markers lie on the reference line: median offset 0.1 m, maximum 1.7 m. That suggests they were sampled from the same model path as the position feed. They locate a corner *along* the track, but they are not surveyed apex or corner geometry.

The published table contains only the derived stations and offsets. The provider's marker coordinates are not redistributed, and neither is the reference-line geometry; both are regenerated locally.

**Reference speed profile.** v_ref(σ) is the median, on a 5 m grid, of the measured speed of the **53 pace-filtered calibration laps**. These are laps within 103% of the fastest eligible calibration lap, from 16 drivers. Each lap is registered with method D and interpolated onto the grid, with points inside sampling gaps over 60 m and stale samples excluded.

## 4. Comparison coordinate and alignment methods

Each lap's samples are mapped to σ by a **reconstructed** station history σ(t). The four methods come from M02b and are reused unchanged:

| Code | Method | Anchored at official lines? |
|---|---|---|
| B | speed-integrated distance rescaled so the finish lands on L | start and finish only |
| C | projected positions smoothed in time | no |
| **D (primary)** | C plus a piecewise-linear clock correction through start, S1, S2 and finish | yes |
| E-path | Method E with the curvature path term (λ_c = 10⁷, the M02b cross-validated choice) | yes (near-hard) |

**Car samples** are placed at σ(t_car + 0.09 s), using the M02a car-feed lag.

**Why D is primary.** D had the best real-data accuracy at withheld timing lines in M02b. At Baku that advantage does not reproduce (§8.3), so the choice is a convention rather than a validated optimum.

**The other three methods are always computed alongside D**, and every station-dependent result reports the spread across methods.

**Station error and time error.** For a lap passing station σ at speed v, a station error δσ changes the passing time by

  **δt = δσ / v**

At 300 km/h (83 m/s), 1 m is worth 12 ms; at 90 km/h (25 m/s), it is worth 40 ms. Corner-scale timing is limited by this relation, not by any single method (Figure M04-06 F).

## 5. Corner regions: definitions and boundary criteria

The regions are operational and data-defined, not official corner limits. Code: `apex.corners.regions`.

1. **Speed events.** Local minima of v_ref with topographic prominence ≥ 15 km/h. Prominence is the smaller of the highest points between the minimum and the nearest lower point on each side, minus the minimum.
2. **Zone boundaries.** The station of the maximum of v_ref between consecutive speed events. The finish line is a forced boundary, because one timed lap provides no telemetry into the next.
3. **Reference minimum-speed station.** The argmin of v_ref in the zone. This is the slowest point of the median calibration lap, **not a geometric apex**.
4. **Reference entry and exit.** The medians over calibration laps of the observed deceleration onset and the full-throttle station (§6). Together with the minimum they split each zone into phases common to both laps:
   - approach [start, entry);
   - entry [entry, minimum);
   - exit [minimum, exit);
   - straight [exit, end].
5. **Names.** Corner markers within [entry − 30 m, exit + 30 m] name the zone. If there is no full-throttle exit, markers up to the zone end name it. Other markers in the zone are listed as kinks.
6. **Labels in figures.** Figures label each zone **Z1–Z10** followed by the turns that name it, for example "Z5 · T5–T6". This keeps the ten operational analysis zones distinct from the circuit's twenty numbered turns, T1–T20 (provider markers). One zone can contain several turns. The tables keep the `zone_id` and `name` columns.

**Result: ten zones** ([`zones.csv`](results/zones.csv)). Every calibration lap brakes in every zone (brake fraction 1.0).

| Zone | Name | Kinks | Start–end (m) | Ref. min speed (km/h) | Prominence (km/h) |
|---|---|---|---|---|---|
| 1 | T1 | – | 0–530 | 113 | 126 |
| 2 | T2 | – | 530–1295 | 101 | 213 |
| 3 | T3 | – | 1295–1635 | 101 | 95 |
| 4 | T4 | – | 1635–1960 | 87 | 163 |
| 5 | T5–T6 | – | 1960–2395 | 89 | 149 |
| 6 | T7 | – | 2395–2655 | 72 | 247 |
| 7 | T8–T10 | – | 2655–2760 | 121 | 21 |
| 8 | T11–T12 | T13 | 2760–3330 | 94 | 92 |
| 9 | T15 | T14 | 3330–3945 | 90 | 182 |
| 10 | T16 | T17–T20 | 3945–5960 | 117 | 109 |

## 6. Corner descriptors: mathematical definitions

Code: `apex.corners.descriptors`.

**Brackets.** Car samples arrive about every 0.24 s (up to about 1 s apart). Every **transition** is therefore reported as a bracket of registered stations [σ_lo, σ_hi]: the last sample before the transition and the first after it. The midpoint is a convenience value. Thresholds are full throttle ≥ 98%, throttle pickup 20%, and sustain 0.5 s.

| Descriptor | Definition | Kind |
|---|---|---|
| Minimum speed | Lowest *sampled* speed in the zone (km/h, 1 km/h quantised); location bracket = halfway to the neighbouring samples | Observed |
| Parabolic minimum | Vertex of the parabola through the minimum and its two time-neighbours (if convex and inside them); the difference from the sampled minimum indicates sampling sensitivity | Derived |
| Final lift | Last sample with throttle ≥ 98% before the minimum, and the next sample | Observed bracket |
| Final brake on | Last brake off→on transition before the minimum (braking already active at the zone start has no observable onset) | Observed bracket |
| Deceleration onset | The earlier of final lift and final brake on (a tie in one sample interval counts as a lift) | Observed bracket |
| Brake off | First brake = False after the final brake on | Observed bracket |
| Full throttle | First sample at or after the minimum with throttle ≥ 98% held for 0.5 s (or to the zone end) | Observed bracket |
| Throttle pickup | Last sample below 20% between deceleration onset and full throttle, and the next sample | Observed bracket |
| Exit and end speed | Speed linearly interpolated in station at the zone's reference exit and at its end | Interpolated |
| Exit acceleration | (v(t_min + 1 s) − v_min) / 1 s, from samples interpolated in time (m/s²) | Derived |
| Peak deceleration | Most negative local-regression acceleration (OLS slope over ±0.5 s) between deceleration onset and the minimum | Derived |

**Brake** is a binary status: no descriptor measures pressure or force. **Throttle** is the pedal or request channel, not torque.

**Comparison rule.**
- **Station events:** the order of A's and B's events is reported as *observed* only when the two brackets are **disjoint under all four registration methods**.
- **Minimum speeds:** differences of at least 3 km/h are marked; that is one quantisation step per lap plus sampling sensitivity.
- **Interpolated speeds** are never marked as resolved.

## 7. Results: what the two laps show

These are observations about one lap pair. They do not establish technique, style or cause, and do not attribute differences to the driver or the car. Values come from [`descriptors_primary.csv`](results/descriptors_primary.csv) and [`event_comparison.csv`](results/event_comparison.csv).

### 7.1 Speed differences sustained over hundreds of metres (observed, interpolated between samples)

| Section (station m) | RUS mean | LEC mean | Δv RUS − LEC |
|---|---|---|---|
| Lap start → T1 braking (0–170) | 299 | 312 | −13 (−11 to −15) |
| T14 → T15 approach (3350–3600) | 277 | 266 | +11 (+10 to +12) |
| Final straight (4300–5960) | 313 | 309 | +4 (−2 to +6) |

The official speed traps agree in direction: ST 328 vs 325, FL 314 vs 310.

**The lap-start difference is set before the timed lap begins.** On the approach to T1, RUS is in 7th gear at about 299 km/h while LEC is in 8th. Possible contributors include the preparation lap and 2026 energy deployment, but **none is observable here**.

**Speed differences on straights in the 2026 regulations may reflect power-unit deployment strategy.** That cannot be measured from this data.

### 7.2 Minimum speeds (observed; parabolic estimates within 0.7 km/h)

| | T1 | T2 | T3 | T4 | T5–T6 | T7 | T8–T10 | T11–T12 | T15 | T16 |
|---|---|---|---|---|---|---|---|---|---|---|
| RUS | 119 | 104 | 105 | 92 | 87 | 71 | 128 | 98 | 88 | 125 |
| LEC | 116 | 101 | 105 | 87 | 93 | 72 | 125 | 97 | 88 | 116 |
| Δ | +3 | +3 | 0 | +5 | −6 | −1 | +3 | +1 | 0 | **+9** |

The largest difference is at T16, the corner onto the 1.8 km run to the line: 125 vs 116 km/h. RUS also holds higher speed for the first few hundred metres after it (Figure M04-04).

### 7.3 Braking and throttle events (observed brackets)

**Most are not resolvable.** Of 70 event-by-zone comparisons, **7** have disjoint brackets under every method, and all seven keep the same direction under every method:
- **T2:** RUS's final lift is 16–20 m earlier;
- **T7:** RUS's brake release is 6–14 m later;
- **T11–T12 (five events):**
  - the laps use **different brake-application patterns** in this complex, so their "final brake on" stations differ by 34–41 m;
  - RUS's minimum is 7–16 m later;
  - RUS's throttle pickup is 11–17 m later;
  - RUS reaches full throttle 20–25 m later.

Everywhere else the brackets (typically 10–30 m wide) overlap, and **no braking-point or throttle-point difference is claimed**.

### 7.4 What this does not show

- A higher minimum speed or an earlier lift is not shown to gain time.
- Throttle percentage is not wheel torque.
- Brake status is not braking force.
- Neither lap's line through a corner is observed.

### 7.5 Supplemental comparison: battle C, with yellow-flag context

**Purpose.** A generality check, not an expansion of the study. M03's Q2-cut battle runs through the same pipeline with no code changes. It is published separately, with its own gallery, at [`supplemental/c-law-bor/`](supplemental/c-law-bor/README.md).

| | Liam Lawson (A, Racing Bulls) | Gabriel Bortoleto (B, Audi) |
|---|---|---|
| Lap | Q1, FastF1 lap 9 | Q1, FastF1 lap 5 |
| Official time | 1:45.535 | 1:45.799 |

Official margin **264 ms**; exact sector split +209 / −315 / −158 ms.

**Yellow-flag context: these are not condition-equivalent laps.**
- LAW's lap overlapped the flag intervals in marshal sector 4 (yellow, 2.6 s overlap) and marshal sector 5 (double yellow, 9.0 s overlap). The widened sector envelope is 0.53–1.61 km on the station axis, covering T2 to T3. BOR's lap was not exposed (closest flag interval 72 s away).
- M03 records that the stewards noted a yellow-flag infringement for car 30 at 16:21:46 and then reviewed it with **"no further investigation"**. The lap stands. **The official Q1 result and the M03 sporting-validity assessment are unchanged.**
- Every supplemental figure carries a yellow-flag warning banner and hatches the flagged span.

**What the supplemental pair shows, and how far it can be read:**
- **6 of 70 event comparisons have disjoint brackets under all four methods** ([`event_comparison.csv`](supplemental/c-law-bor/results/event_comparison.csv)).
  - **Z3 · T3, inside the flagged span:** LAW's final lift is 52–61 m earlier and the deceleration onset 30–39 m earlier. The yellow flag is a plausible context for these, but it is **not verified as the cause**. They are not attributed to driver performance.
  - **Z5 · T5–T6 deceleration onset: method-dependent, direction unresolved.** The brackets separate under every method, but the station difference changes sign between methods (−21 to +113 m). The observations and separation measurements are preserved in the results table, and **no directional result is claimed**.
  - **Three others with a consistent direction:** a Z10 · T16 brake release (LAW 7–15 m earlier), a Z4 · T4 throttle pickup (LAW 17–28 m later) and a Z1 · T1 full-throttle station (LAW 13–21 m earlier).
- **No zone allocation is indicative** (0 of 10).
  - The largest local estimate, **Z3 · T3, is model-dependent and unresolved:** +286 ms with D, +219 to +307 ms across methods, below the 2 × 114 ms threshold. It lies inside the yellow-flag-exposed section.
  - It is **not** an established corner-level time gain or loss. Only the official sector split, in which LAW loses 209 ms in sector 1, is exact.
- **The largest speed difference is inside the flagged span:** BOR is up to 35 km/h faster on the braking approach to T3 (about 1.38 km), where LAW lifted earlier. Elsewhere the median |Δv| is 3 km/h.
- Minimum speeds differ by at most 4 km/h (Z5 · T5–T6, BOR higher).

## 8. Timing: official versus model-dependent differences

### 8.1 Exact

| Segment | RUS | LEC | ΔT (ms) | Cumulative |
|---|---|---|---|---|
| S1 | 36.009 | 36.079 | −70 | −70 |
| S2 | 41.659 | 42.073 | −414 | −484 |
| S3 | 24.858 | 25.211 | −353 | −837 |

### 8.2 Model-dependent: cumulative ΔT(σ) and zone allocations

**Definition.** ΔT(σ) = [t_A(σ) − t_A(0)] − [t_B(σ) − t_B(0)].

**Error at the official lines** ([`checkpoints.csv`](results/checkpoints.csv)):
- D and E-path reproduce the official cumulative gap at S1, S2 and the finish to within 0.3 ms. This holds **by construction**: those lines are their anchors.
- **B misallocates by −70 ms at S1 and +54 ms at S2.** This is the familiar speed-integrated "distance" axis.
- C is off by −17 to +27 ms.

**Zone allocations** ([`zone_delta_summary.csv`](results/zone_delta_summary.csv)), in ms; status uses 2σε = 114 ms:

| Zone | D | Range over B, C, D, E-path | Status |
|---|---|---|---|
| T1 | +82 | +64 to +86 | unresolved |
| T2 | −10 | −55 to −10 | unresolved |
| T3 | −13 | −13 to +71 | unresolved (signs differ) |
| T4 | −127 | −187 to −127 | unresolved |
| T5–T6 | −75 | −75 to −59 | unresolved |
| T7 | −19 | −33 to +9 | unresolved (signs differ) |
| T8–T10 | −31 | −133 to −25 | unresolved |
| T11–T12 | −67 | −74 to +133 | unresolved (signs differ) |
| T15 | −256 | −256 to −209 | unresolved (< 228 ms) |
| T16 + straight | −321 | −414 to −321 | **indicative** |

**Status rule.** A zone is *indicative* only if all four methods agree in sign and the smallest magnitude exceeds 2 × sd_zone. Here sd_zone = 2σε treats the four passing times as independent errors of σε.

**Not validated.** Errors may be correlated along a lap, which would make them smaller, or larger at slow corners. The partition is exact: for every method, the zone values sum to that method's whole-lap ΔT (a tested invariant).

**The one indicative zone adds little beyond the official data.** T16 and its straight lie mostly inside official sector 3 (from 4,017 m to the finish), whose −353 ms is exact.

### 8.3 How large is the error at Baku? (development check)

**Design.** [`scripts/m04_baku_timing_check.py`](../../../scripts/m04_baku_timing_check.py) repeats the M02b held-out design on Baku:
- 169 eligible laps, 22 drivers and 11 leave-one-team-out folds;
- S1 and S2 withheld in turn;
- methods B, C, D and E-path.

**Results** ([`baku_heldout_summary.txt`](results/baku_heldout_summary.txt)):

| Method | Baku SD [95% driver-cluster CI] | Baku mean | Suzuka SD (M02b) |
|---|---|---|---|
| B | 119.3 [105.2, 140.5] | −170 | 71.6 |
| C | 50.2 [43.6, 57.5] | −7 | 42.8 |
| D | 56.9 [49.7, 63.6] | +21 | 33.5 |
| E-path | 50.2 [37.5, 68.5] | +15 | 39.7 |

**Paired SD differences against D:**
- C − D: −6.6 ms [−14.1, +1.7];
- E-path − D: −6.7 ms [−21.2, +14.7];
- B − D: +62.4 ms [+46.3, +87.3].

**Findings:**
- The single-lap error level at Baku is about 1.5× Suzuka's.
- **D's Suzuka advantage over C and E-path does not replicate.** The differences are unresolved, and D carries a +21 ms bias.

**Consequence: σε = 56.9 ms.** M04 uses the Baku SD of D rather than the 40 ms Suzuka value, and records this choice in [`provenance.json`](results/provenance.json). This change moves T15 from indicative to unresolved. It is the more conservative choice, and it was made after seeing the Baku check, not to reach a preferred result.

### 8.4 Why corners are hard

**Steps in ΔT.** The largest change in ΔT over any 60 m window ([`delta_step_indicators.csv`](results/delta_step_indicators.csv)) is:
- 268 ms for D, at 1.72 km (T4, about 90 km/h);
- 274 ms for C, at 1.72 km;
- 245 ms for B, at 2.54 km;
- 147 ms for E-path, at 1.71 km.

**Why they are not real.** Over 60 m at about 25 m/s, a 268 ms change would need a sustained speed difference of about 11%. The speeds there differ by at most a few km/h, so these are registration artefacts of the kind M02b found at Suzuka.

**The δσ / v relation explains them** (Figure M04-06 F). The four methods disagree by 10–23 m in the slow middle sector, which is worth roughly 360–1,200 ms at 70–100 km/h.

## 9. Sensitivity analyses

| Analysis | Result | Source |
|---|---|---|
| Zone prominence threshold 10 / 15 / 20 / 30 km/h | 10 / 10 / 10 / 9 zones; identical minima except that T8–T10 merges at 30 | [`zone_definition_sensitivity.csv`](results/zone_definition_sensitivity.csv) |
| Full-throttle threshold 95% | 1 of 20 full-throttle stations moves (by 11 m) | [`threshold_sensitivity.csv`](results/threshold_sensitivity.csv) |
| Full-throttle threshold 99.5% | 6 of 20 move (up to 71 m); 1 deceleration onset moves 18 m | same |
| Pickup threshold 10% / 40% | 7 / 15 of 20 pickups move (median 0 / 7 m) | same |
| Sustain 1.0 s | no change | same |
| Registration method (B, C, D, E-path) | Spread of each station descriptor per zone; used in every resolution decision | [`descriptor_sensitivity.csv`](results/descriptor_sensitivity.csv), [`event_comparison.csv`](results/event_comparison.csv) |
| σε (Suzuka 40 ms vs Baku 57 ms) | Indicative zones: 2 (T15, T16) vs 1 (T16) | §8.3 |
| Calibration exclusion of compared teams | Applied throughout; zones and reference are independent of both compared laps | [`calibration_summary.csv`](results/calibration_summary.csv) |

**Pickup is threshold-sensitive.** Partial-throttle application is gradual, so pickup is reported but never used for a claim.

## 10. Data-quality findings

**Stale repeated car samples** (`telemetry.suspect_samples`). RUS lap 25 reports 180 km/h on four consecutive samples, three of them with an identical 10,821 rpm and gear 4, under full throttle. 0.28 s later the speed is 231 km/h, which would mean about +5 g. These are not plausible measurements.

**Rules.** Both rules keep the first sample of a run:
- **A:** exact repeats of speed, RPM and gear over at least three samples;
- **B:** the constant-speed samples before a jump implying more than +2.5 g.

**Treatment.** Flagged samples are excluded from speed descriptors, derived acceleration, the reference profile and interpolated speeds. They are shown hollow in the figures. Registration integrates the raw speed channel and is unaffected by the flag; position-based corrections in C, D and E dominate there.

**Prevalence.** 131 of 373 laps in the session contain flagged samples, 822 samples in total (about 0.5%), including 46 calibration-eligible laps. This is a property of the feed, not of one car. Before the rule, the RUS artefact produced a spurious −38 km/h speed difference at 3.0 km.

## 11. Limitations and negative findings

1. **One lap pair, one session, development data.** The calibration and held-out checks are internal (leave-one-team-out within Baku). Baku is not one of the protocol's independent validation sessions, and none was downloaded.
2. **Registration is unvalidated between timing lines.** At ~4 Hz with 10–23 m method spread in slow sections, corner-level time differences are unresolved. Only one zone is indicative, and it largely overlaps the exact official S3.
3. **Negative result:** M02b's preference for D does not replicate at Baku (§8.3).
4. **Event brackets are wide** (typically 10–30 m). 63 of 70 event comparisons are unresolved.
5. **Corner markers come from a third-party API.** They lie on the model path and locate corners only along the track. Marshal-sector extents are not documented, so the flag check uses a widened span.
6. **Not observed:** brake pressure, steering, tyre forces, wheel torque, aero load, energy deployment and harvesting, and racing line. None is inferred.
7. **Interpolated speeds and Δv maps** depend on registration. A 1 s gap at 300 km/h spans about 80 m.
8. **Derived acceleration** from 1 km/h-quantised speed at ~4 Hz is indicative only; peaks are smoothed.
9. **Interpretation is withheld.** Cross-team differences are not attributed to drivers. No braking point, minimum speed or straight-line speed is shown to have decided the 837 ms.
10. **The S2 bias was not investigated.** M02b's E-path S2 bias was not studied because it did not prevent a meaningful comparison; D, the primary method, is anchored at S2. D's +21 ms mean bias at Baku is recorded but not diagnosed.
11. **Stations are reference metres, not official track distance.** The reference is 42.5 m (0.71%) shorter than the published centreline length. Two independent distance measurements agree with the reference, so this is not an analysis error (§3.1), but absolute stations should not be read as distances along the centreline.
12. **The supplemental battle C laps are not condition-equivalent.** LAW's lap passed yellow-flagged marshal sectors (§7.5). Its figures carry a warning, and no difference there is attributed to the drivers.

## 12. Implementation, tests and reproducibility

**Code:** [`src/apex/corners/`](../../../src/apex/corners/). It is pure numpy and pandas; only `fastf1_adapter.py` imports FastF1, and scipy is not used.

| Module | Responsibility |
|---|---|
| `telemetry.py` | `LapTelemetry` (read-only measured channels on car timestamps), sampling summary, stale-sample rules, derived acceleration |
| `fastf1_adapter.py` | FastF1 → `LapTelemetry` (units, zero-fill mask applied to every channel), exact lap identity, circuit markers, race control, provenance |
| `circuit.py` | `CircuitModel`, marker projection, reference speed profile, marshal-sector spans, display rotation |
| `regions.py` | Prominence, zone definition, reference phases and naming |
| `registration.py` | Methods B, C, D and E-path on `LapTelemetry`; car-sample stations; spread; resampling with gap masking |
| `descriptors.py` | Bracketed zone events and pair comparison |
| `timing.py` | Exact sector deltas; model ΔT curves; zone allocations and status; step indicator |
| `flags.py` | Sector flag intervals, lap exposure, exposure summary for figure warnings |
| `atlas.py` | Calibration selection, circuit build, pair analysis, consistency report |
| `style.py` | Driver identity colours (official team colours), contrast-safe plot variants, colour-vision checks, pair fallback |

**Tests:** [`tests/corners/`](../../../tests/corners/), 55 tests.
- **Exact M03 lap identity:** mismatches raise errors.
- **Units and zero-row consistency** across channels.
- **Stale-sample rules.**
- **Derived acceleration:** exact on linear speed with irregular sampling.
- **Zone and prominence definitions**, naming and kinks.
- **Bracket correctness:**
  - on hand-built laps;
  - on synthetic known-truth laps with irregular sampling and outages, where the true transition always lies inside the bracket.
- **Registration accuracy** against synthetic truth.
- **Official deltas:** exact integers, with failures on missing or inconsistent sectors.
- **Zone partition invariant** and the status rule.
- **Flag parsing and exposure.**
- **Consistency report**, including detection of tampering.
- **Baku session tests:** lap identity, units and markers. These need the local cache and skip in CI.
- **Published-table consistency** checks, which run in CI, including the reference-length check.
- **Identity colours:** registry, contrast at constant hue, colour-vision separation, team-mate fallback.
- **Flag-exposure summary**, and **separate publication folders** for each comparison.

**Results.** Locally, `python -m pytest -q` reports 222 passed (167 earlier plus 55 new) and `python -m ruff check .` is clean.

**Commands** (repository root; the Baku cache is required):

```bash
python scripts/m04_baku_timing_check.py              # ~30 min, LOTO held-out check (sets sigma_eps)
python scripts/m04_corner_atlas.py                   # ~2 min, battle A (use --battle C etc. for others)
python scripts/m04_figures.py --publish              # battle A -> docs/research/m04/
python scripts/m04_corner_atlas.py --battle C
python scripts/m04_figures.py --battle C --publish   # -> docs/research/m04/supplemental/c-law-bor/
python scripts/m04_reference_length_check.py --suzuka   # ~3 min, §3.1 (cached sessions only)
```

**Outputs.** Scratch outputs go to `outputs/generated/m04/<battle>/` (git-ignored, including a per-sample bundle). Only the figures and the summary tables in [`results/`](results/) are tracked. No raw per-sample telemetry is published.

**One folder per comparison.** The primary battle (A) owns the chapter root. Any other battle is published to `supplemental/<battle>-<driverA>-<driverB>/`, so regenerating one comparison never overwrites another. The session-level held-out tables are published once, with the primary chapter.

**Figure conventions** (`scripts/m04_figures.py`, `apex.corners.style`):
- **Driver identity colours** are the official team colours from the Formula 1 live-timing `TeamColour` field for this session, read through FastF1 `session.results`. They are not FastF1's built-in plotting palette, which differs for 2026 (for example, it gives Racing Bulls yellow).

  | Team | Official | Plotted | Contrast on the figure surface |
  |---|---|---|---|
  | Mercedes (RUS) | `#00D7B6` | `#13A58B` | 1.8 → 3.0 : 1 |
  | Ferrari (LEC) | `#ED1131` | unchanged | 4.3 : 1 |
  | Racing Bulls (LAW) | `#6C98FF` | `#638EF5` | 2.7 → 3.0 : 1 |
  | Audi (BOR) | `#F50537` | unchanged | 4.1 : 1 |

  Official colours below the WCAG 3:1 graphics minimum are darkened at constant hue. Colour-vision separation of the plotted pair, OKLab ΔE × 100 with Machado et al. (2009) simulation: RUS–LEC 34.9 normal, 11.6 worst case (deuteranopia); LAW–BOR 35.3 and 27.8. Both are above the targets of 15 and 8. If a future pair falls below them (team-mates, for example), role B automatically gets a lightness-shifted colour and a dashed line. Role A is always drawn with circle markers and role B with squares, so identity never depends on colour alone.
- **Identity colours mark only identity:** heading rules, traces, markers, brake strips and legends. Text stays in neutral ink.
- **Measurement scales keep their own colour maps**, chosen to share no hue with any driver identity colour:
  - speed: violet sequential, one shared scale for both laps;
  - throttle: amber sequential;
  - derived acceleration: plum (deceleration) to olive (acceleration) through grey;
  - binary brake: near-black (on) and grey (state changing).
- **Speed difference** uses a diverging map between the two drivers' identity colours through grey, with both directions labelled.
- **Registration methods:** D black solid, E-path purple dashed, C brown dotted, B amber dash-dot.
- **Conditions line.** Every figure states the flag-exposure result. Where a lap was exposed, the figure shows a yellow warning banner and hatches the flagged span on station axes.

**Gate.** The figure script refuses to draw unless every check in [`consistency_report.csv`](results/consistency_report.csv) passes.

## 13. Recommended next steps

(None of these is authorised; they require explicit assignment.)

1. **Resolving power before allocation.** Test registration at a higher-rate or independent reference, if one becomes available. Otherwise use multi-lap averaging of the same driver's laps to estimate the between-line error structure.
2. **Understand the Baku–Suzuka difference.** Find out why D's held-out error is 1.7× Suzuka's: the +21 ms bias, long straights with 1 s gaps, or the stale samples.
3. **Apply M04 to M03 battle B,** with the flag-exposure check as a gate. Battle C is published as a supplemental comparison (§7.5); LAW's Q1 lap is exposed to a yellow.
4. **Cross-session replication** on the protocol's independent sessions, once the protocol is frozen and authorised.
