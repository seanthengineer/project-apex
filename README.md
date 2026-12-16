<p align="center">
  <img src="docs/readme/apex-hero.svg" width="100%" alt="Animated Project APEX hero with illustrative telemetry traces and engineering schematics" />
</p>

<h1 align="center">PROJECT APEX</h1>
<h3 align="center">Formula One Telemetry &amp; Performance Intelligence</h3>

<p align="center">
  An independent engineering investigation into qualifying performance. APEX combines telemetry analysis, vehicle dynamics, numerical modelling and measurement-aware research to distinguish observed performance differences from unsupported explanations.
</p>

<p align="center">
  <strong>TRACKSIDE</strong> · Interactive telemetry and performance analysis &nbsp; | &nbsp;
  <strong>RESEARCH LAB</strong> · Methods, findings and reproducibility
</p>

<p align="center">
  <img alt="Python 3.13" src="https://img.shields.io/badge/Python%203.13-202124?style=flat-square&amp;logo=python&amp;logoColor=C6C9CF">
  <img alt="FastF1" src="https://img.shields.io/badge/FastF1-202124?style=flat-square&amp;logo=f1&amp;logoColor=C6C9CF">
  <img alt="NumPy" src="https://img.shields.io/badge/NumPy-202124?style=flat-square&amp;logo=numpy&amp;logoColor=C6C9CF">
  <img alt="pandas" src="https://img.shields.io/badge/pandas-202124?style=flat-square&amp;logo=pandas&amp;logoColor=C6C9CF">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-202124?style=flat-square&amp;logo=fastapi&amp;logoColor=C6C9CF">
  <img alt="TypeScript" src="https://img.shields.io/badge/TypeScript-202124?style=flat-square&amp;logo=typescript&amp;logoColor=C6C9CF">
  <img alt="Next.js" src="https://img.shields.io/badge/Next.js-202124?style=flat-square&amp;logo=nextdotjs&amp;logoColor=C6C9CF">
  <img alt="Apache ECharts" src="https://img.shields.io/badge/Apache%20ECharts-202124?style=flat-square&amp;logo=apacheecharts&amp;logoColor=C6C9CF">
  <a href="LICENSE"><img alt="License: All Rights Reserved" src="https://img.shields.io/badge/License-All%20Rights%20Reserved-202124?style=flat-square"></a>
</p>

<p align="center">
  <a href="https://github.com/seanthengineer/project-apex/actions/workflows/ci.yml"><img alt="Python quality and numerical tests" src="https://github.com/seanthengineer/project-apex/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://github.com/seanthengineer/project-apex/actions/workflows/web-ci.yml"><img alt="Web quality and smoke tests" src="https://github.com/seanthengineer/project-apex/actions/workflows/web-ci.yml/badge.svg?branch=main"></a>
</p>

<p align="center">
  <a href="research/README.md">Research</a> ·
  <a href="#technical-contributions">Technical contributions</a> ·
  <a href="#selected-findings">Selected findings</a> ·
  <a href="engineering/architecture.md">Architecture</a> ·
  <a href="#quick-start">Reproduce</a>
</p>

[![Mugello 2020 qualifying: Hamilton and Bottas corner-phase comparison, including speed, throttle and braking observations with uncertainty brackets.](docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_C_corner_anatomy_Z1.png)](research/m09/README.md)

*2020 Tuscan Grand Prix, San Donato. The pole margin was 59 ms. Hamilton recorded a 7.0 km/h higher minimum sampled speed; Bottas was 3.9 km/h faster at the reference exit. The braking-onset difference could not be resolved.*

## Explore APEX

| Research | Engineering |
| :--- | :--- |
| [Nine research chapters](milestones/README.md) | [Source and architecture](src/README.md) |
| [Vehicle dynamics and mathematical foundations](research/theoretical-framework/README.md) | [Methods and data](engineering/README.md) |
| [Research figures and findings](research/README.md) | [Verification and reproducibility](engineering/reproducibility.md) |

## The engineering problem

Two qualifying laps may differ by milliseconds, yet their independently integrated distance axes do not necessarily describe the same circuit location. Position-feed faults, irregular sampling and timing reconstruction can create convincing but misleading comparisons. APEX combines rules-aware lap identification with spatial registration and measurement-specific uncertainty to separate observed differences from unsupported explanations.

## Technical contributions

| Contribution | Implementation |
| :--- | :--- |
| Shared circuit references and multiple registration methods | [Spatial alignment](src/apex/alignment/) · [M02](research/m02/README.md) |
| Pentadiagonal LDLᵀ factorisation for applicable open smoothing fits, reducing solver complexity from O(n³) to O(n) | [Banded solver](src/apex/alignment/banded.py) |
| Official qualifying boundaries, lap identity, ties and deletions | [Qualifying engine](src/apex/qualifying/) · [M03](research/m03/README.md) |
| Six-phase corner measurements, repeated-lap comparisons and downstream speed | [Corner analysis](src/apex/corner_analysis/) · [M09](research/m09/README.md) |
| Position-feed integrity, uncertainty and evidence-based claim qualification | [Integrity](src/apex/integrity/) · [Evidence](src/apex/evidence/) · [M08](research/m08/README.md) |

## Selected findings

| Finding | Evidence |
| :--- | :--- |
| **12 ms** separated Verstappen and Norris at Suzuka in 2025, exposing the need for a common spatial reference. | [M01](research/m01/README.md) |
| **61.5 ms vs 91.1 ms** circuit-weighted RMS sector reconstruction error for K0 and Method D on a 12-circuit development set. K0 was lower on 10 circuits; operational failures partly explain the difference. | [M06](research/m06/README.md) |
| **16 of 17** displaced laps flagged across 2,948 eligible development laps, with a 1.6% false-flag rate against the timing-line proxy. | [M08A](research/m08a/README.md) |
| **559 / 2,250** deciding-lap contrasts retained their direction across four registration methods in a six-session, 18-battle panel. | [M09](research/m09/README.md) |
| **76 / 1,128** judged repeated-lap contrasts separated; all concerned speed or gear, none concerned braking or throttle event locations. | [M09](research/m09/README.md) |

These are development results, not independently validated local timing estimates. Official lap and sector margins remain distinct from reconstructed corner time. See [measurement limitations](engineering/limitations.md).

## System architecture

```mermaid
flowchart LR
    A["Official classification"] --> B["Deciding laps"]
    C["FastF1 telemetry"] --> D["Quality & registration"]
    B --> D
    D --> E["Corner & repeatability analysis"]
    E --> F["Evidence qualification"]
    F --> G["Research results"]
```

**Stack:** Python, FastF1, NumPy, pandas, Matplotlib, pytest and Ruff. [Engineering architecture](engineering/architecture.md) · [Application source](web/README.md).

## Verification

[Python CI](https://github.com/seanthengineer/project-apex/actions/workflows/ci.yml) and [web CI](https://github.com/seanthengineer/project-apex/actions/workflows/web-ci.yml) show the current automated checks. A recorded Python 3.13 reference result from 10 December 2026 reported **1,086 passed**, 16 skipped, 3 expected failures, 61 warnings, and a clean Ruff check. This is a historical result, not the current test count. Automated tests verify numerical and software behaviour, not independent scientific validity.

## Quick start

Use Python 3.13 for the reference environment. From the repository root:

```bash
python -m pip install -e ".[dev]"
python -m pytest -q tests/test_time_delta.py
python scripts/m02b_synthetic_study.py
```

The synthetic study requires no live session download. See [reproducibility](engineering/reproducibility.md) for environment setup, full tests, figures and real-session procedures.

[Research index](research/README.md) · [Engineering documentation](engineering/README.md) · [Historical research record](docs/research/archive/README.md)

*Independent educational engineering research. Not affiliated with Formula 1, a racing team or a data provider.*

## Authorship, citation and licensing

Copyright © 2026 Sean Nathaniel Mutinda. All rights reserved.

APEX is proprietary. See [LICENSE](LICENSE) for the terms applicable to original copyrighted material, [NOTICE](NOTICE) for third-party acknowledgments, and [CITATION.cff](CITATION.cff) for research citation metadata. Citation does not grant permission to reuse copyrighted material. Third-party software, data and assets retain their respective rights and terms.
