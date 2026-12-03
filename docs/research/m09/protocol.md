# M09 protocol: Advanced Corner Performance Analysis

**Version:** 1.0, frozen 3 December 2026 (M09.2), before any new M09 real-data evaluation.
**Freeze record:** [`protocol.sha256`](protocol.sha256). Section H gives the procedure.
**Status:** development research. Nothing in M09 is independent validation.

This protocol fixes, in advance, what M09 measures, when a measurement may support a statement, how comparisons are made, how datasets are chosen, and what counts as completing M09. It reuses the definitions of M04, M05 and M07 and the evidence rules of M08A ([`engineering/evidence-governance.md`](../../../engineering/evidence-governance.md)). Where this text and a frozen earlier protocol differ, the earlier protocol governs its own results; this one governs M09 only.

## A. Research questions

M09 studies corner entry, braking, the minimum-speed region, throttle recovery, corner exit and the speed carried onto the following straight, in Formula 1 qualifying.

### Descriptive questions (no hypothesis test)

- **Q1. Phase measurements.** For each corner zone of each analysed lap: what are the approach speed, the braking and deceleration onsets, the minimum speed and its location, the throttle pickup and full-throttle locations, the exit speed and the speeds at the following-straight stations? With what sampling support, registration envelope and eligibility?
- **Q2. Deciding-lap differences.** In a qualifying battle (M03 definition, M07 deciding laps), which phase differences between the two laps keep the same direction under every registration method (robust), and which depend on the alignment?
- **Q3. Within-driver repeatability.** Across a driver's eligible laps of one session, how variable is each phase measurement?
- **Q4. Following straights.** From the reference exit to the downstream stations, where along the straight does a between-driver speed difference appear, persist or disappear?
- **Q5. Measurement support across circuits.** How do sampling support, registration agreement and eligibility vary with circuit characteristics (corner speed, straight length, braking-zone count, street or permanent)?

### Inferential hypotheses (decision rules fixed here, tested in M09.4 to M09.6)

All three are associations. None is causal and none concerns time.

- **H1. Single-lap robustness and session consistency.**
  - *Prediction.* A deciding-lap difference classified **robust** by the gate (section C.6) is more often repeated in the same drivers' other eligible laps than a difference classified alignment-sensitive or within resolution.
  - *Repeated* means the cohort contrast separates under all four registration methods with the same sign (M05 rule).
  - *Statistic.* The difference in repeat proportions, robust minus not robust.
- **H2. Alignment disagreement and local speed.**
  - *Prediction.* An event location whose registration spread exceeds its sampling brackets (`spread_disclosed`) is more frequent at events with low local speed than at events with high local speed.
  - *Split.* Low and high are below and at-or-above the session's median event speed.
  - *Statistic.* The difference in proportions, low minus high.
- **H3. Downstream persistence.**
  - *Prediction.* Where a cohort exit-speed contrast separates, the +200 m contrast separates with the same sign more often than where the exit contrast does not separate.
  - *Statistic.* The difference in proportions, separated exits minus non-separated exits.

**Decision rule (H1 to H3).**
- **Interval.** A 95 % percentile interval from a cluster bootstrap with 10,000 resamples and seed 20261203.
- **Clusters.** Battles for H1; sessions for H2 and H3. Laps and comparisons share drivers, runs and tyres, so they are never resampled independently.
- **Verdicts:**
  - **PASS** if the interval lies above zero;
  - **FAIL** if it lies below zero;
  - **INCONCLUSIVE** if it contains zero.
- **NOT EVALUABLE** applies in these cases:
  - H1: fewer than 8 battles, or fewer than 20 comparisons in either class;
  - H2 and H3: fewer than 4 sessions, or fewer than 20 measurements or contrasts in either class.

A PASS is a development result on the M09 panel. It does not establish the mechanism.

## B. Operational definitions

All definitions below are **inherited unchanged**. None is redefined by M09. Any change needs an amendment (section H).

| Quantity | Definition (source) | M07 name | Evidence use | Unit, basis |
|---|---|---|---|---|
| Corner zone | Data-defined region around a reference speed minimum (prominence 15 km/h); labelled Z1 to Zn, distinct from turn numbers (`apex.corners.regions`) | zone | none | reference metres |
| Corner approach | From the zone start to the deceleration onset; read as the approach speed at the reference entry station and the highest sampled speed before deceleration (M07 `QUANTITIES`) | `@entry`, `entry_speed_max_kmh` | `speed_at_station` | km/h |
| Braking onset | Last off-to-on brake transition before the minimum, as a bracket [last sample before, first sample after]. Brake is a **binary status**, not pressure (`apex.corners.descriptors`) | `brake_on` | `event_location` | reference metres |
| Deceleration onset | Earlier of the final lift (last sample with throttle at or above 98 %, and the next) and the braking onset (`descriptors`) | `decel_onset`, `lift` | `event_location` | reference metres |
| Minimum-speed region | Lowest **sampled** speed in the zone (1 km/h quantisation) and its location; the parabola through it and its time neighbours gives a derived between-sample estimate. The location is **not** a geometric apex (`descriptors`) | `min_speed_kmh`, `min_speed` | `minimum_speed`; location: `event_location` | km/h; reference metres |
| Throttle pickup | Last sample below 20 % throttle between deceleration onset and full throttle, and the next sample (start of the final rise). Throttle is the throttle channel, **not** wheel torque | `pickup` | `event_location` | reference metres |
| Full-throttle recovery | First sample at or after the minimum with throttle at or above 98 % held for 0.5 s (or to the zone end) | `full_throttle` | `event_location` | reference metres |
| Corner exit | The zone's reference exit station: the median full-throttle station of the calibration laps (at least 3); exit speed is read there | `@exit` | `speed_at_station` | km/h |
| Following-straight stations | Reference exit + 0, 50, 100, 200, 400, 800 m, kept only at least 50 m before the zone end, for zones whose straight phase is at least 300 m (`apex.repeatability.downstream`) | `@end`, downstream table | `speed_at_station` | km/h |
| Gear | Sampled gear shared by the two time-adjacent samples that bracket the station (M07 `state_on`) | `@entry_gear`, `gear_at_min` | `gear_at_station` | gear |
| Lap eligibility | M05 rules R1 to R8 (`apex.repeatability.eligibility`) and the M07 deciding-lap evidence rules | | | |
| Cohort eligibility | M05 feasibility gate (outcomes A, B, C): study 5 laps per driver on one compound, stratum 2 laps in 2 common segments, pilot 3 laps | | | |
| Derived quantities | Peak deceleration, exit acceleration (1 s after the minimum), parabola minimum | `peak_decel_g`, `exit_accel_ms2` | none (D.6) | g, m/s² |

**Support and missingness.**
- **Removed samples.** Frozen car-feed frames are removed before registration (`telemetry.frozen_frames`, `unreliable_samples`, `drop_samples`).
- **No bridging.** Nothing is interpolated, held or differentiated across removed samples (`apex.corners.gaps`).
- **Station reads** need two time-adjacent retained samples at most 0.6 s apart, with nothing removed between them (M07).
- **Unsupported values** are left missing, with their support label. They are never filled.
- **Counts.** Every table reports how many values are missing, and why.

## C. Measurement qualification

**C.1 Required checks.**
- The checks each use needs are those of `apex.evidence.measurement.USE_REQUIREMENTS` (M08A), unchanged:

  | Use | Required checks |
  |---|---|
  | `speed_at_station`, `minimum_speed`, `gear_at_station` | car-feed continuity, position-reference integrity, registration agreement |
  | `event_location` | the same, plus **target-lap position integrity** |
  | `lap_speed_trace` | car-feed continuity |
  | `zone_time_allocation` | the location checks plus timing resolving power |

- No new use was needed for M09.2.

**C.2 Outcomes.**
- **Values.** Each check records `pass`, `fail` or `not_assessed`, with a value and a source (provenance).
- **Status:**
  - any failed required check makes the measurement **disqualified**;
  - any missing or unrun required check makes it **not assessed**;
  - a recorded limitation (a `flag:` check) makes it **qualified with flags**;
  - otherwise it is **qualified**.

  This is `apex.evidence.measurement.qualify`, unchanged.

**C.3 Missing, partial and contradictory records.**
- **Missing.** A required check with no record is written into the output as `not_assessed`; it is never an implicit pass.
- **Pass without provenance.** A pass with no source counts as `not_assessed`.
- **Partial.** A check computed on only part of its domain (for example a lap whose reliable telemetry ends early) is recorded as `not_assessed`, or as a pass with a `flag:` limitation. It is never a plain pass.
- **Contradictory records** for one check resolve conservatively: fail over not assessed over pass. The contradiction is noted.

**C.4 Checks the use does not require.**
- A failed check that is not required still restricts the measurement (as a limitation, so conditional) when its provenance node is upstream of the measurement in the M08A dependency graph.
- Example: a failed target-lap check on a speed read at a station, because station reads depend on the position feed.
- A failure that is not upstream is recorded and not applied (dependency-local, as in M08A).

**C.5 Target-lap integrity.**
- **Derivation.** The target-lap check is derived from `apex.integrity.target.TargetLapIntegrity`:
  - not assessed when any label-free statistic is undefined;
  - fail when any label-free flag is raised (anchor, kinematic, consensus, feed lag);
  - pass otherwise.
- **Truth fields excluded.** The evaluation-truth fields read official interior timing labels and are **never** used: using them would put a label pathway into eligibility (M06 R0).
- **A pass carries a limitation.** The M08A diagnostics missed 3 of 13 displaced COTA 2018 laps, so every location measurement is at most **conditional**, as in M08A report section 9.

**C.6 Alignment uncertainty (registration methods B, C, D, E-path).**
- **Readings.** Each method gives a value and, for events, a sampling bracket.
- **Agreement and spread.** The methods **agree** when their brackets, widened by the quantity's resolution, overlap: max(low) − min(high) ≤ resolution. Wider disagreement is **disclosed**, not withheld: the measurement is qualified with a limitation and carries the envelope [min low, max high].
- **Withheld outcomes:**
  - **disqualified** when the methods read different events, or different categorical values such as gear;
  - **not assessed** when a method is unsupported, a location has no bracket, or the event identity is not recorded.
- **No fixed tolerance.** No fixed station tolerance applies. The 10–23 m seen at Baku slow corners is an observation, not a limit; H2 tests how disagreement depends on local speed.
- **Resolutions:**
  - speed: 2 km/h (M07: two 1 km/h steps);
  - minimum speed: bracket from the derived parabola minimum to the sampled minimum;
  - locations: 0 m, because the sampling resolution is the bracket itself;
  - gear: categorical.
- **Meaning of the envelope.** The envelope is relative to the shared session reference. Agreement between related registration methods is a sensitivity check; it is **not** evidence of absolute position accuracy.

**C.7 Eligibility.**
- **Derivation.** Eligibility is derived by `apex.evidence.authorize` (rules R1 to R6, M08A registry, dependency-local concerns) on a descriptive claim. The M09 gate rules (D.2, D.5) can then only restrict it.
- **No upgrade route.** Requesting a weaker restriction than the derived one is refused.
- **Class floor.** A use cannot take a less restrictive claim class than its own; for example, a location is a derived descriptor, never a direct observation.
- **Scope.** Measurement qualification is not hypothesis acceptance. Inferential verdicts (section A) are applied later to registered claims.

## D. Comparison policy

- **D.1 Single-lap observation.**
  - A speed, gear or minimum speed of one lap may be **supported** when every required check passes and the methods agree.
  - A location is at most **conditional** (C.5).
  - Alignment spread is disclosed as the envelope.
- **D.2 Same-session driver comparison** (one lap pair, for example the deciding laps).
  - A comparison is at most **conditional** (R1).
  - Its direction must hold under every registration method, by interval arithmetic on the brackets:
    - **robust:** no further ceiling;
    - **alignment-sensitive** (resolved under some methods only): exploratory;
    - **reversed** (opposite directions): prohibited;
    - **within resolution** under every method: prohibited as a directional statement ("not resolved" is reported instead);
    - **a method unsupported:** exploratory.
  - The rule reproduces M07's speed and station verdicts.
  - One lap pair describes those two laps, not repeatable behaviour.
- **D.3 Repeated-lap observations** (cohort of one session).
  - Use the M05 contrast rules: complete separation of lap values under all four methods, leave-one-lap-out stability, exact relabelling reference (descriptive only).
  - Laps share runs, tyre sets and session time; claims carry the single-session scope (M08A concern C-SINGLE-SESSION).
- **D.4 Cross-session and cross-circuit research.**
  - Pool qualified measurements descriptively, or test H1 to H3 under the section A rules.
  - Between-driver differences are not pooled into statements about driving style.
  - Cross-team differences are not attributed to the driver or to the car.
- **D.5 Temporal and causal interpretations.**
  - No corner-level time advantage and no causal interpretation is authorised in M09. Both are **prohibited** (gate rule G1, M08A concern C-LOCAL-TIMING, rule R1).
  - Model zone times may appear only in research documents, as labelled, unresolved model outputs.
- **D.6 Model-derived quantities.**
  - Peak deceleration, exit acceleration and the parabola minimum have no evidence use.
  - They are **exploratory** and are never used for a verdict.

**R0 (methodology and limitations).**
- **Status.** M08's R0 question, whether official timing-label construction leaks into lap boundaries, predictors and timing-error evaluation, remains **NOT RESOLVED**.
- **Path into M09.** In the M08A dependency graph, R0 (concern C-R0) reaches M09 only through sector labels: lap eligibility (M05 R1 uses sector times), the circuit reference built from eligible laps, and timing evaluation.
- **Effect on eligibility.** It therefore reaches comparisons, but not single-lap speed, gear or throttle observations. On a comparison it ties with R1 at conditional, so it does not change the eligibility.
- **Where it is shown.** R0 is stated here and in the M09 limitations section. Beside a finding, it is shown only where it is **material** (`evidence_gate.material_reasons`: removing it alone would relax the eligibility).
- **Not repeated.** It is not repeated in every header, figure, table or registry entry. It does not imply that every APEX measurement inherits the timing-label problem.

## E. Research dataset policy

- **E.1 Circuit diversity.**
  - M09 must not depend on repeatedly analysing Suzuka and Baku.
  - Datasets are chosen for research need and circuit characteristics, with meaningful variation in:
    - corner speeds (low, medium and high-speed dominant);
    - braking-zone count and severity;
    - elevation;
    - straight length;
    - street and permanent layouts;
    - regulation era (2018–2021, 2022–2025, 2026).
- **E.2 Prospective selection.**
  - Before any new session is requested, a selection record is written in `docs/research/m09/dataset-ledger.md`, giving:
    - the session;
    - its stratum;
    - the circuit characteristics, taken from metadata only (circuit information and markers, never results);
    - the research purpose;
    - the provenance.
  - Circuits are never chosen because they produced successful results earlier.
  - Circuits new to APEX research are preferred where they test generalisation.
  - Acquisition is per session and justified; there is no bulk download, and a session already cached is not downloaded again.
- **E.3 Historical regression data.**
  - Baku 2026, Suzuka 2025 and the M07/M08 development sessions are regression references and comparison controls.
  - They are reported separately from newly investigated evidence and do not count toward the new-circuit criterion (F.8).
- **E.4 Access controls are unchanged.**
  - The validation firewall (`apex.validation.catalogue.assert_access`) runs before every session-data load.
  - Protected sessions are distinct from circuits. However, the existing M06 decision D1 currently excludes Monza, the Hungaroring, Spa, Monaco and Interlagos from development **in every season**, and that control stands.
  - Using another season at those circuits would need a separate recorded decision that amends D1. M09 does not make that decision.
  - No validation or sealed session is ever requested.
- **E.5 Provider access.**
  - Since 1 December 2026, unauthenticated live-timing requests have returned HTTP 401.
  - No credentials are used without an owner decision.
  - If acquisition is impossible, the shortfall is reported against F.8; the criteria are not rewritten.

## F. Acceptance criteria for M09

These criteria are fixed before any new M09 real-data result exists. They are not rewritten afterwards. A shortfall is reported as unmet.

**Engineering**

- **F.1** Every M09 measurement row carries the section G provenance fields; a test fails any row without them.
- **F.2** Every reported statement passes through the evidence gate, and none is presented above its eligibility (`require`).
- **F.3** No M09 table, figure or report text presents a corner or zone time difference as a finding, or uses causal wording; a test scans outputs and claim text.
- **F.4** No value is read, interpolated or differentiated across removed samples; tests cover each reader.
- **F.5** The default M07 path is unchanged: existing M07, M05 and M04 tests pass unmodified.
- **F.6** Regression references are reproduced:
  - the M07 Baku 2026 corner table;
  - the M05 Baku contrasts (11 of 156 separating under all four methods).

  Reproduction is exact, or within a stated floating-point tolerance.
- **F.7** `python -m pytest -q` and `python -m ruff check .` pass, and CI succeeds on the final commit.

**Scientific**

- **F.8** The M09 panel has at least 6 qualifying sessions selected under section E, including:
  - at least 3 at circuits not previously analysed in APEX research;
  - at least 2 regulation eras;
  - low-speed-dominant, high-speed-dominant and street layouts.
- **F.9** For every panel session and use, the counts of supported, conditional, exploratory and prohibited measurements are reported, including those withheld (no selective reporting).
- **F.10** H1, H2 and H3 each receive a verdict under the section A decision rule, negative or not evaluable results included.
- **F.11** Every registered M09 claim passes `apex.evidence.authorize` at or below its gate eligibility.
- **F.12** An independent technical review closes M09, with at most three cycles.

Completing M09 does not depend on any hypothesis passing.

## G. Provenance and reproducibility

**G.1 Measurement row.** Every measurement row carries the fields of `evidence_gate.record`:
- **Input identity:** session (registry form), driver, lap, zone, quantity, and the comparison partner.
- **Use and claim class.**
- **Unit and basis.**
- **Value**, from the primary method D.
- **Support interval:** low, high and the method that produced them.
- **Spatial step** v·dt.
- **Alignment and comparison outcomes.**
- **Every check with its outcome.**
- **Measurement status and eligibility.**
- **Binding and material reasons.**
- **Notes.**
- **Protocol and analysis versions.**

**G.2 Session manifest.** Each session additionally records:
- the FastF1 version and cache provenance;
- the deciding laps with their official times;
- the reference length and calibration laps;
- the registration methods;
- the code commit;
- this protocol's version and freeze hash.

**G.3 Units.** Units are km/h, m (reference metres), s, gear, g and m/s². The sign convention is A − B, where A is the higher-ranked driver of the battle segment.

## H. Freeze and amendments

- **H.1 Freeze record.** `protocol.sha256` lists the SHA-256 of this file and of the files that implement sections C and D:
  - `src/apex/corner_analysis/contracts.py` and `evidence_gate.py`;
  - `src/apex/evidence/measurement.py`, `authorize.py` and `model.py`.
- **H.2 How the hash is computed.**
  - The SHA-256 is taken over each file's bytes with CRLF normalised to LF, so it does not depend on a Windows working copy.
  - `python scripts/m09_protocol_freeze.py --verify` checks the latest record.
  - `--write` creates a record and refuses to overwrite one.
  - A test runs the verification on every test run.
- **H.3 Amendments.**
  - Any change to a frozen file needs a dated amendment appended below, numbered M09-A1, M09-A2 and so on. Each states:
    - what changed;
    - why;
    - whether any M09 real-data result had been seen.
  - Each amendment has its own record (`protocol-A<n>.sha256`).
  - The text above the amendments section, the original record and every numerical definition stay unchanged.
  - Earlier frozen protocols, hashes, results and verdicts are never edited.

## Amendments

### M09-A1 (3 December 2026): methodological corrections before the prospective panel

- **Status and timing.**
  - Written and frozen ([`protocol-A1.sha256`](protocol-A1.sha256)) before any M09.5 panel session was requested.
- **Development data already seen.**
  - Baku 2026 Q: the M09.3/M09.4 runs of battles A, B and C, and the investigations below.
  - Baku is previously exposed development evidence. Nothing in this amendment was tuned to make a Baku result pass, and no prospective result exists yet.
- **What is unchanged.**
  - Every numerical definition above.
  - The M08A results and the M05 published results.

**A1.1 Target-lap integrity of an analysed lap outside the eligible panel** (`PreparedSession.target_for`).
- **The procedure.**
  - The reference panel is the M08A population: every M07 alignment-eligible lap of the session that survives cleaning.
  - A lap inside the panel keeps its panel result.
  - Any other analysed lap is appended alone to the panel and judged against it, using the frozen functions and thresholds (`TargetConfig`, `ScreenConfig`). Only that lap's record is kept.
- **Why it is needed.** At Baku the deciding laps RUS 25 and LEC 22 are outside the panel, because of a session-wide track-status code that M07 does not treat as local exposure. Without this procedure, every location measurement of those laps was "not assessed".
- **Verified properties:**
  - the target is never part of its own reference (anchor statistics are leave-one-out; consensus support subtracts the lap's own coverage and divides by the number of other laps);
  - the panel's own results are unchanged by the addition;
  - the thresholds keep their M08 and M08A meaning;
  - a panel of fewer than 5 laps (`ScreenConfig.min_laps`) leaves the label-free statistics undefined, so the lap is "not assessed", never passed;
  - the evaluation-truth fields are never read.
- **Limitations.**
  - The panel is defined by M07 alignment eligibility, so a target lap may have a different flag or track-status context from the panel laps.
  - The consensus statistic inherits the frozen M08 convention that a lap covers its own sample cell.
  - The diagnostics' known sensitivity is unchanged (M08A: 3 of 13 displaced COTA 2018 laps missed), so a pass still carries the C.5 limitation.

**A1.2 Local-yellow exposure for cohort eligibility.**
- **The rule.** Exposure is judged by registering the cleaned lap with method D on the battle's circuit, as M07 does. This follows the permanent rule that no registration integrates removed (frozen) samples.
- **Why it changes from M05.** M05 registered the raw lap.
- **Effect at Baku.** For all 45 yellow-coded laps of the six battle drivers, the raw-lap and cleaned-lap method D registrations give the same exposure verdict (`outputs/generated/m09/m09_5a/flag_exposure_raw_vs_clean.csv`), so cohort eligibility is unchanged there.
- **Historical results.** The M05 published results keep their raw-lap procedure and are not recomputed.

**A1.3 Registration disagreement of station speeds** (finding; no change to the rules).
- **The observation.** At the Baku deciding laps, speeds read at the reference exit station differ between methods by a median of 14 km/h (42 of 54 reads spread 10 km/h or more), against 2.4 km/h at the entry station and 1.2 km/h at the zone end.
- **The cause** is genuine spatial uncertainty, not a numerical defect:
  - Method B places the car a median 8.9 m from the other methods at the exit stations, while C, D and E-path agree within about 1 m.
  - The speed gradient there is steep: a median 1.09 km/h per metre while the car accelerates, against 0.30 at the zone end.
  - The observed spread follows the station offset multiplied by the local gradient (correlation 0.89 over the exit reads).
- **Its effect.**
  - It leaves the event identity unchanged (station reads have none).
  - It widens the disclosed envelope, so these reads are conditional.
  - It decides comparison directions: most deciding-lap exit-speed comparisons are alignment-sensitive or reversed, which the D.2 rule already withholds.
- **No change.** No tolerance is introduced, and the reader and gate are unchanged.

**A1.4 Operational details of H1 to H3** (implemented in `src/apex/corner_analysis/hypotheses.py`; the statistic, decision rule, clusters and thresholds of section A are unchanged).
- **H1 items.**
  - Population: deciding-lap comparisons (D.2) of quantities with an evidence use, where both laps' measurements are fit for use (qualified, or qualified with flags).
  - Class 1: comparisons classified robust. Class 0: comparisons classified alignment-sensitive or within resolution. Reversed or unsupported comparisons are excluded.
  - Outcome: the cohort contrast of the same zone and quantity is "exceeds" in the direction of the deciding-lap primary-method (D) difference. The contrast is recomputed on the drivers' other eligible laps, with the deciding laps removed.
  - Items whose cohort contrast is not judged ("too few laps", "unsupported"), or whose battle has no cohort, are excluded.
- **H2 items.**
  - Population: event-location measurements of every analysed lap (deciding and cohort laps, one per session, driver, lap, zone and quantity) with alignment "agree" or "spread_disclosed".
  - Local event speed: the mean of the two bracketing samples' speeds, or the sampled minimum for the minimum-speed location.
  - Class 1: speed below the session median of these items.
  - Outcome: "spread_disclosed".
- **H3 items.**
  - Population: cohort downstream zones whose +0 m and +200 m verdicts are both judged ("exceeds" or "overlapping").
  - Class 1: the exit (+0 m) separates.
  - Outcome: +200 m "exceeds", in the exit's direction for class 1.
- **Bootstrap.**
  - Pooled proportions (summed counts within the resampled clusters); clusters are sorted, and the generator is `numpy.random.default_rng(20261203)`.
  - A resample with an empty class is undefined. If fewer than 95 % of resamples are defined, the verdict is NOT EVALUABLE.

**A1.5 Figure selection** (fixed before results, to prevent selective display).
- **Battle-level figures.** These are drawn for battle A of the first panel slot, in ledger order, whose battle A was analysed and has a cohort. If no battle A has a cohort, the first analysed battle A is used.
- **The corner-anatomy zone.** The zone of that battle with the largest reference speed drop (start minus minimum reference speed).
- **Panel-level figures.** These show every session, battle and use, including limited and unsupported ones.

**A1.6 Freeze extent.**
- `protocol-A1.sha256` covers:
  - this file;
  - the section H.1 files;
  - the implementation of the measurements and hypotheses: `src/apex/corner_analysis/{session,phases,cohort,downstream,pipeline,hypotheses}.py`.
- Any later change to these files needs a further amendment.

### M09-A2 (3 December 2026): corrections after the independent review

- **Status and timing.**
  - Written during M09.6, **after** every M09.5 panel result had been seen: all six sessions, 18 battles, the evidence counts and the H1 to H3 verdicts.
  - Frozen ([`protocol-A2.sha256`](protocol-A2.sha256)) before the panel was re-analysed with it.
- **Trigger.** The independent review (Codex, cycle 1) verified three implementation defects in `phases.py` against requirements already written above:
  - C.3: a measurement computed on only part of its domain must carry a limitation;
  - F.4: no value may be read, interpolated or differentiated across removed samples;
  - G.1: every measurement row carries the spatial step and the provenance fields.
- **What changed** (`src/apex/corner_analysis/phases.py` only):
  - **A2.1 Minimum-search domain.** The minimum speed, its location and the gear at the minimum receive a recorded limitation (a `flag:` check) when the zone's search domain contains removed samples, or a sample interval over 0.6 s, under any method. Before, only the minimum sample's own neighbours were inspected.
  - **A2.2 Derived readers.**
    - The exit acceleration (1 s after the minimum) is left missing (`bridged`) when removed samples lie between the minimum and the 1 s endpoint. This applies to the M07 reader only; the M05 historical replay is unchanged.
    - A full-throttle recovery whose 0.5 s sustain reaches a zone end lying in unobserved data receives a recorded limitation.
  - **A2.3 Provenance.**
    - Measurement rows carry the spatial step v·dt under method D: the event or minimum bracket width for locations and minima, and the distance between the bracketing samples for station reads. A window maximum has none.
    - Deciding-lap comparison rows carry the G.1 fields of the comparison record.
- **Why these are corrections, not new methods.**
  - Each implements a requirement written before any panel result.
  - No threshold, definition, hypothesis, item rule, decision rule or cluster changes.
  - A2.1 and A2.2 can only add limitations or withhold a derived value; they never raise an eligibility.
- **Expected effect, stated before the re-analysis.**
  - The H1 to H3 items depend on alignment classes, on fitness for use (qualified or qualified with flags) and on cohort verdicts. A recorded limitation leaves fitness unchanged, so the items and verdicts should be unchanged.
  - Some supported minimum speeds and gears should become conditional, and some exploratory exit accelerations should become missing.
  - The re-analysis is reported against the original M09.5 output.
- **Not changed.**
  - The frozen panel runner (`scripts/m09_panel.py`, `panel.sha256`) and the panel.
  - The M08/M08A position screen (`src/apex/integrity/position.py`, frozen by M08 and M08A), whose consensus grid placement depends on the target lap's coordinates (review finding V6). This is disclosed and audited for the panel in the M09 report; correcting it needs an M08A amendment.
  - The M04 descriptor module and the M05/M07 historical paths.
- **Freeze extent.** `protocol-A2.sha256` covers the same files as A1.6.

### M09-A3 (3 December 2026): provenance completion (G.1), no change to any value

- **Status and timing.**
  - Written during M09.6, **after** every M09.5 result and every M09-A2 re-analysis result had been seen.
  - Frozen ([`protocol-A3.sha256`](protocol-A3.sha256)) before the panel tables were regenerated with it.
- **Trigger.** While preparing the F.1 test over the published tables, I found that A2.3 had not covered every row:
  - the 2,941 downstream station reads had no spatial step;
  - the downstream deciding-lap comparison rows had none of the G.1 provenance fields;
  - rows that never reach the evidence gate (model-derived quantities under D.6, and events absent under every method) had no claim class, basis or versions.
- **What changed** (provenance fields only):
  - **A3.1 Downstream station reads** (`downstream.py`). Each read records the spatial step v·dt under every method: the distance between the two retained samples that bracket the station. The lap record carries the method D step.
  - **A3.2 Downstream comparisons** (`downstream.py`, `pipeline.py` passes the lap records). Each deciding-lap comparison row carries the G.1 fields of its comparison record, and the larger of the two laps' spatial steps.
  - **A3.3 Rows outside the gate** (`phases.py`).
    - Derived quantities and absent events carry a claim class (derived descriptor), a basis, empty support, alignment, comparison and check fields, and the protocol and analysis versions.
    - Their measurement status ("not applicable") and eligibility (exploratory for derived quantities, none for an absent event) are unchanged.
- **Why this is a correction.** G.1 and F.1 were written before any panel result. No value, check, measurement status, eligibility, item, verdict, threshold, definition, hypothesis or decision rule changes, and no step is used by any rule.
- **Expected effect, stated before regeneration.** Every value, status, eligibility, H1 to H3 item and verdict, cohort verdict and claim is identical to the M09-A2 output. Only the added provenance columns differ.
- **Not changed.** Everything listed as not changed under M09-A2. The row-level `protocol_version` and `analysis_version` strings remain the frozen constants of `contracts.py`; the amendment state of each session is recorded in its `manifest.json`.
- **Freeze extent.** `protocol-A3.sha256` covers the same files as A1.6.

### M09-A4 (3 December 2026): withheld-comparison provenance after review cycle 2

- **Status and timing.**
  - Written during M09.6 after independent review cycle 2, with every M09.5, A2 and A3 result seen.
  - Frozen ([`protocol-A4.sha256`](protocol-A4.sha256)) before the panel tables were regenerated.
- **Trigger.** The reviewer found that the 367 deciding-lap phase comparison rows withheld because one side has no measurement had blank identity, basis, status and versions. These are derived quantities and absent events.
- **What changed** (`phases.py`, provenance fields only): a withheld comparison row carries:
  - the session and the partner;
  - its use, unit and claim class (conditional comparison);
  - a basis;
  - measurement status "not applicable";
  - a note "not compared: A …, B …";
  - the protocol and analysis versions.

  Its eligibility stays empty: no comparison was made.
- **Scope of the A2.2 readers, stated explicitly.**
  - The M09 exit-acceleration mask applies to the M09 M07-reader path only.
  - The underlying M04/M07 descriptor (`apex.corners.descriptors`, frozen with M07) is unchanged and still differences across interior gaps when called directly. M07's own outputs are not M09 evidence.
  - The zone-end guard of A2.2 is defensive. The gap-aware descriptor already withholds any full-throttle sustain that crosses removed data or an interval over 0.6 s, which is why the guard never fires on the panel. It is tested directly.
- **Expected effect, stated before regeneration.** Provenance columns of withheld comparison rows only. No value, status of a measured row, eligibility, item, verdict or claim changes.
- **Freeze extent.** `protocol-A4.sha256` covers the same files as A1.6.
