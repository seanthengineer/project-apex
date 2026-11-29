# M07: Multi-season qualifying comparison backend

## Abstract

I built a backend that takes a season and a Grand Prix and returns the three decisive qualifying battles:

- pole position;
- the cut from Q2 to Q3;
- the cut from Q1 to Q2.

Each official classification is verified field by field against the FIA *Final Qualifying Classification*. The two deciding laps of each battle are compared corner by corner from FastF1 telemetry. Every battle ends with an explicit status and coded reasons: `complete`, `limited` or `rejected`.

I evaluated the backend on 20 development sessions from 2019 to 2026, 60 battles in all, under a pre-specified acceptance protocol.

- **Original assessment (13 sessions):** 16 of 22 eligible battles complete, **72.7 %**. It is preserved as recorded.
- **Amended protocol, which treats on-track conditions as context (A1):** **36 of 41 eligible battles complete (87.8 %)** across all 20 sessions, against a 90 % benchmark.
- **The 7 sessions first opened after the amendment was frozen:** 15 of 19 (78.9 %).

No corner-level time difference is resolved. The backend reports observations about single laps, not validated time allocations.

## Milestone closure

**Disposition: closed as a completed software and engineering milestone; research acceptance target not achieved.** I verified the integrated backend through automated tests, source-document checks, reproducibility comparisons and independent code review. The final prespecified decision figure is **36 of 41 eligible battles complete (87.8 %)** across 20 development sessions, below the **90 %** threshold. I therefore do **not** claim that M07 passed its research acceptance criterion or underwent independent data validation.

The originally frozen **16/22 (72.7 %)** result remains preserved. Under Amendment A1 the same 13 sessions yield **21/22 (95.5 %)** retrospectively, and the seven sessions first assessed after the amendment yield **15/19 (78.9 %)**. The combined **87.8 %** is a decision result, not evidence of a controlled 15.1-point gain in software accuracy. I close this bounded investigation with its negative acceptance result visible, rather than changing the benchmark or screening rules after observing the data. Reference robustness at Hockenheim, ambiguous deletion evidence and wet-reference support remain documented research limitations for separate, prospectively tested work.

## The engineering problem

A qualifying battle is decided by one lap per driver. Comparing those laps fairly needs three things to be right at once:

- the official result;
- the identity and validity of the deciding laps;
- the telemetry that describes them.

Earlier chapters solved each part separately, for one circuit:

- [M03](../m03/README.md) identified battles;
- [M04](../m04/README.md) compared two laps corner by corner;
- [M05](../m05/README.md) established which telemetry samples can be trusted.

To study decisive margins across seasons, I needed one reproducible path from a session name to a verified comparison. That path must refuse to guess when the evidence is incomplete.

## Research questions

1. Can one backend identify the decisive battles of any supported qualifying session from the official classification alone, and verify them against the FIA's published document?
2. Can it confirm, or refuse to confirm, the exact laps that decided each battle, including deleted, reinstated, tied and interrupted laps?
3. How often does the evidence support a complete corner-by-corner comparison? And when it does not, can the backend state why, without suppressing any warning?

## Method

### Pipeline

```mermaid
flowchart LR
    A["Session<br/>(FastF1, firewall)"] --> B["Official classification<br/>+ FIA verification"]
    B --> C["Battles A, B, C<br/>(knockout rules, ties)"]
    C --> D["Deciding-lap evidence<br/>(deletions, suspensions)"]
    D --> E["Telemetry cleaning<br/>(frozen frames removed)"]
    E --> F["Circuit reference<br/>from other teams' laps"]
    F --> G["Registration B, C, D, E-path<br/>corner and straight observations"]
    G --> H["Status, reasons<br/>and context"]
```

Every analytical step reuses a method developed and tested in an earlier chapter. M07 adds the orchestration, the official-source verification and the evidence rules.

### Identifying the battles

The battles come from the official qualifying classification, never from the post-penalty starting grid:

- **A:** Q3 first against Q3 second, on their Q3 laps.
- **B:** the last driver through Q2 against the first eliminated, on their Q2 laps.
- **C:** the same boundary in Q1.

The knockout format follows from the classified field size: 15 and 10 advance from a 20-car field, and 16 and 10 from 22 cars. Identical times are ordered by who set the time first. The 2024 regulations state this in Art. 39.4(a)(iv), the 2026 regulations in Art. B2.4.3(a)(iv); for other seasons the record says that the article was not checked.

The deciding lap is the lap whose time equals the official time to the millisecond. No other lap or driver is ever substituted. A deciding lap is rejected in any of these cases:

- it is deleted on consistent evidence;
- a contradictory race-control message leaves its validity unresolved;
- it overlaps a red-flag suspension;
- its end disagrees with the official time of day.

Car numbers are compared in their official form: a race-control `CAR 04` is car 4.

### Telemetry and corners

- **Cleaning:** each lap loses its unreliable car samples (the frozen-frame rule of M05) before registration. Removed samples are never bridged.
- **Reference:** a shared circuit reference is built from other teams' laps.
- **Registration:** each lap is placed on the reference by four related methods.
- **Verdicts:** a speed or event difference is called only if every method agrees in sign and clears the resolution.

With $T_A$ and $T_B$ the elapsed times of the two laps,

$$\Delta T = T_A - T_B,$$

so a positive value means A is slower. A local time difference between timing lines is a model estimate,

$$\delta t \approx \frac{\delta\sigma}{v},$$

where $\delta\sigma$ is the station offset between methods and $v$ the speed. At slow corners a 10 m disagreement between methods is worth tens of milliseconds. Zone time differences are therefore always reported as unresolved, as [M06](../m06/README.md) requires.

### Status: separating evidence from context

| Layer | Question | Can it downgrade a battle? |
|---|---|---|
| 1. Execution | Did the analysis run without an unexplained failure? | Yes |
| 2. Official validity | Is the classification FIA-verified, and are both deciding laps valid? | Yes |
| 3. Telemetry | Does the telemetry support the measurements (gaps up to 1.5 s, full coverage)? | Yes |
| 4. Corner interpretability | Is a given zone a like-for-like comparison? | No: the affected zones are marked |
| 5. Context | Red flags, yellow flags, weather, compounds | No: reported with its evidence |

A red flag after both deciding laps is context; a lap that overlaps the suspension is still rejected. A yellow flag marks the zones its marshal sector overlaps, on every table and figure, and leaves the other zones and the official result unaffected. Wet compounds and rainfall are recorded for each lap. The record never claims what an interrupted lap would have achieved.

## Data

Twenty Grand Prix qualifying sessions, FastF1 only, all development data:

| Group | Sessions | Coverage |
|---|---|---|
| Original 13 | 2020 Sochi, Sakhir; 2021 Portimão, Sochi; 2022 Le Castellet; 2025 Suzuka, Jeddah; 2026 Melbourne, Baku, Montréal, Marina Bay, Mexico City, Las Vegas | 20- and 22-car fields; five red-flagged sessions; intermediates at Sochi 2021 |
| Prospective 7 | 2019 Hockenheim; 2023 Zandvoort, Spielberg; 2024 Montréal, Silverstone, Abu Dhabi, Shanghai | An earlier season; a Q3 tie; wet and drying sessions; many track-limit deletions; a night race; a sprint weekend |

The prospective sessions were recorded in the [dataset ledger](../../docs/research/m07/dataset-ledger.md), each with its purpose, before they were downloaded. Reserved and sealed validation sessions stayed closed. Each classification was compared with its fingerprinted FIA document; the registry holds links and hashes only ([FIA registry](../../data/reference/fia/m07-registry.md)).

## Results

### Acceptance

[![Status of every battle under the original rules and under amendment A1, with eligibility marked](../../docs/research/m07/figures/m07_acceptance_matrix.png)](../../docs/research/m07/figures/m07_acceptance_matrix.png)

*Each cell is one battle: C complete, L limited, R rejected. Hatched battles fail an eligibility condition (E1 to E4) and are reported outside the primary figure.*

| Assessment | Sessions | Complete among eligible | Unexplained failures |
|---|---|---|---|
| Original frozen rules (historical record) | 13 | 16 of 22 = **72.7 %** | 0 |
| Amendment A1, the same 13 sessions (retrospective) | 13 | 21 of 22 = 95.5 % | 0 |
| Amendment A1, prospective sessions | 7 | 15 of 19 = 78.9 % | 0 |
| **Amendment A1, all sessions (decision figure)** | **20** | **36 of 41 = 87.8 %** | **0** |

#### Interpreting the progression

I moved from **16 of 22 eligible battles complete (72.7 %)** in the original 13-session assessment to **36 of 41 (87.8 %)** under Amendment A1 across 20 sessions. The **15.1 percentage-point difference** describes greater reported completeness across a larger development set, but it is **not a like-for-like performance gain**: both the interpretation rules and the session set changed.

On the **same 13 sessions**, A1 reclassified the result from **72.7 % to 95.5 % (21 of 22)**, a **22.8 percentage-point retrospective difference**. This reflects the evidence-based separation of flags and weather from actual comparison failures, not more accurate telemetry. On **seven previously unopened sessions**, the protocol achieved **78.9 % (15 of 19)**, revealing limitations that the retrospective result could not test. The complete 20-session result remains **below the prespecified 90 % research benchmark**; no unexplained failure was hidden.

- **Retrospective:** on the original 13 sessions the amendment raises the figure from 72.7 % to 95.5 %. Five of the six battles that had been limited by a red flag, a yellow flag or intermediates alone are now complete. The sixth, Sochi 2021 B, stays limited for a different reason: its reference speed profile had to be filled. This figure is not a test of the amendment, because those sessions' conditions were known when it was written.
- **Prospective:** the seven later sessions are the fairer test, and give 15 of 19 = 78.9 %. The shortfall is one circuit, Hockenheim 2019 (three battles), plus one ambiguous deletion at Spielberg 2023.

### Eligible battles that are not complete

| Battle | Drivers | Margin | Status | Cause |
|---|---|---|---|---|
| Hockenheim 2019 A | HAM vs VER | 346 ms | rejected | The circuit reference failed its length check (5,068.8 m against 4,533.9 m) |
| Hockenheim 2019 B | PER vs GIO | 10 ms | rejected | The same check (5,175.7 m) |
| Hockenheim 2019 C | KVY vs NOR | 55 ms | rejected | The same check (5,005.5 m) |
| Spielberg 2023 B | ALB vs RUS | 41 ms | limited | An unmatched race-control deletion, "CAR 23 (ALB) LAP DELETED - TRACK LIMITS AT TURN 10 (NEXT LAP PIT)", cannot be tied to a lap, so it may concern the battle segment |
| Sochi 2021 B | SAI vs VET | 52 ms | limited | In the wet session, 15 of 1,166 reference-profile points in Z1 had fewer than 3 supporting laps and were filled |

All five have a stated cause; none is an unexplained failure.

**Hockenheim 2019.** The backend's reference-length check rejected all three battles. The reference measured 5,005 to 5,176 m against a median calibration path of 4,534 m, a ratio of 1.10 to 1.14 against a 2 % tolerance. I traced the cause:

- Car speed and position agree on every lap I checked, to 0.0–1.2 %.
- Two calibration laps, KUB lap 10 and HUL lap 5, each contain three position samples 265 to 340 m off the circuit, 78 to 369 m after the line.
- The reference builder pools and smooths all calibration laps and has no outlier screen, so the spikes stretch the reference on each refinement.
- **Causal check:** rebuilt without those two laps, the reference measures 4,573.1 m (ratio 1.009), in line with the circuit's published 4.574 km.

The check did what it was designed to do: it stopped a distorted reference before any corner comparison was made. I report the rejection as observed. I did not change the pipeline after seeing a prospective result. A position-spike screen for calibration laps is an open item that needs its own test on fresh data.

### The Canada 2024 tie

| | Russell (Mercedes) | Verstappen (Red Bull) |
|---|---|---|
| Q3 lap | 22 | 26 |
| Official time | 1:12.000 | 1:12.000 |
| Time set (UTC) | 20:53:17 | 21:00:25 |
| Sectors (s) | 20.123 / 22.726 / 29.151 | 19.987 / 22.915 / 29.098 |
| Classified | **1st** | 2nd |

Both laps carry exactly 72,000 ms. Russell set his 7 min 8 s earlier, so he ranks first under Art. 39.4(a)(iv) of the 2024 Sporting Regulations. The FIA document (Doc 37) agrees on all 120 compared fields and on the tie order. The ordering does not depend on input row order or on the starting grid. The battle is complete: equal lap times with different sector splits (Verstappen 136 ms faster in S1, Russell 189 ms faster in S2), compared corner by corner.

[![Montréal 2024 pole battle: speed maps of Russell lap 22 and Verstappen lap 26 and their speed difference](../../docs/research/m07/runs/montreal-2024/A/figures/m07_A_01_circuit_speed_maps.png)](../../docs/research/m07/runs/montreal-2024/A/figures/m07_A_01_circuit_speed_maps.png)

*Real FastF1 telemetry, one lap per driver, development analysis. Speed is placed on a shared reference built from eight other teams' laps; a speed difference at a shared station depends on registration.*

### Context is reported, not suppressed

[![Baku 2026 Q1 cut: full-lap overlay with the zones under a yellow flag hatched](../../docs/research/m07/runs/baku-2026/C/figures/m07_C_02_lap_overlay.png)](../../docs/research/m07/runs/baku-2026/C/figures/m07_C_02_lap_overlay.png)

*Baku 2026, Q1 cut (Lawson against Bortoleto). Lawson's lap passed marshal sectors 4 and 5 under yellow flags. The affected zones are hatched and stated in the header. The rest of the lap and the official result are unaffected.*

## Verification

| Check | Result |
|---|---|
| M03 regression | The three primary Baku 2026 battles reproduce exactly (837, 92 and 264 ms) |
| M04 regression (legacy mode) | Eight published M04 tables reproduce to 1e-6, without the saved M03 table |
| FIA classification | 20 of 20 sessions verified (2,457 fields): 19 agree on every field; Melbourne 2026 differs on three drivers who set no time, and the FIA document is used. 104 boundary checks and 4 identical-time orders, none disagreeing |
| Deciding laps against the FIA time of day | 120 of 120 deciding laps confirmed (largest difference 1.30 s; the FIA prints to the second) |
| Car numbers | 16,461 car-number values in 410 tables and JSON files, none with a leading zero or decimal; 272 printed source forms kept |
| Parity | Each battle run alone reproduces the all-battle run (statuses, reasons and eight tables) |
| Tests | 539 passed, 0 failed (the cache-dependent M03 and M04 regressions run locally); Ruff clean |

Agreement with the FIA document is agreement between two records of the same official timing. It does not physically validate the timing.

## What remains unresolved

- **Corner time allocation.** No zone time difference is resolved. Registration methods disagree by 10 to 23 m at slow corners, and [M06](../m06/README.md) showed that accurate sector totals do not certify local corner times.
- **Acceptance benchmark.** Under its own protocol the decision figure is 87.8 %, below the 90 % benchmark (prospective sessions alone: 78.9 %). Meeting it honestly needs the reference-robustness item below fixed and then evaluated on sessions not yet opened.
- **Reference robustness.** Position-feed spikes in calibration laps can distort the circuit reference. The length check catches it, but the reference builder has no outlier screen.
- **Single laps.** Each battle is one lap per driver. A difference observed here is not a repeatable trait, and it does not separate driver, car, set-up, tyres or track evolution.
- **Independent validation.** None of this is independent validation: the protected validation sessions were never opened.

## Reproduce

```bash
python -m apex.comparison --year 2024 --event "Canadian Grand Prix"     # one session, all battles
python scripts/m07_fia_fetch.py --check                                 # re-hash and re-parse FIA sources
python scripts/m07_verification.py sweep                                # all 20 sessions (offline cache)
python scripts/m07_verification.py matrix                               # evidence matrix and figures
python scripts/m07_acceptance_figure.py                                 # the acceptance figure
```

## Further evidence

- [Technical report](../../docs/research/m07/report.md)
- [Figure gallery and battle runs](../../docs/research/m07/README.md)
- [Acceptance protocol and amendment A1](../../docs/research/m07/acceptance-protocol.md)
- [Evidence matrix, every battle](../../docs/research/m07/results/evidence_matrix.csv)
- [Dataset ledger](../../docs/research/m07/dataset-ledger.md)
- [Design](../../docs/research/m07/design.md)
