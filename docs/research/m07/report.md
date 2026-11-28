# M07 report: Multi-Season Qualifying Comparison Backend

**Status (28 November 2026, after remediation):** implemented, remediated and verified locally; reviewed in three bounded Codex cycles and one closure review, whose verdict was **"CLOSURE: NOT VERIFIED"** (the remaining defect was corrected afterwards but not re-reviewed, [review.md](review.md)). **Under the frozen acceptance rule M07 stays open** (R5). It waits for owner review on branch `feat/m07-qualifying-backend` and is not merged. This is a development milestone. The backend reports observations about single laps; it does not independently validate any corner timing.

**Related:** [overview and gallery](README.md) · [acceptance protocol](acceptance-protocol.md) · [design](design.md) · [independent review record](review.md) · [dataset ledger](dataset-ledger.md) · [verification tables](results/) · [panel runs](runs/)

## Remediation (28 November 2026)

The owner did not accept M07 for closure after the first sweep (1 complete, 35 limited, 3 rejected of 39) and set a remediation assignment. This section records what changed, what it found and what M07 now supports. The rest of the report has been updated to match.

### R1. Closure of the cycle-3 blocking finding

- **The finding:** a contradictory race-control deletion matched to one of several laps carrying the official time let the selector choose another lap (a substitution).
- **Reproduction:** on the real M03 path, `validity_audit` and `select_counted_lap` return the other equal-time lap with status `matched` and no note. The pre-correction rule (no candidate laps) does not reject; the corrected rule rejects with `lap_validity_unresolved`. The regression test shows both behaviours.
- **Codex closure review** (one, read-only, owner-authorised exception to the cycle limit): **"CLOSURE: NOT VERIFIED"**. Codex confirmed the original path is fixed and found one remaining defect: car numbers were compared as text, so a deletion for `CAR 04` was ignored when the provider writes `4`.
- **Correction after the review, test-first:** car numbers are now compared as numbers in the M03 deletion parser and in the M07 evidence gate. The M03 Baku regression still passes.
- **Status:** corrected, **not independently re-verified**, because only one closure review was authorised. I do not claim closure ([review.md](review.md)).

### R2. FIA verification for every session

- **Component:** `scripts/m07_fia_fetch.py` locates each session's FIA *Final Qualifying Classification* in the FIA event listing, records its document number, publication date and local time, URL and SHA-256 in [`data/reference/fia/sources.csv`](../../../data/reference/fia/sources.csv), extracts its text with `pdftotext -raw` and parses it (`apex.qualifying.fia_document`). The backend (`apex.comparison.fia`) then compares every entry with FastF1:
  - membership (on both records);
  - driver identity (the FastF1 surname printed in the FIA name);
  - position;
  - Q1, Q2 and Q3 times to the millisecond.

  It re-derives each knockout boundary and every identical-time order from the FIA times and times of day (Art. B2.4.3), and confirms each deciding lap against the FIA time of day.
- **Licensing:** unchanged M03 policy. The PDFs, their text and the full transcriptions stay in the git-ignored `data/reference/fia/local/`. Published runs carry counts and disagreeing fields only.
- **Parser check:** on Baku the parsed sheet equals M03's independent hand transcription in all 242 compared cells, and the PDF has the SHA-256 M03 recorded.
- **Results (13 of 13 sessions verified):**

| Outcome | Sessions | Detail |
|---|---|---|
| Every field agrees | 12 | 120 to 132 fields each. Notes, not disagreements: Las Vegas 2026 (BEA) and Singapore 2026 (HAD) list one driver outside the 107 % time; Mexico City 2026 lists LAW as disqualified |
| FastF1 differs, FIA document used | 1 | Melbourne 2026: FastF1 lists VER, STR and SAI (no time in any segment); the FIA sheet classifies 19 drivers and omits them. They stay at the back and set no battle |
| Boundary or tie disagreement | 0 | 65 boundary checks and 2 tie checks; ties: Le Castellet 2022 (one, order follows the earlier time of day) and Mexico City 2026 (one between two drivers who both advanced, so the order is not observable in the final positions) |
| Deciding laps confirmed by FIA time of day | 78 of 78 | lap end at most 1.30 s from the printed time of day (the print is to the second) |

  Agreement with FIA timing documents is agreement between two records of the same official timing. It is not an independent physical validation of the timing.
- **Rule:** a session without a verified FIA document is now `limited` (`fia_unverified`), not a note.

### R3. No hidden dependence on Baku or Suzuka

| Assumption | What the pipeline does | Evidence |
|---|---|---|
| Season, circuit, driver, lap | Nothing is hard-coded in any path the default mode executes. Legacy mode is the published M04 replay and is refused outside Baku 2026 | audit of `src/apex/comparison`, `corners`, `qualifying`, `alignment` |
| Circuit geometry | Each battle builds its own reference from that session's laps by other teams | `test_two_events_in_one_process_never_share_a_circuit_model` |
| Markers | Requested per session; labelled with the circuit key and year; a set labelled for another circuit, or more than 150 m from the session's own reference (existing M04 rule), is refused (`markers_mismatch`) | two tests; Sochi 2020 and 2021 share a circuit key but use their own year's markers |
| Elimination positions | From the field size and season (`apex.qualifying.rules`), then checked against the FIA positions | 65 boundary checks, none disagree |
| Calibration | From the session's own laps, excluding the compared teams | per-battle `calibration_laps.csv` |
| Alignment settings | Global priors, not per circuit: car-feed lag 0.09 s (M02a), position jitter 0.033 s and `lam_c` 1e7 (both measured or selected at Suzuka in M02b) | documented limitation (§11) |
| Track-specific error | M04's Baku sigma is used only in legacy mode; default mode promotes no zone time | `test_zone_times_are_never_promoted_in_default_mode` |

### R4. The 39 battles: what changed and why

Every battle, with its FIA source, cutoff, deciding laps, circuit and marker source, telemetry coverage and outcome, is in [`results/evidence_matrix.csv`](results/evidence_matrix.csv). The before-and-after table is [`results/before_after.csv`](results/before_after.csv).

| | Before | After |
|---|---|---|
| complete | 1 | **16** |
| limited | 35 | 23 |
| rejected | 3 | **0** |
| unexplained failures | 0 | 0 |

- **Circuit markers (owner-approved metadata-only fetch):** 13 requests, one per session, all HTTP 200, recorded in [`results/circuit_marker_acquisition.csv`](results/circuit_marker_acquisition.csv). Twelve circuits returned markers. **Sakhir 2020 (outer layout)** returned none; its three battles stay `limited` with data-defined zones and no invented turn numbers. With markers, the local flag check ran everywhere else and found no new yellow-flag exposure; Baku C still has LAW's.
- **The three rejections were investigated lap by lap:**
  - **Melbourne 2026 C (ALO lap 9) and Las Vegas 2026 A (VER lap 17): genuine missing data.** Frozen car-feed frames at and after the finish line were removed (the permanent rule), so reliable telemetry ends 33 to 42 m before the line. The raw feed reaches the line; the cleaned one does not, and removed samples are never bridged.
  - **Montréal 2026 C (BOR lap 11): an implementation limit.** Nothing was removed and real samples run 0.65 s past the line. Method C, which has no timing anchor, places its last sample 2.7 m short of the reference finish station. The pair analysis required every method to cover the whole lap, so one unanchored method rejected the battle.
  - **Correction (opt-in, M04 replay unchanged):** model times are computed only where a registration covers the station, NaN elsewhere, never extrapolated. Whole-lap checks of an uncovered method are "not evaluable", not failed. The battle is `limited` (`partial_coverage`) and the missing section is stated in the reasons, `registration_coverage.csv` and the timing figure (hatched).
  - Removing that rejection exposed a second check at Montréal C: method D's track receded by 0.1 m between 0.51 and 0.64 s **after** the finish line, a smoothing end effect in the padding. The check is now evaluated over the official lap (default mode), and the stretch outside it is reported. A recession inside the lap still rejects.
- **Sochi 2020 A** was limited by an unmatched deletion of a 13:52.728 "lap" (the lap spanning the Q2 red flag). It was published at 12:50:32 UTC and Q3 started at 12:59:00. A deletion is published after its lap, so it cannot concern a Q3 lap; the rule now uses that ordering, and the same deletion published after a segment start still limits the battle. The battle is now complete.
- **What remains limited is real:**
  - telemetry gaps above the 1.5 s gap-fail rule (13 battles);
  - red-flagged segments (6);
  - partial coverage (3);
  - filled reference profile (3);
  - no markers from the provider (3);
  - intermediate tyres (2);
  - a yellow flag (1).

  No warning was suppressed and no threshold was changed.

### R5. Acceptance figures (rules frozen before the final sweep)

The rules are in [`acceptance-protocol.md`](acceptance-protocol.md), frozen before the final sweep was run. Figures: [`results/acceptance_figures.json`](results/acceptance_figures.json).

| Figure | Value |
|---|---|
| Sessions attempted / discovery ran | 13 / 13 |
| Battles attempted / analysed | 39 / 39 |
| Battles with FIA-verified classification (E1) | 39 |
| Eligible (E1 FIA, E2 valid laps, E3 adequate telemetry, E4 metadata) | 22. Ineligible: 14 on telemetry (gaps above 1.5 s or partial coverage), 3 on metadata (Sakhir) |
| **Primary: complete among eligible** | **16 of 22 = 72.7 %** |
| Secondary, labelled: complete among eligible and condition-equivalent | 16 of 16 = 100 % |
| Unexplained failures | 0 |

**The engineering target (at least 90 % on the primary figure) is not met, so under the frozen rule M07 stays open.** The six eligible battles that are not complete are all genuine environmental non-equivalence, not software defects:
- red-flagged segments: Suzuka 2025 B, Mexico City 2026 C, Sochi 2020 B;
- LAW's yellow-flag exposure: Baku 2026 C;
- intermediate tyres: Sochi 2021 B and C.

Reaching 90 % would need either sessions without such conditions, which would be choosing convenient circuits, or treating non-equivalent laps as clean, which would lower the standard. I did neither.

### R6. What M07 now supports

- One call analyses the three primary battles of any cached development session of 2020 to 2026 with a 20- or 22-car knockout field. On the 13-session panel (12 circuits, street and permanent, 3.5 to 6.2 km, dry and wet, five sessions with red flags) every battle runs, and none fails without an explanation.
- Every classification is checked field by field against the fingerprinted FIA document, and every deciding lap against the FIA time of day.
- Every battle's status says what limits it, and a battle is `complete` only when nothing does.
- Corner-level observations (speeds, events, gears, following straights) carry all-method verdicts. **No corner time difference is resolved**, and nothing here is independent validation; M06's R0 question stays open.


## 1. Summary

M07 turns three earlier milestones into one callable backend:
- **M03:** which laps decided a qualifying battle;
- **M04:** how two laps compare corner by corner;
- **M05:** which telemetry samples can be trusted.

One call takes a season and a Grand Prix, finds the pole battle and both knockout boundaries, verifies the laps that decided them, analyses those laps corner by corner, and writes tables, figures, a manifest and a report. Before M07, the M04 runner was hard-coded to Baku 2026 and read a saved M03 table; nothing now reads that table.

```python
from apex.comparison import run_qualifying_comparison

result = run_qualifying_comparison(year=2025, event="Japanese Grand Prix", battle="all",
                                   offline=True)
result.status                                   # 'complete' | 'limited' | 'rejected'
[(b.battle, b.status, [r.code for r in b.reasons]) for b in result.battles]
result.battle("A").tables["corner_summary"]     # pandas DataFrame
```

What I verified:

| Check | Result |
|---|---|
| Regression against M04 (legacy mode) | Battles A and C reproduce the eight compared published M04 tables (§5.1) to 1e-6. The calibration counts, reference length and both timing-line stations match to 1e-9. No saved M03 table is used |
| Regression against M03 | The integrated discovery reproduces the three published primary Baku battles exactly |
| Cross-season panel | Baku 2026 (22 cars) and Suzuka 2025 (20 cars, Q2 red flag) run end to end for all three battles |
| FIA verification | 13 of 13 sessions compared field by field with the fingerprinted FIA document; 12 agree on every field, Melbourne 2026 differs on three non-participants (FIA used); 78 of 78 deciding laps confirmed by FIA time of day |
| Generalisation sweep | 13 cached development sessions from 2020 to 2026, 39 battles: 16 complete, 23 limited and 0 rejected (before remediation 1, 35 and 3), every one with machine-readable reasons |
| Parity | Each battle run alone reproduces the "all" run: 8 of the 18 tables, the statuses and the reason codes, for 6 battles |
| Tests | See §9 |

The remaining limitations are in the data, not the code: telemetry gaps above the project's 1.5 s rule, red-flagged segments, intermediate tyres, one yellow flag, laps whose reliable telemetry ends before the line, and a circuit (Sakhir 2020 outer) for which the provider has no markers (R4, R5).

## 2. Scope and authority

- **Assignment:** owner assignment "M07 Comprehensive Backend Implementation" (27 Nov 2026), under decision D-010 and the approved plan in draft PR #5.
- **Battles:** D-009's three primary battles only, in Grand Prix qualifying (session `Q`):
  - A: Q3 rank 1 against Q3 rank 2;
  - B: the last driver through Q2 against the first eliminated, on their Q2 laps;
  - C: the same boundary in Q1, on their Q1 laps.
- **Out of scope:** sprint and race sessions, full-grid comparisons, user interfaces and new timing models.
- **Protected data:** M06's protected sessions stay closed, and M06 stays closed. K0 is not adopted.

## 3. Architecture

`src/apex/comparison/` contains orchestration only. Every analytical method it uses already existed and was reviewed in M03, M04 or M05. The six opt-in changes to earlier packages keep their old defaults: legacy mode and the earlier test suites show the published paths are unchanged.

| Step | Module | Existing method reused |
|---|---|---|
| Firewall, single session load, team colours, classification provenance, clock counts | `fastf1_adapter.py` (the only FastF1 import) | `apex.validation.catalogue.session_role` |
| Battles and deciding laps | `discovery.py` | `apex.qualifying` (`analyse_qualifying`, deletion matching, validity audit) |
| Cleaning before registration | `laps.py` | M05 `clean_laps` rule, equivalence-tested against the M05 script |
| Calibration and circuit model | `calibration.py` | M04 `select_calibration`, `build_circuit`; M06 seed rule |
| Pair analysis, corner and downstream tables | `analysis.py` | M04 `analyse_pair`; M05 gap-aware descriptors and `speed_at` |
| Status, outputs, report, figures | `engine.py`, `outputs.py`, `report.py`, `figures.py` | `apex.corners.style` |

## 4. Rules

### 4.1 Battle discovery and segment windows

- **Discovery:** the M03 rules are unchanged: segment ranks, knockout format from the classified field size, tie handling, deletions, validity audit and the exact millisecond match of the deciding lap.
- **Provenance of the official times:** the classification FastF1 provides (Jolpica-Ergast results), verified field by field against each session's fingerprinted FIA *Final Qualifying Classification* (R2). Where they differ, the FIA document is used (the M03 rule). A session without a verified document is `limited` (`fia_unverified`).
- **Red-flag interruptions (new rule):** M03 accepted only one `Started` event per segment. M07 adds an opt-in rule:
  - a red flag (`Aborted`) suspends the running segment, and the next `Started` resumes the same segment;
  - every other sequence of status events is rejected (`segment_sequence`);
  - each suspension records its restart time, and a battle in an interrupted segment is `limited`.

  Suzuka 2025 (Q2), Jeddah 2025 (Q3), Mexico City 2026 (Q1), Melbourne 2026 (Q1 and Q3) and Sochi 2020 (Q2) all pass through this rule.

### 4.2 Deciding-lap evidence

The deciding lap is the lap M03 matched to the official time. No other lap is ever substituted.

| Outcome | When |
|---|---|
| **Rejected** | The lap is unmatched or ambiguous |
| | It is flagged deleted on consistent evidence |
| | A race-control deletion with contradictory evidence touches it, or any other lap carrying the same official time, by match or by its stated time, so its validity or identity is unresolved |
| | Its end disagrees with an official set time |
| | Its segment disagrees with FastF1's own segment split, or it starts before its segment started |
| | It overlaps a red-flag suspension |
| | Its FastF1 `LapTime` differs from the official time |
| | Its sector times are missing or do not sum to the lap time |
| | A timing event is missing |
| **Limited** | FastF1's split is unavailable for the lap |
| | A faster lap by the same driver is not flagged deleted |
| | Another contradictory deletion names a battle driver in the battle segment |
| | M03 marked the battle for review |

### 4.3 Telemetry, calibration and registration

- **Cleaning:** before registration, every lap loses its unreliable car samples: the M04 stale-sample rules plus the M05 frozen-frame rule, repeated until nothing more is flagged. Removed samples are never bridged.
- **Calibration:** for each battle, alignment-eligible laps from teams other than the two compared, using the M06 seed rule. A reference whose length differs from the median calibration path by more than 2 % is rejected.
- **Reference profile:** in default mode it never interpolates across removed samples. Where fewer than 3 laps support part of it, the battle is `limited` and the affected zones are named.
- **Reference entry and exit:** each is the median of the calibration laps' events. A station read at a reference supported by fewer than 3 laps is reported `unsupported`.
- **Registration:** methods B, C, D and E-path, with D primary.
- **Incomplete reconstruction:** a lap whose reconstruction does not cover the whole reference lap is rejected (`registration_incomplete`). This is the M06 failure mode, where an official start or finish falls outside the cleaned telemetry.

### 4.4 Single-lap verdicts

Each quantity is labelled measured, registration-dependent or derived. A verdict needs all four registration methods.

| Quantity | Rule |
|---|---|
| Speeds | "A higher" or "B higher" only if every method is supported, all agree in sign and the smallest difference is at least the resolution: 2 km/h, plus both laps' between-sample indicators for the minimum speed. "Within resolution" needs every method below that; otherwise "method-dependent" or "unsupported" |
| Speeds read at a station | Need two time-adjacent retained samples with nothing removed between them, at most 0.6 s apart (the M05 cadence limit) |
| Event locations | An order (earlier or later) only if the two brackets are disjoint under every method **in the same direction** |
| Gear and brake duration | Every method must agree |
| Derived accelerations | Reported, never judged |

These are observations about two laps. They are not repeatability statements: M05 showed that single-lap differences often fail to repeat.

### 4.5 Following straights

- **Qualifying zones:** those whose reference straight is at least 300 m long.
- **What is compared:** speeds at the reference exit and at +50, +100 and +200 m, using the station-read rule above.
- **Profiles:** M05's classifier with the strict exit rule. Each label states how many offsets were unsupported, for example "persists (2 of 4 stations unsupported)", so a sparse profile never reads as complete.

### 4.6 Timing

- **Exact differences:** the official sector and lap differences.
- **Zone time differences** between the four registration methods are model estimates, **always reported as unresolved** together with their range across methods.
- **Why:** the only error evidence comes from withheld timing lines, one line at a time. It establishes neither the error at corner boundaries nor the error covariance the M04 heuristic assumed, and M06's R0 question is open (Codex cycle 1, finding 8).
- **Timing diagnostic:** the leave-one-team-out check is opt-in and never promotes a result. For Baku 2026 on cleaned laps, it gives a method-D SD of 56.8 ms and a mean of +21.1 ms over 338 withheld S1/S2 events, against 56.9 ms in M04 on raw laps ([`results/timing_diagnostic_baku_2026.json`](results/timing_diagnostic_baku_2026.json)). The two aggregate SDs are similar; this is not a paired comparison and does not isolate the effect of cleaning.

### 4.7 Status

- **`complete`:** no limiting reason. Individual quantities inside a complete battle can still be `unsupported` or unresolved; the status describes the comparison, not every number in it.
- **`limited`:** analysed, with at least one material limitation.
- **`rejected`:** not analysed, with a specific reason.

A session-level limitation, such as a clock-anchor mismatch, applies to every battle. Each reason has a stable code. The full list is `apex.comparison.REASONS`: 25 rejection codes, 17 limitation codes and 4 note codes.

## 5. Regression against M03 and M04

### 5.1 Legacy mode reproduces the published record

`legacy_m04=True` runs the published M04 path (it is refused for any session other than Baku 2026): raw laps, raw eligibility, no seed reordering, no gap policy, and the stored σε = 0.05688286971497657 s with the M04 zone heuristic. `tests/comparison/test_cmp_baku2026.py` runs battles A and C in this mode. These eight published tables match to 1e-6:
- zones;
- official sectors (exactly);
- checkpoints;
- zone deltas and their summary;
- event comparison;
- sampling;
- every published descriptor column of method D.

The published battle C `corner_markers.csv` also holds provider marker coordinates, which the backend deliberately does not export (M04 policy); its stations match. Calibration-lap membership and order are not compared directly; the counts, reference length and timing-line stations are.

The calibration counts, reference length and both timing-line stations match to 1e-9. The integrated discovery reproduces M03's three primary battles exactly:

| Battle | Drivers | Margin |
|---|---|---|
| A | RUS vs LEC | 837 ms |
| B | COL vs BEA | 92 ms |
| C | LAW vs BOR | 264 ms |

So the integration finds the same deciding laps, calibration laps and circuit model as the hard-coded M04 runner, without its CSV.

### 5.2 Default mode differs from M04 for documented reasons

Full table: [`results/baku_default_vs_m04.csv`](results/baku_default_vs_m04.csv). A change counts as material above 0.5 m, 0.5 km/h or 1 ms.

| Quantity (battle A, method D) | Material changes | Largest change | Cause |
|---|---|---|---|
| Lowest sampled speed | 0 of 20 | 0 | Unchanged: a measured sample |
| Minimum-speed location | 0 of 20 | 0.07 m | Registering cleaned laps (M05 D1) |
| Braking onset | 2 of 20 | 33.8 m | Two of LEC's brackets **widened** by the gap-aware rule (unobserved data inside the bracket) |
| Full throttle, pickup | 2 and 3 of 18 | 41 m, 80 m | Widened brackets (M05 amendment D) |
| Reference entry and exit | 8 and 3 of 10 zones | 3.7 m, 2.6 m | Gap-aware calibration events (Codex cycle 1, finding 5) |
| Zone boundaries | 2 of 10 | 135 m | A boundary on a flat-out section moved, because the gap-aware reference profile has a nearly flat maximum there |
| Zone time, method D | 4 of 10 | 75 ms | The moved boundary changes the zone's model time |
| Zones "indicative" | 1 → 0 | n/a | The M07 timing rule (§4.6) |
| Official sector gaps | 0 | 0 | Unchanged |

Battle C behaves the same way: no lowest sampled speed changes, and its zone times differ by at most 0.09 ms.

## 6. Cross-season verification

### 6.1 Panel

Canada 2024, the third proposed panel case, is not cached. It was **not** downloaded and was not silently replaced (§12).

| Session | Battle | Drivers | Margin (ms) | Status | Limiting reasons |
|---|---|---|---|---|---|
| Baku 2026, 22 cars | A, Q3 | RUS vs LEC | 837 | **complete** | none |
| | B, Q2 | COL vs BEA | 92 | limited | BEA's lap has a 1.64 s gap between car samples (above the 1.5 s rule) |
| | C, Q1 | LAW vs BOR | 264 | limited | LAW passed yellow-flagged marshal sectors 4 and 5 (as M04 found) |
| Suzuka 2025, 20 cars | A, Q3 | VER vs NOR | 12 | limited | NOR's lap has a 1.52 s gap |
| | B, Q2 | ALB vs GAS | 39 | limited | Q2 was red-flagged |
| | C, Q1 | LAW vs HUL | 16 | **complete** | none (markers fetched; no flag overlaps either lap) |

Each battle produced every table and the full figure set: 9 figures at Baku (10 zones, so two atlas pages) and 8 at Suzuka (6 zones).

### 6.2 Generalisation sweep

All 39 battles of the 13 cached development sessions are in [`results/verification_summary.csv`](results/verification_summary.csv). The coverage:
- seasons 2020, 2021, 2022, 2025 and 2026;
- 20- and 22-car fields;
- a wet session (Sochi 2021);
- five red-flagged sessions.

| Outcome | Battles | Reasons |
|---|---|---|
| complete | 16 | Baku A; Suzuka C; Montréal A; Melbourne B; Marina Bay A; Mexico City B; Jeddah B, C; Le Castellet A, B; Portimão A, B, C; Sochi 2021 A; Sochi 2020 A, C |
| limited | 23 | Telemetry gaps above 1.5 s (13), red-flagged segment (6), partial coverage (3: Montréal C, Melbourne C, Las Vegas A), filled reference profile (3), no provider markers (3: Sakhir), intermediate tyres (2: Sochi 2021 B, C), yellow-flag exposure (1: Baku C) |
| rejected | 0 | Before remediation 3 (R4) |

No session or battle was rejected. Every battle the backend analysed has its tables and figures in `outputs/generated/m07/` (git-ignored). Every run is reproducible from the offline cache with `python scripts/m07_verification.py sweep`.

### 6.3 Parity

Running A, B and C one at a time reproduces the "all" run for Baku and Suzuka: the statuses, the reason codes and eight of the 18 tables (official sectors, zones, corners, corner summary, downstream, zone times, checkpoints, lap quality) are identical, numeric columns to 1e-9 ([`results/parity.csv`](results/parity.csv)). The parity script exits with an error on any difference, including a table missing from both runs.

## 7. What the panel battles show

**These are observations about two laps each, at one session each.** They do not separate driver, car, set-up, tyres or track evolution, and no corner time difference is resolved.

**Baku 2026, battle A** (RUS 1:42.526 against LEC 1:43.363, Q3):
- **Official sector gaps:** −70 ms (S1), −414 ms (S2) and −353 ms (S3). RUS was faster in every sector.
- **Lowest sampled speed:** RUS's is higher at T1, T2, T4 and T8–T10 (+3 to +5 km/h) and at T16 (+9 km/h); LEC's is higher at T5–T6 (−6 km/h). At T16, RUS was in 3rd gear and LEC in 2nd. M05 found that pattern on every lap of both drivers, so here it is a repeat, not a new finding.
- **Braking:** RUS braked earlier at T3 and T11–T12, by 30 m and 38 m. Both are registration-dependent brackets that are disjoint under all four methods.
- **Unresolved:** 49 of the corner quantities, and all 10 zone times.

**Suzuka 2025, battle A** (VER 1:26.983 against NOR 1:26.995, Q3):
- **Official sector gaps:** NOR was faster in S1 (+29 ms) and S2 (+54 ms); VER was faster in S3 (−95 ms).
- **Lowest sampled speed:** NOR's is higher in four of six zones (by 3 to 8 km/h). VER's is higher in Z4 (+3 km/h), which from the map is the hairpin; without markers that identification is visual.
- **Braking:** VER braked later into the last two zones (Z5 and Z6, by 48 m and 30 m).
- **Corner names:** without circuit markers the zones carry no turn names.
- **Unresolved:** all 6 zone times.

The battle reports in [`runs/`](runs/) list every quantity that clears the rules, with its kind and the range across methods.

## 8. Outputs and reproducibility

**Output layout** (`outputs/generated/m07/<year>/<event>/`):
- `session.json` and `report.md` for the session;
- `battles.csv`, `selected_laps.csv`, the lap validity audit, deletions, the lap-cleaning audit and calibration eligibility;
- `manifest.json`, which records the request, git commit and dirty flag, package versions, the SHA-256 of every output, and an inventory (with SHA-256) of the session's FastF1 cache folder (an inventory, not a trace of which files FastF1 read);
- a `.apex-m07-run` ownership marker: the backend only ever deletes a folder that carries it, and a single-battle run writes to its own folder (`<event>-battle-B`);
- one folder per battle, holding `battle.json`, `report.md`, 18 tables and `figures/`.

Nothing has to be unpickled. Each run deletes its own previous outputs first, so the manifest describes only that run. The published folders in [`runs/`](runs/) are selected snapshots of the scratch runs, written by `python scripts/m07_verification.py publish`: each has a `SNAPSHOT.json` hashing exactly the published files, and `runtime_manifest.json` is the scratch run's own manifest.

**Reproduce the record** (offline, from the repository root; nothing is downloaded):

```bash
python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix"   # one session
python -m apex.comparison --year 2025 --event "Japanese Grand Prix" --battle A
python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix" --legacy-m04 --no-figures
python scripts/m07_verification.py sweep        # all 13 cached sessions (about 45 min)
python scripts/m07_verification.py parity       # exits non-zero on any difference
python scripts/m07_verification.py summary
python scripts/m07_verification.py compare-m04
python scripts/m07_verification.py publish      # copy the panel snapshots into docs/
```

`--timing-check` adds the leave-one-team-out diagnostic, which takes about 20 minutes per session. `--online` would allow FastF1 downloads and needs owner authorisation.

## 9. Tests and checks

| Suite | Tests | What it covers |
|---|---|---|
| `tests/comparison/test_cmp_rules.py` | 36 | Single-lap verdicts, the direction rule, the cadence rule, state reading, the zone-time rule, the consistency split, status aggregation, the request contract |
| `tests/comparison/test_cmp_laps.py` | 22 | Cleaning equivalence with M05 (6 seeds), the firewall (8 protected sessions refused before FastF1 is touched), incident times in UTC, classification provenance |
| `tests/comparison/test_cmp_battle.py` | 39 | The end-to-end battle pipeline on synthetic known-answer laps (status, signs, calibration exclusion, full figure inventory), and the failure matrix: not comparable, unmatched, ambiguous, deleted, set-time mismatch, wrong segment, suspension, early start, missing split, contradictory deletions, identity mismatch, missing telemetry, missing sectors, insufficient calibration, wet tyres, incomplete registration. Remediation: the equal-time substitution reproduced through the M03 selector, car numbers with a leading zero, deletions published before the segment, markers from another circuit (identity and geometry), two events in one process, partial coverage |
| `tests/comparison/test_cmp_fia.py` | 18 | The FIA sheet parser (formats with and without the 107 % column, status words, unclassified sections, refusals), the FIA classification (unclassified drivers, times of day across midnight), field, boundary and tie checks, the reasons, the committed registry, and the Baku parser check against M03's hand transcription (local files only) |
| `tests/comparison/test_cmp_engine.py` | 10 | Missing race control, clock failure diagnostics, lap-derived classification, stale-output removal, firewall on a passed-in session |
| `tests/comparison/test_cmp_baku2026.py` | 4 | The legacy regression in §5.1 (needs the local cache; skipped in CI) |
| `tests/qualifying/test_q_segment_windows.py` | 11 | Segment windows with and without the interruption rule |

Full suite after remediation (28 Nov 2026): **504 passed, 0 failed** (9 min 16 s), Ruff clean. `tests/qualifying/test_q_laps.py` gained the leading-zero test. The suites for the earlier packages (`tests/corners`, `tests/repeatability`, `tests/qualifying`) pass unchanged.

**I inspected every figure type visually** on Suzuka and Baku, and corrected six issues before publication:
- the status header was drawn before the final status was known;
- empty space around the maps;
- label collisions;
- one shared resolution band instead of a band per row;
- an over-read downstream profile;
- crowded corner labels.

## 10. Independent review

Bounded Codex cycles, all read-only; details in [review.md](review.md).

| Cycle | Verdict | Findings | Handling |
|---|---|---|---|
| 1 (plan) | "Revise before implementation" | 10 (5 blocking) | All addressed |
| 2 (implementation) | "Revise before acceptance" | 10 (3 blocking) | All fixed test-first |
| 3 (documentation and final check) | "Revise before accepting M07" | 11 (1 blocking) | All corrected afterwards; no fourth cycle (protocol limit) |
| Closure review of the cycle-3 blocking finding (owner-authorised exception) | **"CLOSURE: NOT VERIFIED"** | 1 remaining defect (car numbers compared as text) | Corrected test-first afterwards; not re-reviewed (R1) |

**What cycle 1 led to:**
- the zone-time rule;
- gap-aware calibration;
- the deciding-lap evidence rules;
- the split between blocking and local consistency checks.

**What cycle 2 led to:**
- suspension intervals;
- unresolved validity after contradictory deletions;
- provenance taken from FastF1's own fallback;
- clock diagnostics kept on rejection;
- support for the reference profile and phases;
- cadence everywhere;
- all-method verdicts for gear and brake duration;
- removal of stale outputs;
- a stronger regression and the parity gate.

Codex also checked one number against the raw cache: the Suzuka battle A Z1 lowest speeds of 178 and 184 km/h.

## 11. Limitations and engineering assessment

**Scientific limits:**
- One lap per driver; observations, not traits.
- Brake is an on/off status and throttle is the pedal channel.
- Stations are registration estimates and the four methods are related.
- The reference line is not a measured racing line.
- The minimum-speed location is not a surveyed apex.
- No corner time difference is resolved, and no claim about cause or skill is made.

**Limits of the backend:**
- **Circuit markers:** fetched for 12 of 13 circuits; the provider has none for Sakhir 2020 (outer layout).
- **Partial coverage:** a lap whose reliable telemetry ends before the line is analysed only where it is covered; the missing section has no model times.
- **Alignment priors:** the car-feed lag (0.09 s, M02a), the position jitter (0.033 s) and `lam_c` (1e7, both Suzuka, M02b) are global settings, not fitted per circuit.
- **FIA documents:** the parser reads the 2020 to 2026 sheet layout; a different layout is refused, not guessed. FIA agreement is agreement between records of the same official timing.
- **Interruption rule:** it handles well-formed red-flag sequences only. A segment that ends while suspended is rejected.
- **Classification provenance:** the check wraps a private FastF1 method, which a FastF1 upgrade could change; an unknown origin is reported as `limited`.
- **Zones:** each battle has its own reference built without the compared teams, so zone numbers are not comparable across battles of one session.
- **Thresholds:** the 2 % reference tolerance, the 10 % removal threshold, the 1.5 s gap rule and the 20-lap, 5-team calibration preference are engineering choices. Every run records the values behind them.
- **Coverage:** formats are those of `apex.qualifying.rules` (20, 22 or 24 cars, knockout from 2006). Earlier formats, 2016 rounds 1 and 2, and other field sizes are rejected.

**Engineering quality:**
- Each step is a small module that reuses an existing, reviewed method.
- Earlier packages changed only through opt-in parameters, and legacy mode proves the old paths are intact.
- Every failure becomes a coded reason rather than an exception or a silent substitution.
- Outputs are plain CSV, JSON and PNG with a hashed manifest.
- Long runs are deterministic: parity is exact.

## 12. Owner decisions

1. **Acceptance.** Under the frozen rule M07 stays open (72.7 % against the 90 % target; R5). Decide whether environmental non-equivalence should count against the target, which would be a protocol amendment, recorded as such, or whether M07 should stay open.
2. **Closure finding.** Decide whether the car-number correction made after the closure review needs a further independent check.
3. **Canada 2024 qualifying.** Still not cached and not downloaded; authorise it if the original third panel case is wanted.
4. **Merge.** The branch is pushed for review only; merging is the owner's decision.
