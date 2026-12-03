# Research milestones

I organize APEX as a sequence of engineering questions. Each chapter has a specific purpose, evidence, figures and a detailed research report. This index describes the contributions, not a development diary.

| Chapter | Engineering question | Contribution | Research |
|---|---|---|---|
| **M01** | What can I measure from a qualifying lap? | FastF1 acquisition, exploratory speed/throttle/brake/gear plots, provenance | [First telemetry comparison](../research/m01/README.md) |
| **M02** | How do I compare the same section of circuit between laps? | Track registration methods, synthetic tests, error and uncertainty analysis | [Spatial and timing alignment](../research/m02/README.md) |
| **M03** | Which laps actually determined pole or progression? | Rules-aware identification of the pole and knockout-boundary battles | [Qualifying battle discovery](../research/m03/README.md) |
| **M04** | What differs at entry, minimum speed, exit and the following straight? | Shared-reference corner atlas and telemetry comparisons | [Two-driver corner atlas](../research/m04/README.md) |
| **M05** | Which differences persist across repeated qualifying laps? | Repeatability, cleaning checks, downstream profiles and counterexamples | [Corner dynamics and repeatability](../research/m05/README.md) |
| **M06** | How reliable are timing and registration estimates across circuits? | Cross-circuit scoring, sensitivity tests and unresolved timing limits | [Registration accuracy](../research/m06/README.md) |
| **M07** | Can one backend combine official battles with full corner analysis across seasons? | Verified multi-season comparison backend, FIA checks, figures and explicit 87.8% acceptance result against a 90% target | [Integrated backend research](../research/m07/README.md) |
| **M08** | Can the circuit reference and the official timing labels be trusted? | Position-feed fault screens, timing-label counterfactuals through FastF1's own parser, and a frozen evaluation on six unopened circuits; provider-label question still unresolved | [Timing integrity](../research/m08/README.md) |
| **M08A** | Which findings can be presented, and how precisely? | Claim-level evidence governance, target-lap integrity metadata, G2/G4 supplementary verification, fold-cache isolation, further R0 pathway tests; all M08 verdicts unchanged | [Claim-level evidence](../research/m08a/README.md) |
| **M09** | What do braking, corner speed, throttle and gear say about decisive battles across sessions? | Six-phase corner backend, evidence gate, repeated-lap cohorts, three pre-registered hypotheses on six sessions, publication policy v2.0 and measurement uncertainty specification | [Advanced corner analysis](../research/m09/README.md) |

**M07 closure:** I completed and verified the software and engineering milestone. Across 20 development qualifying sessions, the final assessment marked **36 of 41 eligible battles complete (87.8%)**, below the **90% research acceptance target**. I retain the original **16/22 (72.7%)** frozen result, the same-session retrospective **21/22 (95.5%)** comparison, and the seven-session prospective **15/19 (78.9%)** result. These are different assessment contexts, not proof of a controlled gain in telemetry accuracy. The [M07 chapter](../research/m07/README.md) records limitations and the unmet benchmark.

**M08 status:**
- **Software.** Verified.
- **Research acceptance.** Not met as a whole. The position-integrity gates passed where they could be judged, and the no-harm gate was uninformative. The prospective K0 against D comparison was inconclusive. The provider-label question R0 remains unresolved under its frozen rule.
- **Scope.** No corner-level time is resolved, and M06's protected sessions were not opened. The [M08 chapter](../research/m08/README.md) separates software verification, research acceptance and validation.

**M09 status:**
- **Software.** Verified: tests, Ruff, freeze records and figure reproducibility.
- **Research.** Development panel, not independently validated. H1 and H2 PASS as associations; H3 not evaluable.
- **Release.** M09 is merged into `main` as an owner-approved engineering release under [publication policy v2.0](../engineering/publication-policy.md) ([PR #9](https://github.com/seanthengineer/project-apex/pull/9)). Earlier independent closure reviews did not confirm closure, and the bounded release review returned BLOCKED before the two identified blockers were corrected. The fixes passed tests and CI, but were not independently re-reviewed. The [report section 9.4](../docs/research/m09/report.md) preserves the record.
- **R0.** Retired, unresolved ([record](../docs/research/archive/r0-retired.md)).

## How the chapters connect

```mermaid
flowchart LR
    A["M01: Observe"] --> B["M02: Align"]
    B --> C["M03: Select decisive laps"]
    C --> D["M04: Compare corners"]
    D --> E["M05: Test repeatability"]
    E --> F["M06: Measure uncertainty"]
    F --> G["M07: Integrate across sessions"]
    G --> H["M08: Test measurement integrity"]
    H --> I["M08A: Qualify each claim"]
    I --> J["M09: Analyse corners across sessions"]
```

The sequence expresses research dependencies, not a claim that every later model is validated. In particular, official lap and sector durations remain distinct from estimated corner-level time allocation.

## Read the evidence

Each chapter links to the complete research methods, tables, figures and reproducibility instructions. For cross-cutting concepts, I use the [theoretical framework](../research/theoretical-framework/README.md), [engineering methods](../engineering/README.md) and [testing guide](../tests/README.md).
