# M01: First telemetry comparison

[Project APEX](../../README.md) · [Research index](../README.md) · [Milestones](../../milestones/README.md) · [Next: M02](../m02/README.md)

## Abstract

I used FastF1 qualifying telemetry to investigate what a two-driver lap comparison can show directly. The initial example compares Max Verstappen and Lando Norris at the **2025 Japanese Grand Prix**. Their fastest qualifying laps differed by **0.012 s**. This experiment established the source channels and visual conventions for APEX; it did not establish a precise location or cause for that difference.

## Research question

Which differences in speed, throttle, brake state and gear selection can I describe from public telemetry, before attempting shared-location timing analysis?

## Method

I selected each driver's fastest qualifying lap, inspected the car and position channels, and plotted speed, pedal traces, gears and the approximate speed-colored circuit path. Each lap's speed-integrated distance was calculated independently. Equal numerical distances on the two axes therefore do not necessarily represent the same point on the circuit.

## Figures and interpretation

[![Speed versus estimated driven distance](../../assets/figures/01_speed_vs_distance.png)](../../assets/figures/01_speed_vs_distance.png)

*The speed traces describe each lap; their independent distance axes prevent an exact same-corner time claim.*

[![Throttle and brake traces](../../assets/figures/02_throttle_brake.png)](../../assets/figures/02_throttle_brake.png)

*Throttle is a sampled percentage channel. Brake is an on/off signal, not a measurement of brake pressure.*

[![Track map colored by speed](../../assets/figures/03_track_map_speed.png)](../../assets/figures/03_track_map_speed.png)

*The speed-colored path is an approximate telemetry position, not independently validated racing-line geometry.*

[![Gear selection](../../assets/figures/04_gear.png)](../../assets/figures/04_gear.png)

[![Full telemetry overview](../../assets/figures/05_overview_dashboard.png)](../../assets/figures/05_overview_dashboard.png)

## Findings and limits

This experiment demonstrated useful visual comparisons but also exposed the need for common spatial registration, explicit source provenance and scientifically bounded timing claims. That need motivates [M02](../m02/README.md).

## Reproduce

I describe the source laps, units, sampling and plot-generation script in the [M01 figure gallery](../../assets/figures/README.md). The underlying code is in `notebooks/03_figure_gallery.py`.
