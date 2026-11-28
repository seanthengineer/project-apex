# M07: Multi-Season Qualifying Comparison Backend

**Status:** development milestone, implemented on 27 to 28 November 2026 and remediated on 28 November 2026, **awaiting owner review on branch `feat/m07-qualifying-backend` (not merged)**. Under the acceptance rules frozen before the final sweep, **M07 stays open**: 72.7 % of eligible battles are complete against a 90 % target, and every shortfall is a red flag, a yellow flag or wet tyres ([report, R5](report.md#r5-acceptance-figures-rules-frozen-before-the-final-sweep)). It is not independently validated. Corner time differences are reported as unresolved.

M07 is the engine behind APEX's qualifying comparisons. You give it a season and a Grand Prix. It then finds the three decisive qualifying battles, verifies the classification field by field against the session's FIA *Final Qualifying Classification*, confirms the laps that decided them against the FIA time of day, and analyses those laps corner by corner from FastF1 telemetry. It writes tables, figures, a manifest and a readable report for each battle. Earlier milestones did each of these steps separately and for Baku only; M07 connects them in memory for any supported session.

**Read next:** [technical report](report.md) · [acceptance protocol](acceptance-protocol.md) · [design](design.md) · [independent review](review.md) · [dataset ledger](dataset-ledger.md) · [verification tables](results/) · [full panel runs](runs/)

## Quick start

```python
from apex.comparison import run_qualifying_comparison

result = run_qualifying_comparison(year=2026, event="Azerbaijan Grand Prix", battle="all",
                                   offline=True)
print(result.status)                       # complete | limited | rejected
for b in result.battles:
    print(b.battle, b.title, b.status, [r.code for r in b.reasons])
corners = result.battle("A").tables["corner_summary"]
```

```bash
python -m apex.comparison --year 2025 --event "Japanese Grand Prix"            # all battles
python -m apex.comparison --year 2025 --event "Japanese Grand Prix" --battle B
python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix" --legacy-m04   # M04 replay
```

- **Battles:**
  - `A` is the pole battle (Q3 first against second, on their Q3 laps);
  - `B` is the last driver through Q2 against the first eliminated, on their Q2 laps;
  - `C` is the same boundary in Q1.
- **Status:** each battle ends as `complete`, `limited` (analysed, with a stated limitation) or `rejected` (not analysed, with a specific reason). No other lap or driver is ever substituted.
- **Data:** the backend works from the local FastF1 cache by default and refuses M06's protected sessions before any data request.

## What I verified

| Check | Result |
|---|---|
| M04 regression (legacy mode) | Baku battles A and C reproduce the eight compared published M04 tables to 1e-6, without the saved Baku CSV |
| M03 regression | The three primary Baku battles reproduce exactly: RUS vs LEC 837 ms, COL vs BEA 92 ms, LAW vs BOR 264 ms |
| Panel | Baku 2026 (22 cars) and Suzuka 2025 (20 cars, Q2 red flag): all six battles analysed end to end |
| FIA verification | 13 of 13 sessions compared field by field with the fingerprinted FIA document: 12 agree on every field, Melbourne 2026 differs on three non-participants (FIA used); 78 of 78 deciding laps confirmed by the FIA time of day |
| Sweep | 13 cached sessions (2020 to 2026, 12 circuits), 39 battles: **16 complete, 23 limited, 0 rejected** (before remediation 1, 35 and 3), each with coded reasons ([evidence matrix](results/evidence_matrix.csv)) |
| Parity | A, B and C run alone reproduce the "all" run (8 of 18 tables, statuses, reason codes) |

The 23 limited battles are limited by the data, not the code:
- telemetry gaps above the project's 1.5 s rule (13);
- red-flagged segments (6);
- laps whose reliable telemetry ends before the finish line (3);
- a reference profile that had to be filled (3);
- a circuit for which the provider has no markers (3, Sakhir 2020);
- intermediate tyres (2);
- one yellow flag (1).

Each reason is stated in the battle's header and report.

## Gallery

Every figure below is real FastF1 telemetry from a single lap per driver. It is a development analysis, not an independent validation. In every figure, A is the higher-ranked driver and differences are A minus B. The full sets are in [`runs/`](runs/).

### Baku 2026, pole battle: Russell (Mercedes) against Leclerc (Ferrari), 837 ms, status complete

[![Circuit speed maps for RUS lap 25 and LEC lap 22 at Baku 2026, and their speed difference at shared stations](runs/baku-2026/A/figures/m07_A_01_circuit_speed_maps.png)](runs/baku-2026/A/figures/m07_A_01_circuit_speed_maps.png)

**Circuit speed maps.** Each lap's measured speed, placed by method D on a shared track reference built from nine other teams' laps and resampled on a 5 m station grid, alongside the speed difference wherever both laps have supported samples.
- **Why it matters:** it shows where on the lap the two cars differ in speed.
- **What to notice:** at the other teams' reference deceleration points (the zone entries in `corner_summary.csv`), RUS is faster into the zones containing T2 and T4 to T10, and LEC into T1 and T3. These are discrete zone comparisons, not a continuous reading of the map.
- **What it does not show:** where time was gained. The difference at one station depends on registration, and the reference line is not a measured racing line.

[![Full-lap overlay of speed, speed difference, throttle, brake and gear against station for RUS and LEC](runs/baku-2026/A/figures/m07_A_02_lap_overlay.png)](runs/baku-2026/A/figures/m07_A_02_lap_overlay.png)

**Full-lap overlay.** Speed, speed difference, throttle, brake status and gear against distance along the lap, with the corner zones and official timing lines.
- **Why it matters:** every measured channel sits on one shared axis.
- **What to notice:** the lines break wherever unreliable samples were removed; nothing is drawn across missing data.
- **What it does not show:** a sustained advantage. The large speed-difference spikes sit in braking zones, where a few metres of difference in braking point or in registration produce large speed differences; the figure does not separate the two.

[![Corner atlas page 1: speed, throttle and brake for each zone with reference entry, minimum and exit stations](runs/baku-2026/A/figures/m07_A_03_corner_atlas_p1.png)](runs/baku-2026/A/figures/m07_A_03_corner_atlas_p1.png)

**Corner atlas (page 1 of 2).** One panel per data-defined zone, showing speed, throttle and brake with the other teams' reference entry, minimum and exit stations.
- **Why it matters:** this is the corner-by-corner evidence behind every table.
- **What it does not show:** the minimum-speed station is a speed-profile minimum, not a surveyed apex.

[![Entry, minimum and exit speed differences by zone with method ranges and resolution bands](runs/baku-2026/A/figures/m07_A_04_corner_phase_summary.png)](runs/baku-2026/A/figures/m07_A_04_corner_phase_summary.png)

**Entry, minimum and exit speed by corner.** Each dot is a difference under method D. The bar is the range over four registration methods, and the band is that row's resolution. A dot is filled only when every method agrees and clears the resolution.
- **What to notice:** RUS's lowest sampled speed is higher at T1, T2, T4, T8–T10 and T16; LEC's is higher at T5–T6.
- **What it does not show:** these are two laps, so they say nothing about repeatable traits.

[![Station differences for braking onset, minimum-speed location and full throttle by zone](runs/baku-2026/A/figures/m07_A_05_event_locations.png)](runs/baku-2026/A/figures/m07_A_05_event_locations.png)

**Where events happen.** Braking onset, minimum-speed location and full throttle, A minus B in metres. An order is claimed only when the two sample brackets are disjoint under every method in the same direction.
- **What to notice:** RUS braked about 30 m earlier at T3 and 38 m earlier at T11–T12.
- **What it does not show:** most event locations are unresolved.

[![Official sector gaps and model gap curves for four registration methods](runs/baku-2026/A/figures/m07_A_07_timing.png)](runs/baku-2026/A/figures/m07_A_07_timing.png)

**Official sector gaps (exact) and model gap curves (unresolved).** The left panel is the timing feed's exact gaps: RUS gained 70 ms in S1, 414 ms in S2 and 353 ms in S3. The right panel is each registration method's reconstructed gap along the lap.
- **What it does not show:** any corner's time loss. Between timing lines the curves are model estimates.

[![Data-quality diagnostics: sampling, removed samples, registration spread, reference-profile support and checks](runs/baku-2026/A/figures/m07_A_08_data_quality.png)](runs/baku-2026/A/figures/m07_A_08_data_quality.png)

**Data quality and registration diagnostics.** Sample spacing, where unreliable samples were removed, the spread of stations across the four methods, and the support behind the reference speed profile, with the checks behind the status.

### Suzuka 2025, pole battle: Verstappen (Red Bull) against Norris (McLaren), 12 ms, status limited

[![Circuit speed maps for VER lap 16 and NOR lap 14 at Suzuka 2025](runs/suzuka-2025/A/figures/m07_A_01_circuit_speed_maps.png)](runs/suzuka-2025/A/figures/m07_A_01_circuit_speed_maps.png)

**Circuit speed maps.** This is a different season, circuit, field size (20 cars) and pair of teams, analysed by the same call.
- **Status:** limited, because NOR's lap has a 1.52 s gap between car samples (above the 1.5 s rule). Turn labels come from Suzuka's own circuit markers, and the local yellow-flag check found no flag on either lap.
- **What to notice:** NOR's lowest sampled speed is higher in four of six zones; VER's is higher in the T11 zone (the hairpin).

[![Following straights: speed difference from the reference exit for qualifying zones](runs/suzuka-2025/A/figures/m07_A_06_following_straights.png)](runs/suzuka-2025/A/figures/m07_A_06_following_straights.png)

**Following straights.** The speed difference from each corner's reference exit along the following straight, under method D, with the range across methods.
- **Labels:** each profile label states how many of its check points were unsupported or method-dependent; an exit that cannot be compared reads "exit-unsupported", and fewer than two supported points read "insufficient support".
- **What it does not show:** a carried advantage. These are single-lap observations.

### Portimão 2021, pole battle: Bottas against Hamilton (Mercedes team-mates), 7 ms, status complete

[![Circuit speed maps for BOT lap 18 and HAM lap 19 at Portimão 2021](runs/portimao-2021/A/figures/m07_A_01_circuit_speed_maps.png)](runs/portimao-2021/A/figures/m07_A_01_circuit_speed_maps.png)

**Circuit speed maps, a third season and circuit.** All three Portimão battles are `complete`: FIA-verified classification, confirmed deciding laps, no gap above the rule, markers and a clean flag check.
- **Turn labels:** T1 to T15 come from this circuit's own markers.
- **Colours:** the two laps are team-mates, so the second takes the team's shifted shade.
- **What it does not show:** a 7 ms pole margin is one lap each; no corner time difference is resolved.

### Limited battles show their limitation

[![Las Vegas 2026 battle A timing figure: VER's reliable telemetry ends before the finish line](runs/las-vegas-2026/A/figures/m07_A_07_timing.png)](runs/las-vegas-2026/A/figures/m07_A_07_timing.png)

**Las Vegas 2026, pole battle (Antonelli against Verstappen, 258 ms): partial coverage.** Frozen car-feed frames at and after the finish line were removed from VER's lap 17, so reliable telemetry ends 33 to 40 m before the line, depending on the method. The model curves stop there (hatched); nothing is extrapolated. Before the remediation this battle was rejected outright. It is now `limited` and analysed on the part of the lap that is covered.


[![Suzuka 2025 battle B timing figure, Q2 red-flagged segment](runs/suzuka-2025/B/figures/m07_B_07_timing.png)](runs/suzuka-2025/B/figures/m07_B_07_timing.png)

**Suzuka 2025, Q2 cut (Albon against Gasly, 39 ms).** Q2 was red-flagged and restarted. The backend keeps both laps in Q2 under its documented interruption rule, and marks the battle `limited`, because the two laps may have been run in different track conditions.

[![Baku 2026 battle C overlay, LAW passed yellow-flagged sectors](runs/baku-2026/C/figures/m07_C_02_lap_overlay.png)](runs/baku-2026/C/figures/m07_C_02_lap_overlay.png)

**Baku 2026, Q1 cut (Lawson against Bortoleto, 264 ms).** The race-control sector-flag check (method D stations, widened marshal-sector spans) finds that LAW's lap passed marshal sector 4 under a yellow flag and sector 5 under a double yellow, as M04 found. The battle is `limited`, and the header names the reason.

## What M07 does not claim

- It makes no corner time claims: every zone time difference is an unresolved model estimate.
- It makes no causal claims: driver, car, set-up, tyres and track evolution are not separated.
- It reports no repeatable traits: each battle is one lap per driver.
- It provides no independent validation. M06's R0 question stays open, and its protected sessions stayed closed.
