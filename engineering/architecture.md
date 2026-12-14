# System architecture

[Project APEX](../README.md) · [Engineering index](README.md) · [Source map](../src/README.md)

APEX separates source acquisition, qualifying classification, numerical registration, corner measurements and evidence qualification. The numerical research pipeline does not depend on a browser interface.

```mermaid
flowchart TD
    A["Official classification and session rules"] --> B["Decisive battle and counted-lap selection"]
    C["FastF1 car, position and timing channels"] --> D["Input validation and sample quality"]
    B --> D
    D --> E["Shared circuit reference and registration"]
    E --> F["Corner phases and downstream speed"]
    E --> G["Timing and position integrity"]
    F --> H["Repeated-lap comparisons"]
    G --> I["Evidence qualification"]
    H --> I
    I --> J["Research tables, figures and reports"]
    J --> K["Research Lab presentation"]
```

## Components

| Package | Responsibility |
| :--- | :--- |
| [alignment](../src/apex/alignment/) | Circuit reference, smoothing, registration, timing and uncertainty |
| [qualifying](../src/apex/qualifying/) | Sporting rules, classifications, deciding laps and ties |
| [comparison](../src/apex/comparison/) | Integrated session comparison, structured results and reports |
| [corners](../src/apex/corners/) | Circuit regions, station support and telemetry descriptors |
| [repeatability](../src/apex/repeatability/) | Eligible-lap cohorts, variation and downstream comparisons |
| [validation](../src/apex/validation/) | Cross-circuit evaluation, holdouts and sensitivity |
| [integrity](../src/apex/integrity/) | Position-feed and timing-label diagnostics |
| [evidence](../src/apex/evidence/) | Provenance, claim qualification and measurement requirements |
| [corner_analysis](../src/apex/corner_analysis/) | Six-phase measurements, four-method agreement and hypothesis evaluation |

## Design principles

Source adapters isolate provider access from numerical algorithms. Official timing and model-based estimates remain distinct. Sample gaps and unsupported observations remain explicit rather than silently interpolated. Measurement qualification restricts the conclusions that dependent reports can present.

The [web application](../web/README.md) has its own frontend architecture and commands.

[Methodology](methodology.md) · [Data dictionary](data-dictionary.md) · [Evidence governance](evidence-governance.md) · [Tests](testing.md)
