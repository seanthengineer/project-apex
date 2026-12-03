# M09 progress

Working record of the M09 stages, for resuming work safely. The frozen protocol is [`protocol.md`](protocol.md).

| Stage | Status | Record |
|---|---|---|
| M09.1 scope and planning | complete | blueprint delivered (not stored) |
| M09.2 protocol, evidence gate | complete (`dc9e24d`) | `protocol.md` v1.0, `protocol.sha256`, `src/apex/corner_analysis/{contracts,evidence_gate}.py` |
| M09.3 + M09.4 corner phases, cohorts, downstream | complete (backend; see the commit after `8be2d23`) | see below |

## M09.3 + M09.4 (3 December 2026)

**Backend**
- **Shared session:** `session.py`. The M07 backend runs once, and its context is kept in memory (`ComparisonResult.context`). Target-lap integrity is computed once per session, and each registration once per lap.
- **Per-lap corner phases:** `phases.py`.
- **Repeated-lap cohorts:** `cohort.py`, promoted from `scripts/m05_*.py`.
- **Downstream straights:** `downstream.py`.
- **Orchestration:** `pipeline.py`.

**M07 change.** One in-memory field (`ComparisonResult.context`). Outputs are unchanged.

**Frozen M09.2 files.** Unchanged; `scripts/m09_protocol_freeze.py --verify` passes.

**Regression on cached Baku 2026.** The M05 replication mode reproduces the published values exactly:
- all 160 corner verdicts and deltas (11 exceed, out of 156 judged);
- the per-contrast relabelling references;
- every downstream verdict, with T16 +400 m separated and the profile classified "emerges".

**M07 parity.** The deciding-lap values reproduce the published M07 corner tables of Baku 2026 battles A, B and C exactly:
- 1,445 finite values, under every method;
- identical missing-value patterns.

**Baku development run (cache only; development data, no new finding).**
- **Battle A cohort (RUS 8, LEC 7 laps; gate A).** On M07's circuit with M09 gating, 12 contrasts separate under all four methods, all at most conditional. The M05 groups recur (T1 approach, T2 and T15 entry, T16 gear), and T16 +400 m separates again.
- **T11–T12.** It separates at +400 m, a station that M04's zone geometry did not provide; this is a geometry difference, not a contradiction of M05.
- **Battle B cohort (COL 5, BEA 6; gate A).** 13 contrasts separate.
- **Battle C cohort.** Unsupported: BOR has 2 eligible laps (Q1 only), below the M05 pilot minimum of 3.

**Finding during integration.** The Baku deciding laps (RUS 25, LEC 22) are outside the M07 alignment-eligible panel, because of a session-wide track-status code.
- Target-lap integrity is therefore diagnosed per analysed lap, against the unchanged eligible panel (`PreparedSession.target_for`).
- Without that, every location measurement of the deciding laps was "not assessed".

## M09.5 (3 December 2026): checkpoint

**Completed.**
- **M09.5A:** amendment M09-A1 frozen before any panel request (`c37b547`, `protocol-A1.sha256`).
- **M09.5B:** prospective panel and ledger frozen (`4e08b8b`, `panel.sha256`); acquisition in the frozen order, P6 primary rejected by M07 and the pre-specified fallback used (`ba1c42a`).
- **Analysis and hypotheses:** 6 sessions, 18 battles (all limited); H1 PASS, H2 PASS, H3 NOT EVALUABLE. See [`results/README.md`](results/README.md).
- **M09.5C:** figures A to E (showcase: Mugello battle A, Z1), F and G in `figures/`.
- **Claims:** 638 traceable claims, none above conditional.

**Unfinished.** M09.6 (independent review, F.12) has not started and needs a new assignment. No chapter `README.md` or `report.md` gallery yet.

**Blockers.** None. The F1 TV token is valid until 5 December 2026.

**Next exact action.** Owner review of this branch; then the M09.6 assignment.

## M09.6 (3 December 2026): independent review and publication

**Independent review, cycle 1** (Codex, read-only): "CLOSURE: NOT CONFIRMED".
- **Confirmed:** the freeze chronology, the P6 fallback, the showcase selection, the target-lap passes, the F.6 reproduction and every H1 to H3 count.
- **Findings:** V1 to V10, M1, M2, D1 and D2. Dispositions are in [`report.md`](report.md) section 9.1.

**Corrections.**
- **M09-A2** (`111f8a5`): minimum-search domain, derived readers, row provenance, freeze verification, evidence counts.
  - Effect: 260 minimum speeds and 260 gears now carry the limitation; 259 of each moved from supported to conditional (one of each was already conditional).
  - No H1 to H3 item or verdict changed.
- **M09-A3:** G.1 provenance completed on downstream reads, downstream comparisons and rows outside the gate.
  - Frozen before regeneration.
  - Against the A2 output, 146 result files differ in provenance columns only: 0 value changes, 638 of 638 claims identical, identical evidence counts and verdicts.
- **New scripts:** `m09_manifest.py` (G.2 session manifests) and `m09_target_grid_audit.py` (V6 audit: no flag changes under nine fixed grid origins; lowest support 0.985).
- **New test:** `test_m09_publication.py`, covering the F.3 scan of claims, tables, figure text and publication text, plus the G.1 and G.2 record checks.
- **Figures:** all seven regenerated (V9, D2).

**Publication.**
- [`report.md`](report.md): ten sections, the review dispositions and the limitations.
- [`README.md`](README.md): a gallery of the seven figures.
- [`results/README.md`](results/README.md): counts corrected to 1 / 10 / 7.

**Independent review, cycle 2** (Codex, read-only): "CLOSURE: NOT CONFIRMED".
- **Confirmed fixed:** V1, V3, V9, V10. **Acceptably disclosed:** V2, V6 (the reviewer derived an origin-independent lower bound of 0.984 for the lowest support, so no flag can change on this panel) and M2. The A3 freeze chronology was reproduced.
- **Partly fixed:** V4, V5, V7, V8, F.3, D1, M1, D2. Dispositions are in [`report.md`](report.md) section 9.1.

**Cycle 2 corrections.**
- **M09-A4:** provenance for the 367 deciding-lap quantities that are not compared (300 model-derived quantities with no evidence use and 67 event locations absent on a lap; this reason was misstated as "one lap lacks the value" until M09.7). Frozen before regeneration (`protocol-A4.sha256`). Against the A3 output, only those 367 rows changed, in provenance columns; every compared row, H1 to H3 item and verdict is identical.
- **V4:** the zone-end test now asserts withholding; a direct test exercises the guard; the A2.2 scope is stated in the protocol and the report.
- **V5:** `m09_evidence.py` counts cohort contrasts (1,170 corner phase contrasts: 1,128 judged, 76 separating; 248 downstream: 246 judged, 27 separating); per-use totals recomputed.
- **V8:** manifests record the SHA-256 of the protocol and implementation files and the freeze record they match (`protocol-A4.sha256`); the commit fields are renamed to say what they are.
- **F.3:** clause-level scan in which a limitation must apply to the matched assertion; the reviewer's adversarial sentences are planted failures; the rendered text of every figure (`figures/figure_text.json`) is scanned; the inventory is asserted. New test: every claim's eligibility against its source row (F.2, F.11).
- **Documents and figures:** D1, M1 and D2 corrections in the report, both READMEs and figures C, D, F and G. Report section 9.2 assesses F.1 to F.12.

Commit `4d223a6`: 1,024 tests passed locally, Ruff clean, freeze verification OK; CI success ([run 47140556698](https://github.com/seanthengineer/project-apex/actions/runs/47140556698)).

**Independent review, cycle 3 of 3** (Codex, read-only, on `4d223a6`): "CLOSURE: NOT CONFIRMED".
- **Verified fixed:** V4, V5, V7, V8. Reproduced: A4 changed exactly 367 of 2,250 phase comparison rows, provenance columns only; all classified comparisons and hypothesis items identical; evidence totals; H1 to H3; M07 Baku (maximum error 7.11 × 10⁻¹⁵) and M05 (11 of 156) references.
- **Open, verified defects (major):** F.3 (the wording scan has reproducible false negatives, inventory gaps and incomplete rendered-text capture) and F.2 (Figure D's directional downstream cohort markers carry no eligibility).
- **Open, minor:** M1 (one H2 sentence in 6.2), D1 (the reason given for the 300 model-derived withheld rows), D2 (Figure E per-cell counts, Figure C range heading, Figure G wording), V8-doc (results README schema scope; legacy fields in `hypotheses.json`).
- **Disposition:** no review cycle remains, so these are recorded in [`report.md`](report.md) sections 9.1 and 9.2 and not corrected without review. **F.12 is unmet**, and F.2 and F.3 are assessed unmet.

**State at the end of M09.6.** The open cycle-3 findings above; V2 (frozen runner exception handling) before the runner is reused; M2 (cache-dependent regression parity in CI). Next action then: owner decision on the open findings and on merging.

## M09.7: final corrections and exceptional closure audit (3 December 2026)

The owner authorised one more correction pass, one exceptional independent audit beyond the three planned cycles, and the merge into `main` if every closure condition holds. No new hypothesis, method, session or experiment was introduced, and no frozen file changed.

**Corrections** (dispositions in [`report.md`](report.md) section 9.1):
- **F.2:** Figure D draws separated downstream stations as neutral markers and states no direction. Figures C and E state a direction only for rows whose recorded eligibility is at least conditional.
- **F.3:** the scanner moved to `scripts/m09_wording.py`, with excuses bound to the assertion they qualify. Every demonstrated bypass (19 sentences) is planted as a failure, alongside 29 further variants. The scan now covers every text file of the chapter, the inventory is derived from the hypothesis record and session summaries, and figure text (with tick labels) is captured after drawing. Report section 9.3 records the manual reading.
- **M1, D1, D2, V8-doc:** report sections 3.2, 3.3, 4, 5.2, 6.2 and 9, both READMEs, and Figures C, E and G.
- **Figures:** C, D, E and G regenerated; A, B and F byte-identical.

Commit `cd9519d`: 1,091 tests passed locally (0 skipped, cache present), Ruff clean, freeze verification OK, figures reproduced byte-identically on a second run; CI success ([run 47173136153](https://github.com/seanthengineer/project-apex/actions/runs/47173136153): 1,075 passed, 16 cache-dependent skipped).

**M09 Exceptional Closure Audit, following review cycles 1–3** (Codex, read-only, on `cd9519d`): **"CLOSURE: NOT CONFIRMED"**.
- **Verified fixed:** M1, D2, V8-doc. Figure D and Figure E's gate are confirmed; all planted bypasses are rejected; the freeze is intact; F.1 and F.4 to F.11 are met (F.8 only under the frozen configuration definition, disclosed clearly).
- **Blockers (verified; I reproduced them):**
  - F.2: Figure C prints signed envelopes for rows below conditional eligibility.
  - F.3: the scanner accepts new adversarial constructions, falsely rejects one subject-negated sentence, and has two inventory gaps (an extra figure PNG; the `figure_text.json` basename exclusion).
  - Minor: figure-text over-capture of out-of-range ticks; one D1 sentence (12 peak-deceleration comparisons lack a per-lap value).
- **Disposition:** recorded in [`report.md`](report.md) sections 9.1 to 9.3 and not corrected, because the audit was the last authorised review. **F.2, F.3 and F.12 are unmet. M09 is not closed and was not merged into `main`**, as the assignment required.
- **Next action:** an owner decision on these blockers (a new assignment would be needed to correct and re-review them).

**Unfinished, disclosed, outside M09.7 (state at the end of M09.7):** V2 before the runner is reused; M2 (cache-dependent regression parity skips in CI); V6 (the M08A consensus grid needs an M08A amendment); R0 and the unexplained timing error term.

## M09 finalization: publication policy v2.0 and release (3 December 2026)

The owner changed the publication acceptance requirements transparently ([publication policy v2.0](../../../engineering/publication-policy.md)) and authorised one final bounded release review and the merge if the revised release requirements pass. No new experiment, session, hypothesis or method was introduced; no frozen file, result table, claim or verdict changed. The earlier review outcomes above are preserved.

**Done.**
- **Policy.** [Publication policy v2.0](../../../engineering/publication-policy.md) (evidence levels, the mapping from frozen records, supersession of F.2, F.3 and F.12, the release checklist) and the [measurement uncertainty specification](../../../engineering/measurement-uncertainty.md).
- **Figures.** C gives every comparison its level (the closure-audit F.2 finding); D labels downstream separations Exploratory in the higher driver's colour and role marker; E is unchanged.
- **Corrections.** The D1 sentence (12 peak-deceleration comparisons lack a per-lap value).
- **Scanner.** Four straightforward fixes; three known limitations as strict expected failures; figure-text capture limited to drawn ticks and visible axes.
- **R0.** Retired, unresolved ([record](../archive/r0-retired.md)). The [engineering archive](../archive/README.md) indexes historical material in place.
- **Public chapter.** [`research/m09/README.md`](../../../research/m09/README.md); M09 rows in the research and milestone indexes.
- **Report.** Section 9.4 records the decision, the corrections, the levels, the criteria under v2.0 and the manual inspection.

**Release checks** (before the release commit): full suite 1,100 passed, 0 failed, 0 skipped (local cache present), 3 expected failures (the documented scanner limitations); Ruff clean; freeze verification OK (panel and A4); publication scan 0 violations, inventory complete (158 expected, 167 text files, 7 figures, every figure with rendered text); all seven PNGs and the figure text reproduce byte-identically on a second run; no `src/`, frozen, result or earlier-milestone test file changed since `972a6fc`.

**Release review.** The single bounded release review under policy v2.0 (commit `8677b33`) returned **"REVISED M09 RELEASE: BLOCKED"**. Two release blockers:
- **B1:** 29 comparisons with no paired value under any method were counted as Exploratory.
- **B2:** M06's 61.5 and 91.1 ms (withheld S1→S2 duration RMS) were labelled as errors at a withheld line.

There were also four advisories (A1 to A4). Report section 9.4 has the table. CI on `8677b33` succeeded (run 47192578965: 1,084 passed, 16 cache-dependent skips, 3 expected failures, Ruff clean).

**After the review (not re-reviewed).** The smallest corrections for B1 and B2, and the advisories A1, A3 and A4, were applied test-first. The level split is now 558 / 943 / 324 / 58 / 367, recomputed by a regression test. Only Figure C's caption changed. A2 is recorded, not applied.

**Not merged.** A genuine release blocker was found by the only authorised review, so under the assignment no pull request was opened and nothing was merged. The owner decides whether the applied corrections are merged as they stand or after a confirmation review.

## M09 owner-approved engineering release and merge (3 December 2026)

After the bounded release review returned BLOCKED on commit `8677b33`, B1 and B2 were corrected and covered by targeted tests in `19066f2`. No subsequent independent review was run. The owner accepted the corrected implementation for an engineering release under publication policy v2.0; the historical review outcomes remain unchanged.

- **PR:** [#9, Advanced corner analysis](https://github.com/seanthengineer/project-apex/pull/9), merged into `main` with a normal merge commit.
- **Merge commit:** [`76aa1e41e4499545b7a45ae91dd2a7d7f0598c46`](https://github.com/seanthengineer/project-apex/commit/76aa1e41e4499545b7a45ae91dd2a7d7f0598c46), from parent `a6b1f1a` and release candidate `19066f2`.
- **Release-candidate checks:** 1,102 local tests passed, 0 failed, 0 skipped and three documented expected failures; Ruff and protocol freeze verification passed; publication scan found zero violations. [Branch CI](https://github.com/seanthengineer/project-apex/actions/runs/47198046728) passed.
- **Post-merge CI:** [run 47224217157](https://github.com/seanthengineer/project-apex/actions/runs/47224217157) passed with 1,086 tests passed, 16 cache-dependent skips, three expected failures and clean Ruff.
- **Scope:** Owner-approved engineering completion, not an independently confirmed scientific closure. R0 remains retired and unresolved. Corner-level timing allocation and causal conclusions remain unavailable.
- **Next phase:** M10 website architecture and integration. No M10 implementation was part of this merge.
