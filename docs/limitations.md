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
