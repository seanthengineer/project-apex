# Research milestones

I organize APEX as a sequence of engineering questions. Each chapter has a specific purpose, evidence, figures and a detailed research report. This index describes the contributions, not a development diary.

| Chapter | Engineering question | Contribution | Research |
|---|---|---|---|
| **M01** | What can I measure from a qualifying lap? | FastF1 acquisition, exploratory speed/throttle/brake/gear plots, provenance | [First telemetry comparison](../research/m01/README.md) |
| **M02** | How do I compare the same section of circuit between laps? | Track registration methods, synthetic tests, error and uncertainty analysis | [Spatial and timing alignment](../research/m02/README.md) |
| **M03** | Which laps actually determined pole or progression? | Rules-aware identification of the pole and knockout-boundary battles | [Qualifying battle discovery](../docs/research/m03/README.md) |
| **M04** | What differs at entry, minimum speed, exit and the following straight? | Shared-reference corner atlas and telemetry comparisons | [Two-driver corner atlas](../docs/research/m04/README.md) |
| **M05** | Which differences persist across repeated qualifying laps? | Repeatability, cleaning checks, downstream profiles and counterexamples | [Corner dynamics and repeatability](../docs/research/m05/README.md) |
| **M06** | How reliable are timing and registration estimates across circuits? | Cross-circuit scoring, sensitivity tests and unresolved timing limits | [Registration accuracy](../docs/research/m06/README.md) |
| **M07** | Can one backend combine official battles with full corner analysis across seasons? | Qualifying comparison API, official-source verification and structured reports | [Integrated backend research](../research/README.md) |

M07's documentation is maintained on its separate implementation branch until the research and integration review is complete. I do not treat planned or unverified analytical capabilities as established findings.

## How the chapters connect

```mermaid
flowchart LR
    A["M01: Observe"] --> B["M02: Align"]
    B --> C["M03: Select decisive laps"]
    C --> D["M04: Compare corners"]
    D --> E["M05: Test repeatability"]
    E --> F["M06: Measure uncertainty"]
    F --> G["M07: Integrate across sessions"]
```

The sequence expresses research dependencies, not a claim that every later model is validated. In particular, official lap and sector durations remain distinct from estimated corner-level time allocation.

## Read the evidence

Each chapter links to the complete research methods, tables, figures and reproducibility instructions. For cross-cutting concepts, I use the [theoretical framework](../research/theoretical-framework/README.md), [engineering methods](../engineering/README.md) and [testing guide](../tests/README.md).
