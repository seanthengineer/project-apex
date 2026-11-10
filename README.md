# Project APEX

**A physics-informed investigation of Formula 1 cornering performance and its downstream effects on lap time.**

> Status: **Research and project setup**. No telemetry results or validated performance metrics are claimed yet.

## The central question

How do braking, mid-corner behavior, and corner-exit conditions relate to time gained or lost over the corner **and the track section that follows**?

A corner should not necessarily be evaluated in isolation. The speed and position of the car at exit may influence performance well into the following straight or next corner sequence.

## Research direction

Project APEX aims to develop a transparent, testable analytical method for studying corner phases and **downstream time differences** using Formula 1 telemetry.

Potential investigations include:

- **Corner-phase segmentation:** Define entry, braking, mid-corner, exit, and downstream sections.
- **Distance-aligned time comparison:** Examine where time gaps accumulate or diminish.
- **Entry–exit trade-offs:** Compare differences in approach speed, minimum speed, acceleration, and downstream performance.
- **Cross-corner analysis:** Examine how results vary with corner geometry and the length of the following section.
- **Uncertainty and validation:** Test sensitivity to corner boundaries, telemetry sampling/interpolation, lap selection, and confounding influences.

A bespoke **Corner Influence Model** is an *idea to investigate*, not a completed algorithm or an established physical quantity. We will define metrics only when we can justify and test them.

## Engineering foundations

The theoretical framework will investigate vehicle dynamics, longitudinal/lateral acceleration, tire force limits, load transfer, aerodynamics, driver inputs, racing lines, and minimum-time trajectory optimization.

**Important distinction:** Observational telemetry can support relationships and comparisons, but does not automatically establish that a driving action *caused* a downstream time gain. Effects of tire condition, aerodynamic drag, energy deployment, DRS, traffic, and differing vehicle performance must be considered.

## Planned tooling

- **Python** for data processing and numerical analysis
- **FastF1** for accessible session timing and telemetry
- **NumPy / pandas** for calculation and data handling
- **Matplotlib** for technical plots
- **pytest** for automated checks

Tools and architecture may evolve as the research progresses.

## Repository map

| Location | Purpose |
| --- | --- |
| `research/` | Theory, references, research questions, and methodological notes |
| `src/apex/` | Reusable Python source code |
| `notebooks/` | Exploratory investigations and working analysis |
| `data/` | Instructions for local data; large downloads and caches are not committed |
| `tests/` | Tests and numerical validation |
| `outputs/` | Selected figures and documented results |

## Milestones

1. **Repository & environment:** Organize project and install dependencies.
2. **Data literacy:** Retrieve sessions, inspect channels, establish provenance.
3. **Corner analysis baseline:** Define track segments and aligned time comparisons.
4. **Physics-informed features:** Evaluate measurable acceleration and corner-phase quantities, with uncertainty.
5. **Custom method:** Develop and test the Corner Influence Model against simpler baselines.
6. **Reproducibility:** Document assumptions, limitations, figures, tests, and repeatable analyses.

## Research integrity

- Clearly separate existing theory, testable hypotheses, and measured findings.
- Cite primary literature and verify references.
- Record data provenance, assumptions, units, and limitations.
- Never invent performance results, novel findings, or quantitative improvements.
- Do not commit credentials or unnecessary downloaded telemetry.

## Current status

Project structure initialized. **No empirical conclusions have been established.**

---
*Project APEX is an independent educational engineering portfolio project, not affiliated with Formula 1 or the teams.*
