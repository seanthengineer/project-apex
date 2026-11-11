# PROJECT APEX

**Physics-informed Formula 1 cornering behaviour and lap-time performance | Python · FastF1 · numerical methods**

> **Research-stage engineering project.** Real FastF1 acquisition and exploratory visualization are established. Spatially aligned corner-time estimates and the proposed Corner Influence Model are **not yet validated**.

## The idea

Project APEX has **two connected research aims**. The **primary aim** is to investigate how observable cornering behaviours relate to lap-time performance through corners and downstream sections. The **secondary aim** is to describe those behaviours, including braking status, entry/minimum/exit speed, throttle progression and gear selection.

**Primary research question:** How do observable differences in braking, corner speed and acceleration relate to lap-time performance through corners and subsequent track sections, and how robust are these relationships across laps, drivers, cars and circuits?

We will distinguish *observed behaviour* from an intrinsic driver's *style*, and association from causation. Differences between teams combine vehicle and driver influences that public telemetry cannot uniquely separate. APEX will use multiple clean laps, defensible alignment and uncertainty-aware reporting before claiming performance relationships. Originality is a research goal, not an established discovery.

## Research design

- **Primary outcomes:** validated elapsed-time differences through defined corners and connected track sections, including downstream checkpoints.
- **Behavioural context:** speed, braking status, throttle, gear and appropriately qualified kinematic proxies.
- **Comparison groups:** repeated laps from one driver, comparable same-team laps, and cross-team laps with explicit vehicle/setup confounding.
- **Generality:** apply the method across different circuits and corner types; select cases for data quality rather than choosing drivers first.
- **Acceptance:** held-out timing validation, segment-boundary sensitivity, meaningful effect sizes and comparisons against simpler baselines.

See [research questions](docs/research-questions.md), [methodology](docs/methodology.md), and [validation](docs/validation.md).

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

## System architecture

```mermaid
flowchart TD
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
| Study scope | Multi-lap behaviour-performance relationships, eventually across circuits |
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
| [Research question and hypotheses](docs/research-questions.md) | Dual research aims and testable comparisons |
| [Methodology](docs/methodology.md) | Processing design, units and comparisons |
| [Data dictionary](docs/data-dictionary.md) | Available, derived and unavailable signals |
| [Architecture](docs/architecture.md) | Component boundaries and planned flow |
| [Corner Influence Model specification](docs/corner-influence-model.md) | Proposed model and acceptance criteria |
| [Validation protocol](docs/validation.md) | Verification and uncertainty requirements |
| [**M02b research chapter**](docs/research/m02b/README.md) | Method E alignment: mathematics, code, tests, synthetic and Suzuka evidence, negative results |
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
3. [ ] Validate reusable spatial and timing alignment (M02). M02b prototype, tests and development studies are complete; independent validation is outstanding.
4. [ ] Develop operational corner boundaries and observable behaviour descriptors
5. [ ] Relate observed behaviours to validated segment-time outcomes across repeated laps
6. [ ] Assess sensitivity, uncertainty and generalizability across circuit types
7. [ ] Benchmark, implement and test a distinct Corner Influence Model if supported
8. [ ] Publish repeatable analyses, visualizations and an evidence-backed technical report

**Project APEX is independent educational research and is not affiliated with Formula 1, its teams or data providers.**
