# Research questions and testable hypotheses

**Status:** Research proposals, not verified results.

**Current direction:** **Decisive Qualifying Margins** ([D-009](decision-log.md#d-009-decisive-qualifying-margins-11-november-2026), 11 November 2026). The earlier formulation (D-007) is preserved [below](#earlier-formulation-d-007-retained-for-the-record).

## Primary research question (D-009)

How do observable differences in braking, corner speed, throttle application and acceleration relate to performance differences between Formula 1 qualifying laps at critical competitive boundaries?

### Comparison categories

| Category | Comparison | Laps used |
|---|---|---|
| **A. Pole position battle** | P1 vs P2 after Q3 | The Q3 laps that set those positions |
| **B. Q3 advancement battle** | Last driver advancing from Q2 vs first eliminated (normally P10 vs P11) | The relevant Q2 laps |
| **C. Q2 advancement battle** | Last driver advancing from Q1 vs first eliminated (normally P15 vs P16 with 20 entrants) | The relevant Q1 laps |

**Selection rules:**
- Adapt categories B and C to each season's format and elimination rules.
- Use the **official qualifying classification and session results**, not starting-grid positions after penalties.
- Handle sprint formats, deleted lap times, session interruptions and incomplete data explicitly. A battle that cannot be defined cleanly is excluded and the reason is recorded.

### Primary outcome

Elapsed-time differences between the two deciding laps through defined corner and connected-track sections, reported **only where the alignment and timing reconstruction resolves them** ([M02 validation protocol](m02-validation-protocol.md)).

The official lap and sector times are exact. Anything finer is a modelled estimate with uncertainty.

### Secondary analysis

Observable behaviour around those sections: brake status, entry, minimum and exit speeds, throttle application, gear and qualified acceleration proxies.

This describes *observed behaviour*, not intrinsic driver style, tyre grip, line choice or intent. Public FastF1 has no steering angle, brake pressure or reliable lateral racing-line information.

### Role of larger datasets

Historical qualifying data across sessions, drivers, teams and circuits is used to:
1. identify, rank and contextualise consequential battles;
2. validate alignment and estimate uncertainty: single battles are single lap pairs, so error rates must come from many laps;
3. provide statistical context, such as how often battles of a given margin occur and how variable a driver's laps are.

**The focus is narrower; the engineering ambition is unchanged** ([D-009 clarification](decision-log.md#d-009-clarification-focus-is-narrower-ambition-is-unchanged)).

### Delivery sequence approved 27 November 2026 (D-010)

This research question continues to govern the backend and any eventual application. **M07** will first test one repeatable, non-interactive path from season and Grand Prix qualifying session to the three official cutoff battles, their exact deciding laps, corner-based observable descriptors and reproducible figures. The system must work across a documented range of seasons and circuits, and explain unsupported formats or missing data. Extra pole comparisons (such as P2 vs P3) remain supplemental under an explicit selection rule; they do not replace the three main categories.

**M08** addresses timing integrity and independent validation as new research, without reopening M06. **M09** refines corner performance and any scientifically supportable local timing estimates. **M10**, the interactive front end, follows only after the backend is reliable. Keep the existing data-driven figures, explanatory captions, original research history and measurement limitations. This sequence changes delivery priorities, not the primary question or the meaning of previous findings. See [D-010](decision-log.md#d-010-backend-first-qualifying-roadmap-27-november-2026).


## Hypotheses for decisive qualifying battles (proposals)

- **Q1 (where margins accumulate).** In narrowly decided battles, the cumulative time difference may accumulate unevenly, concentrating in a few sections rather than spreading uniformly.
  - **Test:** compare section ΔT against its resolved uncertainty, and against a null of uniform accumulation.
  - **Rule:** do not interpret unresolved sections.
- **Q2 (offsetting differences).** A small official gap may hide larger, offsetting section differences.
  - **Test:** report resolved section differences of both signs with uncertainty.
  - **Caveat:** a small total does not imply similar driving.
- **Q3 (behaviour association).** Resolved section differences may be associated with observable differences in braking-status timing, minimum speed or throttle application.
  - **Test:** association across many battles, not single cases, with the confounders listed.
- **Q4 (boundary type).** Pole, Q3-advancement and Q2-advancement battles may differ in where and how margins arise. They involve different cars, Q segments and track evolution.
  - **Test:** stratified, descriptive comparison only.

**Scientific boundaries:**
- A small official gap does not prove that a particular corner determined the result.
- Cross-team differences are not attributed entirely to driver skill.
- Measurement uncertainty takes precedence over narrative.

## Earlier formulation (D-007, retained for the record)

*From 11 November 2026 until D-009. Preserved because M02a and M02b were designed against it.*

> **Primary research question:** How do observable differences in braking, corner speed and acceleration relate to lap-time performance through corners and subsequent track sections, and how robust are these relationships across laps, drivers, cars and circuits?
>
> **Secondary:** How do braking-status timing, entry/minimum/exit speeds, throttle application, gear choices and measurable speed-profile characteristics differ across comparable laps and corner types?

> These are descriptions of **observable behaviour**, not proof of intrinsic driver style, tire grip, line choice or driver intent. Public FastF1 lacks direct steering angle, pedal brake pressure and high-precision lateral racing-line information.

The hypotheses below are preserved verbatim. They remain valid methodological questions, and several carry into the D-009 work.

- **H1: Exit speed and downstream timing.** Laps with higher exit speed, under reasonably comparable operating conditions, may exhibit a lower elapsed time over the following section. **Test:** Compare distance-aligned exit speeds and downstream `DeltaT`; stratify or disclose known confounders. The association is **not a causal estimate**.
- **H2: Corner-only versus connected-section ranking.** The apparent ranking between laps may change when the analysis boundary extends beyond the corner exit. **Test:** Compare segment `DeltaT` rankings at the exit and at downstream checkpoints; quantify reversals across replicated corners and sessions.
- **H3: Processing sensitivity.** Estimated corner metrics may materially vary under plausible alignment, smoothing and boundary choices. **Test:** Repeat calculations across a documented parameter grid, report range/sign flips and uncertainty rather than hiding variability. *(M02b note: confirmed for slow-corner sections, which differ by 100–200 ms between alignment methods.)*
- **H4: Possible downstream persistence metric.** A reproducible metric may summarize the evolution of the time difference downstream. **Test:** Define units, baseline behavior and sensitivity in advance; compare against simpler time-delta statistics. Do not name an observed effect until the model is tested.
- **H5: Observable behaviour-performance relationships.** Entry, braking, minimum speed and exit characteristics may have differing associations with complete corner-plus-downstream elapsed time. Test on repeated, appropriate lap groupings. Avoid causal language.
- **H6: Repeatability.** Behaviour-performance associations may vary within drivers, between teammates, across cars and across circuit geometry. Quantify driver/session clustering, preselection bias and sensitivity before generalizing.

**Comparison and replication plan (still applicable as supporting evidence):**
- **Within-driver repeated laps:** investigate variation with driver and car identity held fixed; remain alert to fuel, tire age and track evolution.
- **Comparable teammates:** reduce, but do not eliminate, machinery differences.
- **Cross-team comparisons:** explore larger vehicle-driver contrasts without attributing them solely to the person driving.
- **Across tracks and sessions:** evaluate generalizability across corner types, cars and seasons.

Suzuka 2025 VER/NOR is an exploratory example, not a mandated baseline. Pick laps based on cleanliness, coverage and the question under test. Investigate whether time differences exceed local measurement uncertainty, not merely whether the official finishing gap is small.

## M02 research gate (unchanged by D-009)

FastF1 is the selected data source. Method E is an **experimental prototype**, not a validated corner-level estimator:
- On Suzuka development data, simpler Method D predicted withheld official timing lines more accurately ([M02b](research/m02b/README.md)).
- The approximately 40–54 ms single-lap and pairwise errors are case-specific development estimates, not universal precision limits.

For physical theory, see the [approved framework](../research/theoretical-framework/README.md). For implementation boundaries, see [methodology](methodology.md).
