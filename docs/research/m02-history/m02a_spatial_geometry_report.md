# APEX M02a: Telemetry and Spatial Geometry Investigation

> **Archived research record (preserved November 2026, M02b closeout).** This is the report as delivered for review, unedited apart from this note. Paths under `outputs/generated/` refer to the author's local, git-ignored workspace.
> - **Figure:** preserved at [`figures/m02a_alignment_diagnostics.png`](figures/m02a_alignment_diagnostics.png).
> - **Prototype scripts:** not preserved. They depended on local scratch paths, and the tested library `src/apex/alignment/` (M02b) supersedes them.
> - **Later evidence:**
>   - The "Method E" proposed here was implemented and tested in [M02b](../m02b/README.md). Its real-data held-out comparison did **not** reproduce the advantage over simpler methods suggested here.
>   - The statement "±48 ms (1σ)" is an internal, case-specific estimate, not a validated precision.

**Case:** 2025 Japanese GP Qualifying, Suzuka. VER lap 16 (1:26.983) vs NOR lap 14 (1:26.995), official gap NOR − VER = +0.012 s
**Data:** FastF1 3.9.2, local cache in offline mode. 94 green, accurate quick laps from 20 drivers are used as a reference population.
**Status:** Read-only diagnostics and throwaway prototypes. No project source code was changed. Nothing here is a performance finding about either driver.
**Reproduce:** `outputs/generated/m02a_diagnostics/*.py` (run in order inv1 → inv6, then fig). Figure: `outputs/generated/m02a_alignment_diagnostics.png`.

---

## 0. Summary for reviewers

1. **Racing lines are not visible in the X/Y data.** Every driver's fastest lap lies within a median of 0.07–0.09 m (p95 ≈ 0.6 m) of Verstappen's raw path, measured across all 20 drivers. A real track is 12–15 m wide, so the coordinates almost certainly come already constrained to a common track model. X/Y gives a reliable *position along the track* but no usable *lateral* information.
2. **Position timestamps are jittery.** Along-track scatter is about 2.3 m RMS, roughly 33 ms of timing. Differencing raw samples gives speeds of 40–656 km/h. Raw position samples must never be differentiated directly.
3. **Telemetry and official timing disagree by ±51 ms (SD) at each timing line.** The disagreement is mostly random from event to event, not a fixed per-car latency: the SD between drivers' mean offsets is 15 ms. On these two laps the disagreement at S1 alone is 137 ms between VER and NOR, more than ten times the lap gap.
4. **Speed-integrated distance (Method A) is unsuitable for cross-driver alignment.** VER integrates to 5,789.6 m and NOR to 5,777.2 m on paths that coincide to centimetres. That 12.5 m mismatch produces a +0.174 s end-of-lap error against the official +0.012 s, and a −179 ms bias in held-out S2 prediction.
5. **Recommendation:** a fused, anchored station estimate (Method E). Speed integration supplies the short-scale shape, projection onto a multi-driver reference line supplies the long-scale geometry, and the official S1/S2/finish timing events are hard constraints. In held-out tests E predicts withheld S2 timing with 34 ms SD per lap (C: 44 ms, A: 64 ms SD with a −179 ms bias).
6. **There is a hard resolution limit.** Between timing lines, a two-lap time delta carries about ±48 ms (1σ) of registration uncertainty, and the time error grows as 1/v at slow corners. With the public feed, corner-level deltas between laps separated by 12 ms **cannot be resolved**. Sector-level deltas are exact by construction. M02b has to report uncertainty bands, and the research question may need to be framed around distributions over many laps rather than single-lap pairs.

---

## 1. Diagnostic measurements

### 1.1 Lap boundaries (official timing)

| | VER lap 16 | NOR lap 14 |
|---|---|---|
| LapStartTime → Time (session) | 1:20:43.493 → 1:22:10.476 | 1:19:59.368 → 1:21:26.363 |
| Time − LapStartTime | 86.983 s (= LapTime) | 86.995 s (= LapTime) |
| S1 / S2 / S3 | 30.387 / 39.355 / 17.241 | 30.358 / 39.301 / 17.336 |
| Cumulative NOR − VER at S1 / S2 / finish | −0.029 / −0.083 / +0.012 s | |
| Compound / tyre life / track status | SOFT / 2 / green | SOFT / 2 / green |
| IsAccurate / Deleted / pit flags | True / False / none | True / False / none |

The boundaries agree exactly with LapTime and the sector sums.

### 1.2 Feed coverage against the lap boundaries (default slice, no padding)

| | VER car | VER pos | NOR car | NOR pos |
|---|---|---|---|---|
| Samples | 323 | 329 | 323 | 330 |
| First sample after lap start | +0.106 s | +0.102 s | **+0.430 s** | +0.048 s |
| Last sample before lap end | 0.157 s | 0.140 s | 0.004 s | 0.048 s |
| Δt min / median / p95 / max (s) | 0.159 / 0.240 / 0.401 / **1.040** | 0.060 / 0.260 / 0.421 / **1.001** | 0.160 / 0.240 / 0.400 / **1.040** | 0.020 / 0.259 / 0.421 / 0.820 |
| Gaps > 0.5 s | 6 | 4 | 4 | 3 |
| Duplicate / out-of-order / null | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Zero-filled rows | 0 | 0 | 0 | 0 |
| Status | n/a | all OnTrack | n/a | all OnTrack |

- **The largest gaps leave 45–75 m of track unsampled.** For example, the NOR car feed has a 1.04 s gap at 251 km/h, about 73 m. The gaps fall at different places on the two laps.
- **Session-wide there are 67,321 position rows with X=Y=Z=0.** These are FastF1's fill for missing data (`_api.position_data` pads incomplete drivers with zeros, and `car_data` does the same for Speed/RPM). None fall inside these two laps, but the pipeline must reject them explicitly.
- **Every session-wide position sample is OnTrack (387,360 rows).** The Status flag carries no information here.
- **Quantisation:** Speed is an integer in km/h (1 km/h steps). X/Y/Z are integers in 0.1 m steps.

### 1.3 Driven-distance estimates (metres)

| Estimate | VER | NOR |
|---|---|---|
| FastF1 `add_distance()` (rectangle rule, stops at the last sample) | 5,781.9 | 5,775.6 |
| Trapezoid over car samples only | 5,769.3 | 5,743.3 |
| Trapezoid extended to the exact lap boundaries | **5,789.6** | **5,777.2** |
| Position polyline, X/Y chord | 5,778.0 | 5,773.6 |
| Position polyline, X/Y/Z chord | 5,782.3 | 5,776.5 |
| Cubic spline in time through X/Y | 5,792.4 | 5,781.6 |
| Smoothed 20-driver reference line (position) | 5,769.4 (common) | |
| Published circuit length (external, to be cited) | 5,807 | |

### 1.4 Telemetry against official timing (94 laps, 376 timing events)

Each lap's stations along the reference are evaluated at the official LapStart, S1, S2 and finish times. They are then compared with the session-median station of that timing line.

- **Spread:** the telemetry position of a timing line scatters with median 2.4–3.0 m and p90 6.6–7.3 m.
- **As time:** the offset has SD 53 ms over all events, within-driver SD 51 ms, and SD 15 ms between driver means. The within-lap SD across the four events is 44 ms.
- **These two laps:**
  - VER offsets at Start/S1/S2/Finish are −141 / −13 / −71 / −67 ms.
  - NOR offsets are −76 / +124 / +76 / −22 ms.

### 1.5 Feed synchronisation and scale

- Fitting the speed-integrated distance to the position-derived distance gives a lag of **+0.085 s (VER) and +0.100 s (NOR)**, with position time ≈ car time + lag. The scale factor (position/car) is 0.9952 and 0.9978, and the residual RMS is about 3.2 m.
- **Sensitivity:** method E is insensitive to this lag. Changing it from 0.09 s to 0 or 0.18 s moves the delta curve by 2.3 ms RMS (19 ms max).

---

## 2. Confirmed findings and unresolved questions

### Confirmed (from code or direct measurement)

| # | Finding | Evidence |
|---|---|---|
| C1 | X/Y/Z are documented as **1/10 m** (2020 onward). | `fastf1/_api.py:1134`, `core.py:88-90` |
| C2 | All laps share one coordinate frame and one path to within centimetres. | Lateral offset to the reference: median 0.07–0.09 m and p95 0.54–0.76 m for all 20 drivers. The max of about 4–8 m occurs only where raw chords cut tight corners. |
| C3 | Raw position samples have along-track timing jitter of about 33 ms RMS (2.3 m). | Residual of station against a smoothing spline. Raw-difference speeds span 40–656 km/h. |
| C4 | `SessionTime` for telemetry is derived as `Date − t0_date`. `t0_date` is a heuristic: the maximum of `Date − Time` over all data, rounded to ms. | `core.py:2760-2763, 2814-2847` |
| C5 | `add_distance()` uses a backward rectangle rule `v_i·Δt_i`. The first increment covers lap start → first sample, and nothing extends to the lap end. | `core.py:942-970` |
| C6 | `get_telemetry()` merges and interpolates the feeds, with quadratic interpolation for X/Y/Z. The result is mostly interpolated values. | `core.py:154-157, 392-570, 3014-3027` |
| C7 | Missing samples are zero-filled, not NaN, by the API parser. | `_api.py:1093-1111, 1260-1268`. 67,321 such rows in this session. |
| C8 | The car and position feeds are asynchronous (~0.24 s and ~0.26 s median spacing) with gaps of up to 1.04 s. | §1.2 |
| C9 | Speed-integrated lap length differs by 12.5 m between two cars on coincident paths. | §1.3 |
| C10 | Telemetry vs timing-line offsets are ±51 ms within a driver, with little per-driver bias. | §1.4 |
| C11 | At the Suzuka crossover, Z does **not** separate the two levels. | Both passes read Z ≈ 80.1 m at the closest samples (the upper pass's neighbouring samples read 84–86 m). The XY crossing angle is about 121°. |
| C12 | With a continuity constraint, projection never picked the wrong branch, even with 10 m of injected noise. Global nearest-point projection picked it for 3–4 of about 330 samples at 10 m noise. | inv3 |

### Hypotheses (not confirmed)

- **H1 (map-matching):** the F1 live-timing positions are produced by a tracking system that snaps or filters cars onto a track model. This is consistent with C2, but the method isn't documented in FastF1 and would need an external source.
- **H2 (why the lap is about 38 m shorter than published):** the reference line is a racing-type line, shorter than the centreline used for the published figure. A small coordinate-scale error and chord shortening are also possible. Chord effects are bounded at a few metres by the spline comparisons. **Unresolved.**
- **H3 (speed-integral differences between cars):** wheel-speed calibration differs by car (effective tyre radius, slip). It could also reflect genuinely different path lengths that H1 hides. **Can't be separated with this data.**
- **H4 (sources of the timing offset):** loop-detection latency, position-feed latency and the `t0_date` heuristic. The session-wide mean offset of about −28 ms is consistent with a small global offset from `t0_date`.
- **H5 (Z at the crossover):** Z appears smoothed or interpolated near the bridge. Absolute Z datum unknown.

### Open questions for the reviewers

1. Does H1 hold at other circuits and in other seasons? It decides whether "different racing lines" can ever be studied with this feed.
2. Can the published circuit length or the official timing-line positions be obtained from an attributable source, so stations can be tied to physical metres?
3. FastF1's `CircuitInfo` (corner positions) was not in the offline cache. Fetching it needs network access and your approval.

---

## 3. Method comparison (measured on the VER/NOR pair)

All five methods give a cumulative time delta ΔT(s) = t_NOR(s) − t_VER(s). They differ in how they define "the same place" s.

| Method | End value (official +0.012) | Δ at S1 / S2 (official −0.029 / −0.083) | Held-out S2 error, 94 laps (mean ± SD) | Curve roughness, s/km | Station misregistration |
|---|---|---|---|---|---|
| **A** Speed-integrated distance, common metre grid | +0.174 s | not on a common axis | −179 ± 64 ms | 0.53 | RMS 6–12 m, up to 26 m |
| **B** Normalised lap progress (each lap's distance / own length) | +0.012 (forced) | n/a | n/a | 0.33 | RMS 4.5 m, up to 17 m |
| **C** Projection onto a shared reference, telemetry clock | −0.025 s | −0.164 / −0.232 | 0 ± 44 ms* | 1.23 | defines truth geometrically, noisy in time |
| **D** C + piecewise clock correction at timing lines | +0.015 s | −0.030 / −0.084 | n/a | 1.30 | as C |
| **E** Fused: speed shape + position correction + timing anchors | **+0.012 s** | **−0.029 / −0.083** | **−1.5 ± 34 ms** | **0.28** | position residual RMS 3.9 m |

\*C's mean is zero partly by construction, because the timing-line stations were estimated as medians of C stations (see the limitations in §5).

**Assessment by criterion**

| Criterion | A | B | C | D | E |
|---|---|---|---|---|---|
| Physical validity | Low: per-car speed scale | Low: assumes uniform stretch | High geometrically, poor in time | High | **High** |
| Numerical stability | Smooth but drifts | Smooth | Noisy (jitter / 1/v) | Noisy | **Smooth, anchored** |
| Generalisability | Any circuit | Any circuit | Needs a reference and a crossover-safe projection | + timing lines | **+ both; all are standard in FastF1** |
| Handles feed gaps | Interpolates speed | Same | Interpolates station | Same | Speed and position cover each other's gaps |
| Complexity | Trivial | Trivial | Moderate | Moderate | Moderate (one weighted spline fit per lap) |

The figure shows the key point. A, B and C/D disagree by up to about 0.6 s in the middle of the lap and spike at the hairpin (~2.9 km) and the chicane (~5.4 km). A cumulative delta can't jump 0.3 s and return within 100 m, so those spikes are registration artefacts amplified by low speed.

---

## 4. Recommended algorithm (Method E: anchored fused station estimation)

**Definitions**
- Reference line R: a smooth closed curve r(σ), σ ∈ [0, L_R), in metres, with arc length σ. **Station 0** is the finish-line timing location.
- For each lap there are car samples (t_j, v_j) and position samples (t_i, x_i, y_i).
- Official events: (t_0, 0), (t_S1, σ_S1), (t_S2, σ_S2), (t_F, L_R).

**Steps**

1. **Clean the inputs.** Reject zero-filled rows, flag gaps longer than 0.5 s and record the coverage at each lap edge. Pad the slice by 3 or more samples so the lap boundaries are bracketed.
2. **Build the reference.** Pool position samples from many laps and drivers. Iterate:
   - assign stations by projection onto the current line;
   - fit smoothing splines x(σ), y(σ) to the pooled data;
   - resample every 2 m.

   Store the length, a provenance hash and the stations of the timing lines. The timing-line station is the median telemetry station at the official event times over all clean laps.
3. **Project each lap's samples** to get the station σ_i and lateral offset n_i. Use a **continuity-constrained search**, limited to a window around the previous station and handling wrap-around, so that the crossover cannot be mis-assigned. Flag samples where |n_i| exceeds a threshold.
4. **Integrate speed.** Compute D(t) = ∫ v(t−τ) dt with the trapezoid rule on a fine time grid, where v is in m/s and τ ≈ 0.09 s is the feed lag. The result is insensitive to τ.
5. **Fit a smooth correction.** Fit a slowly varying correction c(t) by weighted penalised least squares:

   minimise  Σ_i (σ_i − D(t_i) − c(t_i))² + W Σ_k (σ_k − D(t_k) − c(t_k))² + λ ∫ c''(t)² dt

   - W = 10⁴: the official timing events act as near-hard constraints.
   - λ = 30 s³·m⁰ in the prototype; the scale is to be documented.

   The station track is s(t) = D(t) + c(t), forced to be monotone. In plain terms: speed gives the shape within a second or two, and position plus timing fix where that shape sits on the track.
6. **Invert and difference.** t_lap(σ) = s⁻¹(σ) − t_0, then ΔT(σ) = t_B(σ) − t_A(σ). By construction ΔT equals the official cumulative splits at S1, S2 and the finish.
7. **Propagate uncertainty:**
   - pointwise σ_T(σ) ≈ σ_s(σ) / v(σ), with σ_s estimated from the held-out-anchor residuals;
   - a sensitivity envelope over λ ∈ [10, 100] and over reference choice.

**Why it's defensible**
- Every component is measured, and the only "truth" anchors are the official timing loops.
- The method doesn't assume equal path lengths (unlike B) or equal speed calibration (unlike A).
- Pinning the long-wavelength registration to geometry and timing removes the per-car scale error of A. The speed integral suppresses the timestamp jitter that dominates C/D.

**Known prototype weaknesses**
- **Sensitivity to the correction stiffness:** λ from 10 to 100 changes ΔT by about 10 ms RMS and up to 43 ms max. λ from 3 to 300 changes it by up to 83 ms max.
- **Abrupt steps at slow corners:** E still shows 0.1–0.2 s steps near the 2.4 km, 2.9 km and 5.35 km low-speed points. They are inside the 1/v uncertainty envelope and must not be interpreted until validation is done.

---

## 5. Expected failure modes

| Failure | Mechanism | Mitigation |
|---|---|---|
| Wrong branch at the crossover / near-parallel sections | Global nearest-point projection | Continuity window; monotone station; flag jumps above 50 m |
| Low-speed time spikes | σ_T = σ_s / v | Report 1/v-scaled uncertainty bands; never read single-corner spikes as findings |
| Large feed gaps (≤ 1.04 s seen, 45–75 m) | Interpolation through unsampled track | Flag gap intervals on the curve; the speed integral bridges position gaps and vice versa |
| Missing data at lap edges (NOR car: first 0.43 s missing) | Slicing without padding | Pad by 3 or more samples; interpolate to the exact boundary; record coverage |
| Zero-filled rows | API fill | Hard rejection plus a test |
| Reference bias | One lap's chords cut corners | Fused multi-lap reference: lap-specific references change ΔT by about 4 ms RMS and 25–29 ms max (measured with Method C) |
| Timing-line station error | The anchor station is itself estimated (scatter median about 3 m) | Session-level estimate from many laps; carry its uncertainty |
| Pit laps, yellow flags, off-track, deleted laps | Non-representative or discontinuous paths | Lap-eligibility filter from lap flags and track status |
| Other circuits | No crossover, pit-lane branches, different timing-line layout | Generic window projection; test on at least 3 circuits before claiming generality |
| Different seasons | Units (pre-2020), channel availability (DRS absent from 2026) | Version or season guards; unit check against the lap length |
| Over-interpretation | A 12 ms lap gap vs ±48 ms registration noise | Mandatory uncertainty display; claims language per `docs/limitations.md` |

---

## 6. Proposed validation tests

### Synthetic (exact ground truth; pytest, deterministic seeds)

1. **Analytic oval and figure-eight with grade separation.** A known speed profile v(σ) gives exact t(σ). Check that ΔT is recovered with zero noise to < 1 ms.
2. **Different racing lines.** Give driver B a lateral offset n(σ) of up to ±5 m, with a different path length. Check that the mapping to the reference station is correct and that method A fails visibly. This guards against the effect H1 currently hides.
3. **Positional noise:** σ of 0.5, 2, 5 and 10 m. Report station RMSE and wrong-branch count, which must be 0 with the continuity window.
4. **Timestamp jitter:** 30–50 ms, matching the measured 33 ms. Check the ΔT error against the theoretical σ_s / v.
5. **Irregular sampling:** draw Δt from the measured distribution (0.02–1.04 s), including 1 s dropouts placed at slow and fast corners.
6. **Incomplete coverage:** first or last 0.5 s missing; one feed missing for 2 s mid-lap.
7. **Clock offsets:** ±150 ms per event with timing anchors. Check that anchoring recovers the official splits.
8. **Speed calibration error:** ±0.5% on one car. Check that E is unaffected and A is not.
9. **Quantisation:** 1 km/h and 0.1 m rounding.
10. **Reference sensitivity:** references built from 1, 5 and 20 laps, and with resampling steps of 1, 2 and 5 m. Report the maximum ΔT change.
11. **Invariants:** monotone station; ΔT(L) equals the official gap; antisymmetry ΔT_AB = −ΔT_BA; identity ΔT_AA ≡ 0.

### Real data

12. **Leave-one-anchor-out on every clean lap:** predict the withheld S1 or S2 crossing time. Current baseline is E 34 ms SD and C 44 ms. To avoid leakage, estimate the timing-line stations with the tested lap excluded.
13. **Self-consistency:** the same driver on consecutive quick laps (e.g. VER laps 13 and 16). Deltas should be smooth and their uncertainty consistent with test 12.
14. **Population check:** distribution of anchor residuals per driver, team and circuit section.
15. **Cross-circuit:** repeat 12–14 on two or more other 2025 qualifying sessions, including at least one street circuit.
16. **Comparison against FastF1's `add_distance()`,** documenting the differences.

**Acceptance (proposed):**
- synthetic tests pass within the stated tolerances;
- real held-out anchor error SD is stated with a confidence interval;
- every published ΔT curve carries its uncertainty band.

---

## 7. Suggested implementation architecture (for M02b; not started)

```
src/apex/alignment/
    __init__.py
    reference.py      # ReferenceLine dataclass: xy, sigma, length, tangent, timing-line
                      #   stations, provenance; build_reference(pooled samples) (pure numpy/scipy)
    projection.py     # project_sequence(xy, ref, window) -> station, lateral, flags
                      #   (continuity-constrained, wrap-aware)
    registration.py   # fuse_station_track(car_t, speed, pos_t, station, anchors, lam, lag)
                      #   -> StationTrack(s(t), inverse t(sigma), residuals, uncertainty)
    delta.py          # time_delta_on_reference(track_a, track_b, grid) -> DeltaCurve with
                      #   uncertainty; cross-check against apex.time_delta.cumulative_time_delta
    qc.py             # gap/zero-fill/coverage checks (extends apex.data_quality)
    fastf1_adapter.py # the ONLY module importing fastf1: lap -> plain arrays + anchors
tests/
    test_alignment_synthetic.py   # tests 1-11 (fast, no network, no cache)
    test_alignment_invariants.py
    synthetic_tracks.py           # oval, figure-eight with grade separation, noise generators
notebooks/04_alignment_validation.py   # real-data tests 12-16 + publication figure
```

**Design principles:**
- Keep FastF1 isolated behind an adapter so the core works on any circuit or source.
- Use plain arrays and frozen dataclasses.
- Every output carries provenance: FastF1 version, lap ids, reference hash, λ, τ.
- Reuse `apex.data_quality` and `apex.time_delta` instead of duplicating them.

---

## 8. Limitations of this investigation

- **One session, one circuit.** Prototype code isn't reviewed or tested.
- **Leakage in the held-out test.** The anchor stations and the held-out test use the same laps.
- **Untuned parameters.** λ and the smoothing parameters were chosen by eye.
- **External figures not yet cited.** The 5,807 m published length is quoted from general knowledge and needs a citation.
- **Hypotheses H1–H5** need external documentation or multi-circuit evidence before they are stated as fact.
