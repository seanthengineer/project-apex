# M05 analysis protocol (pre-specified)

**Written:** 14 Nov 2026, before any multi-lap corner descriptor, downstream speed or zone time was computed for the candidate laps.

**Known at the time of writing:** only the M04 lap list for Russell and Leclerc, which gives lap number, lap time and the M02b alignment-eligibility flags. No corner-level value of any non-M04 lap had been inspected.

Any later change to this protocol is listed in the [change record](#change-record), with its reason and the date it was made relative to the results.

## 1. Session, drivers and reference frame

**Session:** 2026 Azerbaijan Grand Prix qualifying. This is the M03/M04 development session, already cached; no other session is used.

**Drivers:** George Russell (Mercedes) and Charles Leclerc (Ferrari), the M04 pole pair.

**Reference frame:** the M04 battle A circuit model is reused unchanged:
- the reference line, timing-line stations, reference speed profile and zones Z1–Z10 are all built from other teams' laps, so neither driver's laps shape them;
- registration uses the four M04 methods, B, C, D and E-path; **D is primary** and the other three are sensitivity checks.

## 2. Lap inclusion rules (applied per lap, in order)

| Rule | Criterion | Source |
|---|---|---|
| R1 Identity | FastF1 lap with a lap time and all three sector times. The three sectors must sum to the lap time to the millisecond. | FastF1 laps |
| R2 Validity | Not deleted: neither the provider `Deleted` flag nor a race-control deletion message matched to the lap (M03 rules). `IsAccurate` must be true. | FastF1, race control |
| R3 Running | Not a pit-in or pit-out lap. | FastF1 |
| R4 Push pace | Lap time ≤ **1.03 ×** the driver's own fastest lap passing R1–R3. Sensitivity runs at 1.02 and 1.05. | FastF1 |
| R5 Track status | No red flag (5), safety car (4) or VSC (6, 7) during the lap. A lap with a yellow status code (2) stays in **only if** the M04 marshal-sector exposure check (method D, ±1 s) shows it did not pass a flagged sector while flagged. | track status, race control |
| R6 Telemetry | Complete coverage under the M02b checks, without their "green throughout" rule (replaced by R5): all four timing events present, a position sample within 0.75 s of each, and no zero-filled samples. The largest car-sample gap inside the lap must be ≤ 1.5 s. | car and position data |
| R7 Incidents | No race-control incident message naming the driver whose incident time falls inside the lap (M03 parser, ±2 s). | race control |
| R8 Compound | The compound is recorded. The primary cohort is laps on the driver's majority compound; other compounds are reported separately. | FastF1 |

**Not excluded, but recorded:**
- **Stale repeated samples.** They are excluded sample by sample, as in M04.
- **Tyre age and fresh or used tyres.**
- **Qualifying segment,** from the M03 segment boundaries.
- **Session time.**
- **Traffic is not observable** beyond race-control messages. This is stated as a limitation.

## 3. Comparability strata

- **Every lap carries** its segment (Q1, Q2, Q3), session time and tyre life.
- **Primary between-driver comparison:** all eligible laps of each driver, pooled across segments, with segment shown on every figure.
- **Stratified check:** within each segment where both drivers have ≥ 2 eligible laps. A pooled result that is not reproduced in any segment is reported as **segment-confounded**.
- **Track evolution check:** within-driver lap time against session time (Theil–Sen slope), reported with the laps' segments.

## 4. Feasibility classification (fixed before the audit)

| Outcome | Criterion |
|---|---|
| **A. Repeatability study** | Each driver has **≥ 5** eligible laps on the same compound, **and** both drivers have **≥ 2** eligible laps in each of **≥ 2** common segments, so a segment effect can be seen within replication. |
| **B. Exploratory pilot** | Each driver has ≥ 3 eligible laps, but A is not met. |
| **C. Inadequate** | Either driver has < 3 eligible laps. |

**Reasoning:**
- n = 5 is the smallest per-driver count at which complete separation of two drivers' lap values has an exact two-sided permutation probability below 0.01 (2 / C(10, 5) = 0.0079) under exchangeability.
- Three laps cannot estimate a variance reliably. That is why three is the floor for a pilot, not for a study.

## 5. Statistics (unit of replication = lap)

**Per driver, descriptor and zone:** n, the individual lap values, the median, and the range. The IQR is added for n ≥ 5. A **lap's telemetry samples are never treated as independent observations.**

**Between-driver contrast:** Δ = median(A) − median(B), with A = RUS and B = LEC.

**Within-driver scale:** the pooled within-driver standard deviation s_w (df = n_A + n_B − 2). It is descriptive only. The ratio |Δ| / s_w is reported.

**"Exceeds within-driver variation"** means all three of the following hold:
1. **Complete separation.** Every lap value of one driver lies beyond every lap value of the other. For bracketed events the brackets are used, conservatively: max(hi) of one driver < min(lo) of the other.
2. **Every method.** For station-dependent descriptors, (1) holds under all four registration methods.
3. **Leave-one-lap-out stability.** The sign of Δ does not change when any single lap is removed.

**Probability and multiplicity:**
- The exact permutation probability of complete separation under exchangeability is p = 2 / C(n_A + n_B, n_A). It is reported with every separated contrast. **Laps are not truly exchangeable** (track evolution, segments), so p is a reference value, not a test of a causal hypothesis.
- **Multiplicity:** the number of separated contrasts is reported beside the number expected if every contrast were exchangeable (Σ p).
- **"Overlapping":** a contrast that fails (1) is reported as overlapping. Its Δ is still shown, but not interpreted.

**Minimum speed** is quantised to 1 km/h, and differences under 2 km/h are not interpreted even if separated.

## 6. Downstream analysis (exit → straight)

**Eligible zones** are those whose straight phase, from the reference exit (median calibration full-throttle station) to the zone end, is at least 300 m long. The choice depends only on reference geometry.

**Stations:** the reference exit plus d = 0, 50, 100, 200, 400 and 800 m, keeping only stations at least 50 m before the zone end. A dense 10 m grid is used for profiles.

**Speed at a station:** linear interpolation between the two neighbouring measured samples, stale samples excluded. The distance to the nearest real sample is recorded, and a station with no sample within 60 m is marked unsupported.

**Persistence:** Δv(d) between the driver medians, with the within-driver spread at each d.

**Classification of each zone's profile:** for each d, the separation rule of §5 is applied, and each profile is then classified as one of:
- **persists:** separated at the exit station and at every station out to the furthest supported one;
- **fades:** separated at the exit station, but not at the furthest supported station;
- **emerges:** not separated at the exit, but separated at a downstream station;
- **unresolved:** not separated anywhere.

**Association:** within each driver, Spearman ρ between exit speed and the speed gain v(d) − v(exit) across laps. Using the gain avoids correlating v(exit) with a quantity that contains it. This is reported as exploratory, with n.

## 7. Timing

**Exact (no model):**
- per-lap official sector and lap times;
- within-driver spread;
- between-driver contrasts under the §5 rule, where the "every method" condition does not apply.

**Model-dependent, per lap and zone:** each zone's time is t(zone end) − t(zone start) under each method.

**Registration repeatability:**
- for each zone and lap, the method spread of the zone time;
- across laps, the mean and SD of (zone time with method m) − (zone time with D), which separate systematic from random method disagreement.

**Bounded section-time statement.** A between-driver zone-time difference is reported as supported only if all of the following hold:
- it is separated under all four methods;
- the methods agree on the sign of Δ;
- min |Δ| over methods exceeds 2·√(π/2·2σε²/n_A + π/2·2σε²/n_B), with σε = 56.9 ms (Baku held-out SD of D). That is twice the standard error of a difference of medians when each zone time carries two independent crossing errors.

Systematic registration errors that differ between drivers are **not** covered by this bound. That limitation is stated with every such statement.

## 8. What will not be done

- Download other sessions to increase n.
- Re-run the 30-minute held-out timing study.
- Rank drivers by "skill".
- Interpret correlation as causation.

## Change record

The protocol text above (sections 1–8) is reproduced as it was **pre-specified** on 14 Nov 2026. Everything that changed afterwards is recorded below, in three categories, and nothing is overwritten.

### A. Pre-specified (fixed before any corner result was seen)

- **Cohort and inclusion:** rules R1–R8, the push-pace limit (1.03, with sensitivity at 1.02 and 1.05) and the comparability strata (§1–3).
- **Feasibility thresholds:** A / B / C (§4).
- **Statistics:** the lap as the unit, complete separation with brackets, the all-methods condition for station-dependent descriptors, leave-one-lap-out stability, the 2 km/h minimum-speed floor, and the exchangeability reference probability per contrast (§5).
- **Downstream:** the zone rule (straight ≥ 300 m), the station offsets, the 60 m support rule and four profile classes (§6). The exit-to-gain association is listed under B.
- **Timing:** zone times, registration repeatability and the bounded section-time rule (§7).

### B. Corrections (made after the first run because a calculation or interpretation was invalid)

1. **All four methods are required for every descriptor** (§5, condition 2). Made 14 Nov 2026, after the first run.
   - **Problem.** The all-methods condition was implemented for bracketed events only. But speeds read at a reference station (approach, exit-reference and zone-end speed) also depend on registration, and so do sampled extremes, through which samples fall inside a zone.
   - **Effect.** With the condition applied to bracketed events only, **13** contrasts were "exceeds". With the corrected rule, **11** are. The T7 and T15 exit-reference speeds separate under D only. Both counts are kept in the record.
2. **The exit-to-gain association was replaced** (§6). Made 14 Nov 2026.
   - **Problem.** The gain v(d) − v(exit) contains −v(exit). Error in the exit speed therefore produces a negative correlation by construction: across 24 driver × zone × distance cases, the median ρ is −0.89 (range −1.00 to +0.19; after frozen-frame removal).
   - **Change.** It was replaced by Spearman ρ between v(exit) and v(d). The coupled values are kept in `downstream_association.csv` (column `spearman_exit_vs_gain_coupled`).
   - **What the replacement can establish.** Only whether laps with a higher exit speed also tend to be faster at d, within one driver and with n = 7–8. It is still affected by shared measurement error, and it cannot establish causation.
3. **The chance calibration was replaced** (§5 and the report). Made 15 Nov 2026, in scientific review.
   - **Problem.** The pre-specified multiplicity reference Σp (§5), 156 × 2/C(15, 7) = 0.05, was reported as "0.05 expected by chance". That sum is an upper bound for the number of D-only separations in tie-free data under unstratified exchangeability. It is not the expected number of "exceeds", and it ignores segment structure.
   - **Change.** It was replaced by the exact permutation distribution of the **count** of "exceeds" (`results/review/chance_calibration.csv`).
4. **The tyre statement was corrected** (report §2). Made 15 Nov 2026.
   - **Problem.** "All laps on new softs" was wrong. FastF1 `FreshTyre` is the timing-app "New" flag of the set **at stint start**. Each driver ran one soft set per segment, and the eligible laps are the 1st to 3rd push laps on that set (tyre life 3–8).
   - **Effect.** No rule or verdict depends on this; the interpretation and the confounder list were corrected.
5. **An observation was withdrawn** (report §4.2). Made 15 Nov 2026.
   - **Problem.** The "brake application on the straight before T3" (RUS, 4 of 8 laps) occurs inside or at the end of stale car-feed frames. Speed and RPM are frozen across samples, then jump 5–11 km/h; throttle reads 100% (104% once) at the same time.
   - **Effect.** It is a data artefact, not a driver input. Masking brake samples next to stale frames changes **no** braking-event descriptor, under any method, on any lap.

6. **Frozen car-feed frames are now removed from every car channel.** Made 15 Nov 2026, in the final review.
   - **Problem.** The M04 stale-sample rules (≥ 3 identical samples, or a jump above 2.5 g) missed most frozen frames. RUS's feed repeats identical speed, RPM and gear for 2–4 samples at fixed track locations on most laps, and only 24 of 78 unreliable RUS samples were caught. Inside these frames brake and throttle are also unreliable.
   - **Change.** A new rule, `frozen_frames`, covers every run of ≥ 2 identical samples, its first sample and the sample after it. All car channels of these samples are removed and treated as unknown. The M04 rule is unchanged.
   - **Effect.**
     - The 11 "exceeds" and the chance calibration are unchanged.
     - **T11–T12 at 50 m (LEC +11.3 km/h, separated) becomes −6.1 km/h, overlapping, so the "reverses" classification is withdrawn** in favour of "emerges".
     - Small value shifts with no verdict change: Z8 zone-end speed +7.35 → +7.53 km/h; Z5 lowest-speed location +2.3 → +0.4 m.

### C. Exploratory and post-hoc (motivated by observed results; descriptive, no confirmatory weight)

1. **Two profile classes, "reverses" and "persists-intermittent"** (14 Nov). They were added after the T11–T12 pattern was seen.
2. **Track-evolution adjustment of sector times** (14 Nov). It changes no verdict.
3. **Registration diagnostics** (14 Nov): registration error at the official lines by method and driver; per-driver method offsets; where each M04 lap ranks.
4. **Review checks** (15 Nov; `scripts/m05_review_checks.py`, `results/review/`):
   - the exact null distributions of the "exceeds" count;
   - lap stint context, and Sen 95 % intervals for the session-time trend;
   - T16 gear and RPM, effective gear ratios and gear changes;
   - downstream results by segment and method;
   - the sample-level audit of the pre-T3 brake samples;
   - a team-mate context check (ANT, Mercedes; HAM, Ferrari) on their push laps under the same pace rule. This is outside the pre-specified cohort and descriptive only.

### D. Amendments after the independent audit (26 Nov 2026)

**Context.** An independent, read-only Codex audit of the published M05 (commit `2464abc`; job `task-mwxa8ai7-cmwox7`) reported seven findings, F1–F7. The owner reopened M05 for a controlled correction on 26 Nov 2026. Every amendment below was made **after all results were known**.

**What stays unchanged.**
- Sections 1–8 and change-record entries A, B and C above are unchanged.
- Each amendment is classed as a correction (the published calculation did not do what its definition said) or as a sensitivity / interpretation addition.
- Details, evidence and effects: [correction record](correction-2026-11-26.md).

**Corrections.**

1. **D1. Unreliable car samples are removed before registration (F1).**
   - **Problem.** The published pipeline registered every lap from the raw car speed and removed frozen samples only afterwards. B and E-path therefore integrated frozen speeds. On RUS lap 25, zone times changed by up to 117.6 ms under B (90.7 ms on RUS lap 8).
   - **Rule.** Registration now uses the cleaned lap. Across each removed interval, the speed integral is a linear bridge in time, which is a model estimate.
   - **One quality mask.** The M04 stale rules are re-applied to the cleaned lap until no new sample is flagged (no sample was flagged in this cohort).
2. **D2. No interpolation across removed or invalid samples (F3).**
   - **Rule.** A speed read at a station or time (approach reference, exit reference, zone end, downstream stations, the 1 s acceleration endpoint, figure grids) is supported only if its two bracketing samples are adjacent in time with nothing removed between them. Exact sample hits are kept.
   - **Unsupported values are unknown.**
   - **Unchanged:** the 60 m nearest-sample rule (§6).
3. **D3. Gap-aware event semantics (F4).**
   - **Known samples.** Transitions are found on each channel's sequence of known samples. Out-of-range throttle is unknown.
   - **Unobserved intervals.** An interval is unobserved if it contains removed or unknown samples, or exceeds **0.6 s** (about the p99 of raw in-lap spacing).
   - **Brackets.** A bracket may span unobserved data when its two ends have opposite states. It is widened where unobserved data could hide a superseding transition. An event that could be wholly hidden is "ambiguous", never "absent".
   - **Sustained full throttle** needs verified, contiguous support. A start at the minimum is reported as left-censored, and a start cut short by the zone end as truncated.
   - **Derived quantities.** Derived acceleration is computed per contiguous block. Time shares use observed intervals only.
4. **D4. Explicit unsupported states (F7).**
   - **All-method verdicts.** An all-method verdict needs all four methods to have ≥ 2 supported laps per driver; otherwise it is "unsupported".
   - **Profile classes.** A downstream profile class that is relative to the exit needs a supported exit station; otherwise it is "exit-unsupported".
   - **Schema.** Descriptor tables have a fixed schema.

**Sensitivity and interpretation (no confirmatory weight).**

5. **D5. Interpreting the permutation calculation (F2).**
   - **Status.** The lap-level counts (1/6,435 and 1/1,200) are exploratory **relabelling references** under an exchangeability assumption that shared runs, tyre sets and session time make implausible. They do not rule out lap-to-lap variation as an explanation.
   - **Run-level reference, added as a descriptive check.** The unit is one driver's run on one soft set: 6 runs, smallest attainable tail fractions 2/20 and 2/8.
   - **Also added:** paired within-segment contrasts, with leave-one-segment-out.
6. **D6. Bridge stress tests (F1).** Each removed interval is re-bridged with its extreme monotone speed history. Two limits are used:
   - **kinematic:** acceleration ≤ +1.5 g and deceleration ≤ 6 g;
   - **hold:** unlimited acceleration.

   Each gap is re-bridged on its own in **both** directions ('early' and 'late') under each limit. The larger station effect per gap is summed over gaps, which gives the worst sign per target. The envelope is checked against mixed all-gap scenarios (all early, all late, alternating); any excess is reported, so it is a scenario sensitivity, not a proven bound. Station-read speeds are judged as intervals under the 60 m support rule.

   A position-based consistency check compares the progress across each gap with the linear bridge. Because C and D still use car speed for projection and weights, it is not fully independent.
7. **D7. Driver-specific station perturbations (F5).**
   - **Shifts:** one driver's stations, by 1, 2, 3, 5 and 8 m, as a constant or as a tent (zero at the start, S1, S2 and finish lines).
   - **Reported:** for every headline verdict, the smallest shift that breaks it.
8. **D8. Wording (F5, F6).**
   - **Method agreement** is a sensitivity check across four related registrations, not four confirmations.
   - **The 104 ms bound** is a model-based resolution screen under independent errors.
   - **T15 "approach speed"** is the highest sampled speed before detected deceleration. It is not the speed at brake application, and it does not imply equal minimum speeds.
