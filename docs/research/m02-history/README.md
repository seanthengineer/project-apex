# M02 history: investigations that led to M02b

These are archived research records, preserved at the M02b closeout. They are delivered reports, kept so the reasoning behind M02b remains inspectable. Later evidence superseded some of their conclusions; see each file's header and the [M02b report](../m02b/report.md).

| Record | Question | Key findings |
|---|---|---|
| [M02a: telemetry and spatial geometry](m02a_spatial_geometry_report.md) | Which coordinate can align laps? | X/Y appears snapped to a common path (0.08 m median lateral spread across 20 drivers). Speed-integrated distance differs by car. Timestamps jitter by about 33 ms. Method E proposed. |
| [M02a.1: OpenF1 vs FastF1 audit](m02a1_openf1_audit.md) | Is OpenF1 an independent or better source? | Identical samples, so not independent. OpenF1 lap boundaries are later and noisier. Decision: FastF1 only. |
| [M02b.0: dataset selection](m02b0_dataset_selection.md) | Which sessions for development and validation? | Suzuka Q for development. Validation and sealed-test sessions proposed; none downloaded. |

## Figures

[![M02a alignment diagnostics: cumulative time difference between two Suzuka qualifying laps under five alignment methods, a track map with the crossover marked, telemetry-versus-timing offsets at timing lines, and lap-length estimates disagreeing by up to 38 m.](figures/m02a_alignment_diagnostics.png)](figures/m02a_alignment_diagnostics.png)

**M02a (real telemetry, Suzuka 2025 Q, exploratory).** The mid-lap delta depends on the alignment method by up to about 0.6 s. Spikes at slow corners were first identified here. The M02a prototype "E" curve shown is the **time-domain** variant that M02b later found to be worst on real data.

[![M02a.1 OpenF1 audit: OpenF1 lap-start timestamps are always later than FastF1's; OpenF1 timing events agree worse with the telemetry; Method E with OpenF1 anchors has larger held-out error.](figures/m02a1_openf1_diagnostics.png)](figures/m02a1_openf1_diagnostics.png)

**M02a.1 (real telemetry and OpenF1 API, Suzuka 2025 Q).** The telemetry is identical between providers. OpenF1 lap boundaries are 0–200 ms later and noisier against the telemetry, and anchoring with them worsened held-out error (34 → 59 ms SD).
