# M07 independent review record

Process: independent review protocol. Codex works read-only and reviews; I implement and integrate. At most three substantive cycles.

## Cycle 1: plan review (27 Nov 2026)

- **Job:** `task-mwzgxejo-1ytqgc`, Codex session `01a21ed1-d51f-7b13-9f9a-1ed5e4626242`.
- **Scope:** [`design.md`](design.md) against the code and the cached sessions, read-only.
- **Verdict:** "revise before implementation". Ten findings, five of them blocking.

| # | Finding (Codex) | Class, severity | My response | Evidence of the fix |
|---|---|---|---|---|
| 1 | The restart rule finds Suzuka's three segments, but segment *membership* at boundaries needs its own rule (rows ending during a suspension, late rows after the next start) | Verified defect, blocking | Segment identity stays M03's start-based assignment (it agreed with FastF1's own split on all 292 Suzuka rows). A deciding lap is now **rejected** if its segment disagrees with FastF1's split (`lap_segment_conflict`) or if it overlaps a red-flag suspension (`lap_spans_suspension`). A segment that ends while suspended stays unsupported (`segment_sequence`) | `tests/comparison/test_cmp_battle.py::test_lap_in_the_wrong_segment_is_rejected`, `::test_lap_spanning_a_red_flag_is_rejected`; `tests/qualifying/test_q_segment_windows.py` |
| 2 | Ordinal clock pairing breaks if a restart message is missing (1,020 s spread) and can silently drop a pair | Verified defect, important | A broken pairing already raises and is reported as `session_clock` (rejected). I now record the counts of status events and race-control messages, the number of pairs and their spread in every run, and add a `clock_anchor_mismatch` note when the counts differ. Segment assignment stays on the relative clock | `session.json` → `clock` |
| 3 | Deletion matching can invalidate the wrong lap, and a deleted deciding lap could pass as `limited` | Verified defect, blocking | A deciding lap flagged deleted by race control or the provider is **rejected** (`deciding_lap_deleted`), as is a set-time mismatch (`lap_not_identified`). A deletion naming a battle driver that is unmatched, ambiguous or contradicts its lap's time makes the battle `limited` (`deletion_evidence_conflict`). An official-order tie and a faster undeleted lap stay `limited` | `test_cmp_battle.py::test_invalid_deciding_lap_is_rejected_never_substituted` (5 cases), `::test_contradictory_deletion_evidence_limits_the_battle`, `::test_faster_undeleted_lap_limits_the_battle`, `::test_official_order_tie_needs_review_is_limited` |
| 4 | Legacy replay is feasible, but the regression was under-specified (ordered calibration, stored σε value, supplemental row) | Verified defect, important | Legacy mode uses the stored σε (0.05688286971497657 s), raw laps, raw eligibility, no seed reordering and the published descriptor path. It reproduces every published M04 battle A and C table to 1e-6 and the three primary M03 battles exactly (the approved supplemental row is excluded by filtering, not by enabling it) | `tests/comparison/test_cmp_baku2026.py` (3 tests) |
| 5 | Cleaned laps still pass through `build_circuit`, whose profile and reference phases bridge removed samples | Verified defect, blocking | Opt-in `gaps=` in `build_circuit`, `removed_list=` in `reference_profile` and `removed_after=` in `resample_on_stations`: in the default mode the reference profile never interpolates across removed samples, and the reference entry and exit phases use the gap-aware descriptor rules. Profile support is recorded (`profile_points_filled`, note `reference_profile_filled`). Defaults unchanged, so M04 and M05 replay exactly | `tests/corners` (136 pass unchanged); `test_cmp_baku2026.py` |
| 6 | The status table treats hard evidence failures and local caveats alike; thresholds lack a basis | Methodological, blocking | Consistency checks are split. A sector-sum, zone-partition, zone-sum, D-reproduction or monotonicity failure **rejects** the battle (`internal_inconsistency`); missing descriptors in a zone are `limited`. Missing timing anchors reject (`lap_anchor_missing`). A session whose classification FastF1 would derive from lap times is rejected (`classification_unavailable`). Missing race control or circuit markers are `limited`. The gap limit now reuses the project's existing alignment gap-fail rule (1.5 s, `SectionThresholds`). The 10 % removal and the 20-lap and 5-team calibration preferences remain engineering diagnostics that can only make a battle `limited`, and every run reports the values behind them | `test_cmp_rules.py::test_consistency_failures_split_into_blocking_and_local` |
| 7 | `all_methods_disjoint` does not check direction | Verified defect, important | My station rule already required one direction under every method; a test now pins the reversal case | `test_cmp_rules.py::test_station_verdict_needs_every_method_and_one_direction` |
| 8 | The 4σε rule would promote modelled corner times on evidence M06 does not support | Methodological, blocking | Accepted. In the default mode every zone time difference is reported as **unresolved** with its method range; nothing is promoted. The leave-one-team-out check is an opt-in development diagnostic and no value is carried over between sessions. Legacy mode keeps the M04 heuristic only to replay M04 | `test_cmp_rules.py::test_zone_times_are_never_promoted_in_default_mode` |
| 9 | A downstream speed can be interpolated across a natural 110 m feed gap | Verified defect, important | Station-read speeds (entry, exit, zone end and the following straight) now also need their bracketing samples within 0.6 s of each other (the M05 cadence limit), and both laps supported at the station | `test_cmp_rules.py::test_speed_on_rejects_a_natural_feed_gap_above_the_cadence_limit` |
| 10 | Acceptance gates for the panel were not testable as written | Documentation, important | The acceptance definition, the synthetic failure matrix, A/B/C parity and the figure inventory are in the [report](report.md) | `tests/comparison/` |

## Cycle 2: implementation review (27 Nov 2026)

- **Job:** `task-mwzj2jb4-lglfll`, Codex session `01a21f08-bcb2-7690-942f-5a4ef12bc5c4`.
- **Scope:** the working tree, read-only (the new `src/apex/comparison/` package, the opt-in changes to earlier packages, tests and the verification script).
- **What Codex confirmed:**
  - 298 tests ran offline and all passed.
  - Every earlier code path is unchanged at its defaults.
  - One published number matches the raw cache: Suzuka 2025 battle A, Z1 lowest sampled speed VER 178 km/h and NOR 184 km/h, so A minus B = −6 km/h.
- **Verdict:** "revise before acceptance". Ten findings, three of them blocking.
- **Outcome:** all ten were fixed test-first, and the new tests fail on the cycle-1 code.

| # | Finding (Codex) | Class, severity | Correction | Regression tests |
|---|---|---|---|---|
| 1 | A lap lying wholly inside a red-flag suspension passed, because only the abort time was checked. A missing FastF1 split gave no reason | Verified defect, blocking | Segment windows now record the restart of each suspension. A lap overlapping [abort, restart] is rejected, and so is a lap that starts before its segment. A missing FastF1 split makes the battle `limited` (`segment_not_corroborated`) | `test_q_segment_windows.py::test_suspension_intervals_carry_their_restart_times`; `test_cmp_battle.py::test_lap_wholly_inside_a_suspension_is_rejected`, `::test_lap_after_the_restart_is_accepted`, `::test_lap_starting_before_its_segment_is_rejected`, `::test_missing_fastf1_split_leaves_the_segment_uncorroborated` |
| 2 | A deletion whose stated time contradicts its matched lap still invalidated that lap upstream, so M07 could reject the right lap as "deleted" | Verified defect, blocking | A contradictory deletion (unmatched, or with a stated time that disagrees with its lap) that touches the deciding lap, by match or by stated time, now gives `lap_validity_unresolved` (rejected) instead of `deciding_lap_deleted`. A consistent deletion still gives `deciding_lap_deleted`. Other contradictory deletions in the battle segment keep the battle `limited` | `::test_contradictory_deletion_on_the_deciding_lap_leaves_validity_unresolved`, `::test_deletion_stating_the_deciding_time_but_matched_elsewhere_is_unresolved`, `::test_consistent_deletion_of_the_deciding_lap_is_a_deleted_lap` |
| 3 | `DriverId` does not establish classification provenance (false rejects and false accepts) | Verified defect, blocking | Before loading, the adapter wraps FastF1's own fallback (`_calculate_quali_like_session_results`) on the session instance. It records whether FastF1 actually derived the results (every position missing). Derived results are rejected; an unknown origin (a session not loaded by the backend) is `limited`. This depends on a private FastF1 method, which is documented | `test_cmp_laps.py::test_provenance_*` (3), `test_cmp_engine.py::test_lap_derived_classification_is_rejected` |
| 4 | Clock failures lost their evidence or were mislabelled; any discovery `ValueError` became `session_clock` | Verified defect, important | Clock counts are taken before discovery and kept on every rejection. A session with no race-control messages has its own rejection (`race_control_missing`). An estimator failure is `session_clock`, reported with the counts. Any other discovery failure is `discovery_error`. When the anchor counts differ, ordinal pairing may mispair events, so every battle becomes `limited` | `test_cmp_engine.py` (4 tests) |
| 5 | The aggregate reference profile filled points with no supporting lap before zone detection, and reference phases could rest on one lap | Verified defect, important | Filled profile points now make the battle `limited` and name the affected zones. Support for the reference entry and exit (number of calibration laps) is recorded per zone. Speeds read at a reference station supported by fewer than 3 laps are reported `unsupported` | Baku replay (`reference_phase_thin` appears where a zone has thin support) |
| 6 | Cadence protection differed between tables and figures (gear reading, map and overlay resampling) | Verified defect, important | `state_on` applies the 0.6 s limit, and figure resampling uses the same holes as the tables (removed data, or a feed gap above 0.6 s) | `test_cmp_rules.py::test_state_on_respects_the_cadence_limit` |
| 7 | Gear and brake-duration verdicts used method D only; a speed window was mislabelled; the exported event table ignores direction | Verified defect, important | Gear and brake-duration verdicts need every method to agree; otherwise they are `method-dependent` or `unsupported`. The quantity is renamed "highest sampled speed from the minimum to the zone end". `event_comparison` gains a `same_direction` column, and the M04 columns are unchanged | `::test_gear_verdict_needs_every_method` (4 cases) |
| 8 | `[3, 3, 3, 1]` km/h read as "within resolution"; sparse downstream profiles read as complete | Methodological, important | A difference that clears the resolution under only some methods is `method-dependent`; "within resolution" needs every method below it. Profile labels state how many offsets were unsupported, for example "persists (2 of 4 stations unsupported)" | `::test_speed_clearing_under_three_methods_only_is_not_within_resolution`, `::test_profile_label_reports_unsupported_stations` |
| 9 | Stale files survived a rerun and entered the manifest; early rejections wrote no record; a battle failing a blocking check kept its tables | Verified defect, important | Each run removes its own previous folder, and only a folder holding the backend's `session.json` or `manifest.json`. Every rejection writes `session.json`, `report.md` and `manifest.json`. After a blocking consistency failure, only the consistency table is kept | `test_cmp_engine.py::test_a_rerun_removes_the_previous_runs_files`, `::test_clear_run_dir_never_touches_a_folder_it_did_not_write` |
| 10 | Replay and acceptance claims exceeded the checks | Documentation, important | The legacy regression now runs battles A and C and compares every published descriptor column. It asserts the calibration counts, reference length and both timing-line stations to 1e-9. The parity script exits non-zero on any difference, the synthetic figure test asserts the full figure inventory, and the report exists | `test_cmp_baku2026.py` (4 tests), `test_cmp_battle.py::test_figures_render_for_a_synthetic_battle` |

All outputs were regenerated with the corrected code after cycle 2.

## Cycle 3: documentation, interpretation and closure of cycle 2 (27 to 28 Nov 2026)

- **Job:** `task-mwzodmgb-g5fd79`, Codex session `01a21f90-cb30-79a1-bc8b-61007b9d2414`. This is the last of the three permitted cycles.
- **Scope:** read-only.
- **What Codex checked:**
  - It opened all 11 gallery figures, ran 65 tests and collected 465.
  - It confirmed the six panel battles (drivers, laps, margins, statuses), the 9 and 8 figure counts, the 1.64 s and 1.52 s gaps, the default-versus-M04 changes and every published minimum-speed sign and braking-order attribution.
  - It confirmed that all 281 default zone times are unresolved, that no M01 to M06 record changed, and that no absolute path, personal data or em dash appears in the M07 documents.
- **Verdict:** "revise before accepting M07". Eleven findings: one blocking, nine important and one minor.
- **No further cycle:** all eleven were corrected after the review, as below. The protocol limit means no further review cycle was run; the corrections are recorded here for the owner.

| # | Finding (Codex) | Class, severity | Correction |
|---|---|---|---|
| 1 | A contradictory deletion matched to one of several equal-time laps let the selector choose another lap (a substitution) | Verified defect, blocking | Contradictory evidence touching ANY lap that carries the official time now rejects the battle (`lap_validity_unresolved`). Test: `test_cmp_battle.py::test_contradictory_deletion_on_an_equal_time_candidate_rejects` |
| 2 | Without marshal-sector markers, the report said no yellow flag overlapped either lap | Verified defect, important | The exposure table and report now say "not checked". A battle with corner markers but no marshal-sector markers is `limited`. The Baku C wording now names the method (method D, widened sector spans; yellow in MS4, double yellow in MS5). Tests: `::test_flag_check_without_marshal_sectors_is_not_a_negative_result` and the synthetic complete case, which now has marshal-sector markers |
| 3 | Stale files after unavailable reruns; folder ownership inferred from a generic file name; a single-battle run replaced the all-battle folder; write errors raised | Verified defect, important | The backend writes an ownership marker and only ever removes a folder that carries it. A foreign non-empty folder gives `output_conflict`. Single-battle runs get their own folder (`-battle-X`). An unavailable session leaves a rejection record. Write failures become `output_error`. Legacy mode is refused outside Baku 2026 (`legacy_not_applicable`). Tests: 4 in `test_cmp_engine.py` |
| 4 | Thin reference support was not applied to the entry gear or the following straight | Verified defect, important | Both are now `unsupported` when the reference entry or exit rests on fewer than 3 calibration laps. A `complete` battle can still contain unsupported quantities; the report says so |
| 5 | Gear "differs" when methods swap the pair; profile labels hid method-dependent stations; "persists" could rest on the exit alone | Verified defect, important | Gear needs the same pair under every method. Labels now count stations that are "unsupported or method-dependent", and fewer than two supported stations give "insufficient support". Tests: `test_cmp_rules.py` (gear swap, profile cases) |
| 6 | The regression and parity claims were broader than the checks | Documentation, important | The report names exactly what is compared: eight tables in the M04 replay (the published battle C marker coordinates are deliberately not exported), and eight of 18 tables plus statuses and reason codes in parity. A table absent from both runs now fails the parity gate (test `::test_parity_gate_fails_on_any_difference_or_absence`) |
| 7 | The published run folders reused manifests describing other file sets | Verified defect, important | `scripts/m07_verification.py publish` writes a `SNAPSHOT.json` hashing exactly the published files and keeps the scratch manifest as `runtime_manifest.json`. The report states that the cache inventory lists the session's cache folder, not the files FastF1 actually read |
| 8 | "Verified against official timing" needs a provenance qualifier; the marker remedy was oversold | Methodological, important | The documents state that only Baku is cross-checked against an FIA document, and give the number of limited battles whose ONLY limitation is missing markers (outcome after fetching unknown) |
| 9 | Sweep details: counts mixed limited and rejected battles; one shortfall range wrong; one deletion attribution unsupported | Documentation, minor | Counts restated from the regenerated table; shortfall range and wording corrected |
| 10 | Gallery wording on registration and causes; the timing figure's "or nearly so" | Methodological, important | Captions describe what each figure computes. The timing figure now states that methods other than D can miss the official gaps by tens of milliseconds (for example, Suzuka B method C misses S2 by 63 ms). "Hairpin" is marked as a visual identification |
| 11 | The unresolved-timing rule needed an explicit legacy boundary; 56.8 against 56.9 ms is not a paired test | Methodological, important | The decision log and the project instructions say "default mode". Legacy mode is restricted to Baku 2026. The timing comparison is described as similar aggregate SDs, not a paired equivalence |

All outputs were regenerated with the corrected code after cycle 3.

## Closure review of the cycle-3 blocking finding (28 Nov 2026, owner-authorised exception)

- **Authority:** the owner's remediation assignment of 28 November 2026 authorised one narrowly scoped, read-only closure review under the unresolved-blocker exception to the three-cycle limit (`docs/agent-collaboration.md`, section 7). It covered only cycle-3 finding 1.
- **Job:** `task-mx0m4hee-wpq13v`, read-only, no files modified, no data downloaded.
- **What the coding assistant did first:** reproduced the defect on the real M03 path (`validity_audit` and `select_counted_lap`). The selector returns the other equal-time lap with status `matched` and no note. The pre-correction rule (no candidate laps) does not reject; the corrected rule rejects with `lap_validity_unresolved`. Test: `test_cmp_battle.py::test_equal_time_substitution_reproduced_through_the_m03_selector`, with two boundary tests (a consistent deletion of one equal-time lap is not a substitution; an unmatched deletion stating the official time touches every candidate).
- **Verdict, exactly as given:** **"CLOSURE: NOT VERIFIED"**.
  - Codex confirmed that the original defect path is fixed, including a set-time disambiguation, a cross-segment match and a missing time-agreement case.
  - **One remaining verified defect:** race-control car numbers were compared as text. A deletion for `CAR 04` was ignored when the provider writes the car as `4`. Codex reproduced it through `run_battle`: an unmatched deletion stating the official time was dropped, the selector chose the other equal-time lap and the battle finished `complete`.
  - Out of scope, noted by Codex: the contradiction helper also receives reinstatement records. This makes the rule stricter, never looser, and is left as it is.
  - Tests in Codex's read-only sandbox: 115 passed; 18 setup errors came from temporary-directory fixtures the sandbox blocks.
- **Correction after the closure review (test-first):** the M03 deletion parser now stores car numbers without leading zeros (`CAR 04` is car `4`), and the M07 evidence gate compares car numbers as numbers. Tests: `tests/qualifying/test_q_laps.py::test_car_number_with_a_leading_zero_is_the_same_car` and `test_cmp_battle.py::test_deletion_naming_the_car_with_a_leading_zero_still_reaches_the_evidence_gate`, both failing before the fix and passing after. The M03 Baku regression tests still pass.
- **Status of the finding:** corrected, **not independently re-verified**. The owner authorised one closure review, so no second one was run. The finding is therefore reported as corrected by the implementer and awaiting the owner's decision on a further check, not as closed.

## Focused check for closure (28 Nov 2026, owner-authorised in the final M07 assignment)

- **Job:** `task-mx0tc2kz-61t17t`, read-only. Its scope:
  - the car-number correction left unverified by the closure review;
  - material changes to the deciding-lap validity rules;
  - the new separation of context (red flags, yellow flags, weather) from limitations.
- **Verdict, exactly as given:** **"NOT VERIFIED"**.
- **What Codex confirmed:**
  - `CAR 04` now matches car 4;
  - a deciding lap crossing a suspension and missing telemetry still reject, and partial coverage still limits;
  - a detected yellow flag propagates consistently to `corner_summary`, `corners`, `downstream` and `zone_time_summary`.

| # | Finding (Codex) | Class | Correction | Regression test (`test_cmp_battle.py` unless stated) |
|---|---|---|---|---|
| A1 | `car_number("04.00")` stayed `"04.00"`; `CAR 04.0` messages and FIA rows `04.0` were skipped or refused | Verified defect | `car_number` accepts any `.0` form; the race-control and FIA number patterns accept it | `::test_float_form_car_numbers_are_canonical_at_every_ingestion_point` |
| A2 | Frames keyed `"04"` and `"4"` did not join in the deletion matcher, the validity audit or the gate's segment lookup | Verified defect | Every join maps both sides through `car_number` | `::test_mixed_format_frames_still_join_on_the_same_car`, `::test_deletion_matched_to_another_segment_with_a_padded_number_does_not_limit` |
| B1 | The publication cutoff used the segment start, so it could hide a deletion of a lap that began just before the segment and was assigned to it by its finish time | Verified defect | The cutoff uses the driver's earliest known lap start in the segment (the segment start only when lap starts are unknown) | `::test_cutoff_uses_the_drivers_earliest_lap_in_the_segment` |
| B2 | The equal-time branch ignored publication order | Methodological | A stated-time match is ignored only when published before every candidate lap started | `::test_equal_time_deletion_published_before_the_candidates_started_is_not_touching` |
| C1 | The red-flag timeline lost an attempt without an end time (no segment label); a suspension without a restart time raised `TypeError` in the gate | Verified defect | Laps are selected by start time within the segment window; a missing restart is open-ended | `::test_attempt_without_an_end_time_appears_in_the_red_flag_timeline`, `::test_suspension_without_a_restart_is_open_ended` |
| C2 | A yellow flag on the lap-start half of a marshal sector spanning the finish line was missed (M04 checks one passage) | Verified defect | Default mode checks both halves of a wrapped span; legacy mode keeps M04 | `::test_yellow_in_the_lap_start_half_of_a_wrapped_sector_is_found` |
| C3 | Unknown rainfall became `True`; a missing compound became `"nan"` and triggered `tyre_compounds_differ`; weather and laps used different clock origins | Verified defect | Unknown rainfall stays unknown; a missing compound is none; weather uses the laps' session clock | `::test_unknown_rainfall_and_missing_compound_are_not_evidence`, `::test_weather_uses_the_laps_session_clock` |

These regression tests were written after the corrections, from Codex's own failing inputs. They were not written before the fix. The wrapped-sector test also runs the M04 path and shows that it misses the exposure.

**Confirmation of the corrections, first attempt** (job `task-mx0tront-h5p5ts`, read-only, scope limited to the findings above):
- Verdict line: **"NOT CONFIRMED"**.
- Its findings were never read. The watcher relayed only the verdict line, and the job log was cleared before I opened it.
- I did not guess what it found. I repeated the check with a wider, written scope (next section) and kept that result on disk.

## Closure check (job `task-mx15lm2o-xr75s1`, read-only)

**Scope:**
- the seven corrections above, each rerun with a new input of Codex's own;
- the hand-transcription reader `read_transcription` (new);
- the season-specific identical-times citation, with the Canada 2024 tie (new);
- the separation of context from limitations.

**Verdict, exactly as given:** **"CLOSURE CHECK: NOT CONFIRMED"**.

| Item | Codex verdict | Evidence Codex gave |
|---|---|---|
| A1 | Confirmed | `07.00` becomes `7` in the helper, in a `CAR 07.00` deletion and in an FIA row; both parsers keep `07.00` as the raw value |
| A2 | **Not confirmed: verified defect** | Deciding car `7`, audit keyed `07` with a Q3 lap 9 at 95,000 ms, a contradictory `07` deletion stating 95,000 ms but matched to Q2 lap 6: the gate returned nothing. The in-segment stated-time clause still compared `audit.driver_number == lap.driver_number` as text |
| B1 | Confirmed | With every lap start missing, a deletion 1 s before the segment start is ignored; the same deletion at the segment start limits the battle |
| B2 | **Not confirmed: methodological concern** | Equal-time candidates 7 and 8, lap 7 starting at 14:10:00, lap 8's start unknown, a deletion stating the official time published at 14:01:00: it was ignored, although publication before lap 8 cannot be established |
| C1 | Confirmed | An unlabelled lap in progress appears in the timeline with no restart; a lap ending exactly at the flag is accepted |
| C2 | Confirmed | A 5,700–6,300 m sector on a 6,000 m lap: yellows at 2–3 s and 97–99 s are both found, a control at 40–45 s is not |
| C3 | Confirmed | All-NaN rainfall stays unknown; a padded `" nan "` compound becomes none; weather follows the laps' clock |
| Transcription reader | **Not confirmed: verified defect** | The hand-transcription test passed. But a parsed sheet read back turned a classified driver's empty `section` (`""`) into `None` |
| Season tie citation and Canada 2024 | Confirmed | 2024 cites Issue 4, Art. 39.4(a)(iv). A replay of the Canada Q3 1:12.000 tie ranks RUS before VER under either input row order and either starting-grid order; reversed FIA positions give `disagree` |
| Context separation | Confirmed | A red flag after both laps, wet tyres, intermediates, rainfall and local yellows each give notes and keep `complete`; an overlapping deciding lap is rejected (`lap_spans_suspension`); only affected zones carry `flag_context` |

**Corrections.** Each regression test was written from Codex's failing input and failed before its correction.

| Item | Correction | Regression test |
|---|---|---|
| A2 | The stated-time clause joins through the canonical car number | `test_cmp_battle.py::test_stated_time_conflict_in_the_battle_segment_joins_padded_audit_numbers` |
| B2 | An earliest start counts only when it is established. If any candidate's start is unknown, publication order is unknown and the deletion is not ignored. The publication cutoff uses the earlier of the known starts and the segment start | `test_cmp_battle.py::test_publication_order_is_unknown_when_a_candidate_start_is_unknown` |
| Transcription reader | `""` is kept for a classified driver with no section heading. An unclassified row's missing heading stays missing | `test_cmp_fia.py::test_a_parsed_sheet_reads_back_unchanged_cell_by_cell` |

The affected suites pass after the corrections: 228 tests in `tests/comparison` (battle, FIA, rules) and `tests/qualifying`.

## Confirmation (job `task-mx166sxs-abhomh`, read-only, scope limited to the three corrections)

**Verdict, exactly as given:** **"CONFIRMATION: CONFIRMED"**. Codex reran its original failing inputs and added a new variant for each:

| Item | Codex's evidence |
|---|---|
| A2 | The original `07` deletion and a new `7.0` variant both return `deletion_evidence_conflict` for the 95,000 ms Q3 lap |
| B2 | The mixed-start case and an all-`NaT` variant both return `lap_validity_unresolved`; a `NaT` fallback leaves the earliest start unknown; B1 still holds: with all starts missing, a deletion 1 s before the segment start is ignored |
| Transcription reader | The parsed sheet reads back cell by cell; a hand transcription without status columns verifies as `agree`; with no `section` column at all, classified rows read `""`, the unclassified row stays missing, and verification still agrees |

Codex ran the five named test bodies directly. Its sandbox refuses temporary files, so it used in-memory CSVs. It changed no files.

With this confirmation, every finding of the closure check is either confirmed as correct or corrected and confirmed. No verified defect from the independent checks remains open.
