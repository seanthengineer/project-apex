# M04 supplemental comparison: Lawson vs Bortoleto (battle C, Q2 cut)

**A supplemental demonstration of the reusable M04 Corner Atlas system.** It is not an expansion of the study.

**Part of:** [M04 Two-Driver Corner Atlas](../../README.md) · [Full report, §7.5](../../report.md#75-supplemental-comparison-battle-c-with-yellow-flag-context) · [Results tables](results/) · [M03 battle discovery](../../../m03/README.md)

> **⚠ Yellow-flag context: these are not condition-equivalent laps.**
>
> Lawson's Q1 lap 9 passed **marshal sector 4 (yellow) and marshal sector 5 (double yellow) while they were flagged**. The flag intervals overlap his passage by 2.6 s and 9.0 s. The widened sector envelope runs from about 0.53 to 1.61 km on the station axis, which covers T2 to T3. Bortoleto's lap was not exposed: the nearest flag interval was 72 s away ([`flag_exposure.csv`](results/flag_exposure.csv)).
>
> No difference in or near that section is attributed to driver performance, and the laps are not presented as a controlled comparison. M03 records that the stewards noted a yellow-flag infringement for car 30 (16:21:46) and reviewed it with **"no further investigation"**. **The official Q1 result and M03's sporting-validity assessment are unchanged.**
>
> Every figure below repeats this warning and hatches or haloes the flagged section.

**Why this is published.** M03's tracked identities for battle C run through the same code as the pole pair with no changes, and all ten consistency checks pass ([`consistency_report.csv`](results/consistency_report.csv)). It shows that the seven-figure atlas is a reusable system rather than a one-off plot set.

| | Liam Lawson (A) | Gabriel Bortoleto (B) |
|---|---|---|
| Team · identity colour | Racing Bulls · `#6C98FF` (plotted `#638EF5`), circles | Audi · `#F50537`, squares |
| Lap | Q1, FastF1 lap 9 | Q1, FastF1 lap 5 |
| Official time | 1:45.535 | 1:45.799 |
| Official sectors (ms) | 37,515 · 42,557 · 25,463 | 37,306 · 42,872 · 25,621 |
| Car samples in the lap · max gap | 381 · 1.24 s | 387 · 1.12 s |

The official margin is **264 ms**. The sector split is exact: **+209, −315 and −158 ms** (ΔT = T_LAW − T_BOR; negative means LAW ahead).

**Reference line.** Calibration excludes Racing Bulls and Audi: 144 geometry laps from 18 drivers. The resulting reference is 5,960.53 m long, against 5,960.49 m for the pole-pair reference, which was built from a different set of teams.

**All data are real FastF1 telemetry** from 2026 Azerbaijan GP qualifying, from one lap pair. This is **development analysis and not independently validated.** Colour conventions, the Z1–Z10 versus T1–T20 labelling and the station axis follow the [main gallery](../../README.md#gallery).

## What it shows, and how far it can be read

- **6 of 70 event comparisons have disjoint brackets under all four registration methods.**
  - **Z3 · T3, inside the flagged section:** LAW's final lift before T3 is 52–61 m earlier, and the deceleration onset 30–39 m earlier. The yellow flag is a plausible context, but it is **not verified as the cause**, and neither difference is attributed to the driver.
  - **Z5 · T5–T6 deceleration onset: method-dependent, direction unresolved.** The brackets separate under every method, but the separation changes sign between methods (−21 to +113 m). The measurements are preserved in [`event_comparison.csv`](results/event_comparison.csv); no direction is claimed.
  - The other three are a Z10 · T16 brake release (LAW 7–15 m earlier), a Z4 · T4 throttle pickup (LAW 17–28 m later) and a Z1 · T1 full-throttle station (LAW 13–21 m earlier).
- **No zone time allocation is indicative** (0 of 10). The largest local estimate is Z3 · T3: +286 ms with D, +219 to +307 ms across methods.
  - It is **model-dependent and unresolved**, below the 2 × 114 ms threshold, and it lies inside the yellow-flag-exposed section.
  - It is **not** an established corner-level time gain or loss.
  - Only the official sector split is exact.
- **The largest speed difference lies inside the flagged section:** BOR is up to 35 km/h faster on the braking approach to T3, at about 1.38 km, where LAW lifted earlier. Elsewhere the median |Δv| is 3 km/h.
- **Minimum speeds differ by at most 4 km/h** (Z5 · T5–T6, BOR higher).
- **Neither lap has stale repeated car samples.**

## Gallery

Click any figure for its full-resolution original.

---

### Figure M04-01 · Full-circuit speed comparison (supplemental)

[![Yellow-flag warning banner above two Baku maps on one shared violet speed scale for Lawson lap 9 (Racing Bulls blue heading rule) and Bortoleto lap 5 (Audi red heading rule), with a pale yellow halo over the flagged T2 to T3 section, and a separate speed-difference map, blue where Lawson is faster and red where Bortoleto is faster.](figures/m04_01_speed_maps.png)](figures/m04_01_speed_maps.png)

- **Shows:** measured speed on one shared reference line and speed scale (method D), and the derived speed difference at the same station. The yellow halo marks the flagged marshal sectors.
- **Observation:**
  - Median |Δv| is 3 km/h (90th percentile 9 km/h).
  - The strongest red, BOR faster, sits on the T3 braking approach, inside the flagged section.
- **Limitation:** these maps are not racing lines, and Δv depends on registration. Differences inside the halo are not condition-equivalent.

### Figure M04-02 · Braking, throttle and acceleration on the circuit (supplemental)

[![Yellow-flag warning banner above four Baku maps: throttle on an amber scale with a near-black brake-on edge and a grey state-change edge, and derived longitudinal acceleration from plum to olive, all with a yellow halo over the flagged section.](figures/m04_02_brake_throttle_accel_maps.png)](figures/m04_02_brake_throttle_accel_maps.png)

- **Shows:** the throttle channel with binary brake status as an edge around the track, and the longitudinal acceleration derived from speed.
- **Observation:**
  - Both laps brake at the same corners.
  - LAW is at full throttle for 57% of samples against BOR's 61%, with the brake on for 21% and 19%.
- **Limitation:** brake status says when, not how hard. Throttle is not wheel torque. Acceleration is indicative only.

### Figure M04-03 · Full-lap telemetry overlay (supplemental)

[![Yellow-flag warning banner above six stacked panels against station: speed, speed difference, throttle, brake strips, gear and registration spread for Lawson and Bortoleto, with the flagged 0.53 to 1.61 km span hatched in yellow across every panel.](figures/m04_03_full_lap_overlay.png)](figures/m04_03_full_lap_overlay.png)

- **Shows:** speed, Δv, throttle, brake, gear and registration spread against station. The hatched band is the flagged span.
- **Observation:**
  - LAW's earlier lift and deceleration into T3 are visible inside the hatched band.
  - Registration spread reaches about 20 m in the slow middle sector, as for the pole pair.
- **Limitation:** the two laps are sampled at different stations, and registration spread is a sensitivity indicator, not an error bound.

### Figure M04-04 · Corner deep dive (supplemental)

[![Yellow-flag warning banner above four columns for zones Z3 (T3, inside the hatched flagged span), Z6 (T7), Z8 (T11-T12) and Z10 (T16), each with a locator map, speed, throttle, event brackets and gear.](figures/m04_04_corner_deep_dive.png)](figures/m04_04_corner_deep_dive.png)

- **Shows:** the same pre-defined selection criteria as the pole pair, applied to this pair's reference profile. They select the same four zones.
- **Observation:**
  - Z3 · T3 lies entirely inside the flagged section, where LAW's lift is earlier.
  - Minimum speeds in the four zones differ by 1–3 km/h.
- **Limitation:** the minimum-speed station is not a surveyed apex, and the brackets show sampling resolution only.

### Figure M04-05 · Corner behaviour summary (supplemental)

[![Yellow-flag warning banner and a main-message box above five dot-plot panels across zones Z1 to Z10 comparing Lawson (blue circles) and Bortoleto (red squares), with filled markers only where a difference is resolved.](figures/m04_05_corner_summary.png)](figures/m04_05_corner_summary.png)

- **Shows:** ten zones and five descriptors. Filled markers and bold differences have disjoint brackets under every method, or a minimum-speed difference of at least 3 km/h.
- **Observation:** only Z4 · T4 (+3), Z5 · T5–T6 (−4) and Z10 · T16 (+3 km/h, LAW − BOR) show a minimum-speed difference of 3 km/h or more.
- **Limitation:**
  - The figure's "6 of 70" count is a bracket-separation count. It includes the **method-dependent, direction-unresolved** Z5 deceleration onset, which the figure does not plot.
  - No ranking or cause is implied.

### Figure M04-06 · Timing and measurement limits (supplemental)

[![Yellow-flag warning banner and a main-message box above the exact sector split (+209, −315, −158 ms), registration error at official lines, held-out timing error at Suzuka and Baku, cumulative time difference for four methods with the flagged span hatched, the time equivalent of station uncertainty, and zone allocations all marked unresolved.](figures/m04_06_timing_limits.png)](figures/m04_06_timing_limits.png)

- **Shows:** the exact official split against model-dependent local estimates. Panel C is the same session-level held-out check as for the pole pair.
- **Observation:**
  - BOR gains 209 ms in sector 1, which contains the flagged section.
  - LAW gains 315 ms in sector 2 and 158 ms in sector 3.
  - All ten zone allocations are unresolved.
- **Limitation:**
  - The Z3 · T3 estimate (+286 ms with D) is **model-dependent and unresolved** and lies in the flagged section.
  - Nothing between the timing lines is validated.

### Figure M04-07 · Corner atlas (supplemental)

[![Yellow-flag warning banner above ten small panels, one per zone Z1 to Z10, with speed samples and brake strips for both laps; the flagged span is hatched in Z2 and Z3.](figures/m04_07_corner_atlas.png)](figures/m04_07_corner_atlas.png)

- **Shows:** all ten zones in lap order, with speed samples and brake strips for both laps.
- **Observation:** outside the flagged zones, the two laps' speed traces mostly overlap within a few km/h.
- **Limitation:** long zones are cut 400 m after the reference exit.

---

## Reproduce

```bash
python scripts/m04_corner_atlas.py --battle C
python scripts/m04_figures.py --battle C --publish   # writes only to this folder
```
