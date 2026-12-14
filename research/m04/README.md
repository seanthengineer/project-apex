# M04: Two-driver corner atlas

[Project APEX](../../README.md) · [Research index](../README.md) · [Milestones](../../milestones/README.md) · [Previous: M03](../m03/README.md) · [Next: M05](../m05/README.md)

## Abstract

I developed a shared-reference comparison of two qualifying laps to examine **corner approach, braking, minimum speed, throttle pickup, exit and the following straight**. The analysis uses the exact deciding laps identified by M03. It separates directly observed telemetry from reconstructed station and estimated local time.

## Research question

Where do two selected qualifying laps differ in observable corner behavior, and how much of the apparent difference can the available alignment methods support?

## Data

The principal case uses George Russell's pole-setting Q3 lap and Charles Leclerc's second-placed Q3 lap from the **2026 Azerbaijan Grand Prix**. Their official lap-time margin is **837 ms**.

I construct the circuit reference using laps from teams other than the compared teams, then register the selected laps to it. The reference track is a **common analysis coordinate**, not either driver's measured racing line.

## Method

I define operational corner regions from the reference speed and circuit markers. For each region I estimate or bracket:

- approach speed and sampled braking transitions
- speed minimum and its reference station
- gear and throttle behavior
- exit speed and the supported following-straight profile

I compare official sector differences separately from model-estimated corner times. Sampling gaps and alignment-method disagreement limit the local claims.

## Results and figures

### Speed around the full circuit

[![Two-driver speed map and shared-station speed difference.](../../docs/research/m04/figures/m04_01_speed_maps.png)](../../docs/research/m04/figures/m04_01_speed_maps.png)

*The shared scale compares speeds at reference positions. The difference map identifies observed separation without attributing it to driver skill, vehicle setup or a unique cause.*

### Full-lap telemetry

[![Speed, throttle, brake, gear and alignment-spread traces around the lap.](../../docs/research/m04/figures/m04_03_full_lap_overlay.png)](../../docs/research/m04/figures/m04_03_full_lap_overlay.png)

*Brake is binary, throttle is a percentage channel, and the spatial alignment remains modeled. Driver identity colors remain consistent with the figure legend.*

### Corner entry to downstream straight

[![Detailed corner panels showing braking, minimum-speed region, throttle and downstream speed.](../../docs/research/m04/figures/m04_04_corner_deep_dive.png)](../../docs/research/m04/figures/m04_04_corner_deep_dive.png)

*Event markers indicate sampled or bracketed transitions. A reference minimum-speed point must not be labeled a geometric apex without separate evidence.*

### Limits of local time

[![Official sector durations, reconstructed timing curves and local-time uncertainty.](../../docs/research/m04/figures/m04_06_timing_limits.png)](../../docs/research/m04/figures/m04_06_timing_limits.png)

*The official sectors are exact at published timing resolution. The model's corner allocations are not independently validated, and the unresolved estimates must remain identified as such.*

## Interpretation and limitations

M04 makes entry and exit behavior easier to inspect than an unaligned speed overlay. It does **not** establish a uniquely correct corner-time split or identify the physical cause of the 837 ms lap difference. Its single-lap findings require repeated-lap checks before describing a pattern as persistent.

## Further evidence

- [Complete M04 research report](../../docs/research/m04/report.md)
- [Full seven-figure gallery and additional comparison](../../docs/research/m04/README.md)
- [Corner-analysis tests](../../tests/corners/README.md)
- [M05 repeated-lap investigation](../m05/README.md)
