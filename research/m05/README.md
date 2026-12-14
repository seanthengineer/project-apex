# M05: Corner dynamics and repeatability

[Project APEX](../../README.md) · [Research index](../README.md) · [Milestones](../../milestones/README.md) · [Previous: M04](../m04/README.md) · [Next: M06](../m06/README.md)

## Abstract

A single lap pair can exaggerate the importance of an unusual braking event or exit speed. I used repeated qualifying laps to ask **which differences persist across attempts**, which overlap with ordinary lap-to-lap variation, and whether an exit difference carries into the next straight.

## Research question

Do any corner behaviors separate two drivers consistently across their eligible qualifying laps, and can those differences be linked to a reliable local-time result?

## Data and methodology

The development case contains **eight eligible George Russell laps and seven Charles Leclerc laps** from **2026 Azerbaijan Grand Prix qualifying**.

I apply explicit inclusion rules and treat a complete lap as the unit of replication. I examine bracket-aware event descriptors, speed separation, leave-one-lap-out stability and speed profiles after each corner. I require agreement across supported alignment methods before calling a difference persistent.

I remove unreliable frozen car-feed samples before registration. Unsupported interpolation is not treated as a new observation.

## Results

| Observation | Finding | Interpretation limit |
|---|---|---|
| Repeated corner differences | 11 of 156 examined contrasts retain the reported separation | Descriptive across this cohort, not a universal driver trait |
| T16 gearing | Russell used third gear across all eight laps; Leclerc used second across all seven | Gear choice does not identify traction, setup or energy deployment |
| T16 following straight | Russell was faster at the supported +400 m location on every lap | The gap emerged downstream; no measured exit-speed separation is established |
| T11–T12 at +200 m | Earlier full-separation claim does not survive corrected cleaning and all-method checks | Unresolved |
| Corner-time allocation | All ten analyzed zones remain unresolved | Alignment uncertainty prevents a reliable local-time conclusion |

### Where the laps vary

[![Full-circuit speed variation and robust driver separation.](../../docs/research/m05/figures/m05_02_repeatability_maps.png)](../../docs/research/m05/figures/m05_02_repeatability_maps.png)

*The within-driver spread matters as much as the between-driver gap. A single unusual lap must not define a persistent cornering difference.*

### From exit to following straight

[![Per-lap speed profiles, supported downstream distances and separation bands.](../../docs/research/m05/figures/m05_06_exit_to_straight.png)](../../docs/research/m05/figures/m05_06_exit_to_straight.png)

*The T16 downstream speed difference is visible across the eligible laps. The revised T11–T12 interpretation remains unresolved where cleaning or method disagreement prevents full support.*

### Integrated findings and uncertainty

[![Corner verdict matrix, official sector results and registration uncertainty.](../../docs/research/m05/figures/m05_07_integrated_summary.png)](../../docs/research/m05/figures/m05_07_integrated_summary.png)

*The comparison separates observable behavior from unvalidated local-time allocation. Reported patterns describe this session's laps, not causes or permanent driver rankings.*

## Interpretation

Repeated observations strengthen descriptive confidence, but shared runs, tyres and vehicle configuration make the laps statistically dependent. I do not use a simple relabelling calculation to claim that lap-to-lap variation has been ruled out.

## Further evidence

- [Complete M05 research report](../../docs/research/m05/report.md)
- [Seven-figure gallery, cohort and quality tables](../../docs/research/m05/README.md)
- [Scientific inclusion and comparison protocol](../../docs/research/m05/protocol.md)
- [Repeatability test guide](../../tests/repeatability/README.md)
