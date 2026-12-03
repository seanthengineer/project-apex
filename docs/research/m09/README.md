# M09: Advanced corner performance analysis

**Six qualifying sessions, 18 qualifying battles, every corner measured in six phases under four registration methods, and nothing published above what its evidence supports.**

> **Status: owner-approved engineering release in `main`, development research not independently validated.** Real FastF1 telemetry (Formula 1 live-timing archive). Results are labelled by evidence level (Measured, Exploratory, Supported, Unavailable) under the [publication policy v2.0](../../../engineering/publication-policy.md). No corner-level time difference and no causal explanation is presented as a finding. A minimum-speed location is the lowest *sampled* speed, not a geometric apex. Brake is an on/off status and throttle is the pedal channel, not torque.
>
> Full report: [`report.md`](report.md). Protocol and amendments: [`protocol.md`](protocol.md). Panel ledger: [`dataset-ledger.md`](dataset-ledger.md). Tables: [`results/`](results/README.md).

## At a glance

- **Panel.** Six sessions in three regulation eras, chosen in advance from circuit metadata:
  - Mugello 2020;
  - Sakhir 2024;
  - Madrid 2026;
  - Marina Bay 2024;
  - Jeddah 2021;
  - Mexico City 2021.

  Mugello and Madrid are new venues for APEX. Sakhir counts as new as a *configuration* (the Grand Prix layout; only the Outer layout had been studied), not as a new venue.
- **Battles.** Pole, Q3 cut and Q2 cut in every session: 18 battles. All 18 are `limited`, mainly because no FIA classification document is registered for these sessions.
- **What resolves.** About a quarter of deciding-lap corner comparisons keep one direction under all four registration methods. They are mostly speeds and gears.
- **What repeats.** Across each pair's eligible laps (deciding laps included), 76 of 1,128 judged cohort contrasts separate, all speeds and gears. **No braking, lift, pickup or full-throttle location separates in any cohort.**
- **Hypotheses.** These are pre-registered associations:

  | Hypothesis | Verdict | Bound |
  |---|---|---|
  | H1 | PASS | the classes also differ strongly in difference size; the strata cannot separate the two |
  | H2 | PASS | brackets widen with speed, which accounts for part of it; the strata do not say how much |
  | H3 | NOT EVALUABLE | too few separated exits |

  Report section 6 gives the details.
- **Governance.** 638 traceable claims, none above *conditional*.
  - Four disclosed amendments. The last three were written after results were seen; A2 changed measurement statuses, A3 and A4 provenance only, and none changed a hypothesis item or verdict.
  - Independent technical review in three cycles plus an exceptional closure audit, none of which confirmed closure under the original criteria. Their findings and dispositions are kept in report section 9.1.
  - The bounded release review under publication policy v2.0 returned "REVISED M09 RELEASE: BLOCKED" before B1 and B2 were corrected. The owner accepted the corrected, tested release without another independent review, and I merged it into `main` in [PR #9](https://github.com/seanthengineer/project-apex/pull/9). The original review verdicts remain in report section 9.4.

## The figures

The showcase battle and zone were fixed by rule before any panel data existed (amendment A1.5): the pole battle of the first acquired session, Mugello 2020, and its zone with the largest reference speed drop, Z1 (San Donato). The deciding laps are HAM lap 10 (1:15.144) and BOT lap 8 (1:15.203), an official margin of 59 ms. Both drivers are Mercedes, so the colours are two shades of the team's live-timing colour with different line styles and markers.

### A. Where the two laps differ in speed, and where the alignment can tell

[![Two circuit maps of Mugello coloured by the speed difference between HAM and BOT, the second showing only stations where all four registration methods agree on a difference of at least 2 km/h, above a trace of the difference along the lap with its range over the methods](figures/m09_P1_2020_Tuscan_Grand_Prix_A_full_circuit.png)](figures/m09_P1_2020_Tuscan_Grand_Prix_A_full_circuit.png)

- **What it shows.**
  - *Left:* the speed difference HAM minus BOT under the primary registration (method D).
  - *Centre:* only display stations where all four methods give a speed for both laps and agree on a difference of at least 2 km/h in one direction (30 % of them).
  - *Below:* the difference along the lap, with the band spanning the four methods.
- **Uncertainty.** The maps are resampled on a display grid. They are descriptive, not gate-qualified measurements; Figure C gives the qualified values. The reference line is built from other teams' laps and is not a measured racing line.
- **Context.** Real telemetry, one lap per driver, development analysis.

### B. Synchronized telemetry of the deciding laps

[![Stacked traces against reference distance at Mugello: speed of both laps, speed difference with its method band, throttle, brake status and gear, with the six corner zones shaded](figures/m09_P1_2020_Tuscan_Grand_Prix_B_synchronized_telemetry.png)](figures/m09_P1_2020_Tuscan_Grand_Prix_B_synchronized_telemetry.png)

- **What it shows.** Speed, the speed difference, throttle, brake status and gear for both deciding laps on the shared reference distance (method D), with zones Z1 to Z6.
- **Uncertainty.** Lines break wherever samples were removed or two samples are more than 0.6 s apart; nothing is drawn across unobserved data. The difference band shows how much the registration matters.
- **Context.** Brake is an on/off status, so its trace shows when, not how hard.

### C. Corner-phase anatomy of Z1

[![Z1 at Mugello: speed, throttle and brake through the zone, every event located as a sampling bracket under each of the four registration methods, and a list of every A-minus-B comparison with its evidence level and alignment outcome](figures/m09_P1_2020_Tuscan_Grand_Prix_C_corner_anatomy_Z1.png)](figures/m09_P1_2020_Tuscan_Grand_Prix_C_corner_anatomy_Z1.png)

- **What it shows.**
  - *Lower panel:* every event (lift, brake on, deceleration onset, minimum-speed location, pickup, full throttle) drawn as its sampling bracket under each method. The event happened somewhere inside the bar.
  - *Right:* every comparison of the zone with its evidence level.
- **Measured differences.** All four methods agree on the direction and the evidence gate makes the comparison at least conditional. Three of 13 qualify:

  | Quantity | A minus B | Envelope over every method's sampling bracket |
  |---|---|---|
  | minimum sampled speed | +7.0 km/h (difference of the sampled minima) | [+7.0, +7.6] |
  | full-throttle point | +26.5 m | [+12.4, +39.0] |
  | exit speed | −3.9 km/h | [−3.9, −3.2] |

- **What is not resolved.**
  - Nine comparisons are Measured with no resolved difference. These include the braking, lift and deceleration onsets, whose brackets overlap, so no braking-point difference is stated.
  - The zone-end speed is Exploratory: all four methods put BOT higher (−2.9 to −1.3 km/h), but the difference exceeds the 2 km/h resolution under method B only.
- **Uncertainty.** The envelope spans every method's sampling bracket, so it combines sampling and registration sensitivity; it is not a statistical interval. Bars that differ between methods show registration uncertainty, not a different driving event. One lap pair is not repeatable behaviour.

### D. From corner exit onto the following straight

[![Four panels for Mugello zones Z3 to Z6: speed from the reference exit to up to 400 m downstream for every eligible lap of HAM and BOT, deciding laps thick, with markers in the higher driver's colour where the two drivers' laps separate: HAM circles at the Z4 exit and Z4 +50 m, a BOT square at the Z5 exit](figures/m09_P1_2020_Tuscan_Grand_Prix_D_exit_to_straight.png)](figures/m09_P1_2020_Tuscan_Grand_Prix_D_exit_to_straight.png)

- **What it shows.**
  - Speed at the reference exit and at +50 to +400 m, for every eligible lap of both drivers in this one session (HAM 4, BOT 3) and the deciding laps.
  - A filled marker shows a station where all the laps of one driver lie beyond all the laps of the other under every method. HAM's laps are higher at the Z4 exit and at Z4 +50 m; BOT's laps are higher at the Z5 exit.
  - **These are Exploratory observations.** They repeat within one session, but the downstream station reads were not passed through the evidence gate (they are H3 inputs and descriptive profiles). At the exit station itself (+0 m) the same separations at Z4 and Z5 also appear in Figure E, where the gated exit-speed contrast is Supported.
  - Each straight is classified by the M05 profile rule (unresolved, fades).
- **Uncertainty.** One session: laps share runs, tyre sets and session time, so a separation is a descriptive repeat, not a p-value. Lines only join discrete station reads. A higher downstream speed is an observation, not evidence that the corner exit produced it.

### E. Repeated laps: which differences hold across the drivers' eligible laps

[![Grid of 13 corner measures by six zones at Mugello; five cells are coloured where every lap of one driver lies beyond every lap of the other under all four methods, the rest grey or not judged](figures/m09_P1_2020_Tuscan_Grand_Prix_E_repeated_laps.png)](figures/m09_P1_2020_Tuscan_Grand_Prix_E_repeated_laps.png)

- **What it shows.** The eligible laps of HAM (4) and BOT (3) compared with the M05 rule, using every lap that has a usable value. A cell that uses fewer laps shows the count, A v B: for example the Z6 entry gear uses HAM 4 v BOT 2, because one of BOT's laps has no usable gear read there. Five contrasts separate, each conditional, and only these take a driver's colour. They are Supported under policy v2.0: they meet the repeatability rule, within this one session.
  - the Z1 minimum speed;
  - the exit speeds at Z2, Z4 and Z5;
  - the Z6 entry gear.

  Locations never separate.
- **Uncertainty.** Laps share runs, tyre sets and session time, so separation is a descriptive repeat, not a p-value. Each contrast is at most conditional (one session).

### F. Measurement integrity across the panel

[![Panel-wide bars of measurement eligibility by session and use, the target-lap position check for every analysed lap, and the share of registration disagreement against local event speed per session](figures/m09_F_measurement_integrity.png)](figures/m09_F_measurement_integrity.png)

- **What it shows.**
  - *Top:* the eligibility of every measured or unsupported per-lap corner measurement by session (P1 to P6) and use. Absent and model-derived rows are not drawn; they are counted in `results/evidence_counts.csv`.
    - Locations are never *supported*, only conditional or below.
    - Speeds, minimum speeds and gears are mostly supported.
  - *Bottom left:* all 115 analysed laps pass the label-free target-lap position check.
  - *Bottom right:* the H2 items. The share of events whose four registrations disagree beyond their sampling brackets falls steeply with local speed in every session.
- **Uncertainty.** The target-lap check has incomplete sensitivity (M08A), so a pass keeps locations conditional. The disagreement share falls with speed partly because brackets widen with speed.

### G. Cross-circuit overview: what each session supports

[![Bars for all 18 battles showing deciding-lap comparisons by alignment outcome and the cohort outcome, beside the three hypotheses with their 95 % cluster-bootstrap intervals](figures/m09_G_cross_circuit.png)](figures/m09_G_cross_circuit.png)

- **What it shows.**
  - *Left:* every battle with its M07 status (all `limited`), its compared deciding-lap quantities by alignment outcome, and its cohort outcome. The 367 quantities that are not compared are omitted: 300 model-derived quantities with no evidence use, and 67 event locations where the event is absent on at least one lap. The alignment outcomes are robust, alignment-sensitive, within resolution, reversed and unsupported. An alignment outcome is not an eligibility.
  - *Right:* H1 and H2 with their 95 % cluster-bootstrap intervals, both above zero. H3 has no interval because it could not be evaluated.
- **Uncertainty.** H1 clusters are 11 battles and H2 and H3 clusters are 6 sessions, so the intervals are wide relative to a single-session result. Both PASS verdicts should be read with the descriptive strata in report section 6.

## Methods and results

| Topic | Where |
|---|---|
| Research question, phases and hypotheses | [`report.md` sections 1 and 6](report.md), [`protocol.md` section A](protocol.md) |
| Dataset selection, freeze chronology, Bahrain as a configuration | [`report.md` section 2](report.md), [`dataset-ledger.md`](dataset-ledger.md) |
| Measurement chain, evidence gate, amendments A1 to A4 | [`report.md` section 3](report.md), [`protocol.md` sections B to D, H](protocol.md) |
| Evidence counts (every row, withheld included) | [`results/evidence_counts.csv`](results/evidence_counts.csv) |
| H1 and H2 strata | [`results/h1_strata.csv`](results/h1_strata.csv), [`results/h2_strata.csv`](results/h2_strata.csv) |
| Hypothesis verdicts and items | [`results/hypotheses.json`](results/hypotheses.json), [`results/h1_items.csv`](results/h1_items.csv), [`h2_items.csv`](results/h2_items.csv), [`h3_items.csv`](results/h3_items.csv) |
| Claims | [`results/claims.json`](results/claims.json) |
| Session manifests (G.2) | `results/sessions/<session>/manifest.json` |
| Limitations, alternative explanations, review dispositions, completion criteria F.1 to F.12 | [`report.md` sections 7 to 9](report.md) |
| Stage record | [`progress.md`](progress.md) |
