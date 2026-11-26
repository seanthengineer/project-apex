# M05 Research Report: Corner Dynamics, Repeatability and Downstream Performance

**Milestone:** M05 (Project APEX, November 2026).

**Status:**
- Completed development milestone, approved by the owner after ChatGPT review and published on GitHub (November 2026).
- **Scientific review, 15 Nov 2026:** corrections and confirmations are listed in [§12](#12-scientific-review-15-nov-2026-corrections-and-confirmations).
- **Independent audit and correction, 26 Nov 2026 (awaiting owner approval):** an independent Codex audit found that registration integrated frozen speeds and that removed samples were bridged by interpolation. Corrected results are below; the [correction record](correction-2026-11-26.md) lists every change, and the 15 Nov version is [archived unchanged](archive/2026-11-15-original/README.md). Summary in [§13](#13-independent-audit-and-correction-26-nov-2026).
- Development data only: 2026 Azerbaijan GP qualifying (Baku), the M03/M04 session.
- **No independent validation has been performed. No driver ranking and no causal claim is made.**

**Authors:** implementation and analysis by Claude Code. Research direction and review by the project owner and ChatGPT.

**Navigation:**
- [Gallery](README.md)
- [Pre-specified protocol and change record](protocol.md)
- [Results tables](results/)
- [M04 report](../m04/report.md)
- Code: [`src/apex/repeatability/`](../../../src/apex/repeatability/)
- Tests: [`tests/repeatability/`](../../../tests/repeatability/)

---

## Contents

1. [Questions and the five objectives](#1-questions-and-the-five-objectives)
2. [Phase A: data feasibility gate](#2-phase-a-data-feasibility-gate)
3. [Methods and definitions](#3-methods-and-definitions)
4. [Phases B–C: repeated corner measurements, within vs between drivers](#4-phases-bc-repeated-corner-measurements-within-vs-between-drivers)
5. [Phase D: corner exit to the following straight](#5-phase-d-corner-exit-to-the-following-straight)
6. [Phase E: timing and registration uncertainty](#6-phase-e-timing-and-registration-uncertainty)
7. [The five objectives: integrated answer](#7-the-five-objectives-integrated-answer)
8. [Sensitivity, multiplicity and amendments](#8-sensitivity-multiplicity-and-amendments)
9. [Confounders, limitations and negative findings](#9-confounders-limitations-and-negative-findings)
10. [Implementation, tests and reproducibility](#10-implementation-tests-and-reproducibility)
11. [Recommended next steps](#11-recommended-next-steps)
12. [Scientific review (15 Nov 2026): corrections and confirmations](#12-scientific-review-15-nov-2026-corrections-and-confirmations)
13. [Independent audit and correction (26 Nov 2026)](#13-independent-audit-and-correction-26-nov-2026)

**Figures** (real FastF1 telemetry, repeated laps of one development session):

| Figure | Title | Section |
|---|---|---|
| [M05-01](figures/m05_01_dataset_audit.png) | Dataset and comparability audit | §2 |
| [M05-02](figures/m05_02_repeatability_maps.png) | Full-circuit repeatability maps | §4 |
| [M05-03](figures/m05_03_multilap_overlay.png) | Multi-lap telemetry overlay | §4 |
| [M05-04](figures/m05_04_entry_braking_minimum.png) | Entry, braking and minimum speed | §4.2–4.3 |
| [M05-05](figures/m05_05_corner_exit.png) | Corner exit | §4.4 |
| [M05-06](figures/m05_06_exit_to_straight.png) | Corner exit to the following straight | §5 |
| [M05-07](figures/m05_07_integrated_summary.png) | Integrated summary | §6–7 |

---

## 1. Questions and the five objectives

M04 described one lap pair. M05 asks **which of those measurements survive across repeated laps**.

**Primary question.** How repeatable are corner-entry, braking, minimum-speed, throttle, exit and downstream-speed behaviours within a driver? How do those variations compare with the differences between two drivers?

**Secondary question.** Are exit-speed differences associated with later speed differences along a straight, given the measurement uncertainty?

**Timing question.** Can repeated laps improve our understanding of local timing uncertainty, or support any bounded section-time conclusion?

**The five objectives stay explicit throughout:**
1. corner entry;
2. cornering;
3. corner exit;
4. downstream influence;
5. lap-time consequences.

Section 7 answers each one.

## 2. Phase A: data feasibility gate

**Before the audit**, the rules R1–R8, the comparability strata and the A/B/C thresholds were fixed in [`protocol.md`](protocol.md). At that point no corner descriptor of these laps had been computed.

**Inclusion rules (summary):**
- **R1:** exact lap and sector times that sum to the millisecond.
- **R2:** not deleted (provider flag or race-control message), and `IsAccurate`.
- **R3:** no pit-in or pit-out lap.
- **R4:** lap time ≤ 1.03 × the driver's own fastest valid lap.
- **R5:** no red flag, SC or VSC. A yellow status code is allowed only if the M04 marshal-sector exposure check shows the lap did not pass a flagged sector.
- **R6:** complete timing and position coverage, with car-sample gaps ≤ 1.5 s.
- **R7:** no race-control incident naming the driver during the lap.
- **R8:** majority compound.

**Result** ([`lap_audit.csv`](results/lap_audit.csv); first failing rule shown, every reason is kept in the table):

| Driver | Laps in session | Eligible | Excluded: R4 pace | R1 time missing | R2 invalid |
|---|---|---|---|---|---|
| RUS (Mercedes) | 26 | **8** | 12 | 3 | 3 |
| LEC (Ferrari) | 23 | **7** | 10 | 3 | 3 |

**Eligible laps.** All are on SOFT. Each driver ran one set per segment, which FastF1 marks as new at the start of the stint. Tyre life is FastF1's count of laps on that set, including the current lap and the out-lap ([`lap_context.csv`](results/review/lap_context.csv)):

| Driver | Lap | Segment | Lap time | S1 / S2 / S3 (s) | Tyre life | Status |
|---|---|---|---|---|---|---|
| RUS | 5 | Q1 | 1:44.277 | 36.731 / 42.337 / 25.209 | 5 | 12 (exposure clear) |
| RUS | 8 | Q1 | 1:43.615 | 36.552 / 41.899 / 25.164 | 8 | 1 |
| RUS | 12 | Q2 | 1:43.686 | 36.487 / 42.026 / 25.173 | 3 | 1 |
| RUS | 15 | Q2 | 1:43.793 | 36.607 / 41.893 / 25.293 | 6 | 1 |
| RUS | 17 | Q2 | 1:43.462 | 36.550 / 41.785 / 25.127 | 8 | 1 |
| RUS | 21 | Q3 | 1:43.713 | 36.658 / 41.995 / 25.060 | 3 | 1 |
| RUS | 23 | Q3 | 1:43.037 | 36.238 / 41.800 / 24.999 | 5 | 1 |
| RUS | 25 | Q3 | 1:42.526 | 36.009 / 41.659 / 24.858 | 7 | 12 (exposure clear) |
| LEC | 3 | Q1 | 1:45.401 | 37.054 / 42.848 / 25.499 | 3 | 1 |
| LEC | 6 | Q1 | 1:44.360 | 36.365 / 42.679 / 25.316 | 6 | 1 |
| LEC | 12 | Q2 | 1:43.835 | 36.450 / 42.184 / 25.201 | 3 | 1 |
| LEC | 14 | Q2 | 1:43.967 | 36.489 / 42.120 / 25.358 | 5 | 1 |
| LEC | 16 | Q2 | 1:43.780 | 36.456 / 42.065 / 25.259 | 7 | 12 (exposure clear) |
| LEC | 20 | Q3 | 1:43.472 | 36.165 / 42.147 / 25.160 | 3 | 12 (exposure clear) |
| LEC | 22 | Q3 | 1:43.363 | 36.079 / 42.073 / 25.211 | 5 | 12 (exposure clear) |

**Feasibility outcome: A, suitable for a repeatability study.**
- Each driver has ≥ 5 eligible laps on one compound.
- All three segments hold ≥ 2 laps of each driver: Q1 2 / 2, Q2 3 / 3, Q3 3 / 2.
- The outcome is unchanged at push-pace limits of 1.02 (8 / 7 laps) and 1.05 (9 / 7; RUS lap 3 is added) ([`feasibility_sensitivity.csv`](results/feasibility_sensitivity.csv)).

**Comparability: the segments are not condition-equivalent.**
- **Lap times fall through the session.**
  - The Theil–Sen trend of lap time against session time is −26.7 ms/min for RUS (Sen 95 % interval −50.4 to +1.3) and −23.3 ms/min for LEC (−51.3 to −14.5) ([`track_evolution_sen.csv`](results/review/track_evolution_sen.csv)).
  - **These are imprecise estimates** from 7–8 laps, and the interval is a large-sample approximation.
  - The trend mixes track evolution with run plan and tyre use, so it is a session-time trend, not a pure track-grip rate. Q1 laps are systematically slower.
- **Mitigation:**
  - the two drivers' laps are spread evenly across the segments;
  - every pooled result is also checked within each segment (sign of the within-segment median difference);
  - timing is re-examined after a post-hoc evolution adjustment (§6.1).
- **Tyres are a confounder within each run.**
  - Each segment is a single continuous run of 6–9 laps on one soft set, new at the start of the stint (FastF1 `FreshTyre`, the timing-app "New" flag; not independently established).
  - The eligible laps are the 1st, 2nd or 3rd push lap on that set (tyre life 3–8). So later pushes are on a set that has already completed earlier push and cool-down laps.
  - Tyre temperature, wear and the conditioning between laps are not observed. Run plans may differ between teams.
  - *(Correction, 15 Nov: the first version said "all on new softs".)*
- **Traffic** is not observable beyond race-control messages, which show none for these laps.

[![M05-01 audit: lap time against session time for every Russell and Leclerc lap, eligible laps filled in team colour, excluded laps hollow with their first failing rule, segment shading, eligible-lap counts per segment, and telemetry quality of each eligible lap.](figures/m05_01_dataset_audit.png)](figures/m05_01_dataset_audit.png)

## 3. Methods and definitions

**Reference frame (unchanged from M04):**
- **Shared reference line:** L = 5,960.5 m, built from 130 calibration laps of other teams. Stations are "reference metres" (M04 §3.1).
- **Timing lines:** S1 at 2,005.5 m and S2 at 4,016.8 m.
- **Zones:** Z1–Z10, defined from other teams' speed profile, with reference entry, minimum and exit stations.
- **Registration:** every eligible lap is registered with methods B, C, D and E-path. **D is primary.**
- **Unreliable car samples are removed from every car channel:** speed, throttle, brake, gear and RPM.
  - They are the M04 stale-sample rules A and B plus the broader **frozen-frame rule** of the scientific review: any run of ≥ 2 samples with identical speed, RPM and gear, including its first sample and the sample after it (`apex.corners.telemetry.frozen_frames`).
  - Removed samples count as **unknown**, never as "brake off" or "throttle closed".
  - **Corrected 26 Nov 2026 (amendments D1–D3).** Samples are removed **before** registration. The speed integral bridges each removed interval linearly in time, which is a model estimate whose effect is stress-tested in §8. The 15 Nov version registered the raw lap.
  - Nothing is interpolated across removed samples.
  - Events are found on each channel's known samples. A bracket is **widened** where removed data, unknown throttle or a sampling interval longer than 0.6 s could hide a later transition. An event that could be wholly hidden is "ambiguous".
  - Removed: 78 RUS samples (24 caught by the M04 rules) and 24 LEC samples (none caught) ([`unreliable_samples.csv`](results/unreliable_samples.csv), [`unreliable_samples_by_region.csv`](results/review/unreliable_samples_by_region.csv)).

**Descriptors** (per lap, zone and method; M04 definitions; brackets [lo, hi] are the last sample before and the first after a transition):

| Objective | Descriptor | Kind |
|---|---|---|
| Entry | speed at the reference entry station | interpolated, station-dependent |
| Entry | approach speed: highest sampled speed before deceleration onset | measured sample |
| Entry | final lift, final brake on, deceleration onset | bracketed station (m) |
| Entry | speed drop = approach speed − lowest speed | measured samples |
| Entry | peak deceleration (g) | derived: local regression of speed |
| Cornering | lowest sampled speed; its station; gear at that sample | measured / bracketed / measured |
| Exit | brake release, throttle pickup, full throttle | bracketed station (m) |
| Exit | speed at the reference exit station | interpolated, station-dependent |
| Exit | exit acceleration = (v(t_min + 1 s) − v_min) / 1 s | derived **in time**, registration-free |
| Downstream | speed at the zone end; speed at exit + d | interpolated, station-dependent |

**Statistics** ([`stats.py`](../../../src/apex/repeatability/stats.py)). The unit of replication is the **lap**; telemetry samples within a lap are never treated as independent observations.
- **Contrast:** Δ = median(RUS) − median(LEC).
- **Pooled within-driver SD:** s_w, descriptive only.
- **"Exceeds within-driver variation"** requires all three of:
  1. complete separation of the two drivers' lap values, using brackets conservatively;
  2. separation in the same direction under **all four** registration methods;
  3. a sign of Δ that survives removing any single lap.
- **Minimum speed:** differences under 2 km/h are never interpreted (1 km/h quantisation).
- **Leave-one-lap-out adds no evidence once laps separate.** Complete separation implies it: if every A value lies above every B value, the two medians keep their order whatever lap is removed. It matters only as a stand-alone check.
- **Relabelling reference (§4).** The separation rule is deterministic. As an exploratory reference, every relabelling of the 15 laps is applied to all 156 contrasts and all four methods at once, so the dependence between zones and descriptors is kept. It is not a test of a driver difference (§4, §13).
- **All four methods** are related registrations: D is C with timing-anchor corrections, and B and E-path share the speed integral. Their agreement is a sensitivity check, not four confirmations. A station-dependent verdict needs every method to be supported.

**Downstream** ([`downstream.py`](../../../src/apex/repeatability/downstream.py)):
- **Zones** qualify if their straight phase (reference exit → zone end) is ≥ 300 m. This depends on geometry only and selects Z2 · T2, Z8 · T11–T12 and Z10 · T16.
- **Stations:** exit + d for d = 0, 50, 100, 200, 400 and 800 m, each ≥ 50 m before the zone end.
- **Speed at a station** is interpolated between neighbouring measured samples. It is unsupported if the nearest sample is > 60 m away, or (amendment D2) if the two bracketing samples straddle removed data.
- **Profiles** relative to the exit need a supported exit station.
- **Profile classes:** persists, fades, emerges, reverses, persists-intermittent, unresolved.

**Timing** ([`timing.py`](../../../src/apex/repeatability/timing.py)):
- **Zone time:** t(zone end) − t(zone start) per lap and method.
- **Bounded section-time statement.** It requires:
  - separation under all four methods;
  - agreement in sign between methods;
  - min |Δ| > 2·√((π/2)·2σε²/n_A + (π/2)·2σε²/n_B) = **104 ms**, with σε = 56.9 ms (Baku held-out SD of D) and n = 8 and 7. This is a **model-based resolution screen** that assumes independent crossing errors. Driver-specific systematic error is not in it.

## 4. Phases B–C: repeated corner measurements, within vs between drivers

**Scope.** 156 descriptor × zone contrasts are tested with valid data under D:
- **13** separate under D alone;
- **11** meet the full "exceeds" rule ([`verdicts.csv`](results/verdicts.csv)).

**What the 11 means statistically** ([`chance_calibration.csv`](results/review/chance_calibration.csv); corrected wording, 26 Nov 2026):
- **Relabelling reference.** Every assignment of the driver labels to the 15 laps is applied to all 156 contrasts and all four methods at once, which keeps the dependence between zones, descriptors and methods. This is done two ways:
  - 6,435 relabellings across all laps;
  - 1,200 within Q1, Q2 and Q3, keeping each segment's lap counts.
- **Result**, unchanged on the corrected outputs. The mean number of "exceeds" over the relabellings is **0.015** across all laps and **0.025** within segments. No relabelling other than the observed one reaches 11, so the tail fractions are 1/6,435 and 1/1,200.
- **Why this is a descriptive reference, not a test of lap-to-lap variation.** The calculation treats laps as exchangeable units, but they are not:
  - laps of one run share a tyre set, a run plan and conditions;
  - laps in different runs differ in session time.

  The tail fractions say how unusual the observed count is under artificial label assignments. They do **not** rule out lap-to-lap variation.
- **The comparable unit is closer to the run.** Taking one driver's run on one soft set as the unit leaves 6 units. Their exact relabelling floor is **2/20** (unrestricted) or **2/8** (within segments), and the observed run-level count reaches that floor ([`run_level_reference.csv`](results/review/run_level_reference.csv)). One session cannot provide stronger inferential evidence than that.
- **Paired segment contrasts** carry the replication evidence ([`segment_pairs.csv`](results/review/segment_pairs.csv)): every one of the 11 keeps its sign in each segment where both drivers have ≥ 2 supported laps (Z8's zone-end speed cannot be tested in Q1).
- **Pre-specification.** The all-four-method condition was introduced after the first run (protocol correction B1). The count was 13 under D alone and is 11 under all four methods.
- **What this does not establish:** a driver difference. Driver labels are tied to different cars, teams and operating contexts.
- **Correction.** The first version reported "0.05 expected". That was the pre-specified Σp reference: 156 × 2/C(15, 7), an upper bound for **D-only** separation of tie-free data. It was not the expected number of "exceeds", and it is withdrawn.
- **Why the nominal 5 % expectation does not apply.** At a nominal 5 % per contrast, 7.8 of 156 would be expected by chance, but the separation rule is not a 5 % test. Its probability per contrast under the null is at most 3.1 × 10⁻⁴ and, empirically, about 10⁻⁴.

**Every one of the 11 keeps the same sign in Q1, Q2 and Q3.**

### 4.1 Contrasts that exceed within-driver variation (all methods, LOO-stable, all segments agree)

| Zone | Descriptor | Δ RUS − LEC (D) | Range over methods | s_w | Segment medians Q1 / Q2 / Q3 |
|---|---|---|---|---|---|
| Z1 · T1 | approach speed (max) | **−10 km/h** | −10 | 3.3 | −8.5 / −7.0 / −17.5 |
| Z1 · T1 | speed at reference entry | −8.2 km/h | −10.3 to −8.2 | 3.5 | −6.2 / −6.5 / −16.7 |
| Z1 · T1 | speed drop to minimum | −16.5 km/h | −16.5 | 3.6 | −12 / −8 / −19.5 |
| Z1 · T1 | speed at zone end (= run to T2) | **+9.9 km/h** | +8.8 to +10.4 | 1.5 | +10.5 / +7.6 / +11.5 |
| Z2 · T2 | speed at reference entry | +10.5 km/h | +9.3 to +10.5 | 1.4 | +10.7 / +9.0 / +12.2 |
| Z2 · T2 | approach speed (max) | +8 km/h | +8 | 2.5 | +8.5 / +6.0 / +12.0 |
| Z2 · T2 | speed drop to minimum | +8.5 km/h | +8.5 | 2.4 | +11 / +4 / +9.5 |
| Z8 · T11–T12 | speed at zone end (= run to T15) | **+7.7 km/h** (7 / 7 laps; RUS lap 8 bridged there) | +7.4 to +7.9 | 1.2 | – (1 RUS lap) / +7.0 / +8.3 |
| Z9 · T15 | approach speed (max) | **+9 km/h** | +9 | 1.2 | +8.5 / +8.0 / +11.0 |
| Z9 · T15 | speed drop to minimum | +9 km/h | +9 | 1.8 | +9 / +8 / +13 |
| Z10 · T16 | gear at the lowest-speed sample | **+1 gear** | +1 | 0 | +1 / +1 / +1 |

**Reading.** The 11 contrasts reduce to **four repeated observations**. Z1's zone-end speed and Z2's reference-entry speed measure the same stretch, the run from T1 to T2, and each speed drop follows from its approach speed.

1. **Lap start.** LEC is about 10 km/h faster over the first ~170 m on every lap. RUS's median approach is 299 km/h against 309, and M04 had found RUS in 7th gear here where LEC was in 8th. This part of the lap is shaped by the preparation lap and energy use, which are not observed.
2. **The ends of the T1→T2 and T13–T14→T15 runs.** RUS is 8–11 km/h faster on every lap.
3. **T16 gear choice and engine speed.** RUS is in **3rd gear at the minimum on all 8 laps; LEC is in 2nd on all 7**. The engine speed there differs by about 1,900 rpm (§4.5).
4. **T15: RUS's highest sampled speed before detected deceleration is 9 km/h higher** (median).
   - This is not the speed at the moment of brake application.
   - The fixed-station approach speed (+6 to +9 km/h by method) overlaps under every method.
   - The sampled minimum speeds overlap (medians 89 and 90 km/h).

   *(Corrected 26 Nov 2026; the first version said "brakes from +9 km/h higher … to the same minimum".)*

These are **observable behaviours of these two car–driver combinations in this session.** They are not shown to cause any time difference, and they cannot be split into car, power-unit and driver contributions.

### 4.2 Braking: entry events overlap

**No lift, brake-on or deceleration-onset station separates the drivers in any zone.**
- RUS's median final brake-on bracket midpoint is earlier in 7 of 10 zones (−6 m at T1, −14 m at T3), with the lap ranges overlapping in every zone.
  - *Corrected 26 Nov 2026:* where removed data or a long sampling interval could hide a later transition, brackets are now widened (§3). Midpoints of widened brackets are not point estimates; the first version quoted −11 m (T1) and −12 m (T7).
- **Registration sensitivity is comparable to these differences.** The per-lap spread of an event station across the four methods is a median of 13.3 m (p90 18.9 m) ([`event_method_spread.csv`](results/event_method_spread.csv)).
- Peak derived deceleration differs by at most 0.43 g, with every contrast overlapping.

**Withdrawn observation (data artefact).**
- **What was reported.** The first version reported a short brake application on the straight before T3 on 4 of RUS's 8 laps (8, 12, 21, 23).
- **What the sample-level audit shows** ([`pre_t3_brake_audit.csv`](results/review/pre_t3_brake_audit.csv)): every one of these brake = True samples lies inside, or immediately after, a **stale car-feed frame**.
  - Speed and RPM are frozen across 2–4 samples (for example 309 km/h and 10,799 rpm for 1.2 s on lap 21).
  - The frame ends in a 5–11 km/h jump.
  - Throttle reads 100 % throughout, and 104 % (out of range) once.
- **Conclusion.** It is not a credible driver input, and it is withdrawn as a behaviour.
- **Effect on M05 results: none.** Masking brake samples next to stale frames changes no braking-event descriptor, under any method, on any lap. M04's stale-sample rules mask speeds; the brake channel inside stale frames should also be treated as unreliable.
- **Team-mate check.** Neither team-mate (ANT, HAM) shows such samples on their push laps.

### 4.3 Minimum speed: the M04 pole-lap differences are not repeatable

Lowest sampled speed by zone, D ([`contrasts_all_methods.csv`](results/contrasts_all_methods.csv)):

| Zone | RUS median [range], n = 8 | LEC median [range], n = 7 | Δ |
|---|---|---|---|
| Z1 · T1 | 117 [113–120] | 114 [110–118] | +3 |
| Z2 · T2 | 100.5 [96–104] | 100 [98–102] | +0.5 |
| Z3 · T3 | 102 [97–105] | 103 [98–106] | −1 |
| Z4 · T4 | 89 [88–92] | 86 [85–89] | +3 |
| Z5 · T5–T6 | 91 [87–95] | 91 [89–93] | 0 |
| Z6 · T7 | 73 [69–74] | 70 [68–72] | +3 |
| Z7 · T8–T10 | 125.5 [122–131] | 123 [120–127] | +2.5 |
| Z8 · T11–T12 | 97 [94–99] | 95 [90–97] | +2 |
| Z9 · T15 | 89 [88–89] | 90 [88–94] | −1 |
| Z10 · T16 | 121 [117–125] | 116 [114–119] | +5 |

**Answering the brief's questions directly:**
- **Is RUS consistently faster through the T16 minimum, or was the M04 pole lap unusual?** Both, in part. RUS's median is 5 km/h higher, but the lap ranges overlap (117–125 against 114–119). The pole lap's 125 km/h is **RUS's highest of eight**, so M04's +9 km/h overstated the typical gap. What *is* fully repeatable at T16 is gear choice: 3rd against 2nd.
- **Does LEC repeatedly carry more speed through T5–T6?** No. The medians are equal (91 against 91). M04's LEC +6 km/h combined **RUS's lowest of eight (87)** with **LEC's highest of seven (93)** ([`m04_lap_in_distribution.csv`](results/m04_lap_in_distribution.csv)).
- **Gear choice at T4 differs only on some laps.** RUS uses 2nd at the T4 minimum on all 8 laps; LEC uses 1st on 4 of 7 and 2nd on 3.

Single-lap comparisons can therefore mislead in both directions. **A lap pair shows one draw from each driver's lap-to-lap spread, which is 3–8 km/h at the corner minima.**

### 4.4 Corner exit: events overlap; the exit-speed lean is unresolved

- **Brake release, throttle pickup and full-throttle stations separate in no zone.**
  - At Z8 · T11–T12, RUS's pickup and full-throttle brackets span the frozen car-feed frame at the exit on 7 of 8 laps (method D), so they are widened and their midpoints are not comparable.
  - The first version's "pickup 10 m later, full throttle 9 m later" read them across the frozen frame and is withdrawn (26 Nov 2026).
- **Speed at the reference exit station is lower for RUS in 9 of 9 zones** (Δ −3 to −8 km/h).
  - Two zones (T7, T15) separate under D, **none under all four methods**.
  - **The registration-free check does not corroborate it.** Exit acceleration, measured in time from the minimum-speed sample, has mixed signs (Δ −1.3 to +1.9 m/s²) and separates nowhere.
- **A driver-specific registration offset of the right size exists.** At the official S2 line, method C (positions only) places LEC a median **3.4 m** (2.6–3.8) past the line and RUS **0.4 m** (−1.1–3.5) ([`line_offsets_summary.csv`](results/line_offsets_summary.csv)).
  - Near 140 km/h under full acceleration, 1 m of station is worth about 1 km/h of interpolated speed.
  - Station offsets of a few metres that differ between drivers can therefore produce, or hide, an exit-speed lean of this size.
- **Conclusion:** the lean is **unresolved**, not a finding.

[![M05-04: entry phases of four zones with every lap's speed trace and final-brake-on brackets, then all ten zones with per-lap final brake-on station, approach speed, lowest speed and gear at the minimum.](figures/m05_04_entry_braking_minimum.png)](figures/m05_04_entry_braking_minimum.png)

### 4.5 T16: gear selection, engine speed and the 2026 power-unit context

**Measured** ([`t16_gear_rpm.csv`](results/review/t16_gear_rpm.csv), [`gear_ratios.csv`](results/review/gear_ratios.csv)):

| | RUS (Mercedes), 8 laps | LEC (Ferrari), 7 laps |
|---|---|---|
| Gear at the lowest-speed sample | 3rd on all 8 | 2nd on all 7 |
| Engine speed at that sample | 8,375–8,918 rpm (median ≈ 8,620) | 10,352–10,917 rpm (median 10,550) |
| Lowest sampled speed | 117–125 km/h | 114–119 km/h |
| Throttle at that sample | 9–46 % | 7–51 % |
| Last downshift before the minimum | 5→3 or 4→3, completed at ≈ 4,037–4,046 m | 3→2 (once 5→2), completed at ≈ 4,054–4,065 m |
| First upshift after the minimum | 3→4 at ≈ 4,135–4,176 m | 2→3 at ≈ 4,107–4,127 m |
| Gear 400 m after the reference exit | 7th | 7th |

- **Engine speed separates completely.** The highest RUS lap (8,918 rpm) is 1,434 rpm below the lowest LEC lap (10,352 rpm). This holds in every segment.
- **It reflects gear choice, not different gearboxes.** In gears 3–8, effective ratios measured at full throttle differ between the cars by only 0.5–4 %: Ferrari's are slightly shorter in each gear. For example, 3rd gives 71.9 rpm per km/h (RUS) against 74.8 (LEC). In his own 3rd gear at his own minimum speed, LEC would be at about 8,700 rpm, close to RUS's level. The roughly 1,900 rpm difference therefore comes mainly from the gear selected.
- **Speed-derived quantities:**
  - exit acceleration 1 s after the minimum: RUS median 4.9 m/s² against LEC 6.1 m/s², with overlapping laps;
  - speed at the reference exit: LEC faster in Q1 and Q2 (separated within those segments under D), not in Q3;
  - 400 m later, RUS is faster on every lap, in every segment and under every method (§5).
- **Team-mate context** (descriptive, outside the protocol cohort):
  - HAM (Ferrari) uses 2nd at the T16 minimum on all 7 push laps (10,311–10,748 rpm).
  - ANT (Mercedes) uses 2nd on his only push lap (10,122 rpm).
  - So 3rd gear is not a fixed property of the Mercedes car or gearbox in this session. With n = 1 for ANT, this is weak evidence.
- **Other corners:** gear at the minimum is the same for both drivers elsewhere, except at T4, where RUS uses 2nd on all laps and LEC 1st on 4 of 7.

**Regulatory context** (FIA 2026 Formula 1 Technical Regulations, Section C, Issue 17, 28 April 2026; FIA statement of 20 April 2026):
- **Gear ratios (C9.6.1–C9.6.2):** cars have **8 forward ratios**. Each team nominates its own ratios before the first event and may change them once during 2026. Mercedes and Ferrari ratios therefore differ by design, as measured above.
- **ERS-K power (C5.2.7):** the electrical power of the ERS-K is capped at **350 kW**.
- **ERS-K propulsion power by speed (C5.2.8, without Overtake):** limited to 1,800 − 5·v kW below 340 km/h. That is the full 350 kW up to 290 km/h, falling to 100 kW at 340 km/h and to zero at 345 km/h.
  - The 250 kW limit on specified sectors (C5.2.8 iii) applies to Race and Sprint sessions, not qualifying.
  - The 400 m station after T16 (289–295 km/h) lies at the start of this taper.
- **Recharge:** in its 20 April 2026 statement the FIA announced a reduction of the maximum permitted recharge from 8 MJ to 7 MJ, to apply from Miami. This is general regulatory context. The limit applicable at Baku is not documented here, and no battery energy was observed.

**Interpretation, kept explicit:**
- **Observed and repeatable:** RUS takes T16 one gear higher and about 1,900 rpm lower than LEC. He is not faster at the exit, but is faster 400 m later on every lap.
- **Consistent with several explanations that this data cannot distinguish:**
  - a traction or torque-delivery choice;
  - a different engine operating-point target;
  - a different strategy for harvesting energy under braking and in the corner, or for deploying it on the straight;
  - power-unit and drag differences between the cars;
  - set-up differences between the two Mercedes cars.
- **Not inferred:** a lower gear does not by itself mean more energy is harvested, and nothing here shows either driver chose a gear to recharge the battery.
- **Not observable here:** battery state of charge, harvest and deployment power, deployment maps and control commands.
- **A narrower, testable statement for future work:** at T16, gear choice (and with it engine speed) differs systematically between these two drivers, but not between the two Ferrari drivers. Whether the gear choice predicts the speed 400 m later, within a driver, could be tested on sessions where a driver varies it.

## 5. Phase D: corner exit to the following straight

Three zones qualify on reference geometry alone. Summary stations and verdicts: [`downstream_verdicts.csv`](results/downstream_verdicts.csv); profiles: [`downstream_profiles.csv`](results/downstream_profiles.csv).

| Zone → straight | At the exit (d = 0) | Downstream | Class |
|---|---|---|---|
| Z2 · T2 → T3 straight (613 m) | −7.6 km/h, overlapping | at most 4.3 km/h (median contrast) to 400 m, overlapping | **unresolved** |
| Z8 · T11–T12 → T13–T14 (403 m) | −7.4 km/h, overlapping | 50 m and 100 m **unsupported** (RUS's feed frozen; under method D bridged on 7 and 5 of 8 laps); +4.7 km/h at 200 m, **not separated under all four methods** (C, D, E-path separate; B overlaps by 0.2 km/h) | **unresolved** (was "emerges"; corrected 26 Nov 2026) |
| Z10 · T16 → final straight (1,824 m) | −5.2 km/h, overlapping | **+4.8 km/h at 400 m** (separated); +2.8 at 800 m, overlapping | **emerges** |

**Robustness** ([`downstream_by_segment.csv`](results/review/downstream_by_segment.csv), [`segment_pairs.csv`](results/review/segment_pairs.csv)).
- **T16 at 400 m** separates within **every** segment under **every** method, and survives:
  - the bridge stress bands;
  - spacing caps;
  - station shifts of up to 8 m of either driver.
- **T11–T12 at 200 m** separates within each segment under all four methods. Pooled, B fails only on the Q1-against-Q3 comparison of RUS lap 5 (253.4 km/h) with LEC lap 22 (253.6 km/h).
- **Correction (26 Nov 2026, independent audit).** With samples removed before registration, B no longer separates T11–T12 at 200 m, and +50 m and +100 m read across the frozen frame. The station is therefore not classed as separated, and T11–T12 is **unresolved**.
- **Correction (15 Nov 2026, final review).** The first version classed T11–T12 as "reverses", with LEC 11.3 km/h faster at 50 m, separated. That station lies in a **frozen car-feed region on all 8 RUS laps**:
  - RUS's speed and RPM repeat for 2–4 samples at about 2,960–3,030 m;
  - the frame ends in jumps of up to +40 km/h in about 0.25 s, which is physically impossible;
  - the M04 rules caught only 4 of the 8 laps.

  With every frozen sample removed, the 50 m difference is −6.1 km/h and is not separated under any method. RUS's true speed there is unknown. **The reversal is withdrawn.**
- **Station choice:** the stations come from the pre-specified geometry rule and fixed offsets. All lie in the full-throttle phase, at least 50 m before the zone end, and none enters a braking zone.
- **"Straight" here means the full-throttle phase,** including flat-out kinks: T13 after T11–T12, and T17–T20 after T16.
- **The T16 exit itself (d = 0) is segment-dependent:** LEC is faster in Q1 and Q2, but not in Q3.

**What the repeated laps show:**
- **T11–T12.**
  - At the zone end, RUS is faster on every supported lap (+7.7 km/h; 7 RUS laps) under every method.
  - At 200 m, RUS's median is higher (+4.7 km/h). Every RUS lap is faster under C, D and E-path and within each segment, but not under B, so the station does not separate under all four methods.
  - At 50–100 m RUS's data are frozen (unsupported); at the exit the laps overlap.
- **T16.** At 400 m every RUS lap is faster (293.0–294.9 km/h) than every LEC lap (288.0–290.4 km/h). That includes RUS lap 15, the **slowest exit of all 15 laps** (141.4 km/h; LEC's slowest was 157.7 km/h).
  - The difference **emerges between the reference exit and +400 m**.
  - Its cause is not identified. *(Corrected wording; the first version said "not carried from the corner exit".)*
- **Association, within driver** (exit speed against speed at d; Spearman, exploratory):
  - after T16, at 400 m: RUS ρ = +0.67 (n = 8), LEC ρ = +0.15 (n = 7);
  - after T2, at 200 m: RUS ρ = −0.02, LEC ρ = +0.82;
  - after T11–T12, at 200 m: RUS ρ = +0.26, LEC ρ = +0.11.

  With 7–8 laps, |ρ| < 0.74 is compatible with no association. **Across the two drivers the relation runs the other way:** LEC exits T16 faster but is slower 400 m later.
- **Negative methodological finding.** The pre-specified association with the speed *gain* is mathematically coupled to the exit-speed error (protocol correction B2).
  - It gives a median ρ = −0.93 across the 23 cases with data, range −1.00 to −0.02. These are corrected 26 Nov values; the first version gave −0.89 over 24 cases, range −1.00 to +0.19.
  - It is not used.

**Interpretation, kept explicit.**
- **Observed:** RUS carries higher speed later on the straights on every lap: 400 m after T16, and at the ends of the runs into T2 and T15. Its median is also higher 200 m after T11–T12, but not under all four methods.
- **Unresolved:** whether LEC accelerates harder immediately after the exits. The exit-station speed lean is not corroborated by the time-based acceleration (§4.4), and RUS's data are frozen 50–100 m after T11–T12.
- **Consistent with,** but not shown to be caused by, differences in power delivery, energy deployment or drag between the cars, which are not observed.
- **Emergence on the straight is observed; its cause is not identified.** No corner exit is shown to produce a downstream time gain.

[![M05-06: for T2, T11-T12 and T16, a locator map, every lap's speed against distance after the reference exit with driver medians, the median speed difference with a pooled within-driver band and separation markers at pre-set stations, and exit speed against speed further down the straight for each lap.](figures/m05_06_exit_to_straight.png)](figures/m05_06_exit_to_straight.png)

## 6. Phase E: timing and registration uncertainty

### 6.1 Exact official sector times (no model)

[`sector_verdicts.csv`](results/sector_verdicts.csv):

| Segment | Δ median RUS − LEC | s_w | Verdict | Within-segment Δ (Q1 / Q2 / Q3) |
|---|---|---|---|---|
| S1 | +101 ms | 276 | overlapping | −68 / +94 / +116 |
| S2 | −251 ms | 265 | overlapping | −646 / −227 / −310 |
| S3 | −114 ms | 127 | overlapping | −221 / −86 / −186 |
| Lap | −184 ms | 607 | overlapping | −934 / −149 / −380 |

- **S2.** RUS is faster in every segment. 7 of 8 RUS laps beat every LEC lap; the overlap comes only from RUS's first Q1 lap (lap 5, 42.337 s).
- **S3.** RUS is faster in every segment, with overlapping laps.
- **S1.** Mixed.
- **Post-hoc evolution adjustment** (common trend removed; [`sector_verdicts_evolution_adjusted.csv`](results/sector_verdicts_evolution_adjusted.csv)): S2 −411 ms (s_w 161), S3 −149 ms (s_w 85), S1 +31 ms. No verdict changes.
- **Interpretation.** The exact data say where on the lap the drivers' typical laps differ (S2, S3), but within-driver variation under evolving conditions is of the same order, so no sector difference passes the pre-specified rule.

### 6.2 Model-dependent zone times: all unresolved

[`zone_time_summary.csv`](results/zone_time_summary.csv):
- **Within-driver ranges** of a zone's time under D are 145–500 ms.
- **The per-lap spread across the four methods** is a median of 95 ms (p90 202 ms; registration from cleaned laps) ([`zone_time_contrasts.csv`](results/zone_time_contrasts.csv)).
- **No zone meets the bounded section-time rule.** The closest are:
  - **Z9 · T15:** Δ −131 ms with D, −165 to −122 ms across methods, all above the 104 ms bound, but the laps do not separate (s_w 61 ms);
  - **Z5 · T5–T6:** Δ −130 ms with D, −130 to −83 ms across methods.

**Result: repeated laps do not resolve any corner-level time difference in this session.**

### 6.3 Repeated laps reveal systematic, driver-specific registration differences

**Systematic method offsets.** Across laps, the offset of each method's zone time from D has a repeatable mean ([`method_offsets.csv`](results/method_offsets.csv)). For example, E-path − D is +84 ms at T1 and −56.5 ms at T8–T10, with SDs of 35–40 ms.

**These offsets differ between drivers** ([`method_offsets_by_driver.csv`](results/method_offsets_by_driver.csv)):

| Zone | Comparison | RUS | LEC | Driver difference |
|---|---|---|---|---|
| Z4 · T4 | E-path − D | −59 ms | +25 ms | −84 ms |
| Z10 · T16 | C − D | +3 ms | +38 ms | −35 ms |
| Z10 · T16 | E-path − D | −28 ms | +6 ms | −34 ms |
| Z8 · T11–T12 | B − D | +329 ms | +217 ms | +112 ms |

**Consequences:**
- **Averaging laps does not remove systematic error.** Where the methods disagree differently for each driver, the disagreement does not cancel in a between-driver difference.
- **The error is visible at the lines.** At the official lines, where the true station is known, the unanchored method C shows the driver-specific 3 m offset at S2 (§4.4).
- **This is the most important timing result of M05.** It explains why corner-level time allocation remains unresolved, and it shows that better registration, not more laps alone, is required.

[![M05-07 integrated summary: verdict matrix of sixteen descriptors by ten zones, exact sector times per lap, model zone-time differences with method ranges against the 104 ms bound, registration error at the official lines by method and driver, and a five-objective summary.](figures/m05_07_integrated_summary.png)](figures/m05_07_integrated_summary.png)

## 7. The five objectives: integrated answer

| Objective | What the repeated laps support | What remains unresolved |
|---|---|---|
| **1. Corner entry** | Highest sampled speeds before detected deceleration repeat: LEC +10 km/h at the lap start (T1); RUS +8 km/h into T2 and +9 km/h into T15. | Braking points and sampled minima overlap; registration spread is 13.3 m (median). Fixed-station entry speeds at T1 and T2 break under 2–5 m driver-specific station shifts. |
| **2. Cornering** | RUS 3rd gear at the T16 minimum on all 8 laps, LEC 2nd on all 7. | No minimum speed separates. M04's pole-lap gaps at T16 and T5–T6 came from extreme laps. |
| **3. Corner exit** | Exit events overlap everywhere. | The exit-speed lean towards LEC is not corroborated by time-based acceleration and is within the size of driver-specific registration offsets. |
| **4. Downstream** | After T16 the gap emerges between the reference exit and +400 m: RUS +5 km/h on every lap, including his slowest exit. | T11–T12 is unresolved after the 26 Nov correction (+200 m does not separate under method B; +50–100 m unsupported). The cause of any gap (car, power unit, deployment, driver) is not identifiable. |
| **5. Lap time** | Exact sector medians favour RUS in S2 and S3 in every segment. | No sector difference separates under the pre-specified rule. All 10 zone-time allocations are unresolved, and systematic registration differences are driver-specific. **No time gain is attributed to any corner.** |

**Overall.** M05 establishes **which corner behaviours repeat** across laps, and shows that several single-lap (M04) differences were within lap-to-lap variation. It confirms, now with repeated-lap evidence, that **local time gains cannot yet be measured** in this data. The binding constraint is registration accuracy, including errors that differ between drivers, not the number of laps.

## 8. Sensitivity, multiplicity and amendments

| Analysis | Result |
|---|---|
| Push-pace limit 1.02 / 1.05 | Outcome A in both; n = 8 / 7 and 9 / 7 |
| Registration method (B, C, D, E-path) | Required for every "exceeds"; it removed 2 of 13 D-only separations |
| Leave-one-lap-out | Required; every "exceeds" passes |
| Segment stratification | All 11 "exceeds" keep their sign in Q1, Q2 and Q3 |
| Relabelling reference (lap level) | Count of "exceeds" over every relabelling (dependence kept): mean 0.015 (all laps) / 0.025 (within segments); observed 11; tail fractions 1/6,435 / 1/1,200. Descriptive: laps are not exchangeable (§4). The earlier "0.05 expected" is withdrawn |
| Relabelling reference (run level, 26 Nov) | 6 runs: the observed count reaches the floor 2/20 (unrestricted) / 2/8 (within segments); descriptive |
| Registration from cleaned laps (26 Nov) | The 11 "exceeds" are unchanged; T11–T12 +200 m loses its all-method separation (B); T11–T12 changes from "emerges" to "unresolved" |
| Bridge stress envelopes (26 Nov) | Every station-read separation survives both envelopes. Each gap is re-bridged both ways. The largest half-width is 6.5 m (B, hold) and 2.5 m (B, kinematic). Mixed all-gap scenarios exceed the envelope by ≤ 0.03 m, so it is a scenario sensitivity |
| Driver-specific station shifts (26 Nov) | T1 entry-reference speed breaks at 2 m (LEC, constant), T2 at 5 m (RUS); all others survive 8 m |
| Spacing caps 60 / 40 m; flagged-lap exclusion (26 Nov) | No verdict changes |
| Track evolution (post hoc) | No timing verdict changes |
| Frozen-frame removal (final review) | The 11 "exceeds" are unchanged and the chance calibration is unchanged. One downstream station (T11–T12, 50 m) loses its separation; T11–T12 changes from "reverses" to "emerges" |
| Minimum-speed quantisation | Differences < 2 km/h never interpreted (none reached "exceeds") |

**Protocol changes** are listed, with reasons and effects, in the [change record](protocol.md#change-record), as A pre-specified, B corrections and C exploratory. All were made after the first run, and all are conservative or diagnostic:
1. all methods required for every descriptor;
2. the coupled association replaced;
3. two profile classes added;
4. a post-hoc evolution adjustment;
5. post-hoc diagnostics.

## 9. Confounders, limitations and negative findings

1. **Car, power unit and driver are inseparable.** Mercedes and Ferrari differ in power delivery, 2026 energy deployment, drag and set-up. No difference here is attributed to driver skill.
2. **Laps are not condition-equivalent.**
   - Track evolution is −23 to −27 ms/min.
   - Tyre life is 3 against 5–8 laps.
   - Run plans and preparation laps are not observed.
   - Traffic is not observed.
3. **Laps of one driver are not independent.** They share car, set-up, tyre set within a segment, and session.
   - The lap-level relabelling calculation (§4) assumes exchangeable laps, which shared runs and tyre sets make implausible. It is a descriptive reference, and it cannot remove confounding by car, tyre use or run plan.
   - Eligible laps are the 1st to 3rd push laps on a single soft set per segment.
4. **n = 8 and 7.** This is enough for complete-separation statements at a conservative level, but not for reliable variance estimates or formal intervals for every contrast. Ranges are reported instead.
5. **Registration is unvalidated between timing lines.**
   - Driver-specific systematic offsets are shown here at the lines (§4.4, §6.3).
   - Station-dependent quantities, such as exit and zone-end speeds and event stations, carry these uncertainties.
6. **Sampling.** At ~4 Hz, event brackets are typically 10–30 m wide (longer where widened across removed data), and minimum speed is quantised to 1 km/h.
7. **Signals that are not measured:** brake status is binary, throttle is not torque, acceleration is derived, and the racing line is not observed.
8. **Negative findings:**
   - the pre-T3 "brake application" was a stale-frame artefact and is withdrawn (§4.2);
   - the T11–T12 "reversal" (LEC faster 50 m after the exit) was a frozen-data artefact in RUS's feed and is withdrawn (§5);
   - RUS's car feed freezes at fixed track locations (before T3 and at the T11–T12 exit) on most laps, and the M04 rules caught only 24 of 78 unreliable RUS samples;
   - the first chance calibration ("0.05 expected") was misinterpreted and is replaced (§4);
   - M04's minimum-speed gaps at T16 and T5–T6 do not repeat;
   - no braking or exit event separates;
   - the pre-specified exit-to-gain association is invalid because it is mathematically coupled;
   - averaging laps does not remove driver-specific registration error;
   - no corner-level time difference is resolved.
9. **One session, development data.** No reserved validation or sealed-test session was opened or downloaded.

## 10. Implementation, tests and reproducibility

**Code:** [`src/apex/repeatability/`](../../../src/apex/repeatability/). It is pure numpy and pandas with no FastF1 import; it reuses `apex.corners` and `apex.alignment` unchanged.

| Module | Responsibility |
|---|---|
| `eligibility.py` | Rules R1–R8, push-pace reference, majority compound, cohort counts, the A/B/C feasibility gate |
| `stats.py` | Lap-level summaries, bracket-aware separation, exact permutation reference, LOO stability, contrast tables, multi-method verdicts, segment signs, Theil–Sen, Spearman |
| `downstream.py` | Downstream zone and station rules, sample-supported interpolation, profile classes |
| `timing.py` | Zone times, the bounded section-time threshold, method offsets (pooled and by driver), registration error at the official lines |

**Scripts:**
- [`scripts/m05_repeatability.py`](../../../scripts/m05_repeatability.py) runs the Phase A audit (FastF1-facing).
- [`scripts/m05_analysis.py`](../../../scripts/m05_analysis.py) runs Phases B–E. It refuses to run if the gate fails.
- [`scripts/m05_figures.py`](../../../scripts/m05_figures.py) draws the seven figures and publishes them. It reuses the approved M04 figure system and team colours.

**Tests:** [`tests/repeatability/`](../../../tests/repeatability/), 35 tests, plus 4 frozen-frame tests in [`tests/corners/test_c_frozen_frames.py`](../../../tests/corners/test_c_frozen_frames.py) (detection, removal of every channel, and removed samples treated as unknown).
- the rules and their reasons, the pace reference, majority compound, the feasibility outcomes and empty cohorts;
- bracket separation, permutation values, LOO stability, small-sample behaviour, multi-method verdicts and the minimum-magnitude veto;
- segment signs and robust trend;
- downstream station rules, interpolation that uses only real samples, and every profile class;
- zone times, the threshold formula, method offsets by driver and registration error at the lines;
- the gate refusing analysis and figures when it fails;
- consistency of the published tables: unit of replication, all-method rule, units, and no clock columns;
- exact relabelling enumeration (6,435 and 1,200), and the vectorised separation rule against the scalar one;
- the proof that complete separation implies leave-one-lap-out stability.

**Results.** Locally, `python -m pytest -q` reports 261 passed (222 earlier plus 39 new; 49 warnings from inside pandas and FastF1) and `python -m ruff check .` is clean. After the 26 Nov correction: **303 passed** (42 new tests: gap-aware descriptors, supported interpolation, unsupported states, the correction pipeline and the published correction record).

**Commands** (repository root; the Baku cache and the M04 battle-A bundle are required; the corrected analysis, including the stress tests and the station sweep, takes about 4–8 minutes):

```bash
python scripts/m04_corner_atlas.py                   # M04 reference model (if not present)
python scripts/m05_repeatability.py --stage audit    # Phase A
python scripts/m05_repeatability.py --stage analyse  # Phases B-E
python scripts/m05_figures.py --publish              # figures + tables -> docs/research/m05/
python scripts/m05_review_checks.py --publish        # review checks -> results/review/ (~1 min)
```

Scratch outputs, including per-sample bundles, go to `outputs/generated/m05/` (git-ignored). Published tables contain lap-level and summary values only.

## 11. Recommended next steps

None of these is authorised; each requires an explicit assignment.

1. **Registration first.**
   - Model and correct the driver-specific station offsets visible at the official lines, for example a per-lap position bias term estimated from the S1 and S2 crossings.
   - Re-test the method ranking on held-out lines with the correction.
2. **Downstream mechanism.** Test whether the "LEC earlier, RUS later" acceleration pattern recurs on other straights and in other teams' laps. It must be treated as a car or power-unit hypothesis, not a driver hypothesis.
3. **Replication.** Repeat M05 on M03's other battles in the same session, using the same protocol.
4. **Independent sessions,** once the validation protocol is frozen and authorised.

## 12. Scientific review (15 Nov 2026): corrections and confirmations

> **Superseded in part on 26 Nov 2026 ([§13](#13-independent-audit-and-correction-26-nov-2026)):**
> - the T11–T12 downstream separation confirmed below is withdrawn;
> - "rules out lap-to-lap variation" is withdrawn;
> - registration now uses the cleaned laps.
>
> The rest of this section is kept as the 15 Nov record.

**Corrected or withdrawn:**
1. **Chance calibration.** "0.05 expected" is withdrawn. It was the pre-specified Σp upper bound for D-only separation, not an expected count of "exceeds". It is replaced by the exact permutation null of the count: mean 0.014 or 0.025, observed 11, p = 1/6,435 or 1/1,200 (§4).
2. **Leave-one-lap-out stability** is now stated to follow from complete separation. It adds no independent evidence (§3).
3. **Tyres.** "All on new softs" is corrected: one soft set per segment, new at stint start, and eligible laps are the 1st to 3rd push laps on it (§2).
4. **Track evolution** is now reported with Sen 95 % intervals and described as a session-time trend (§2).
5. **The pre-T3 "brake application" is withdrawn** as a stale-frame data artefact. No braking-event descriptor is affected (§4.2).
6. **Frozen car-feed frames** (final review): a broader rule removes 2-sample freezes, the first sample of each frozen run and the sample after it, from every car channel. The T11–T12 "reversal" is withdrawn (§5), and M05-01, M05-02, M05-03 and M05-06 were regenerated. M05-03 now shows removed samples as grey ×. The 11 "exceeds", the chance calibration, the T16 findings and the separation 400 m after T16 are unchanged.

**Confirmed:**
1. **Eligibility.** 8 RUS and 7 LEC laps (Q1 2/2, Q2 3/3, Q3 3/2) all pass rules R1–R8, with no failing reason recorded.
2. **The 11 "exceeds" contrasts.** They are unchanged and keep their sign in every segment. Four repeated observations remain (§4.1).
3. **Downstream.** The separated stations at T11–T12 (200 m, RUS) and T16 (400 m, RUS) hold in every segment under every method (§5).
4. **T16.** Gear choice and an engine-speed difference of about 1,900 rpm are measured and fully repeatable. The interpretation is bounded by the 2026 regulations and by unobservable energy states (§4.5).
5. **Lap time.** All 10 zone allocations remain unresolved, and no corner-level time gain is attributed (§6).

**Unchanged:** every pre-specified rule and all M04 results. The M04 stale-sample rule is unchanged too; the new rule is a separate function.

**Added:**
- `scripts/m05_review_checks.py` and `results/review/`;
- two functions in `apex.repeatability.stats` (`relabelings` and `separation_under`) with their tests;
- `frozen_frames`, `unreliable_samples` and `drop_samples` in `apex.corners.telemetry`, with tests; `results/unreliable_samples.csv`.

**References:**
- [FIA 2026 F1 Regulations, Section C (Technical), Issue 17, 28 April 2026](https://api.fia.com/system/files/documents/fia_2026_f1_regulations_-_section_c_technical_-_iss_17_-_2026-04-28.pdf): Articles C5.2.7, C5.2.8 and C9.6;
- [FIA, *Refinements to the 2026 FIA Formula 1 regulations agreed by all stakeholders*, 20 April 2026](https://www.fia.com/news/refinements-2026-fia-formula-1-regulations-agreed-all-stakeholders).

## 13. Independent audit and correction (26 Nov 2026)

**What happened.**
- An independent, read-only Codex audit of this chapter (commit `2464abc`) reported seven findings.
- The owner reopened M05 for a controlled correction. It was carried out under the [Claude × Codex protocol](../../agent-collaboration.md), with three bounded review cycles.
- The full record is in [`correction-2026-11-26.md`](correction-2026-11-26.md). The rule changes are [protocol amendments D1–D8](protocol.md#d-amendments-after-the-independent-audit-26-nov-2026). The 15 Nov chapter is [archived unchanged](archive/2026-11-15-original/README.md).

**Corrected:**
1. **F1 · Registration.** Registration now uses the cleaned laps. Frozen speeds had moved B zone times by up to 118 ms. C and D, which use the position feed, moved by ≤ 0.13 ms.
2. **F3 · Interpolation.** No speed is interpolated across removed samples.
3. **F4 · Events.** Events, sustain, acceleration and time shares respect gaps. Out-of-range throttle is unknown.
4. **F7 · Unsupported states.** These are now explicit.

**Reinterpreted:**
- **F2:** the relabelling calculation is a descriptive reference.
- **F5:** method agreement is a sensitivity check.
- **F6:** the T15 wording.

**Effect:**
- **The 11 corner contrasts stand.** They hold in every segment and through the stress tests. Two fixed-station entry speeds are sensitive to driver-specific shifts of 2–5 m.
- **T16 +400 m stands.**
- **T11–T12 +200 m no longer separates under all four methods,** and T11–T12 is unresolved.
- **The statistical language is narrowed.**
- **No timing verdict changes.**
- **M04 is unaffected:** regenerating it reproduces its published tables.

**Outside this correction.** The published M04 battle C `corner_markers.csv` carries provider marker coordinates that the current M04 script deliberately does not redistribute (station values identical). By owner decision (26 Nov 2026) the original file is kept unchanged.

**Status:** awaiting the owner's approval. Not independently validated.
