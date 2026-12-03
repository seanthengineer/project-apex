# M09: Advanced corner performance analysis

## Question

Earlier chapters compared single corners on one or two sessions. **Across several sessions, eras and circuit types, what can braking, corner speed, throttle and gear reliably say about the qualifying battles that decided pole and the knockout cuts?**

## What I built

- **A corner-phase backend** (`src/apex/corner_analysis/`). Every corner zone of every analysed lap is measured in six phases: approach, braking and deceleration onset, minimum speed, throttle pickup, full-throttle recovery and exit, plus the following straight.
  - Each quantity is read under four registration methods, so the result shows how much the alignment matters.
  - An event is a sampling bracket (it happened between two retained samples). Frozen car-feed frames are removed and never bridged.
- **An evidence gate.** Every measurement is checked: car-feed continuity, agreement between registration methods, and the lap's own position integrity (M08A). Its eligibility can only be restricted, never raised.
- **Repeated-lap cohorts.** Each pair's eligible laps in the session are compared with the M05 rule. A contrast separates when every lap of one driver lies beyond every lap of the other under all four methods.
- **A frozen protocol and a prospective panel.** The protocol and three pre-registered hypotheses were frozen before the panel was acquired, in a fixed order. The panel has six qualifying sessions and 18 battles: Mugello 2020, Sakhir 2024, Madrid 2026, Marina Bay 2024, Jeddah 2021 and Mexico City 2021.

## What the evidence shows

**Showcase: Mugello 2020 pole battle, HAM lap 10 against BOT lap 8 (official margin 59 ms), at Z1 (San Donato).** The zone was fixed by rule before any panel data existed.

[![Corner-phase anatomy of Mugello Z1: speed, throttle and brake, every event as a sampling bracket under four registration methods, and every comparison with its evidence level](../../docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_C_corner_anatomy_Z1.png)](../../docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_C_corner_anatomy_Z1.png)

*Real telemetry, one lap per driver, development analysis. Measured: HAM's minimum sampled speed is 7.0 km/h higher, and BOT's speed at the reference exit is 3.9 km/h higher. The braking, lift and deceleration onsets are not resolved: their brackets overlap within −25.8 to +15.0 m. Ranges are envelopes over every method's sampling bracket, not statistical intervals.*

[![Repeated laps at Mugello: a grid of corner measures by zone, five cells coloured where every lap of one driver lies beyond every lap of the other](../../docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_E_repeated_laps.png)](../../docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_E_repeated_laps.png)

*Supported within this one session (HAM 4 laps, BOT 3): the Z1 minimum speed, the exit speeds at Z2, Z4 and Z5, and the Z6 entry gear. Laps share runs, tyre sets and session time, so a separation is a descriptive repeat, not a p-value.*

[![Speed from the corner exit onto the following straight at Mugello Z3 to Z6 for every eligible lap, with markers where the laps separate](../../docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_D_exit_to_straight.png)](../../docs/research/m09/figures/m09_P1_2020_Tuscan_Grand_Prix_D_exit_to_straight.png)

*Exploratory: HAM's laps are higher at the Z4 exit and 50 m after it; BOT's laps are higher at the Z5 exit. A higher downstream speed is an observation, not evidence that the corner exit caused it.*

**Across the panel:**
- **About a quarter of deciding-lap comparisons resolve.** 559 of 2,250 keep one direction under all four methods: 396 speeds, 107 event locations and 56 gears.
- **Repeats are speeds and gears.** 76 of 1,128 judged cohort contrasts separate. No braking, lift, pickup or full-throttle location separates in any cohort of any session.
- **Pre-registered hypotheses** (associations on this development panel, 95 % cluster-bootstrap intervals):

  | Hypothesis | Verdict | Difference in proportions |
  |---|---|---|
  | H1: robust deciding-lap differences repeat more often | PASS | +0.208 [+0.132, +0.275] |
  | H2: methods disagree beyond their brackets more often at low speed | PASS | +0.344 [+0.231, +0.430] |
  | H3: a separated exit speed is followed by a +200 m separation in the same direction | NOT EVALUABLE | 3 against 47 items (20 each needed) |

  H1's classes also differ in difference size, and H2 is partly structural, because brackets widen with speed. The report gives the strata.

## What may be presented

Results carry an evidence level under the [publication policy v2.0](../../engineering/publication-policy.md):

| Level | M09 examples |
|---|---|
| Measured | deciding-lap speed and gear differences that hold under all four methods; "no resolved difference" for braking points |
| Supported | separations that repeat across one session's eligible laps; H1 and H2 as associations |
| Exploratory | differences that hold under some registration methods only; downstream separations |
| Unavailable | corner and zone time allocations; disqualified measurements; comparisons with no paired value under any method; H3 |

Uncertainty is measurement-specific ([specification](../../engineering/measurement-uncertainty.md)). No corner-time gain and no causal explanation is presented as a finding. A minimum-speed location is the lowest sampled speed, not a geometric apex.

## Status

- **Development research, not independently validated.** All 18 battles are `limited`, mainly because no FIA classification document is registered for these sessions.
- **Panel coverage.** It meets its composition criterion only under the configuration definition frozen in the ledger: Sakhir counts as a new configuration, not a new venue.
- **Release.** I merged M09 into `main` as an owner-approved engineering release under policy v2.0 ([PR #9](https://github.com/seanthengineer/project-apex/pull/9), 3 December 2026). The bounded release review returned **"REVISED M09 RELEASE: BLOCKED"** before the B1 and B2 corrections. I accepted those tested corrections without another independent review. The earlier reviews did not confirm closure under the original criteria. I preserve that history in the [report](../../docs/research/m09/report.md), sections 9.1 to 9.4; the merge is not independent scientific validation.
- **R0 retired.** The provider timing-label question is retired unresolved ([record](../../docs/research/archive/r0-retired.md)). It does not reach the single-lap speed, braking, throttle and gear observations. It reaches comparisons only indirectly, through lap eligibility and the circuit reference, and that is already covered by the conditional ceiling.

## Further evidence

- [M09 gallery](../../docs/research/m09/README.md): all seven figures with captions.
- [Full report](../../docs/research/m09/report.md).
- [Frozen protocol](../../docs/research/m09/protocol.md) and [panel ledger](../../docs/research/m09/dataset-ledger.md).
- [Result tables](../../docs/research/m09/results/README.md).
