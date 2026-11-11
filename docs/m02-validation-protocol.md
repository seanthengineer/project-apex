# M02 validation protocol: spatial and timing alignment

**Status:** DRAFT, **not frozen**. Updated at the M02b closeout; results are in [`docs/research/m02b/`](research/m02b/README.md). The settings below are development proposals. They are frozen only when this document is approved, **before** any validation session is downloaded. Nothing here is a validated result. The gate in §9 is **not met**: see the open items in the M02b report.

## 1. Purpose and claim boundary

M02 reconstructs, for every eligible lap, **the time at which the car passed each station of a shared circuit reference**, together with a stated local uncertainty. Downstream corner and section analyses may use a time difference only where that uncertainty resolves it (§8).

**Out of scope:**
- physical racing lines (provider X/Y appears snapped to a common path);
- forces, brake pressure or driver intent;
- performance conclusions of any kind.

## 2. Method E (the model under test)

Method E combines three inputs:

1. **Speed-integrated local progression.** u(t) = ∫ v(τ − τ_lag) dτ is the trapezoidal integral of the raw Speed channel (km/h → m/s) on a fine time grid, with the car feed shifted by a fixed lag τ_lag.
2. **Registration against a shared circuit reference.** Each raw position sample is projected onto a reference line r(σ), where σ is the reference arc length in metres and the finish line is at σ = 0. Projection is continuity-constrained: the search is limited to a window around the station predicted from u(t). This prevents wrong-branch matches at crossovers.
3. **Official sector timing constraints.** The official lap start, S1, S2 and finish times are tied to the estimated timing-line stations σ_FL = 0, σ_S1, σ_S2 and σ_FL + L.

**Model.** The station is the car's own integrated distance plus a slowly varying correction:

  σ(t) = u(t) + c(u(t))

c(u) is a smooth function of the car's own integrated distance. It absorbs speed-scale error and the difference between driven path length and reference length, both of which act per metre travelled rather than per second.

c is estimated on a regular u-grid by penalised weighted least squares:

  minimise  Σ_i (y_i − c(u_i))² / s_i²  +  λ_c ∫ c''(u)² du

**Observations y_i:**
- position samples: y_i = σ_i − u(t_i), with noise s_i² = s_g² + (v_i · s_τ)². Here s_g is the geometric noise (m) and s_τ the timestamp jitter (s), so a slow car is located more precisely in metres;
- anchors: y_k = σ_k − u(t_k), with s_k = v_k · s_anchor (near-hard constraints).

**Uncertainty.** Under the matching Gaussian interpretation, the posterior covariance of c gives:
- the station SD at each point;
- the time SD, σ_t(σ) = sd_σ / σ̇;
- the time SD over any section [σ₁, σ₂], including the covariance between its two ends.

**Path model (proposed default, "E-path").** The car's speed integral follows its *driven* line, while stations follow the *reference* line. A smooth, unobserved lateral offset n(u) changes progress along the reference by about n·κ per metre, where κ is the reference curvature (known). The correction therefore becomes

  c(u) + ∫ κ(σ(u′)) n(u′) du′

and the two terms are estimated jointly. The extra term has a Gaussian prior (s_n = 3 m per ℓ_n = 50 m) and smoothness λ_n. The problem stays linear, so the posterior covariance is still available.

Provider X/Y appears snapped to a common path, so n is **not** a measured racing line. It is a nuisance term, absorbed only through progress along the track, and must never be reported as a line estimate.

Evidence (M02b synthetic study, 12 pairs):
- the median, over pairs, of each pair's worst delta error fell from 80 ms (E-dist) to 44 ms (E-path);
- the single worst pair error fell from 149 ms to 117 ms.

On Suzuka timing lines the path model improved held-out RMS only from 45.4 to 43.5 ms.

**Earlier variant (comparison only).** The M02a prototype ("E-time") used the same structure with the correction smoothed in **time**. It is retained only for comparison.

**Baselines.**

| Code | Method | Anchors used |
|---|---|---|
| A | Speed-integrated distance | Lap start |
| B | Lap distance normalised to the reference length | Start and finish |
| C | Position projection only, smoothed in time | None |
| D | C plus a piecewise-linear clock correction | All available |
| E-time | M02a prototype, correction smoothed in time | All available |

## 3. Data and split

| Role | Data | Use |
|---|---|---|
| Development | 2025 Japanese GP Q (Suzuka), local cache | Implementation, debugging, parameter selection |
| Validation | 2025 Monza Q, Hungaroring Q, Spa Sprint Qualifying + Q | Evaluated once, after this protocol is frozen; at most one documented revision |
| Sealed test | 2025 Monaco Q, Interlagos Q | Opened once, after validation |

**Rules:**
- Splits are by whole session, never by lap.
- **Leave-one-team-out (LOTO) testing within Suzuka is internal development validation, not independent external validation.** Suzuka results are used for development and parameter selection only and are reported as such.
- All tuning (λ_c, s_g, s_τ, τ_lag, projection window, quality thresholds) happens on Suzuka.
- No validation or test session is downloaded until this protocol is approved.

## 4. Eligibility

There are two separate tiers, so that a pace filter never decides which laps can be aligned.

**4.1 Alignment eligibility** (laps used to build the reference and to evaluate registration):
- IsAccurate; not deleted; track status green throughout;
- no pit in or out (the pit lane leaves the reference);
- all three sector session times present;
- a raw position sample within 0.75 s of each of the four timing events;
- no zero-filled samples within the lap.

**No lap-time filter applies.** Slower clean laps are useful because they add speed diversity. This replaces the provisional 107% filter for alignment purposes.

**4.2 Comparison eligibility** (laps used in performance comparisons, a later milestone):
- alignment-eligible; push lap (lap time ≤ 103% of that driver's best in the same session part);
- same compound class;
- tyre-age and Q-part differences recorded as covariates.

The thresholds are provisional and will be reviewed with analysis-design work.

**4.3 Section quality** (applied to **each lap and each analysed corner or section**; replaces the lap-level 1.6 s gap rule):

| Check | Metric | Pass | Warn | Fail |
|---|---|---|---|---|
| Sampling gap | Longest interval D with no sample in either feed, overlapping the section ± 50 m | ≤ 0.6 s | 0.6–1.5 s | > 1.5 s |
| Car / position feed gap | Same, per feed | ≤ 0.6 s | 0.6–1.5 s | > 1.5 s |
| Position support | Raw position samples inside the section | ≥ 2 | 1 | 0 |
| Registration residual | RMS of position residuals divided by s_eff | ≤ 3 | – | > 3 |
| Monotonicity | Reconstructed station strictly increasing | yes | – | no |

**Derivation (M02b synthetic study).** Section-time error scaled with gap **duration**, not unsampled distance: at equal metres, slow sections suffer more. The fit's own covariance does not see gaps, because u(t) is treated as exact. Each section's uncertainty therefore adds an empirical gap term in quadrature:

  sd_section = sqrt(sd_model² + (k_gap · D²)²), with k_gap = 0.05 s/s²

This tracks the fast-section error up to D ≈ 2.2 s and is conservative elsewhere. Distances are still reported, for information only. All values are provisional until this protocol is frozen.

## 5. Timing-line stations and reference

- **Building the reference.** The reference is built by iterating two steps: continuity-constrained projection, then periodic penalised smoothing of x(σ) and y(σ) on a 2.5 m grid, using pooled alignment-eligible laps.
- **Locating the timing lines.** Each timing-line station is the median, over calibration laps, of the speed-propagated telemetry station at the official event time.
- **Evaluation rule.** For any evaluated lap, the reference and the line stations are estimated **without that lap's team** (LOTO), so no information leaks from the evaluated lap or its teammate.

## 6. Tests

**6.1 Synthetic known-answer tests** (automated, pytest). These use a figure-eight circuit with a grade-separated crossover, slow hairpins and fast sweeps, a physically limited speed profile and exact true timing.

| Test | Pass criterion |
|---|---|
| Noise-free recovery (only 0.1 m quantisation and 0.24 s sampling) | Station error < 0.5 m; station-equivalent time error \|Δt\|·v < 0.5 m everywhere (the speed integral alone drifts locally by up to about 0.4 m between 0.24 s speed samples); RMS time error < 2 ms. An absolute 2 ms maximum is physically unattainable: 0.1 m quantisation at a 24 m/s hairpin alone is about 2–4 ms |
| Irregular sampling (Δt 0.02–1.04 s) and outages (≥ 1 s at slow and fast points) | Error bounded and reported |
| Crossover | No wrong-branch projections, with and without noise |
| Incomplete coverage (start of lap missing) | Bounded error |
| Different path (lateral offset, different length) | Station recovered |
| Speed-scale error ±0.5%, lag, 1 km/h and 0.1 m quantisation, 33 ms position jitter | Error statistics reported against a noise-free baseline |
| Invariants | ΔT_AA = 0; ΔT_AB = −ΔT_BA; time monotone in station |
| Gap sensitivity | Error as a function of gap length and location; sets the §4.3 thresholds |

**6.2 Timing tests on real data (Suzuka, internal).**
- Leave-one-anchor-out: withhold S1 (fit start, S2, finish), then separately S2 (fit start, S1, finish), and predict the crossing time.
- Run on every alignment-eligible lap, with LOTO references and line stations.
- **A withheld line is a validation target only for its own lap.** The anchors used in the fit are calibration inputs and are never reported as evidence of accuracy.

**6.3 Calibration of the uncertainty claims.**
- Report the fraction of held-out errors within ±1σ and ±2σ of E's predicted SD; nominal coverage is 68% and 95%.
- If coverage is poor, the noise parameters are recalibrated on Suzuka. The predicted bands remain model-based estimates and are reported as such.
- **M02b finding (Suzuka, development).** With near-hard anchors, the model SD (about 9 ms) covered only 36% of held-out errors at 2σ, against 98% on synthetic data.
  - Softening the anchors did **not** change the errors (SD about 42 ms).
  - Adding an extra error term σ_ε of 35–50 ms gave 92–98% coverage. This is an **empirical** inflation.
  - **Closeout verification revised the explanation.** Held-out errors of D and E-path correlate at only 0.18, so noise in the official event itself, which both methods would share, can account for at most about 15 ms. Most of the error is method-specific reconstruction error, and E's errors track projection-only C (r = 0.90). The physical source is unresolved. The leading hypothesis is a slowly varying offset between the telemetry clock and the official clock, which D's piecewise clock correction partly absorbs.
  - Proposed: carry σ_ε ≈ 40 ms as a provisional, empirically calibrated term, and investigate its source before freezing.
  - Consequence: this held-out test does not demonstrate between-anchor accuracy better than about 35–40 ms (single lap).

## 7. Metrics and statistics

**Per method:**
- held-out error: mean, SD, median |e|, p90 |e|, max |e|;
- roughness of the delta curve: total variation in s/km.

**Shared laps and drivers.** Repeated comparisons share laps and drivers, so they are not independent:
- primary statistics are computed **per lap**;
- confidence intervals use a **cluster bootstrap over drivers** (2,000 resamples);
- statistics over pairs of laps are descriptive only.

**Sensitivity.** Vary λ_c, s_g, s_τ, τ_lag, the projection window, the reference source (all laps vs LOTO subsets) and coverage (injected outages). Report the change in held-out error and in section times.

## 8. Uncertainty reporting and the interpretation rule

**What every reconstructed curve carries:**
- its ±1σ band;
- quality flags for each section;
- provenance: FastF1 version, session, laps, reference hash, configuration.

**When a difference may be interpreted.** A section time difference between two laps may be described as resolved only if:
- |ΔT_section| > 2 · sqrt(sd_A² + sd_B²), using each lap's section SD with its covariance;
- both laps pass section quality.

Otherwise it is reported as **unresolved**.

**Calibration status.** Until validation is complete, every band is labelled "development-calibrated (Suzuka)".

## 9. Gate to independent validation

Validation data may be downloaded only when **all** of the following hold:
- the synthetic suite passes;
- the Suzuka LOTO held-out metrics and calibrated coverage are reported for E and all baselines;
- the slow-corner artifact investigation is documented;
- this protocol and its frozen settings are approved by the project lead.
