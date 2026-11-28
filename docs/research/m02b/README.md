# M02b figure gallery: Spatial and timing alignment

I tested whether a proposed alignment method can place lap telemetry on a common station and reconstruct elapsed time with defensible error. I compared synthetic known-answer cases with **2025 Japanese Grand Prix qualifying** telemetry. The synthetic winner did not outperform the simpler Method D at the real timing-line checks.

## Summary of evidence

| Test | Result | What it means |
|---|---|---|
| Synthetic known-answer paths | E-path performs best in the constructed case | The implementation can work under the specified model |
| Real held-out timing lines | Method D SD **33.5 ms**, E-path **39.7 ms** | E-path has no established advantage on the real development sample |
| Real-data diagnostics | Bias and slow-corner artifacts remain | Local time estimates cannot be treated as resolved |

## Figures

### Synthetic known-answer study

[![Synthetic registration errors, sampling gaps and method comparisons.](figures/m02b_synthetic_study.png)](figures/m02b_synthetic_study.png)

*The known reference exposes step artifacts and how estimation error changes with missing or irregular samples.*

### Suzuka development diagnostics

[![Telemetry alignment diagnostics around Suzuka and official timing-line checks.](figures/m02b_suzuka_development.png)](figures/m02b_suzuka_development.png)

*Real telemetry provides a more demanding test than synthetic data. Differences between methods remain visible.*

### Method accuracy and uncertainty

[![Held-out timing errors, sensitivity and uncertainty tests.](figures/m02b_suzuka_evidence.png)](figures/m02b_suzuka_evidence.png)

*Method D predicts the withheld timing lines more accurately in this study. A successful sector-boundary check does not establish exact corner timing.*

## Read the methods

I explain the experiment in [M02: Spatial and timing alignment](../../../research/m02/README.md). See the [full technical report](report.md), [earlier diagnostics](../m02-history/README.md) and [alignment tests](../../../tests/alignment/README.md).
