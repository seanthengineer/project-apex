# M07: Multi-season qualifying comparison backend, figure gallery

The backend takes a season and a Grand Prix and returns the three decisive qualifying battles:

- the pole battle;
- the last driver through Q2 against the first eliminated;
- the same boundary in Q1.

Each classification is verified against the FIA *Final Qualifying Classification*, and the deciding laps are compared corner by corner. Each battle ends with a coded status.

This page shows representative figures from the published runs. The method and results are in the [chapter overview](../../../research/m07/README.md) and the [technical report](report.md).

**Read next:** [technical report](report.md) · [acceptance protocol](acceptance-protocol.md) · [design](design.md) · [dataset ledger](dataset-ledger.md) · [verification tables](results/) · [published runs](runs/)

## Quick start

```python
from apex.comparison import run_qualifying_comparison

result = run_qualifying_comparison(year=2024, event="Canadian Grand Prix", battle="all",
                                   offline=True)
print(result.status)                       # complete | limited | rejected
for b in result.battles:
    print(b.battle, b.title, b.status, [r.code for r in b.reasons])
corners = result.battle("A").tables["corner_summary"]
```

```bash
python -m apex.comparison --year 2024 --event "Canadian Grand Prix"            # all battles
python -m apex.comparison --year 2025 --event "Japanese Grand Prix" --battle B
python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix" --legacy-m04   # M04 replay
```

## Acceptance across 20 sessions

[![Status of every battle under the original rules and under amendment A1, with eligibility marked](figures/m07_acceptance_matrix.png)](figures/m07_acceptance_matrix.png)

**Every battle, under both rule sets.** The original assessment of 13 sessions (16 of 22 eligible battles complete, 72.7 %) is preserved on the left. Amendment A1, which treats red flags, yellow flags and weather as context, is applied on the right to the same sessions and to seven prospective sessions. Hatched battles fail an eligibility condition and are reported outside the primary figure. Under A1, 36 of 41 eligible battles are complete across all 20 sessions (87.8 %, below the 90 % target); in the seven prospective sessions alone, 15 of 19.

## How to read the figures

- **Data:** every figure is real FastF1 telemetry from one lap per driver. It is a development analysis, not independent validation.
- **Roles:** A is the higher-ranked driver, and differences are A minus B.
- **Header:** the status line names any limitation; the amber line beneath it states every context note.
- **Flags:** zones that a flagged marshal sector overlaps are hatched and labelled "flag".
- **Gaps:** lines break where unreliable samples were removed; nothing is drawn across missing data.

## Montréal 2024, pole battle: a tie on 1:12.000

[![Circuit speed maps for Russell lap 22 and Verstappen lap 26 at Montréal 2024, and their speed difference at shared stations](runs/montreal-2024/A/figures/m07_A_01_circuit_speed_maps.png)](runs/montreal-2024/A/figures/m07_A_01_circuit_speed_maps.png)

**Circuit speed maps.** Russell (Mercedes, lap 22) and Verstappen (Red Bull Racing, lap 26) both set 1:12.000. Russell set his 7 min 8 s earlier and is classified first (2024 Sporting Regulations, Art. 39.4(a)(iv)); the FIA classification agrees.
- **Why it matters:** an exact tie in lap time is not a tie in how the lap was driven.
- **What to notice:** the official sectors show Verstappen 136 ms faster in S1 and Russell 189 ms faster in S2.
- **What it does not show:** where either driver gained time. The speed difference at a shared station depends on registration.

[![Official sector gaps and model gap curves for the Montréal 2024 pole battle](runs/montreal-2024/A/figures/m07_A_07_timing.png)](runs/montreal-2024/A/figures/m07_A_07_timing.png)

**Official sector gaps (exact) and model gap curves (unresolved).** The left panel is exact timing; the right panel shows each registration method's reconstructed gap. Between timing lines the curves are model estimates, so no corner's share of the gap is claimed.

## Baku 2026, Q1 cut: a yellow flag as context

[![Full-lap overlay for Lawson lap 9 and Bortoleto lap 5 at Baku 2026 with zones Z2 and Z3 hatched for a yellow flag](runs/baku-2026/C/figures/m07_C_02_lap_overlay.png)](runs/baku-2026/C/figures/m07_C_02_lap_overlay.png)

**Full-lap overlay.** Lawson's lap passed marshal sector 4 under a yellow flag and sector 5 under a double yellow. Those sectors overlap zones Z2 and Z3, which are hatched here and marked in the corner tables. Comparisons in those two zones are not like-for-like. The other eight zones and the official result are unaffected, and the battle is complete.

[![Corner atlas page 1 for Baku 2026 battle C with the flagged zones labelled](runs/baku-2026/C/figures/m07_C_03_corner_atlas_p1.png)](runs/baku-2026/C/figures/m07_C_03_corner_atlas_p1.png)

**Corner atlas (page 1 of 2).** Each panel is one zone: speed above, throttle and brake below, with the other teams' reference entry, minimum and exit stations. Flagged panels say which sector and flag affected them.

## Shanghai 2024, Q2 cut: a red flag as context

[![Official timing and model gap curves for Bottas lap 11 and Stroll lap 11 at Shanghai 2024; the header states the Q2 red flag timeline](runs/shanghai-2024/B/figures/m07_B_07_timing.png)](runs/shanghai-2024/B/figures/m07_B_07_timing.png)

**Bottas (lap 11, 1:34.769) against Stroll (lap 11, 1:34.838), 69 ms.** Q2 was red-flagged at 07:33:16 UTC, while both drivers were on lap 9, and restarted at 07:45:00. Both deciding laps were completed after the restart, so the red flag is context, stated in the header and in `context_timeline.csv`. The record does not say what the interrupted laps would have achieved. The battle is complete.

## Baku 2026, pole battle: the full figure set

[![Circuit speed maps for RUS lap 25 and LEC lap 22 at Baku 2026, and their speed difference](runs/baku-2026/A/figures/m07_A_01_circuit_speed_maps.png)](runs/baku-2026/A/figures/m07_A_01_circuit_speed_maps.png)

**Circuit speed maps, Russell (Mercedes) against Leclerc (Ferrari), 837 ms.** Each lap's measured speed is placed by method D on a shared track reference built from other teams' laps.
- **What to notice:** at the other teams' reference deceleration points, Russell is faster into the zones containing T2 and T4 to T10, and Leclerc into T1 and T3.
- **What it does not show:** where time was gained.

[![Entry, minimum and exit speed differences by zone with method ranges and resolution bands](runs/baku-2026/A/figures/m07_A_04_corner_phase_summary.png)](runs/baku-2026/A/figures/m07_A_04_corner_phase_summary.png)

**Entry, minimum and exit speed by corner.** Each dot is the method D difference, the bar spans the four registration methods, and the band is that row's resolution. A dot is filled only when every method agrees and clears the resolution.
- **What to notice:** Russell's lowest sampled speed is higher at T1, T2, T4, T8–T10 and T16; Leclerc's is higher at T5–T6.

[![Station differences for braking onset, minimum-speed location and full throttle by zone](runs/baku-2026/A/figures/m07_A_05_event_locations.png)](runs/baku-2026/A/figures/m07_A_05_event_locations.png)

**Where events happen.** An order is claimed only when the two sample brackets are disjoint under every method in the same direction. Russell braked about 30 m earlier at T3 and 38 m earlier at T11–T12; most event locations are unresolved.

[![Data-quality diagnostics: sampling, removed samples, registration spread, reference-profile support and checks](runs/baku-2026/A/figures/m07_A_08_data_quality.png)](runs/baku-2026/A/figures/m07_A_08_data_quality.png)

**Data quality and registration diagnostics.** This shows:
- the spacing between samples;
- where unreliable samples were removed;
- how far the four methods' stations spread;
- the support behind the reference speed profile, with the checks behind the status.

## Other seasons and circuits

[![Circuit speed maps for Bottas lap 18 and Hamilton lap 19 at Portimão 2021](runs/portimao-2021/A/figures/m07_A_01_circuit_speed_maps.png)](runs/portimao-2021/A/figures/m07_A_01_circuit_speed_maps.png)

**Portimão 2021, pole battle (Bottas against Hamilton, team-mates, 7 ms).** All three Portimão battles are complete. The team-mates are told apart by a shifted shade and a dashed line.

[![Following straights: speed difference from the reference exit at Suzuka 2025](runs/suzuka-2025/A/figures/m07_A_06_following_straights.png)](runs/suzuka-2025/A/figures/m07_A_06_following_straights.png)

**Suzuka 2025, pole battle (Verstappen against Norris, 12 ms), following straights.** The battle is limited because Norris's lap has a 1.52 s gap between car samples, above the 1.5 s rule. Each profile label states how many of its check points were unsupported.

[![Las Vegas 2026 battle A timing figure: Verstappen's reliable telemetry ends before the finish line](runs/las-vegas-2026/A/figures/m07_A_07_timing.png)](runs/las-vegas-2026/A/figures/m07_A_07_timing.png)

**Las Vegas 2026, pole battle: partial coverage.** Frozen car-feed frames at and after the finish line were removed from Verstappen's lap 17. His reliable telemetry therefore ends 33 to 40 m before the line, depending on the method. The model curves stop there (hatched), and nothing is extrapolated.

## What M07 does not claim

- **No corner time claims:** every zone time difference is an unresolved model estimate.
- **No causal claims:** driver, car, set-up, tyres and track evolution are not separated.
- **No repeatable traits:** each battle is one lap per driver.
- **No independent validation:** the protected validation sessions stayed closed.
