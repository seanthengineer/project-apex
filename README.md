# PROJECT APEX

**An engineering investigation of decisive Formula One qualifying margins**

I developed Project APEX to examine the differences between qualifying laps that determine pole position and progression through Q1 and Q2. I use official classifications to identify the laps that count, then study braking, corner speed, throttle application, gear selection and the speed carried onto the following straight.

My central question is straightforward: **where do the two deciding laps differ, how consistently do those differences appear, and what can the available telemetry actually establish?**

APEX uses Python, FastF1, numerical methods and vehicle-dynamics principles. I distinguish directly observed telemetry from reconstructed track position, modeled elapsed time and possible explanations.

## Contents

| Explore | What I cover |
|---|---|
| [Research investigations](research/README.md) | Questions, methods, experiments, figures and findings |
| [Milestones](milestones/README.md) | How each investigation advances APEX |
| [Theoretical framework](research/theoretical-framework/README.md) | Physics, mathematics and measurement assumptions |
| [Engineering documentation](engineering/README.md) | Architecture, methodology, data and reproducibility |
| [Testing](tests/README.md) | What the tests verify and why |
| [Research limitations](engineering/limitations.md) | What the measurements can and cannot support |

## What I measure

The comparisons begin with the official Grand Prix qualifying classification, not the eventual starting grid.

| Comparison | Drivers | Deciding evidence |
|---|---|---|
| **A: Pole position** | Q3 first versus second | The official Q3 laps that established the two positions |
| **B: Q3 advancement** | Last driver advancing from Q2 versus first eliminated | Their deciding Q2 laps |
| **C: Q2 advancement** | Last driver advancing from Q1 versus first eliminated | Their deciding Q1 laps |

The advancement positions depend on the season's sporting rules and the number of entrants. I verify each segment separately and account for deleted laps, ties and interruptions.

For an identified lap pair, I examine the **approach, braking, minimum-speed region, throttle pickup, exit and subsequent straight**. Official lap and sector differences are measured outcomes. Local corner-time differences are estimates and remain unresolved unless measurement error permits a defensible result.

## Selected investigations

### The qualifying boundary

I first determine **which laps actually decided advancement or elimination**. At the Azerbaijan Grand Prix, official qualifying records identify three distinct battles, each from its own qualifying segment.

[![Ranked qualifying results for Q1, Q2 and Q3, with decisive qualifying positions highlighted.](docs/research/m03/figures/m03_03_classification_ladders.png)](docs/research/m03/figures/m03_03_classification_ladders.png)

*Qualifying classification by segment. The highlighted boundaries follow the applicable sporting format, not final-grid order.*

[Explore M03: Decisive qualifying battles](docs/research/m03/README.md)

### Corner entry, apex region and exit

I align the two selected laps to a shared circuit reference before comparing braking, throttle, speed and downstream behavior. I do not treat the reference line as either driver's measured racing line.

[![Baku speed comparison with both drivers on a common track reference and a speed-difference map.](docs/research/m04/figures/m04_01_speed_maps.png)](docs/research/m04/figures/m04_01_speed_maps.png)

*Observed speed on a common spatial reference, with differences shown around the circuit. Colors identify the compared drivers; they do not establish cause.*

[Explore M04: Corner-by-corner analysis](docs/research/m04/README.md)

### What persists across laps?

A fast or slow corner on one lap may not represent a recurring difference. I compare repeated qualifying laps and distinguish persistent separation from ordinary within-driver variation.

[![Multi-lap speed variation and repeatability around the Baku circuit.](docs/research/m05/figures/m05_02_repeatability_maps.png)](docs/research/m05/figures/m05_02_repeatability_maps.png)

*Repeated-lap speed evidence. The shared scale exposes both driver-to-driver differences and variation within each driver's laps.*

[Explore M05: Repeatability and downstream performance](docs/research/m05/README.md)

### How accurately can I locate a time difference?

Telemetry samples do not directly reveal the exact time each car passed every point on a circuit. I test the registration methods against official sector timing, including cases where an apparently plausible reconstruction is wrong.

[![Cross-circuit sector-duration errors and uncertainty diagnostics across the development circuit set.](docs/research/m06/figures/m06_08_cross_circuit.png)](docs/research/m06/figures/m06_08_cross_circuit.png)

*Cross-circuit reconstruction errors. Agreement at official timing lines is necessary, but it cannot independently validate the time spent in every corner.*

[Explore M06: Registration accuracy and resolving power](docs/research/m06/README.md)

## Scientific foundations

The study rests on longitudinal and lateral vehicle dynamics, tyre-force constraints, aerodynamic loads, kinematics, circuit geometry and measurement uncertainty. My [theoretical framework](research/theoretical-framework/README.md) explains how those principles inform the analysis and where public telemetry stops short of measuring the relevant physical state.

## Limitations

I cannot directly measure steering input, tyre forces, brake pressure, aerodynamic balance or energy deployment from standard public telemetry. A driver's observed speed also reflects the car, tyres and track conditions. A shared spatial reference carries alignment uncertainty, so **an accurate sector total does not prove an accurate corner-time estimate**.

I report these constraints explicitly rather than attribute a lap-time margin to driver skill or a single vehicle characteristic.

[Read the full limitations and claims policy](engineering/limitations.md)

## Reproduce the analysis

I provide the source code, documented procedures, test cases and preserved research outputs. Session telemetry may require a local FastF1 cache and source access. My [reproducibility guide](engineering/reproducibility.md) explains the environment and supported reproduction paths.

```bash
python -m pip install -e ".[dev]"
python -m pytest -q
python -m ruff check .
```

**Project APEX is independent educational engineering research. It is not affiliated with Formula 1, a racing team or a data provider.**
