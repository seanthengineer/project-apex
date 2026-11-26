# M05: Corner Dynamics, Repeatability and Downstream Performance

**Milestone:** M05, Project APEX, November 2026. **Status:** development milestone published on 15 Nov 2026. Development data only, **not independently validated**.

> **Corrected 26 Nov 2026, awaiting owner approval.** An independent Codex audit found two defects. Registration had integrated frozen car-feed speeds, and speeds were interpolated across removed samples. Both are corrected, and the results below are regenerated.
> - **Unchanged:** the 11 repeated corner differences and the T16 downstream gap.
> - **Withdrawn:** T11–T12 "RUS faster 200 m after the exit on every lap" no longer holds under all four methods.
> - **Reworded:** the permutation calculation is now described as a descriptive reference.
>
> [Correction record](correction-2026-11-26.md) · [15 Nov version, archived](archive/2026-11-15-original/README.md)

**Navigation:** [Full research report](report.md) · [Pre-specified protocol](protocol.md) · [Correction record (26 Nov)](correction-2026-11-26.md) · [Results tables](results/) · [M04 corner atlas](../m04/README.md) · Code: [`src/apex/repeatability/`](../../../src/apex/repeatability/) · Tests: [`tests/repeatability/`](../../../tests/repeatability/)

M04 compared two qualifying laps corner by corner. **M05 asks which of those differences survive across repeated laps.**
- It uses every eligible push lap of George Russell (Mercedes, 8 laps) and Charles Leclerc (Ferrari, 7 laps) in 2026 Azerbaijan GP qualifying.
- It tests whether a difference between the drivers exceeds each driver's own lap-to-lap variation.
- It follows corner exits into the following straights.
- It checks what lap time can and cannot reveal.

**One lap is one observation.** "Exceeds within-driver variation" means:
1. every lap of one driver lies beyond every lap of the other;
2. this holds under all four registration methods;
3. it survives removing any single lap.

The rules were fixed in a [protocol](protocol.md) before any corner data of these laps was computed. The exceptions are recorded in its change record, which separates pre-specified rules, corrections and exploratory analyses: the all-four-method rule (introduced after the first run) and the 26 Nov amendments D1–D8. The scientific review of 15 Nov 2026 is summarised in [report §12](report.md#12-scientific-review-15-nov-2026-corrections-and-confirmations).

## Headline results

- **Feasibility: suitable for a repeatability study (outcome A).** 8 and 7 eligible laps, at least two per driver in each of Q1, Q2 and Q3.
  - Each segment is one run on one soft set, new at the stint start, so the eligible laps are the 1st to 3rd push laps on that set.
  - Lap times fall by about 25 ms per minute (an imprecise session-time trend), so the segments are not condition-equivalent and every result is also checked within each segment.
- **What repeats.** 11 of 156 contrasts exceed within-driver variation, and each keeps its sign in every segment where both drivers have ≥ 2 supported laps (Z8's zone-end speed cannot be tested in Q1). They reduce to four groups of observations:
  - **lap start:** LEC is ~10 km/h faster approaching T1 on every lap;
  - **end of the T1→T2 and T13–T14→T15 runs:** RUS is 8–11 km/h faster on every lap;
  - **T16:** RUS is in **3rd gear at the minimum on all 8 laps, LEC in 2nd on all 7**. The engine speed there is about 1,900 rpm lower for RUS (8,375–8,918 against 10,352–10,917 rpm). This is a gear choice, not a gearbox difference: Ferrari team-mate HAM also uses 2nd, and so does Mercedes team-mate ANT on his one push lap. It is consistent with several 2026 power-unit and traction explanations that the data cannot distinguish;
  - **T15:** RUS's highest sampled speed before detected deceleration is 9 km/h higher. The sampled minimum speeds overlap.
- **How strong is that evidence?** It is descriptive: repeated in every segment, not a significance test.
  - **Lap-level relabelling reference.** Every relabelling of the 15 laps is applied to all 156 contrasts at once. Only the observed labelling reaches 11 (tail fractions 1/6,435 and 1/1,200). But laps share runs, tyre sets and session time, so they are not exchangeable, and this does **not** rule out lap-to-lap variation.
  - **Run-level reference.** Taking a driver's run on one soft set as the unit leaves 6 units, whose floor is 2/20 (2/8 within segments). One session cannot say more.
  - **What it does not show:** a driver difference. Driver labels are tied to different cars and contexts.
  - **Pre-specification.** The all-four-method rule was introduced after the first run, when the count was 13 under method D alone. The four methods are related registrations, so their agreement is a sensitivity check.
- **What does not repeat.** M04's pole-lap minimum-speed gaps came from extreme laps.
  - **T16:** RUS +9 km/h on the pole lap, which was his highest of eight; the medians differ by +5 with overlapping laps.
  - **T5–T6:** LEC +6 km/h on the pole laps; the medians are equal.
  - **Braking and exit events:** none separate in any zone.
- **Exit → straight:**
  - **T16:** RUS is faster 400 m later on every lap, even on his slowest-exit lap. The gap **emerges between the reference exit and +400 m**.
  - **T11–T12: unresolved.**
    - RUS's median is higher 200 m after the exit (+4.7 km/h), but after the correction the stations no longer separate under all four methods.
    - 50–100 m after the exit RUS's car feed is frozen, so those stations are unsupported.
    - Two earlier claims are withdrawn: the "reversal" (15 Nov) and "faster on every lap at 200 m" (26 Nov).
  - The cause of any gap (car, power unit, energy deployment, driver) is not identifiable.
- **Lap time:**
  - **Exact sectors:** RUS's median is faster in S2 and S3 in every segment, but no sector separates under the pre-specified rule.
  - **Zones:** all 10 zone-time allocations remain **unresolved**.
  - **Why:** repeated laps reveal **driver-specific systematic registration differences**, up to 112 ms between methods in one zone (B − D at T11–T12, 26 Nov) and a 3 m station offset at the S2 line. Averaging laps does not remove these.
- **Data quality:** the FastF1 car feed freezes at fixed track locations on most RUS laps, repeating identical speed, RPM and gear before an impossible jump.
  - All channels of these samples are removed as unknown: 78 RUS and 24 LEC samples, of which the M04 rules had caught only 24.
  - Since 26 Nov this happens **before** registration, and nothing is interpolated across the removed samples.
  - This removed a false pre-T3 "brake application" and the false T11–T12 reversal.
- **No time gain is attributed to any corner, and no driver is ranked.**

## Gallery

Figures run from the dataset to the circuit, then to individual corners, the straights and finally lap time. Click any figure for its full-resolution original.

**Reading the figures:**
- **Driver colours are official team colours** (F1 live timing): **RUS Mercedes teal** (circles), **LEC Ferrari red** (squares). Measurement scales use their own colours.
- **Zones and turns:** Z1–Z10 are M04's operational analysis zones; T1–T20 are the numbered turns.
- **Station** is distance along the shared M04 reference line (method D registration).
- **Data:** every figure shows real FastF1 telemetry from one development session.

---

### Figure M05-01 · Dataset and comparability audit

[![Lap time against session time for every Russell and Leclerc lap in 2026 Baku qualifying: eligible push laps filled in team colour and labelled, excluded laps hollow with their first failing rule, Q1 Q2 Q3 shading and the 103 percent line; side panels with eligible laps per segment and the telemetry quality of each eligible lap.](figures/m05_01_dataset_audit.png)](figures/m05_01_dataset_audit.png)

- **Shows:** every lap of both drivers, which laps are eligible and why the rest are not, by segment, with the largest sampling gap and the number of unreliable car samples removed per lap (stale or frozen feed).
- **Observation:**
  - RUS is eligible on 8 of 26 laps and LEC on 7 of 23. The others are out-laps, cool-down laps, in-laps or slower than 103% of the driver's best.
  - Laps get faster through the session for both drivers.
- **Limitation:** segments differ in track condition, and traffic is not observable.
- **Report:** [§2 feasibility gate](report.md#2-phase-a-data-feasibility-gate)

### Figure M05-02 · Full-circuit repeatability maps

[![Three Baku maps: Russell's and Leclerc's lap-to-lap speed spread on one shared khaki scale, largest in braking zones and exits, and a third map coloured teal or red only where every supported lap of one driver is faster than every supported lap of the other under all four methods.](figures/m05_02_repeatability_maps.png)](figures/m05_02_repeatability_maps.png)

- **Shows:**
  - Left: each driver's within-driver speed spread (SD across laps) at every station.
  - Right: the difference of medians, coloured only where the laps separate.
- **Observation:**
  - Spread is largest where speed changes fastest.
  - The laps separate over about 15% of the lap:
    - RUS higher on the runs into T2 and T15 and on the final straight (13%);
    - LEC higher only at the lap start (2%).
- **Limitation:**
  - Interpolated between ~4 Hz samples, and registration-dependent.
  - SDs from 7–8 laps are descriptive, not population estimates.
- **Report:** [§4](report.md#4-phases-bc-repeated-corner-measurements-within-vs-between-drivers)

### Figure M05-03 · Multi-lap telemetry overlay

[![Every eligible lap of both drivers against station: speed traces with driver medians, the median speed difference with a within-driver band and bars where the laps separate, throttle traces, a brake on/off row for each of the 15 laps, and gear traces.](figures/m05_03_multilap_overlay.png)](figures/m05_03_multilap_overlay.png)

- **Shows:** speed, Δv, throttle, brake (one row per lap) and gear for all 15 laps.
- **Observation:**
  - Braking zones line up closely lap after lap.
  - Grey × marks show car samples **removed as unreliable** (frozen feed). Speed, throttle and brake are all treated as unknown there.
    - They include four RUS laps whose raw data show brake = True at 100 % throttle on the straight before T3. Those were data artefacts, not braking, and are no longer drawn as brake applications ([report §4.2](report.md#42-braking-entry-events-overlap)).
- **Limitation:**
  - Thin lines join consecutive measured samples linearly and are broken where samples were removed (corrected 26 Nov).
  - The laps are sampled at different stations.
- **Report:** [§4.2](report.md#42-braking-entry-events-overlap)

### Figure M05-04 · Corner entry, braking and minimum speed

[![Entry phases of zones Z3, Z6, Z8 and Z10 with every lap's speed trace and final-brake-on brackets, then dot strips for all ten zones: final brake-on station, approach speed, lowest sampled speed and gear at the minimum, one marker per lap with driver medians.](figures/m05_04_entry_braking_minimum.png)](figures/m05_04_entry_braking_minimum.png)

- **Shows:** entry and minimum-speed descriptors for every lap and zone. Bold Δ with * means the difference exceeds within-driver variation.
- **Observation:**
  - The highest sampled speed before detected deceleration separates at T1 (LEC), T2 and T15 (RUS).
  - Braking points and minimum speeds overlap everywhere.
  - Gear at the T16 minimum is 3rd for RUS and 2nd for LEC on every lap.
- **Limitation:** event brackets are typically 10–30 m wide (longer where widened across removed data), and the four methods disagree on an event's station by a median 13.3 m.
- **Report:** [§4.1–4.3](report.md#41-contrasts-that-exceed-within-driver-variation-all-methods-loo-stable-all-segments-agree)

### Figure M05-05 · Corner exit

[![Exit phases of zones Z3, Z6, Z8 and Z10 with every lap's speed and full-throttle brackets, then dot strips for all ten zones: throttle pickup and full-throttle stations, speed at the reference exit, and registration-free exit acceleration.](figures/m05_05_corner_exit.png)](figures/m05_05_corner_exit.png)

- **Shows:** exit events, exit speed at a common station, and acceleration measured in time.
- **Observation:**
  - No exit event separates.
  - Exit-station speeds lean to LEC in 9 of 9 zones, but separate under no zone's four methods.
  - The registration-free acceleration shows no consistent difference.
- **Limitation:** method C places the drivers ~3 m apart at the official S2 line, which is enough to create or hide a lean of this size. **Unresolved.**
- **Widened brackets (26 Nov correction):** the long bars are brackets widened across removed or long-gap data, for example RUS's pickup and full throttle at T11–T12, where the feed is frozen. Their midpoints and Δ are not point estimates.
- **Report:** [§4.4](report.md#44-corner-exit-events-overlap-the-exit-speed-lean-is-unresolved)

### Figure M05-06 · From corner exit to the following straight

[![For the T2, T11-T12 and T16 straights: locator maps and classification, every lap's speed against distance after the reference exit with driver medians, the median speed difference with a within-driver band and markers filled where the laps separate, and exit speed against later speed for each lap.](figures/m05_06_exit_to_straight.png)](figures/m05_06_exit_to_straight.png)

- **Shows:** the three straights that qualify on geometry, followed lap by lap from the common reference exit.
- **Observation:**
  - **T2:** overlapping.
  - **T11–T12: unresolved.**
    - At 50 m and 100 m RUS's feed is frozen (grey ticks; grey × = unsupported).
    - At 200 m RUS's median is +4.7 km/h. C, D and E-path separate, but B does not, so the station is not separated under all four methods (corrected 26 Nov).
  - **T16 emerges:** RUS +5 km/h at 400 m on every lap, including his slowest exit.
  - At T16 the laps overlap at the exit and separate at +400 m (a median contrast of +4.8 km/h, every RUS lap above every LEC lap). Why is not identified.
- **Limitation:**
  - Persistence is not causation.
  - Straight-line speed also depends on power-unit deployment and drag, which are not observed.
  - A speed-gain correlation was found to be mathematically coupled and is not used.
- **Report:** [§5](report.md#5-phase-d-corner-exit-to-the-following-straight)

### Figure M05-07 · Integrated corner analysis and uncertainty

[![A verdict matrix of sixteen descriptors by ten zones coloured where differences exceed within-driver variation, exact official sector times per lap, model zone-time differences with method ranges against a 104 ms bound, registration error at the official lines by method and driver, and a five-objective summary.](figures/m05_07_integrated_summary.png)](figures/m05_07_integrated_summary.png)

- **Shows:** all five objectives together.
  - A: verdicts.
  - B: exact sector times.
  - C: model zone times against the pre-specified bound.
  - D: registration error at the official lines.
  - E: what each objective supports.
- **Observation:**
  - Repeatable differences are approach and straight-line speeds and one gear choice.
  - Lap time cannot be allocated to corners.
- **Limitation:** development data from one session. Car and driver contributions are inseparable.
- **Report:** [§6–7](report.md#6-phase-e-timing-and-registration-uncertainty)

---

## Status and limits (short form)

- **15 laps, one session, development data.** Laps of one driver are not independent: they share runs, tyre sets and evolving conditions.
- **Corrected on 26 Nov 2026 after an independent audit** ([record](correction-2026-11-26.md)). The correction awaits the owner's approval.
- **Registration between timing lines is unvalidated**, with driver-specific systematic differences shown here.
- **Not observed:** brake pressure, wheel torque, energy deployment, racing line and traffic.

See the [report](report.md) for definitions, every table, the change record and the full limitations.
