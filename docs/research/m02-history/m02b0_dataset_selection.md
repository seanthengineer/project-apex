# APEX M02b.0: Research Dataset Selection

> **Archived research record (preserved November 2026, M02b closeout).** This is the proposal as delivered.
> - **Decision taken:** development on Suzuka 2025 Q; validation candidates Monza Q, Hungaroring Q and Spa SQ/Q; sealed test Monaco Q and Interlagos Q. None of the validation or test sessions has been downloaded.
> - **Later change of direction:** the research direction was revised by [D-009](../../../research/questions-and-hypotheses.md#d-009-decisive-qualifying-margins-11-november-2026), Decisive Qualifying Margins. How these session roles carry forward is a future planning decision.
> - **Read the status below as a historical snapshot.** Method E was subsequently implemented and evaluated in [M02b](../m02b/report.md); this original selection proposal is retained without rewriting its conclusions.
**Status:** Proposal for review by ChatGPT and the project owner. No sessions have been downloaded, Method E has not been implemented, and no project code or documents were changed.
**Evidence:** read-only audit of the local FastF1 3.9.2 cache (`outputs/generated/m02b0_dataset/lap_audit.py` → `suzuka_q_lap_audit.csv`) and the 2025 event schedule, readable offline.

---

## 1. Method E, stated correctly

Method E estimates each lap's progress along the track as a function of time by combining three inputs:
1. **Speed-integrated local progression.** The trapezoidal integral of the car Speed channel supplies short-scale shape: smooth, but with drifting scale and offset.
2. **A shared spatial reference.** Position samples are projected onto a reference line built from many laps. This supplies long-scale geometric registration: unbiased, but with about 2–4 m of along-track noise.
3. **Official sector timing constraints.** Lap start, S1, S2 and finish times act as near-hard constraints.

**The timing anchors are calibration inputs, not validation evidence.** A timing line used to fit a lap can't be used to judge that lap. The only real-data timing check is withholding an anchor from the fit (leave-one-anchor-out). Even that only tests registration *at the timing lines*, not between them.

---

## 2. What is available locally

| Item | Finding |
|---|---|
| Cached sessions | **One:** 2025 Japanese GP Qualifying (Suzuka), with car, position, timing, weather, race-control and track-status data |
| Schedule | The 2025 calendar (24 events) is readable offline; no other session data is cached |
| Timed laps | 185 of 292 lap rows |
| Clean laps | 100. Clean means: IsAccurate, not deleted, green flag, no pit in or out, all three sector timestamps present |
| Clean flying (≤ 107% of pole) | 94: Q1 46, Q2 28, Q3 20 |
| Telemetry rule met | **90**. Rule: largest gap within the lap ≤ 1.6 s, edge gap ≤ 0.75 s in both feeds, and no zero-filled rows. Four laps fail (RUS 13, ANT 14, HAD 14, BEA 17), all through **one 2.48 s outage that hit every car** at session time 4,314 s |
| Sampling | Every car shares identical sample timestamps, so gaps are **session-wide**: they hit all cars at once, at different places on track. The largest gap within a lap is typically about 1.1 s; edge gaps are up to 0.72 s |
| Drivers and teams | 20 drivers and 10 teams; 1–7 eligible laps per driver (median 4.5); 15 drivers have ≥ 4 |
| Comparisons available | 179 within-driver lap pairs and 212 teammate lap pairs, plus cross-team pairs |
| Conditions | Dry. 89/90 laps on SOFT tyres (77 fresh); tyre life 2–8 laps |
| Track evolution | Track temperature falls from 33.7–34.0 °C (Q1) to 30.6–32.6 °C (Q2) and 28.8–29.5 °C (Q3). Q-part is a confounder for any comparison across Q1/Q2/Q3 |
| Prior use | **All 94 flying laps were used in M02a/M02a.1:** to build the fused reference, estimate timing-line stations, and choose λ and lag by eye. Suzuka Q is therefore **development data only** and can't serve as independent validation |

---

## 3. Candidate datasets

**Status labels:**
- **Local** means the properties were measured here.
- **Download** means not inspected. The geometric reasons are general circuit knowledge, and data quality, weather and lap counts must be checked after download before a session is used.
- One qualifying session is about 44 MB of car and position data, based on the cached session.

| # | Session (2025) | Status | Track character / alignment challenge | Proposed role | Main risk |
|---|---|---|---|---|---|
| 1 | Japanese GP Q, Suzuka | **Local** | Figure-eight crossover; S-curves; hairpin and chicane at ~70–80 km/h | **Development** | Already used in M02a: tuning leakage |
| 2 | Japanese GP FP3 or Race, Suzuka | Download | Same circuit, different session: tests whether a reference **transfers between sessions** | Development stress test (same circuit) | FP3 mixes runs; races bring fuel, traffic and DRS confounders |
| 3 | Italian GP Q, Monza | Download | Very high speed into slow chicanes: largest speed ratios, so the 1/v error grows most, and speed-scale drift matters most | **Validation** | Slipstream/tow laps in qualifying |
| 4 | Hungarian GP Q, Hungaroring | Download | Twisty, mostly medium/low speed, short straights: dense corner sequence | **Validation** | Few high-speed sections for registration |
| 5 | Belgian GP Sprint Qualifying + Q, Spa | Download | Longest lap, large elevation change, flat-out sweepers. Two qualifying-type sessions at one event test transfer within the event | **Validation** | Weather variability (verify on download) |
| 6 | Monaco GP Q, Monaco | Download | Slowest circuit, street, tunnel, hairpin at very low speed: worst case for the 1/v error and possibly for position quality | **Sealed test** | Traffic and interrupted laps; tunnel position artefacts (hypothesis) |
| 7 | São Paulo GP Q, Interlagos | Download | Anticlockwise, elevation, sprint weekend: checks direction and sign conventions | **Sealed test** | Weather variability (verify) |
| 8 | Azerbaijan / Singapore / Las Vegas Q | Download | Street circuits with long straights and tight sections | Reserve | Same street-circuit risks |
| 9 | Race sessions (any of the above) | Download | Many repeated laps per driver | Future behaviour vs performance analysis | Fuel, tyre wear, traffic, DRS and SC confounders |

---

## 4. Recommended shortlist and roles

| Role | Datasets | Purpose | When opened |
|---|---|---|---|
| **D: development** | Suzuka 2025 Q (local, 90 eligible laps) | All method development, unit-scale real tests, parameter tuning by **grouped cross-validation** (leave one team out) | Now |
| **D′: development stress** | Suzuka 2025 FP3 *(optional)* | Reference transfer between sessions at the same circuit | After D is stable |
| **V: validation** | Monza Q, Hungaroring Q, Spa SQ + Q | Pre-registered evaluation on unseen geometries; allows **one** documented revision cycle | After the parameter freeze |
| **T: sealed test** | Monaco Q, Interlagos Q | Opened once, after V; results reported whatever they show | After the V revision |
| **B: behaviour (future)** | Multi-circuit qualifying from D/V/T, plus selected race sessions | Cornering behaviour vs lap-time analysis (H1–H6) | Only after the alignment gate passes |

**Downloads proposed after approval:** 5–7 sessions (about 220–310 MB of cache), none yet.

**Why these and not others:** chosen for **contrast in geometry**, not because of any known results.
- Monza covers high speed with chicanes.
- Hungary covers twisty, low-to-medium speed.
- Spa covers a long lap, elevation and two sessions at one event.
- Monaco is the worst case for speed.
- Interlagos is anticlockwise.

None of their alignment results have been seen.

---

## 5. Development/validation split and leakage controls

1. **Split by whole session (circuit), never by lap.** Laps within a session share the reference line, the timing-line stations, track evolution and session-wide telemetry gaps. Splitting laps within a session would leak all of these.
2. **Suzuka Q is development only.** It was already used for tuning in M02a.
3. **Freeze before validation.** Before downloading V, write a short pre-registration covering:
   - the λ and lag rule;
   - projection window and reference resolution;
   - eligibility rules (§6);
   - pairing rules;
   - metrics and acceptance thresholds.
4. **Within each evaluated session:**
   - build the reference **without the laps or team being evaluated** (leave one team out);
   - estimate timing-line stations leave-one-lap-out;
   - never use a lap's own withheld anchor in any estimate.
5. **Fix lap selection mechanically.** Include **all** laps meeting the eligibility rule and form pairings by rule (§6). Never choose validation laps for clean-looking curves, large gaps or headline drivers.
6. **Metrics before visuals.** Compute the pre-registered metrics for V and T before looking at any per-lap delta curves.
7. **Report every outcome, including failures.** At most one revision cycle after V, documented. T is opened once.

---

## 6. Eligibility and pairing rules (proposed, mechanical)

**Lap eligibility:**
- timed lap;
- IsAccurate, not deleted;
- track status '1' throughout;
- no pit in or out;
- all three sector timestamps present;
- within 107% of the session's fastest lap;
- telemetry rule from §2: largest gap ≤ 1.6 s, edge gap ≤ 0.75 s in both feeds, no zero-filled rows.

**Session eligibility (V/T):** dry throughout (no Rainfall flag), at least 10 drivers with at least 2 eligible laps, and no red flag inside the eligible laps.

**Pairings, all generated automatically:**
- within-driver: all eligible pairs;
- teammates: each driver's two best eligible laps;
- cross-team: each driver's best eligible lap.

Every pairing is stratified by Q-part (track evolution) and flagged for tyre life or freshness differences.

**The VER/NOR Suzuka pair** remains an illustrative example only. It is neither a baseline nor a validation case.

---

## 7. What counts as validation evidence

| Evidence | What it tests | Independent of calibration? |
|---|---|---|
| Leave-one-anchor-out (withhold S1, and separately S2) on every eligible lap | Registration and timing at the timing lines | **Yes, for the withheld line on that lap.** Other laps' anchors still define the line stations, so stations must be estimated leave-one-lap-out |
| Synthetic tracks with known truth (figure-eight, chicanes, noise, jitter, gaps, clock offsets, speed-scale error) | Accuracy at corner scale | Yes, but synthetic |
| Within-driver repeatability, antisymmetry ΔT_AB = −ΔT_BA, identity ΔT_AA = 0 | Internal consistency | **Not an accuracy measure** |
| Sensitivity to reference, λ, lag and window | Robustness | Not an accuracy measure |
| Official speed traps (I1/I2/FL/ST) against telemetry speed at the estimated trap station | Registration on straights | Weak: low dv/ds on straights, and the trap station itself must be estimated |

**Key limitation:** public data offers **no real-data ground truth for timing between timing lines at corner scale**. Corner-level ΔT must therefore carry resolving-power bounds derived from the leave-one-anchor-out and synthetic tests, not be presented as validated values.

---

## 8. Known limitations

- **Only one session is local,** and it was used for tuning. No generalisation claim is possible until V and T are evaluated.
- **Suzuka qualifying gives few repeated laps per driver** (median 4.5), almost all on fresh soft tyres. That is good for comparability but limited for studying repeatability, and Q-part is confounded with a 5 °C fall in track temperature.
- **Download candidates are unverified:** their properties (weather, red flags, data gaps, coordinate behaviour) are unknown until downloaded. Any session may fail eligibility and need a pre-declared reserve (row 8).
- **Session-wide telemetry outages** affect all cars together, so gap effects are correlated across laps in a session. Confidence intervals should be clustered by session.
- **Race data,** needed for richer repeated-lap behaviour analysis, brings fuel, traffic, DRS and safety-car confounders. It is deferred to phase B.

---

## 9. Decisions requested

1. Approve the roles: D = Suzuka Q; V = Monza Q, Hungaroring Q, Spa SQ + Q; T = Monaco Q, Interlagos Q; optional D′ = Suzuka FP3.
2. Approve the eligibility, pairing and leakage rules in §5–6, including the pre-registration step before V is downloaded.
3. Authorise downloading, at the appropriate time, the 5–7 sessions listed (about 220–310 MB of cache, outside git).
