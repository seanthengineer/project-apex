# PROJECT APEX

**Decisive Qualifying Margins: physics-informed analysis of the Formula 1 qualifying battles that decide pole and elimination | Python · FastF1 · numerical methods**

> **Research-stage engineering project.**
> - **Established:** real FastF1 acquisition, exploratory visualisation, and a completed, tested alignment research milestone ([M02b](docs/research/m02b/README.md)).
> - **Completed (M03):** qualifying battle discovery ([M03](docs/research/m03/README.md)) is implemented, published in commit [`5ac2816`](https://github.com/seanthengineer/project-apex/commit/5ac28164969dadc65b86a3085d0b3b9ade5ca777), and [GitHub CI passed](https://github.com/seanthengineer/project-apex/actions/runs/43217633192). Baku integration tests ran locally; cache-dependent tests skip in CI.
> - **Completed (M04):** a two-driver corner atlas for the Baku 2026 pole laps, with a reusable corner-analysis package and a supplemental second battle ([M04](docs/research/m04/README.md)). Development data only; not independently validated.
> - **Completed (M05):** repeated-lap corner analysis for the Baku 2026 pole pair: 8 Russell and 7 Leclerc laps, a pre-specified protocol, within- against between-driver variation, exit-to-straight profiles, and a scientific review with documented corrections ([M05](docs/research/m05/README.md)). Development data only; not independently validated.
>   - **Corrected 26 Nov 2026 after an independent audit; the correction was approved and merged via PR #1, followed by documentation cleanup in PR #2** ([record](docs/research/m05/correction-2026-11-26.md)).
> - **Completed (M06, latest):** cross-circuit registration accuracy on 12 circuits: how well APEX can rebuild elapsed time between official timing lines ([M06](docs/research/m06/README.md)). Development-only; **independent validation blocked for a documented scientific reason** (an unresolved data-leakage question).
> - **Engineering process:** a permanent [Claude × Codex protocol](docs/agent-collaboration.md). Claude Code implements; OpenAI Codex independently reviews plans, code, statistics and documentation; the owner approves.
> - **Not yet validated:** spatially aligned corner-time estimates and the proposed Corner Influence Model.
> - **Claimed:** no performance findings.

## Featured research · M06: Cross-Circuit Registration Accuracy

M06 asks how accurately APEX can rebuild **elapsed time between official timing lines** from FastF1 telemetry, on 12 different circuits. I hide the official S1 and S2 times, predict the S1→S2 sector duration from telemetry plus the lap's start and finish times, and score the prediction against the official sector time.
- **The plain trajectory (K0) beats the project's published Method D:** 61.5 against 91.1 ms circuit-weighted RMS, better on 10 of 12 circuits. Much of the gap comes from D failing when its timing anchor falls outside the cleaned telemetry; on laps where both work, the difference is 7.8 ms.
- **On development circuits, sector-duration errors exceed the implied 17.68 ms RMS reference for the proposed 50 ms two-lap benchmark.** The formal benchmark was not evaluated because independent validation was blocked; these results cannot establish corner-level timing accuracy.
- **Independent validation was not opened.** An independent review found an untested way in which the provider's sector timing could reach the prediction.

[![M06-08 cross-circuit result: per-circuit S1-to-S2 duration RMS for K0 and frozen D on 12 circuits with D's failures marked, the circuit-weighted difference with a circuit-bootstrap confidence interval, and uncertainty-band coverage per circuit.](docs/research/m06/figures/m06_08_cross_circuit.png)](docs/research/m06/figures/m06_08_cross_circuit.png)

*Figure M06-08. Real FastF1 telemetry, development data, 12 qualifying sessions, 1,746 laps. K0 is better than D on 10 of 12 circuits. The largest gaps are where D fails operationally (marked), and K0 is worse at Marina Bay. Not independently validated.*

[![M06-11 Suzuka 2025 deciding laps, Verstappen lap 16 against Norris lap 14: speed, throttle, brake and gear against reconstructed station with the S1-to-S2 sector shaded, and the official and reconstructed sector times with their uncertainty.](docs/research/m06/figures/m06_11_driver_comparison.png)](docs/research/m06/figures/m06_11_driver_comparison.png)

*Figure M06-11. The 2025 Suzuka pole laps. The official S1→S2 difference is 54 ms; the reconstruction's uncertainty for a two-lap difference is about ±116 ms, so the sector difference is not resolved. Real telemetry, development data.*

[![M06-18 synthetic demonstration on a real Suzuka speed profile: a one-metre position error that is zero at both timing lines produces minus 24 and plus 49 millisecond errors at two corners but zero error over the whole sector.](docs/research/m06/figures/m06_18_sector_vs_corner.png)](docs/research/m06/figures/m06_18_sector_vs_corner.png)

*Figure M06-18 (synthetic). Why a correct sector time cannot prove correct corner times: an error that cancels between two timing lines is invisible to every sector-based test.*

**[M06 overview and 19-figure gallery](docs/research/m06/README.md)** · **[Technical report](docs/research/m06/report.md)** · **[Approved proposal](docs/research/m06/proposal.md)** · Code: [`src/apex/validation/`](src/apex/validation/)

## Featured research · M05: Corner Dynamics and Repeatability

**A single lap pair can mislead. Which corner differences between two drivers survive across *repeated* qualifying laps, and can any of them be turned into lap time?**

M05 takes **every eligible push lap** of George Russell (Mercedes, 8 laps) and Charles Leclerc (Ferrari, 7 laps) in 2026 Azerbaijan GP qualifying.
- **Rules fixed in advance.** Inclusion rules and statistical criteria were set in a protocol before any corner data was computed.
- **One lap is one observation.** A difference counts only if every lap of one driver lies beyond every lap of the other, under all four alignment methods.
- **Five stages.** Each corner is followed from entry through braking, minimum speed and exit to the following straight, and then to lap time.

[![M05-02 Baku repeatability maps: Russell's and Leclerc's lap-to-lap speed spread on one shared scale, largest in braking zones and exits, and a third map coloured Mercedes teal or Ferrari red only where every supported lap of one driver is faster than every supported lap of the other under all four alignment methods.](docs/research/m05/figures/m05_02_repeatability_maps.png)](docs/research/m05/figures/m05_02_repeatability_maps.png)

*Figure M05-02. Real FastF1 telemetry from 15 laps, 2026 Azerbaijan GP qualifying. Left: how much each driver's own speed varies from lap to lap at every point of the circuit. Right: where the two drivers' laps separate completely, about 15 % of the lap. Elsewhere the difference between the drivers is within their own lap-to-lap variation. Click for full resolution.*

[![M05-06 corner exit to the following straight for T2, T11-T12 and T16: every lap's speed against distance after the corner exit, the median speed difference with a within-driver band and markers filled where the laps separate, removed frozen-feed samples marked, and exit speed against later speed for each lap.](docs/research/m05/figures/m05_06_exit_to_straight.png)](docs/research/m05/figures/m05_06_exit_to_straight.png)

*Figure M05-06. From corner exit to the following straight, lap by lap. No exit-speed difference separates the drivers at the exits themselves. After T16 Russell is faster on every lap 400 m later, including his slowest exit: the gap emerges between the exit and +400 m. After T11–T12 the result is unresolved: Russell's car feed is frozen just after the exit, and at +200 m the laps do not separate under all four alignment methods (corrected 26 Nov 2026).*

[![M05-07 integrated summary: a verdict matrix of sixteen corner descriptors by ten zones coloured where differences exceed within-driver variation, exact official sector times for every lap, model zone-time differences against a 104 ms bound with all ten zones unresolved, registration error at the official timing lines by method and driver, and a five-objective summary.](docs/research/m05/figures/m05_07_integrated_summary.png)](docs/research/m05/figures/m05_07_integrated_summary.png)

*Figure M05-07. The five objectives together: what repeats, what differs, and what lap time can and cannot show.*

**What persists across laps** (11 of 156 corner contrasts; each keeps its sign in every qualifying segment where it can be tested):
- **Lap start:** Leclerc carries about 10 km/h more into T1.
- **The ends of the runs into T2 and T15:** Russell is 8–11 km/h faster.
- **T15:** Russell's highest sampled speed before deceleration is 9 km/h higher. The minimum speeds overlap.
- **T16 gear and engine speed:** Russell takes T16 in **3rd gear on all 8 laps**, about 1,900 rpm lower than Leclerc in **2nd on all 7**. Ferrari team-mate Hamilton also uses 2nd. The pattern is consistent with several explanations under the 2026 power-unit rules (traction, engine operating point, energy management) that this data cannot distinguish; battery state is not observed.

**What does not persist:**
- **Minimum speeds:** the T16 and T5–T6 minimum-speed gaps seen on the pole laps in M04 came from unusual laps.
- **Braking and exit events:** no braking point or throttle point separates the drivers in any corner.

**What remains unresolved:**
- **Corner-level time allocation:** all ten zones are unresolved.
- **Sectors:** exact official sector times favour Russell in S2 and S3 in every segment, but the laps overlap.
- **Why:** alignment errors differ between the drivers, so averaging more laps does not remove them.

**Corrected in review (15 Nov):**
- the chance calibration;
- the tyre description;
- two telemetry artefacts, where frozen car-feed frames had produced a false "brake application" and a false speed reversal.

**Corrected after an independent audit (26 Nov, [record](docs/research/m05/correction-2026-11-26.md)):**
- **Registration.** It now uses laps with frozen samples removed, and no speed is interpolated across removed data.
- **T11–T12.** "Russell faster on every lap at +200 m" no longer holds under all four methods, so T11–T12 is unresolved.
- **The permutation calculation** is now described as a descriptive relabelling reference. It does **not** rule out lap-to-lap variation, because laps share runs and tyre sets.

The 15 Nov version is [archived unchanged](docs/research/m05/archive/2026-11-15-original/README.md).

*Status: development milestone; the 26 Nov correction was approved and merged. Real telemetry from one session, **not independently validated**. The 11 separations repeat in every qualifying segment. That is descriptive evidence: it separates neither driver from car nor any context. No driver ranking or causal claim.*

**[M05 research gallery (all seven figures)](docs/research/m05/README.md)** · **[Technical report](docs/research/m05/report.md)** · **[Pre-specified protocol and change record](docs/research/m05/protocol.md)** · **[Correction record (26 Nov)](docs/research/m05/correction-2026-11-26.md)** · Code: [`src/apex/repeatability/`](src/apex/repeatability/)

## Featured research · M04: Two-Driver Corner Atlas

**Where, corner by corner, do two pole-deciding qualifying laps actually differ, and how much of that can the data honestly resolve?**

M04 places George Russell's pole lap (Mercedes, Q3 lap 25, 1:42.526) and Charles Leclerc's second-placed lap (Ferrari, Q3 lap 22, 1:43.363) from the 2026 Azerbaijan Grand Prix on **one shared reference line of the Baku circuit**. The line is built only from other teams' laps. Every braking zone, minimum speed, throttle pickup and following straight is then compared on that common coordinate. The 837 ms gap is split exactly by the official sectors; what happens *between* the timing lines is tested against four alignment methods, not assumed.

[![M04-01 Baku speed comparison: two circuit maps on one shared violet speed scale for Russell (Mercedes teal heading) and Leclerc (Ferrari red heading), with turns T1 to T20 and the measured 4 Hz samples as dots, and a separate map of the speed difference, teal where Russell is faster and red where Leclerc is faster.](docs/research/m04/figures/m04_01_speed_maps.png)](docs/research/m04/figures/m04_01_speed_maps.png)

*Figure M04-01. Real FastF1 telemetry, 2026 Azerbaijan GP qualifying. Measured speed on one shared reference line (left, one speed scale for both drivers) and the derived speed difference at the same point (right). The maps show the shared reference line, **not racing lines**. Click for full resolution.*

[![M04-04 corner deep dive: four columns for zones Z3 (T3, heaviest braking), Z6 (T7, slowest corner), Z8 (T11-T12, median-speed corner) and Z10 (T16, longest following straight), each with a locator map, speed through approach, entry, exit and straight phases, throttle, sampling brackets for final brake on, throttle pickup and full throttle, and gear, for Russell (teal circles) and Leclerc (red squares).](docs/research/m04/figures/m04_04_corner_deep_dive.png)](docs/research/m04/figures/m04_04_corner_deep_dive.png)

*Figure M04-04. Four zones chosen in advance from the reference speed profile, not from where the drivers differ. Each braking or throttle transition is drawn as a bracket from the last sample before it to the first after it, because ~4 Hz telemetry cannot pin it more precisely.*

**What the telemetry shows (observed):**
- **Lap start:** Leclerc is 11–15 km/h faster on the run to T1, with Russell still in 7th gear where Leclerc is in 8th.
- **T14 into T15:** Russell is 10–12 km/h faster, and about 4 km/h faster on average along the final straight.
- **Minimum speeds:** Russell is +9 km/h through T16 (125 vs 116 km/h) and +5 at T4; Leclerc is +6 through T5–T6.
- **T11–T12:** the two laps use different brake-application patterns. Russell's minimum is 7–16 m later and his full throttle 20–25 m later.
- *Later context:* M05 found that the T16 and T5–T6 minimum-speed gaps on these two laps fall within each driver's lap-to-lap variation; see [M05](docs/research/m05/README.md).

**What the timing can and cannot resolve:**
- **Exact:** the 837 ms and its sector split (−70 / −414 / −353 ms).
- **Unresolved:** 9 of 10 corner-zone time allocations. A station error δσ shifts a passing time by δσ / v, so at a 90 km/h corner every metre of uncertainty is worth 40 ms, and the four alignment methods disagree by up to 10–23 m there.
- **Indicative:** the one remaining zone, T16 plus the straight, largely overlaps the exact sector 3 anyway.
- **Not separable:** only 7 of 70 braking and throttle comparisons have separable brackets.
- **Not inferred:** observable behaviour is reported, but no corner is shown to have decided the result, and nothing is attributed to driver skill alone.

| [![M04-06 timing limits: exact official sector split, registration error and held-out error by method, cumulative time difference along the lap for four alignment methods, the time cost of station uncertainty, and per-zone allocations marked unresolved or indicative.](docs/research/m04/figures/m04_06_timing_limits.png)](docs/research/m04/figures/m04_06_timing_limits.png) | [![M04-03 full-lap telemetry overlay: speed, speed difference, throttle, brake on/off, gear and alignment-method spread for Russell and Leclerc against distance along the shared reference line, with zones Z1 to Z10 shaded.](docs/research/m04/figures/m04_03_full_lap_overlay.png)](docs/research/m04/figures/m04_03_full_lap_overlay.png) |
|---|---|
| **M04-06 · Timing limits.** Exact official sectors against model-dependent local estimates, with each zone's status. | **M04-03 · Full-lap overlay.** Speed, Δv, throttle, brake, gear and alignment sensitivity along the lap. |

**Also in M04:**
- **Negative finding:** at withheld Baku timing lines, Method D's Suzuka advantage does not replicate (single-lap error SD 57 ms against 50 ms for C and E-path; unresolved).
- **Data quality:** stale repeated values in the FastF1 car feed are detected and excluded by explicit rules (131 of 373 session laps contain them).
- **Reference length:** the shared line is 5,960.5 m against a published 6,003 m centreline length. The cars' speed-integrated distance agrees with the line. A centreline-versus-driven-line difference is the working **hypothesis**, and it does not affect any comparison.
- **Reusable system:** the same code runs on M03's Q2-cut battle, **Lawson vs Bortoleto**. That supplemental set carries a prominent **yellow-flag warning**: Lawson's lap passed yellow-flagged sectors, so it is not a condition-equivalent comparison.

*Status: completed development milestone. Real telemetry from one development session, **not independently validated**. No driver ranking or causal claim.*

**[M04 research gallery (all seven figures)](docs/research/m04/README.md)** · **[Technical report](docs/research/m04/report.md)** · **[Supplemental: Lawson vs Bortoleto](docs/research/m04/supplemental/c-law-bor/README.md)** · Code: [`src/apex/corners/`](src/apex/corners/)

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
- **Status:** reviewed, committed and CI-verified (12 Nov 2026). Claude reported 167 passing local tests; the GitHub workflow passed lint and cache-free tests, with three Baku cache-dependent tests skipped.
- **Not claimed:** where on the lap any margin arose.

**[M03 gallery and overview](docs/research/m03/README.md)** · **[Full research report](docs/research/m03/report.md)**

## Research chapter M04: two-driver corner atlas

M04 is the featured research chapter at the [top of this page](#featured-research--m04-two-driver-corner-atlas). It places the Baku 2026 pole laps on a shared reference line, compares braking, minimum speed, throttle and gear corner by corner, and shows that corner-level time allocation remains largely unresolved.

**[M04 gallery and overview](docs/research/m04/README.md)** · **[Full research report](docs/research/m04/report.md)** · **[Supplemental: Lawson vs Bortoleto](docs/research/m04/supplemental/c-law-bor/README.md)**

## Research chapter M05: corner dynamics and repeatability

M05 is the featured research chapter at the [top of this page](#featured-research--m05-corner-dynamics-and-repeatability). It repeats the corner analysis across 15 qualifying laps and separates behaviour that repeats from behaviour that does not. Corner-level time allocation remains unresolved.

**[M05 gallery and overview](docs/research/m05/README.md)** · **[Full research report](docs/research/m05/report.md)**

## Research chapter M06: cross-circuit registration accuracy

M06 is the featured research chapter at the [top of this page](#featured-research--m06-cross-circuit-registration-accuracy). It measures how well telemetry reconstructs official sector durations on 12 circuits. It records D's failure modes, anchor-clock sensitivity and uncertainty calibration, and documents why independent validation remains blocked.

**[M06 gallery and overview](docs/research/m06/README.md)** · **[Full research report](docs/research/m06/report.md)**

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
| M04 corner atlas | **Completed development milestone (14 Nov 2026):** [`src/apex/corners/`](src/apex/corners/) with 55 M04 tests (222 total, passing locally); seven figures for RUS vs LEC, Baku 2026 [documented](docs/research/m04/README.md), plus a supplemental LAW vs BOR set with yellow-flag context. Two session tests require the local telemetry cache. **Corner-level time allocation mostly unresolved; no causal or ranking claims** |
| M05 repeatability | **Completed development milestone (15 Nov 2026):** [`src/apex/repeatability/`](src/apex/repeatability/) with a pre-specified protocol and 39 new tests; seven figures [documented](docs/research/m05/README.md). Frozen car-feed frames removed by an explicit rule. **Corrected on 26 Nov 2026 after an independent Codex audit; correction merged in PR #1, with documentation cleanup in PR #2** ([record](docs/research/m05/correction-2026-11-26.md)): registration from cleaned laps, gap-aware descriptors, a descriptive relabelling reference, and 42 new tests. **Corner-level time allocation unresolved; no causal or ranking claims** |
| M06 cross-circuit accuracy | **Completed development milestone (27 Nov 2026), 12 circuits:** [`src/apex/validation/`](src/apex/validation/) with a leakage-aware scoring harness, nested leave-one-circuit-out G2 (passed), and 19 figures [documented](docs/research/m06/README.md). K0 beats frozen D (61.5 vs 91.1 ms RMS) but is sensitive to anchor-clock offsets. **Independent validation blocked** (leakage question R0 unresolved after independent review); **no corner-level claims** |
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
| [**Claude × Codex engineering protocol**](docs/agent-collaboration.md) | How work is implemented (Claude Code), independently reviewed (OpenAI Codex) and approved (owner) |
| [Research question and hypotheses](docs/research-questions.md) | Decisive Qualifying Margins question, battle categories, retained earlier hypotheses |
| [Methodology](docs/methodology.md) | Processing design, units and comparisons |
| [Data dictionary](docs/data-dictionary.md) | Available, derived and unavailable signals |
| [Architecture](docs/architecture.md) | Component boundaries and planned flow |
| [Corner Influence Model specification](docs/corner-influence-model.md) | Proposed model and acceptance criteria |
| [Validation protocol](docs/validation.md) | Verification and uncertainty requirements |
| [**M02b research chapter**](docs/research/m02b/README.md) | Method E alignment: mathematics, code, tests, synthetic and Suzuka evidence, negative results |
| [**M03 research chapter**](docs/research/m03/README.md) | Battle discovery: independent segment ranking, lap validity evidence, Baku 2026 battles |
| [**M04 research chapter**](docs/research/m04/README.md) | Two-driver corner atlas: shared circuit reference, corner zones, bracketed braking/throttle events, official vs model timing; supplemental Lawson vs Bortoleto |
| [**M05 research chapter**](docs/research/m05/README.md) | Repeated-lap corner analysis: eligibility protocol, within- vs between-driver variation, exit-to-straight profiles, T16 gear and RPM, data-quality corrections |
| [**M06 research chapter**](docs/research/m06/README.md) | Cross-circuit registration accuracy: 12 circuits, sector-duration benchmark, failure accounting, offset and leakage tests, uncertainty calibration, 19-figure gallery |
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
7. [x] Develop operational corner boundaries and observable behaviour descriptors. M04 implements them for single lap pairs in Baku 2026; multi-lap validation remains future work.
8. [ ] Analyse selected battles section by section with resolved uncertainty, against simpler baselines
9. [ ] Benchmark, implement and test a distinct Corner Influence Model if supported
10. [ ] Publish repeatable analyses, visualisations and an evidence-backed technical report

*M06 measured cross-circuit reconstruction accuracy on 12 development circuits (item 5, development part); the independent part of item 5 remains open because M06 validation is blocked.* *M03 single-session battle discovery, the M04 corner atlas (item 7, first version) and the M05 repeated-lap analysis are complete. Cross-session ranking and items 5 and 8–10 remain planned and need separate authorization.*

### Approved execution order after M06 (27 November 2026)

This is a qualifying-only project about **decisive boundaries**, not unrestricted comparisons across the full grid. The three primary battles remain pole (Q3 P1 vs P2), Q3 advancement (last advancing vs first eliminated in Q2), and Q2 advancement (last advancing vs first eliminated in Q1). Positions must follow the regulations and classified field size for the session, not fixed P15/P16 assumptions. Additional near-pole comparisons such as P2 vs P3 require an explicit, documented supplemental selection rule. D-009 and the completed M01–M06 studies remain unchanged.

| Milestone | Goal | Status |
| --- | --- | --- |
| **M07: Multi-Season Qualifying Comparison Backend** | Run battle discovery, exact deciding-lap identification, corner descriptors, data-quality checks and reproducible graphs/reports across supported years, events and qualifying sessions without modifying source code for each case. Keep interface work out of scope. | **Direction approved; design and implementation not yet started** |
| **M08: Timing Integrity and Independent Validation** | Investigate the unresolved provider-label and timing-boundary issues raised by M06, then validate under a newly reviewed, pre-frozen protocol only if release conditions are met. M06 stays closed. | Planned, not authorized |
| **M09: Advanced Corner Performance Analysis** | Refine corner entry, minimum speed, exit and following-straight comparisons. Investigate local time allocation or a Corner Influence Model only where accuracy supports the claim. | Planned, not authorized |
| **M10: Interactive APEX Application** | After the backend is reliable, let a reader select season, Grand Prix qualifying session and a consequential battle, inspect corner maps and synchronized telemetry, and export the evidence-labelled comparison. | Planned, built last |

**M07 scope and finish line.** Start with standard Grand Prix qualifying, not sprint or race sessions. Reuse `apex.qualifying`, `apex.corners`, and existing report/figure tools. Support only sporting formats and session data that can be verified, and return a clear reason when a session is unavailable or not comparable. Successful execution must identify the **actual decisive laps**, not silently swap in arbitrary fastest laps or full-session averages. Exercise several different years, circuits, entrants and drivers, with regression tests for earlier milestones. Produce real, clearly labelled graphs and tables without a UI. Separate observed telemetry, estimated station, unresolved timing and explanations. Do not assume that M06's development winner K0 has been adopted.

**Engineering approach.** Complete and verify the backend before creating a public-facing or interactive interface. Prefer the smallest reusable code and tests that solve the problem. Preserve the source, figures, protocols, results, and corrections of M01–M06. Document unsupported historical qualifying formats and missing provider data; do not invent substitutes.

The milestone numbering above follows execution order. The numbered checklist earlier in this section tracks broad research capabilities, not milestone IDs. This plan is recorded in [the decision log](docs/decision-log.md#d-010-backend-first-qualifying-roadmap-27-november-2026).


**Project APEX is independent educational research and is not affiliated with Formula 1, its teams or data providers.**
