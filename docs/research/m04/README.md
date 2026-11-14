# M04: Two-Driver Corner Atlas

**Milestone:** M04, Project APEX, November 2026. **Status:** completed development milestone, published on GitHub. Development data only, **not independently validated**.

**Navigation:** [Full research report](report.md) · [Results tables](results/) · [Supplemental: Lawson vs Bortoleto](supplemental/c-law-bor/README.md) · [M03 battle discovery](../m03/README.md) · [M02b alignment](../m02b/README.md) · Code: [`src/apex/corners/`](../../../src/apex/corners/) · Tests: [`tests/corners/`](../../../tests/corners/)

M04 compares two qualifying laps **corner by corner**: where each driver braked, the slowest point of each corner, when the throttle came back, and how the car accelerated onto the following straight. It uses the exact laps that decided M03's pole battle at the 2026 Azerbaijan Grand Prix.

| | George Russell (A) · Mercedes | Charles Leclerc (B) · Ferrari |
|---|---|---|
| Lap | Q3, FastF1 lap 25 | Q3, FastF1 lap 22 |
| Official time | 1:42.526 | 1:43.363 |
| Official sectors (s) | 36.009 · 41.659 · 24.858 | 36.079 · 42.073 · 25.211 |

The official margin is **837 ms**. The sector split is exact: **−70, −414 and −353 ms** (ΔT = T_RUS − T_LEC; negative means RUS ahead).

**Every figure below is real FastF1 telemetry from one development lap pair (2026 Azerbaijan GP qualifying, Baku).** None of it is independently validated. Four kinds of information are kept apart:

| Kind | Examples | How to read it |
|---|---|---|
| **Observed** | speed, throttle, brake on/off, gear samples (~4 Hz) | measured values, shown as dots |
| **Derived / registered** | station along a shared reference line, interpolated speed, longitudinal acceleration | model-dependent; sensitivity shown |
| **Estimated** | local time differences between timing lines | uncertain; mostly **unresolved** |
| **Interpretation** | why a difference occurred | **not claimed** |

## Headline results

- **Same lap, same circuit, one reference.** Both laps are placed on a single 5,960.5 m Baku reference line. The line was built from 130 laps by other teams' drivers, so neither compared lap shaped it. Corner markers T1–T20 are projected onto it, and ten operational analysis zones, **Z1–Z10**, are defined from the speed profile of 53 calibration laps.
- **Observed differences that persist over hundreds of metres:**
  - LEC is 11–15 km/h faster on the approach to T1, over the first 170 m after the line;
  - RUS is 10–12 km/h faster on the run from T13–T14 into T15 (+11 km/h mean over 250 m);
  - RUS is +4 km/h on average along the final 1.7 km straight;
  - minimum speeds: T16 RUS +9 km/h (125 vs 116), T4 +5, T1, T2 and T8–T10 +3 each; T5–T6 LEC +6 (93 vs 87).
- **Most braking and throttle timings are not resolvable.** At ~4 Hz each transition is known only to within one sample interval, usually 10–30 m.
  - Only 7 of the 70 event comparisons have non-overlapping brackets under all four registration methods, all with a consistent direction.
  - Five of those seven are in the T11–T12 complex, where the laps use different patterns of brake application.
- **Only one of ten zone time allocations reaches "indicative":** Z10 · T16 plus the straight to the line (−321 ms with D, −321 to −414 ms across methods). It largely coincides with official sector 3, whose −353 ms is exact anyway. The other nine are **unresolved**.
- **Negative finding: the Suzuka method ranking does not replicate at Baku.** At withheld official timing lines, D's single-lap error SD is 57 ms at Baku against 34 ms at Suzuka (M02b). D is not better than C or E-path here: the paired SD differences are −6.6 ms [−14.1, +1.7] and −6.7 ms [−21.2, +14.7].
- **Why corners are hard:** a registration error δσ moves a passing time by δσ / v. At a 90 km/h corner, 1 m is worth 40 ms, and the four methods disagree by up to 10–23 m in the slow middle sector.
- **Data-quality finding:** FastF1's car feed sometimes repeats stale values. RUS has three samples at exactly 180 km/h and 10,821 rpm under full throttle, followed by an impossible +5 g jump. These samples are excluded by an explicit rule. Across the session, 131 of 373 laps contain such samples (822 in total).
- **Not exposed to the late yellow.** Both laps carry track status "green, yellow". Race-control timing shows neither car was in marshal sectors 4–5 while they were yellow: LEC cleared them by ≥ 6 s.
- **Why 5,960.5 m and not the published 6,003 m.** The cars' own speed-integrated distance (5,956 m) and the raw position path (5,959 m) agree with the reference, which supports the reconstruction. That agreement does not independently establish the true driven-path length or prove sensor calibration. Elevation adds 2 m. The remaining difference is consistent with the published figure being a **centreline** length while cars take a shorter line through corners. **This is a hypothesis.** It does not affect any comparison between the two laps ([report §3.1](report.md#31-reference-length-versus-the-published-6003-m)).

## Gallery

The seven figures run from the whole lap to individual corners, then to what the timing can and cannot resolve. Click any figure for its full-resolution original.

**Reading the figures:**
- **Driver colours are official team colours** from Formula 1 live timing: **RUS Mercedes teal** (`#00D7B6`, plotted darker as `#13A58B` for contrast) and **LEC Ferrari red** (`#ED1131`). Russell is also drawn with circles and Leclerc with squares.
- **Measurement scales use their own colours,** never a team colour: speed is violet, throttle amber, acceleration plum to olive, and brake near-black.
- **Z1–Z10 are M04's ten operational analysis zones;** T1–T20 are the circuit's numbered turns. A zone can contain several turns, for example "Z7 · T8–T10".
- **Station** is distance along the shared reference line from the finish line (method D registration, [report §4](report.md#4-comparison-coordinate-and-alignment-methods)).

---

### Figure M04-01 · Full-circuit speed comparison

[![Left box: two Baku circuit maps on one shared violet speed scale for Russell lap 25 (Mercedes teal heading rule) and Leclerc lap 22 (Ferrari red heading rule), with turns T1 to T20 and black sample dots. Right box: a separate map of the speed difference, teal where Russell is faster and red where Leclerc is faster.](figures/m04_01_speed_maps.png)](figures/m04_01_speed_maps.png)

- **Shows:**
  - Left: measured speed (km/h) for each lap on **one shared reference line** and one shared speed scale. Black dots are the ~4 Hz car samples; colour between them is linearly interpolated.
  - Right: the **derived** speed difference at the same station.
- **Observation:**
  - Median |Δv| is 4 km/h (90th percentile 11 km/h).
  - The largest sustained differences are LEC faster on the run to T1 at the start of the lap, and RUS faster into T15.
- **Limitation:**
  - **These maps are not racing lines.** FastF1 positions appear snapped to a common model path (M02a), so both drivers are drawn on the same line.
  - Δv depends on registration, and a 1 s sampling gap at 300 km/h spans about 80 m.
  - Straight-line differences may reflect 2026 power-unit energy deployment, which this data does not observe.
- **Report:** [§3 circuit representation](report.md#3-shared-circuit-representation) · [§7.1 speed differences](report.md#71-speed-differences-sustained-over-hundreds-of-metres-observed-interpolated-between-samples)

### Figure M04-02 · Braking, throttle and acceleration on the circuit

[![Four Baku maps: top row coloured by throttle percentage on an amber scale for each driver, with a near-black edge around the track wherever the brake was on and a grey edge where the brake state was changing; bottom row coloured by derived longitudinal acceleration from plum (deceleration) to olive (acceleration).](figures/m04_02_brake_throttle_accel_maps.png)](figures/m04_02_brake_throttle_accel_maps.png)

- **Shows:**
  - Top: the measured **throttle channel** (%), with **binary brake status** as an edge around the track. Near-black spans consecutive brake-on samples; grey marks the interval in which the state changed.
  - Bottom: longitudinal acceleration **derived** from the speed channel.
- **Observation:**
  - Both laps brake at the same corners. Both are at full throttle (≥ 98%) for about 60% of their samples, with the brake on for 18–20%.
  - Derived acceleration spans about −4 g to +1.7 g on both laps.
- **Limitation:**
  - Brake status says *when*, not how hard.
  - Throttle is the pedal channel, not wheel torque.
  - Acceleration comes from 1 km/h-quantised speed by a 1 s local regression, so peaks are smoothed and values are indicative only.
- **Report:** [§6 descriptors](report.md#6-corner-descriptors-mathematical-definitions)

### Figure M04-03 · Full-lap telemetry overlay

[![Six stacked panels against station along the lap: speed for both drivers with sample markers, interpolated speed difference, throttle, brake on/off strips, gear, and the spread of registered station across four alignment methods, with zones Z1 to Z10 shaded and labelled.](figures/m04_03_full_lap_overlay.png)](figures/m04_03_full_lap_overlay.png)

- **Shows:** speed, interpolated Δv, throttle, brake status, gear and **registration spread** against station, with the operational zones shaded.
- **Observation:**
  - RUS is in 7th gear approaching T1 where LEC is in 8th.
  - RUS's three stale repeated samples near 3.0 km are drawn hollow and excluded.
  - Registration spread, the largest minus the smallest station of a sample across methods B, C, D and E-path, reaches 10–23 m in the slow middle sector.
- **Limitation:**
  - The two laps are sampled at different stations.
  - Registration spread is a sensitivity indicator, not an error bound.
  - The zones are data-defined, not official corner limits.
- **Report:** [§4 alignment methods](report.md#4-comparison-coordinate-and-alignment-methods) · [§10 data quality](report.md#10-data-quality-findings)

### Figure M04-04 · Corner deep dive

[![Four columns for zones Z3 (T3), Z6 (T7), Z8 (T11-T12) and Z10 (T16), each with a locator map, speed through the zone with approach, entry, exit and straight phases shaded, throttle, bracket bars for final brake on, throttle pickup and full throttle, and gear.](figures/m04_04_corner_deep_dive.png)](figures/m04_04_corner_deep_dive.png)

- **Shows:** four contrasting zones, chosen **before looking at driver differences** from properties of the calibration reference only:
  - heaviest braking (Z3 · T3);
  - slowest minimum (Z6 · T7);
  - median-speed corner (Z8 · T11–T12);
  - longest following straight (Z10 · T16).

  Each column has common phases, the lowest sampled speed, and event brackets running from the last sample before a transition to the first after it.
- **Observation:**
  - **Z10 · T16:** RUS's lowest sampled speed is 125 km/h against 116, and RUS stays faster for the first few hundred metres of the straight.
  - **Z8 · T11–T12:** the laps use different brake-application patterns. RUS's minimum is 7–16 m later and full throttle 20–25 m later.
  - **Z3 and Z6:** minimum speeds agree within 1 km/h.
- **Limitation:**
  - The minimum-speed location is a cornering reference, **not a surveyed apex**.
  - Station registration is unvalidated between timing lines.
  - The brackets show sampling resolution only.
- **Report:** [§5 zones](report.md#5-corner-regions-definitions-and-boundary-criteria) · [§7.2 minimum speeds](report.md#72-minimum-speeds-observed-parabolic-estimates-within-07-kmh) · [§7.3 events](report.md#73-braking-and-throttle-events-observed-brackets)

### Figure M04-05 · Corner behaviour summary

[![A main-message box above five dot-plot panels across zones Z1 to Z10 comparing Russell (teal circles) and Leclerc (red squares): lowest sampled speed, final brake-on station, full-throttle station, speed at the common exit station and speed at the zone end, with sampling brackets as bars and filled markers only where differences are resolved.](figures/m04_05_corner_summary.png)](figures/m04_05_corner_summary.png)

- **Shows:** ten zones and five descriptors, with sampling brackets as bars. Filled markers and bold differences appear **only** where a difference is resolved:
  - for station events, the brackets are disjoint under every registration method;
  - for minimum speed, the difference is at least 3 km/h.
- **Observation:**
  - Lowest sampled speeds differ by ≥ 3 km/h in 6 of 10 zones.
  - Final-brake-on and full-throttle stations separate in only 2 of 20 comparisons, both in Z8 · T11–T12.
- **Limitation:**
  - Speeds at the common exit and zone-end stations are interpolated and depend on registration, so they are never marked as resolved.
  - No ranking or cause is implied.
- **Report:** [§6 descriptors](report.md#6-corner-descriptors-mathematical-definitions) · [§9 sensitivity](report.md#9-sensitivity-analyses)

### Figure M04-06 · Timing and measurement limits

[![A main-message box above panels showing the exact official sector differences, registration error at official timing lines by method, held-out timing-line error at Suzuka and Baku, cumulative time difference along the lap for four methods with official checkpoints, the time equivalent of station uncertainty along the lap, and per-zone time allocations marked unresolved or indicative.](figures/m04_06_timing_limits.png)](figures/m04_06_timing_limits.png)

- **Shows:**
  - the **exact** official gap and sector split (A);
  - each method's error at the official lines (B);
  - single-lap error at withheld lines, Suzuka against Baku (C);
  - the **model-dependent** cumulative ΔT along the lap for four methods (D);
  - the time equivalent of station uncertainty (F);
  - per-zone allocations (E).
- **Observation:**
  - The 837 ms is exact by sector. Between the lines, 9 of 10 zone allocations are unresolved.
  - The plain speed-integrated method (B) misallocates the gap by −70 ms at S1.
  - Method D changes by 268 ms within 60 m at T4, a registration artefact: the measured speeds there differ by only a few km/h.
- **Limitation:**
  - Zone status uses 2σε = 114 ms, with σε taken from the Baku held-out SD of method D.
  - **This is development evidence; nothing between timing lines is validated.**
- **Report:** [§8 timing](report.md#8-timing-official-versus-model-dependent-differences)

### Figure M04-07 · Corner atlas

[![Ten small panels, one per operational zone Z1 to Z10 in lap order, each showing both drivers' speed samples through the zone and their brake on/off strips below.](figures/m04_07_corner_atlas.png)](figures/m04_07_corner_atlas.png)

- **Shows:** all ten zones in lap order, with speed samples and brake strips for both laps on registered stations.
- **Observation:**
  - In most zones the two laps' brake applications overlap within sampling resolution.
  - The resolved exceptions are the Z6 · T7 brake release (RUS 6–14 m later) and the Z8 · T11–T12 brake-application pattern.
- **Limitation:** long zones are cut 400 m after the reference exit; see M04-03 for the full straights.
- **Report:** [§7 results](report.md#7-results-what-the-two-laps-show)

---

## Supplemental comparison: Lawson vs Bortoleto (battle C, Q2 cut)

The pipeline is driven by M03's tracked lap identities, not hard-coded drivers. Running `--battle C` needs no code changes and passes all consistency checks. The full seven-figure set is published separately: **[supplemental gallery](supplemental/c-law-bor/README.md)**.

> **⚠ Yellow-flag context.** Lawson's Q1 lap 9 passed marshal sectors 4 (yellow) and 5 (double yellow) while they were flagged, between about 0.53 and 1.61 km (T2 to T3). These are **not condition-equivalent laps**, and no difference in or near that section is attributed to driver performance. M03 records that the stewards reviewed a yellow-flag infringement with "no further investigation"; **the official Q1 result and M03's sporting-validity assessment are unchanged.**

| [![Supplemental M04-01 for Lawson (Racing Bulls blue) and Bortoleto (Audi red): yellow warning banner, two speed maps with a pale yellow halo over the flagged T2 to T3 section, and a speed-difference map.](supplemental/c-law-bor/figures/m04_01_speed_maps.png)](supplemental/c-law-bor/figures/m04_01_speed_maps.png) | [![Supplemental M04-06 timing limits for Lawson vs Bortoleto: yellow warning banner, exact sector split +209, −315 and −158 ms, and zone allocations of which none is indicative, with the flagged span hatched.](supplemental/c-law-bor/figures/m04_06_timing_limits.png)](supplemental/c-law-bor/figures/m04_06_timing_limits.png) |
|---|---|
| **M04-01** · speed maps, flagged section haloed | **M04-06** · timing limits: 0 of 10 zone allocations indicative |

## Status and limits (short form)

- **One development lap pair, one session.** Calibration laps come from the same session. The Baku held-out check is leave-one-team-out (internal), **not independent validation**.
- **Station registration is unvalidated between timing lines.** Corner-level time differences are not resolved at this sampling rate and registration accuracy.
- **Signals not observed:** brake pressure, steering, tyre forces, wheel torque, energy deployment and racing line. None is inferred.

See the [report](report.md) for definitions, sensitivity tests and the full limitations list.
