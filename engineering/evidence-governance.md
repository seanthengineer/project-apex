# Evidence governance and claim qualification

**Specification v1.0, 1 December 2026 (introduced with the M08A amendment).** This specification is versioned and prospective.
- **Scope.** It governs how I qualify and present claims from now on.
- **History.** It does not re-grade any historical result. Every milestone verdict (PASS, FAIL, INCONCLUSIVE, NOT EVALUABLE, NOT RESOLVED) keeps its original definition and wording, and the registry records each beside its new classification.
- **Changes.** A change to a rule creates a new version of this document. A claim is always authorised under a named version.

The implementation is `apex.evidence` (pure Python, with no FastF1 and no scipy):
- **Registry.** The machine-readable registry is [`docs/research/m08a/evidence/registry.json`](../docs/research/m08a/evidence/registry.json).
- **Tests.** The tests are in `tests/evidence/`. One of them recomputes every registered claim's eligibility and compares it with the reviewed value stored in the registry.

## 1. Why claim-level qualification

Until M08 I judged each milestone as a whole: accepted or not. That conflated questions that have different answers.
- **A software check is not a measurement check.** A verified implementation of a failed hypothesis is still a failed hypothesis.
- **Direct measurements need not inherit a failed inference.** An unresolved timing-label pathway does not make a correctly cleaned speed trace unreliable, because the speed trace does not depend on that pathway.
- **Pass-or-fail closure hides scope.** Binary closure either over-restricts sound measurements or over-authorises claims that depend on an open problem.

The governing rule is therefore that **restriction follows dependency**. An open problem restricts exactly the claims that depend on it, through a traceable path.

## 2. Four qualification dimensions

Every claim carries four independent records:

| Dimension | Question | Statuses |
|---|---|---|
| **A. Software verification** | Does the code compute what it says, reproducibly? | verified bitwise · verified numerical (within a justified tolerance) · verified payload (scientific outputs identical, execution metadata differs) · tested · partial · failed · not verified |
| **B. Measurement qualification** | Is each measurement fit for the stated analytical use? | qualified · qualified with flags · not assessed · disqualified · not applicable |
| **C. Research inference** | What did the pre-registered test conclude? | PASS · FAIL · INCONCLUSIVE · NOT EVALUABLE · NOT RESOLVED · REDUCED · RESOLVED (historical names, unchanged) · DESCRIPTIVE (observation, no hypothesis) · WITHDRAWN (retracted by a recorded correction) · UNTESTED (hypothesis only) |
| **D. Application eligibility** | What may a downstream interface present, and how? | supported · conditional · exploratory · prohibited |

Two further records sit beside these:
- **Validation level:** none, synthetic, development, prospective development or independent. Independent validation means the protected panel under a frozen release, and no APEX claim has it.
- **Original verdict:** kept verbatim.

**Software verification distinguishes four levels.**
- **Bitwise identity:** identical IEEE-754 doubles.
- **Numerical equivalence:** a difference within a tolerance justified by an error bound, never by the observed differences. See `apex.evidence.numeric.forward_error_bound_ms`.
- **Deterministic scientific payload:** every scientific output identical.
- **Environment-dependent execution metadata:** timestamps, runtimes and commit identity. These may legitimately differ, and they are verified for correctness rather than identity.

## 3. Evidence contract

Each registry record (`apex.evidence.model.Claim`) contains:

| Field | Content |
|---|---|
| `id`, `chapter`, `statement` | stable identifier, source milestone, and the claim in one sentence with its scope |
| `claim_class` | direct observation · derived descriptor · conditional comparison · estimated temporal advantage · predictive performance · causal interpretation |
| `depends_on` | nodes of the provenance graph (§5) the claim is computed from |
| `sources` | repository paths of the tables, reports or figures that hold the evidence (checked to exist) |
| `analysis_version` | the commit or milestone version that produced it |
| `units`, `basis` | units, and the time basis (session clock, car-feed time) and space basis (reference metres, position coordinates) |
| `quality_flags`, `checks` | the measurement checks and their outcomes (§4), and any recorded limitation |
| `uncertainty` | estimate, interval, unit and method |
| `software`, `measurement`, `verdict`, `validation` | the four dimensions |
| `original_verdict`, `gate`, `scope` | historical wording, gate name, permitted scope |
| `hindsight` | whether the claim uses information only available after the session |

**Registry checks at load.** The loader rejects:
- unknown statuses;
- duplicate identifiers;
- dangling dependencies;
- a cyclic provenance graph;
- a missing source file;
- a recorded measurement status that disagrees with the status derived from its checks.

## 4. Measurement qualification

A measurement is **never qualified merely because it is directly observed**. Each analytical use names the checks its feed and alignment must pass (`apex.evidence.measurement.USE_REQUIREMENTS`).

| Use | Required checks |
|---|---|
| official timing | official record (cross-checked with the FIA document where one exists) |
| lap speed trace | car-feed continuity (frozen frames removed, never bridged) |
| speed, gear or minimum speed at a station | car-feed continuity, position-reference integrity, registration agreement |
| event location (brake onset, throttle reapplication) | the above, plus the **target lap's own** position integrity |
| sector duration | official record, clock alignment |
| zone time allocation | all spatial checks, plus timing resolving power |
| held-out timing error | official record, position-reference integrity |
| label-error counterfactual response | an exact identity control |

A missing check means **not assessed**. A measured status (qualified, qualified with flags, disqualified) is always derived from a named use and its checks, never asserted, and each check name may appear only once in a record. A failed check means **disqualified**. A passed check with a recorded limitation means **qualified with flags**.

## 5. Dependency model

The provenance graph has 25 nodes:
- **Provider feeds:** car, position, timing messages, classification, race control.
- **Transformations:** cleaning, FastF1 lap boundaries, sector labels, line-only boundaries, eligibility, battle definition, circuit reference, position screen, target-lap diagnostics, registration, station reads, event locations, zone time, fold cache.
- **Methods:** K0 and D.
- **Evaluations:** held-out scoring, the uncertainty band, label counterfactuals.
- **Process:** software reproduction records.

Each node lists the nodes it is computed from.

A **concern** is an open or mitigated integrity problem. It names:
- the nodes it affects;
- optionally, the claim classes and sessions it applies to;
- the ceiling it imposes;
- optionally, a **mitigation check**. A claim that records that check as passed is relieved, fully or to a stated ceiling.

A concern reaches a claim only through a path in the claim's dependency closure, and the path is reported. The current concerns are listed in the [M08A report](../docs/research/m08a/report.md#5-claim-qualification).

## 6. Eligibility rules

A claim's eligibility is the most restrictive ceiling set by these rules:

| Rule | Ceiling |
|---|---|
| **R1 class** | causal interpretation: prohibited (APEX has no causal design; a causal statement may appear only as a labelled, untested hypothesis). Conditional comparison and estimated temporal advantage: at most conditional. Predictive performance without independent validation: at most conditional |
| **R2 software** | failed: prohibited · not verified: exploratory · partial: conditional |
| **R3 measurement** | disqualified: prohibited · not assessed: exploratory · qualified with flags: conditional |
| **R4 inference** | FAIL, WITHDRAWN, NOT RESOLVED: prohibited (the claim asserts what the test did not establish). INCONCLUSIVE: prohibited for comparisons, temporal advantages and predictive claims, so no winner may be declared; exploratory otherwise. NOT EVALUABLE, UNTESTED: exploratory. REDUCED: conditional |
| **R5 validation** | predictive claims: independent, no ceiling · development, prospective development or synthetic: conditional · none: exploratory |
| **R6 concerns** | every concern that is not closed and reaches the claim imposes its ceiling, or its mitigated ceiling when the claim passed the mitigation check. A claim without a session roster is treated as reaching every session-scoped concern |

**What the levels mean:**
- **Supported:** may be presented as a finding at the precision its uncertainty allows.
- **Conditional:** may be presented only with its conditions attached.
- **Exploratory:** belongs in research documents only, labelled exploratory.
- **Prohibited:** must not be presented as a finding anywhere, although the failed or untested claim stays visible in the record with its verdict.

### Worked consequences

These are executed in `tests/evidence/test_evidence.py` and seen in the [registry figure](../docs/research/m08a/figures/m08a_04_claim_matrix.png):
- **Speed is not reached by the label pathway.** The unresolved provider-label pathway (C-R0) restricts held-out timing accuracy, method comparisons and temporal advantages. It does not reach the cleaned speed trace, the T16 gear observation or the official classification. Those are direct observations, outside the classes C-R0 restricts, and the classification has no path to the sector labels at all.
- **A corrupted reference restricts only its own session.** The Hockenheim 2019 reference fault prohibits spatial claims from the unscreened Hockenheim reference only. With the opt-in screen, battle A's deciding laps, which carry no label-free target-lap flag, become conditional. Battle B's brake-onset locations stay prohibited, because a deciding lap fails the target-lap integrity check.
- **An inconclusive superiority test declares no winner.** M08 T1 (K0 against D) prohibits a winner claim, but each method's measured per-circuit error remains conditional.
- **A verified implementation of a failed hypothesis stays failed.** The claim is prohibited, and its bitwise software verification is still recorded.

## 7. Application eligibility by claim class

| Class | Highest eligibility under v1.0 | Presentation |
|---|---|---|
| Direct telemetry observation | supported, once its use-specific checks pass | value with channel units and its uncertainty; never as a cause |
| Derived spatial or performance descriptor | supported, where checks pass and no concern reaches it | value at the precision of its uncertainty; station basis stated |
| Conditional comparative finding | conditional | "under these conditions, A differed from B by …"; never as a general ranking |
| Estimated temporal advantage | conditional, and only when resolving power passes, which no current corner-level claim does | interval only, never a point value |
| Predictive performance | conditional without independent validation | development or prospective-development status stated |
| Causal interpretation | prohibited | labelled, untested hypothesis in research text only |

## 8. Evidence-to-communication contract (downstream read-only consumers)

Any downstream interface, including the planned Race Radio, is a **read-only consumer** of qualified findings. It never computes a scientific quantity and never composes a conclusion that is not a registered claim. `apex.evidence.communication.callout_decision` returns a structured decision for one claim, and `callout_record` is the only form a consumer receives. Within the rules it checks, anything not explicitly permitted is suppressed with a reason; the limits below say what it does not check.

**Limits of the current implementation.** It judges one claim at a time, from that claim's recorded checks. C8 trusts the claim's position-integrity check to state its lap coverage; it does not re-derive per-lap integrity. C7 needs the consumer to supply a finite playback time. Nothing in it renders or voices a message.

| Rule | Requirement |
|---|---|
| C1 | only supported and conditional claims may be voiced; exploratory and prohibited claims are suppressed |
| C2 | causal interpretations are never voiced. Predictive-performance claims are voiced only when supported (independent validation), which none currently is |
| C3 | a conditional claim is voiced only together with its concrete limitations: its conditional ceilings, its scope and every limitation flag recorded in its checks |
| C4 | an estimated temporal advantage is voiced only as its interval |
| C5 | provenance is mandatory: claim id, analysis version, sources, sessions and a recognised time basis (session clock, car-feed time or official classification). Without them the callout is suppressed |
| C6 | numbers travel only through the numeric path. A finite estimate inside a finite, ordered interval is required, and the value is rounded to the decimal place of the first significant figure of the half-width, or two figures when that digit is 1. A callout without a number must use the claim's registered qualitative form, which may contain no digit; there is no free-text path |
| C7 | hindsight: a claim with an availability time is suppressed before that time during playback. A hindsight claim without one is voiced only labelled "post-session analysis" |
| C8 | a position-dependent measurement (speed, gear or minimum speed at a station, an event location, a zone time) is voiced only when the lap's own position-integrity check passed |

**Playback alignment (required of the consumer).** A callout is to be anchored to the claim's own time basis; the record carries the time basis, sessions and availability time, but the API cannot bind playback to a session clock: the session clock for timing events, car-feed time for telemetry. Its station basis is reference metres, with the registration uncertainty.

**Historical-knowledge limits.** A callout states what the measurements show. It never states driver intent, car set-up or causes, and never extrapolates beyond the sessions in the claim.

**Not in scope.** This contract does not authorise speech synthesis, conversational generation, audio playback or any interface implementation.

## 9. Change control

- **Adding a claim.** Write the record, run `python scripts/m08a_claims.py`, review the derived eligibility, and store it as `expected_eligibility`. The test then guards it.
- **Closing a concern.** Closing one requires the evidence its title names, recorded with its source. A mitigated concern must name the check that relieves it.
- **Changing a rule.** A rule change creates specification v1.1 or later, and both versions remain readable.
