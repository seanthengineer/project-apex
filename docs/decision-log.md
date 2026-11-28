# Engineering decision log

This log is the permanent, chronological record of how Project APEX's research direction and engineering approach evolved. Each entry records:
- the problem;
- the reasoning and the evidence available at the time;
- alternatives and trade-offs;
- the decision and its implications;
- where later results challenged earlier assumptions.

**Sources.** Decision identifiers (D-007, D-008, D-009) follow the project's Notion engineering diary, which is not mirrored in this repository. The two diaries complement each other. Entries before D-009 were reconstructed at the M02b closeout (11 November 2026) from the Git history, the repository documents and the milestone reports. They describe what the repository evidences, not diary text verbatim.

| ID | Date | Decision |
|---|---|---|
| [Initial concept](#initial-concept) | 9–10 Nov 2026 | Physics-informed study of F1 cornering and downstream lap time |
| [D-007](#d-007-two-complementary-research-aims) | 11 Nov 2026 | Two complementary aims: observable cornering behaviour and validated elapsed-time performance |
| [D-008](#d-008-m02-dataset-selection-alignment-research-and-validation-strategy) | 11 Nov 2026 | M02: FastF1 only, Method E as a conditional prototype, development/validation split |
| [M02b](#m02b-method-e-implementation-and-evaluation-milestone-record) | 11 Nov 2026 | Method E implemented and evaluated; D beats E-path on real held-out timing lines |
| [D-009](#d-009-decisive-qualifying-margins-11-november-2026) | 11 Nov 2026 | Strategic focus on Decisive Qualifying Margins |
| [D-009 clarification](#d-009-clarification-focus-is-narrower-ambition-is-unchanged) | 11 Nov 2026 | Narrower focus; mathematical and scientific standards unchanged |
| [M03](#m03-decisive-qualifying-battle-discovery-milestone-record) | 12 Nov 2026 | Battle discovery implemented; Baku 2026 development session; segment-independent ranking corrects the expected Q2-cut pair |
| [M04](#m04-two-driver-corner-atlas-milestone-record) | 14 Nov 2026 | Two-driver corner atlas (approved and published); corner-level timing mostly unresolved; D's Suzuka advantage does not replicate at Baku |
| [M05](#m05-corner-dynamics-repeatability-and-downstream-performance-milestone-record) | 15 Nov 2026 | Multi-lap repeatability (approved and published): pre-specified protocol, lap as the unit, all-method separation, exact permutation; registration error is driver-specific; frozen car-feed frames removed |
| [Independent review protocol](#independent-review-protocol-26-november-2026) | 26 Nov 2026 | Permanent collaboration protocol: the AI coding assistant implements, OpenAI Codex independently reviews (read-only, at most three cycles), the owner approves; review gate left disabled |
| [M05 correction](#m05-scientific-integrity-correction-26-november-2026-awaiting-owner-approval) | 26 Nov 2026 | M05 reopened after an independent audit: registration from cleaned laps, gap-aware descriptors, relabelling calculation reinterpreted; T11–T12 +200 m withdrawn; 11 contrasts and T16 stand (awaiting owner approval) |

---

## Initial concept

**Problem.** The first telemetry plots described what happened on track, but did not show where elapsed-time differences arose. The project wanted a research question that required more than plotting the same data in another way.

**Reasoning.** Corner performance affects not only the corner but the following straight. A "Corner Influence Model" could separate corner-local time from downstream consequences.

**Evidence available.** A literature synthesis, later approved as the theoretical framework on 10 Nov 2026 (`research/theoretical-framework/`), and FastF1's public car and position feeds.

**Alternatives.** A generic telemetry dashboard, rejected as unoriginal. Race-pace modelling, out of scope.

**Decision.** Build a physics-informed Python research project around corner and downstream lap-time analysis, starting from one real session (2025 Japanese GP qualifying).

**Implications.** M01 (exploratory VER vs NOR comparison and gallery) and initial numerical utilities (`apex.time_delta`, `apex.data_quality`).

**Later challenge.** M01 used independently integrated distance per lap. M02a later showed this is not a common track position, so M01 figures remain explicitly exploratory.

## D-007: two complementary research aims

**Problem.** "Driver cornering style" claims are not identifiable from public telemetry: there is no steering, brake pressure or tyre force, and car and driver effects are confounded.

**Reasoning.** Separate what can be *observed* from what is *performance*.

**Decision** (repository commit `b24b326`, "refocus APEX on cornering behaviour and lap-time performance"):
- **Primary outcome:** validated elapsed time through corner and connected sections.
- **Secondary analysis:** observable behaviour (brake status, speeds, throttle, gear).
- Associations only; no intrinsic-style or unique car-versus-driver attribution.
- Suzuka VER/NOR is an example, not a fixed baseline.

**Trade-offs.** It gives up attractive "who brakes better" headlines in exchange for defensible claims.

**Implications.** Claims policy (`docs/limitations.md`), comparison design across within-driver, teammate and cross-team pairs, and a requirement for validated alignment before any corner-time result.

## D-008: M02 dataset selection, alignment research and validation strategy

**Problem.** Corner-time differences need laps aligned to *the same physical point*. M02a found:
- speed-integrated distance differs by car (12.5 m per lap between two coincident traces);
- X/Y appears snapped to a common path (0.08 m median lateral spread across 20 drivers);
- telemetry and official timing disagree by tens of milliseconds;
- single-lap pairwise uncertainty between timing lines was estimated at about 48 ms.

**Evidence.**
- [M02a report](research/m02-history/m02a_spatial_geometry_report.md)
- [M02a.1 OpenF1 audit](research/m02-history/m02a1_openf1_audit.md): OpenF1 serves identical samples, so it is not an independent source, and its lap boundaries are noisier.
- [M02b.0 dataset selection](research/m02-history/m02b0_dataset_selection.md)

**Alternatives.**
- Speed-integrated distance (A) or normalised progress (B): shown biased.
- Projection only (C) or projection plus clock correction (D).
- Fused Method E.
- Adding OpenF1 as a second source: rejected.

**Decision.**
- FastF1 is the single source.
- Method E is a **conditional prototype**.
- Development on Suzuka 2025 Q; validation candidates Monza, Hungaroring and Spa; sealed test Monaco and Interlagos; none to be downloaded before the protocol is frozen.
- Official timing anchors are calibration inputs, not evidence.
- Local differences need a resolving-power check.

**Implications.** The [M02 validation protocol](m02-validation-protocol.md) (draft) and the M02b assignment.

## M02b: Method E implementation and evaluation (milestone record)

**Problem.** Build Method E as tested software and find out whether it actually aligns laps better than simpler methods.

**What was done.** Details in [`research/m02b/`](research/m02b/README.md).
- Pure-numpy library `src/apex/alignment/`, with 57 new tests (77 total).
- Synthetic figure-eight known-answer study.
- Suzuka leave-one-team-out study: 100 laps, 20 drivers, 7 methods.
- Uncertainty follow-up.

**Evidence and results.**
- **Synthetic:** E-path, with a new curvature-based path term, is best. Per-lap RMS 7.7 ms, calibrated uncertainty, step artefacts halved.
- **Suzuka:** **Method D beats E-path** at withheld official timing lines. SD 33.5 vs 39.7 ms; paired difference +6.1 ms, 95% CI [+1.2, +10.1].
- **E-path problems on real data:**
  - an unexplained −23 ms S2 bias;
  - model uncertainty under-stated about 4×, fixed only by an empirical ~40 ms term;
  - 100–200 ms slow-corner steps persist.

**Where results challenged earlier assumptions.**
1. M02a expected the fused Method E to outperform simpler methods. On real data it did not, at the only real-data ground truth available (timing lines).
2. The first explanation of the under-stated uncertainty ("official timing events are noisy") was contradicted at closeout. D's and E's errors correlate at only 0.18, so most of the error is method-specific. The leading hypothesis is now a slowly varying telemetry-to-official clock offset.
3. M02a's "±48 ms" was a single-case estimate. M02b's driver-clustered pairwise SD is about 54 ms.

**Decision.**
- Preserve M02b as a completed development milestone, including its negative results.
- The validation gate is **not met**; no validation data has been downloaded.
- Method E and D both remain under research.

**Implications.** Corner-level time differences are **unresolved** with current methods. Open questions are listed in the [M02b report §12](research/m02b/report.md#12-open-questions-carried-forward).

## D-009: Decisive Qualifying Margins (11 November 2026)

**Problem.** The research question ("observable cornering behaviour and lap time across laps, drivers, cars and circuits") was broad. M02b showed that local timing resolution is the binding constraint, so effort needs a sharper, consequential focus.

**Reasoning.** Qualifying battles decided by narrow margins at competitive boundaries are well defined:
- one lap per driver;
- low fuel;
- a known official outcome.

They are naturally consequential, so they make a focused, recognisable subject without lowering technical demands.

**Decision.** The project owner approved this focus. APEX investigates consequential F1 qualifying battles, emphasising narrow margins at elimination and advancement boundaries.

**Primary research question:** How do observable differences in braking, corner speed, throttle application and acceleration relate to performance differences between Formula 1 qualifying laps at critical competitive boundaries?

**Comparison categories:**

| Category | Comparison | Laps used |
|---|---|---|
| **A. Pole position battle** | P1 vs P2 after Q3 | The laps that set those positions |
| **B. Q3 advancement battle** | Last driver through from Q2 vs first eliminated (normally P10 vs P11) | Q2 laps |
| **C. Q2 advancement battle** | Last driver through from Q1 vs first eliminated (normally P15 vs P16 with 20 entrants) | Q1 laps, adapted to each season's format |

**Selection rules:**
- Use the official qualifying classification and session results, not post-penalty starting grids.
- Handle sprint formats, deleted laps, interruptions and incomplete data explicitly.

**Alternatives considered:**
- **Keep the broad multi-lap scope:** retained as *supporting* data for validation and uncertainty, not as the headline question.
- **Race-pace analysis:** rejected because of fuel, tyre and traffic confounding.

**Trade-offs.**
- A narrower headline question, and one lap per driver per battle, mean single-lap noise and uncertainty dominate.
- Battle selection must not be driven by the attractiveness of results.

**Implications.**
- Larger historical qualifying datasets identify, rank and contextualise battles.
- Detailed analysis focuses on selected battles.
- Method E, D and the proposed Corner Influence Model remain research subjects whose conclusions need validation.
- **This decision does not authorise the next implementation milestone.**

## D-009 clarification: focus is narrower, ambition is unchanged

The revised focus does **not** reduce:
- mathematical complexity;
- algorithmic ambition;
- spatial and temporal alignment;
- uncertainty quantification;
- statistical analysis;
- independent validation;
- computational performance work.

Nor does it assume that the most complicated algorithm is the most accurate: rigorous baseline comparisons remain mandatory (M02b is the precedent).

**Scientific boundaries carried forward:**
- A small official gap does not show that a particular corner decided the result.
- Observable telemetry differences, modelled local time differences and causal explanations are distinct.
- Measurement uncertainty must be respected.
- Cross-team differences are not attributed entirely to driver skill.

## M03: Decisive qualifying battle discovery (milestone record)

**Problem.** D-009 battles must compare the right two drivers and the exact laps that decided the result. That has to work for any knockout session, with deleted laps, ties, missing times and incomplete provider metadata.

**What was done.** Details in [`research/m03/`](research/m03/README.md).
- Package `src/apex/qualifying/`, pure pandas/numpy, with FastF1 isolated in an adapter.
- Development session: 2026 Azerbaijan GP qualifying. Metadata only; no telemetry.
- The FastF1 classification was verified locally against a transcription of FIA Document 51.
- Rules: FIA 2026 F1 Regulations, Section B, Issue 08 (05 Aug 2026), Art. B2.4.3:
  - (a)(iv), identical times;
  - (a)(v), several drivers without a Q2/Q3 time;
  - (b), unclassified drivers: their order is not derived.
- 90 new tests (167 total), all reported passing locally. M03 was committed as [`5ac2816`](https://github.com/seanthengineer/project-apex/commit/5ac28164969dadc65b86a3085d0b3b9ade5ca777) on 12 Nov 2026; [GitHub CI passed](https://github.com/seanthengineer/project-apex/actions/runs/43217633192). The three cache-dependent Baku session tests skip in CI.

**Design decisions:**
- **Rank each segment on its own official times.** The final classification position is never a proxy for a segment rank.
- **Integer-millisecond arithmetic** throughout. Float durations are rejected.
- **Match race-control deletions to laps by incident time, never by lap number.**
- **Treat a lap as valid only if neither race control nor FastF1 deletes it.** Report every disagreement.
- **Confirm each counted lap against the FIA time of day** at which the official time was set.
- **Never substitute a driver.** A boundary without a time is `not_comparable`.
- **Approve supplemental comparisons explicitly** (`ComparisonRequest`). Nothing is selected by threshold.
- **Do not redistribute official timing sheets.** Reuse rights are not established. The repository keeps:
  - a link and SHA-256 fingerprint of the FIA document;
  - minimal battle-level benchmark values;
  - reduced result tables.

  Full transcriptions stay local and git-ignored.

**Evidence and results** (Baku, development session):
- 88/88 classification fields agree with FIA Doc 51.
- 47/47 official segment times match exactly one undeleted lap, each confirmed by FIA set time (0.31–1.30 s).
- Battles:
  - pole: RUS–LEC, 837 ms;
  - Q3 cut: COL–BEA, 92 ms;
  - Q2 cut: LAW–BOR, 264 ms;
  - supplemental: LEC–PIA, 1 ms.

**Where results challenged earlier assumptions:**
1. **The assignment brief's expected Q2-cut pair was wrong.** It expected Antonelli vs Bortoleto (295 ms). Antonelli was 15th in Q1, advanced, and set no Q2 time, so he was classified P16. Ranking Q1 on its own times gives Lawson (Q1 rank 16) vs Bortoleto. The sources agree; the expectation had used overall positions. **Accepted by the owner in review (12 Nov 2026).**
2. **FastF1's lap-validity metadata is incomplete.** 13 race-control deletions carry no FastF1 `Deleted` flag. None affects the classification.
3. **Lap numbers differ between sources.** Race-control lap numbers exceed FastF1 `LapNumber` by one in this session.
4. **FastF1's `t0_date` requires telemetry.** Without it, the session clock is anchored on paired race-control and session-status events (±1 s).

**Decision.**
- M03 is preserved as a completed, reviewed and CI-verified engineering development milestone, with six project-generated figures and reproducible results. It does not validate sub-lap timing.
- Battle outputs (`battles.json`, `selected_laps.csv`) are the interface to any future corner-analysis milestone.

**Implications.**
- M03 does not resolve the M02b alignment problems, and it claims nothing about where margins arose.
- The intended next visual research direction is two-driver corner/circuit maps with observable speed, brake, throttle and gear overlays on the selected laps. This is a planned objective, not yet an authorized or validated implementation. Quantified uncertainty is acceptable when reported accurately; an unresolved local time difference cannot be attributed to a corner.
- The B and C margins (92 and 264 ms) and the 1 ms supplemental gap are exact whole-lap values.
- **Sub-lap resolvability is an open question.** Whether parts of these margins can be resolved within the lap is unknown.
  - The M02b estimate (about 54 ms SD, pairwise, Suzuka development data, unvalidated) concerns errors at withheld official timing lines only.
  - It is not a general lower bound on resolvable corner differences.
  - No between-line timing estimate has been validated, and M03 validates none.
- **This record does not authorise the next milestone.**

## M04: Two-Driver Corner Atlas (milestone record)

**Problem.** The owner wants to compare two drivers visually through the same corners: entry, braking, minimum speed, throttle recovery, exit and the following straight. The comparison must use the exact M03 deciding laps, real telemetry and an explicit, defensible common coordinate, with its uncertainty kept visible.

**What was done.** Details in [`research/m04/`](research/m04/README.md).
- Package `src/apex/corners/`, pure numpy/pandas, with FastF1 isolated in an adapter.
- Car and position telemetry downloaded for Baku 2026 qualifying only, as authorised.
- Development case: the M03 pole battle, RUS lap 25 vs LEC lap 22.
- Seven figures and a held-out timing-line check at Baku.
- 36 new tests (203 total, passing locally); 55 (222 total) after the review corrections below.
- Approved by the owner after ChatGPT review and published on 14 Nov 2026.

**Design decisions:**
- **Lap identity comes from M03's tracked results, never hard-coded.** FastF1 `LapTime` must equal the official time to the millisecond.
- **Calibration excludes the compared teams.** The reference line, timing-line stations, speed profile and corner zones are built only from other teams' alignment-eligible laps.
- **The comparison coordinate is a station on a shared reference line,** with four registration methods (B, C, D, E-path) always computed together.
  - D is primary because of its M02b record.
  - Every station-dependent result reports the spread across the methods.
- **Corner zones are data-defined.**
  - Boundaries are speed maxima between prominent minima of the calibration speed profile.
  - Common phases come from median calibration lift/brake onset and full-throttle stations.
  - The minimum-speed station is never called an apex.
- **Transitions are brackets, not points.** An event lies between the last sample before it and the first after. Two events are compared only when their brackets are disjoint under every method.
- **Zone time allocations are labelled "indicative" or "unresolved"** under an explicit rule, and their partition of the lap is tested.
- **Stale repeated car samples are excluded by explicit, tested rules,** never smoothed over.

**Where results challenged earlier assumptions:**
1. **M02b's preference for D does not replicate at Baku.** Leave-one-team-out at withheld lines gives SD 56.9 ms for D against 50.2 ms for both C and E-path. The paired differences are unresolved, and every method is worse than at Suzuka.

   Decision: use the Baku σε (56.9 ms) rather than the Suzuka 40 ms for zone uncertainty. This moved T15 from indicative to unresolved, leaving 1 of 10 zones indicative.
2. **Station registration, not sampling alone, limits corner timing.** A station error δσ costs δσ / v. The methods disagree by 10–23 m in the slow sector, which produces 150–270 ms steps over 60 m.
3. **The FastF1 car feed contains stale repeated samples** in 131 of 373 laps. Before the rule was added, one produced a spurious −38 km/h speed difference.
4. **Both pole laps carry a yellow-flag track status.** The race-control timing check shows neither car was in the flagged marshal sectors. For battle C, the same check flags LAW's Q1 lap, which matches M03's steward record.
5. **The M03 clock estimate is confirmed.** With telemetry, FastF1's `t0_date` is within 87 ms of M03's race-control estimate.

**Decision (approved by the owner, 14 Nov 2026).** Preserve M04 as a visual development milestone: observed differences are shown, and corner-level time allocation is reported as mostly unresolved.

**Review corrections (14 Nov 2026, after the ChatGPT visual and scientific review).** No research value changed; the primary results tables are byte-identical before and after.
- **Reference length.** The 5,960.5 m reference against the published 6,003 m was investigated rather than rescaled.
  - Speed-integrated (5,956 m) and raw position (5,959 m) lap distances agree with it.
  - Smoothing, grid and projection change it by ≤ 1.4 m, and elevation adds 2 m.
  - The remainder is consistent with a centreline-versus-driven-line difference (Suzuka shows the same pattern), but that is not proven.
  - It is not an analysis error and does not affect relative comparisons. Alternative rejected: stretching the reference to 6,003 m, which has no physical justification and would disagree with both measured distances.
- **Driver colours** are now the official team colours from F1 live timing (not FastF1's default palette, and not the earlier arbitrary blue/orange). Colours below WCAG 3:1 contrast are darkened at constant hue, and colour-vision separation is checked automatically. Measurement colour scales were moved off team hues.
- **The battle C supplemental comparison is published separately,** with a yellow-flag warning on every figure, because LAW's lap was exposed. The official result and M03's sporting-validity assessment are unchanged.
- **Figure layouts are now driven by the data.** The battle C timing figure had shown the pole pair's hard-coded 837 ms margin.
- **Zone labels** are Z1–Z10, kept distinct from the numbered turns T1–T20.
- **Final scientific clarifications (owner, 14 Nov 2026):**
  - Battle C's Z5 · T5–T6 deceleration-onset comparison is labelled **method-dependent, direction unresolved**. Its brackets separate under every method, but the direction changes between methods; the measurements are preserved.
  - Battle C's Z3 · T3 estimate (+286 ms with D) is **model-dependent and unresolved**, inside the yellow-flag-exposed section.
  - The centreline explanation of the reference-length gap stays a hypothesis.

**Implications.**
- Resolving power, not visualisation, is now the binding constraint on D-009's primary outcome.
- Any section-level claim needs either a better-validated registration or multi-lap evidence of the between-line error structure.
- **This record does not authorise the next milestone.**

---

## M05: Corner Dynamics, Repeatability and Downstream Performance (milestone record)

**Problem.** M04 showed what one lap pair reveals. The open question was which corner-entry, cornering, exit and downstream differences survive across repeated laps. A second question was whether repeated laps help with local timing.

**Evidence.** Details in [`research/m05/`](research/m05/README.md).
- 2026 Baku qualifying: 8 RUS and 7 LEC eligible push laps, at least two per driver in each segment (feasibility outcome A). Each segment is one run on one soft set, new at stint start, so the laps are the 1st to 3rd pushes on that set.
- 11 of 156 descriptor contrasts exceed within-driver variation, all with the same sign in every segment.
- The M04 pole-lap minimum-speed gaps came from extreme laps.
- Exit-to-straight profiles: differences emerge downstream (RUS faster 200 m after T11–T12 and 400 m after T16); the T16 downstream gap is not carried from the exit.
- No corner-level time allocation is resolved.
- Systematic registration differences between methods are driver-specific.

**Design decisions:**
- **Rules before data.** Inclusion rules, feasibility thresholds and statistical criteria were fixed in [`protocol.md`](research/m05/protocol.md) before any multi-lap corner descriptor was computed. Amendments made after the first run are listed with their effects.
- **The lap is the unit of replication.** Statistical intervals were not used where n = 7–8 cannot support them.
- **"Exceeds within-driver variation"** requires complete separation of lap values (brackets used conservatively), the same direction under all four registration methods, and leave-one-lap-out stability.
  - Alternatives considered: t-intervals, rejected because of small n and non-exchangeable laps; and bootstrap of medians, rejected because with 7–8 laps it is unstable and overstates precision.
- **Segments are pooled for power,** but every result is checked within Q1, Q2 and Q3, because track evolution (~−25 ms/min) makes the segments non-equivalent.

**Where results challenged earlier assumptions:**
1. **Single-lap comparisons mislead in both directions.** A lap pair is one draw from each driver's 3–8 km/h lap-to-lap spread at the corner minima.
2. **More laps do not remove systematic registration error.** It differs between drivers: up to 84 ms between methods in one zone, and a 3 m position offset at the S2 line.
3. **The pre-specified exit-to-gain association was mathematically coupled** (median ρ −0.91 by construction) and was replaced.
4. **Scientific review (15 Nov 2026):**
   - **Chance calibration.** "0.05 expected by chance" was a misread pre-specified upper bound. It was replaced by the exact permutation null of the count (p = 1/1,200 within segments), which rules out lap-to-lap variation, not a driver difference.
   - **Tyres.** "New softs" was corrected.
   - **Withdrawn.** A pre-T3 "brake application" was withdrawn as a stale-frame artefact.
   - **T16.** About 1,900 rpm lower engine speed in a higher gear is a gear choice: the Ferrari team-mate also uses 2nd, and so does the Mercedes team-mate (n = 1).
   - **Regulations.** The 2026 context was verified against FIA Section C, Issue 17 (C5.2.7, C5.2.8, C9.6).
5. **Final review (15 Nov 2026): frozen car-feed frames.**
   - **Problem.** RUS's feed freezes at fixed track locations on most laps (before T3, and at the T11–T12 exit on all 8 laps). The M04 stale-sample rules caught only 24 of 78 unreliable RUS samples.
   - **Decision.** A broader rule (`frozen_frames`: any run of ≥ 2 identical speed, RPM and gear samples, its first sample and the sample after it) removes **all car channels** of those samples as unknown. The M04 rule is unchanged, so M04 results are unaffected.
   - **Effect.** The T11–T12 "reversal" (LEC faster at 50 m) is withdrawn as an artefact, and the zone is now classed "emerges". M05-03 no longer draws the frozen-frame brake samples. The 11 "exceeds", the chance calibration and the T16 findings are unchanged.
   - **Alternative considered:** keeping the M04 rule and flagging only the affected station. Rejected, because the brake and throttle channels inside frozen frames are also unreliable.

**Decision (approved by the owner, 15 Nov 2026).** Preserve M05 as a repeatability milestone. It reports repeatable behaviour, documents non-repeatable M04 differences, and keeps corner-level timing unresolved.

**Implications.**
- The next timing advance needs driver-specific registration correction (for example, per-lap position-bias terms estimated at the official lines), not only more laps.
- **This record does not authorise the next milestone.**

---

## Independent review protocol (26 November 2026)

**Problem.**
- The M05 publication passed the project's own review, yet an independent read-only audit found implementation defects in it. The defects did not change the main corner results, but they did change one published downstream claim and the statistical language.
- A single implementing agent reviewing its own work is not enough for research that must withstand serious scrutiny.

**Evidence.** The first Codex audit (26 Nov 2026):
- job `task-mwxa8ai7-cmwox7`, Codex session `01a216f0-e7f3-73a1-a4f0-375baee95313`, read-only, at commit `2464abc`;
- it reproduced the 11 published contrasts and both relabelling counts, and found seven issues (F1–F7);
- The coding assistant reproduced every implementation defect independently.

**Alternatives.**
1. **Ad hoc external reviews when the owner asks.** Rejected: too late and inconsistent.
2. **The plugin's automatic stop-time review gate.**
   - **What it offers:** it is read-only and scoped to this workspace.
   - **Why rejected:** its Stop hook does not honour `stop_hook_active`, so a blocking verdict can trigger a full review at every stop, with no cycle limit.
3. **Explicit, staged, bounded delegation.** Chosen.

**Decision (owner authorization, 26 Nov 2026).** The independent review protocol:
- **Roles.**
  - The coding assistant is the lead engineer and coordinator.
  - OpenAI Codex is the independent reviewer, working through the installed plugin in a read-only sandbox.
  - ChatGPT keeps research direction and publication recommendations.
  - The owner keeps final authority.
- **Review stages.** For substantial changes, Codex reviews:
  - the plan;
  - the implementation;
  - any new statistics;
  - the final documentation.
- **Handling findings.**
  - Findings are classified: verified defect, methodological concern, documentation, or disagreement.
  - Defects are fixed test-first.
  - At most three substantive cycles.
  - Unresolved disagreements go to the owner, without manufactured consensus.
- **Approval.** No Codex approval or passing test suite authorizes a commit, push, merge or publication.
- **Review gate.** It stays disabled; it can be enabled per workspace only on the owner's request.

**Implications.**
- The project instructions §8a.
- The protocol's first application is the M05 correction below.

## M05 scientific-integrity correction (26 November 2026, awaiting owner approval)

**Why M05 was reopened.** The independent audit found:
- **F1, F3, F4, F7: implementation defects.**
  - Registration integrated frozen car speeds before they were removed.
  - Speeds and events were read across removed samples.
  - Several failure paths were unsafe.
- **F2, F5, F6: methodological concerns.**
  - The lap-level permutation numbers were described as "ruling out lap-to-lap variation", although laps share runs and tyre sets.
  - Four related registration methods were treated as independent confirmations.
  - The T15 wording conflated two speed measurements.

The owner authorized a controlled local correction (no commit or push, no M06).

**Reproduced evidence.**
- **F1:** re-registration from the retained samples moved zone times by up to 117.6 ms (B) and 8.0 ms (E-path). C and D moved by ≤ 0.13 ms; the position feed is not frozen.
- **F3, F4, F7:** minimal hand-built laps reproduced each defect, and each now has a regression test that fails on the 15 Nov code.

**Alternatives and trade-offs.**
- **F1: three options for handling frozen speeds in registration.**
  1. Delete samples and bridge linearly. Chosen, as a model estimate.
  2. Reconstruct speed from the position feed. Rejected: it would make B and E-path depend on the method they are compared with.
  3. Drop the affected laps. Rejected: it would discard most RUS laps for a local problem.

  The linear bridge is checked in two ways. A position-feed audit finds the residuals within the gap-free spread. Monotone stress bands (kinematic and hold) leave every station-read separation intact.
- **F4: widened brackets rather than discarding events.** Brackets are widened where hidden data could supersede a transition, which keeps the information. An event is "ambiguous" only when a whole transition could be hidden.
- **F2: no "more favourable" test was sought.** The lap-level numbers are kept as a descriptive reference. A run-level reference shows the floor that one session allows (2/20; 2/8). Paired segment contrasts carry the replication evidence.
- **M04 isolation: the gap-aware rules are an explicit opt-in.** M04 regeneration reproduces its published tables.

**Corrections and impact.**
- The published rules re-run on the raw registration reproduce the 15 Nov verdicts exactly, so every change is attributed.
- **Unchanged:**
  - the same 11 corner contrasts exceed within-driver variation (Z8 zone-end speed now with 7 RUS laps);
  - T16 +400 m separates, and its gap emerges between the exit and +400 m;
  - all 10 zone times are unresolved.
- **Withdrawn: T11–T12 +200 m "faster on every lap".** It no longer separates under all four methods (B overlaps by 0.2 km/h; C, D and E-path and every segment separate). +50 m and +100 m are unsupported, and T11–T12 becomes "unresolved".
- **Sensitive:** two fixed-station entry speeds (T1, T2) are sensitive to driver-specific station shifts of 2–5 m.
- **Statistical language:** narrowed throughout.
- Original records are archived. Protocol amendments D1–D8 are appended, with the original text unchanged. Details: [correction record](research/m05/correction-2026-11-26.md).

**Unresolved.**
- The bridge is a model estimate.
- The cadence and kinematic limits are engineering choices.
- Driver-specific systematic registration error remains the binding constraint.
- Car and driver remain confounded.
- **Pre-existing, outside scope:** the published M04 battle C `corner_markers.csv` carries provider marker coordinates that the current M04 script does not redistribute. By owner decision (26 Nov 2026) it is kept unchanged.
- **Inherited rule:** "truncated" full throttle has no minimum duration (Codex closure review; did not occur at Baku). Changing it would need a protocol amendment.

**Where results challenged earlier assumptions.**
1. Removing unreliable samples is not complete until **every** consumer of those samples respects the removal: registration, interpolation, events and figures.
2. A relabelling calculation with laps as units cannot carry inferential weight when laps share runs and tyre sets.

**Independent closure.** The three edge-case fixes made after the bounded verification were verified by one owner-authorized Codex closure review (`task-mwxrmnpe-ifxukz`, "CLOSURE: VERIFIED"); see the [correction record §9b](research/m05/correction-2026-11-26.md#9b-cycle-3-final-review-and-the-bounded-verification).

**Status.** Committed on the feature branch `fix/m05-scientific-integrity` under the owner's conditional publication authorization of 26 Nov 2026. The merge into `main` awaits the owner's approval.
- **M06 remains unauthorized.**
- **This record does not authorise the next milestone.**

## M06: Cross-circuit registration accuracy (execution record, 26 November 2026, awaiting owner review)

**Problem.** Can APEX reconstruct elapsed time between official timing lines across circuits, measure and reduce systematic registration error, and state defensible resolving-power limits? (Proposal: `research/m06/proposal.md`; owner approved D1–D12 on 26 Nov 2026, including B50 = 50 ms.)

**Note on the earlier record.** The M05 correction entry above says "M06 remains unauthorized"; that was true when written. The owner authorised M06 execution on 26 Nov 2026 (D11: stale operative lines in the project instructions updated).

**Decisions taken during execution (all recorded before the results they affect, in `research/m06/progress.md`).**
- **F1 circuit selection frozen** before any download: greedy k-centre on public descriptors from {Suzuka, Baku}, reserved circuits excluded in every season.
- **Primary metric** as frozen (F0): start/finish-only fit, withheld S1→S2 duration, paired against frozen D, circuit-weighted.
- **Banded solver** (numpy only, opt-in, equivalence-tested) for the M06 path; scipy not needed (D6 not exercised).
- **E2 design**: fold geometry fixed to the generating reference (compute); injection into 3 of 10 teams with a signed amplitude, adopted after a synthetic smoke test showed a bimodal-median artefact; the original mixed-sign design kept as a reported stress case.
- **Guarded loading must include race-control messages**, or FastF1 does not flag track-limit deletions (found when the Baku reproduction first failed).

**Evidence.** Two development sessions (Suzuka 2025 Q, Baku 2026 Q). K0 (plain C) duration RMS 34.9/55.1 ms against frozen D 42.8/64.2 ms; H1 (per-lap time shift) not supported, and the semi-synthetic test of the mechanism gate (R-E2) failed its false-positive limit (Baku, 2 m metre offset, 4 of 20), so the mechanism tests are non-diagnostic and the mechanism is not identified; the adoption margin is sensitive to the anchor clock offset that FastF1 builds into lap start/finish times. Details: `research/m06/report.md`.

**Outcome and blockers.**
- Gate 0b **failed as specified** (R-canary for E-path and E-dist); G1 adoption is reported only as conditional.
- Stage 1 acquisition **blocked**: the F1 live-timing API returns HTTP 401 without the owner's account login (the coding assistant must not handle credentials). The attempt itself was premature (relied on G1 while 0b had failed); it obtained no data.
- G2, F2 and independent validation **not reached**; no reserved session downloaded or opened; sealed test untouched.

**Where results challenged earlier assumptions.**
1. Anchoring a smooth trajectory to official times (Method D) **degrades** elapsed-time accuracy relative to the unanchored C trajectory on both circuits, and imports anchor clock offsets into durations.
2. FastF1's official start/finish times are themselves **derived** from the earliest-received sector message, so "masking interior fields" after FastF1 does not fully isolate them.
3. An anchor-free car/position lag estimate (≈ −0.1 s) **contradicts the sign** of the configured +0.09 s (unresolved).

**Independent review.** Codex closure check (sign conventions: verified) and implementation cycles 1–3 (`research/m06/progress.md`, report §11–12). Unresolved disagreements are documented with both positions.

**Status.** Local branch `feat/m06-cross-circuit`, uncommitted; awaiting owner review. **This record does not authorise M07, further acquisition, or access to reserved sessions.**

## M06 continuation (27 November 2026, awaiting owner review)

**Problem.** The owner's "M06 Recovery and Continuation" instruction (FastF1 authentication renewed) asked for five things:
- resolve gate 0b;
- test whether K0's advantage survives plausible anchor-clock offsets;
- settle the implementer/reviewer disagreement over FastF1's interior-message-derived lap boundaries;
- resume the frozen acquisition rules;
- continue the remaining stages.

**Decisions (each decision rule pre-registered in `research/m06/progress.md` before its experiment):**
- **A1 (canary amendment, post hoc, owner-requested).**
  - Evidence: a dose-response shows that frozen E's canary failure is a finite-anchor-weight property, and a 5 ms negative control fails as required.
  - Decision: R-canary's E clause is evaluated at s_anchor = 10⁻⁵ s. Gate 0b passes under A1; the original "failed as specified" verdict is preserved.
- **P2 offset framework.**
  - Rule: a common shift of both target anchors, with a plausible range of ±65 ms fixed from line-only differences before any offset result.
  - Outcome: the survival criterion **failed** (Baku, −30 ms). Pre-registered as reported, not blocking.
- **P3 line-only anchors.**
  - Method: FastF1's parser re-run without S1/S2 sector messages.
  - Outcome: the pre-registered "no material leakage" rule **failed as written** on 9 of 12 sessions. The diagnostics show no label leakage.
- **Stage 1 and Stage 2 acquisition.** Ten development sessions were acquired by the frozen F1 order and season rule, each recorded before download. One was replaced under the wet rule (Sochi 2021 → 2020).
- **Fold seed rule and `FoldError`** (verified defect). A divergent LOTO reference at Albert Park 2026 (35.9 km) had produced a false G2 FAIL. The fix changed exactly one seed across 12 sessions; the original result is kept.
- **F2 frozen** (`research/m06/F2-validation-amendment.md`, SHA-256 `a4e653a8…`).
  - Candidate K0 against frozen D; R-V and R-B50 unchanged; speed-only band frozen (σ_m = 2.4283 m).
  - **Release not granted.**

**Evidence (twelve circuits, one Q session each).**
- G2 passes: improvement 29.6 ms, CI [−50.3, −11.5]; K0 better on 10 of 12 circuits.
- Laps where both methods succeed: 7.8 ms, CI [−13.2, −2.6].
- D fails when a target anchor falls outside the cleaned telemetry coverage, and depends strongly on the anchor derivation (up to +95 ms) and clock offset. K0 does neither.
- The band is calibrated on average (0.948), but not per circuit (6 of 12 outside).

**Where results challenged earlier assumptions.**
1. The E canary failure was a method property, not a harness defect. My 26 Nov reading was right in substance but untested; now it is tested.
2. Codex's boundary concern is **substantiated in magnitude**: interior messages reach the anchors and move D's held-out errors materially. My position that this is "anchor noise" holds only in the narrower sense that no label leakage is detected.
3. G2 on six circuits rested on one circuit; the 12-circuit result does not.
4. The speed-only band, calibrated on two circuits, does not transfer per circuit.

**Outcome.** Stage 5 is **blocked pending owner decision R0** (F2 §9). No reserved or sealed session was accessed. No Codex cycle was run in the continuation (budget exhausted); the continuation's results are not independently reviewed.

**Status.** Local branch `feat/m06-cross-circuit`, uncommitted. **This record does not authorise validation access, M07, or publication.**

## M06 final completion (27 November 2026): R0 review, development-only closure, publication

**Problem.** The owner authorised one read-only Codex review of the R0 leakage question, validation if R0 could be legitimately resolved, a figure gallery, and a commit and push of the feature branch.

**Decisions:**
- **LC label-counterfactual test.** The decision rule was pre-registered before implementation (`research/m06/progress.md`). It passes on all 12 development sessions.
- **R0 rule.** R0 is resolved only if the independent review finds no unresolved pathway. **Codex: "R0: NOT RESOLVED".** A shared provider label-error pathway is untested by LC, LC has verified pairing and control defects, and the "could only favour D" claim is unsupported. **The validation panel was not accessed.**
- **Fold-seed median per fold** (verified defect, fixed test-first). No seed changed on any session, so no result changed.
- **2025 live-timing team colours** were added to `apex.corners.style` (`COLOUR_SOURCE` unchanged, so the M04 and M05 figures are unaffected).

**Where results challenged earlier assumptions.**
1. My second leakage test (LC) was correctly specified for consistent labels but blind to provider label errors.
2. The claim that leakage could only favour the baseline was wrong, because K0 also uses boundary-dependent slicing.

**Outcome.**
- M06 is completed as a **development-only milestone on 12 circuits**, with validation blocked for a documented scientific reason.
- 19 figures and a reader-facing gallery are published on `feat/m06-cross-circuit`.
- No merge, and no PR.
- Future work: a label-error counterfactual, then validation under a re-frozen F2.

## D-010: Backend-first qualifying roadmap (27 November 2026)

**Owner decision.** Approve the direction of M07 as a **Multi-Season Qualifying Comparison Backend**, with execution order M07, M08, M09, M10. M07 planning is authorized; implementation has not started. M08–M10 are planned, not authorized for execution. M06 remains closed as a development-only milestone. Do not revise completed M01–M06 results to implement this roadmap.

**Goal.** APEX must eventually allow a reader to choose a year and Grand Prix qualifying session, select one of the consequential comparisons, and inspect generated corner-by-corner data, graphs and explanations. The user interface comes last. The project is limited to **Grand Prix qualifying** and to its most consequential classification boundaries under D-009:
- Q3 pole: first versus second, with a clearly approved supplementary P3 comparison when warranted by an explicit selection rule.
- Q2 to Q3: last driver advancing and first eliminated, using their **Q2** deciding laps.
- Q1 to Q2: last driver advancing and first eliminated, using their **Q1** deciding laps.

These are segment ranks, not starting-grid ranks. The advancement count changes with the format and field size. No full-grid comparison product, race analytics, or sprint-qualifying support is required by this decision. Historical exceptions must be rejected transparently rather than silently approximated.

**Existing evidence.** M03 implements qualifying battle discovery and exact deciding-lap matching for Baku 2026. M04 implements a reusable two-lap corner atlas and a supplemental advancement battle. M05 examines repeatability and downstream behavior. M06 compares sector-duration reconstruction across twelve development circuits but does not validate corner-level timing. FastF1 session loading already accepts a year, event and session; this does **not** demonstrate that the combined battle-to-figure workflow functions across years and events.

**Sequence and acceptance focus.**

| Milestone | Scope | State |
| --- | --- | --- |
| M07 Multi-Season Qualifying Comparison Backend | Combine existing modules into a callable, tested, non-interactive pipeline that accepts supported year/event inputs; discovers decisive battles; analyzes their verified deciding laps; generates evidence-labelled figures and tables; and handles unsupported sessions explicitly. Verify operation on different seasons, tracks, drivers and qualifying formats. | Direction approved, design not frozen, implementation not started |
| M08 Timing Integrity and Independent Validation | Investigate provider timing-label error pathways left unresolved in M06; establish separate preregistered checks and independent validation if justified. Do not retroactively reopen M06 or use protected data without a legitimate release. | Planned |
| M09 Advanced Corner Performance Analysis | Improve entry, apex, exit and following-straight measurements, and resolve time differences only where scientific evidence permits. A Corner Influence Model is conditional, not a mandatory complexity target. | Planned |
| M10 Interactive APEX Application | Build the simple reader-facing session and battle selection interface, synchronized figures, circuit map navigation and exports **only after** the backend meets its acceptance standard. | Planned, last |

**Engineering principles.** Reuse established packages. Do not build speculative layers, unnecessary services, or a UI before the backend. Continue to distinguish measured channels, derived station, model-dependent timing, and unsupported causal inference. Include readable graphics with engineering-level detail and plain-English captions. Retain all history, CI checks, audit corrections and scientific limits. New work must not rewrite the closed milestones.

**Next action.** Plan M07: inspect actual code boundaries, specify a minimal callable request/result contract, pick representative supported qualifying sessions, define clear failure responses and acceptance tests, then seek approval for the scoped implementation. No M07 downloads, new analysis or coding were authorized by this decision alone.

## M07 implementation: method decisions (27 November 2026, awaiting owner review)

**Problem.** The owner's comprehensive M07 assignment of 27 Nov 2026 asked for one backend connecting M03 battle discovery to M04 corner analysis for any supported Grand Prix qualifying session. Applying the earlier code to new sessions exposed decisions the earlier milestones never had to make. The record is in [`docs/research/m07/`](research/m07/README.md) and the review in [`review.md`](research/m07/review.md).

**Decisions, with the evidence behind each:**

1. **Red-flag interruptions.**
   - **Evidence:** M03 rejected any session with more than one `Started` per segment, and Suzuka 2025 Q (a panel case) was red-flagged in Q2.
   - **Decision:** an `Aborted` event suspends the running segment and the next `Started` resumes it. Only well-formed sequences are accepted.
   - **Safeguards:** a deciding lap is rejected if it overlaps a suspension or disagrees with FastF1's own segment split. A battle in an interrupted segment is `limited`. The M03 default is unchanged.
2. **Deciding-lap evidence.** A deleted lap, a set-time mismatch, or contradictory race-control evidence touching the lap rejects the battle, and no other lap is substituted (Codex cycles 1 and 2).
3. **Zone time differences.**
   - **Evidence:** the M04 rule labelled a zone time "indicative" when every method agreed and the smallest difference exceeded 4σε. Codex cycle 1 showed that the timing-line check (one withheld line at a time) does not establish the error at corner boundaries, nor its covariance, and M06 R0 is open.
   - **Decision:** in the default mode of M07 every zone time difference is reported as **unresolved**, with its method range. Legacy mode, which only replays the published M04 Baku analysis and is refused for any other session, keeps the M04 heuristic. The timing-line check is an opt-in diagnostic, and no value is carried over between sessions.
   - **Implication:** the one M04 Baku zone labelled "indicative" is unresolved under M07. M04's published record is unchanged, and legacy mode replays it exactly.
4. **Cleaning and gap rules everywhere.** The permanent M05 rules now also apply to calibration: the reference profile and the reference phases never bridge removed samples. Speeds and gears read at a station need a time-adjacent bracket of at most 0.6 s.
5. **Classification provenance.** A session for which FastF1 derived the qualifying classification from lap times is rejected, because matching laps to such "official" times would be circular. The check wraps FastF1's own fallback; identifier columns proved unreliable.

**Alternatives considered.**
- Keeping the M04 zone-time heuristic: rejected as over-claiming.
- Rejecting every interrupted session: this would have excluded 5 of 13 cached sessions, including the Suzuka panel case.
- Fetching circuit markers online: not authorised.

**Implications.**
- Corner time allocation remains unresolved in every M07 output.
- Most cached sessions are `limited` until circuit markers are fetched, which needs owner approval.
- The earlier packages are unchanged at their defaults.

## M07 remediation: method decisions (28 November 2026, awaiting owner review)

The owner did not accept M07 for closure (1 complete, 35 limited, 3 rejected of 39) and set a remediation assignment. Decisions taken within it:

1. **FIA verification for every session, not Baku only.**
   - **Problem:** only Baku 2026 was cross-checked against an FIA document.
   - **Decision:** a reusable component. `scripts/m07_fia_fetch.py` finds each session's FIA *Final Qualifying Classification* in the FIA listing, fingerprints it and parses it with `apex.qualifying.fia_document`. `apex.comparison.fia` compares every entry with FastF1 (entry, identity, position, Q1 to Q3 times), re-derives the knockout boundaries and identical-time order from the FIA times, and reports a field-level table.
   - **Licensing:** the M03 policy is unchanged. Only links, document identities and hashes are committed; transcriptions stay local, and published runs carry counts and disagreeing fields only.
   - **Rule:** a session without a verified FIA document is now `limited` (`fia_unverified`), replacing the earlier note. Where FastF1 differs, the FIA document is used (the M03 rule). FastF1 entrants absent from the FIA sheet who set no time stay at the back.
   - **Evidence:** on Baku the parser equals M03's independent hand transcription in all 242 cells.
2. **Circuit markers.** The owner-approved metadata-only request was made once per session and recorded (`results/circuit_marker_acquisition.csv`). Markers now carry the circuit key and year they were requested for. A marker set labelled for another circuit, or lying more than 150 m from the session's own reference (the existing M04 rule), rejects the battle (`markers_mismatch`). No new threshold was introduced.
3. **Partial registration coverage.**
   - **Problem:** a battle was rejected outright when one registration did not reach the finish line.
   - **Evidence:** on the three cases, two (Melbourne C, Las Vegas A) lose the final 33 to 42 m because frozen frames near the line were removed. One (Montréal C) is method C, the method without timing anchors, ending 2.7 m short, although real samples run 0.65 s past the line.
   - **Decision:** model times are computed only where a registration covers the station. They are NaN elsewhere and never extrapolated. Whole-lap checks of an uncovered method are "not evaluable" rather than failed. The battle is `limited` (`partial_coverage`) with the missing section stated. This is opt-in (`partial=`), so the M04 replay is unchanged.
4. **Car numbers compared as numbers.** The Codex closure review found that `CAR 04` and `4` were treated as different cars. It is fixed in the M03 deletion parser and in the M07 evidence gate.
5. **Acceptance rules frozen before results.** [`docs/research/m07/acceptance-protocol.md`](research/m07/acceptance-protocol.md) fixes the eligibility conditions (E1 to E4), keeps environmental non-equivalence in the denominator for the primary figure, and requires zero unexplained failures.
