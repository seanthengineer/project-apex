# M09 report: advanced corner performance analysis

**Status.** M09 is merged into `main` as an **owner-approved engineering release** under [publication policy v2.0](../../../engineering/publication-policy.md) ([PR #9](https://github.com/seanthengineer/project-apex/pull/9), 3 December 2026). The six-session results remain development research, **not independently scientifically validated**. Protocol v1.0 with amendments M09-A1 to M09-A4 ([`protocol.md`](protocol.md)) is preserved. Three review cycles and an exceptional audit did not confirm closure under the original criteria. The bounded v2.0 release review returned "REVISED M09 RELEASE: BLOCKED"; B1 and B2 were corrected and tested afterward, but not independently re-reviewed. The owner accepted those corrections for release without changing the historical verdicts (section 9.4).

**What this report is not.** It makes no corner-level time claim and no causal claim. A minimum-speed location is the location of the lowest *sampled* speed, not a geometric apex. Brake is a binary status, not pressure, and throttle is the pedal channel, not wheel torque.

The figure gallery is in [`README.md`](README.md). The tables behind every number are in [`results/`](results/README.md).

---

## 1. Objective

In M04 to M08 I learned that the binding constraint on corner analysis is registration: putting two laps on a common distance axis accurately enough to say where along a corner they differ. M09 asks what can still be measured honestly at that resolution, across circuits that APEX had not studied.

For every corner zone of every analysed lap I measure six phases:

| Phase | What is measured |
|---|---|
| Approach | the speed at the reference entry and the highest sampled speed before deceleration |
| Braking | the final lift, the braking onset and the deceleration onset, each as a sampling bracket |
| Minimum-speed region | the lowest sampled speed, its location and the gear there |
| Recovery | the throttle pickup and the full-throttle point |
| Exit | the speed at the reference exit station |
| Following straight | the speeds at the exit + 0, 50, 100, 200, 400 and 800 m, where the straight is long enough |

Then I ask three kinds of question:

- **Descriptive.** Which deciding-lap differences keep one direction under all four registration methods? Which repeat across the drivers' other laps? Where along a straight does a speed difference appear, persist or fade?
- **Inferential, pre-registered.** Three association hypotheses, H1 to H3, with decision rules fixed before any panel session existed (protocol section A).
- **Governance.** Can every published number be traced to a qualified measurement, with its eligibility derived rather than asserted?

## 2. Dataset selection and diversity

### 2.1 Prospective panel

I wrote the panel into [`dataset-ledger.md`](dataset-ledger.md) and froze it ([`panel.sha256`](panel.sha256)) before any panel session was requested. The selection rule used circuit metadata only, never results. The protected M06 validation and sealed sessions (Monza, the Hungaroring, Spa, Monaco, Interlagos) were not opened, and the firewall ran before every load.

| Slot | Session | Era | New to APEX research? | Character |
|---|---|---|---|---|
| P1 | 2020 Tuscan GP, Mugello | 2018–2021 | yes, a new venue | high-speed-dominant, permanent, elevation |
| P2 | 2024 Bahrain GP, Sakhir | 2022–2025 | **yes, as a configuration** (see 2.2) | heavy braking, long straights, permanent |
| P3 | 2026 Spanish GP, Madrid | 2026 | yes, a new venue | street, low to medium speed |
| P4 | 2024 Singapore GP, Marina Bay | 2022–2025 | no (2026 session analysed in M06 to M08) | low-speed-dominant, street |
| P5 | 2021 Saudi Arabian GP, Jeddah | 2018–2021 | no (2025 session analysed in M06 to M08) | high-speed-dominant, street |
| P6 | 2021 Mexico City GP | 2018–2021 | no (2026 session analysed in M06 to M08) | long straight, slow stadium section, altitude |

**Freeze chronology** (UTC, 3 December 2026; confirmed independently by the reviewer from commit and cache timestamps):

| Time | Event |
|---|---|
| 09:48:08 | amendment M09-A1 committed |
| 09:48:30 | panel and ledger frozen |
| 09:48:49 | first panel cache write (P1) |
| 10:06:33 | acquisition outcomes committed |

**P6 fallback.** The 2019 Mexican GP, the primary P6, was rejected by M07 at session level: its clock anchors disagree by 8.1 s (3 starts and 3 chequered flags), so the session clock cannot be established. I used the fallback that the ledger had fixed in advance, the 2021 Mexico City GP. The 2019 data reached the FastF1 cache before the rejection and is not analysed.

### 2.2 How "new" is counted, and why it matters

Criterion F.8 asks for at least three circuits not previously analysed in APEX research.

- **Mugello** and **Madrid** are new venues.
- **Bahrain** is counted as new **under the configuration definition**. APEX had analysed only the Outer layout of the Sakhir venue (the 2020 Sakhir GP, in M06), never the Grand Prix layout. The ledger recorded that definition before acquisition.
- **Bahrain is not a new venue.** Under a venue-only reading the panel has two new venues, one short of F.8. I report F.8 as met under the definition frozen in the ledger, and I state the venue-only shortfall wherever F.8 is cited.

### 2.3 Battles

M03 discovery and the M07 backend found three battles per session: A (pole), B (the Q3 cut) and C (the Q2 cut). That gives 18 battles.

| Session | A (pole) | B (Q3 cut) | C (Q2 cut) |
|---|---|---|---|
| P1 Mugello | HAM L10 vs BOT L8, 59 ms | SAI L11 vs NOR L11, 118 ms | VET L5 vs GAS L5, 53 ms |
| P2 Sakhir | VER L16 vs LEC L18, 228 ms | PIA L11 vs TSU L11, 7 ms | MAG L5 vs BOT L5, 110 ms |
| P3 Madrid | NOR L18 vs ANT L19, 11 ms | LIN L14 vs HUL L12, 19 ms | ALB L8 vs SAI L8, 5 ms |
| P4 Marina Bay | NOR L15 vs VER L17, 203 ms | ALO L11 vs ALB L11, 24 ms | OCO L8 vs RIC L5, 127 ms |
| P5 Jeddah | HAM L22 vs BOT L23, 111 ms | GIO L14 vs RIC L15, 52 ms | ALO L9 vs LAT L8, 233 ms |
| P6 Mexico City | BOT L18 vs HAM L17, 145 ms | NOR L13 vs VET L15, 273 ms | OCO L4 vs ALO L4, 326 ms |

The margins are official lap-time differences. They are not decomposed into corners anywhere in M09.

**All 18 battles are `limited`.** The common reason is `fia_unverified`: no FIA final qualifying classification is registered for these sessions, so the classification rests on FastF1 (Jolpica-Ergast) results only. That is a provenance limitation of the classification, not a sign that it is wrong.

Other recorded limitations, per battle, are in each session's `manifest.json`:

| Limitation | Battles |
|---|---|
| a thin reference entry or exit station | Marina Bay; Mexico City Z7 |
| red-flag context | Marina Bay A; Mexico City C |
| circuit markers unavailable | Madrid |
| unclassified drivers in Q1 | Madrid C |
| removed telemetry on RIC's lap | Jeddah B |

In addition, every battle carries `zone_times_unresolved` by M07 design.

## 3. Measurement methodology and governance

### 3.1 Measurement chain

1. **Session preparation.** The M07 backend prepares each session once. It runs:
   - the firewall;
   - battle discovery;
   - M05 lap cleaning (frozen car-feed frames removed *before* registration);
   - per battle: the circuit reference built from other teams' laps, the zones, and the deciding-lap pair.
2. **Registration.** Every analysed lap is registered to the shared reference by four related methods: B, C, D and E-path, with D as the primary.
3. **Readings.** Each phase quantity is read under every method. An event is read as a sampling bracket (the event happened somewhere between two retained samples). A station read needs two time-adjacent retained samples at most 0.6 s apart with nothing removed between them. Nothing is interpolated, held or differentiated across removed samples.
4. **Qualification.** Each measurement passes through the evidence gate (`apex.corner_analysis.evidence_gate`) with the checks its use requires:
   - car-feed continuity;
   - position-reference integrity;
   - registration agreement;
   - for locations, target-lap position integrity.

   The outcome is a measurement status (qualified, qualified with flags, not assessed, disqualified). Eligibility is derived by `apex.evidence.authorize` and can only be restricted afterwards.
5. **Comparison.** A deciding-lap comparison (A minus B) takes an **alignment outcome**:

   | Alignment outcome | Meaning | Eligibility ceiling |
   |---|---|---|
   | robust | same direction under all four methods | conditional (one lap pair, rule R1) |
   | alignment-sensitive | resolved under some methods only | exploratory |
   | reversed | opposite directions between methods | prohibited |
   | within resolution | not resolved under any method | prohibited as a direction |
   | a method unsupported | | exploratory |

6. **Cohorts.** A cohort contrast uses the M05 rule: complete separation of the two drivers' eligible lap values under all four methods.

### 3.2 Amendments, disclosed

| Amendment | Written | Changes | Effect on results |
|---|---|---|---|
| **M09-A1** | before any panel request | fixed the operational details of H1 to H3 and the showcase selection rule | defines the evaluation |
| **M09-A2** | **after** every M09.5 result had been seen; frozen before the re-analysis | corrected three verified defects against requirements already in the protocol: the minimum-search domain (C.3), derived readers across removed data (F.4), provenance (G.1) | 260 minimum speeds and 260 gears now carry the limitation "search domain partly unobserved"; 259 of each moved from supported to conditional (one of each was already conditional for another reason); no H1 to H3 item or verdict changed |
| **M09-A3** | after the A2 results; frozen before regeneration | completed the G.1 provenance on downstream reads, downstream comparisons and rows that never reach the gate | provenance columns only; no value, status, eligibility, item or verdict changed |
| **M09-A4** | after the A3 results (review cycle 2); frozen before regeneration | gave the 367 deciding-lap rows that are not compared (300 model-derived quantities with no evidence use and 67 event locations where the event is absent on a lap) their session, other lap, use, claim class, unit, basis and versions | provenance columns of those 367 rows only; every compared row, H1 to H3 item and verdict unchanged |

**Scope of A2.2.** The gap mask for derived readers covers the M09 reader path. The shared M04 descriptor module (`apex.corners.descriptors`) is unchanged and still differences across gaps when it is called directly; M09 never calls it that way. The A2.2 zone-end guard is defensive: on this panel the gap-aware descriptor already withholds any full-throttle sustain that crosses removed data, so the guard never fires. It is tested directly.

No threshold, definition, hypothesis, item rule or decision rule was changed after results were seen.

### 3.3 What the panel supports (F.9)

Every measurement, comparison and cohort contrast row is counted, including those withheld, and the script asserts that each row is counted exactly once. Per session, battle and use, see [`results/evidence_counts.csv`](results/evidence_counts.csv).

| Level | Table | Rows | Supported | Conditional | Exploratory | Prohibited | Not applicable |
|---|---|---|---|---|---|---|---|
| measurement | corner phases | 16,695 | 5,598 | 8,134 | 2,555 | 106 | 302 |
| measurement | downstream stations | 2,941 | 1,603 | 1,286 | 0 | 52 | 0 |
| comparison | corner phases | 2,250 | 0 | 558 | 325 | 1,000 | 367 |
| comparison | downstream stations | 355 | 0 | 114 | 103 | 138 | 0 |
| cohort contrast | corner phases | 1,170 | 0 | 76 | 42 | 1,052 | 0 |
| cohort contrast | downstream stations | 248 | 0 | 0 | 0 | 0 | 248 |

- **Cohort contrasts, corner phases:** 1,128 judged, of which 76 separate under all four methods; 42 not judged (too few laps).
- **Cohort contrasts, downstream stations:** 246 judged, of which 27 separate; 2 not judged. No gate is applied to these contrasts (they are H3 inputs and descriptive profiles), so they are counted as not applicable. Under publication policy v2.0 the higher driver of a separated downstream station is named only as an Exploratory, one-session observation (Figure D and 5.2).
- **Not applicable comparisons:** the 367 deciding-lap quantities that are not compared, for two different reasons:
  - 300 are model-derived quantities (peak deceleration and exit acceleration, D.6, 150 each). These quantities have no evidence use, so they never enter the comparison gate. In most of them both laps have a value; 12 of the 150 peak-deceleration comparisons lack one on a lap.
  - 67 are event locations where the event is absent on at least one of the two laps.

How each use fares, measurements and deciding-lap comparisons together:

| Use | Rows | Supported | Notes |
|---|---|---|---|
| speed at a station | 8,348 | 4,433 | |
| gear at a station | 2,526 | 1,915 | |
| minimum speed | 1,263 | 853 | |
| event location | 7,578 | 0 | locations are at most conditional (6,236), see 3.4 |
| derived quantities | 2,526 | 0 | peak deceleration and exit acceleration (D.6) have no evidence use and are at most exploratory |

### 3.4 Target-lap position integrity

- **Result.** Every one of the 115 analysed laps passes the label-free target-lap check: anchor, kinematic, consensus and feed lag (Figure F).
- **Why locations stay conditional.** A pass is not proof. The M08A diagnostics missed 3 of 13 displaced COTA 2018 laps, so every location is at most conditional (C.5).
- **A disclosed weakness (review finding V6).** The frozen M08 consensus statistic places its grid at the minimum coordinate of the laps passed to it, so the target lap can move the cell boundaries. I did not change that frozen code: correcting it needs an M08A amendment.
- **The audit.** [`scripts/m09_target_grid_audit.py`](../../../scripts/m09_target_grid_audit.py) recomputed the consensus statistic for every analysed lap under nine fixed grid origins:
  - no lap's flag would change;
  - the lowest minimum support was 0.985, against a flag threshold of 0.5.

  Output: [`results/target_grid_audit.csv`](results/target_grid_audit.csv).

### 3.5 R0

M08's R0 question, whether official timing-label construction leaks into lap boundaries and evaluation, remains **not resolved**.

- **Where it reaches M09.** Only through sector labels: lap eligibility, the reference built from eligible laps, and timing.
- **Effect on eligibility.** On a comparison it ties with rule R1 at conditional, so it does not change any eligibility in this report.
- **Effect on single-lap observations.** It does not reach single-lap speed, gear or throttle observations.

## 4. Individual corner analysis

**Showcase selection.** Amendment A1.5 fixed the rule before the panel existed: the pole battle of the first acquired session, and its zone with the largest reference speed drop. That is Mugello battle A, Z1 (San Donato), a drop of 165.7 km/h; the next largest is Z5 at 128.4 km/h.

**What the deciding laps show at Z1** (Figure C). HAM's lap 10 and BOT's lap 8 are compared. Of 13 quantities, three are robust; all three are conditional:

| Quantity | A minus B | Envelope (every method's sampling bracket) | Plain reading |
|---|---|---|---|
| minimum sampled speed | +7.0 km/h (difference of the sampled minima; the method values are all +7.28) | [+7.0, +7.6] | HAM higher |
| full-throttle point | +26.5 m (method D) | [+12.4, +39.0] | HAM's further along the reference |
| speed at the reference exit | −3.9 km/h (method D) | [−3.9, −3.2] | BOT higher |

The envelope spans the sampling brackets of all four methods, not only the spread between their central values.

The other ten are not resolved.
- **Nine are within resolution.** Under publication policy v2.0 (9.4) they are Measured with no resolved difference. Figure C prints a range for them only when it includes zero; for the two approach speeds it states that no difference exceeds the 2 km/h resolution.
- **The speed at the zone end is Exploratory.** It is resolved under some methods only: its envelope (−2.9 to −1.3 km/h) is negative, so BOT may have been higher there, but not every method resolves it.
- **No braking-point difference is stated.** The braking onset, lift and deceleration onset brackets of the two laps overlap within the envelope (−25.8 to +15.0 m).

**Across the panel** (2,250 deciding-lap phase comparisons):

| Alignment outcome | Comparisons |
|---|---|
| robust | 559 |
| alignment-sensitive | 255 |
| within resolution | 947 |
| reversed | 28 |
| a method unsupported | 94 |
| not compared (300 model-derived, 67 events absent on a lap) | 367 |

- **Robust comparisons by use:** 307 station speeds, 107 event locations, 89 minimum speeds and 56 gears.
- **Robust comparisons by eligibility:** 558 conditional and one exploratory (a side not assessed).
- **Downstream:** of 355 station comparisons, 114 are robust.

A robust deciding-lap difference describes those two laps. It is one lap pair, not repeatable behaviour, and it says nothing about where lap time was gained or lost.

## 5. Repeated-lap and downstream findings

### 5.1 Cohorts

| Cohort outcome | Battles |
|---|---|
| complete | 1 (Madrid A) |
| limited | 10 |
| unsupported (a driver with fewer than 3 eligible laps) | 7 |

There are 1,170 cohort contrasts. 1,128 were judged, and 76 of those separate under all four methods; 1,052 overlap. The other 42 were not judged (too few laps).

These published cohorts include the deciding laps. The H1 items in section 6 use cohorts with the deciding laps removed, so the two can differ.

**Where the 76 sit:**

| Measure | Contrasts |
|---|---|
| speed at the zone end | 19 |
| gear at the minimum | 17 |
| gear at the reference entry | 15 |
| highest speed before deceleration | 14 |
| minimum sampled speed | 6 |
| speed at the reference exit | 4 |
| approach speed | 1 |

By session: Marina Bay 27, Jeddah 24, Madrid 10, Sakhir 9, Mugello 5, Mexico City 1.

**No event location separates in any cohort of any session.** This covers the braking onset, lift, deceleration onset, minimum location, pickup and full-throttle point. It repeats the M05 Baku observation on six more sessions: at this registration resolution, repeatable between-driver differences show up in speeds and gears, not in located events.

These are single-session contrasts. Laps share runs, tyre sets and session time, so separation is a descriptive repeat, not a p-value. Each cohort claim is at most conditional.

### 5.2 Following straights

There are 51 cohort zone profiles, classified by the M05 rule:

| Profile | Zones | Meaning |
|---|---|---|
| unresolved | 31 | |
| emerges | 15 | separated somewhere downstream but not at the exit |
| fades | 2 | |
| reverses | 2 | |
| persists intermittently | 1 | |

Across all downstream stations there are 248 cohort station contrasts: 246 judged, of which 27 separate, and 2 not judged.

A downstream speed difference is an observation at a station. It is not evidence that the corner exit produced it. The "emerges" profiles show that downstream differences often appear without any separated exit speed.

**What Figure D shows of these contrasts.** At Mugello battle A, the drivers' laps separate at three stations:
- at the Z4 exit and at Z4 +50 m, HAM's laps are higher;
- at the Z5 exit, BOT's laps are higher.

Under publication policy v2.0 (9.4) these are **Exploratory** repeated observations. They come from one session, whose laps share runs, tyre sets and session time, and the downstream station reads were not passed through the evidence gate (they have no eligibility determination, 3.3). Each marker takes the higher driver's colour and role marker. At the exit station itself, the gated corner-phase contrast (speed at the reference exit, Figure E) separates at Z4 and Z5 as well and is Supported; the +50 m station has no gated counterpart.

From M09.7 until policy v2.0, Figure D drew these markers without a direction, as the earlier policy required (9.1).

## 6. Hypotheses H1 to H3

All three are associations on a development panel. The decision rule:

- **Interval:** a 95 % cluster-bootstrap interval, 10,000 resamples, seed 20261203.
- **Clusters:** battles for H1; sessions for H2 and H3.
- **Verdict:** PASS if the interval lies above zero.

| | Prediction | Verdict | Difference in proportions [95 %] | Items (class 1 vs 0) | Clusters |
|---|---|---|---|---|---|
| H1 | robust deciding-lap differences repeat in the drivers' other laps more often than non-robust ones | **PASS** | +0.208 [+0.132, +0.275] | 338 vs 708 | 11 battles |
| H2 | registration disagreement beyond the sampling brackets is more frequent at below-median event speed | **PASS** | +0.344 [+0.231, +0.430] | 2,604 vs 2,616 | 6 sessions |
| H3 | a separated cohort exit speed is followed by a +200 m speed that separates in the same direction more often than a non-separated exit speed is followed by a separated +200 m speed | **NOT EVALUABLE** | none | 3 vs 47 | 6 sessions |

The reviewer reproduced every item and every count independently.

### 6.1 H1: what the PASS does and does not show

**Repetition is judged on other laps.** An H1 item is a deciding-lap comparison. Its outcome is whether the same zone and quantity separate in a cohort built from the drivers' *other* eligible laps, with the deciding laps removed. The published `cohort_verdicts.csv` includes the deciding laps. The two can therefore differ, as at Jeddah C Z4 full throttle: repeated in H1, overlapping in the published cohort.

**Repeat rates by alignment class** ([`results/h1_strata.csv`](results/h1_strata.csv)):

| Class | Repeated |
|---|---|
| robust | 74 of 338 (21.9 %) |
| alignment-sensitive | 4 of 150 (2.7 %) |
| within resolution | 4 of 558 (0.7 %) |

**Could resolution explain H1?** The strata cannot settle it either way. They describe what the two classes contain; they do not measure how much of the association comes from difference size.

1. The non-robust class is dominated by within-resolution items: 558 of 708. A difference too small to resolve on the deciding laps can hardly separate across laps. Yet removing them changes the gap little: robust against alignment-sensitive alone is 21.9 % against 2.7 %, a gap of 19.2 percentage points against 20.8 for the full classes.
2. Gears supply 30 of the 74 robust repeats. Every robust gear difference is at least one gear, and no equal-gear item can repeat (0 of 133).
3. In the smallest size band of station speeds (|Δ| up to 2 km/h), the classes repeat at similar rates:

   | Class | Repeated |
   |---|---|
   | robust | 2 of 24 |
   | alignment-sensitive | 2 of 33 |
   | within resolution | 3 of 75 |

4. Locations almost never repeat: 2 of 462 location items. One is robust (Jeddah battle C, Z4, full-throttle point) and one is within resolution.

**What the PASS supports.** A deciding-lap difference that survives all four registrations is more likely to recur in the same drivers' other laps. The robust versus alignment-sensitive contrast alone (21.9 % against 2.7 %) carries the same sign.

**What it does not support.** That the robustness classification adds information beyond the size of the difference relative to resolution, or that it does not. The strata cannot separate the two (the alignment-sensitive class has only 150 items and 4 repeats), and I did not pre-register a test that could.

### 6.2 H2: does it follow mechanically from the bracket definition?

**Partly.** The strata describe the composition of the two classes; they do not measure how much of H2 the definition accounts for. A location bracket is the distance between two samples, so its width is roughly the speed times the sample interval. A fixed disagreement in metres therefore exceeds a narrow low-speed bracket more easily than a wide high-speed one. That part of H2 follows from the definition.

**Disagreement within bracket-width bands** ([`results/h2_strata.csv`](results/h2_strata.csv)):

| Bracket width | Low speed | High speed |
|---|---|---|
| 10 m or less | 694 of 1,062 (65.3 %) | 7 of 36 (19.4 %) |
| 10–15 m | 217 of 1,047 (20.7 %) | 18 of 483 (3.7 %) |
| 15–20 m | 12 of 262 (4.6 %) | 3 of 1,252 (0.2 %) |
| over 20 m | 0 of 233 | 0 of 845 |

In each band up to 20 m, low-speed events disagree more often. Above 20 m neither class shows any disagreement (0 of 233 and 0 of 845). Most high-speed items sit in the wide bands, where disagreement is almost never disclosed. Within each band the two classes still differ in bracket width and in event mix, so these within-band rates do not separate the bracket definition from other explanations. How much of H2 the definition carries remains unresolved.

**Event type is a second confound.** Throttle pickups and minimum locations dominate the low-speed class; lifts and braking onsets dominate the high-speed class. Within one event type the low-speed rate is still higher:

| Event type | Low speed | High speed |
|---|---|---|
| braking onset | 43 of 138 (31.2 %) | 9 of 742 (1.2 %) |
| full-throttle point | 175 of 741 | 2 of 116 |

**What the PASS supports.** At low local speed the four registrations disagree beyond their sampling brackets more often than at high speed, and the same direction holds within each bracket-width band up to 20 m.

**What it does not support.** A claim about absolute registration error in metres, a measure of how much of H2 the bracket definition or the event mix accounts for, or that low speed itself is the mechanism.

### 6.3 H3: not evaluable

Only three cohort exit speeds separate: Mugello A Z4 and Z5, and Jeddah C Z2. The rule needs 20 per class.

- **Separated exits:** 1 of 3 are followed by a +200 m speed that separates in the same direction.
- **Non-separated exits:** 5 of 47 are followed by a separated +200 m speed.

No verdict is drawn. The descriptive proportions are not evidence either way.

## 7. Uncertainty and limitations

- **Corner-level time.** It is not resolved, and none is reported. Every battle's zone times are unresolved by M07 rule, and the M06/M08 timing error term remains unexplained.
- **Registration.** The four methods are related registrations to one reference. Their agreement is a sensitivity check, not evidence of absolute position accuracy. Envelopes are relative to the session reference, in reference metres.
- **Sampling.** Events are brackets, not points. The car feed samples at roughly 4 Hz, so a bracket at 300 km/h spans about 20 m.
- **Frozen car-feed frames** are removed before registration and never bridged. Where they remove data, values are missing, not filled. A2 adds a limitation where a minimum-search domain is partly unobserved.
- **Target-lap integrity** has incomplete sensitivity (M08A), and its consensus grid depends on the target lap (V6, audited above), so locations stay conditional.
- **Classification provenance.** No FIA documents are registered for these sessions (all 18 battles limited).
- **Cohorts.** These are single sessions. Laps share runs, tyres and track evolution; 7 of 18 cohorts are unsupported.
- **The panel** has six sessions and two new venues plus one new configuration. Three sessions are new sessions at circuits APEX had already analysed.
- **Data source.** FastF1 is the single source; OpenF1 serves the same observations and is not corroboration.
- **R0** remains not resolved (3.5).
- **Regression references** (M07 Baku tables, M05 contrasts) are reproduced locally from the cache. In CI those tests skip, because the cache is not committed (review concern M2).
- **Development status.** Every result is development evidence. Nothing here is independent validation, and a PASS from the reviewer or the test suite is not validation either.

## 8. Interpretation and alternative explanations

**Safe interpretation.**
- With four registrations, sampling brackets and gating, about a quarter of deciding-lap phase comparisons keep one direction under all four methods.
- Those that do are mostly station speeds and gears.
- What repeats across a driver's other laps is mostly gear choice and speeds near the zone boundaries. Located events (braking, lift, pickup, full throttle) essentially never repeat at this resolution.
- Registration disagreement concentrates at low-speed events.

**Alternative explanations I cannot exclude:**
- **Resolution, not robustness,** may carry H1 (6.1).
- **The bracket definition and event mix** may carry much of H2 (6.2).
- **Run and tyre structure.** Cohort separations can reflect run plans, fuel, tyre age or track evolution rather than driver behaviour.
- **Cross-team pairs.** For different teams, a difference may reflect the car, set-up or power-unit deployment as much as the driver. M09 attributes nothing to either.
- **Gear differences** can reflect team gear-ratio choices (ratios are team-nominated in several eras) rather than in-lap decisions.
- **A downstream speed difference** may arise anywhere on the straight (deployment, slipstream, traffic), not at the corner exit.

## 9. Reproducibility and artifacts

**Commands, in order.** The cached panel sessions are needed. FastF1 caches are git-ignored and are not committed.

```text
python scripts/m09_panel.py --stage analyse        # frozen runner (panel.sha256)
python scripts/m09_panel.py --stage hypotheses
python scripts/m09_claims.py                       # results/claims.json
python scripts/m09_evidence.py                     # evidence_counts.csv, h1_strata.csv, h2_strata.csv
python scripts/m09_manifest.py                     # results/sessions/<session>/manifest.json (G.2)
python scripts/m09_target_grid_audit.py            # results/target_grid_audit.csv
python scripts/m09_figures.py                      # figures/ and figures/figure_text.json
python scripts/m09_protocol_freeze.py --verify     # panel record and latest protocol record
python scripts/m09_wording.py                      # F.3 scan, inventory and manual worksheet
```

**Code.**
- `src/apex/corner_analysis/` holds the package: contracts, evidence gate, session, phases, cohort, downstream, pipeline and hypotheses.
- FastF1 is reached only through the M07 adapter.

**Tests.**
- `tests/corner_analysis/` covers known-answer phases, gap rules, the gate, the cohorts, the hypotheses, the freeze records and the Baku regression.
- It also includes the F.3 publication scan and the G.1/G.2 record checks (`test_m09_publication.py`, scanner in `scripts/m09_wording.py`).
  - **What is scanned:** every text file of this chapter (the report, both READMEs, `progress.md`, the protocol, the ledgers, every results table and JSON file), the figure script's strings and the rendered text of every figure (`figures/figure_text.json`). The rendered text is captured after each figure is drawn, so it holds the titles, captions, footers, axis labels, tick labels, legends and annotations a reader sees.
  - **Inventory:** the files the publication must contain are derived from the hypothesis record and the session summaries, not from a directory listing. A missing file, or a chapter file of a kind the scan does not read, fails the test.
  - **Binding:** a limitation excuses a match only when it is bound to the matched assertion: a negation that governs it, a negated complement that contains it ("not evidence that ..."), or a negative predicate about it. The tests plant every bypass the reviewer demonstrated, plus further variants, as failures.
  - **Frozen text:** the protocol contains five flagged clauses that cannot be edited without breaking its freeze, such as the F.3 criterion itself and a negated selection rule. Each is listed with its reason in `m09_wording.py`, and the test pins the list to the protocol's hash in `protocol-A4.sha256`.

**Results.**
- [`results/`](results/README.md) holds per-session summaries and manifests, per-battle tables, hypothesis items and verdicts, evidence counts, strata, the grid audit and 638 claims.
- The claims are 634 conditional and 4 exploratory; none is supported or above.

**Freeze records.**
- [`protocol.sha256`](protocol.sha256)
- [`protocol-A1.sha256`](protocol-A1.sha256)
- [`protocol-A2.sha256`](protocol-A2.sha256)
- [`protocol-A3.sha256`](protocol-A3.sha256)
- [`protocol-A4.sha256`](protocol-A4.sha256)
- [`panel.sha256`](panel.sha256)

Each session's `manifest.json` records the SHA-256 of the protocol and implementation files the tables were generated from and the freeze record they match (`protocol-A4.sha256` for the published tables). `analysis_head_commit` is the commit checked out when the frozen runner wrote the tables; the implementation hashes, not that commit, identify the code when the tree had uncommitted amendment changes. The `protocol_version` and `analysis_version` columns on each row name the base protocol and the analysis package; the amendments in force are identified by the manifest and the figure footers, which read them from the freeze records. `hypotheses.json` keeps two fields written by the frozen runner: `protocol` names the evaluation rules (v1.0 with A1, which defines H1 to H3), and `code_commit` is the runner's checked-out commit. Neither identifies the A4 implementation that wrote the published tables; the manifests' implementation hashes do.

**Determinism.**
- The bootstrap seed and cluster order are fixed, and claim iteration is sorted.
- Run metadata (UTC timestamps, runtimes) differs between runs, so outputs are numerically, not byte-for-byte, reproducible.

### 9.1 Independent review and its outcome

The independent review (OpenAI Codex, read-only) worked from the protocol, the amendments, the ledger, the code, the outputs and all seven figures.

- **Cycle 1 returned "CLOSURE: NOT CONFIRMED".**
- **What it confirmed:**
  - the freeze chronology;
  - the P6 fallback;
  - the showcase selection;
  - the target-lap passes;
  - the F.6 reproduction (M07 Baku tables to 7.1 × 10⁻¹⁵);
  - every H1 to H3 count.

| Finding | Class | Disposition |
|---|---|---|
| V1 freeze verification exited 0 on a panel mismatch | defect, major | **fixed**: verification fails on a missing or mismatched panel record and requires the implementation files in amendment records (tests added) |
| V2 broad exception handling in the frozen panel runner | defect, minor | **disclosed, not fixed**: the runner is frozen; the actual fallback followed the rule (confirmed by the reviewer). It must be fixed before the runner is reused |
| V3 minimum-search domain holes not flagged | defect, major | **fixed** under M09-A2 (A2.1) |
| V4 exit acceleration read across removed data; unobserved zone end | defect, major | **fixed** under M09-A2 (A2.2); scope and test completed in cycle 2 |
| V5 F.9 counts omitted 2,941 downstream rows | defect, major | **fixed** in cycle 1 for measurements; cohort contrasts and per-use totals completed in cycle 2 |
| V6 consensus grid origin depends on the target lap | defect, major | **disclosed and audited** (3.4): frozen M08 code; no flag changes on this panel (the reviewer derived an origin-independent lower bound of 0.984 for the lowest support); needs an M08A amendment |
| V7 claim wording | defect, major | **fixed**; the H3 same-direction requirement added in cycle 2 |
| V8 G.1/G.2 provenance gaps; weak F.3 test | defect, major | **fixed**: A2.3, A3 and A4 (row provenance), `manifest.json` per session (G.2), F.3 scan and record tests, strengthened in cycle 2 |
| V9 Figure A labelled display stations "supported"; Figure C printed prohibited directions | defect, major | **fixed**: A is labelled display-only; C states a direction only for robust comparisons |
| V10 Figure F weighting; vacuous masking test | defect, minor | **fixed** |
| M1 H1/H2 stratifications | concern | **reported** (6.1, 6.2) beside the frozen verdicts; wording softened in cycle 2 |
| M2 cache-dependent regression parity | concern | **disclosed** (section 7); a committed fixture needs owner approval |
| D1 cohort counts and the robust location repeat | documentation | **fixed** (1 / 10 / 7; one robust location repeat) |
| D2 figure captions and legends | documentation | **fixed** (cohort scope, units, legends, alignment against eligibility) |

The re-analysis after A2 changed measurement statuses (section 3.2) and no H1 to H3 item or verdict.

**Cycle 2 returned "CLOSURE: NOT CONFIRMED".** It confirmed V1, V3, V9 and V10 as fixed and V2, V6 and M2 as acceptably disclosed, and reproduced the A3 freeze chronology (record 14:29:18 UTC, first regenerated table 14:30:24, hypotheses 14:34:08). Its remaining findings and their disposition:

| Finding | Class | Disposition |
|---|---|---|
| V4 the zone-end test was vacuous; A2.2 scope unstated | defect | **fixed**: the test now asserts that the sustain is withheld, a direct test exercises the guard, and the scope is stated (3.2) |
| V5 per-use totals wrong; cohort contrasts not counted | defect | **fixed**: cohort contrast level added (3.3); totals recomputed from `evidence_counts.csv` |
| V7 H3 text lacked the same-direction requirement | documentation | **fixed** in the claims, this report and the README |
| V8 367 not-compared rows lacked provenance; manifests named A2 and a stale commit as the code | defect | **fixed**: amendment M09-A4 (provenance only, frozen before regeneration); manifests now record implementation hashes and the matching freeze record |
| F.3 scan excused any limitation word anywhere in a sentence | defect | **fixed**: clause-level scan where the limitation must apply to the matched assertion; seconds and "quicker in Z" patterns; the reviewer's adversarial sentences are planted failures; rendered figure text is scanned; the inventory is asserted |
| D1 260 against 259; Z1 minimum value; cohort and downstream counts; scope of the 76 | documentation | **fixed** (3.2, 4, 5.1, 5.2) |
| M1 "largely explained", "beyond sampling", strata as measures | concern | **fixed**: wording softened (6.1, 6.2, 10) |
| D2 C zone-end label, D station range, F and G populations | documentation | **fixed** in the figure script and regenerated |

**Cycle 3, the last of the three planned cycles, returned "CLOSURE: NOT CONFIRMED".** It verified V4, V5, V7 and V8 as fixed. It reproduced the A4 change: exactly 367 of 2,250 phase comparison rows changed, in provenance columns only, and every classified comparison and hypothesis item was identical. It also reproduced the evidence totals, H1 to H3 and the M07 and M05 regression references. With no review cycle left, I recorded the findings below as open at the end of M09.6. M09.7 corrected them, and an exceptional closure audit reviewed the corrections (below).

| Finding | Class | Open issue (as recorded at the end of M09.6) |
|---|---|---|
| F.3 | verified defect, major | The scan still passed explicit time findings and causal wording that the reviewer wrote: a gain excused by an unrelated negation earlier in the sentence, a gain in seconds at a zone, a gain followed by a negative predicate about another subject, a zone and a lead in different clauses, a causal construction with the verb "explains", and findings split across sentences (the full list is planted in `test_m09_publication.py`). The inventory check did not fail when `evidence_counts.csv` or a battle directory was missing, and `figure_text.json` omitted some tick labels (Figure G's battle labels, Figure D's distance ticks). The reviewer found no such statement in the figures or prose. The automated safeguard was incomplete. |
| F.2 | verified defect, major | Figure D's filled markers name the higher driver for separated downstream cohort contrasts (Mugello Z4 exit and +50 m, Z5 exit). These contrasts carry no claim-level eligibility, so the claim checks never reach them. They need their single-session scope and an eligibility, or the direction must be withheld. |
| M1 | concern, moderate | Section 6.2 says the bracket definition "does not account for the whole difference". Residual bracket-width and event-mix differences within each band mean the strata cannot establish that; the explanation should stay unresolved. |
| D1 | documentation, minor | The 367 not-compared rows are described as "one lap lacks the value". That fits the 67 event locations; the other 300 are model-derived quantities with no evidence use, which never enter the comparison gate. |
| D2 | documentation, minor | Figure E and the gallery say every eligible lap contributes, but a cell can use fewer (Mugello Z6 entry gear: HAM 4, BOT 2) without annotation. Figure C's range combines sampling brackets with the spread over methods, but its heading names only the methods. Figure G repeats the D1 wording. |
| V8-doc | documentation, minor | `results/README.md` implies every CSV schema carries the G.1 fields (cohort verdicts and profiles do not). The legacy `code_commit` and protocol fields in `hypotheses.json` name the runner's HEAD and the frozen rules, not the A4 implementation, which the manifests identify. |

**M09.7 corrections.** None changes a value, status, eligibility, claim, hypothesis item or verdict, and no frozen file changed (the freeze verification passes against the same records).

| Finding | Correction |
|---|---|
| F.2 | Figure D no longer names the higher driver. A separated station is drawn as a neutral filled marker that depends on the verdict only, its legend and caption say that no direction is stated and why, and the single-session scope is stated. Figures C and E now state a direction only where the row's recorded eligibility is at least conditional; on this panel that changes no cell. Regression tests draw Figures D and E from synthetic tables and fail if a marker or cell takes a driver colour without eligibility. |
| F.3 | The scanner moved to `scripts/m09_wording.py` and binds every excuse to the assertion it qualifies (section 9, Tests). It catches seconds, tenths, leads written as "ahead by", quantities and locations in different clauses or adjacent sentences, and further causal constructions (listed in the module). Every bypass the reviewer demonstrated in cycles 2 and 3 (19 sentences) is a planted failure, with 29 further variants. The scan now covers every text file of the chapter, including the protocol, the ledgers and `progress.md`. The inventory is derived from the hypothesis record and the session summaries. Figure text is captured after drawing, with tick labels. A manual reading complements the scan (9.3). |
| M1 | Section 6.2 now reports the within-band rates and leaves open how much of H2 the bracket definition carries. |
| D1 | The two reasons for the 367 comparisons that are not made are stated separately (3.2, 3.3, 4 and the READMEs): 300 model-derived quantities with no evidence use, and 67 event locations absent on a lap. |
| D2 | Figure E marks cells that use fewer laps than the cohort (for example the Z6 entry gear, HAM 4 v BOT 2). Figure C's heading and this report call its range an envelope over every method's sampling bracket. Figure G and the gallery give both reasons for the omitted comparisons. |
| V8-doc | `results/README.md` says which tables carry the G.1 fields; section 9 explains the legacy `hypotheses.json` fields. |

Figures C, D, E and G were regenerated. Figures A, B and F are byte-identical to their previous versions.

**M09 Exceptional Closure Audit, following review cycles 1–3** (Codex, read-only, on `cd9519d`, 3 December 2026): **"CLOSURE: NOT CONFIRMED"**. This was the only review the owner authorised beyond the three planned cycles. The blockers are recorded here and not corrected, because no further review remains to verify a correction.

- **Verified fixed:** M1, D2 and V8-doc.
- **Also confirmed by the auditor:**
  - Figure D (no direction; seven traces; three neutral markers at Z4 exit, Z4 +50 m and Z5 exit; correct legend, scope and +400 m reach), Figure E's gate, and the regression tests, which fail when the gate is removed;
  - all 19 planted bypasses and 29 variants rejected, and all 20 limited sentences passed;
  - the five protocol exceptions, which are legitimate and pinned;
  - the freeze, with no frozen, result, `src/` or earlier-milestone file changed;
  - the reproduction of every figure;
  - F.1, F.4 to F.11, including F.8, which is met only under the frozen configuration definition (two new venues under a venue-only reading, one short), disclosed clearly in the ledger and section 2.2.

| Blocker | Class | What remains open |
|---|---|---|
| F.2 (partly fixed) | verified defect, major | Figure C withholds the point estimate below conditional eligibility but still prints the signed envelope, which shows which driver is higher. An example is the exploratory Z1 zone-end speed, [−2.9, −1.3] km/h. No Figure C test covers an ineligible row. |
| F.3 scanner (partly fixed) | verified defect, major | The auditor wrote new sentences of the kinds the scan exists to reject, and they pass it: a strong qualifier word placed near an unrelated assertion, a duration spelled in words, a quantity split across three short sentences, and a counterfactual "would disappear" construction. The same gaps apply to paired tick labels and legend text. One negated statement, whose negation sits on the subject, is falsely rejected. I reproduced all five. The published text itself contains no such statement (the auditor found none), so this is a safeguard defect, not a published finding. |
| F.3 inventory | verified defect, moderate | An extra PNG in `figures/` would escape rendered-text coverage, and a file named `figure_text.json` anywhere in the chapter would escape the scan, because the exclusion matches the basename rather than the canonical path. Missing, untracked and unknown files are detected. |
| F.3 figure text | verified defect, minor | The export includes some tick labels outside the drawn axis range (for example 300 in Figure G and 500 in Figure D) and would include text from an invisible parent axes. This affects over-capture, not missed text. |
| D1 (partly fixed) | documentation, minor | The 300 / 67 split is correct, but the statement that both laps have a value is wrong for 12 peak-deceleration comparisons with a missing per-lap value; those rows are excluded because the quantity has no evidence use. |
| Review record | documentation, minor | The M09.7 dispositions above overstated the F.2 and F.3 safeguards; section 9.2 now records them as unmet. |

### 9.2 Completion criteria (protocol F)

Engineering completion, measurement qualification and development findings are separate from independent review, and none of them is independent scientific validation.

This table is the assessment at the end of M09.7 under the original criteria. It is preserved unchanged. Section 9.4 gives the assessment under publication policy v2.0.

| Criterion | Status | Evidence |
|---|---|---|
| F.1 G provenance on every row | met | A2.3, A3, A4; `test_m09_phases.py`, `test_m09_publication.py` |
| F.2 every statement gated, none above eligibility | **unmet** | the 638 registered claims are within their source-row eligibility (tested); Figures D and E are corrected (verified by the closure audit); Figure C still prints signed envelopes for rows below conditional eligibility (closure audit, 9.1) |
| F.3 no time finding or causal wording | **unmet** | the published text and figures contain no such statement (scan with zero violations, the manual reading in 9.3, and the closure audit), but the automated safeguard still has reproducible false negatives, one false rejection and two inventory gaps (closure audit, 9.1) |
| F.4 nothing read across removed samples | met for the M09 reader path | A2.2; the shared M04 descriptor is unchanged (3.2) |
| F.5 default M07 path unchanged | met | no M04, M05, M07, M08 or M08A test file changed since the M09 base; one 5-line documented context field in the M07 engine |
| F.6 regression references reproduced | met locally | M07 Baku tables to 7.1 × 10⁻¹⁵; M05 11 of 156; cache-dependent tests skip in CI (M2) |
| F.7 tests, Ruff, CI | met | M09.7: 1,091 tests passed locally (0 failed, 0 skipped; the local cache is present, so the cache-dependent regressions ran) and Ruff clean before the corrections commit. CI succeeded on `cd9519d` (run 47173136153: Ruff clean, 1,075 passed, 16 cache-dependent skipped). Earlier: 1,024 passed on `4d223a6`, CI run 47140556698 |
| F.8 panel of 6 sessions, 3 new circuits, 2 eras, layout mix | met under the configuration definition frozen in the ledger | two new venues under a venue-only reading (2.2) |
| F.9 counts per session and use, withheld included | met | `evidence_counts.csv` (3.3) |
| F.10 H1 to H3 verdicts | met | H1 PASS, H2 PASS, H3 NOT EVALUABLE |
| F.11 every claim within its gate eligibility | met | 638 claims: 634 conditional, 4 exploratory |
| F.12 independent technical review closes M09 | **unmet** | cycles 1 to 3 and the exceptional closure audit: "CLOSURE: NOT CONFIRMED". M09 is not closed and is not merged into `main` |

### 9.3 Manual scientific-language inspection (M09.7)

The automated scan is a safeguard, not a proof. On 3 December 2026 I also read the publication by hand:

- **Scope.** The report, both READMEs and `progress.md` in full, the changed passages of each, and all seven figures as rendered (titles, captions, axes, legends, annotations and footers). The frozen protocol and ledgers were read in earlier cycles and have not changed.
- **The scan's excused matches.** `python scripts/m09_wording.py` lists every match it excused, grouped by distinct clause: 31 clauses at this inspection, and 38 once this section was added, because it quotes examples of them; I read the 7 added clauses too. I read each one in context. All are negated statements ("no corner-level time claim", "not where any lap gained or lost time"), official lap margins ("official margin 59 ms"), sampling durations and intervals ("1 s after the minimum", "an interval over 0.6 s", "longest gap 1.68 s"), M07 limitation messages ("zone time differences unresolved") or the five pinned protocol clauses.
- **What a pattern scan cannot see.** I checked that every stated direction is gated and every location is stated as at most conditional; that the figures and captions present corner timing only as unresolved; and that the H1 and H2 PASS verdicts are reported with their bounds and H3 as not evaluable. Figure A's colour bar shows the sign of a display-resampled speed difference ("+: HAM faster"). That is a measurement display, captioned as descriptive and not gate-qualified, with its method band; it is not a finding.
- **Result.** The reading found nothing above its eligibility: corner timing is stated only as unresolved, causes are not claimed, and locations are at most conditional. The scanner's strict binding rejected my first wording of this result ("no" negating the subject of the sentence), so I reworded it rather than relaxing the scanner.
- **What the reading missed.** The closure audit later found that Figure C prints signed envelopes for rows below conditional eligibility, which indicate which driver is higher (9.1). I read those envelopes as ranges rather than as directions, so this reading did not catch them.

### 9.4 Revised publication policy and release (M09 finalization)

**Decision.** On 3 December 2026 the project owner changed the publication acceptance requirements, transparently, instead of continuing adversarial wording cycles. The result is [publication policy v2.0](../../../engineering/publication-policy.md).
- **Kept:** correct and traceable calculations, measurement-specific uncertainty, disclosed limitations and reproducibility.
- **Changed:**
  - results are labelled Measured, Exploratory, Supported or Unavailable;
  - Exploratory results may be shown with their qualification;
  - labelled plausible interpretations are allowed;
  - the wording scanner becomes a safeguard, and a manual inspection of the actual publication decides.
- **Unchanged:**
  - the frozen protocol, its amendments and freeze records;
  - every result table, claim, eligibility, hypothesis item and verdict;
  - the outcomes of review cycles 1 to 3 and the closure audit (9.1 to 9.3).

**Corrections under v2.0.**

| Item | Correction |
|---|---|
| Figure C (closure audit F.2) | Every comparison carries its level. Unavailable rows show no value. A difference within resolution shows no direction and a range only when it includes zero (the two Z1 approach speeds now state that no difference exceeds the 2 km/h resolution). The exploratory zone-end speed keeps its envelope, labelled. The caption states that the envelope combines sampling and method sensitivity and is not a statistical interval. |
| Figure D | Separated downstream stations take the higher driver's colour and role marker (circle A, square B), labelled Exploratory: one session, reads not gated (5.2). |
| Figure E | Unchanged: its coloured cells are Supported (repeatability rule, at least conditional, one session). |
| D1 sentence | Section 3.3 now states that 12 of the 150 peak-deceleration comparisons lack a value on a lap. |
| Scanner | Four straightforward fixes: "official" excuses only a quantity it precedes; durations written in words are recognised; every image in `figures/` must have rendered text; only the canonical `figures/figure_text.json` is exempt from the scan. Three closure-audit constructions remain known limitations, recorded as strict expected-failure tests (a quantity split over three sentences, a counterfactual "would disappear" construction, one subject-negated sentence). |
| Figure text | Only tick labels inside the drawn view interval are recorded, and text of an invisible axes is skipped. |

Figures C and D were regenerated. Figures A, B, E, F and G are byte-identical to their previous versions.

**Deciding-lap comparisons by level** (panel, 2,250 phase rows):

| Level | Comparisons | Alignment outcome |
|---|---|---|
| Measured, direction | 558 | robust, conditional |
| Measured, no resolved difference | 943 | within resolution |
| Exploratory | 324 | 253 alignment-sensitive, 42 a method unsupported, 28 reversed, 1 robust but exploratory at the gate |
| Unavailable | 58 | 29 measurement disqualified, 29 with no paired value under any method |
| Not compared | 367 | 300 model-derived quantities, 67 events absent on a lap |

**Criteria under v2.0** (policy section 6):

| Criterion | Under v2.0 | Evidence |
|---|---|---|
| F.1, F.4 to F.11 | apply; met as assessed in 9.2 (F.6 locally; F.8 under the configuration definition) | unchanged records; tests below |
| F.2 restated: every statement matches its evidence level | met | Figures C, D and E derive the level from the recorded comparison, eligibility and measurement status (tested on synthetic rows and on the published figure text); 638 claims within their source-row eligibility |
| F.3 | superseded by policy sections 2 and 5 | scan of every surface with zero violations; manual inspection below |
| F.12 | superseded by one bounded release review | below |

**Manual scientific accuracy inspection (v2.0).**
- **Scope.** On 3 December 2026 I read, as published:
  - the report sections changed for v2.0 (3.3, 4, 5.2, 9.4) and both chapter READMEs;
  - the public chapter `research/m09/README.md`, the policy, the uncertainty specification and the archive;
  - Figures C and D as rendered.
- **Checks.**
  - Every stated direction matches its level.
  - Every number in the new text matches the result tables: the split (558 / 943 / 353 / 29 / 367 as first published; 558 / 943 / 324 / 58 / 367 after the release review correction B1), the Mugello separations and their directions in both Figure D and Figure E, and the 12 peak-deceleration rows.
  - No precise corner-time or corner-decides-the-result statement appears, and every interpretation is kept apart from the measured results.
- **Scanner over the new documents.** These documents are outside the chapter inventory, so I also ran the scanner over them as an aid. It flags 8 clauses, and each was read in context:
- negations, two of them the known subject-negation case;
- the policy's list of what may not be published, and its labelled interpretation example;
- the uncertainty specification's column of unknown components;
- the official timing resolution;
- the R0 record's note that an accuracy problem at COTA 2018 remains unexplained.
- **Result.** No unsupported statement was found.

**Release review (3 December 2026).** One bounded, read-only independent review (OpenAI Codex) of commit `8677b33` against the policy's release checklist (section 7). **Verdict: "REVISED M09 RELEASE: BLOCKED".** It found two release blockers and four advisories:

| ID | Class | Finding | Disposition (applied after the review, not re-reviewed) |
|---|---|---|---|
| B1 | blocker (§7.6) | 29 of the 71 "a method unsupported" comparisons have no paired value under any method, yet the mapping counted them as Exploratory | Applied: the level rule and policy section 3 make a comparison with no paired value Unavailable. The split becomes 558 / 943 / 324 / 58 / 367, recomputed by a regression test from every `phase_pair.csv`. No Figure C row is affected. |
| B2 | blocker (§7.1) | the uncertainty specification and the R0 record labelled M06's 61.5 ms (K0) and 91.1 ms (D) as errors at a withheld line; they are circuit-weighted RMS errors of the withheld S1→S2 duration | Applied: both documents now name the quantity scored, separately from the Suzuka and Baku line-crossing SDs |
| A1 | advisory | the R0 record and the public chapter overstated what lies outside R0's reach | Applied: comparisons depend on R0 indirectly, through lap eligibility and the reference, already covered by the conditional ceiling (protocol, R0 section) |
| A2 | advisory | Figure C's caption compresses three range constructions; the gear specification groups two different gear reads | Not applied; recorded as a known caption and specification limitation |
| A3 | advisory | the zone-end difference resolves under method B only; section 3.3 still said no figure names a higher downstream driver | Applied: gallery wording and section 3.3 corrected |
| A4 | advisory | several pages said M09 was released before a verdict existed | Applied: status wording now states the blocked verdict and release-candidate status |

The reviewer confirmed:
- every Figure C row against the source;
- Figure D's markers and its agreement with Figure E;
- the 559 robust count, the D1 count of 12, the hypothesis figures and the historical timing magnitudes;
- the freeze verification;
- that no frozen file, result table, claim or `src/` file changed and the history is preserved.

Its check of the published conclusions against the limits in policy section 2 raised no finding.

**Final release decision (3 December 2026).** The bounded review initially blocked release. After B1 and B2 were corrected on commit `19066f2` and verified by local tests and CI, I accepted the corrections without another independent review. M09 was then merged as an **owner-approved engineering release** through [PR #9](https://github.com/seanthengineer/project-apex/pull/9), merge commit [`76aa1e41e4499545b7a45ae91dd2a7d7f0598c46`](https://github.com/seanthengineer/project-apex/commit/76aa1e41e4499545b7a45ae91dd2a7d7f0598c46). [Post-merge CI](https://github.com/seanthengineer/project-apex/actions/runs/47224217157) passed (1,086 passed, 16 cache-dependent skips, three documented expected failures, Ruff clean). The original audit verdicts remain unchanged. The release is not an independently confirmed closure or independent scientific validation. The sequence of checks and final decision is recorded in [`progress.md`](progress.md).

## 10. Conclusions and future questions

**What M09 establishes, as development evidence:**
1. **An engineering chain** that measures six corner phases per lap under four registrations, gates every number and publishes nothing above its derived eligibility (638 claims, none above conditional).
2. **A panel-wide picture of resolving power** on six sessions in three regulation eras.
   - Station speeds and gears resolve and repeat.
   - Located events (braking, lift, pickup, full throttle) mostly do not resolve between drivers and essentially never repeat.
3. **H1 PASS and H2 PASS, with bounds.** Both pre-registered associations hold on this panel. The descriptive strata show that the H1 classes differ strongly in difference size, and the H2 classes in bracket width and event mix; they do not measure how much of either association these account for.
4. **H3 not evaluable.** Too few separated exits on this panel.

**What M09 does not establish:**
- not where any lap gained or lost time;
- not why any driver was faster;
- not whether a corner exit shapes the following straight;
- nothing about driving style;
- nothing about car against driver.

**Questions for future work** (not started):
- **A size-matched H1.** Does robustness predict repetition at matched |Δ| relative to resolution? It would need a pre-registered design.
- **Registration error in metres** at slow corners, measured against an independent position reference rather than inferred from method agreement.
- **Downstream profiles** with enough separated exits to evaluate H3. That needs more sessions or longer cohorts, under a new protocol.
- **The M08A consensus grid** (V6), if an amendment is approved.
