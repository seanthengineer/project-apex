# PROJECT APEX

**Decisive Qualifying Margins: physics-informed analysis of the Formula 1 qualifying battles that decide pole and elimination | Python · FastF1 · numerical methods**

> **Research-stage engineering project.**
> - **Established:** real FastF1 acquisition, exploratory visualisation, and a completed, tested alignment research milestone ([M02b](docs/research/m02b/README.md)).
> - **Completed (M03):** qualifying battle discovery ([M03](docs/research/m03/README.md)) is implemented, published in commit [`5ac2816`](https://github.com/seanthengineer/project-apex/commit/5ac28164969dadc65b86a3085d0b3b9ade5ca777), and [GitHub CI passed](https://github.com/seanthengineer/project-apex/actions/runs/43217633192). Baku integration tests ran locally; cache-dependent tests skip in CI.
> - **Not yet validated:** spatially aligned corner-time estimates and the proposed Corner Influence Model.
> - **Claimed:** no performance findings.

## The question

Qualifying battles are often decided by hundredths of a second: pole position, the last place into Q3, the last place into Q2. **Project APEX investigates those decisive margins** ([D-009](docs/decision-log.md#d-009-decisive-qualifying-margins-11-november-2026), November 2026).

**Primary research question:** How do observable differences in braking, corner speed, throttle application and acceleration relate to performance differences between Formula 1 qualifying laps at critical competitive boundaries?

| Battle | Comparison | Laps |
|---|---|---|
| **A. Pole position** | P1 vs P2 | Deciding Q3 laps |
| **B. Q3 advancement** | Last through vs first eliminated (normally P10 vs P11) | Q2 laps |
| **C. Q2 advancement** | Last through vs first eliminated (normally P15 vs P16) | Q1 laps |

Battles are defined from the official qualifying classification, not post-penalty starting grids. Each segment is ranked on its own times, and deleted laps, ties and missing times are handled by documented rules. **Battle discovery is implemented ([M03](docs/research/m03/README.md))**; section-level analysis of the battles is not.

**The research focus is narrower; the engineering ambition is unchanged.** APEX still treats each of these as a research problem in its own right:
- spatial and temporal alignment of laps;
- uncertainty quantification;
- statistical analysis across many laps;
- independent validation and computational performance.

It also benchmarks every sophisticated method against simpler baselines. M02b is the precedent: a simpler method won on real data.

## Research design

- **Primary outcome:** elapsed-time differences between the deciding laps, through defined corner and connected sections. Only differences the alignment **resolves** are interpreted.
- **Behavioural context:** speed, braking status (on/off, not pressure), throttle, gear and qualified kinematic proxies, around resolved sections.
- **Two tiers of data:**
  - broad historical qualifying data to identify, rank and contextualise battles, and to validate methods and uncertainty;
  - detailed analysis of selected battles.
- **Scientific boundaries:**
  - a small official gap does not prove that a particular corner decided the result;
  - observable differences, modelled local time differences and causal explanations are kept distinct;
  - cross-team differences are not attributed to driver skill alone;
  - originality is a research goal, not an established discovery.

See [research questions](docs/research-questions.md), [methodology](docs/methodology.md), [validation](docs/validation.md) and the [engineering decision log](docs/decision-log.md). The decision log records how APEX evolved from a broad cornering study (D-007) through the M02 alignment research to this focus.

## Initial exploratory example: Suzuka 2025 qualifying, VER vs NOR

![Car telemetry overview: speed, throttle, brake status, gear and RPM for Verstappen and Norris, 2025 Japanese GP qualifying](assets/figures/05_overview_dashboard.png)

*Fastest qualifying laps from the 2025 Japanese Grand Prix: Verstappen 1:26.983, Norris 1:26.995 (official gap 0.012 s). This shows unsmoothed FastF1 car telemetry. **Exploratory:** each driver uses an independently estimated distance axis, not a validated common station. This is an initial example, **not** a fixed dataset or required driver pairing for APEX.*

| | |
| --- | --- |
| [![Speed vs estimated distance](assets/figures/01_speed_vs_distance.png)](assets/figures/01_speed_vs_distance.png) | [![Track path coloured by speed](assets/figures/03_track_map_speed.png)](assets/figures/03_track_map_speed.png) |
| **Speed through the lap.** Straights are peaks and corners are valleys. | **Track path coloured by speed.** Lighter is slower. Read each map against its own colour bar. |
| [![Throttle and brake status](assets/figures/02_throttle_brake.png)](assets/figures/02_throttle_brake.png) | [![Gear selection](assets/figures/04_gear.png)](assets/figures/04_gear.png) |
| **Throttle and brake.** Brake is an on/off flag, not pressure. | **Gear selection** through the lap. |

Plain-English explanations, provenance and limitations for every figure: **[figure gallery](assets/figures/README.md)**. These figures are descriptive. They make no claim about where or why time was gained.

## Research chapter M02b: aligning laps in space and time

Comparing two laps corner by corner needs **the time each lap passed the same physical point**. M02 found that FastF1's speed-integrated distance differs between cars, that its X/Y positions appear snapped to a common path, and that telemetry timestamps jitter by tens of milliseconds. M02b built and tested **Method E**, which fuses speed-integrated progression, a shared reference line and official sector timing, against six simpler methods.

[![M02b synthetic study: delta error along a synthetic figure-eight lap, step-artefact comparison across seven methods, and section-time error against the length of a sampling gap.](docs/research/m02b/figures/m02b_synthetic_study.png)](docs/research/m02b/figures/m02b_synthetic_study.png)

*Synthetic known-answer data. On a simulated figure-eight with realistic sampling, jitter and driven-line offsets, E-path (with the curvature-based path term) has the lowest error, the smallest slow-corner step artefacts and well-calibrated uncertainty (98% of held-out errors within 2σ).*

[![M02b Suzuka evidence: held-out timing-line error by method, a paired bootstrap showing D more accurate than E-path, an error-correlation matrix, uncertainty coverage, sensitivity and smoothing grid.](docs/research/m02b/figures/m02b_suzuka_evidence.png)](docs/research/m02b/figures/m02b_suzuka_evidence.png)

*Real telemetry, 2025 Suzuka qualifying: 100 laps from 20 drivers, leave-one-team-out (internal development validation only). Here the result reverses. The simpler Method D predicts withheld official timing lines better than E-path (SD 33.5 vs 39.7 ms; paired difference +6.1 ms, 95% CI [+1.2, +10.1]). E-path also shows a −23 ms S2 bias, an uncertainty model under-stated about 4×, and 100–200 ms slow-corner steps. **Corner-level time differences are not yet resolved, and the validation gate is not met.***

**[M02b gallery and overview](docs/research/m02b/README.md)** · **[Full research report](docs/research/m02b/report.md)** · [Validation protocol (draft)](docs/m02-validation-protocol.md) · [Earlier M02 investigations](docs/research/m02-history/README.md)

## Research chapter M03: decisive qualifying battle discovery

Before any corner comparison, APEX must compare **the right two drivers** and **the exact laps that decided the result**. M03 builds a reusable battle-discovery component:
- it ranks Q1, Q2 and Q3 independently in exact integer milliseconds;
- it verifies the classification against the FIA final classification;
- it audits lap validity from race-control messages as well as FastF1's flags;
- it confirms each deciding lap against the official time of day at which it was set.

[![M03 classification ladders for the 2026 Azerbaijan GP: Q1, Q2 and Q3 each ranked on their own times, with advancement cuts after Q1 rank 16 and Q2 rank 10, and the battle drivers ringed.](docs/research/m03/figures/m03_03_classification_ladders.png)](docs/research/m03/figures/m03_03_classification_ladders.png)

*Real official timing, 2026 Azerbaijan GP qualifying (development session; no telemetry).*
- **Battles:**
  - pole: Russell vs Leclerc, 837 ms;
  - Q3 cut: Colapinto vs Bearman, 92 ms;
  - Q2 cut: Lawson vs Bortoleto, 264 ms;
  - supplemental P2–P3: Leclerc vs Piastri, 1 ms.
- **The independent ranking matters here.** Antonelli was 15th in Q1, then set no Q2 time and is classified P16. He is **not** the last driver through Q1.
- **Verification (local):** 88/88 fields match FIA Document 51, and all 47 official segment times are matched to a confirmed lap. The official sheet is linked, not redistributed.
- **Status:** reviewed, committed and CI-verified (12 Nov 2026). The coding assistant reported 167 passing local tests; the GitHub workflow passed lint and cache-free tests, with three Baku cache-dependent tests skipped.
- **Not claimed:** where on the lap any margin arose.

**[M03 gallery and overview](docs/research/m03/README.md)** · **[Full research report](docs/research/m03/report.md)**

**Next visual research priority (not yet implemented):** driver-versus-driver circuit/corner maps and aligned speed, brake, throttle and gear overlays for the M03 selected laps. Show braking, apex and exit behaviour through named corners and their following straights. Distinguish observed telemetry from model-dependent station alignment and unvalidated section-time estimates; documented errors are acceptable, unsupported precision is not.

## System architecture

```mermaid
flowchart TD
    Q[Official qualifying classification] --> S[Identify decisive battles: pole, Q3 cut, Q2 cut]
    S --> A
    A[FastF1 session data] --> B[Inspect provenance and channel availability]
    B --> C[Align laps to a common track reference]
    C --> D[Define comparable corner sections]
    D --> E[Extract observable driving behaviours]
    D --> F[Estimate elapsed-time performance]
    E --> G[Multi-lap association analysis]
    F --> G
    G --> H[Held-out tests and uncertainty]
    H --> I[Evidence-labelled comparison report]
    J[Verified theory and confounders] --> H
    I --> K[Proposed Corner Influence Model]
    J -.-> K
```

*Solid arrows describe the **planned research workflow**, not a completed end-to-end system. The diagram distinguishes observable measurements from unmeasured physical states.*

## Status

| Area | Actual status |
| --- | --- |
| GitHub repository and initial Python package | Initialized |
| Theoretical literature synthesis | Author-approved working reference; page-level source checks remain |
| Python environment | Local import smoke test reported successful (Python 3.13.17, FastF1 3.9.2) |
| FastF1 session retrieval | Verified locally: 2025 Japanese GP qualifying, car and position feeds |
| Exploratory telemetry figures | Published: [Suzuka 2025 VER vs NOR gallery](assets/figures/README.md) (not spatially aligned) |
| Physics-informed kinematic utilities | Synthetic numerical prototypes; no validated real corner-time estimates |
| M02 alignment | **M02b complete as a development milestone:** Method E and baselines implemented in [`src/apex/alignment/`](src/apex/alignment/) with 57 tests; synthetic and Suzuka studies [documented](docs/research/m02b/README.md). **Not validated:** D outperformed E-path on real held-out timing lines; validation gate not met |
| Study scope | **Decisive Qualifying Margins** (D-009): pole, Q3-advancement and Q2-advancement battles. Broad multi-lap data supports validation and context |
| M03 battle discovery | **Completed, published and CI passed (12 Nov 2026):** [`src/apex/qualifying/`](src/apex/qualifying/) with 90 M03 tests; Baku 2026 battle selection and six figures [preserved](docs/research/m03/README.md). Three real-session tests require the local FastF1 cache and skip in CI. **No corner-level timing findings claimed** |
| Corner Influence Model | **Proposed, not implemented/validated** |
| Cross-driver findings | **None claimed** |

## Reproduce the development environment

**Recommended:** Python 3.13 and Git.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

These commands assume Windows PowerShell and an existing local clone. See [full reproducibility guide](docs/reproducibility.md) for other systems, provenance and caveats.

## Explore the repository

| Section | Contents |
| --- | --- |
| [Theoretical framework](research/theoretical-framework/README.md) | Approved Word master and source-verification limitations |
| [**Engineering decision log**](docs/decision-log.md) | How and why APEX evolved: initial concept, D-007, D-008, M02b, D-009 |
| [Research question and hypotheses](docs/research-questions.md) | Decisive Qualifying Margins question, battle categories, retained earlier hypotheses |
| [Methodology](docs/methodology.md) | Processing design, units and comparisons |
| [Data dictionary](docs/data-dictionary.md) | Available, derived and unavailable signals |
| [Architecture](docs/architecture.md) | Component boundaries and planned flow |
| [Corner Influence Model specification](docs/corner-influence-model.md) | Proposed model and acceptance criteria |
| [Validation protocol](docs/validation.md) | Verification and uncertainty requirements |
| [**M02b research chapter**](docs/research/m02b/README.md) | Method E alignment: mathematics, code, tests, synthetic and Suzuka evidence, negative results |
| [**M03 research chapter**](docs/research/m03/README.md) | Battle discovery: independent segment ranking, lap validity evidence, Baku 2026 battles |
| [M02 validation protocol (draft)](docs/m02-validation-protocol.md) | Development/validation split, quality rules, timing tests |
| [M02 history](docs/research/m02-history/README.md) | M02a geometry study, M02a.1 OpenF1 audit, M02b.0 dataset selection |
| [Research limitations](docs/limitations.md) | Identifiability, sampling and causal caveats |
| [Comparison reports](docs/comparative-reports.md) | Report design and maturity |
| [Track-section sensitivity](docs/track-section-sensitivity.md) | Boundary sensitivity experiments |
| [Reproducibility](docs/reproducibility.md) | Installation and evidence standard |
| [Source code](src/apex/) | Reusable analytical code as implemented |
| [Tests](tests/) | Automated numerical and API checks |
| [Notebooks](notebooks/) | Exploratory investigation space |
| [Outputs](outputs/) | Selected reproducible results only |

## Engineering standards

- Every figure and result must identify its session, laps, units, alignment method and limitations.
- **Time gap sign:** `T_A − T_B > 0` means A is **slower** over the segment.
- Comparing two cars or laps does not establish that corner-exit speed **caused** downstream gains or that a single difference defines a driver's style.
- Repeated laps and cross-team comparisons require confounder and dependence checks; findings must exceed defensible timing resolving power.
- Derived curvature and acceleration are estimates affected by sampling and filtering.
- Public FastF1 does **not** provide direct tire force, steering angle, brake pressure, or aerodynamic balance telemetry.
- No invented metrics, unsupported improvement figures or premature "AI-powered" claims.

## Roadmap

1. [x] Research direction, initial structure and approved theoretical framework
2. [x] Verify access to a real FastF1 session and record data provenance
3. [x] M02b: alignment prototype (Method E), baselines, tests and development studies, preserved with negative results
4. [x] Approve the research focus on Decisive Qualifying Margins (D-009)
5. [ ] Validate reusable spatial and timing alignment, including resolving power, on independent sessions
6. [x] Identify decisive qualifying battles from official classifications. M03 is implemented and CI-verified for Baku 2026; cross-session ranking remains future work.
7. [ ] Develop operational corner boundaries and observable behaviour descriptors
8. [ ] Analyse selected battles section by section with resolved uncertainty, against simpler baselines
9. [ ] Benchmark, implement and test a distinct Corner Influence Model if supported
10. [ ] Publish repeatable analyses, visualisations and an evidence-backed technical report

*M03 single-session battle discovery is complete. Cross-session ranking and items 5 and 7–10 remain planned and need separate authorization.*

**Project APEX is independent educational research and is not affiliated with Formula 1, its teams or data providers.**
