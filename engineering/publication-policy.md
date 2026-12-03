# Publication policy

**Version 2.0, 3 December 2026 (M09 finalization).** Decided by the project owner. Version 1 is the set of presentation rules listed in section 6, which this version supersedes for publication and release. The [archive](../docs/research/archive/README.md) keeps every earlier version readable.

*Correction, 3 December 2026 (release review B1):* a deciding-lap comparison with no paired value under any registration method is Unavailable, not Exploratory (section 3). The section 3 mapping originally counted such comparisons as Exploratory.

This policy governs how APEX research text, figures and tables present results. It does not change any measurement, eligibility rule, frozen protocol or registered claim: the evidence gate and the M08A [evidence governance](evidence-governance.md) still produce the records, and this policy decides how those records are shown.

## 1. Priorities

1. Correct calculations and source traceability.
2. Useful, evidence-grounded driver comparisons.
3. Measurement-specific uncertainty ([specification](measurement-uncertainty.md)).
4. Transparent methodological limitations.
5. Reproducibility and software reliability.
6. Clear, accessible presentation.

## 2. What may be published

**Descriptive telemetry findings.** These may be stated where the measurement and its comparison support them, at their evidence level (section 3). Examples:
- Driver A recorded a higher minimum corner speed.
- Driver B braked later at the recorded reference location.
- Driver A reached full throttle earlier.
- Driver B carried more recorded speed onto the following straight.
- A difference repeated across the eligible laps of the analysed session.

**Performance interpretations.** An engineering explanation of an observed pattern may be given if it is visibly an interpretation, written as "a plausible contributor", "consistent with" or similar, and kept apart from the measured result. An example: "Driver A carried more speed through the exit, a plausible contributor to the higher speed on the following straight." An interpretation is never presented as a measured result or an established causal effect.

**Not published without a reliable method that supports it** (none does at present):
- a precise corner, zone or section time gain or loss;
- attributing a pole position or a qualifying result to a particular corner;
- attributing a difference to the driver rather than the car, set-up, tyres or conditions.

An invalid or failed calculation is never relabelled as Exploratory: it is Unavailable.

## 3. Evidence levels

| Level | Meaning |
|---|---|
| **Measured** | A valid, traceable descriptive observation. |
| **Exploratory** | A meaningful comparison whose sensitivity is unresolved or whose evidence is limited. Shown with that qualification. |
| **Supported** | A comparison that meets its defined statistical or repeatability requirement. |
| **Unavailable** | A result that cannot be interpreted reliably. No value is shown. |

**How M09 records map to the levels.** The mapping reads the frozen records and changes none of them.

| Record | Level | What is shown |
|---|---|---|
| A lap's measurement is disqualified (it failed a required check) | Unavailable | no value |
| Deciding-lap comparison with no paired A−B value under any registration method | Unavailable | no value |
| Deciding-lap comparison, robust under all four registration methods, eligibility at least conditional | Measured | A−B (method D) and its envelope |
| Deciding-lap comparison within resolution under every method | Measured (no resolved difference) | no direction; a range only when it includes zero |
| Deciding-lap comparison with at least one paired value that is alignment-sensitive, lacks a value under some method, reverses between methods, or is exploratory at the gate | Exploratory | the envelope, labelled with its sensitivity |
| Cohort contrast separating under all four methods (M05 rule), eligibility at least conditional | Supported (within one session) | median A−B, higher driver |
| Downstream station contrast separating under all four methods (no gate determination) | Exploratory (within one session) | higher driver, labelled |
| Hypothesis PASS under its pre-registered rule | Supported (association on the development panel) | estimate and interval |
| Hypothesis NOT EVALUABLE | Unavailable | the reason |
| Corner or zone time allocation | Unavailable | not shown |

A within-session repeat is a descriptive repeat. Laps share runs, tyre sets and session time, so Supported here does not mean independently validated.

**Labels.** Use the levels where they help a reader decide how much weight to give a result. Figure captions and short notes carry the context; full methodology sits in the report. Avoid a label on every number.

## 4. Figures and captions

Every published figure states:
- the data source, session and units;
- real telemetry or synthetic data;
- development or independent evidence;
- what any range represents (sampling bracket, registration-method sensitivity or a statistical interval);
- the evidence level of any direction it shows.

## 5. Automated safeguards and the release principle

The automated checks protect numerical provenance and consistency, the publication inventory, figure-to-source correspondence, recorded claim eligibility, reproducibility and regressions. The wording scanner (`scripts/m09_wording.py` for M09) detects known prohibited claim patterns. It does not need to understand all natural language:
- demonstrated bypasses stay as planted failing tests;
- straightforward scanner bugs are fixed;
- constructions it cannot parse are recorded as known limitations (strict expected-failure tests).

A documented manual inspection of the actual publication complements the scan.

**Release principle.** A hypothetical scanner bypass is not a release blocker if the publication contains no such unsupported claim and the limitation is documented. An actual unsupported statement in the publication must be corrected.

## 6. Relation to earlier rules

**Version 1** (superseded for presentation and release):
- the M09 protocol's completion criteria F.2, F.3 and F.12, as applied to figures and wording in M09.6 and M09.7;
- the M09 figure rule that a direction is stated only for rows whose eligibility is at least conditional.

**Unchanged:**
- [evidence governance v1.0](evidence-governance.md): the eligibility rules R1 to R6, the claim registry, and the read-only callout contract C1 to C8 for automated consumers;
- frozen protocols, freeze records and their hashes. The M09 protocol text is not edited: this policy records which of its criteria now govern release.

**M09 completion criteria under version 2.0.** Historical outcomes are preserved: report section 9.2 keeps every earlier assessment, and no failed audit is re-graded.

| Criterion | Under v2.0 | Why |
|---|---|---|
| F.1 provenance on every row | applies | traceability is priority 1 |
| F.2 every statement within its eligibility | applies, restated: every statement matches its evidence level (section 3) | the gate records remain the source; Exploratory results may now be shown with their qualification |
| F.3 no time finding or causal wording | superseded by sections 2 and 5 | precise corner-time and corner-decides-the-result claims stay prohibited; labelled plausible interpretations are allowed; the scanner is a safeguard, the manual inspection decides |
| F.4 nothing read across removed samples | applies | measurement integrity |
| F.5 default M07 path unchanged | applies | regression protection |
| F.6 regression references reproduced | applies | reproducibility |
| F.7 tests, Ruff, CI | applies | software reliability |
| F.8 panel composition | applies, with its configuration qualification | disclosed in the ledger |
| F.9 counts per session and use | applies | traceability |
| F.10 hypothesis verdicts | applies | pre-registered |
| F.11 every claim within its eligibility | applies | registry integrity |
| F.12 independent review closes M09 | superseded by one bounded release review against this checklist | the earlier reviews' outcomes stay recorded |

## 7. Release acceptance checklist

**Blocking.** Release stops if any of these remains:
1. an incorrect or untraceable numerical measurement;
2. a material reproducibility or regression failure (M04, M05, M07, M08, M08A included);
3. an unreliable comparison presented as a valid finding;
4. an actual unsupported precise corner-time or causal conclusion in the publication;
5. broken freeze integrity;
6. a materially incorrect figure or evidence level;
7. failed mandatory CI or repository protections.

**Not blocking, documented:**
- hypothetical scanner bypasses not present in published content;
- minor wording or presentation imperfections that do not materially mislead;
- the retired R0 investigation ([record](../docs/research/archive/r0-retired.md));
- previously disclosed methodological limitations;
- improvements outside the milestone's research scope.

**Required evidence for a release:**
- the full test suite and Ruff;
- freeze verification;
- figure reproducibility;
- the publication inventory and scan;
- a manual scientific accuracy inspection;
- CI on the final commit;
- one bounded independent review that separates blockers from advisory findings.
