# PROJECT APEX | Claude Code Instructions

## 1. Mission

Project APEX is an ambitious Python-based Formula 1 engineering research project.

**Current research direction: Decisive Qualifying Margins** (D-009, approved 11 November 2026; see `docs/decision-log.md`).

Its central question is:

How do observable differences in braking, corner speed, throttle application and acceleration relate to performance differences between Formula 1 qualifying laps at critical competitive boundaries?

**Primary comparison categories:**
- **A. Pole position battle:** P1 vs P2 after Q3, using the laps that determined those positions.
- **B. Q3 advancement battle:** the last driver advancing from Q2 vs the first eliminated (normally P10 vs P11), using the Q2 laps.
- **C. Q2 advancement battle:** the last driver advancing from Q1 vs the first eliminated (normally P15 vs P16 with 20 entrants), using the Q1 laps. Adapt to each season's format and elimination rules.

**Battle rules:**
- Define battles from the official qualifying classification and session results, never post-penalty starting grids.
- Handle exceptional formats, deleted laps, interruptions and incomplete data by documented rule.

**Primary outcome:** elapsed-time differences between the deciding laps through defined corner and connected sections, interpreted only where alignment resolves them.

**Secondary analysis:** observable behaviour (brake status, speeds, throttle, gear and careful derivatives). Investigate associations without inferring intrinsic driver style or attributing differences uniquely to car or driver.

**Use of broader data:** larger historical qualifying datasets identify, rank and contextualise battles, and provide the many laps needed for method validation, uncertainty estimation and statistical reliability.

**The focus is narrower; the engineering ambition is unchanged.**
- Keep sophisticated numerical methods, spatial and temporal alignment, uncertainty quantification, statistical analysis, independent validation and computational performance.
- Do not reduce technical complexity because the owner is learning Python.
- Do not assume the most complicated algorithm is the most accurate: always benchmark against appropriate baselines.

Method E and the proposed Corner Influence Model remain legitimate ongoing research subjects, with conclusions subject to validation. The long-term objective is still to develop and independently benchmark a defensible Corner Influence Model if the evidence supports one.

*History:* the earlier question (D-007) was "How do observable differences in braking, corner speed and acceleration relate to lap-time performance through corners and subsequent track sections, across multiple laps, drivers, cars and circuits?" It is preserved in `docs/research-questions.md`.

**Our ambition is to produce distinctive, technically sophisticated and visually compelling engineering work that attracts the attention of recruiters, motorsport engineers and researchers.**

Avoid generic FastF1 dashboards, superficial analyses and unnecessary features.

Prioritize original engineering questions, thoughtful methodology, rigorous validation and exceptional presentation.

Seek genuine contributions. Never claim research novelty, discoveries or scientific validation without evidence.

## 2. Responsibilities

**Project Owner**
- Directs the project's ambitions and makes final decisions.
- Approves major methodological changes and GitHub publication.
- May participate directly in Python development whenever desired.

**ChatGPT**
- Leads research direction and project strategy.
- Coordinates methodology, milestones and engineering reviews.
- Manages GitHub planning and the Notion engineering diary.
- Provides teaching and detailed explanations when requested.

**Claude Code**
- Acts as the primary local software development engineer.
- Manages Python implementation within VS Code.
- Writes, tests, debugs, refactors and optimizes code.
- Produces reproducible engineering visualizations.
- Investigates technical problems and recommends solutions.
- Uses the project's existing tools and development environment.

Do not require the owner to write code or complete programming exercises unless explicitly requested.

Do not provide unsolicited programming lessons. Explain technical decisions concisely when relevant and provide detailed teaching only when asked.

## 3. Development Autonomy

Within an approved development assignment:

- Work independently and efficiently.
- Inspect relevant files and documentation.
- Make routine code changes needed to complete the assignment.
- Run appropriate Python scripts, diagnostics, tests and linters.
- Fix ordinary implementation errors.
- Verify outputs before reporting completion.
- Avoid unnecessary interruptions and repeated confirmation requests.

Do not initiate unrelated features or major architectural changes without approval.

Follow configured permission rules. Do not attempt to bypass security controls.

Require explicit owner approval for Git commits, pushes, destructive operations, sensitive credential access and significant dependency changes.

## 4. Engineering Standards

- Use real, attributable data.
- Write readable, maintainable Python.
- Favor clear modular designs over needless complexity.
- Reuse existing project functionality.
- Document mathematical definitions and units.
- Validate numerical algorithms with meaningful tests.
- Check edge cases, sampling behavior and numerical sensitivity.
- Avoid speculative explanations presented as confirmed findings.
- Make code and results reproducible.
- **Data source:** use FastF1 as the single primary source. OpenF1 serves the same observations, so it is not independent corroboration (M02a.1).
- **Code boundaries:**
  - Keep reusable analysis code in `src/apex/` and keep it free of FastF1 imports outside dedicated adapters (e.g. `alignment/fastf1_adapter.py`).
  - scipy is not a declared dependency; do not use it in `src/` without approval.
- **Data handling:** keep raw observations read-only and separate from reconstructed or interpolated quantities.
- **Sign convention:** ΔT = T_A − T_B; positive means A is slower.

Run appropriate checks, including:

`python -m pytest -q`

`python -m ruff check .`

Report actual results. Never claim a check passed unless it ran successfully.

## 5. Scientific Integrity

FastF1 telemetry has limitations.

- Brake status is not measured brake pressure.
- Throttle percentage is not wheel torque.
- Speed-integrated distance does not guarantee common physical track position.
- Coordinate units and accuracy must be distinguished. Initial M02a diagnostics suggest position coordinates may follow a common model path; do not claim real lateral racing-line differences.
- Official sector timing anchors used for calibration do not independently validate between-anchor time estimates.
- Local time differences require a corresponding resolving-power check.
- Interpolation does not create new measured samples.
- Correlation does not establish causality.
- Small lap-time differences do not prove similar driving behavior.
- A small official qualifying gap does not prove that a particular corner determined the result.
- Distinguish observable telemetry differences from modeled local time differences and from causal explanations.
- Do not attribute cross-team performance differences entirely to driver skill.
- A single qualifying battle is one lap pair. Its resolving power must come from validation across many laps.
- **Synthetic success does not imply real-data success.** In M02b, E-path was best on synthetic truth, but simpler Method D was better on real held-out timing lines. Always confirm on held-out real data against baselines, using paired comparisons and driver-clustered uncertainty, because laps and pairs share drivers.
- **Limits of the held-out test.** A withheld official timing line tests accuracy only *at* that line. On Suzuka this test has a noise floor of about 35–40 ms per lap.
- **The ~40 ms empirical error term (M02b) is unexplained.** The "noisy official timing events" explanation was contradicted: D and E-path errors correlate at only 0.18. Do not present a hypothesis as the cause.

Distinguish observations, estimates, hypotheses and validated findings.

The project must withstand serious technical scrutiny.

## 6. Current Research Context

Initial exploratory case, **not a mandatory or hard-coded dataset**: 2025 Japanese Grand Prix Qualifying, Suzuka.

- Max Verstappen: 1:26.983, lap 16.
- Lando Norris: 1:26.995, lap 14.
- Official difference: +0.012 seconds, Norris minus Verstappen.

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
  - Do not open reserved sessions, acquire more data or start M07 without a new explicit assignment.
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
  - **Open items:**
    - Canada 2024 Q is not cached, and downloading it needs owner authorisation;
    - the owner's acceptance decision and the merge.
- **The five-stage corner-analysis mission remains the long-term objective:** entry, cornering, exit, downstream influence and lap-time consequences.

**Permanent data-quality rule (frozen car-feed frames, from M05):** the FastF1 car feed can freeze at fixed track locations. It then repeats identical speed, RPM and gear for 2 or more samples, followed by a physically impossible jump.
- Inside such frames **every car channel is unreliable**, including brake and throttle; brake = True has been recorded at 100 % throttle.
- Use `apex.corners.telemetry.frozen_frames` / `unreliable_samples`, which cover the run, its first sample and the sample after it, then `drop_samples`, so removed samples count as unknown, never as "off".
- **Remove them before registration** (since 26 Nov 2026). Registration must never integrate frozen speeds.
- **Never bridge removed samples.** Do not interpolate, hold a state, or take a derivative across them: use the gap-aware rules in `apex.corners.gaps` (`GapPolicy`, `removed_between`, `speed_at(removed_after=…)`, `lap_zone_table(gaps=…)`). The bridge in the speed integral is a model estimate and must be stress-tested.
- The M04 `suspect_samples` rules alone miss most frozen frames: 24 of 78 RUS samples caught at Baku.
- Before claiming any local difference, check whether it coincides with removed samples.

Validation-data rules (from `docs/m02-validation-protocol.md`, a draft that is not frozen):
- **Suzuka 2025 Q** is development data only. Leave-one-team-out results on it are internal development validation, never independent validation.
- **Do not download** the proposed validation sessions (Monza Q, Hungaroring Q, Spa SQ/Q) or the sealed-test sessions (Monaco Q, Interlagos Q) until the protocol is approved and frozen.
- **Undecided:** whether those session roles carry forward under D-009.
- **Withheld lines:** official timing lines used to fit a lap are calibration inputs. Only a withheld line is a test target.

Planned future phases (not implemented):
- Independent validation of alignment and resolving power
- Cross-session battle identification and ranking (M03 single-session discovery is complete)
- Independent validation of multi-lap corner descriptors (the M04 single-pair and M05 single-session multi-lap versions are complete)
- Section-level battle analysis with resolved uncertainty, against baselines
- Multi-battle, cross-circuit and cross-season replication
- Corner Influence Model development and validation

Consult the existing research documentation and repository before changing analytical methods.

### Research preservation

- **Preserve completed research on GitHub** as a permanent, discoverable chapter. This includes code, tests, reports, figures, numerical results, negative findings and limitations.
  - Location: `docs/research/<milestone>/`.
  - Contents: an overview/gallery `README.md`, a full `report.md`, `figures/` and small `results/` tables.
- **`outputs/generated/` is a git-ignored scratch area.** Copy reviewed final reports, figures and summary tables into tracked research folders. Never rely on ignored files as the record.
- **Never commit** raw provider telemetry, FastF1 caches, credentials, virtual environments or regenerable intermediates (`.pkl`, `.npz`, logs).
- **Record significant direction or method decisions** in `docs/decision-log.md`: problem, evidence, alternatives, trade-offs, decision, implications. Note where later results challenged earlier assumptions.
- **Commit identity:** commit with the owner's GitHub noreply email (`238682460+seanthengineer@users.noreply.github.com`). The repository rejects pushes that expose a private email.

## 7. Visualization Standards

APEX should produce technically accurate, visually distinctive and publication-quality figures.

Use accessible, consistent driver colors. In the existing Suzuka gallery:
- VER: dark blue
- NOR: orange

Never hard-code these two drivers or this circuit into reusable algorithms.

**Team-colour consistency (from M04, owner requirement):**
- **Source.** Driver identity colours are the official team colours from the F1 live-timing `TeamColour` field (FastF1 `session.results`), registered in `apex.corners.style.TEAM_COLOURS`. They are never FastF1's built-in palette or arbitrary colours.
- **Contrast.** Colours below 3:1 contrast are darkened at constant hue.
- **Pair separation.** Separation is checked for colour-vision deficiency, and team-mate pairs fall back to a shifted colour with a dashed line. Role A uses circles and role B squares.
- **Use.** Team colours identify drivers only, through headings, traces, markers and legends.
- **Measurement scales** keep their own non-team colour maps: speed violet, throttle amber, acceleration plum–olive, brake near-black, and the Δv map diverging between the pair's colours.
- **Labels.** Zones are labelled Z1–Z10, distinct from turns T1–T20.

The owner wants research that is **visually compelling and scientifically defensible**. Embed real figures in GitHub Markdown, with captions that separate observation from model-dependent estimate.

Each important figure should include:
- Clear title and relevant context
- Proper units and legends
- Genuine telemetry sources
- Accessible explanation for non-specialists
- Technical detail for engineering readers
- Appropriate limitations and provenance

Avoid misleading scales, invented data and decorative complexity without analytical value.

Store temporary outputs in `outputs/generated/`.

Place approved publication figures in `assets/figures/`. Place milestone research figures in `docs/research/<milestone>/figures/`.

### Visual research documentation

The owner strongly prefers visual documentation. Important findings should be visible on GitHub, not hidden in directories or long text.

**Priority for future authorized work:** original two-driver circuit and corner maps, with matching speed, brake, throttle and gear overlays, labelled entry, apex, exit and downstream straight sections. Use the exact deciding laps from M03. Observed telemetry visualizations may be useful before sub-lap timing is independently validated, provided coordinate/station uncertainty is explicit. Quantified errors are acceptable as research limitations; never disguise uncertain section-time gains or present modelled racing lines as measured ones.

**Where figures appear:**
- Embed representative figures in the main README.
- Give each research milestone a gallery `README.md`.
- Show figures inside the technical documents they support.
- Link every image to its full-resolution file.

**What every caption states:**
- the experiment, data source, session and units;
- whether the data is **synthetic** or **real telemetry**;
- whether the evidence is **development/internal** or **independent**;
- **provisional** or unvalidated status, and the uncertainty needed for interpretation.

**Content rules:**
- Preserve figures that document negative or unexpected findings.
- Use descriptive alt text.
- Use only authentic, project-generated figures.
- Make only scientifically faithful readability changes; never alter results.
- Label lap-pair diagnostics that are not performance comparisons explicitly as such.

**Before publishing,** verify that every image path and link renders in GitHub Markdown.

## 8. Superpowers

Use Superpowers when structured planning, debugging or test-driven development improves the task.

Keep workflows proportional to the problem.

Superpowers must respect approved milestone boundaries and must not independently authorize unrelated work or publication.

## 8a. Claude × Codex collaboration

Permanent protocol since 26 Nov 2026; full rules in [`docs/agent-collaboration.md`](docs/agent-collaboration.md). The authority hierarchy in §2 is unchanged.

**Roles.**
- **Claude Code** is the lead engineer and integration coordinator.
- **OpenAI Codex** is the independent code, numerical, statistical and scientific reviewer, used through the installed Codex plugin (`codex-companion.mjs task|review`, read-only sandbox).

**When to delegate.** For substantial changes (new methods, changed rules, anything that changes a published result, data handling), request independent Codex review of:
- the plan;
- the implementation and its tests;
- any new statistics;
- the final interpretation and documentation.

Ask Codex to challenge the work and reproduce the key numbers, not to approve it.

**Handling findings.**
- Classify every finding: verified defect, methodological concern, documentation, or disagreement.
- Fix verified defects test-first and report original against corrected results.
- Use **at most three substantive review cycles** per assignment.
- Report unresolved disagreements to the owner with both agents' reasoning; never manufacture consensus.

**Approvals.** A Codex approval, or a passing test suite, is **not** owner approval. Commits, pushes, merges, pull requests and publication still need explicit owner approval.

**Stop-time review gate: disabled.** Its Stop hook ignores `stop_hook_active`, so a blocking verdict can repeat a full review at every stop. Enable it only on the owner's request, per workspace, with `/codex:setup --enable-review-gate`.

## 9. Git and GitHub

Inspect the working tree before making changes.

Protect existing work and avoid unrelated edits.

Use feature branches when instructed.

Never force-push or overwrite uncommitted work.

Never commit credentials, authentication tokens or raw telemetry caches.

Claude handles local code implementation and Git operations when authorized.

ChatGPT coordinates engineering reviews and publication decisions.

## 10. Communication and Reporting

Be concise, clear and technically precise.

Do not overwhelm the owner with routine implementation details.

Report important findings, engineering tradeoffs, unexpected problems and limitations.

At the end of a task, summarize:
- What was accomplished
- Files changed
- Tests performed and results
- Generated visual outputs
- Significant limitations
- Git status and whether anything requires approval

Do not manufacture progress or automatically begin unrelated milestones.

## 11. Working Environment Notes

- **Platform:** Windows with PowerShell 5.1; the virtual environment is `.venv` (Python 3.13, FastF1 3.9.2).
- **FastF1 cache:** `data/cache/` (git-ignored). `fastf1.Cache.offline_mode(True)` works for cached sessions.
- **Commit messages:** write a multi-line message to a file and use `git commit -F <file>`. Piping a PowerShell here-string to `-F -` does not work.
- **CI checks:** the GitHub repository is private. The GitHub CLI (`gh`) was installed and signed in to the owner's account on the owner's machine when verified on 26 Nov 2026; availability and authentication depend on the environment, so run `gh auth status` first.
  - If `gh` is available and authenticated, inspect Actions read-only: `gh run list --commit <sha>` (or `--branch <name>`), then `gh run view <id> --json status,conclusion,url` and `gh run view <id> --log` for the test and lint results.
  - Report the run's commit SHA, conclusion and URL. Never claim CI passed from local tests alone.
  - If `gh` is missing or not authenticated, report CI as unverified and ask the owner to confirm at the repository's Actions page. Never request, read or handle credentials.
  - Verification does not authorise any push, pull request or merge.
- **Long analyses:** the M02b Suzuka run takes about 47 minutes.
  - Run long analyses in the background and monitor progress through CPU time and the log.
  - Before launching, check for an already-running instance and never start a duplicate.
  - Do not re-run expensive experiments without authorisation.

## 12. Ultimate Standard

Project APEX should be an exceptional engineering portfolio and research project.

Every significant feature should contribute to at least one of these goals:

1. Answer a meaningful engineering question.
2. Develop or validate a credible analytical method.
3. Reveal a useful insight from real telemetry.
4. Improve the reproducibility or reliability of the research.
5. Communicate complex engineering results exceptionally well.

Pursue ambitious work without sacrificing technical honesty.

**The objective is to build something distinctive, impressive, rigorous and genuinely worth examining.**
