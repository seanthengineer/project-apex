# Python source

[Project APEX](../README.md) · [Architecture](../engineering/architecture.md) · [Tests](../tests/README.md)

The reusable research code lives in `src/apex/`. Provider-specific adapters isolate session access; numerical modules handle typed records, geometry, classification, measurement and reporting.

| Package | Responsibility |
| :--- | :--- |
| [alignment](apex/alignment/) | Spatial reference, registration, smoothing and uncertainty |
| [qualifying](apex/qualifying/) | Official ranks, session rules and deciding laps |
| [comparison](apex/comparison/) | Integrated qualifying comparisons and structured reports |
| [corners](apex/corners/) | Circuit regions, station support and telemetry descriptors |
| [repeatability](apex/repeatability/) | Eligible-lap cohorts and downstream analysis |
| [validation](apex/validation/) | Cross-circuit evaluation, error scoring and holdouts |
| [integrity](apex/integrity/) | Position and timing diagnostics |
| [evidence](apex/evidence/) | Provenance and evidence-qualified findings |
| [corner_analysis](apex/corner_analysis/) | Advanced corner-phase measurements and repeated-lap hypotheses |
| [time_delta.py](apex/time_delta.py) | Numerical integration baselines and sign conventions |
| [data_quality.py](apex/data_quality.py) | Input and telemetry quality checks |

[Methodology](../engineering/methodology.md) · [Measurement uncertainty](../engineering/measurement-uncertainty.md) · [Reproducibility](../engineering/reproducibility.md)
