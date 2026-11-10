# PROJECT APEX

**Physics-informed Formula 1 corner analysis | Python · FastF1 · numerical methods**

> **Research-stage engineering project.** The theoretical framework is approved; the telemetry analysis and custom Corner Influence Model are **not yet validated**. Reproducible live-session results are pending.

## The idea

A corner does not necessarily stop influencing lap performance at its exit. Project APEX investigates **where time differences accumulate within a corner and how those differences evolve through the following straight or connected corner sequence**.

Unlike a conventional driver-vs-driver speed overlay, the proposed investigation will examine **segment-boundary sensitivity, data-processing uncertainty, and downstream time accumulation**. Originality remains a goal to evaluate against prior research, not a claim of a novel discovery.

**Primary research question:** How do observable corner-entry, mid-corner and exit kinematics relate to distance-aligned time differences over the subsequent track segment, and how robust are these relationships across laps, track layouts and processing choices?

## First real telemetry: Suzuka 2025 qualifying, VER vs NOR

![Car telemetry overview: speed, throttle, brake status, gear and RPM for Verstappen and Norris, 2025 Japanese GP qualifying](assets/figures/05_overview_dashboard.png)

*Fastest qualifying laps from the 2025 Japanese Grand Prix: Verstappen 1:26.983, Norris 1:26.995 (official gap 0.012 s). This shows raw FastF1 car telemetry, unsmoothed. **Exploratory:** each driver is plotted on an independently estimated distance axis, and the two laps are not yet spatially aligned.*

| | |
| --- | --- |
| [![Speed vs estimated distance](assets/figures/01_speed_vs_distance.png)](assets/figures/01_speed_vs_distance.png) | [![Track path coloured by speed](assets/figures/03_track_map_speed.png)](assets/figures/03_track_map_speed.png) |
| **Speed through the lap.** Straights are peaks and corners are valleys. | **Track path coloured by speed.** Lighter is slower. Read each map against its own colour bar. |
| [![Throttle and brake status](assets/figures/02_throttle_brake.png)](assets/figures/02_throttle_brake.png) | [![Gear selection](assets/figures/04_gear.png)](assets/figures/04_gear.png) |
| **Throttle and brake.** Brake is an on/off flag, not pressure. | **Gear selection** through the lap. |

Plain-English explanations, provenance and limitations for every figure: **[figure gallery](assets/figures/README.md)**. These figures are descriptive. They make no claim about where or why time was gained.

## System architecture

```mermaid
flowchart TD
    A[FastF1 session data] --> B[Inspect provenance and channel availability]
    B --> C[Align laps to a common track reference]
    C --> D[Segment corner and downstream section]
    D --> E[Compute speed and elapsed-time differences]
    E --> F[Boundary and resampling sensitivity tests]
    F --> G[Evidence-labelled comparison report]
    H[Verified theory and assumptions] --> D
    H --> F
    I[Unmeasured states: tire forces, downforce, steering] -.-> J[Hypotheses only]
    G --> K[Proposed Corner Influence Model]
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
| Physics-informed kinematic utilities | Prototype implementation in progress |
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
| [Research question and hypotheses](docs/research-questions.md) | What the investigation attempts to test |
| [Methodology](docs/methodology.md) | Processing design, units and comparisons |
| [Data dictionary](docs/data-dictionary.md) | Available, derived and unavailable signals |
| [Architecture](docs/architecture.md) | Component boundaries and planned flow |
| [Corner Influence Model specification](docs/corner-influence-model.md) | Proposed model and acceptance criteria |
| [Validation protocol](docs/validation.md) | Verification and uncertainty requirements |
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
- Comparing two cars or laps does not establish that corner-exit speed **caused** downstream gains.
- Derived curvature and acceleration are estimates affected by sampling and filtering.
- Public FastF1 does **not** provide direct tire force, steering angle, brake pressure, or aerodynamic balance telemetry.
- No invented metrics, unsupported improvement figures or premature "AI-powered" claims.

## Roadmap

1. [x] Research direction, initial structure and approved theoretical framework
2. [x] Verify access to a real FastF1 session and record data provenance
3. [ ] Develop and validate operational corner boundaries
4. [ ] Compare elapsed time across matched track sections
5. [ ] Evaluate sensitivity, uncertainty and simple baselines
6. [ ] Define, implement and test a distinct Corner Influence Model
7. [ ] Publish repeatable analyses, visualizations and an evidence-backed technical report

**Project APEX is independent educational research and is not affiliated with Formula 1, its teams or data providers.**
