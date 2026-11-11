# M02b Research Report: Method E prototype for spatial and timing alignment

**Milestone:** M02b (Project APEX, November 2026).

**Status:**
- Completed development milestone.
- Development data only: 2025 Japanese GP Qualifying, Suzuka.
- **No independent validation has been performed.**
- **No performance conclusions are drawn about any driver or team.**

**Authors:** implementation and analysis by an AI coding assistant. Research direction, reviews and decisions by the project owner and ChatGPT.

**Navigation:**
- [Gallery and overview](README.md)
- [Validation protocol (draft)](../../m02-validation-protocol.md)
- [Earlier M02 history](../m02-history/README.md)
- [Decision log](../../decision-log.md)
- Code: [`src/apex/alignment/`](../../../src/apex/alignment/)
- Tests: [`tests/alignment/`](../../../tests/alignment/)

---

## Contents

1. [Motivation](#1-motivation)
2. [Mathematical formulation](#2-mathematical-formulation)
3. [Implementation](#3-implementation)
4. [Experimental methodology](#4-experimental-methodology)
5. [Synthetic known-answer results](#5-synthetic-known-answer-results)
6. [Suzuka development results](#6-suzuka-development-results)
7. [Unexpected findings](#7-unexpected-findings)
8. [Closeout review: the fifteen questions](#8-closeout-review-the-fifteen-questions)
9. [Limitations](#9-limitations)
10. [Research status](#10-research-status)
11. [Reproducibility](#11-reproducibility)
12. [Open questions carried forward](#12-open-questions-carried-forward)

---

## 1. Motivation

APEX compares laps corner by corner. That needs **the time at which each lap passed the same physical point on the circuit**. Neither available coordinate provides it reliably.

**What M02a established** (preserved in [`../m02-history/`](../m02-history/README.md)):
- **Speed-integrated distance differs between cars.** Two cars whose position traces coincide to centimetres integrate to lap lengths 12.5 m apart, which gives a +0.174 s end-of-lap error against the official +0.012 s.
- **FastF1 X/Y positions sit on a common model path.** All drivers fall within a median 0.08 m of it, so the positions locate a car *along* the track well but carry no usable *lateral* (racing-line) information.
- **Position timestamps jitter by about 33 ms RMS.** Telemetry also disagrees with official timing lines by tens of milliseconds.
- **Official S1, S2 and finish times are exact on the official clock,** but there are only three per lap.

**What M02a.1 established:** OpenF1 serves the same observations as FastF1, so it is not an independent source.

**Method E was proposed to combine these imperfect sources:**
- speed for short-range shape;
- a shared reference line for geometry;
- official timing lines as constraints.

M02b implemented Method E as tested software, measured it against simpler baselines on synthetic known-answer data and on real telemetry, and investigated the 100–200 ms "slow-corner steps" that M02a reported.

## 2. Mathematical formulation

### 2.1 Quantities

| Symbol | Meaning | Status |
|---|---|---|
| t | Session time (s) | Measured (FastF1 `SessionTime`) |
| v(t) | Speed channel (m/s) | **Measured**, 1 km/h quantised, ~4 Hz, irregular |
| x_i, y_i | Position samples (m) | **Measured**, 0.1 m quantised, ~4 Hz, appear snapped to a model path |
| t_k | Official start, S1, S2 and finish times | **Measured** (official timing) |
| r(σ) | Reference line; σ = arc length (m), finish line at 0 | **Estimated** from calibration laps |
| σ_S1, σ_S2, L | Timing-line stations and reference length | **Estimated** (median telemetry station at official times) |
| κ(σ) | Signed reference curvature (1/m) | **Derived** from r |
| u(t) | Speed-integrated progression (m) | **Derived**: ∫ v(τ − τ_lag) dτ, trapezoid, 0.01 s grid |
| c(u) | Smooth correction (m) | **Latent**, estimated |
| n(u) | Lateral offset of the driven line from r (m) | **Latent nuisance**, estimated, **never reported as a racing line** |
| σ(t) | Station history (m) | **Reconstructed** |

### 2.2 Model

  **σ(t) = u(t) + c(u) + ∫₀ᵘ κ(σ(u′)) · n(u′) du′**

- **c(u) is smooth in distance travelled, not in time.** Speed-scale error and path-length differences act per metre. A correction smoothed in time, as in the M02a prototype "E-time", allows a large change per metre at low speed.
- **The path term** linearises how a driven line offset by n from the reference changes path length: ds_driven ≈ (1 − n·κ) dσ. The effect is largest in tight corners. κ is evaluated at a first-pass station estimate, so the problem stays **linear**.

### 2.3 Observations and noise

- **Position samples.** Projected onto r with a **continuity window** (±100 m around the station predicted from u). This prevents wrong-branch matches at crossovers. y_i = σ_i − u(t_i), with s_i² = s_g² + (v_i · s_τ)², s_g = 1 m and s_τ = 0.033 s.
- **Timing anchors.** y_k = σ_k − u(t_k), with s_k = v_k · s_anchor and s_anchor = 1 ms (near-hard). Anchors are **calibration inputs**. Only an anchor *withheld from the fit* is ever used as a test target.

### 2.4 Estimation

Penalised weighted least squares over grid values of c and n (5 m grid in u):

  min Σᵢ (yᵢ − ŷᵢ)²/sᵢ² + λ_c ∫ c″² du + λ_n ∫ n″² du + ∫ n² du / (s_n² ℓ_n)

The integral of κn is a cumulative-trapezoid matrix G applied to diag(κ)·n. The system is solved in closed form.

### 2.5 Uncertainty

Under the matching Gaussian prior, A⁻¹ (A = XᵀWX + penalties) is the posterior covariance of (c, n). The total correction is c + Gn, with covariance Q A⁻¹ Qᵀ where Q = [I G]. From this:
- **station SD** sd_σ(u);
- **passing-time SD** sd_σ / σ̇;
- **section-time variance** for [σ₁, σ₂], including the covariance between its two ends.

Two further terms are **empirical**:
- **Sampling gaps:** (0.05 s/s²) · D², with D the longest interval with no sample in either feed. Derived synthetically.
- **Real-data calibration:** an extra σ_ε ≈ 35–50 ms (§6.3).

### 2.6 Baselines

| Code | Method |
|---|---|
| A | Speed-integrated distance anchored at lap start |
| B | A rescaled to the reference length (normalised progress) |
| C | Projected stations smoothed in time; no timing anchors |
| D | C plus a piecewise-linear clock correction through the timing anchors |
| E-time | M02a prototype: correction smoothed in time |
| E-dist | E without the path term |
| **E-path** | Full model |

**Configuration used:**
- **E-path** = `MethodEConfig(path_model=True)`. Defaults: λ_c = 10⁶, λ_n = 10⁴, s_n = 3 m, ℓ_n = 50 m, lag 0.09 s.
- **λ_c selected by Suzuka cross-validation:** 10⁷ (§6.4). The library default was **not** changed.

## 3. Implementation

`src/apex/alignment/` is pure numpy. Only the adapter imports FastF1.

| Module | Responsibility |
|---|---|
| `types.py` | `RawLap` (read-only measured arrays) and `TimingAnchors`; raw data is never modified |
| `smoothing.py` | Penalised least squares; interpolation and second-difference operators |
| `geometry.py` | `ReferenceLine` (projection, curvature, rotation), continuity-constrained `project_track`, `build_reference` |
| `session.py` | Session reference and timing-line stations from calibration laps |
| `method_e.py` | `MethodEConfig`, `fit_method_e` (E-dist, E-time, E-path), `StationTrack` (reconstructed output with uncertainty) |
| `baselines.py` | Methods A–D |
| `delta.py` | `delta_curve` and `section_delta` (ΔT = T_A − T_B, positive = A slower) with uncertainty |
| `quality.py` | Alignment eligibility (no pace filter) and section quality (seconds-based gap rules, gap term) |
| `synthetic.py` | Closed figure-eight known-answer circuit, grip-limited speed profile, realistic lap simulator |
| `fastf1_adapter.py` | FastF1 → `RawLap`: unit conversion; zero-filled rows dropped and counted |

**Tests:** [`tests/alignment/`](../../../tests/alignment/), 57 tests in 9 files. Together with the 20 pre-existing tests, the suite totals 77.

## 4. Experimental methodology

### 4.1 Synthetic known-answer data
[`scripts/m02b_synthetic_study.py`](../../../scripts/m02b_synthetic_study.py)

**Circuit:** 5,504 m, one self-crossing, hairpins of 15–18 m radius. Straight lengths are solved so the loop closes exactly.

**Speed profile:** limited by grip (4 g lateral), braking (4.6 g) and power; 88–313 km/h; 87.7 s lap.

**Imperfections modelled in each lap:**
- 0.16–1.04 s irregular sampling;
- 33 ms position-timestamp jitter;
- 0.1 m and 1 km/h quantisation;
- speed scale 1.003 ± 0.002;
- 0.09 s car-feed lag;
- driven line offset 0–3 m from the reference.

**Truth:** exact time at every reference station.

**Experiments:**
- 24 laps through all methods: full lap, withheld S1 and S2;
- 12 independent pairs: delta error and the largest change over 60 m;
- outage sensitivity: 0–3 s outages at the slowest and fastest points;
- λ_c scan;
- lag misspecification.

### 4.2 Suzuka development data
[`scripts/m02b_suzuka_development.py`](../../../scripts/m02b_suzuka_development.py)

**Data:** FastF1 3.9.2 local cache, 2025 Japanese GP Q.

**Alignment eligibility**, with no pace filter:
- IsAccurate; not deleted; green throughout; no pit in or out;
- all timing events present;
- a position sample within 0.75 s of each event;
- no zero-filled samples in the lap.

Result: **100 laps, 20 drivers, 10 teams.**

**Leave-one-team-out (LOTO).** For each team, the reference and timing-line stations are built from the other nine teams' laps.

**Held-out test.** Withhold S1 (fit start, S2, finish), then separately S2, and predict the official crossing time.

**Statistics:**
- SDs with a **driver-cluster bootstrap** (laps and pairs share drivers);
- paired method comparisons on identical events.

**Further experiments:**
- 3×3 λ_c / λ_n grid and 15 one-at-a-time variants (half the laps);
- an illustrative VER lap 16 vs NOR lap 14 slow-corner investigation, with a reference excluding both teams;
- a follow-up anchor-noise experiment, [`scripts/m02b_anchor_noise.py`](../../../scripts/m02b_anchor_noise.py).

## 5. Synthetic known-answer results

Source: [`results/synthetic_summary.txt`](results/synthetic_summary.txt), reproduced bit-identically at closeout.

| Method | Per-lap RMS (ms) | Held-out S1 SD | Held-out S2 SD | Pair RMS | Pair worst, median over 12 pairs | Pair worst, single maximum | Largest 60 m step (median) |
|---|---|---|---|---|---|---|---|
| A | 205 | 67 (bias −94) | 126 (bias −207) | 135 | 381 | 1054 | 262 |
| B | 38 | 42 | 32 | 39 | 149 | 438 | 167 |
| C | 16 | 18 | 12 | 26 | 69 | 104 | 79 |
| D | 22 | 16 | 19 | 28 | 80 | 129 | 87 |
| E-time | 15 | 14 | 12 | 19 | 91 | 178 | 133 |
| E-dist | 10 | 9.4 | 7.9 | 13 | 80 | 149 | 119 |
| **E-path** | **7.7** | **9.5** | **7.9** | **10** | **44** | **117** | **50** |

**E-path uncertainty calibration:**
- held-out |z| < 1 for 71% and |z| < 2 for 98% (n = 48);
- along the lap, 81% within 1σ and 99% within 2σ (nominal 68% / 95%).

**Mechanism of the slow-corner steps** (E-dist, 6 laps):

| Driven-line offset | Slow-zone error | Model SD |
|---|---|---|
| 0 m | 9 ms | 12 ms |
| 1.5 m | 29 ms | 12 ms |
| 3 m | 58 ms | 12 ms |
| 3 m, E-time | 75 ms | – |

With the path term, the 3 m case drops to about 30 ms.

**Sampling gaps** (200 m section, both feeds out):

| Outage | Fast-section error | Slow-section error | Model SD |
|---|---|---|---|
| 1.0 s | 63 ms | 45 ms | ~13 ms |
| 2.0 s | 240 ms | 123 ms | ~13 ms |

At equal *distance* without samples, slow sections suffer more. Gap rules were therefore moved to **seconds**, with an empirical term of 0.05 s/s² × D².

**Lag misspecification** (true lag 0.09 s; E-path slow / fast RMS):

| Configured lag | Slow | Fast |
|---|---|---|
| 0 s | 24.8 ms | 11.0 ms |
| 0.09 s (true) | 11.7 ms | 6.6 ms |
| 0.18 s | 27.2 ms | 10.8 ms |

### What the synthetic study does *not* contain

The simulator assumes that official timing events are exact on the telemetry clock, and it has no slowly varying clock offsets. §6 shows that this omission matters.

## 6. Suzuka development results

These are internal development results. LOTO is **not** independent validation. Sources: [`results/suzuka_summary.txt`](results/suzuka_summary.txt) and the CSVs in [`results/`](results/).

### 6.1 Data

- **292 lap rows; 100 alignment-eligible.** Q1 52, Q2 28, Q3 20; lap times 86.983–129.492 s.
- **Exclusions** (reasons overlap): pit in/out 192, not IsAccurate 192, missing timing event 96, zero-filled samples in the lap 62, non-green 7.
- **The 10 LOTO references agree:** lengths 5,775.9–5,776.1 m. S1 and S2 stations vary by 0.22 m and 0.32 m.
- No fit failed, and no E-path fit was non-monotone.

### 6.2 Held-out timing lines

200 events, all methods on identical events, ms.

| Method | Mean | SD [95% driver-cluster CI] | S1 bias | S2 bias | p90 \|e\| | Max \|e\| |
|---|---|---|---|---|---|---|
| A | −17 | 95.4 [84.6, 106.6] | +54 | −88 | 161 | 316 |
| B | +7 | 71.6 [65.2, 78.5] | +70 | −55 | 93 | 302 |
| C | −21 | 42.8 [35.9, 49.8] | −19 | −22 | 75 | 176 |
| **D** | **−2** | **33.5 [28.6, 38.2]** | **−0.5** | **−3.4** | **57** | **107** |
| E-time | +47 | 42.9 [36.8, 47.8] | +68 | +27 | 102 | 187 |
| E-dist | −11 | 40.5 [33.8, 46.0] | +2 | −23 | 65 | 155 |
| E-path | −13 | 39.7 [32.9, 45.3] | −3 | −23 | 66 | 157 |

**Paired E-path − D, on the same 200 events, with a driver-cluster bootstrap (4,000 resamples):**

| Measure | Difference | 95% CI |
|---|---|---|
| SD | +6.1 ms | [+1.2, +10.1] |
| RMS | +8.0 ms | [+3.6, +12.2] |
| Mean \|e\| | +8.6 ms | [+3.9, +13.0] |

E-path is closer on 79 of 200 events.

**Error correlation between methods:** E-path vs C 0.90, E-path vs E-dist 1.00, D vs E-path 0.18, D vs C 0.39.

### 6.3 Uncertainty calibration

| Configuration | Within 1σ | Within 2σ |
|---|---|---|
| E-path, near-hard anchors, model SD only (median 9.4 ms; empirical SD 39.7 ms) | 14% | 30% |
| E-path with the gap term | 18% | 34% |

**Follow-up, with soft anchors and the same added term σ_ε in the predicted SD** (half the laps, n = 100):

| σ_ε | Error SD | Within 1σ | Within 2σ |
|---|---|---|---|
| 1 ms | 42.3 ms | 20% | 36% |
| 20 ms | 42.2 ms | 43% | 69% |
| 35 ms | 42.1 ms | 60% | 92% |
| 50 ms | 42.1 ms | 78% | 98% |

The errors are unchanged by anchor softness. Only the predicted SD changes.

### 6.4 Smoothing and sensitivity

Held-out RMS on half the laps.

**Grid:**
- λ_c = 10⁵ / 10⁶ / 10⁷ gives 46.7 / 44.7 / 43.5 ms.
- λ_n has no effect beyond 0.2 ms.
- **The optimum is at the grid edge.**

**One-at-a-time variants** (chosen = 43.5 ms):

| Variant | RMS (ms) |
|---|---|
| s_g 0.5 / 2 m | 43.6 / 43.2 |
| s_τ 20 / 50 ms | 44.3 / 42.9 |
| lag 0 / 0.05 / 0.13 / 0.18 s | 43.5 / 43.4 / 43.6 / 43.9 |
| window 60 / 150 m | 43.5 / 43.5 |
| u-grid 2.5 / 10 m | 43.5 / 43.5 |
| no path term | 45.4 |
| reference from all laps (leaky) | 43.4 |
| half the position samples | 43.2 |

### 6.5 Pairwise (descriptive)

E-path held-out split differences, SD [driver-cluster CI]:

| Pair type | SD [95% CI] |
|---|---|
| Cross-team | 53.8 [49.8, 57.3] |
| Teammate | 54.4 [43.0, 59.8] |
| Within-driver | 56.4 [47.0, 63.9] |

All three are close to √2 × 40 ms, as expected for independent laps.

### 6.6 Slow-corner investigation (VER lap 16 vs NOR lap 14; illustrative only)

The reference excludes both teams. The official cumulative splits are reproduced: about +0.03 s at S1, +0.085 s at S2 (official +0.083 s), −0.012 s at the finish.

| Method | Largest 60 m ΔT change | Location | Windows above 50 ms |
|---|---|---|---|
| E-time | 231 ms | 5,295–5,355 m (final chicane, ~91 km/h) | 50 |
| E-dist | 164 ms | 5,295–5,355 m | 43 |
| E-path | 159 ms | 5,285–5,345 m | 47 |

**Three slow-zone sections** (median speed < 150 km/h, ±150 m):
- Model-only σ is 15–37 ms, which would make all three "resolved".
- With the calibrated error level, the status is **indeterminate**.
- **No section difference is claimed.** Values are in `results/suzuka_ver_nor_slow_sections.csv` for diagnostics only.

## 7. Unexpected findings

1. **The synthetic ranking did not transfer.** E-path was best on synthetic truth, but **D is better at withheld timing lines on Suzuka** (paired SD difference +6.1 ms [+1.2, +10.1]).
2. **E-path has a −22.6 ms S2 bias** (driver-cluster CI [−30.1, −14.6]). It persists in Q1 (−17), Q2 (−31) and Q3 (−25), and appears in E-dist too. D shows −3 ms. S1 is unbiased (−3 ms).
3. **The uncertainty was under-stated about 4×** on real data, despite good synthetic calibration.
4. **Error structure:** E's held-out errors track projection-only C (r = 0.90) but are almost uncorrelated with D (r = 0.18). This contradicts the first explanation, noise in the official events themselves (a shared error would make D and E strongly correlated).
5. **The slow-corner steps persist** on real data (159 ms in E-path) even though the path term halves them on synthetic data.
6. **Sensitivity is flat** at the timing lines: every setting moves the result by about ±1 ms, including a leaky reference and half the position samples.

## 8. Closeout review: the fifteen questions

These answers come from the preserved artifacts, with lightweight re-analysis of the saved CSVs only. No expensive experiment was re-run.

1. **Experiments that completed.**
   - Synthetic study: completed, and re-run at closeout with a bit-identical summary.
   - Main Suzuka run: exit code 0, 2,847 s.
   - Anchor-noise follow-up: exit code 0.
   - Unit and integration tests: 77 passed.
2. **Results the artifacts support.** Every number in §§5–6 was recomputed from the saved CSVs or summaries. **Correction found at closeout:** "worst pair error 44 ms" is the *median over pairs* of each pair's worst error. The single worst is 117 ms.
3. **E-path on synthetic data.** Lowest per-lap and pairwise error, smallest step artefacts, calibrated uncertainty. **Conditional on the simulator's assumptions**, including exact official timing on the telemetry clock.
4. **E-path on Suzuka.** Held-out SD 39.7 ms, a −23 ms S2 bias, uncertainty under-stated about 4×, and slow-corner steps still present.
5. **Comparison with D.** D is better at withheld timing lines by a statistically resolved margin on this session.
6. **Does the 6.2 ms SD difference establish an advantage?**
   - **On this development session, yes:** the paired, driver-clustered difference is +6.1 ms [+1.2, +10.1], and the RMS difference is [+3.6, +12.2].
   - **But only for one metric:** prediction of official crossing times at two timing lines, on one session, with parameters selected on the same data.
   - **It does not establish D's superiority between timing lines or at corners,** where no real ground truth exists.
   - E's synthetic advantages (smooth deltas, fewer steps, an uncertainty model) are untested on real data.
   - **Neither "E failed" nor "E is superior" is supported.**
7. **What remains unexplained about the S2 bias.** Its cause. Candidates:
   - speed-scale or registration behaviour in the section before S2 that the stiff distance-domain correction cannot follow while C-like position information dominates;
   - an error in the S2 line-station estimate that affects E differently from D (D re-anchors its clock).

   Not diagnosed.
8. **Is the timing-noise explanation supported?**
   - **Only as an empirical calibration.** Adding σ_ε fixes coverage.
   - **As a physical explanation ("official events are noisy"), it is not supported.** The D–E correlation of 0.18 limits any shared target noise to about 15 ms.
   - **Leading hypothesis (untested):** a slowly varying telemetry-to-official clock offset, which D's piecewise clock correction partly absorbs.
9. **What the slow-corner artifacts imply.**
   - Corner-level time differences from any current method are **unresolved** at the 100–200 ms scale in slow zones.
   - Synthetically, the mechanism is path-length mismatch plus 1/v amplification, lag and gaps.
   - On real data the cause is **not separable** from genuine differences.
10. **Provisional parts of the uncertainty calibration:**
    - σ_ε (Suzuka-calibrated, unexplained);
    - the gap coefficient 0.05 s/s² (synthetic);
    - section-time SDs between timing lines (no real ground truth);
    - independence assumptions between laps.
11. **Missing samples and gaps.**
    - Zero-filled rows are removed. 62 laps had zero-fill inside the lap, but **all 62 were also pit in/out laps**, so zero-fill excluded no additional laps.
    - A session-wide 2.48 s outage affects all cars at once.
    - Synthetically, gaps of 1 s or more dominate local error.
    - At Suzuka timing lines, the 14 events with a gap over 0.6 s did not show larger errors (mean |e| 27 vs 34 ms, n = 14).
12. **What the sensitivity experiments establish.**
    - Timing-line accuracy is insensitive to every tuning choice tested.
    - The dominant error is **not** a tuning problem.
    - The λ_c optimum lies at the grid edge, but the gain over the grid is only 3 ms.
13. **What the computational cost reveals.**
    - Single fits on a synthetic lap: projection 0.08 s; E-dist 0.33 s (0.39 s with covariance); **E-path 0.75 s (1.75 s with covariance)**; E-time 0.71 s.
    - The main run (~4,000 fits plus 12 reference builds) took 47 min.
    - The cost is dense O(M³) linear algebra (M ≈ 1,250, doubled by the path term), with per-sample Python projection loops.
    - A banded or sparse formulation, with the path integral expressed as an augmented state to keep the system banded, would cut this by orders of magnitude.
14. **Findings that remain unvalidated.** All real-data findings, which are development-session and LOTO only. Every uncertainty band. Every corner-level ΔT. The path model's benefit on real data (45.4 → 43.5 ms RMS at timing lines only).
15. **Questions carried forward:** see §12.

## 9. Limitations

- **One session, one circuit, qualifying only.** Parameters were selected on the same data; LOTO is internal.
- **No real-data ground truth between timing lines.** Corner-scale accuracy rests on synthetic evidence only.
- **The simulator omits clock-offset and official-versus-telemetry effects,** which is why its calibration looked better than real data.
- **X/Y appear model-snapped,** so racing lines are not observable. n(u) is a nuisance term.
- **Brake is boolean; throttle is not torque.** Neither was used in M02b.
- **Baselines C and D were not tuned as thoroughly as E-path.** D's advantage is despite this.
- **Driver codes in figures identify laps only.** No performance interpretation is made.

## 10. Research status

| Category | Items |
|---|---|
| **Implemented algorithms** | Methods A, B, C, D, E-time, E-dist, E-path; session reference; quality system; synthetic generator |
| **Passed software tests** | 77/77 (`python -m pytest -q`); ruff clean |
| **Completed exploratory experiments** | Synthetic study; Suzuka LOTO study; anchor-noise follow-up |
| **Synthetic validation results** | E-path is most accurate on known-answer data, with calibrated uncertainty (conditional on simulator assumptions) |
| **Real-data development findings** | D better than E-path at withheld timing lines; E-path S2 bias; 4× under-stated uncertainty; persistent slow-corner steps |
| **Unvalidated numerical claims** | All real-data uncertainty bands; σ_ε ≈ 40 ms; gap coefficient; corner-level ΔT; path-term benefit |
| **Outstanding methodological questions** | See §12 |

**Validation gate** ([protocol §9](../../m02-validation-protocol.md)): **not met.** No validation session has been downloaded.

## 11. Reproducibility

**Requirements:**
- Python 3.13;
- `pip install -e ".[dev]"`, whose dependencies are declared in `pyproject.toml`; scipy arrives only through FastF1 and is not used in `src/`;
- the FastF1 3.9.2 cache for 2025 Japanese GP Q in `data/cache/`, fetched once with `scripts/inspect_session.py`. It is git-ignored.

**Commands** (repository root):

```bash
python -m pytest -q                          # 77 tests, ~1 min
python -m ruff check .
python scripts/m02b_synthetic_study.py       # ~3 min, no FastF1 data needed
python scripts/m02b_suzuka_development.py    # ~47 min (8-core laptop), writes suzuka_folds.pkl
python scripts/m02b_anchor_noise.py          # ~23 min incl. session load, reuses the fold cache
python scripts/m02b_figures.py               # figures from saved tables
```

**Outputs:** written to `outputs/generated/m02b/` (git-ignored). The reviewed copies are preserved in [`results/`](results/) and [`figures/`](figures/).

**Determinism:** the synthetic study uses fixed seeds and was reproduced bit-identically. Bootstrap CIs use fixed seeds, but their values depend on the number of resamples.

## 12. Open questions carried forward

1. **Source of the ~35–40 ms single-lap error at timing lines.** Test the clock-offset hypothesis by modelling a slowly varying telemetry-to-official time offset as a fourth component in E.
2. **Cause of the E-path S2 bias**, and why D does not show it.
3. **Hybrids:** can E's smooth distance-domain structure be combined with D's clock handling, so that its real-data timing-line accuracy at least matches D?
4. **Uncertainty model:** a physically justified replacement for the empirical σ_ε and gap terms, including how they apply to sections between lines.
5. **Slow-corner resolvability:** what minimum ΔT can be resolved in slow zones, and whether any real-data test can measure it.
6. **Computation:** banded or sparse formulation and vectorised projection, which are needed before large multi-session studies.
7. **Generalisation:** behaviour on other circuits and sessions (the protocol's validation and sealed-test sets) once the protocol is frozen.
