# M03: Decisive qualifying battles

[Project APEX](../../README.md) · [Research index](../README.md) · [Milestones](../../milestones/README.md) · [Previous: M02](../m02/README.md) · [Next: M04](../m04/README.md)

## Abstract

I developed M03 to identify the **exact qualifying laps that determine pole position and progression**. A useful telemetry comparison begins with the sporting result, not with an arbitrary choice of two fast laps. I use the official classification, segment-specific ranking and lap-validity evidence to select three primary battles.

## Research question

Which two drivers define each decisive qualifying boundary, and which counted laps established their order?

## Data and method

I treat Q1, Q2 and Q3 as separate competitions. The advancement boundary depends on the number of entrants and the applicable qualifying rules. I verify classified segment times to the millisecond and examine deleted laps, missing times, ties, interruptions and official set-time evidence before selecting a lap for telemetry analysis.

In the **2026 Azerbaijan Grand Prix qualifying** development case, I used FIA classification and FastF1 timing metadata. M03 did **not** use car or position telemetry.

## Results

| Battle | Drivers | Official margin | Deciding segment |
|---|---|---:|---|
| A: Pole | George Russell versus Charles Leclerc | 837 ms | Q3 |
| B: Q3 advancement | Franco Colapinto versus Oliver Bearman | 92 ms | Q2 |
| C: Q2 advancement | Liam Lawson versus Gabriel Bortoleto | 264 ms | Q1 |

These gaps state the difference between official counted times. They do not locate where either driver gained or lost the margin.

### Qualifying positions by segment

[![Q1, Q2 and Q3 official qualifying ladders with advancing positions and comparison pairs highlighted.](../../docs/research/m03/figures/m03_03_classification_ladders.png)](../../docs/research/m03/figures/m03_03_classification_ladders.png)

*Each segment has its own ranking. A final classification position is not a substitute for the position at an earlier cutoff.*

### The advancement boundaries

[![The Q1 and Q2 qualifying cutoff margins.](../../docs/research/m03/figures/m03_04_advancement_boundaries.png)](../../docs/research/m03/figures/m03_04_advancement_boundaries.png)

*The comparison measures the last driver advancing against the first eliminated, using the laps that counted in that segment.*

### Deciding-lap evidence

[![Lap timeline showing official set times, selected laps and deletion or validity information.](../../docs/research/m03/figures/m03_05_lap_selection_evidence.png)](../../docs/research/m03/figures/m03_05_lap_selection_evidence.png)

*Lap identification depends on official timing evidence. Deleted or ambiguous laps cannot be silently substituted with another attempt.*

## Discussion

The smallest margin is not necessarily the most useful engineering comparison. The significance of a battle comes from its **sporting consequence**, not only the numerical size of the gap.

M03 establishes which laps must be analyzed. It does not infer where time was gained, why a car was faster, or whether a corner-level difference is repeatable. Those questions begin with [M04](../m04/README.md) and [M05](../m05/README.md).

## Further evidence

- [Complete M03 experimental report](../../docs/research/m03/report.md)
- [All six M03 figures and source tables](../../docs/research/m03/README.md)
- [Qualifying unit and integration tests](../../tests/qualifying/README.md)
- [Scientific terminology](../../engineering/data-dictionary.md)
