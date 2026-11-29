# M07 technical report: multi-season qualifying comparison backend

**Related:** [chapter overview](../../../research/m07/README.md) · [figure gallery](README.md) · [acceptance protocol](acceptance-protocol.md) · [design](design.md) · [dataset ledger](dataset-ledger.md) · [verification tables](results/) · [published battle runs](runs/)

## Abstract

M07 combines three earlier methods into one callable backend:

- qualifying-battle discovery (M03);
- two-lap corner analysis (M04);
- telemetry cleaning (M05).

Given a season and a Grand Prix, it identifies the pole battle and both knockout boundaries from the official classification. It verifies that classification field by field against the FIA *Final Qualifying Classification* and confirms the laps that decided each battle. It then compares those laps corner by corner and writes tables, figures, a manifest and a report, ending each battle with a coded status.

I evaluated it on 20 development sessions (2019 to 2026, 60 battles) under a protocol frozen before the evaluation.

- **Original assessment:** 16 of 22 eligible battles complete (72.7 %). It is preserved unchanged.
- **Amendment A1:** under the amended protocol, which separates on-track conditions from evidence failures, 36 of 41 eligible battles are complete across all 20 sessions (87.8 %, below the 90 % target).

No corner-level time difference is resolved, and nothing here is independent validation.

## 1. Problem and scope

A decisive qualifying margin is the difference between two laps, one per driver. A comparison of those laps is defensible only if:

- the official result is right;
- the laps are the ones that set it;
- the telemetry supports each measurement.

Before M07 these checks were separate scripts written for Baku 2026. M07's purpose is to apply them to any supported session, reproducibly, and to say plainly when a battle cannot be compared.

**Battles** (Grand Prix qualifying, session `Q`):

| Battle | Definition |
|---|---|
| A | Q3 rank 1 against Q3 rank 2, on their Q3 laps |
| B | The last driver through Q2 against the first eliminated, on their Q2 laps |
| C | The same boundary in Q1, on their Q1 laps |

Sprint sessions, races, full-grid comparisons and user interfaces are out of scope.

```python
from apex.comparison import run_qualifying_comparison

result = run_qualifying_comparison(year=2024, event="Canadian Grand Prix", battle="all",
                                   offline=True)
result.status                                   # 'complete' | 'limited' | 'rejected'
[(b.battle, b.status, [r.code for r in b.reasons]) for b in result.battles]
result.battle("A").tables["corner_summary"]     # pandas DataFrame
```

## 2. Architecture

`src/apex/comparison/` contains orchestration only. Every analytical method it uses was developed and tested in M03, M04 or M05. Changes to earlier packages are opt-in parameters that keep their old defaults; legacy mode (§6.1) shows that the published paths are unchanged.

| Step | Module | Method reused |
|---|---|---|
| Dataset firewall, session load, team colours, weather | `fastf1_adapter.py` (the only FastF1 import) | `apex.validation.catalogue.session_role` |
| Battles and deciding laps | `discovery.py` | `apex.qualifying`: classification, knockout rules, deletion matching, validity audit |
| FIA verification | `fia.py` | `apex.qualifying.fia_document` |
| Cleaning before registration | `laps.py` | M05 frozen-frame rule |
| Calibration and circuit reference | `calibration.py` | M04 `select_calibration`, `build_circuit`; M06 seed rule |
| Pair analysis, corner and straight tables | `analysis.py` | M04 `analyse_pair`; M05 gap-aware descriptors |
| Context: red flags, yellow-flag regions, conditions | `context.py` | new in M07 |
| Status, outputs, report, figures | `engine.py`, `outputs.py`, `report.py`, `figures.py` | `apex.corners.style` |

## 3. Official result and deciding laps

### 3.1 Classification and FIA verification

The official times come from the classification FastF1 provides. For every session, `apex.comparison.fia` compares that classification with the FIA *Final Qualifying Classification*, entry by entry:

- whether each driver is listed on both records;
- driver identity (the FastF1 surname in the printed name);
- position;
- Q1, Q2 and Q3 times to the millisecond.

It then re-derives each knockout boundary and each identical-time order from the FIA times and times of day alone. Where the two records differ, the FIA document is used (the M03 rule). A session without a verified document is `limited`.

The FIA documents are located, fingerprinted (SHA-256) and transcribed by `scripts/m07_fia_fetch.py`. The [registry](../../../data/reference/fia/sources.csv) holds links and hashes only; the PDFs and transcriptions stay local under the FIA's terms ([registry notes](../../../data/reference/fia/m07-registry.md)). Two sheets, Zandvoort 2023 and Hockenheim 2019, have no text layer. I transcribed them by hand from the rendered pages, and they are labelled as manual transcriptions.

### 3.2 Identical times

Identical times are ordered by who set the time first. The 2024 F1 Sporting Regulations (Issue 4) state this in Art. 39.4(a)(iv): "If two (2) or more drivers set identical times during Q1, Q2 or Q3 [...] priority will be given to the one who set it first". The 2026 regulations state it in Art. B2.4.3(a)(iv). The record for any other season says that its own article was not checked.

### 3.3 Car numbers

Race-control messages, FIA sheets and FastF1 can print a car number with a leading zero or as a float (`CAR 04`, `4.0`). Every join, table and export uses the official number (`4`), and the printed form is kept in `driver_number_raw`. Lap numbers and driver codes never pass through this normalisation.

### 3.4 Deciding-lap evidence

The deciding lap is the lap M03 matched to the official time to the millisecond. No other lap or driver is ever substituted.

| Outcome | When |
|---|---|
| **Rejected** | The lap is unmatched or ambiguous |
| | It is flagged deleted on consistent evidence |
| | A contradictory race-control deletion touches it, or any other lap carrying the same official time, so its validity is unresolved |
| | Its end disagrees with the official time of day |
| | Its segment disagrees with FastF1's own segment split, or it started before its segment |
| | It overlaps a red-flag suspension (a suspension without a restart is open-ended) |
| | Its lap time or sector times disagree with the official time, or a timing event is missing |
| **Limited** | FastF1's segment split is unavailable for the lap |
| | A faster lap by the same driver is not flagged deleted |
| | Another contradictory deletion names a battle driver in the battle segment |

A deletion is published after its lap. So a deletion published before the driver's earliest lap of the battle segment cannot concern a lap of it, and is ignored. That earliest start must be established: if a candidate lap's start time is unknown, publication order is unknown and the deletion is not ignored.

### 3.5 Red-flag interruptions

A red flag suspends the running segment, and the next start resumes the same segment. Every other sequence of session-status events is rejected. Each suspension records its restart time.

## 4. Telemetry and corners

- **Cleaning:** every lap loses its unreliable car samples before registration: the M04 stale-sample rules plus the M05 frozen-frame rule, repeated until nothing more is flagged. Removed samples are never bridged.
- **Calibration:** for each battle, alignment-eligible laps from teams other than the two compared, with the M06 seed rule. A reference whose length differs from the median calibration path by more than 2 % is rejected (`reference_divergent`).
- **Reference profile:** never interpolated across removed samples. Where fewer than 3 laps support part of it, the battle is `limited`.
- **Registration:** methods B, C, D and E-path, with D primary. A lap whose reliable telemetry ends before the line is analysed where it is covered; the missing section has no model times and nothing is extrapolated (`partial_coverage`).

**Single-lap verdicts.** A verdict needs all four registration methods.

| Quantity | Rule |
|---|---|
| Speeds | "A higher" or "B higher" only if every method is supported, all agree in sign and the smallest difference is at least the resolution: 2 km/h, plus both laps' between-sample indicators for the minimum speed |
| Speeds read at a station | Two time-adjacent retained samples with nothing removed between them, at most 0.6 s apart |
| Event locations | An order only if the two brackets are disjoint under every method in the same direction |
| Gear and brake duration | Every method must agree |

**Timing.** The exact differences are the official sector and lap gaps, $\Delta T = T_A - T_B$ (positive: A slower). Between timing lines, a zone time difference is a model estimate, $\delta t \approx \delta\sigma / v$. It is always reported as unresolved, with its range across methods. The only error evidence available comes from withheld timing lines one at a time, and that establishes neither the error at corner boundaries nor its covariance.

## 5. Status: evidence and context in separate layers

| Layer | Question | Downgrades a battle? | Codes |
|---|---|---|---|
| 1. Execution | Did the analysis run? | Yes | `analysis_error`, `discovery_error`, `output_error`, `internal_inconsistency` |
| 2. Official validity | FIA-verified result and valid deciding laps? | Yes | §3.4; `fia_unverified` |
| 3. Telemetry | Gaps up to 1.5 s, full coverage, enough calibration? | Yes | `telemetry_gaps`, `partial_coverage`, `reference_profile_filled`, `reference_divergent` |
| 4. Corner interpretability | Is a zone like-for-like? | No | `flag_context` column in the corner tables; hatched zones in the figures |
| 5. Context | What happened around the laps? | No | `red_flag_context`, `red_flag_interrupted_attempt`, `yellow_flag_regions`, `wet_conditions`, `tyre_compounds_differ` |

**Red flags.** `context_timeline.csv` records, for each suspension:

- whether each deciding lap was completed before the flag, after the restart, or across the suspension (the last is rejected in layer 2);
- the lap each driver had in progress when the flag was shown;
- how many laps each driver started after the restart.

No claim is made about what an interrupted lap would have achieved.

**Yellow flags.** Exposure is judged locally, from the race-control sector messages and the time each lap passed each marshal sector. A sector spanning the finish line is checked on both passages. `flag_regions.csv` lists the zones a flagged sector overlaps. Those zones are marked in the corner tables and hatched in every figure; the other zones and the official result are unaffected.

**Weather.** `conditions.csv` gives each lap's compound, tyre age and the weather feed during the lap. Unknown rainfall stays unknown, and a missing compound is not evidence of a difference.

Every figure header states the status and its limiting codes, followed by a context line with every context note.

## 6. Regression against M03 and M04

### 6.1 Legacy mode reproduces the published record

`legacy_m04=True` runs the published M04 path, and is refused for any session other than Baku 2026. The legacy regression test runs battles A and C in this mode. Eight published tables match to 1e-6:

- zones;
- official sectors (exactly);
- checkpoints;
- zone deltas and their summary;
- event comparison;
- sampling;
- every published descriptor column of method D.

The calibration counts, reference length and both timing-line stations match to 1e-9.

The integrated discovery reproduces M03's three primary Baku battles exactly:

| Battle | Drivers | Margin |
|---|---|---|
| A | RUS vs LEC | 837 ms |
| B | COL vs BEA | 92 ms |
| C | LAW vs BOR | 264 ms |

### 6.2 Default mode differs from M04 for documented reasons

The full table is [`results/baku_default_vs_m04.csv`](results/baku_default_vs_m04.csv). A change counts as material above 0.5 m, 0.5 km/h or 1 ms.

| Quantity (battle A, method D) | Material changes | Largest change | Cause |
|---|---|---|---|
| Lowest sampled speed | 0 of 20 | 0 | Unchanged: a measured sample |
| Minimum-speed location | 0 of 20 | 0.07 m | Registering cleaned laps |
| Braking onset | 2 of 20 | 33.8 m | Two brackets widened by the gap-aware rule |
| Full throttle, pickup | 2 and 3 of 18 | 41 m, 80 m | Widened brackets |
| Reference entry and exit | 8 and 3 of 10 zones | 3.7 m, 2.6 m | Gap-aware calibration events |
| Zone boundaries | 2 of 10 | 135 m | A boundary on a flat-out section moved with the gap-aware profile |
| Zone time, method D | 4 of 10 | 75 ms | The moved boundary |
| Official sector gaps | 0 | 0 | Unchanged |

## 7. Data

Twenty Grand Prix qualifying sessions, FastF1 only, all development data. Each passed the dataset firewall, which refuses reserved and sealed validation sessions before any request.

| Season | Sessions | Role |
|---|---|---|
| 2019 | Hockenheim | Prospective |
| 2020 | Sochi (Q2 red flag), Sakhir (outer layout) | Original |
| 2021 | Portimão, Sochi (intermediates) | Original |
| 2022 | Le Castellet | Original |
| 2023 | Zandvoort (wet and drying), Spielberg (track-limit deletions) | Prospective |
| 2024 | Montréal (Q3 tie), Silverstone (changing weather), Abu Dhabi (night), Shanghai (sprint weekend) | Prospective |
| 2025 | Suzuka (Q2 red flag), Jeddah (Q3 red flag) | Original |
| 2026 | Melbourne (two red flags), Baku, Montréal, Marina Bay, Mexico City (Q1 red flag), Las Vegas | Original |

The prospective sessions were recorded in the [dataset ledger](dataset-ledger.md), with their purpose, before they were downloaded and after amendment A1 was written.

**FIA verification, all 20 sessions.** 

| Session | FIA document (local publication time) | Transcription | Fields compared | Boundary checks | Outcome |
|---|---|---|---|---|---|
| 2019 Hockenheim | Doc 40, 27 July 2019 19:25 | hand (image-only sheet) | 120 | 5 | every field agrees; 1 driver not classified |
| 2020 Sochi | Doc 36, 26 September 2020 19:25 | text layer | 120 | 5 | every field agrees |
| 2020 Sakhir | Doc 24, 06 December 2020 00:15 | text layer | 120 | 5 | every field agrees |
| 2021 Portimão | Doc 30, 01 May 2021 19:58 | text layer | 120 | 5 | every field agrees |
| 2021 Sochi | Doc 36, 25 September 2021 20:02 | text layer | 120 | 5 | every field agrees |
| 2022 Le Castellet | Doc 38, 23 July 2022 20:00 | text layer | 120 | 6 | every field agrees; 1 identical-time order confirmed |
| 2023 Spielberg | Doc 28, 30 June 2023 20:40 | text layer | 120 | 6 | every field agrees; 1 identical-time order confirmed |
| 2023 Zandvoort | Doc 48, 26 August 2023 19:15 | hand (image-only sheet) | 120 | 5 | every field agrees |
| 2024 Yas Island | Doc 39, 07 December 2024 22:05 | text layer | 120 | 5 | every field agrees |
| 2024 Silverstone | Doc 37, 06 July 2024 18:55 | text layer | 120 | 5 | every field agrees |
| 2024 Montréal | Doc 37, 08 June 2024 19:25 | text layer | 120 | 6 | every field agrees; 1 identical-time order confirmed |
| 2024 Shanghai | Doc 53, 20 April 2024 21:25 | text layer | 120 | 5 | every field agrees |
| 2025 Suzuka | Doc 40, 05 April 2025 18:35 | text layer | 120 | 5 | every field agrees |
| 2025 Jeddah | Doc 34, 19 April 2025 23:35 | text layer | 120 | 5 | every field agrees |
| 2026 Melbourne | Doc 48, 07 March 2026 20:42 | text layer | 117 | 5 | 3 fields differ (FastF1 lists 22 drivers, the FIA 19); FIA used |
| 2026 Baku | Doc 51, 25 September 2026 19:55 | text layer | 132 | 5 | every field agrees |
| 2026 Montréal | Doc 83, 23 May 2026 19:38 | text layer | 132 | 5 | every field agrees |
| 2026 Las Vegas | Doc 48, 20 November 2026 23:40 | text layer | 132 | 5 | every field agrees; 1 driver not classified |
| 2026 Mexico City | Doc 59, 31 October 2026 19:10 | text layer | 132 | 6 | every field agrees; 1 identical-time order confirmed; 1 driver not classified |
| 2026 Marina Bay | Doc 74, 11 October 2026 02:55 | text layer | 132 | 5 | every field agrees; 1 driver not classified |

## 8. Acceptance

### 8.1 Protocol

The [acceptance protocol](acceptance-protocol.md) was frozen before the original evaluation. It defines eligibility from the inputs, not from the comparison:

- **E1:** an FIA-verified result;
- **E2:** valid deciding laps;
- **E3:** adequate telemetry;
- **E4:** markers and race control.

The primary figure is the share of eligible battles that are complete. The target is 90 %, with zero unexplained failures.

**Amendment A1** separates on-track conditions from evidence failures (§5). It was written before the seven prospective sessions were opened. It changes no eligibility condition, threshold or target, and it does not suppress any warning.

### 8.2 Original assessment (historical record)

13 sessions, 39 battles, original rules. The record is preserved in [`results/acceptance_figures_original.json`](results/acceptance_figures_original.json) and [`results/evidence_matrix_original.csv`](results/evidence_matrix_original.csv).

| Figure | Value |
|---|---|
| Battles complete / limited / rejected | 16 / 23 / 0 |
| Eligible (E1 to E4) | 22 |
| **Complete among eligible** | **16 of 22 = 72.7 %** |
| Unexplained failures | 0 |

Under those rules six eligible battles were limited by conditions alone:

- red-flagged segments: Suzuka 2025 B, Mexico City 2026 C, Sochi 2020 B;
- a yellow flag: Baku 2026 C;
- intermediates: Sochi 2021 B and C.

The target was not met.

### 8.3 Amended assessment

[![Status of every battle under the original rules and under amendment A1](figures/m07_acceptance_matrix.png)](figures/m07_acceptance_matrix.png)

*Figure 1. Status of every battle (C complete, L limited, R rejected). Hatched battles are ineligible under E1 to E4. Development data, one lap per driver per battle.*

| Figure | Original 13, under A1 (retrospective) | Prospective 7 | All 20 (decision figure) |
|---|---|---|---|
| Battles complete / limited / rejected | 21 / 18 / 0 | 15 / 3 / 3 | 36 / 21 / 3 |
| FIA-verified classification (E1) | 39 of 39 | 21 of 21 | 60 of 60 |
| Eligible (E1 to E4) | 22 | 19 | 41 |
| Ineligible: telemetry (E3) / metadata (E4) | 14 / 3 | 2 / 0 | 16 / 3 |
| **Complete among eligible** | 21 of 22 = 95.5 % | 15 of 19 = 78.9 % | **36 of 41 = 87.8 %** |
| Unexplained failures | 0 | 0 | 0 |

The evidence for every battle is in [`results/evidence_matrix.csv`](results/evidence_matrix.csv), and the figures are in [`results/acceptance_figures.json`](results/acceptance_figures.json). The change of each original battle is in [`results/before_after.csv`](results/before_after.csv).

**What the progression establishes.** The reported complete share changed from **72.7 % (16/22, original rules on 13 sessions)** to **87.8 % (36/41, Amendment A1 on 20 sessions)**, a **15.1 percentage-point descriptive increase**. These figures use different interpretation rules and session sets, so they cannot isolate a software-performance improvement. The comparable *same-session, retrospective* assessment changes from **72.7 % to 95.5 % (21/22)**, a **22.8-point change** driven by distinguishing race-control and weather context from material evidence failures. The **78.9 % (15/19)** result on seven prospective sessions is a more independent test of that rule and shows the remaining weaknesses. These figures measure the proportion of eligible battles assigned a complete comparison, **not the accuracy of corner-level time estimates**.

**Outcome.** The decision rule applies to all 20 sessions together. At 87.8 %, below the 90 % target, M07 does not meet its acceptance benchmark under its own protocol.

- **Retrospective (95.5 %):** the conditions of the original sessions were known when the amendment was written, so this figure is reported for comparison only.
- **Prospective (78.9 %):** this is the fairer test, and it is the lowest of the three figures.

**No warning was suppressed.** Across the 60 battles, the context notes record:

- red-flag timelines in 10 battles (two suspensions at Zandvoort 2023 A), each with the laps in progress when the flag came;
- wet conditions in 4;
- yellow-flag regions in 1.

No deciding lap overlapped a suspension.

### 8.4 Why eligible battles are not complete

| Battle | Drivers | Margin | Status | Cause |
|---|---|---|---|---|
| Hockenheim 2019 A | HAM vs VER | 346 ms | rejected | The circuit reference failed its length check (5,068.8 m against 4,533.9 m) |
| Hockenheim 2019 B | PER vs GIO | 10 ms | rejected | The same check (5,175.7 m) |
| Hockenheim 2019 C | KVY vs NOR | 55 ms | rejected | The same check (5,005.5 m) |
| Spielberg 2023 B | ALB vs RUS | 41 ms | limited | An unmatched race-control deletion, "CAR 23 (ALB) LAP DELETED - TRACK LIMITS AT TURN 10 (NEXT LAP PIT)", cannot be tied to a lap, so it may concern the battle segment |
| Sochi 2021 B | SAI vs VET | 52 ms | limited | In the wet session, 15 of 1,166 reference-profile points in Z1 had fewer than 3 supporting laps and were filled |

All five have a stated cause; none is an unexplained failure.

**Hockenheim 2019: diagnosis.** The reference measured 5,005 to 5,176 m against a median calibration path of 4,534 m (ratio 1.10 to 1.14; tolerance 2 %).

- **Raw data:** car speed and position agree. Over eight of the fastest laps, the speed-integrated distance divided by the position path length is 1.000 to 1.012, and a 2024 control session gives 1.001 to 1.010.
- **The faulty laps:** two calibration laps, KUB lap 10 and HUL lap 5, each contain three position samples 265 to 340 m from the reference, 78 to 369 m after the line. Their lap times, track status and accuracy flags are otherwise normal.
- **Mechanism:** the reference builder pools and smooths the calibration laps, and the spikes pull it outward on every refinement. On the battle A calibration set it grows from 4,568 m (the seed lap) to 5,068.8 m.
- **Causal check:** with those two laps removed, the same build gives 4,573.1 m (ratio 1.0086), against Hockenheim's published 4.574 km.

The rejection is the designed outcome: no corner comparison is made on a distorted reference. I did not change the pipeline after seeing this prospective result. A position-spike screen for calibration laps is an open item that needs evaluation on fresh sessions.

## 9. The Canada 2024 tie

| | Russell (Mercedes) | Verstappen (Red Bull Racing) |
|---|---|---|
| Q3 lap | 22 | 26 |
| Official time | 1:12.000 | 1:12.000 |
| Lap ends (UTC) | 20:53:17.866 | 21:00:25.867 |
| FIA time of day (UTC) | 20:53:17 | 21:00:25 |
| Sectors (ms) | 20,123 / 22,726 / 29,151 | 19,987 / 22,915 / 29,098 |
| Compound, tyre age | Soft, 5 laps | Soft, 2 laps |
| Classified | **1** | 2 |

- **Ranking:** both laps are exactly 72,000 ms. Russell set his time 7 min 8 s earlier, so he ranks first under Art. 39.4(a)(iv).
- **Verstappen's lap:** it started before Q3 ended and finished under the chequered flag.
- **FIA evidence:** the FIA classification (Doc 37, published 8 June 2024, 19:25 local) agrees on all 120 compared fields and on the tie order.
- **Determinism:** the ranking uses the set times only. It gives the same order for either input row order and never consults the starting grid.
- **The comparison:** the battle is complete. The equal lap times hide different sector splits: Verstappen was 136 ms faster in S1, Russell 189 ms faster in S2 and Verstappen 53 ms faster in S3. The corner tables show where the speeds differ, but no zone time difference is resolved.

## 10. Context in practice

The context notes over the 60 battles:

| Note | Battles | Example |
|---|---|---|
| `red_flag_context` with `red_flag_interrupted_attempt` | 10 | Shanghai 2024 B: Q2 red flag at 07:33:16 UTC with Bottas and Stroll both on lap 9; restart at 07:45:00; both deciding laps (lap 11) completed after the restart; Bottas started 2 laps after it and Stroll 3 |
| `wet_conditions` | 4 | Zandvoort 2023 B: Sargeant (lap 23) and Stroll (lap 20) both on intermediates, no rainfall reported during either lap; complete |
| `yellow_flag_regions` | 1 | Baku 2026 C: Lawson's lap passed marshal sector 4 under a yellow and sector 5 under a double yellow; zones Z2 and Z3 (T2, T3) are marked, the other eight zones are not |

The context is in the battle report, in `context_timeline.csv`, `conditions.csv` and `flag_regions.csv`, in the `flag_context` column of the corner tables, and in every figure header. Flagged zones are hatched in the lap figures and outlined on the maps.

## 11. What the panel battles show

**These are observations about two laps each.** They do not separate driver, car, set-up, tyres or track evolution, and no corner time difference is resolved.

**Baku 2026, battle A** (RUS 1:42.526 against LEC 1:43.363, Q3):
- **Official sector gaps:** −70 ms (S1), −414 ms (S2), −353 ms (S3).
- **Lowest sampled speed:** RUS's is higher at T1, T2, T4 and T8–T10 (+3 to +5 km/h) and at T16 (+9 km/h); LEC's is higher at T5–T6 (−6 km/h). At T16, RUS was in 3rd gear and LEC in 2nd, the pattern M05 found on every lap of both drivers.
- **Braking:** RUS braked earlier at T3 and T11–T12, by 30 m and 38 m, disjoint under all four methods.

**Suzuka 2025, battle A** (VER 1:26.983 against NOR 1:26.995, Q3):
- **Official sector gaps:** NOR was faster in S1 (+29 ms) and S2 (+54 ms); VER was faster in S3 (−95 ms).
- **Lowest sampled speed:** NOR's is higher in four of six zones (3 to 8 km/h). VER's is higher in the zone containing the hairpin (+3 km/h).

The battle reports in [`runs/`](runs/) list every quantity that clears the rules, with its kind and its range across methods.

## 12. Verification

| Check | Result |
|---|---|
| Unit and integration tests | 539 passed, 0 failed (9 min 15 s, including the cache-dependent regressions) |
| Ruff | clean |
| M03 and M04 regression | §6.1, in the test suite (needs the local cache; skipped in CI) |
| M05 correction behaviour | The frozen-frame, gap-aware and cleaned-registration tests of the earlier packages pass unchanged |
| FIA | 20 of 20 sessions verified; `--check` re-hashes every PDF and re-parses every text-layer sheet |
| Car numbers | 16,461 values in 410 tables and JSON files, none non-canonical; 272 raw forms kept in `driver_number_raw` |
| Parity | Baku 2026 and Suzuka 2025, six battles run alone: statuses, reason codes and eight tables identical to the all-battle run |
| Figures against tables | Headers, flagged zones, sector gaps and zone lists agree with the tables (§12) |

**Independent code review.** The rule changes of this chapter were reviewed by an independent read-only code review. It ran the code and reported failing inputs. Each reported defect was reproduced, given a regression test that failed before the correction, and corrected. The corrections were then confirmed by the same review. The regression tests live in `tests/comparison/test_cmp_battle.py` and `tests/comparison/test_cmp_fia.py`.

**Figures checked against the tables.** For the published runs I compared the figures with their tables: status and limitation codes in the header, flagged zones against `flag_regions.csv`, sector gaps against `official_sectors.csv`, and the zone list against `zones.csv`.

## 13. Outputs and reproducibility

**Output layout** (`outputs/generated/m07/<year>/<event>/`):
- `session.json`, `report.md`, `battles.csv`, `selected_laps.csv`, the lap validity audit, deletions, the lap-cleaning audit, calibration eligibility, the FIA verification table and summary;
- `manifest.json`, recording the request, git commit and dirty flag, package versions, the SHA-256 of every output and an inventory of the session's FastF1 cache folder;
- one folder per battle with `battle.json`, `report.md`, the tables (including `context_timeline.csv`, `conditions.csv` and `flag_regions.csv` where they apply) and `figures/`.

The published folders in [`runs/`](runs/) are snapshots selected by `python scripts/m07_verification.py publish`: Baku 2026, Suzuka 2025, Portimão 2021, Las Vegas 2026, Montréal 2024 and Shanghai 2024.

```bash
python -m apex.comparison --year 2024 --event "Canadian Grand Prix"     # one session
python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix" --legacy-m04 --no-figures
python scripts/m07_fia_fetch.py --check        # re-hash PDFs, re-parse text-layer sheets
python scripts/m07_verification.py sweep       # all 20 sessions, offline cache
python scripts/m07_verification.py matrix      # evidence matrix and acceptance figures
python scripts/m07_verification.py parity      # exits non-zero on any difference
python scripts/m07_verification.py compare-m04
python scripts/m07_verification.py publish     # copy the run snapshots into docs/
python scripts/m07_acceptance_figure.py        # Figure 1
```

## 14. Milestone closure and acceptance determination

I close **M07 as an implemented, verified software and engineering milestone**, while recording **research acceptance: not met**. The research decision rule requires at least 90 % of eligible battles to be complete and zero unexplained failures. The final A1 decision assessment covers 20 development sessions, **36/41 eligible battles complete (87.8 %)** and zero unexplained failures. Consequently, M07 does **not** satisfy the pre-specified research completion criterion. Closure means the bounded investigation and implementation are documented, not that the failed research threshold has been waived or passed.

The original frozen assessment remains **16/22 (72.7 %)**. Applying A1 to those *same* sessions gives **21/22 (95.5 %)**, a retrospective comparison affected by known conditions. Seven sessions opened after the amendment was written give **15/19 (78.9 %)**, the stronger prospective check. Across all 20 sessions, the **15.1 percentage-point difference** between the historical and final percentages is descriptive, **not a like-for-like estimate of performance improvement**. The status records, original tables, code-review confirmation and reproducible verification commands remain available.

**Deferred, not silently resolved:** calibration position-feed spikes causing Hockenheim 2019 rejection, the unmatched Spielberg 2023 deletion, wet-reference support at Sochi 2021 and unresolved corner-time attribution. Any improved calibration-screening algorithm requires separate acceptance criteria and evidence from previously unopened sessions. No protected independent-validation set was opened for M07.

## 15. Limitations

**Scientific limits:**
- One lap per driver; these are observations, not traits.
- Brake is an on/off status, and throttle is the pedal channel.
- Stations are registration estimates, and the four methods are related.
- The reference line is not a measured racing line, and the minimum-speed location is not a surveyed apex.
- No corner time difference is resolved, and no claim about cause or skill is made.

**Limits of the backend:**
- **Reference robustness:** position-feed spikes in calibration laps can distort the reference (Hockenheim 2019). The length check rejects the result, but there is no outlier screen.
- **Partial coverage:** a lap whose reliable telemetry ends before the line is analysed only where it is covered.
- **Circuit markers:** the provider has none for Sakhir 2020 (outer layout), so those zones carry no turn numbers.
- **Alignment priors:** the car-feed lag (0.09 s), position jitter (0.033 s) and `lam_c` (1e7) are global settings, not fitted per circuit.
- **FIA documents:** the parser reads the 2020 to 2026 sheet layout and refuses others. Image-only sheets need a hand transcription.
- **Regulations:** the identical-times article was read for 2024 and 2026 only.
- **Formats:** 20-, 22- and 24-car knockout fields from 2006, excluding 2016 rounds 1 and 2.
- **Thresholds:** the 2 % reference tolerance, 1.5 s gap rule and calibration preferences are engineering choices, recorded with every run.
