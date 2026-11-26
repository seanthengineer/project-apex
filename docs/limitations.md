# Research limitations and claims policy

**Status:** Applies to all stages.

1. **Observational data:** Performance differences are associations. Car setup, driver inputs, tires, track conditions, dirty air, traffic, fuel and energy deployment may differ.
2. **Missing states:** Steering, brake pressure, tire forces, actual slip, aero balance and suspension loads are not directly measured in standard public FastF1 feeds.
3. **Sampling:** Channels may be processed, sampled asynchronously or interpolated. Derivatives amplify noise.
4. **Spatial alignment:** Integrated driven distance depends on the chosen path; fixed distance on two laps is not automatically the same physical corner position.
5. **Model assumptions:** Constant acceleration, friction ellipses and steady-state bicycle models are simplifications, not measured F1 truth.
6. **Variability:** Race format, session year and API access affect available data, particularly DRS/active aerodynamics and energy information.
7. **Generalization:** Results from a particular driver, car, year or corner must not be generalized to all Formula 1 cars.
8. **Bibliography:** The approved theoretical document is an engineering literature synthesis; not all specialized equations have been matched to exact pages of full-text originals.
9. **Novelty:** A custom metric is not a validated new scientific discovery until baseline comparison and prior-art checks are complete.

Every report must state which limitations materially affect its conclusions.

## Scope-specific limits, November 2026

- **Behaviour versus intrinsic style:** Public streams describe selected actions and speeds under specific cars/conditions. Single-lap differences cannot establish a stable, innate driver technique.
- **Car versus driver:** Within-driver repeated laps reduce identity confounding but change with fuel, tyres and track; teammate laps may differ in setup; cross-team laps mix car and driver. Do not imply a unique cause.
- **Position feed:** The initial M02a report found X/Y positions nearly coincident across drivers. Common-provider-path snapping is a hypothesis, not independently verified, and lateral racing lines cannot be inferred reliably from this evidence.
- **Precision:** Reported 48 ms pairwise alignment uncertainty is provisional and case-specific. Calibrated official-sector matches cannot validate arbitrary corner timing. Separate between-anchor error from abrupt slow-corner artifacts.
- **Statistical dependence:** Multiple laps or paired corners from the same driver/session do not automatically count as independent observations.
- **Data source:** The OpenF1 audit reported no additional usable observations for the initial sample. Matching FastF1/OpenF1 outputs should not be treated as independent corroboration.

The research outcome remains **lap-time performance**; observable cornering behaviour provides descriptive context and testable associations, not causal attribution.

## M02b findings that limit current claims

- **Development data only:** Suzuka 2025 Q, leave-one-team-out. Not independent validation.
- **No real ground truth between timing lines:** at corner scale, accuracy is supported only by synthetic tests.
- **Simpler Method D outperformed Method E-path** at withheld timing lines.
- **Uncertainty calibration is provisional and empirical:** an extra ~40 ms term was required, and its source is unexplained.
- **Slow-corner ΔT steps of 100–200 ms are unresolved artefacts or effects.**

## Decisive Qualifying Margins: specific limitations (D-009)

- **One lap pair per battle:** a battle is a single comparison.
  - Official whole-lap margins are exact.
  - Any **modelled local (sub-lap) difference** carries reconstruction uncertainty that must be quantified for the sections concerned.
  - The only real-data estimate so far is the M02b development figure: a pairwise SD of about 54 ms for errors at withheld official timing lines. It describes accuracy *at timing lines*. It is **not** a general lower bound on resolvable corner differences.
  - Between-line accuracy has not been validated.
- **A small official gap is not a localised cause:** a 0.01 s margin does not show which corner decided the result. Offsetting section differences are expected.
- **Cross-team battles:** most pole and cut-line battles involve different cars, so car, setup and driver effects are confounded. Results are not attributed to driver skill.
- **Run conditions:** the two deciding laps may differ in track evolution (time within the segment), tyre age and freshness, tow, traffic, wind and track temperature.
- **Segment rules:** eliminations, deleted laps, red flags and format changes vary by season and must be handled by rule. A battle may be undefined or excluded.
- **Classification:** official classification, not post-penalty starting grids.

## M04 findings that limit current claims (Two-Driver Corner Atlas, Baku 2026)

- **Corner-level time allocation is unresolved.** For the pole pair, 9 of 10 corner zones are unresolved. The one "indicative" zone largely overlaps the exact official sector 3.
- **Station error dominates at slow corners:** a station error δσ shifts a passing time by δσ / v.
  - At about 90 km/h, 1 m is worth about 40 ms.
  - Registration methods disagree by 10–23 m in Baku's slow middle sector.
  - 60 m changes of 150–270 ms in ΔT are registration artefacts.
- **The method ranking is session-dependent.** At withheld Baku timing lines (leave-one-team-out, development only), the single-lap error SD is about 50–57 ms for C, D and E-path, against 34–43 ms at Suzuka. D's Suzuka advantage does not replicate.
- **Event timing resolution is one sample interval** (~0.24 s, typically 10–30 m). Braking and throttle points are reported as brackets and compared only when the brackets are disjoint under every registration method.
- **Stale repeated car samples occur in the FastF1 feed** (131 of 373 Baku laps). They are excluded by an explicit rule; undetected stale values remain possible.
- **Straight-line speed differences in 2026** may reflect power-unit energy deployment, which is not observed.
- **Stations are reference metres, not official track distance.** The Baku reference is 5,960.5 m against a published 6,003 m centreline length.
  - Speed-integrated (5,956 m) and position-derived (5,959 m) lap distances agree with the reference, and elevation adds 2 m.
  - The rest is consistent with a centreline-versus-driven-line difference, but this is not proven; a shared sensor calibration bias cannot be excluded.
  - Relative comparisons are unaffected ([M04 report §3.1](research/m04/report.md#31-reference-length-versus-the-published-6003-m)).
- **The supplemental LAW vs BOR comparison is not condition-equivalent.** LAW's Q1 lap passed yellow-flagged marshal sectors 4–5. Those figures carry a warning, and no difference there is attributed to the drivers.

## M05 findings that limit current claims (repeated laps, Baku 2026; corrected 26 Nov 2026)

- **Laps of one driver are not exchangeable units.** They share runs, tyre sets and session time.
  - Lap-level relabelling calculations are descriptive references only; they do not rule out lap-to-lap variation.
  - With one run per driver per segment, a session has about 6 comparable units. The smallest attainable relabelling tail fraction is then 2/20 (2/8 within segments).
- **Removed car samples must stay unknown everywhere.** That covers registration, interpolation, event detection, derivatives and figures.
  - The 15 Nov M05 version integrated frozen speeds and interpolated across removed frames. The correction withdrew one downstream claim (T11–T12 +200 m).
  - The speed integral across a removed interval is a linear model estimate, checked against the position feed and by stress bands.
- **Registration methods are related.** D is C with anchors, and B and E-path share the speed integral, so agreement between them is a sensitivity check, not independent confirmation.
- **Driver-specific station error limits station-read speeds.** Two separated entry speeds (T1, T2) break under 2–5 m shifts of one driver's stations. Method C shows a 3 m between-driver offset at S2.
- **The 104 ms zone-time screen assumes independent crossing errors.** A driver-specific bias is not in it.
- **Car, power unit, tyre use, run plan and driver are confounded** in every M05 comparison.
