# Project state: relocated milestone record

Relocated from section 6 of the local project instructions on 9 December 2026. The body below is the original text, **verbatim and unedited**, so it records what was asserted when each milestone was written, not what is true today. Where it says "not merged", "pending", "awaits owner approval" or "do not start", the verified status below and Git take precedence. Active rules stay in the local project instructions; nothing here is a new policy.

## Verified integration status (Git, 9 December 2026)

| Milestone | Status | Evidence |
|---|---|---|
| M05 correction (26 Nov 2026) | Merged, PR #1 | merge `37ed04a` |
| M06 | On `origin/main`, PR #3 | branch tip `4d4df4c` is an ancestor of `origin/main` |
| M07 | On `origin/main` | tip `994f1db` ancestor; merge `c0844cd` |
| M08 and M08A | On `origin/main` | tips `d180815`, `bfd6a96` ancestors; merge `a6b1f1a` |
| M09 | Merged, PR #9, publication policy v2.0 | merge `76aa1e4`; post-merge presentation PR #10 (`2efcc2e`) |
| M10 | Website: homepage, Research Lab gallery and chapters M01 to M09 merged to `main` by the pull request that carries this row (9 Dec 2026). Trackside not built; not deployed; release blockers recorded | `docs/m10/HANDOVER.md`, `docs/m10/release-blockers.md` |

`origin/main` was `b5c2bd8` when verified, before the M10 merge. Local `main` may be stale; compare against `origin/main`. M09 and M10 have no narrative below because they were never recorded in the local project instructions; use `research/m09/README.md` and `docs/m10/HANDOVER.md`.

## Index of the relocated text

- Completed list and M01 to M02b: first block.
- M03, M04, M05 (including the 26 Nov correction and the "2026 regulation context" block).
- "Current phase": M06, M07, M08, M08A narratives.
- Two lines were deliberately **kept** in the local project instructions because they are not confidently historical: the M06 "Do not open reserved sessions, acquire more data or start M07 without a new explicit assignment" directive, and the long-term five-stage corner-analysis objective.

---

Completed:
- Initial research framework
- Real FastF1 data acquisition
- M01: Initial driver comparison
- M01.1: Five-figure telemetry gallery
- Initial automated testing and CI
- M02a / M02a.1 / M02b.0: geometry diagnostics, OpenF1 audit (FastF1 only), dataset selection. Archived in `docs/research/m02-history/`.
- **M02b:** Method E alignment library (`src/apex/alignment/`, 57 tests) and synthetic and Suzuka development studies. Preserved in `docs/research/m02b/`.
  - **Key findings:** on Suzuka, simpler Method D beat E-path at withheld official timing lines (SD 33.5 vs 39.7 ms; paired +6.1 ms, 95% CI [+1.2, +10.1]).
  - **Open problems:** an unexplained E-path S2 bias (−23 ms); E-path uncertainty under-stated about 4× (an empirical ~40 ms term is required); slow-corner steps of 100–200 ms persist.
  - **Status:** the validation gate in `docs/m02-validation-protocol.md` is **not met**, and no validation session has been downloaded.
- D-009: research focus changed to Decisive Qualifying Margins.
- **M03 completed (12 Nov 2026):** qualifying battle discovery using Baku 2026 official classification and FastF1 live-timing metadata; 90 new tests (167 locally passing). Four comparisons: pole RUS–LEC 837 ms; Q3 cut COL–BEA 92 ms; Q2 cut LAW–BOR 264 ms; approved supplemental LEC–PIA 1 ms. The original ANT–BOR expectation was incorrect because Q1 and overall ranks differ. Six figures, source, tests and research report preserved in `docs/research/m03/`. Commit `5ac2816`, [CI passed](https://github.com/seanthengineer/project-apex/actions/runs/43217633192); three cache-dependent Baku tests skip in CI. No car or position telemetry was loaded for M03. This does not validate M02b or any corner-level time estimate.

- **M04 completed (14 Nov 2026): Two-Driver Corner Atlas.** Development milestone, approved by the owner; **not independently validated**.
  - **Code:** reusable package `src/apex/corners/`, with FastF1 only in `corners/fastf1_adapter.py`. It covers a shared circuit reference, data-defined zones Z1–Z10, B/C/D/E-path registration, bracketed event descriptors, exact official vs model timing, flag exposure, consistency gate and identity colours (`style.py`).
  - **Scripts:** `scripts/m04_corner_atlas.py`, `m04_figures.py`, `m04_baku_timing_check.py`, `m04_reference_length_check.py`. 55 M04 tests (222 total locally).
  - **Data:** Baku 2026 Q car and position telemetry is cached locally (git-ignored). No other session was downloaded.
  - **Seven-figure atlas framework** (M04-01 to M04-07: speed maps, brake/throttle/acceleration maps, full-lap overlay, deep dive, behaviour summary, timing limits, ten-zone atlas). Drawn only if the consistency checks pass. Each battle publishes to its own folder.
  - **Galleries:**
    - primary, RUS vs LEC (battle A, 837 ms): `docs/research/m04/`;
    - supplemental, LAW vs BOR (battle C, 264 ms): `docs/research/m04/supplemental/c-law-bor/`. Every figure carries a **yellow-flag warning**: LAW's lap passed flagged marshal sectors 4–5, so the laps are not condition-equivalent. The official result and M03's assessment are unchanged.
  - **Key findings and limits:**
    - Exact sector splits only. **Local timing allocation is mostly unresolved:** 9 of 10 zones for RUS–LEC, 10 of 10 for LAW–BOR. δt = δσ / v, and methods disagree by 10–23 m at slow corners.
    - Only 7 of 70 event comparisons are bracket-separated for RUS–LEC.
    - In battle C, the Z5 deceleration onset is **method-dependent, direction unresolved**, and the Z3 +286 ms estimate is model-dependent and unresolved.
  - **Negative finding:** Method D's Suzuka advantage **did not replicate at Baku.** Held-out SD: D 56.9 ms against C and E-path 50.2 ms, unresolved. σε = 56.9 ms (Baku) is used for zone status.
  - **Data quality:** the FastF1 car feed contains stale repeated samples (131 of 373 Baku laps). Rules in `telemetry.suspect_samples`:
    - (A) identical speed, RPM and gear for ≥ 3 samples;
    - (B) a constant run before a jump implying > +2.5 g.

    Flagged samples are excluded from descriptors, the profile and acceleration, and drawn hollow.
  - **Reference length:** 5,960.5 m against a published 6,003 m centreline. Speed-integrated and position distances agree with the reference. The centreline-vs-driven-line explanation is a **hypothesis**; stations are "reference metres".

- **M05 completed (15 Nov 2026): Corner Dynamics, Repeatability and Downstream Performance.** Development milestone, approved by the owner after ChatGPT scientific review and published; **not independently validated**.
  - **Code:** `src/apex/repeatability/` (eligibility and the A/B/C feasibility gate, lap-level statistics with exact permutation relabelling, downstream profiles, zone-time and registration repeatability), `scripts/m05_*.py` (repeatability, analysis, figures, review checks), `tests/repeatability/`. Frozen-frame tests are in `tests/corners/test_c_frozen_frames.py`.
  - **Chapter:** `docs/research/m05/`, with a pre-specified `protocol.md` whose change record separates A pre-specified, B corrections and C exploratory.
  - **Cohort:** RUS 8 and LEC 7 eligible Baku laps (Q1 2/2, Q2 3/3, Q3 3/2), feasibility outcome A. Each segment is one run on one soft set, new at stint start, so the laps are the 1st to 3rd pushes on that set.
  - **Findings:**
    - **11 of 156 contrasts exceed within-driver variation:** complete separation of lap values under all four methods, which implies leave-one-lap-out stability. The count was 13 under D alone.
    - **Lap-level relabelling reference:** tail fractions 1/6,435 unrestricted and 1/1,200 within segments. This is *descriptive only*: laps share runs, tyre sets and session time, so it does **not** rule out lap-to-lap variation, nor car or context differences.
      - A run-level reference (6 runs) has floors of 2/20 and 2/8.
      - The all-method rule was introduced after the first run.
      - The four methods are related registrations; their agreement is a sensitivity check.
    - **Four repeated groups:**
      - LEC +10 km/h into T1 at the lap start;
      - RUS +8–11 km/h at the end of the runs into T2 and T15;
      - RUS's highest sampled speed before deceleration into T15, +9 km/h (the minimum speeds overlap);
      - T16 gear 3rd (RUS, 8/8) against 2nd (LEC, 7/7), about 1,900 rpm lower for RUS. HAM also uses 2nd.
    - **Not repeatable:** the M04 single-lap minimum-speed gaps (T16, T5–T6). No braking or exit event separates.
    - **Downstream.**
      - **T16:** RUS is faster 400 m later on every lap; the gap emerges between the exit and +400 m.
      - **T11–T12: unresolved.** After the 26 Nov correction, +200 m does not separate under all four methods and +50–100 m are unsupported. The earlier "reversal" was a frozen-data artefact.
    - **Timing:** all 10 zone allocations are unresolved. Registration differences are driver-specific, so averaging laps does not remove them.
  - **Correction of 26 Nov 2026 (committed on branch `fix/m05-scientific-integrity`; the merge into `main` awaits owner approval):** an independent Codex audit (F1–F7) led to these changes, recorded in `docs/research/m05/correction-2026-11-26.md`. The 15 Nov record is archived in `docs/research/m05/archive/2026-11-15-original/`, and protocol amendments D1–D8 are appended.
    - Registration from cleaned laps.
    - Gap-aware descriptors (`apex.corners.gaps`, opt-in `gaps=`).
    - Explicit unsupported states.
    - The T11–T12 +200 m claim withdrawn.
  - **2026 regulation context, verified from FIA Section C, Issue 17:**
    - C9.6: 8 forward ratios, nominated by each team;
    - C5.2.7: ERS-K capped at 350 kW;
    - C5.2.8: ERS-K propulsion power 1800 − 5·v kW above 290 km/h (no Overtake);
    - the 7 MJ recharge figure is from an FIA announcement and is not a documented Baku value.

Current phase:
- M02b, M03, M04 and M05 are complete. The M05 correction of 26 Nov 2026 was merged into `main` as PR #1 (merge commit `37ed04a`). Corner-level time allocation remains unresolved; registration accuracy (including driver-specific error), not the number of laps or the visualisation, is the binding constraint.
- **M06 (Cross-Circuit Registration Accuracy and Resolving Power)** was completed on 27 Nov 2026 as a **development-only milestone on 12 circuits** (one Q session each) and pushed to `feat/m06-cross-circuit` for owner review (not merged). Record: `docs/research/m06/` (`README.md` with a 19-figure gallery, `report.md`, `progress.md`, `dataset-ledger.md`, `F2-validation-amendment.md`).
  - **Findings:**
    - Gate 0b passes under amendment A1.
    - G2 passes: K0 beats frozen D, 61.5 vs 91.1 ms circuit-weighted RMS; 7.8 ms on common-success laps.
    - The advantage is not robust to anchor-clock offsets.
    - The band is calibrated on average, not per circuit.
    - No corner claims.
  - **Validation BLOCKED:** the R0 leakage question was reviewed by Codex (owner-authorised exception) and is **not resolved**: an untested provider label-error pathway remains. F2 is frozen but unused, and `harness.py` has changed since F2, so any future release needs a re-freeze. No reserved or sealed session was ever downloaded.
- M06 was later merged into `main` (PR #3), as was the D-010 roadmap (PR #4).
- **M07 (Multi-Season Qualifying Comparison Backend)** was implemented on 27 Nov 2026 and remediated on 28 Nov 2026 on branch `feat/m07-qualifying-backend`, pushed for owner review and **not merged**. Record: `docs/research/m07/` (`README.md`, `report.md`, `design.md`, `review.md`, `dataset-ledger.md`, `results/`, `runs/`).
  - **Code:** `src/apex/comparison/`: `run_qualifying_comparison(year, event, battle)` and `python -m apex.comparison`. Only its `fastf1_adapter.py` imports FastF1.
    - It connects M03 discovery to the M04 pair analysis in memory, with M05 cleaning before registration and the gap-aware rules.
    - Every battle ends `complete`, `limited` or `rejected` with coded reasons (`apex.comparison.REASONS`). No lap or driver is ever substituted.
  - **Rules added in M07** (Codex reviewed; see `review.md`):
    - the red-flag interruption rule for segment windows;
    - the deciding-lap evidence rules;
    - in the default mode, zone time differences are **always unresolved** (no 4σε promotion); the timing-line check is an opt-in diagnostic; legacy mode replays M04 for Baku 2026 only;
    - classification provenance is taken from FastF1's own fallback;
    - station-read speeds and gears need a time-adjacent bracket of at most 0.6 s with nothing removed.
  - **Verification:**
    - legacy mode (`legacy_m04=True`) reproduces the published M04 battle A and C tables (`tests/comparison/test_cmp_baku2026.py`);
    - sweep of 13 cached development sessions (2020–2026, 39 battles): 16 complete, 23 limited, 0 rejected (before remediation 1, 35, 3);
    - 504 tests pass locally (Ruff clean).
  - **Remediation (28 Nov 2026):**
    - FIA verification of every session: `scripts/m07_fia_fetch.py` and `apex.comparison.fia`. The registry `data/reference/fia/sources.csv` (links and SHA-256) is committed; PDFs and transcriptions stay in git-ignored `data/reference/fia/local/`. A session without a verified document is `limited`.
    - Circuit markers: one owner-approved metadata-only request per session (`scripts/m07_markers_fetch.py`). Markers carry their circuit key and year; a mismatch rejects.
    - Partial coverage (opt-in `partial=` in `apex.corners.timing`): a lap whose reliable telemetry ends before the line is analysed where covered, never extrapolated.
    - The acceptance rules were frozen before the final sweep (`docs/research/m07/acceptance-protocol.md`). Primary figure: 16 of 22 eligible = 72.7 %, below the 90 % target, so **M07 stays open**; every shortfall is environmental.
    - The Codex closure review returned "CLOSURE: NOT VERIFIED". The remaining defect (car numbers compared as text) was fixed afterwards and has not been re-reviewed.
  - **Final corrections (28 Nov 2026, continuity assignment):**
    - Amendment A1: red flags, yellow flags and weather are context (notes, `context.py`), never limitations by themselves; flagged zones are marked in tables (`flag_context`) and hatched in figures; every figure header carries a context line.
    - Canonical car numbers everywhere (`apex.qualifying.numbers.car_number`, raw form in `driver_number_raw`).
    - Season-specific tie citation (2024 Art. 39.4(a)(iv), read from Issue 4; 2026 B2.4.3(a)(iv)); Canada 2024 tie RUS before VER, FIA-confirmed.
    - Seven prospective sessions (2019 Hockenheim, 2023 Zandvoort and Spielberg, 2024 Montréal, Silverstone, Abu Dhabi, Shanghai); Zandvoort and Hockenheim FIA sheets hand-transcribed (`read_transcription`).
    - Results, 20 sessions / 60 battles: original 16/22 = 72.7 % preserved; A1 all 20: 36/41 = 87.8 % (target 90 %, NOT met); original 13 under A1 21/22; prospective 15/19 = 78.9 %; 0 unexplained.
    - Hockenheim 2019: all three rejected (`reference_divergent`); cause: position-feed spikes in KUB lap 10 and HUL lap 5; without them the reference is 4,573.1 m. Pipeline deliberately not changed after the prospective result.
    - Codex closure check NOT CONFIRMED (A2, B2, transcription round trip); all three fixed test-first; confirmation "CONFIRMATION: CONFIRMED".
    - Integration with main (PR #6 overhaul): M07 edits to the project instructions, decision-log, README and the FIA README were restored to the merge base so the branch merges cleanly; public chapter at `research/m07/README.md`; `docs/research/m07/review.md` is the internal (AI workflow) record, not linked from public docs.
  - **Open items:** owner acceptance decision (benchmark not met); position-spike screen for calibration laps (to be tested on unopened sessions); after merge, add M07 rows to `milestones/README.md` and `research/README.md` on main; decide where `review.md` lives (future disclosure page).
- **M08 (Timing Integrity and Independent Validation)** completed 1 Dec 2026 on branch `feat/m08-timing-integrity` (final commit `d180815`, CI success; **not merged**, awaiting owner review). Record: `research/m08/README.md`, `docs/research/m08/` (report, gallery, protocol v1.0 + amendments A1–A3, ledger, results with MANIFEST).
  - **Code:** `src/apex/integrity/` (position screens anchor/kinematic/consensus + trim; timing counterfactual streams); opt-in `position_screen` in the M07 backend (default path unchanged); `scripts/m08_*.py`; tests in `tests/integrity/` (incl. executed FastF1 parser fixtures and analysis regressions). 591 tests pass locally.
  - **Findings:** Hockenheim fault = position stream time-displaced at the line (on circuit), screened reference 4,570.6 m; COTA 2018 is a new case (43/97 laps flagged; frozen M06 folds FoldError; screen fixes folds, not scored laps).
  - **Gates:** P1, P2, P3 (diagnostic), P4, P6 PASS; P5 NOT EVALUABLE; T1/T1c INCONCLUSIVE (K0 lower on 4/5); T2 PASS; T3 NOT EVALUABLE on full panel (0.955 on five, 0.796 over six); G2, G4 fail their literal "exact/byte-identical" wording (numerical/metadata-only differences); G1, G3, G5 PASS.
  - **R0: NOT RESOLVED** for K0, D, K0-LO, D-LO (audit incomplete, COTA untestable, review names untested routes); D's per-circuit absorption up to ±0.18.
  - Three independent review rounds used (cycle 3: closure not confirmed; T3/G2/G4 wording corrected, fold-cache window in frozen `m06_session.py` disclosed open). Reserve re-evaluation (protocol §10) outstanding. Internal review records in `outputs/generated/m08/review/` (git-ignored).
- **M08A (Evidence governance and measurement-integrity remediation)** on branch `feat/m08a-evidence-governance` (from `d180815`; not merged). Record: `research/m08a/README.md`, `docs/research/m08a/` (report, gallery, protocol-v2 + sha256, ledger, evidence/registry.json, results with MANIFEST); spec `engineering/evidence-governance.md` v1.0.
  - **Code:** `src/apex/evidence/` (claim-level governance, R1–R6 eligibility, C1–C7 communication contract, numeric equivalence); `src/apex/integrity/target.py` (target-lap diagnostics incl. feed lag; metadata only); `src/apex/integrity/foldcache.py` + `scripts/m08a_prospective.py` (staged fold namespace); `scripts/m08a_*.py`.
  - **Findings:** G2 gap = M06 publication step (pandas fast parser), runner bitwise; G4 payload/schema/provenance/repeat identical (literal FAIL kept). COTA residual errors = 13 target laps with displaced position (4,190 vs 74 ms RMS). D's Portimão/Paul Ricard slopes run through re-derived target-lap boundaries, sign-asymmetric. R0 NOT RESOLVED. Reserve (2023 Spanish GP Q) NOT acquired: live timing returns HTTP 401 since 1 Dec 2026 (no credentials) → R1 NOT EVALUABLE; only the jolpica classification was cached.
  - Registry: 41 claims (9 supported, 13 conditional, 5 exploratory, 14 prohibited).
  - Three Codex rounds used (17, 23, 31 items); final closure NOT CONFIRMED; post-closure corrections (commit 6483117, CI success run 46723084974, 729 local tests) not re-reviewed. Not merged; owner review pending.
