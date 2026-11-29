# M07 acceptance protocol (frozen 28 November 2026, before the final sweep)

**Frozen:** 28 November 2026, after the remediation code was written and before the final 13-session sweep was run. Nothing below was changed after the sweep results were seen. Any later change would be recorded in a dated amendment at the end of this file, with the original text kept.

**Why this exists:** the owner set a proposed engineering target of at least 90 % complete comparisons among genuinely eligible, FIA-verified battles with adequate telemetry, with zero unexplained failures, and asked that the eligibility rules be fixed before results are reviewed. Without fixed rules, the denominator could be shaped to meet the target.

## 1. Population

- **Sessions attempted:** the 13 cached M07 development sessions in [`dataset-ledger.md`](dataset-ledger.md). None is a reserved or sealed M06 session. No session is dropped or substituted.
- **Battles attempted:** the three primary battles (A, B, C) of each session: 39 battles.

## 2. Eligibility, decided per battle from inputs, not from the comparison

A battle is **eligible** when all four conditions hold. Each one is decided from the classification, the lap evidence and the telemetry of the two deciding laps, before any corner comparison is made.

| # | Condition | Decided by | Reason codes that make a battle ineligible |
|---|---|---|---|
| E1 | **FIA-verified classification.** The session's FIA Final Qualifying Classification is registered, fingerprinted and parsed, and no boundary or tie check disagrees | `apex.comparison.fia` | `fia_unverified`, `fia_boundary_disagrees` |
| E2 | **Valid deciding laps.** Both laps are identified by the deciding-lap evidence rules, and none of them rejects | `engine.lap_evidence_reasons` | any rejection among `lap_not_identified`, `deciding_lap_deleted`, `lap_validity_unresolved`, `lap_segment_conflict`, `lap_spans_suspension` |
| E3 | **Adequate telemetry.** Both laps have car and position data; after the permanent frozen-frame cleaning, every registration covers the whole lap, and no gap between samples exceeds the project gap-fail limit (1.5 s, `SectionThresholds`) | `prepare_laps`, `coverage_table`, the gap rule | `missing_telemetry`, `partial_coverage`, `registration_incomplete`, `telemetry_gaps` |
| E4 | **Required metadata.** Corner and marshal-sector markers and race-control messages are available for the circuit, so the local flag check can run | provider metadata | `markers_unavailable`, `race_control_missing` |

FIA agreement (E1) is agreement between two records of the same official timing. It is not an independent physical validation of the timing.

## 3. Outcome among eligible battles

- **Clean (`complete`):** no limiting reason.
- **Not condition-equivalent (`limited` for an environmental reason):** the comparison runs, but the two laps were not driven in equivalent conditions. The reasons are `segment_interrupted` (a red flag in the battle segment), `wet_tyres` (intermediate or wet tyres) and `yellow_flag_exposure` (a lap passed a local yellow). These are real properties of the session. They stay in the eligible denominator.
- **Other `limited` or `rejected`:** any other reason. Each must be explained.

## 4. Reported figures, all of them

1. Sessions attempted, and sessions whose discovery ran.
2. Battles attempted (39).
3. Battles analysed (status `complete` or `limited`).
4. Battles whose classification is FIA-verified (E1).
5. Eligible battles (E1 to E4) and the reasons for every ineligible battle.
6. **Primary figure:** complete battles among eligible battles. Environmental non-equivalence counts against it.
7. **Secondary figure, labelled as such:** complete battles among eligible battles whose laps are condition-equivalent. It is reported only next to the primary figure, never instead of it.
8. Limited battles with their actual restrictions, and rejected battles with their causes.
9. Unexplained failures: any `analysis_error`, `discovery_error`, `output_error` or `internal_inconsistency`. The target is zero.

## 5. Decision rule

- If the primary figure is at least 90 % and there are no unexplained failures, the engineering target is met on this development panel.
- Otherwise M07 stays **open**, and the report says which constraint prevents the target and whether it is a software defect, a data limitation or a real environmental condition.
- Meeting the target is never a scientific validation of corner-level timing. All zone time differences stay unresolved in the default mode.

---

## Amendment A1 (28 November 2026, owner clarification; written before the prospective sweep)

**The original result stands as a historical record.** Under the rules above, the final sweep of the 13 original sessions (commit `7123294`) gave **16 complete of 22 eligible battles, 72.7 %**, below the 90 % target, and M07 stayed open. That record is not changed. Its tables are kept as `results/acceptance_figures_original.json` and `results/evidence_matrix_original.csv`.

**What the owner clarified.** A red flag, a yellow flag or wet weather is contextual evidence. It does not by itself downgrade an otherwise valid qualifying comparison. The rules above counted these conditions against a battle (`segment_interrupted`, `yellow_flag_exposure`, `wet_tyres`, all `limited`); that was too broad.

**Five layers, kept separate from now on:**

| Layer | Question | Downgrades a battle automatically? |
|---|---|---|
| 1. Analysis execution | Did the backend run without an unexplained failure? | Yes: `analysis_error`, `discovery_error`, `output_error`, `internal_inconsistency` |
| 2. Official result validity | Are the classification (FIA-verified) and both deciding laps valid? | Yes: E1 and E2 codes; a deciding lap overlapping a red-flag suspension is still rejected |
| 3. Telemetry reliability | Does the telemetry support the measurements? | Yes: E3 codes (gaps above 1.5 s, partial coverage, missing telemetry) |
| 4. Corner interpretability | Is a particular zone a like-for-like comparison? | No: the affected zones are marked (`flag_context` in the corner tables; uncovered sections in the coverage table) |
| 5. Context | What happened around the laps? | No: notes with the evidence: `red_flag_context` (the session timeline against both laps), `red_flag_interrupted_attempt` (a lap in progress when the flag came; no claim that it would have improved), `yellow_flag_regions` (the zones a flagged marshal sector overlaps), `wet_conditions` and `tyre_compounds_differ` (compounds and rainfall during each lap) |

**What does not change.**
- Eligibility E1 to E4.
- The primary figure: complete among eligible battles.
- The 90 % target.
- Zero unexplained failures.
- Every threshold.
- The rule that no warning is suppressed: every condition is still reported, with more detail than before.

**Prospective verification.** Seven development sessions first opened after this amendment (dataset ledger, "Prospective sessions") are added to the 13. The report gives three figures:
- the 13 original sessions re-run under A1 (retrospective: their conditions were already known);
- the 7 prospective sessions alone;
- all 20 together.

The decision rule applies to all 20 together. The prospective figure is reported beside it, never instead of it, and must itself have zero unexplained failures.
