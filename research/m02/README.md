# M02: Spatial and timing alignment

[Project APEX](../../README.md) · [Research index](../README.md) · [Milestones](../../milestones/README.md) · [Previous: M01](../m01/README.md) · [Next: M03](../m03/README.md)

## Abstract

I investigated how to compare two laps at the **same physical section of circuit** when public telemetry uses different distance and time references. The work includes geometry diagnostics, a source-consistency audit, a synthetic known-answer study and a real-session comparison of spatial alignment methods.

## Research question

How much registration error remains when telemetry traces are placed on a shared circuit reference, and when does that error prevent a valid corner-time estimate?

## Method

I tested the difference between speed-integrated distance and a shared track station, compared positioning and source behavior, and evaluated multiple alignment algorithms. Known-answer synthetic cases expose numerical artifacts. Official timing-line events provide a limited external check on real-session elapsed-time reconstruction.

## Representative evidence

[![Synthetic registration-error and sample-gap analysis](../../docs/research/m02b/figures/m02b_synthetic_study.png)](../../docs/research/m02b/figures/m02b_synthetic_study.png)

*I used synthetic geometry and known timestamps to detect registration bias and the effect of data gaps.*

[![Real-session alignment comparison and uncertainty evidence](../../docs/research/m02b/figures/m02b_suzuka_evidence.png)](../../docs/research/m02b/figures/m02b_suzuka_evidence.png)

*On the **2025 Japanese Grand Prix** development session, the simpler Method D outperformed the proposed E-path on withheld timing-line diagnostics. This result does not establish accurate corner-time allocation.*

## Interpretation

A method can match sector timing while still making substantial errors between timing lines. The uncertainty budget must therefore describe local registration errors, not merely the final sector difference.

## Read the complete investigation

- [M02b methods, results and figure gallery](../../docs/research/m02b/README.md)
- [Earlier geometry and source investigations](../../docs/research/m02-history/README.md)
- [Technical report](../../docs/research/m02b/report.md)
- [Theoretical basis](../theoretical-framework/README.md)
