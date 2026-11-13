# M03 Research Report: Decisive qualifying battle discovery

**Milestone:** M03 (Project APEX, November 2026), under [D-009 Decisive Qualifying Margins](../../decision-log.md#d-009-decisive-qualifying-margins-11-november-2026).

**Status:**
- **Implemented, reviewed and published on 12 Nov 2026.**
  - The coding assistant reported 167 locally passing tests and clean Ruff checks.
  - Published in commit [`5ac2816`](https://github.com/seanthengineer/project-apex/commit/5ac28164969dadc65b86a3085d0b3b9ade5ca777). [GitHub Actions run 43217633192](https://github.com/seanthengineer/project-apex/actions/runs/43217633192) completed successfully, including lint and the cache-free tests.
  - Three Baku session integration tests require a local FastF1 cache and skip in CI; the full FIA cross-check also needs the local, git-ignored transcription. Scientific alignment validation remains open.
- Development session: 2026 Azerbaijan Grand Prix qualifying (Baku).
- Official timing data only. **No car or position telemetry was loaded.**
- **No performance conclusions** are drawn about any driver, team or corner.
- M03 does **not** validate Method E or resolve any M02b problem.

**Authors:** implementation and analysis by an AI coding assistant. Research direction, reviews and decisions by the project owner and ChatGPT.

**Navigation:**
- [Gallery and overview](README.md)
- Code: [`src/apex/qualifying/`](../../../src/apex/qualifying/)
- Tests: [`tests/qualifying/`](../../../tests/qualifying/)
- Official-source policy and FIA fingerprint: [`data/reference/fia/`](../../../data/reference/fia/README.md)

---

## Contents

1. [Research objective](#1-research-objective)
2. [Data provenance](#2-data-provenance)
3. [Qualifying rules and definitions](#3-qualifying-rules-and-definitions)
4. [Algorithm design](#4-algorithm-design)
5. [Valid-lap determination](#5-valid-lap-determination)
6. [Test methodology](#6-test-methodology)
7. [Baku results](#7-baku-results)
8. [Figures and interpretation](#8-figures-and-interpretation)
9. [Edge cases](#9-edge-cases)
10. [Known limitations](#10-known-limitations)
11. [Reproducibility](#11-reproducibility)
12. [Relationship to future corner analysis](#12-relationship-to-future-corner-analysis)

---

## 1. Research objective

APEX's long-term question is how observable differences in braking, corner speed, throttle application and acceleration relate to elapsed-time performance. D-009 directs that question at qualifying battles at competitive boundaries.

M03 builds the foundation. For a qualifying session, it:
1. identifies the three primary battles, plus any explicitly approved supplemental pairs;
2. ranks each segment **independently** on its own official times;
3. computes each official margin exactly, in integer milliseconds;
4. identifies the **exact lap** that set each official time, with evidence that the lap counted;
5. records the provenance, session conditions and unresolved issues a later analysis needs.

## 2. Data provenance

| Source | Role | What was used |
|---|---|---|
| **FIA Document 51**, *Final Qualifying Classification*, 2026 Azerbaijan GP. Signed by the Stewards; published 25 Sep 2026, 19:55 local. [PDF](https://www.fia.com/system/files/decision-document/2026_azerbaijan_grand_prix_-_final_qualifying_classification.pdf); SHA-256 `48d1249c…96b2a8` | **Authority** for sporting results | Positions; Q1/Q2/Q3 times; laps per segment; the local time of day each segment time was set. Transcribed by hand for **local** verification only (git-ignored); see [data policy](../../../data/reference/fia/README.md) |
| **FIA 2026 F1 Regulations, Section B (Sporting), Issue 08**, published 05 Aug 2026 (WMSC 03 Aug 2026). [PDF](https://www.fia.com/system/files/documents/fia_2026_f1_regulations_-_section_b_sporting_-_iss_08_-_2026-08-05_7.pdf) | Rules in force at Baku (Issue 09 followed on 01 Oct 2026) | Art. B2.4.3, qualifying classification |
| **FastF1 3.9.2** (Formula 1 live-timing archive), session key 11373, meeting key 1295 | Project data provider | `results`, `laps`, session status, track status, race-control messages, weather. Loaded with `telemetry=False`. Cached in `data/cache/` (git-ignored) |
| formula1.com results page | Initial cross-check only | Matches FastF1 and FIA on all 22 rows. Not used as an input |

**Reuse of the official sheet.** The FIA document prohibits reproduction without permission, apart from press use. The repository therefore:
- does **not** contain the PDF or a full transcription;
- contains only battle-level benchmark values, in [`tests/qualifying/data/baku2026_benchmark.json`](../../../tests/qualifying/data/baku2026_benchmark.json);
- keeps only reduced result tables in [`results/`](results/). These omit the complete segment classification, the full set of lap times and the full set of set times.

**Figures.** Exact official times are printed only for the battle drivers. Other drivers appear only as segment ranks and exact relative gaps (M03-03, M03-04, M03-06), which is enough to show the boundaries without reproducing the classification sheet.

**Not independent corroboration.** FastF1 and the FIA document both derive from the official timing system. Their agreement shows that FastF1 parsed the official result correctly. It is not a second measurement of the times.

**Clock anchoring.** FastF1 computes `t0_date` (the session clock's UTC origin) only when telemetry is loaded. M03 instead estimates the origin from six events that appear in both feeds:
- the three segment starts and three chequered flags in the session-status feed, which uses session time;
- the same events in race control, which uses UTC.

The six estimates agree to 0.045 s. Race-control timestamps are whole seconds, so the origin is treated as ±1 s evidence. Lap durations come from the timing feed and are unaffected; the origin only places laps in clock time, for matching deletions and FIA set times.

**Archive status.** FastF1 reports `ArchiveStatus = Generating` for this session. This is recorded in `provenance.json`. All 22 drivers and 373 laps loaded, and the classification matches the FIA document exactly.

## 3. Qualifying rules and definitions

**Format** (`apex.qualifying.rules`): only the three-part knockout format is supported. Sprint qualifying (SQ1–SQ3) uses the same structure. Advancement counts are keyed on the classified field size:

| Entrants | Advance from Q1 | Advance from Q2 |
|---|---|---|
| 20 | 15 | 10 |
| 22 (Baku 2026) | 16 | 10 |
| 24 | 17 | 10 |

**Unsupported cases:**
- pre-2006 formats, the 2016 elimination format (rounds 1–2) and any other field size raise `UnsupportedFormatError`;
- a caller may pass an explicit `KnockoutFormat` after checking that season's regulations.

The 22-entrant mapping is confirmed by the Baku data: 16 drivers took part in Q2.

**Definitions** (each segment ranked on its own official times):

| Battle | Comparison | Laps |
|---|---|---|
| **A** Pole | Q3 rank 1 vs Q3 rank 2 | Q3 |
| **B** Q3 advancement | Q2 rank n₂ (last advancing) vs Q2 rank n₂+1 (first eliminated) | Q2 |
| **C** Q2 advancement | Q1 rank n₁ vs Q1 rank n₁+1 | Q1 |
| **Supplemental** | Only pairs explicitly approved through `ComparisonRequest` | as requested |

**Sign convention** (project-wide): driver A is the higher-ranked driver.
- ΔT = T_A − T_B, so ΔT ≤ 0 (a positive value would mean A slower).
- margin = T_B − T_A ≥ 0.

**Regulatory basis:** FIA 2026 F1 Regulations, Section B, Issue 08, Art. B2.4.3:
- **(a)(i)–(iii):** positions 1–10 come from Q3, the next six from Q2, and the next six from Q1.
- **(a)(iv), identical times:** relative positions follow "the chronological order in which their lap times were set".
- **(a)(v), several drivers without a time in Q2 or Q3:**
  - (A) drivers who started a flying lap;
  - then (B) drivers who left the pits without starting one;
  - then (C) drivers who did not leave the pits;
  - within each category, the previous period's order.
- **(b), unclassified drivers:** Q1 time above 107% (unless the track is declared wet), no Q1 time, or disqualification. Their relative order comes from an earlier lap-time classification session.

**Identical times (a)(iv).** M03 orders tied drivers by set time: the FIA time of day, or else the matched lap's end time.
- If either set time is missing or the two are equal, M03 defers to the official order and flags the battle `needs_review`.
- A tie always keeps a **0 ms** margin; M03 never invents a gap.

**Drivers without a time** rank behind all timed drivers in the segment. Among several such drivers:

| Case | M03 ordering | `tie_resolution` |
|---|---|---|
| One driver without a time | Last | `no_time` |
| Several, Q2/Q3, lap evidence available | **(a)(v):** category A → B → C, then previous-segment rank. The category is derived from provider lap rows (see below) | `no_time_rule_v` |
| Several, Q2/Q3, no lap evidence | Official order; a session note is recorded | `no_time_official_order` |
| Several without a Q1 time (unclassified, (b)(ii)) | Official order; the earlier session's classification is **not loaded**, so (b) is not derived. A note is recorded | `no_time_official_order` |

**How the (a)(v) category is approximated.** It comes from FastF1 lap rows in the segment:
- **C:** no row;
- **B:** exactly one row (the out-lap);
- **A:** two or more rows (a lap started after the out-lap).

This is an approximation. Missing provider rows would mis-assign category C, and the result is always cross-checked against official positions: any disagreement makes the affected battle `needs_review`.

**Unclassified drivers (b)** (more than 107% in Q1, disqualification) are **not modelled**. If their official order departs from Q1 time order, the advancement cross-check flags it rather than guessing.

**Effect on battles.** The no-time rules change only how untimed drivers are ordered. **A battle never takes an untimed driver as a replacement:** if a battle rank falls on an untimed driver, the battle is `not_comparable`.

**Out of scope:** starting grids, grid penalties and race results.

## 4. Algorithm design

```mermaid
flowchart LR
    F["FIA Doc 51 transcription<br/>(authority; local only)"] --> X["compare_classifications<br/>88 fields"]
    R["FastF1 results"] --> X
    X --> C["Normalised classification<br/>integer ms + set times"]
    L["FastF1 laps"] --> S["assign_segments<br/>(session-status starts)"]
    M["Race-control messages"] --> D["parse + match deletions<br/>by incident time"]
    S --> A["validity_audit<br/>RC vs FastF1 flags"]
    D --> A
    C --> K["rank_segment (Q1, Q2, Q3 independently)<br/>+ rule-based advancement checks"]
    A --> P["select_counted_lap<br/>exact ms + FIA set-time check"]
    C --> P
    K --> B["Battles A, B, C (+ approved)<br/>margins, status, issues"]
    P --> B
    B --> O["CSV / JSON outputs + figures"]
```

**Package layout** (`src/apex/qualifying/`, pure pandas/numpy):

| Module | Responsibility |
|---|---|
| `rules.py` | `KnockoutFormat`, `knockout_format()`, `UnsupportedFormatError`, tie rule |
| `classification.py` | Exact duration parsing (`duration_to_ms`), normalisation, FIA transcription loader, field-by-field comparison, independent `rank_segment` |
| `laps.py` | Session-clock estimate, segment assignment, race-control deletion and incident parsing, time-based deletion matching, validity audit, `select_counted_lap` |
| `battles.py` | `analyse_qualifying`: segment chain, advancement cross-checks, battles A/B/C, supplemental requests, structured outputs |
| `fastf1_adapter.py` | The only FastF1 import. Loads metadata only and converts to the normalised tables |

**Exact arithmetic.** Every duration is an integer number of milliseconds:
- strings are parsed with integer arithmetic;
- timedeltas are converted from nanoseconds, and any non-whole-millisecond value is rejected;
- floats are rejected as durations.

This matters: in binary floating point, `103.364 − 103.363` is 0.0009999999999763531, not 0.001. The 1 ms Baku margin survives exactly (a unit test asserts this).

**Advancement cross-checks.** After ranking each segment, the engine:
- takes the top *n* as advancers;
- checks that **no driver timed in the next segment failed to advance by rule**;
- checks that **the drivers whose final position was decided in this segment occupy exactly the expected official positions, in segment order**.

Any disagreement is recorded as a session issue. The affected battle becomes `needs_review`; it is not silently resolved.

**Classification source rule.** The FastF1 classification is used when it agrees with the FIA transcription on every field. If any field disagrees, the FIA values are used and the disagreement is reported.

## 5. Valid-lap determination

The official classification time is authoritative. Lap selection only **locates** the telemetry lap that carries that time and documents why it counted.

1. **Segment assignment.** A lap belongs to the segment whose start (session-status `Started`) precedes the lap's end. Laps begun before a chequered flag therefore stay in their segment. All 373 assignments agree with FastF1's `split_qualifying_sessions`.
2. **Race-control deletions.** Messages of the form `CAR n (XXX) [TIME m:ss.sss] DELETED - <reason> LAP k hh:mm:ss [(PIT)]` are parsed, along with reinstatements.
   - **Incident time.** The local clock time in the message is converted to UTC. The message is matched to the driver's lap whose [start, end] contains it. A stated time must equal the lap time to the millisecond.
   - **Lap numbers are never used for matching.** In this session the race-control lap number equals FastF1 `LapNumber` + 1 for all 22 messages. Matching by number would have deleted the wrong laps.
3. **Validity audit.** A lap is valid only if no standing race-control deletion is matched to it **and** FastF1 does not flag it. Disagreements are reported in both directions, and a later reinstatement overrides an earlier deletion.
4. **Counted lap.** Among the driver's laps in the segment, select those whose time equals the official time exactly. Prefer valid laps, then disambiguate with the FIA set time.

   The status becomes `matched_with_conflict` if any of these hold:
   - the only lap with the official time is flagged deleted;
   - a faster lap is not flagged deleted (validity metadata incomplete);
   - the lap end differs from the FIA set time by more than ±2 s.

   It is `ambiguous` or `unmatched` otherwise, and never guessed. `IsAccurate=False` is noted but is not a sporting ruling.

   **Battle-level safeguard.** Every battle carries a `lap_evidence` grade:

   | Grade | Meaning | Status |
   |---|---|---|
   | `exact lap time + official set time` | Both laps match exactly, and both FIA set times confirm them | `confirmed` |
   | `exact lap time only` | Both match exactly, but a set time is unavailable (e.g. no local FIA transcription) | `confirmed` |
   | `uncertain` | A lap is missing, unmatched, ambiguous or in conflict | always `needs_review` |

   The official margin itself is unaffected by the lap evidence.
5. **What the set-time check establishes.** Lap end minus FIA time of day is 0.31–1.30 s for all 47 times. This identifies **which lap** set each time. It does **not** establish millisecond synchronisation between the official and telemetry clocks:
   - FIA times of day are printed to the whole second;
   - the FastF1 clock is placed in UTC only to about ±1 s (§2).

   No sub-second timing inference is drawn from these offsets.
6. **Context, not exclusion.** For each selected lap, M03 records:
   - track status during the lap;
   - race-control flag messages and steward incident messages whose incident time falls inside the lap;
   - compound and tyre age.

   Changing conditions, yellows and red flags are **not** exclusion criteria.

## 6. Test methodology

**90 new tests** in [`tests/qualifying/`](../../../tests/qualifying/) (167 total, reported passing locally; GitHub CI passed with cache-dependent Baku session tests skipped). Synthetic fixtures ([`qsynth.py`](../../../tests/qualifying/qsynth.py)) cover the edge cases without downloading other sessions.

| Acceptance criterion | Tests |
|---|---|
| 1. Three primary battles | `test_three_primary_battles_in_a_22_car_session`, Baku tests |
| 2. Q1, Q2, Q3 used independently | `test_rank_segment_uses_only_that_segment`, `test_segment_rank_not_replaced_by_final_position` (a synthetic replica of the Antonelli case), Baku classification test |
| 3. 22-driver boundaries | ranks 16/17 and 10/11 asserted |
| 4. Other field sizes and formats | 20 and 24 entrants, sprint SQ1–SQ3, explicit formats, unsupported 18/21 entrants, pre-2006 and 2016 rounds 1–2 |
| 5. Valid-lap selection | matched, set-time disambiguation, `IsAccurate` note |
| 6. Deleted and invalidated laps | deleted faster lap ignored; only-lap-deleted conflict; reinstatement; both conflict directions |
| 7. Ties | set-time resolution (0 ms margin), official-order fallback flagged `needs_review` |
| 8. Missing times and partial results | no-time driver ranked last; boundary rank without time → `not_comparable`, no substitute; too few Q3 times; field-size mismatch rejected |
| 8a. Several drivers without a time (B2.4.3(a)(v), (b)) | category order A → B → C; same category → previous-period order; incomplete categories → official order (fallback); invalid category rejected; categories derived from lap rows reproduce official order; contradiction flagged; no-lap-evidence fallback recorded as a note; Q1 no-time and 107% unclassified order not derived but flagged |
| 8b. Provisional categories and uncertain lap evidence | derived (a)(v) categories always reported as a PROVISIONAL session note; unmatched, ambiguous or set-time-mismatched battle laps → `lap_evidence = uncertain` and `needs_review`; evidence grading (`exact lap time + official set time` / `exact lap time only` / `none`) |
| 9. Conflicting evidence | official positions inconsistent with segment times; driver timed in next segment without advancing; unflagged faster lap; set-time mismatch; unmatched deletion message reported |
| 10. Changing conditions | yellow, red-flag and VSC track status on the counted lap leaves it valid; incident messages linked to laps |
| 11. Millisecond precision | exact parsing table, float rejection, sub-ms rejection, the 1 ms float pitfall |
| 12. Deterministic, labelled outputs | identical JSON and frames across runs; labelled columns and the sign convention |

**Baku benchmark** ([`test_q_baku2026.py`](../../../tests/qualifying/test_q_baku2026.py)). Expected values come from the minimal [`baku2026_benchmark.json`](../../../tests/qualifying/data/baku2026_benchmark.json): battle drivers, ranks, official times and margins, FastF1 laps, and FIA set times for the 7 battle laps.
- **Benchmark consistency check:** always runs.
- **Battles and segment independence** (Antonelli and Lawson ranks): need the local FastF1 cache; **skipped in CI**.
- **Lap evidence:** also needs the cache. It asserts:
  - 22/22 deletions are matched, with offset +1;
  - 47/47 official times are matched;
  - the expected laps are selected;
  - the battle laps are confirmed by FIA set time.
- **Full 88-field FIA cross-check:** additionally needs the local, git-ignored FIA transcription.

**CI coverage.** CI therefore exercises the synthetic suite, including a replica of the Antonelli case, but not the real Baku session.

## 7. Baku results

### 7.1 Classification verification

- **Fields:** FastF1 vs FIA Doc 51 (local transcription) agree on **88/88**: 22 positions plus 66 segment-time cells, with empty cells counting as agreement. A summary is in [`classification_crosscheck_summary.csv`](results/classification_crosscheck_summary.csv).
- **Rule checks:** none raised an issue.
- **Conditions:** no rainfall, red flag, safety car or VSC in any segment.

| Segment | Air temp. (mean) | Track temp. | Yellow track-status events |
|---|---|---|---|
| Q1 | 24.6 °C | 38.3–40.5 °C | 5 |
| Q2 | 24.3 °C | 35.5–39.2 °C | 4 |
| Q3 | 24.0 °C | 34.5–36.3 °C | 2 |

### 7.2 Battles

| Battle | A (ahead) | B (behind) | Official times | Margin | ΔT = T_A − T_B | Laps (FastF1) | Status |
|---|---|---|---|---|---|---|---|
| **A** Pole (Q3) | RUS, Mercedes (Q3 1) | LEC, Ferrari (Q3 2) | 1:42.526 / 1:43.363 | **837 ms** | −837 ms | 25 / 22 | confirmed |
| **B** Q3 cut (Q2) | COL, Alpine (Q2 10, P10) | BEA, Haas (Q2 11, P11) | 1:44.683 / 1:44.775 | **92 ms** | −92 ms | 14 / 15 | confirmed |
| **C** Q2 cut (Q1) | LAW, Racing Bulls (Q1 16, P12) | BOR, Audi (Q1 17, P17) | 1:45.535 / 1:45.799 | **264 ms** | −264 ms | 9 / 5 | confirmed |
| Supplemental (Q3) | LEC (Q3 2) | PIA, McLaren (Q3 3) | 1:43.363 / 1:43.364 | **1 ms** | −1 ms | 22 / 21 | confirmed |

### 7.3 Reproduction of the reference expectations

| Battle | Brief expected | Computed | Reproduced |
|---|---|---|---|
| A | RUS vs LEC, 837 ms | RUS vs LEC, 837 ms | yes |
| Supplemental | LEC vs PIA, 1 ms | LEC vs PIA, 1 ms | yes |
| B | COL vs BEA, 92 ms | COL vs BEA, 92 ms | yes |
| **C** | **ANT vs BOR, 295 ms** | **LAW vs BOR, 264 ms** | **no: documented discrepancy** |

**Review outcome (12 Nov 2026).** The owner accepted Lawson vs Bortoleto (264 ms) as the Q2-cut battle; the original Antonelli reference was incorrect. The other three comparisons were independently verified against FIA Document 51 in review.

**Why C differs.** This is not a source discrepancy: FastF1, formula1.com and the FIA final classification agree on every time.
- **Q1 order:** Antonelli 1:45.504 (**rank 15**), Lawson 1:45.535 (**rank 16**), Bortoleto 1:45.799 (**rank 17**).
- **Antonelli advanced to Q2** but completed only five laps, all in Q1. He has no Q2 lap and no Q2 time, so he is classified **P16** behind the fifteen Q2 runners.

Ranked on Q1 times, the **last driver advancing from Q1 is Lawson**, final position P12. The brief's pair follows the overall classification positions 16 and 17, which is the substitution the assignment itself rules out.

The reason Antonelli did not run in Q2 is **not established** from the data M03 loaded: no race-control message explains it. It is not needed for the battle definition.

### 7.4 Lap evidence

All **47** official segment times (22 Q1, 15 Q2, 10 Q3) match exactly one undeleted FastF1 lap. The **FIA set time confirms every one**:
- lap end minus FIA time of day is 0.31–1.30 s, mean 0.85 s;
- this is consistent with whole-second FIA times plus the ±1 s clock origin.

| Driver | Seg. | FastF1 lap | Lap end − FIA set time | Track status | Notes during the lap |
|---|---|---|---|---|---|
| RUS | Q3 | 25 | +1.18 s | green, yellow | yellow in marshal sectors 4–5; finished after chequered flag |
| LEC | Q3 | 22 | +0.96 s | green, yellow | same |
| PIA | Q3 | 21 | +0.88 s | green, yellow | same |
| COL | Q2 | 14 | +1.30 s | green, yellow | yellow in marshal sectors 2–3; finished after chequered flag |
| BEA | Q2 | 15 | +0.84 s | green | none |
| LAW | Q1 | 9 | +0.87 s | green, yellow | yellows in marshal sectors 4, 5, 14, 15; **yellow-flag infringement (16:21:46) noted, then reviewed by the stewards: "no further investigation"**; finished after chequered flag |
| BOR | Q1 | 5 | +0.55 s | green | none |

All selected laps are on soft tyres. Tyre age is FastF1's `TyreLife` and is recorded in `selected_laps.csv`.

**Validity metadata findings:**
- **22/22** race-control deletions matched, with an RC − FastF1 lap-number offset of **+1** for every message.
- **13 laps** were deleted by race control but carry no FastF1 `Deleted` flag. Of these:
  - 11 are "(PIT)" deletions of in-laps;
  - 2 are laps without a FastF1 lap time: Norris's out-lap, and Lindblad's lap whose stated deleted time was 7:23.254.

  None is a selected lap or affects the classification. **This shows FastF1's deletion flag alone is incomplete.**
- **Investigations after the session:**
  - Piastri/Perez impeding (Q1, 16:11:55);
  - Sainz yellow-flag infringement (Q3, 17:03:40).

  Neither involves a selected battle lap. Any resulting grid penalty is out of scope. The final classification (Doc 51) postdates both and is the result used.

## 8. Figures and interpretation

All figures use real official timing from this one development session. **None shows a telemetry-derived or modelled quantity.**

| Figure | Shows | Interpretation boundary |
|---|---|---|
| [M03-01](figures/m03_01_battle_overview.png) | Battle cards: drivers, times, ranks, final positions, laps, status, lap evidence. Each margin is shown twice: the official margin T_behind − T_ahead (positive) and the APEX signed ΔT = T_A − T_B (negative) | Margins are whole-lap official differences |
| [M03-02](figures/m03_02_margin_comparison.png) | Margins on full and 0–10 ms linear scales | 1 ms equals the published resolution; no uncertainty band applies to an official time |
| [M03-03](figures/m03_03_classification_ladders.png) | Independent Q1/Q2/Q3 ladders: ranks and relative gaps, exact times for battle drivers only. A driver without a time is listed below the axis, never plotted as a zero gap | Segment rank ≠ final position (Antonelli) |
| [M03-04](figures/m03_04_advancement_boundaries.png) | Neighbours of each cut as exact gaps relative to the last driver through; exact times for battle drivers only | Exact official differences |
| [M03-05](figures/m03_05_lap_selection_evidence.png) | Lap timelines, the lap-identification check, the evidence table (also given as text in the gallery) | The offsets identify laps but do not establish millisecond clock synchronisation. Track status "yellow" may refer to anywhere on the circuit; marshal sectors are not timing sectors |
| [M03-06](figures/m03_06_gap_context.png) | All adjacent-rank gaps by segment (log scale), battles highlighted | Descriptive for one session; not a distribution for other events |

**What the margins can and cannot support** (relevant to the next milestones):
- **Whole-lap margins are exact.** The 92 ms Q3 cut is a real 92 ms.
- **Sub-lap allocation is not resolved by them.** Where a margin arose within the lap is a separate estimation problem.
  - **What M02b measured:** the error in *predicting withheld official timing lines*. It is about 40 ms SD for a single lap, and about 54 ms SD for the difference between two laps (Suzuka, development data only, unvalidated).
  - **What that does not show:** it is evidence about accuracy **at timing lines only**. It is not a general lower bound on resolvable corner or section differences.
  - **What remains unknown:** no method has been validated between timing lines, and **M03 does not validate any between-line timing estimate**.
  - **How to settle it:** whether section-level differences of the size of the B and C margins can be resolved needs a dedicated resolving-power study on independent data.
- **The 1 ms gap.** The 1 ms P2–P3 gap is the published timing resolution, so no whole-lap or sub-lap comparison of those two laps can be expected to apportion it.
- **Nothing here identifies where time was gained.** Doing so requires validated alignment and a resolving-power check (see §12).

## 9. Edge cases

| Situation | M03 behaviour |
|---|---|
| Driver advances but sets no time in the next segment (Baku: ANT) | Ranked last in that segment in official order; cannot displace an earlier segment's boundary |
| No time in Q1 (all laps deleted, no start) | Ranked behind all timed drivers; the boundary uses the next timed rank, which is the official outcome |
| Boundary rank has no time | `not_comparable`; documented; no substitute driver |
| Identical times | Set-time rule; else official order and `needs_review`; margin 0 |
| Deleted lap faster than the official time | Excluded; the official time is matched to the counted lap |
| Unflagged lap faster than the official time | `matched_with_conflict` (validity metadata incomplete) |
| Only lap with the official time is flagged deleted | `matched_with_conflict` |
| Reinstated lap | Later race-control message wins |
| Race-control lap numbering ≠ provider numbering | Irrelevant: matching is by incident time; the offset is reported |
| Classification sources disagree | FIA values used; every disagreement listed |
| Inconsistent official positions vs segment order | Session issue; affected battle `needs_review` |
| Yellow, red flag, SC/VSC during a lap; chequered flag mid-lap | Recorded as context; the lap stays valid |
| Unsupported format or field size | `UnsupportedFormatError` |
| Interrupted segment (more than one `Started` per segment) | The adapter raises and asks for a documented manual mapping. Not exercised on Baku |
| Several drivers without a Q2/Q3 time | B2.4.3(a)(v) from lap evidence (categories A/B/C, then previous period); otherwise official order with a note |
| Several drivers without a Q1 time; Q1 > 107%; disqualification | B2.4.3(b) order needs an earlier session's classification: **not derived**; official order used, inconsistencies flagged |

## 10. Known limitations

- **One development session.** The engine is general, but only Baku 2026 has been run end to end. The 20- and 24-entrant formats, sprint qualifying, ties and red-flag restarts are tested only synthetically.
- **The FIA reference is a manual transcription and is not redistributed.**
  - The full cross-check (88/88) and the 47 set-time confirmations were run locally against a git-ignored transcription.
  - Anyone reproducing them must obtain the PDF (fingerprint recorded) and transcribe it.
  - Without a transcription, the cross-check and set-time checks are skipped and reported as unavailable.
  - Reuse rights for the official sheet are not established.
- **Figures still carry battle-level official data.** Exact times appear only for battle drivers; other drivers appear as ranks and relative gaps. The battle laps' official sector times remain in `selected_laps.csv`.
- **The clock origin is ±1 s evidence,** anchored on six race-control/session-status event pairs. That is adequate for second-resolution matching. It must not be used for any sub-second timing claim.
- **Restarted segments are not handled.** Segment assignment assumes one `Started` event per segment; interrupted and restarted segments need an explicit mapping (the adapter raises).
- **Advancement counts are keyed on field size.** The counts come from the documented regulation pattern. Unusual seasons (mid-season withdrawals, shrinking fields) are rejected rather than inferred.
- **Rules are checked for 2026 only.** The B2.4.3 rules are cited from Section B Issue 08, the issue in force at Baku. Earlier seasons' regulations have not been checked article by article.
- **The (a)(v) category is approximated** from provider lap rows (§3).
- **B2.4.3(b) unclassified ordering is not derived.**
- **Conditions are summarised coarsely:**
  - track status is circuit-wide;
  - weather is per segment;
  - the incident linkage uses the incident clock printed in race-control messages.

  There is deliberately no incident-attribution model.
- **Official sector times are recorded but not analysed.** `selected_laps.csv` carries the three official sector times for each battle lap. They are kept for future work and are not interpreted in M03.
- **Antonelli's non-participation in Q2 is unexplained** by the data loaded.

## 11. Reproducibility

**Requirements:** Python 3.13; `pip install -e ".[dev]"`; no new dependencies (pandas, numpy, matplotlib, fastf1).

```powershell
python -m pytest -q                         # 167 tests, ~25 s (3 Baku tests need the local cache)
python -m ruff check .
python scripts/m03_battle_discovery.py      # Baku 2026 Q metadata (cached after first run)
python scripts/m03_battle_discovery.py --offline   # cache only
python scripts/m03_figures.py               # six figures from the saved tables
```

**Run options and outputs:**
- **Other sessions:** `--year` and `--event` select another knockout-format session. Approved supplemental pairs and FIA transcriptions are configured per session in the script.
- **Full outputs:** written to `outputs/generated/m03/` (git-ignored).
- **Publishable subset:** written to `outputs/generated/m03/publish/`. It contains battle-level values and derived evidence, without the complete classification or the full set of lap times. The tracked [`results/`](results/) are copies of this subset, and [`figures/`](figures/) holds the six figures.
- **Without the local FIA transcription:** the script still identifies the battles. The cross-check and set-time confirmations are reported as unavailable.

**Determinism.** A second run reproduced every result file byte for byte. No run timestamps are written into the results.

## 12. Relationship to future corner analysis

M03 hands each battle to later milestones as a precise, auditable specification: `battles.json` and `selected_laps.csv`. Each specification contains:
- the session keys;
- the two drivers, their car numbers and segments;
- the **provider lap numbers** and **UTC start and end** of the deciding laps, so FastF1 can fetch exactly those laps;
- the official times and margins (whole-lap ground truth);
- the official sector times (three anchors per lap);
- lap context: flags, incidents and tyres.

A future, separately authorised milestone could:
1. load car and position telemetry for only these laps;
2. align them with Method D, Method E or a successor, and compare against simpler baselines;
3. accept a section-level ΔT only where resolving power has been demonstrated on independent data (M02 validation protocol).

**M03 itself makes no claim about where any of these margins arose.**
