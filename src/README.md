# Python source

I keep the reusable numerical and analytical code under `src/apex/`. Session access belongs in dedicated FastF1 adapters; the rest of the implementation handles typed records, geometry, classification rules, numerical analysis and reports.

| Package | Responsibility |
|---|---|
| `alignment/` | Spatial registration and timing methods |
| `qualifying/` | Sporting formats, classifications and deciding laps |
| `corners/` | Circuit model and corner/straight descriptors |
| `repeatability/` | Multi-lap comparisons and downstream analysis |
| `validation/` | Cross-circuit error and uncertainty checks |

I avoid mixing official observed durations with model-estimated local times. The [architecture guide](../engineering/architecture.md) describes how the components connect; the [tests](../tests/README.md) explain the expected behavior.
