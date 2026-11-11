# M02b: Spatial and timing alignment, Method E prototype

**Status:** completed development milestone (November 2026). Development data: 2025 Japanese GP Qualifying, Suzuka.

**Not independently validated.** No performance conclusions are drawn.

**Read next:**
- [**Full research report**](report.md): mathematics, methods, results and the closeout review.
- [Validation protocol (draft, not frozen)](../../m02-validation-protocol.md)
- [Earlier M02 investigations (M02a, M02a.1, M02b.0)](../m02-history/README.md)
- [Engineering decision log](../../decision-log.md): where M02b sits in the project's history, and the subsequent D-009 focus on Decisive Qualifying Margins.
- Code: [`src/apex/alignment/`](../../../src/apex/alignment/)
- Tests: [`tests/alignment/`](../../../tests/alignment/)
- Scripts: [`scripts/m02b_*.py`](../../../scripts/)

## Why M02b exists

Comparing laps corner by corner requires knowing **when each lap passed the same physical point**. M02a showed that the obvious coordinates are not good enough:
- speed-integrated distance differs between cars by about 12 m per lap;
- FastF1 X/Y appears snapped to a common model path;
- telemetry timestamps jitter by tens of milliseconds against official timing.

M02b built **Method E**, which fuses three sources:
- speed-integrated progression;
- registration to a shared reference line;
- official sector timing as constraints.

It then tested E against six alternatives on synthetic known-answer data and on real Suzuka telemetry.

## Result in one paragraph

**On synthetic known-answer data, E-path is the most accurate method:**
- per-lap error about 8 ms;
- held-out timing lines about 8–9.5 ms;
- 98% of held-out errors within 2σ;
- it halves the slow-corner "step" artefacts.

**On Suzuka, the simpler Method D predicts withheld official timing lines better than E-path:**
- SD 33.5 ms against 39.7 ms;
- paired difference +6.1 ms, 95% CI [+1.2, +10.1].

**E-path also shows on real data:**
- an unexplained −23 ms S2 bias;
- uncertainty under-stated about 4× until an empirical ~40 ms term is added;
- 100–200 ms slow-corner steps that remain.

**What it means:** Method D has a measurable advantage at Suzuka's withheld timing lines, but that test cannot tell us which method is more accurate between the lines. Method E performed best in the synthetic study and still needs work on real telemetry. Corner-level time differences remain **unresolved**, and the validation gate is **not met**.

## How Method E works

```mermaid
flowchart LR
    S["Speed channel v(t)<br/>measured, ~4 Hz"] --> U["u(t) = ∫ v dt<br/>speed-integrated progression"]
    P["Position X/Y<br/>measured, ~4 Hz"] --> PR["Continuity-constrained<br/>projection onto reference"]
    R["Reference line r(σ)<br/>estimated, leave-one-team-out"] --> PR
    R --> K["Curvature κ(σ)"]
    T["Official S1/S2/finish times<br/>measured, calibration only"] --> F
    U --> F["Penalised least squares<br/>σ(t) = u + c(u) + ∫κ·n du"]
    PR --> F
    K --> F
    F --> O["Station history σ(t)<br/>+ posterior uncertainty"]
    O --> D["ΔT between laps<br/>+ section uncertainty"]
```

c(u) is a smooth correction in distance travelled. n(u) is a latent offset of the driven line, a nuisance term and **not a measured racing line**. The full derivation is in [report §2](report.md#2-mathematical-formulation).

## Gallery

### 1. Synthetic known-answer study

[![Synthetic study. Left: lap-pair delta error along a synthetic figure-eight lap for E-time, E-dist and E-path, with the speed profile shaded; errors spike at slow hairpins and E-path's spikes are smallest. Centre: box plots of the largest 60 m change in delta error for methods A to E-path, smallest for E-path. Right: section-time error against the longest sampling gap in seconds, rising steeply beyond 1 s while the fit's own SD stays flat.](figures/m02b_synthetic_study.png)](figures/m02b_synthetic_study.png)

**Synthetic data** (exact truth known): 5.5 km figure-eight, 24 laps and 12 independent pairs, with realistic sampling, jitter, quantisation, lag and driven-line offsets.
- **Left:** delta error in ms along one pair. The true delta has no steps, so every spike is an artefact.
- **Centre:** the largest 60 m change in delta error, which measures step artefacts. Medians: E-path 50 ms, E-dist 119 ms, E-time 133 ms.
- **Right:** error against the longest gap with no samples (s). The fit's own uncertainty ignores gaps, which motivated the gap term (black curve) and the seconds-based quality rules.
- Source: [`scripts/m02b_synthetic_study.py`](../../../scripts/m02b_synthetic_study.py) and [`results/synthetic_summary.txt`](results/synthetic_summary.txt).

### 2. Suzuka development diagnostics (real telemetry)

[![Suzuka development diagnostics. Top left: box plots of held-out timing-line error in ms for seven methods; D has the smallest spread (SD 34 ms) and E-path 40 ms. Top right: histogram of E-path z-scores, much wider than the standard normal curve, showing the uncertainty is under-stated. Bottom: cumulative delta-T between VER lap 16 and NOR lap 14 along the Suzuka reference for E-time, E-dist and E-path, with slow zones shaded; steps of 0.1 to 0.2 s appear in the slow zones.](figures/m02b_suzuka_development.png)](figures/m02b_suzuka_development.png)

**Real telemetry**, FastF1 3.9.2, 2025 Japanese GP Q; **internal development validation** (leave-one-team-out).
- **Top left:** errors predicting withheld S1/S2 official crossing times (ms), 100 laps and 200 events.
- **Top right:** E-path z-scores. Only 30% fall within ±2 against a nominal 95%, so the uncertainty is under-stated about 4×.
- **Bottom:** cumulative ΔT (s) for one illustrative lap pair. **This is a registration diagnostic, not a performance comparison.** The ±2σ band shown is the under-stated model band, labelled as such.

### 3. Suzuka evidence: comparison, calibration and sensitivity

[![Suzuka evidence panel. Held-out error SD with 95% driver-cluster intervals and S1/S2 bias for seven methods; paired bootstrap of E-path minus D SD centred at +6.1 ms with a 95% interval of +1.2 to +10.1 ms; correlation matrix of held-out errors showing E-path strongly correlated with C (0.90) but not with D (0.18); coverage rising toward nominal as an empirical noise term increases; sensitivity bars all within about 2 ms; smoothing-grid RMS falling to its minimum at the grid edge.](figures/m02b_suzuka_evidence.png)](figures/m02b_suzuka_evidence.png)

**Real telemetry, internal.** All panels are computed from the saved result tables.
- **Paired comparison:** D beats E-path by +6.1 ms SD [+1.2, +10.1] on identical events.
- **Correlation matrix:** the error is mostly method-specific. E tracks C (0.90), D does not (0.18), so the "official-event noise" explanation is not supported.
- **Coverage:** reaches nominal only with an empirical 35–50 ms term (**provisional**).
- **Sensitivity:** every tuning change moves the result by about ±2 ms.
- **Smoothing:** the optimum λ_c lies at the edge of the tested grid.
- Source: [`scripts/m02b_figures.py`](../../../scripts/m02b_figures.py) and [`results/`](results/).

## Preserved results

| File | Contents |
|---|---|
| [`results/synthetic_summary.txt`](results/synthetic_summary.txt) | All synthetic tables |
| [`results/synthetic_methods.csv`](results/synthetic_methods.csv), [`synthetic_pairs.csv`](results/synthetic_pairs.csv), [`synthetic_gaps.csv`](results/synthetic_gaps.csv) | Per-lap, per-pair and gap experiments |
| [`results/suzuka_summary.txt`](results/suzuka_summary.txt) | Main Suzuka run summary |
| [`results/suzuka_heldout_all_methods.csv`](results/suzuka_heldout_all_methods.csv) | 1,400 held-out predictions (7 methods × 200 events) |
| [`results/suzuka_lambda_grid.csv`](results/suzuka_lambda_grid.csv), [`suzuka_sensitivity.csv`](results/suzuka_sensitivity.csv) | Smoothing grid and sensitivity |
| [`results/suzuka_anchor_noise.csv`](results/suzuka_anchor_noise.csv), [`suzuka_anchor_noise.txt`](results/suzuka_anchor_noise.txt) | Uncertainty-calibration follow-up |
| [`results/suzuka_eligibility.csv`](results/suzuka_eligibility.csv) | Eligibility and exclusion reasons for all 292 laps |
| [`results/suzuka_ver_nor_slow_sections.csv`](results/suzuka_ver_nor_slow_sections.csv) | Slow-zone section diagnostics (**not** performance results) |

Not preserved:
- **Raw telemetry and the FastF1 cache:** third-party data, regenerable.
- **Fold caches (`.pkl`), curve arrays (`.npz`, `.npy`) and run logs:** regenerable intermediates.

## Reproduce

See [report §11](report.md#11-reproducibility). In short: `python -m pytest -q`, then the four `scripts/m02b_*.py` scripts in order. The synthetic study needs no data and reproduces bit-identically.
