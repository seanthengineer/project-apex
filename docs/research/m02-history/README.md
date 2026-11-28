# M02 supporting investigations

Before selecting an alignment procedure, I examined how the available telemetry expresses location and time, and whether a second data service offered independent measurements.

| Investigation | Question | Main observation |
|---|---|---|
| [Spatial geometry](m02a_spatial_geometry_report.md) | Can I treat each lap's position or driven distance as an exact shared station? | Different coordinate definitions and telemetry jitter can produce substantial comparison errors |
| [Source consistency](m02a1_openf1_audit.md) | Does OpenF1 provide independent observations for this study? | The compared telemetry samples did not provide independent corroboration |
| [Dataset selection](m02b0_dataset_selection.md) | How can I separate development evidence from protected evaluation? | Development and validation need explicit, nonoverlapping roles |

## Visual evidence

[![Early Suzuka spatial alignment diagnostics across alternative methods.](figures/m02a_alignment_diagnostics.png)](figures/m02a_alignment_diagnostics.png)

*Early spatial diagnostics show large differences between time-difference curves despite using the same qualifying laps. These figures are exploratory, not validated local-time measurements.*

[![Comparison of source timing and lap boundary evidence.](figures/m02a1_openf1_diagnostics.png)](figures/m02a1_openf1_diagnostics.png)

*I found no evidence that the compared OpenF1 car stream supplied independent physical observations beyond the FastF1 feed.*

The [M02 research overview](../../../research/m02/README.md) and [technical report](../m02b/report.md) explain how these observations constrain later analysis.
