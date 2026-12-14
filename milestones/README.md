# Research milestones

[Project APEX](../README.md) · [Research overview](../research/README.md) · [Engineering methods](../engineering/README.md)

| Chapter | Engineering question | Contribution |
| :--- | :--- | :--- |
| [M01 · Telemetry](../research/m01/README.md) | What does a qualifying lap reveal? | Speed, throttle, brake and gear observations |
| [M02 · Registration](../research/m02/README.md) | How can two laps be compared at the same location? | Shared reference, synthetic truth and alignment error |
| [M03 · Qualifying battles](../research/m03/README.md) | Which laps determined pole and progression? | Rules-aware official classification and lap identification |
| [M04 · Corner atlas](../research/m04/README.md) | What differs through a corner and the following straight? | Circuit-wide speed maps and local telemetry profiles |
| [M05 · Repeatability](../research/m05/README.md) | Which differences persist across laps? | Cohort comparisons, within-driver variation and downstream speed |
| [M06 · Registration accuracy](../research/m06/README.md) | How reliable is sector reconstruction across circuits? | 12-circuit error analysis and falsification tests |
| [M07 · Integrated analysis](../research/m07/README.md) | Can one backend identify and compare decisive laps across seasons? | Integrated engine and multi-session evaluation |
| [M08 · Timing integrity](../research/m08/README.md) | Can timing labels and position feeds mislead an analysis? | Fault diagnostics, counterfactuals and prospective evaluation; [claim-level evidence (M08A)](../research/m08a/README.md) |
| [M09 · Advanced corner analysis](../research/m09/README.md) | Which corner measurements persist across sessions? | Four-method, six-phase analysis and repeated-lap hypotheses |

```mermaid
flowchart LR
    A["Observe"] --> B["Align"]
    B --> C["Select"]
    C --> D["Compare"]
    D --> E["Test repeatability"]
    E --> F["Quantify error"]
    F --> G["Integrate"]
    G --> H["Test integrity"]
    H --> I["Qualify findings"]
```

[Scientific foundations](../research/theoretical-framework/README.md) · [Measurement limitations](../engineering/limitations.md) · [Historical protocols and review records](../docs/research/archive/README.md)
