# M06 report: cross-circuit registration accuracy and resolving power

**Status:** completed as a **development-only milestone on 12 circuits**. **Not independently validated.** Validation (Stage 5) is **BLOCKED**: the leakage question R0 was reviewed by Codex and is **not resolved** (§8.8). No reserved or sealed session was downloaded, opened or inspected. Published to the feature branch for owner review; not merged.

**Execution history:**
- **26 Nov 2026**, "M06 Full Autonomous Research Execution": Stages 0–2, two circuits.
- **27 Nov 2026**, "M06 Recovery and Continuation":
  - gate 0b resolved;
  - anchor-offset (P2) and interior-message (P3) tests;
  - Stage 1 and Stage 2 acquisition;
  - G2 on 12 circuits;
  - F2 frozen.
- **27 Nov 2026**, "M06 Final Completion and GitHub Publication":
  - the label-counterfactual test (LC);
  - one owner-authorised Codex review of R0 (verdict: not resolved);
  - a fold-seed defect fixed (no result changed);
  - the figure gallery (M06-09 to M06-19) and publication.

**Reader's guide.** For an illustrated, plain-language tour, start with the [M06 README and gallery](README.md). This report is the complete technical record.

**Sources:**
- Design: [`proposal.md`](proposal.md) (D1–D12 approved; F0 hash unchanged).
- Record: [`progress.md`](progress.md).
- Datasets: [`dataset-ledger.md`](dataset-ledger.md).
- Validation plan: [`F2-validation-amendment.md`](F2-validation-amendment.md) (frozen; release not granted).

## Contents

1. Motivation and final protocol
2. Dataset ledger and selection
3. Development/validation separation
4. Hypotheses and falsification results
5. Implementations
6. Reproducible commands
7. Results by circuit
8. Uncertainty and sensitivity
9. Figures
10. Negative results and open questions
11. Independent Codex review
12. Reconciliation of findings and conclusions
13. Tests and lint
14. Provenance
15. Stage verdicts and validation
16. Supported and unsupported claims
17. Research limitations and lessons learned
18. Recommendation

---

## 1. Motivation and final protocol

Corner claims in Project APEX rest on **elapsed time between two points of one lap**. M06 scores that quantity directly.
- **Target:** the **official S1→S2 sector duration**.
- **Fit:** uses **only the lap start and finish**. All interior timing fields are masked before telemetry slicing.
- **Comparison:** paired against **frozen Method D**, the published configuration.
- **Aggregation:** sessions are averaged within circuit, then circuits are weighted equally (proposal §6.1, F0).

**Stage mapping (assignment → proposal):**
- 0 → 0a–0c, 0e and the closure check.
- 1 → 0d (E1), diagnostics, F1.
- 2 → G1, candidates, F2.
- 3 → Stages 1/2 and G2.
- 4 → K4, R2, sensitivity, B50.
- 5 → protected validation.
- 6 → this package.

The sealed test is outside M06, so **no method can be adopted in M06** (proposal §4.4).

**Candidates** (proposal §5). m_k = σ_k − s_C(t_k) at the retained anchors; q_k is the C station rate.

| ID | Definition | Role |
|---|---|---|
| K0 | Method C unchanged; uses no target-lap anchor except to seed the projection | Control and candidate |
| K1a | C translated in time by −τ̂ | Mechanism only (ties K0 on durations) |
| K1b | C shifted by b̂ metres | Candidate |
| K1c | K1a, then D's linear-in-time correction | Candidate |
| D (frozen) | C + linear-in-time interpolation of anchor mismatches; `registration.DEFAULT_CONFIG` | Baseline |
| E-path, E-dist | Method E with/without path term, λ_c = 10⁷, anchors 1 ms | Comparators |

**Gate sequence:** 0b (R-repro, R-canary, R-perturb) → G1 (R-adopt per development session; R-mech) → Stage 1 → G2 (≥ 6 circuits) → Stage 2 additions → G2 again → F2 freeze → validation once (R-V) → sealed test (outside M06).

## 2. Dataset ledger and selection

Full ledger: [`dataset-ledger.md`](dataset-ledger.md). **Selection (F1, frozen 26 Nov 2026 before any download or result):** greedy k-centre on public descriptors, starting from Suzuka and Baku, with reserved circuits excluded in every season (D1). The season is the most recent Q in the listed configuration; wet sessions or quality-gate failures are replaced by the previous season.

| # | Session | Tier / stage | Cohort | Quality gates |
|---|---|---|---|---|
| E1 | Suzuka 2025 Q | Development (existing) | 100 laps, 10 teams | Pass |
| E2 | Baku 2026 Q | Development (existing) | 169, 11 | Pass |
| A1 | Marina Bay 2026 Q | Stage 1 (F1 #1) | 127, 11 | Pass |
| A2 | Sakhir Outer 2020 Q | Stage 1 (#2) | 145, 10 | Pass |
| A3 | Jeddah 2025 Q | Stage 1 (#3) | 86, 10 | Pass |
| A4 | Montréal 2026 Q | Stage 1 (#4) | 263, 11 | Pass |
| B1 | Sochi 2021 Q | Stage 2 (#5) | — | **Wet (92 %): excluded by rule** |
| B1r | Sochi 2020 Q | Replacement for B1 | 80, 10 | Pass |
| B2 | Paul Ricard 2022 Q | Stage 2 (#6) | 84, 10 | Pass |
| B3 | Mexico City 2026 Q | Stage 2 (#7) | 134, 11 | Pass |
| B4 | Las Vegas 2026 Q | Stage 2 (#8) | 215, 11 | Pass |
| B5 | Portimão 2021 Q | Stage 2 (#9) | 180, 10 | Pass |
| B6 | Albert Park 2026 Q | Stage 2 (#10) | 163, 11 | Pass |

- **Acquisition history.** The first Stage 1 attempt (26 Nov) obtained nothing (HTTP 401), and it was premature because gate 0b had failed. The 27 Nov acquisitions followed the gate re-evaluation (§15) and the owner's renewal of FastF1 authentication. Authentication status was checked with `python -m fastf1 auth f1tv --status`, which prints status fields only; no credential was displayed or handled.
- **Ledger discipline.** Every row was written before its download, including the wet replacement.
- **Size.** Total cache 0.72 GB (including the FastF1 HTTP cache), git-ignored.
- **Session format.** Each circuit has one Q session.

## 3. Development/validation separation

- **Guard.** `apex.validation.catalogue.assert_access` runs on event metadata before every session request. It refuses development access to Monza, Hungaroring, Spa, Monaco or Interlagos in every season, and refuses sealed sessions unconditionally. Validation access needs a release record whose SHA-256 matches the frozen F2 file. No release record exists.
- **No reserved session was downloaded, opened or inspected.** The cache holds only the 13 development sessions listed in §2 (including the excluded wet Sochi 2021).
- **Within development:** LOTO references and line stations; circuit-grouped aggregation; nested leave-one-circuit-out (LOCO) candidate choice in G2.
- **Masking.**
  - The predictive branch is built from a laps table whose five interior fields are replaced before slicing.
  - The perturbation test (R-perturb: cohort, raw inputs, trajectories and scores bit-identical with random interior fields) **passes on all 12 sessions**.
  - FastF1 derives `LapStartTime`/`Time` from interior messages **before** M06 masking; this is tested in §8.3 (P3).

## 4. Hypotheses and falsification results

Expected observation, actual observation, and whether it discriminates. All evidence here is development evidence.

| ID | Expected if true | Observed | Verdict |
|---|---|---|---|
| H0 (B50 not reached) | Duration RMS > 17.68 ms on a primary validation circuit | Validation not run. Development K0 RMS 34.9–85.8 ms per circuit (1.97–4.85 × 17.68) | **Not evaluable** (B50 is defined on the validation panel) |
| H1 per-lap time shift | M1 ≥ 0.25 and M2 slope CI ⊂ [0.5, 1.5] on both development sessions | Suzuka/Baku slopes 0.57 / 0.61 | **Not supported; non-diagnostic** (R-E2 failed, §8.6). Mechanism not identified |
| H2 drift | Errors trend with sector duration | Not run | **Not testable**; deferred (H1 not established) |
| H3 constant metre offset | K1b ≥ K0 on durations; clustering in metres | K1b worse than K0 on 9 of 12 circuits; circuit-weighted 86.4 vs 61.5 ms | **Not supported as a correction** |
| H4 line-station error | Cross-fitted line means predict errors | Skill 0.15/0.22 (Suzuka), ≤ 0.03 (Baku) | Weak; two-circuit evidence only |
| H5 path/speed scale | Error grows with sector length/curvature | Not modelled across 12 circuits | Open |
| H6 gaps/frozen frames | Error grows with gaps | Forced 2 s gaps double the error (Suzuka, Baku). Heavy frozen-frame removal coincides with D failures (Las Vegas: 5,476 samples removed, 26 D failures) | Gaps and removal matter. The natural association is weak |
| H7 simple is enough | The best simple model is within 3 ms of richer ones | Circuit-weighted: E-path 60.1, K0 61.5, E-dist 62.4, K1b 86.4, D 91.1, K1c 92.8 ms | No richer model beats K0 by ≥ 5 ms (descriptive; the frozen nested H7 test was not run separately). E-path is 1.4 ms lower, but worse than K0 at 4 circuits |
| H8 ranking depends on circuit | Paired differences change sign | K0 − D < 0 on 10 of 12 (+0.2 Sakhir, +4.8 Marina Bay). E-path ranges from best (Jeddah, Montréal, Mexico City) to second-worst (Portimão) | **Supported** for the candidate set and E; K0 vs D is mostly consistent |
| H9 predictable uncertainty | Speed-only band beats constant | G2 (iv): circuit-weighted coverage 0.948 (speed-only) vs 0.950; interval score 356 vs 402 | **Supported on average.** Per circuit, the speed-only coverage lies outside [0.90, 0.98] on 6 of 12 |
| H10 car/position lag | Anchor-free lag predicts error | −0.06 to −0.16 s (two circuits), opposite in sign to the configured +0.09 s | Unresolved |
| H11 crossing definition | Line-level metre offsets | Not separable from H4 | Not testable |
| H12 timestamp processing | Errors concentrate at reconstructed times | FastF1 sets each lap's boundaries from the minimum-latency message of the linked lap chain (§8.3). Line-only anchors change D by up to +95 ms | Anchor derivation materially affects anchor-using methods; **no sign of label leakage** |

**Identifiability.** The start/finish design is poorly conditioned: the median scaled condition number is 85 / 81 (Suzuka / Baku). K1a and K1b are largely two parametrisations of one lap-level mismatch.

## 5. Implementations

| Module | Purpose |
|---|---|
| [`apex/validation/catalogue.py`](../../../src/apex/validation/catalogue.py) | Session roles; reserved-session guard; release verification |
| [`apex/validation/fastf1_adapter.py`](../../../src/apex/validation/fastf1_adapter.py) | Only FastF1 import: guarded load, label/predictive/calibration branches, padding cap. **New:** `strip_interior_sector_messages` and `line_only_lap_boundaries` (FastF1's own parser on a stream without S1/S2 messages) |
| [`apex/validation/heldout.py`](../../../src/apex/validation/heldout.py) | R-cross; K0–K1c, D, E, A/B |
| [`apex/validation/harness.py`](../../../src/apex/validation/harness.py) | Cleaning, eligibility, cohort, LOTO folds, `score_lap`. **New:** each method's own crossing rates (R-G2 (iv)); **fold seed rule and `FoldError`** (verified defect, §10) |
| [`apex/validation/stats.py`](../../../src/apex/validation/stats.py) | R-fail, weighting, R-boot, R-adopt, R-mech |
| [`apex/validation/semisynthetic.py`](../../../src/apex/validation/semisynthetic.py) | E2 generators |
| [`apex/alignment/banded.py`](../../../src/apex/alignment/banded.py) | Numpy pentadiagonal solver (no scipy) |
| `scripts/m06_followup.py`, `m06_followup_analyse.py` | P1 canary dose-response; P2 offset grid; P3 line-only anchors |
| `scripts/m06_analyse.py` (g2) | R-G2 with the (iv) rules fixed before any G2 run (own rates; failed laps in coverage; circuit-weighted ML; per-session → circuit → equal weights) |

## 6. Reproducible commands

From the repository root, with the Python 3.13 `.venv`. Development sessions need FastF1 authentication only for the first download.

```
# Stage 0 (two circuits; 26 Nov)
python scripts/m06_stage0_repro.py suzuka|baku
python scripts/m06_session.py 2025 "Japanese Grand Prix" Q --cross --perturb --check-banded 10 --offset-test --boundary-test
python scripts/m06_e2.py 2025 "Japanese Grand Prix" Q            # and Baku
python scripts/m06_analyse.py primary|e2 2025_Japanese_Grand_Prix_Q 2026_Azerbaijan_Grand_Prix_Q
# Continuation (27 Nov): P1-P3 and the 12-circuit pool
python scripts/m06_followup.py canary|offsets|lineonly <year> "<event>" Q   # M06_SESS selects the session tree
python scripts/m06_session.py <year> "<event>" Q --cross --perturb --check-banded 10 --out-root outputs/generated/m06/sessions_v2
M06_SESS=outputs/generated/m06/sessions_v2 M06_OUT=outputs/generated/m06/analysis_v2 python scripts/m06_analyse.py primary|g2 <12 tags>
M06_SESS=... M06_OUT=... python scripts/m06_followup_analyse.py offsets|lineonly <12 tags>
M06_OUT=outputs/generated/m06/analysis_v2 python scripts/m06_figures.py v2
# Final completion (27 Nov): R0 evidence and the gallery
python scripts/m06_lc.py <year> "<event>" Q                  # LC per development session
python scripts/m06_figure_data.py                            # derived figure data (4 circuits)
python scripts/m06_gallery.py                                # M06-09 ... M06-19
python scripts/m06_validation_analyse.py --dry-run <tags>    # F2 analysis, development data only
python scripts/m06_validate.py ...                           # refuses: no granted release record
bash scripts/m06_publish_results.sh
```

The batch runners used are `outputs/generated/m06/followup/run_v2.sh` and `run_v3.sh` (three lanes, 2 BLAS threads each).

**Runtimes:**
- session scoring: 9–22 min;
- offset grid: 15–45 min;
- line-only test: 5–10 min;
- P1 canary: 8–12 min.

Each session manifest records the commit, branch, versions, config hash, seeds, fold-cache hash and checks. The rescored Suzuka and Baku scores are **bit-identical** to the published ones (2,500 and 4,225 rows).

## 7. Results by circuit

### 7.1 Twelve-circuit primary result

Figures: [M06-08](figures/m06_08_cross_circuit.png) (K0 vs D per circuit), [M06-12](figures/m06_12_method_ranking.png) (all methods, ranks), [M06-13](figures/m06_13_error_distributions.png) (per-lap distributions on common-success laps), [M06-09](figures/m06_09_circuit_atlas.png) (where the lines sit).

Start/finish-only fits, withheld S1→S2 duration error, RMS in ms. R-fail is applied; failed laps are scored at 2 × D's largest error. Source: [`results/cross_circuit/`](results/cross_circuit/).

| Session | Cohort | Median line speed S1 / S2 (km/h) | D | K0 | K1b | K1c | E-path | E-dist | D fails | K0 − D |
|---|---|---|---|---|---|---|---|---|---|---|
| Suzuka 2025 | 100 | 290 / 299 | 42.8 | 34.9 | 33.4 | 49.0 | 32.7 | 45.8 | 0 | −7.9 |
| Sochi 2020 | 80 | 247 / 317 | 48.7 | 45.3 | 46.4 | 46.8 | 38.3 | 39.5 | 0 | −3.4 |
| Sakhir 2020 | 145 | 292 / 275 | 44.8 | 45.0 | 40.8 | 49.8 | 41.0 | 44.7 | 0 | +0.2 |
| Jeddah 2025 | 86 | 294 / 322 | 59.4 | 54.6 | 56.4 | 59.7 | 40.5 | 46.6 | 0 | −4.8 |
| Baku 2026 | 169 | 159 / 167 | 64.2 | 55.1 | 59.2 | 61.0 | 62.8 | 56.0 | 0 | −9.1 |
| Marina Bay 2026 | 127 | 305 / 282 | 71.7 | 76.6 | 72.5 | 75.9 | 66.7 | 71.4 | 0 | +4.9 |
| Portimão 2021 | 180 | 290 / 193 | 85.5 | 81.7 | 84.5 | 82.6 | 95.2 | 110.8 | 1 | −3.8 |
| Paul Ricard 2022 | 84 | 146 / 287 | 90.6 | 48.4 | 84.0 | 80.3 | 64.2 | 54.5 | 2 | −42.2 |
| Montréal 2026 | 263 | 251 / 265 | 113.1 | 58.2 | 93.1 | 139.4 | 50.2 | 52.9 | 3 | −54.9 |
| Albert Park 2026 | 163 | 254 / 276 | 121.1 | 69.3 | 121.2 | 122.6 | 54.9 | 53.3 | 8 | −51.8 |
| Mexico City 2026 | 134 | 273 / 320 | 154.3 | 85.8 | 150.5 | 150.0 | 73.1 | 74.5 | 1 | −68.5 |
| Las Vegas 2026 | 215 | 197 / 238 | 197.4 | 83.4 | 194.5 | 196.4 | 100.9 | 99.0 | 26 | −114.0 |
| **Circuit-weighted** | 1,746 | | **91.1** | **61.5** | 86.4 | 92.8 | 60.1 | 62.4 | | **−29.6** |

**Reading:**
- **D's failures.** D fails when the target lap's start or finish anchor falls outside the telemetry coverage left after frozen-frame removal. K0 does not need the anchor, so it does not fail there.
- **Laps where both methods succeed:**

  | Circuit-weighted | D | K0 | K0 − D |
  |---|---|---|---|
  | RMS (ms) | — | — | **−7.8**, CI [−13.2, −2.6] |
  | Circuits where K0 is better | | | 9 of 12 |

  Source: [`unpenalised_both_success.csv`](results/cross_circuit/unpenalised_both_success.csv).
- **Line speed.** No simple relationship (corr(K0 − D, minimum line speed) = 0.25).

### 7.2 Stage 0 record (two circuits, 26 Nov; unchanged)

Suzuka / Baku duration RMS (ms):

| Method | Suzuka | Baku |
|---|---|---|
| D | 42.8 | 64.2 |
| K0 | 34.9 | 55.1 |
| K1b | 33.4 | 59.2 |
| K1c | 49.0 | 61.0 |
| E-path | 32.7 | 62.8 |
| E-dist | 45.8 | 56.0 |

Driver-cluster CIs of K0 − D: Suzuka −7.9 [−13.9, −2.8], Baku −9.1 [−13.5, −5.7] ms.

**R-adopt (G1):**
- Suzuka chooses K1b (gain 9.4 ms); Baku chooses K0 (gain 9.1 ms).
- Point errors, H1 and E2 details are in [`results/`](results/) and §8.6.

### 7.3 G2 (frozen R-G2, nested LOCO)

| Pool | Fold choices | (i) improvement, CI | (ii) worst circuit | (iii) | (iv) speed-only coverage / IS (constant) | Verdict |
|---|---|---|---|---|---|---|
| 6 circuits (Stage 1) | K0 in every fold | 11.9 ms, [−29.7, −0.19] | +6.7 % (Marina Bay) | pass | 0.945 / 315 (363) | **PASS** |
| 12 circuits, original (broken Albert Park fold) | K0 | −116.6 ms, [−43.4, +414.3] | +16.8 % | fail | pass | FAIL (defect; superseded) |
| **12 circuits, corrected** | K0 in every fold | **29.6 ms, [−50.3, −11.5]** | +6.7 % (Marina Bay) | pass | 0.948 / 356 (402) | **PASS** |

**Robustness:**
- **6-circuit pool.** Leave-one-out without Montréal: mean improvement only 3.4 ms. This fragility is why Stage 2 matters.
- **12-circuit pool.**

  | Check | Result |
  |---|---|
  | Leave-one-out means | −21.9 to −32.7 ms |
  | Median circuit difference | −8.5 ms |
  | Unpenalised (both-success laps) | −7.8 ms, CI [−13.2, −2.6] |

## 8. Uncertainty and sensitivity

### 8.1 Bands (K4, R-G2 (iv), frozen F2 band)

Figures: [M06-14](figures/m06_14_uncertainty_calibration.png), [M06-08](figures/m06_08_cross_circuit.png) (right panel).

- **Development, nested LOCO on 12 circuits.** The speed-only band, σ² = σ_t² + σ_m²(1/q₁² + 1/q₂²), gives circuit-weighted coverage of 0.948, inside [0.90, 0.98], with a lower interval score than the constant band (356 vs 402).
- **Per circuit, it is not calibrated:**
  - speed-only coverage lies outside [0.90, 0.98] on **6 of 12** circuits: over-covering at Baku 0.994, Paul Ricard 1.000 and Sakhir 0.986; under-covering at Marina Bay 0.874, Mexico City 0.888 and Albert Park 0.896;
  - the constant band misses on 3 of 12.
- **Fitted parameters.** σ_t is 0 (the grid boundary) in every fold, and σ_m is 2.34–2.50 m.
- **Frozen for validation (F2).** σ_t = 0, σ_m = 2.4283 m. V3 requires coverage within range on **each** primary circuit; on development evidence, that is far from assured.

### 8.2 Missing observations

Figures: [M06-15](figures/m06_15_sensitivity.png) (b), [M06-10](figures/m06_10_failure_anatomy.png) (how removed samples cause D failures).

On real laps, 40 per session (Suzuka, Baku), thinning the position feed or forcing a 2 s gap at S1 raises the error by up to 2× (unchanged from 26 Nov; [`results/missing_*.csv`](results/)).

**On 12 circuits,** heavy frozen-frame removal produces D failures where an anchor falls outside the cleaned coverage. K0, which does not need the anchor, is unaffected there. The frozen R-fail rule turns this into a large part of the G2 margin (§7.1).

### 8.3 Anchor clock and interior timing messages (P2, P3; pre-registered 27 Nov 2026)

**How FastF1 derives the anchors (verified in source and by synthetic tests).**
- Each lap end is the earliest of S3ST, S2ST + S3T and S1ST + S2T + S3T.
- Laps are then chained through the official `LapTime` in both directions, so a lap's start and finish share one offset: the minimum message latency of the linked chain.
- With consistent official durations, S2T cancels algebraically. A synthetic FastF1 test confirms that the derived ends are identical under any S1/S2 split ([`tests/validation/test_line_only.py`](../../../tests/validation/test_line_only.py)).

Figure: [M06-07](figures/m06_07_offset_sensitivity.png).

**P2, common target-anchor shift δ (folds fixed; plausible range P = ±65 ms, pre-registered from the line-only differences).** The criterion was that R-adopt passes at every δ in P on each development session.
- **Suzuka:** passes at every δ.
- **Baku:** fails at δ = −30 ms (K0 gain 4.7 ms).
- **The improvement is therefore not robust as pre-registered.**
- On the 12-circuit pool:
  - session-level R-adopt is robust on 6 of 12;
  - D's RMS is minimised at the −65 ms grid edge on 9 of 12 sessions (Paul Ricard −5, Las Vegas −30, Portimão −40).
- **Interpretation.** Part of D's deficit behaves like a common target-anchor timing component. A label-fitted shift is an oracle, not a method. Its cause is unidentified (lag-sign contradiction H10 is one hypothesis).

**P3, line-only anchors.** FastF1's parser is re-run without S1/S2 messages; the predictive branch is rebuilt, with labels and folds fixed.

| Session group | Laps with unchanged anchors | Δ_end q05 | D change | K1b change | K0 change |
|---|---|---|---|---|---|
| 2025–26 sessions | 38–76 % | −51 to −142 ms | +0.3 to +10.5 ms | +0.3 to +10.6 ms | 0.00 |
| Sochi 2020 | 21 % | −270 ms | +38.3 | +35.9 | 0.00 |
| Sakhir 2020 | 10 % | −263 ms | +42.1 | +37.8 | 0.00 |
| Portimão 2021 | 8 % | −280 ms | +95.2 | +94.8 | 0.00* |
| Paul Ricard 2022 | 45 % | −61 ms | +28.5 | +29.1 | 0.00 |

\*Portimão's K0 RMS changes by +52.6 ms only through the R-fail penalty on its single failed lap. That penalty is tied to D's grown maximum error; K0's own errors are unchanged.

**Pre-registered rule** ("no material leakage" if no method's RMS changes by more than 2 ms and the R-adopt choice is unchanged): **fails as written on 9 of 12 sessions.**

**Diagnostics** (the last one post hoc):
- corr(Δ_end, D's standard error) ∈ [−0.06, +0.13];
- R-adopt under line-only anchors still chooses K0 (or K1b at Marina Bay) on every session;
- D is not more accurate on laps whose anchor was set by an interior message (checked on Suzuka and Baku only).

**Reading.** Removing interior messages makes the anchors later and noisier, especially in 2020–21 feeds, and that degrades the anchor-using methods. K0's own errors are invariant (≤ 0.15 ms on successful laps). P3 therefore shows **endpoint sensitivity**. It cannot by itself separate label leakage from anchor quality, and its pre-registered rule failed, so the leakage condition for validation release was not met. The follow-up (LC and the Codex review) is in §8.8. Figures: [M06-15](figures/m06_15_sensitivity.png) (c) and [M06-17](figures/m06_17_plausible_but_wrong.png) (b).

**Earlier tests (26 Nov).**

| Test | K0 | D |
|---|---|---|
| ±20 ms boundary shift before slicing | ≤ 0.03 ms | 1.9 / 5.8 ms (Suzuka / Baku) |

### 8.4 Corner-level scenarios (R2; conditional, not a measurement)

Figures: [M06-18](figures/m06_18_sector_vs_corner.png) (synthetic), [M06-05](figures/m06_05_adversarial_scenario.png).

A station error that is zero at every timing line and peaks at an apex is invisible to every checkpoint test. It gives about A / v_apex of entry-to-apex error: about 50 ms for 1 m at 72 km/h. No M06 data bound A. **No corner-level claim follows** (proposal §7.2).

### 8.5 Why accurate sector totals would not establish corner accuracy

A sector-duration error is the difference of the two end-line errors. Errors that are zero at both lines, or cancel within the sector, leave the total exact while a corner is wrong by tens of milliseconds. The 33–197 ms sector errors here bound nothing about any corner.

### 8.6 Semi-synthetic mechanism test (E2; 26 Nov, unchanged)

**R-E2 failed as specified.** Baku G-metre 2 m was "supported" in 4 of 20 sessions (limit 1).
- **Recovery passes** (median |τ̂ − τ| 7.3–8.7 ms).
- **True ±25 ms shifts** on 30 % of laps were supported in 0 of 80 sessions.
- **Consequence.** The mechanism tests are non-diagnostic; the time-shift and metre-offset signatures overlap.

Details: [`results/e2/`](results/e2/), figure M06-06.

### 8.7 Anchor canary (P1; gate 0b)

R-canary includes the target lines in the fit; ≤ 1 ms is required for ≥ 99 % of events.

| Configuration | ≤ 1 ms (Suzuka / Baku) |
|---|---|
| Frozen E (1 ms anchors), E-path | 84.5 % / 98.2 % |
| Frozen E (1 ms anchors), E-dist | 67.0 % / 53.8 % |
| s_anchor = 10⁻⁴ s, both variants | 100 % |
| s_anchor = 10⁻⁵ s, both variants | 100 % (median ≤ 1 × 10⁻⁴ ms) |
| Negative control (+5 ms anchor error) | 0 %, errors exactly 5 ms |

- **Scaling.** The residual falls about 100× per 10× stiffening, which is a finite anchor weight against λ_c = 10⁷.
- **Conclusion: a method property, not a harness defect.** The frozen E configuration honours its "near-hard" anchors only to 4.8 ms (E-path) and 11.4 ms (E-dist).
- **Amendment A1** (owner-requested, decision rule pre-registered): R-canary's E clause is evaluated at s_anchor = 10⁻⁵ s. Gate 0b passes under A1; the original verdict is preserved.
- Figure: [M06-16](figures/m06_16_falsification.png) (a).

### 8.8 R0: does the label reach the predictor? (LC, independent review; final completion, 27 Nov 2026)

**The question.** The predictive branch masks the interior fields only **after** FastF1 has derived each lap's start and finish (§8.3). If information about the S1/S2 split reached those boundaries, the "held-out" errors of anchor-using methods would be optimistic. P3 (§8.3) failed its pre-registered rule, but P3 changes message **latency** as well as information, so it cannot separate leakage from anchor quality.

**LC, a label-counterfactual invariance test** (pre-registered before implementation; [`scripts/m06_lc.py`](../../../scripts/m06_lc.py)).
- **Intervention.** In the raw TimingData stream, every lap's S1 crossing is moved x later, consistently: S1T + x, S2T − x, and the S1 message arrives x later. FastF1 then re-derives the laps.
- **Requirement.** The masked predictive branch must be bit-identical: boundaries, provider flags, eligibility and raw inputs.
- **Validity control.** Labels must move by −x.
- **Negative control.** A planted leaky branch must be detected.
- **Result: passes on all 12 sessions at x = ±150 ms.** Labels moved on 100 % of 3,035 available laps, and the planted leak was detected everywhere ([`results/cross_circuit/lc/`](results/cross_circuit/lc/)).

**Independent review (Codex job `task-mwz3lf9c-o58wcj`, owner-authorised exception, read-only): "R0: NOT RESOLVED".**
1. **A shared label-error pathway that LC cannot see** (methodological, high).
   - Suppose the provider's S1/S2 durations are themselves wrong (a − e, b + e) while message receipt times are fixed.
   - Whenever the S1-derived candidate sets the lap end, the derived boundary moves by e, and so does the scored label. D then consumes the shifted boundary.
   - LC moves the receipt time consistently, so this case cancels inside LC.
   - Interior candidates set the anchor on 24–92 % of cohort laps (P3), so the pathway is potentially active. Its effect size is unmeasured.
2. **A full provenance map of FastF1's interior influence:** long-lap acceptance, lap retention and renumbering, sector reconstruction, `_align_laps`, `IsAccurate`, `Deleted`, telemetry slicing and padding.
3. **LC defects (verified).** Pairing is by a per-driver flag, not by FastF1 lap. The controls cover only the label intersection, and a uniform shift cancels in the planted leak. Folds and predictions are not exercised.
4. **A fold-seed defect (verified).** The held-out team entered the median used to choose its own fold's seed. Fixed test-first; **no seed changed in any of the 12 sessions**, so all results are unchanged.
5. **Interpretation.** Replacing P3 by LC is an interpretation change. "Leakage could only favour D" is unsupported: K0 also uses boundary-dependent slicing and projection, and the R-fail penalty is tied to D. **The claim is withdrawn.**

**Decision (pre-registered rule).** R0 is resolved only if Codex finds no unresolved pathway, so **R0 is NOT resolved, validation stays blocked, and the reserved panel was not accessed.**
- F2 stays frozen and unused. The harness fix changed `harness.py`'s hash, so any future release needs a re-freeze.
- The validation runner ([`scripts/m06_validate.py`](../../../scripts/m06_validate.py)) refuses without a granted release record. The analysis ([`scripts/m06_validation_analyse.py`](../../../scripts/m06_validation_analyse.py)) was dry-run on development data only and reproduces the development numbers.

**What would resolve R0 (future work):**
- a label-**error** counterfactual (durations ±e, receipt times fixed), measuring how much of a provider label error each method's prediction absorbs;
- or a validation design whose predictor never sees interior-derived boundaries, with a fair anchor for D;
- followed by a fresh independent review.

## 9. Figures

The gallery with full explanations (what each figure shows, its data, why it matters, what to notice, what it cannot prove) is in the [M06 README](README.md#figure-gallery).

| | |
|---|---|
| [![M06-09](figures/m06_09_circuit_atlas.png)](figures/m06_09_circuit_atlas.png) | **M06-09.** Circuit atlas: timing-line positions and crossing speeds on four circuits. Reconstructed reference, not a measured racing line. |
| [![M06-10](figures/m06_10_failure_anatomy.png)](figures/m06_10_failure_anatomy.png) | **M06-10.** Anatomy of a D failure (Las Vegas 2026): removed frozen frames leave the lap finish outside the car-data coverage. |
| [![M06-11](figures/m06_11_driver_comparison.png)](figures/m06_11_driver_comparison.png) | **M06-11.** VER vs NOR deciding laps (Suzuka 2025): channels against a reconstructed station; the official sector difference is not resolved by K0. |
| [![M06-12](figures/m06_12_method_ranking.png)](figures/m06_12_method_ranking.png) | **M06-12.** Method ranking by circuit (RMS and rank). |
| [![M06-13](figures/m06_13_error_distributions.png)](figures/m06_13_error_distributions.png) | **M06-13.** Per-lap error distributions on common-success laps. |
| [![M06-14](figures/m06_14_uncertainty_calibration.png)](figures/m06_14_uncertainty_calibration.png) | **M06-14.** Observed error against predicted uncertainty (nested LOCO). |
| [![M06-15](figures/m06_15_sensitivity.png)](figures/m06_15_sensitivity.png) | **M06-15.** Station-shift, missing-sample and anchor-derivation sensitivity. |
| [![M06-16](figures/m06_16_falsification.png)](figures/m06_16_falsification.png) | **M06-16.** Canary dose-response (gate 0b) and the R0 leakage evidence (R0 NOT resolved). |
| [![M06-17](figures/m06_17_plausible_but_wrong.png)](figures/m06_17_plausible_but_wrong.png) | **M06-17.** Plausible but wrong: the divergent fold, and D's dependence on the anchor derivation. |
| [![M06-18](figures/m06_18_sector_vs_corner.png)](figures/m06_18_sector_vs_corner.png) | **M06-18.** SYNTHETIC: why a correct sector time does not prove correct corner times. |
| [![M06-19](figures/m06_19_b50_context.png)](figures/m06_19_b50_context.png) | **M06-19.** The 50 ms benchmark in context (development, orientation only). |
| [![M06-08](figures/m06_08_cross_circuit.png)](figures/m06_08_cross_circuit.png) | **M06-08.** Twelve-circuit result: K0 vs frozen D per circuit (R-fail penalties marked), circuit-weighted difference with circuit-bootstrap CI, and nested-LOCO band coverage. Real telemetry, development; one Q session per circuit. |
| [![M06-07](figures/m06_07_offset_sensitivity.png)](figures/m06_07_offset_sensitivity.png) | **M06-07.** Anchor-clock offset sensitivity on 12 circuits (pre-registered P = ±65 ms). K0 does not use the target anchors; D and K1b do. Jumps are R-fail penalty changes. δ is a sensitivity input, not a measurement. |
| [![M06-01](figures/m06_01_primary_duration_rms.png)](figures/m06_01_primary_duration_rms.png) | **M06-01.** Stage 0 primary metric, Suzuka and Baku (two circuits; 26 Nov). |
| [![M06-02](figures/m06_02_paired_k0_vs_d.png)](figures/m06_02_paired_k0_vs_d.png) | **M06-02.** Stage 0, same laps: K0 vs frozen D. |
| [![M06-03](figures/m06_03_mechanism_h1.png)](figures/m06_03_mechanism_h1.png) | **M06-03.** H1 mechanism test; not supported and non-diagnostic (E2). |
| [![M06-04](figures/m06_04_relative_lag.png)](figures/m06_04_relative_lag.png) | **M06-04.** Anchor-free car/position lag against the configured +0.09 s (unresolved). |
| [![M06-05](figures/m06_05_adversarial_scenario.png)](figures/m06_05_adversarial_scenario.png) | **M06-05.** Line-invisible corner errors (conditional scenario; not a measurement). |
| [![M06-06](figures/m06_06_e2_mechanism_gate.png)](figures/m06_06_e2_mechanism_gate.png) | **M06-06.** E2: R-E2 failed (synthetic laps on real references). |

## 10. Negative results and open questions

**Negative or unfavourable results (reported in place):**
- **Gate 0b** failed as specified on 26 Nov. It passes only under amendment A1, after the harness was verified.
- **K0's improvement is not robust** to the pre-registered anchor-offset range (Baku, δ = −30 ms). Session-level R-adopt fails at δ = 0 on 5 of 12 circuits.
- **The pre-registered P3 leakage rule fails** on 9 of 12 sessions. This blocks validation release.
- **The G2 margin depends heavily on D's structural failures.** Without the penalties it is 7.8 ms, CI [−13.2, −2.6]. On the 6-circuit pool it rested on Montréal alone.
- **K0 is worse than or level with D** at Marina Bay (+4.9 ms) and Sakhir (+0.2 ms).
- **The speed-only band is not calibrated per circuit** (6 of 12 outside [0.90, 0.98]).
- **H1 not supported, and E2 non-diagnostic.** The mechanism of the lap-level error is not identified.
- **K1b and K1c are worse than K0 overall.** K1c is worse than D at Montréal by 26 ms.
- **E-path:** −25 ms bias at Suzuka; poor at Portimão (95 ms).
- **Development errors** are 33–197 ms RMS (1.9–11 × the B50 level).

**Verified defects found during the continuation (fixed test-first; original results kept):**
1. **Albert Park Mercedes LOTO fold.** The seed lap had a 2.4 % longer raw path, and the reference refit diverged to 35.9 km. That turned G2 into a false FAIL. The fix is a seed rule plus a `FoldError` length check. It changed exactly one seed across the 12 sessions.
2. **Banded check crash.** The banded check in `m06_session.py` crashed when a check-lap candidate failed. It now counts solver-dependent failures as mismatches.
3. **Rates for R-G2 (iv).** G2 (iv) used C's crossing rates for every candidate; the rows now carry each method's own rates. The other two (iv) issues from Codex cycle 3 (failed laps in coverage; circuit weighting) were fixed before any G2 run.
4. **Fold-seed median included the held-out team** (Codex R0 review). It is now computed per fold. Verified on all 12 sessions: no seed changed, so every result is unchanged.
5. **LC pairing and control coverage** (Codex R0 review). Not fixed, because LC no longer gates anything (R0 is unresolved regardless). Recorded as limitations of the LC evidence.

**Open questions:**
- What common timing component drives D's offset sensitivity? Candidates are the lag sign, the projection seed, and anchor-latency structure.
- Can a label-free fleet estimate of the target-anchor offset fix D? That would be a new candidate, outside the M06 forking budget.
- What is the mechanism of the lap-level error?
- What causes the per-circuit band miscalibration?
- How large are the line-invisible errors?
- Should the D failure mode (anchor outside cleaned coverage) count against D in a battle-analysis setting?

**Deviations from the proposal (recorded):**
- E2 design changes (26 Nov).
- Matched-tuned comparators not run.
- G1 computed while 0b had failed (26 Nov).
- A1 canary amendment (27 Nov, post hoc, owner-requested).
- Fold seed rule (27 Nov, defect fix).
- G2 (iv) implementation rules fixed before any G2 run.
- P1–P3 added (pre-registered).

## 11. Independent Codex review

| Cycle | Scope | Verdict |
|---|---|---|
| Closure | Proposal sign corrections | VERIFIED |
| 1 | Stage 0 implementation and gates | "G1 RESULT DOES NOT STAND"; 9 defects fixed |
| 2 | Fixes, offsets, canary | "0b failed; G1 conditional; boundary dependence unresolved" |
| 3 (final) | Fixes, boundary test, E2, claims | "Keep M06 open"; 2 defects fixed; 11 sentences corrected |
| R0 (owner-authorised exception, 27 Nov) | FastF1 provenance, label pathways, P3, LC, the proposed interpretation | **"R0: NOT RESOLVED"**: a shared label-error pathway is untested; 2 verified LC defects; 1 verified fold-seed defect (fixed, no result changed); the "could only favour D" claim is unsupported (withdrawn) (§8.8) |

**Scope of review.** The continuation's other results (P1, P2, acquisitions, G2, the Albert Park fold fix, F2, the figure gallery) were **not** independently reviewed. The R0 review examined only the leakage question, and the fold-seed code as it bears on leakage.

## 12. Reconciliation of findings and conclusions

| Issue | Codex position (26 Nov) | Evidence added 27 Nov | Status |
|---|---|---|---|
| E canary (finding 2/13) | Gate failed; D's pass cannot validate E's anchor fit | E's own anchor path verified (dose-response and negative control) | **Resolved:** a method property, not a harness defect. Gate 0b passes under A1 |
| FastF1 boundary derivation (finding 1) | Blocking: interior timing reaches the fit through derived boundaries | Line-only re-derivation on 12 sessions: D and K1b change by 0.3–95 ms; K0 invariant; no association with D's errors; algebra and synthetic test | **Unresolved; Codex's position substantiated.** Interior messages reach the anchors and move D and K1b by up to 95 ms. A consistent label counterfactual (LC) leaves the predictor unchanged, but the R0 review identified a label-ERROR pathway that LC cannot test. My earlier "it is anchor noise" position holds only for physically consistent labels. Validation is blocked (§8.8) |
| Offset sensitivity (cycle 2) | Margin offset-sensitive | P2 grid on 12 sessions | **Confirmed:** not robust at Baku, and offset-dependent on most circuits |

## 13. Tests and lint

- **New tests (27 Nov):**
  - [`test_line_only.py`](../../../tests/validation/test_line_only.py): stream filter, FastF1 min-latency derivation, line-only ends;
  - [`test_folds.py`](../../../tests/validation/test_folds.py): seed rule, unchanged historical seed, `FoldError`;
  - `test_harness.py::test_primary_rows_carry_each_methods_own_crossing_rates`.
- **Full suite** (`python -m pytest -q`, 27 Nov 2026, final completion): **363 passed**, 0 failed (64 s); 60 M06 tests in `tests/validation/` plus `tests/alignment/test_banded.py` (new: LC counterfactual invariance, held-out-team seed rule).
- **Lint** (`python -m ruff check .`): all checks passed.
- **CI:** see the final owner report (GitHub Actions on the pushed feature branch).

## 14. Provenance

- **Data:** FastF1 3.9.2. 13 development Q sessions (§2, including the excluded wet Sochi 2021); cache 0.72 GB, git-ignored. Race-control messages loaded.
- **Software:** Python 3.13, numpy 2.3, pandas 2.3.3; no new dependency; no scipy in `src/`.
- **Compute:** Ryzen 3 7320U, 7.3 GB RAM, 2 BLAS threads per process, up to 3 processes.
- **Freezes:** F0 `19670641…` (proposal, unchanged); F1 (selection); F2 `a4e653a8…` (validation amendment, 27 Nov).
- **Results:**
  - [`results/`](results/): Stage 0, two circuits;
  - [`results/cross_circuit/`](results/cross_circuit/): 12 circuits, P1–P3, G2, the superseded pre-fix G2. Derived errors only, no telemetry.

## 15. Stage verdicts and validation

| Stage | Verdict |
|---|---|
| 0 Closure; R-repro; R-perturb | **PASS** (R-perturb on all 12 sessions) |
| 0 R-canary → gate 0b | **FAILED as specified (26 Nov) → PASS under A1 (27 Nov)**; harness verified |
| 0e E2 | **R-E2 FAILED as specified**; mechanism tests non-diagnostic |
| 1 Diagnosis, F1 freeze | Done |
| 2 G1 adoption | **PASS** (frozen R-adopt, both development sessions); **not robust** to the pre-registered offset range (P2) |
| 2 G1 mechanism | **NOT SUPPORTED, non-diagnostic** |
| 3 Stage 1 acquisition | **Done:** 4 sessions, all pass the quality gates |
| 3 G2 (6 circuits) | **PASS** (fragile: Montréal-dependent) |
| 3 Stage 2 acquisition | **Done:** 6 sessions (one wet replacement) |
| 3 G2 (12 circuits) | **PASS** after the verified fold-defect fix (original: FAIL, superseded) |
| 2/3 F2 protocol freeze | **FROZEN** 27 Nov (`a4e653a8…`) |
| 4 Uncertainty and resolving power | Done on 12 circuits: band calibrated on average, not per circuit; no corner claims |
| R0 leakage question | P3 rule **FAILED as written** (9 of 12); LC **passes** (12 of 12, both shifts); independent review: **NOT RESOLVED** (label-error pathway untested) |
| **5 Protected validation** | **BLOCKED, not accessed.** The release condition "all leakage tests pass" is not met, and R0 is not resolved (§8.8). **No validation occurred**; the reserved panel was never downloaded. M06 is completed as development-only |
| Sealed test | Not accessed (outside M06) |

**B50:** not evaluated (it is defined on the validation panel). Development K0 is 34.9–85.8 ms per circuit and D is 42.8–197.4 ms, against 17.68 ms.

## 16. Supported and unsupported claims

**Supported (development evidence, 12 circuits, one Q session each):**
- With FastF1's recorded anchors, plain C (K0) predicts withheld S1→S2 durations with lower circuit-weighted RMS than frozen D:
  - 61.5 vs 91.1 ms; G2 improvement 29.6 ms, CI [−50.3, −11.5];
  - 7.8 ms, CI [−13.2, −2.6], on laps where both succeed;
  - K0 better on 10 of 12 circuits.
- Frozen D is fragile in two ways:
  - it fails when a target anchor lies outside the cleaned telemetry coverage;
  - its durations depend on the anchor derivation (line-only anchors: up to +95 ms) and on a common anchor offset (P2). K0 is insensitive to both.
- The frozen E configuration's anchors are effectively soft (≤ 4.8 / 11.4 ms). The M06 harness reproduces near-hard anchors exactly when E is stiffened.
- A speed-only uncertainty band is calibrated on average across circuits, but not per circuit.

**Not supported:**
- That K0's advantage survives any plausible anchor-clock offset: it does not at Baku (δ = −30 ms).
- Independent (validation) performance: not run. Any adoption.
- B50.
- Any corner-level timing accuracy or resolving power.
- A physical cause of the lap-level error or of D's offset sensitivity.
- That FastF1 anchors carry no information from interior messages: they do.
- That no label information reaches the predictor. A physically consistent label change does not (LC), but a provider label-error pathway is untested (R0 not resolved).
- That any leakage could only favour D: withdrawn after the R0 review.

## 17. Research limitations and lessons learned

| Negative or unresolved result | What it taught me | Consequence for future work |
|---|---|---|
| Gate 0b failed as specified (E canary) | A check can fail because the **method** does not do what its label says ("near-hard" 1 ms anchors were soft against λ_c = 10⁷), not because the harness is wrong. A dose-response plus a negative control separates the two | Describe methods by measured behaviour, not by configuration names |
| G1 adoption not robust to anchor offsets (P2) | D's accuracy depends on a timing quantity no one measures (the anchor-clock offset relative to the calibration fleet). A ±30 ms change can erase K0's 5 ms margin at Baku | Any future anchored method must be scored across a pre-registered offset range |
| P3 failed; R0 not resolved | Masking fields **after** a data library has derived other fields is not masking. FastF1's lap boundaries are built from interior messages. My first leakage test (P3) confounded leakage with anchor quality, and the corrected test (LC) still missed a label-**error** pathway that the independent review found | Leakage tests must intervene **before** derivation and model provider errors, not only physically consistent counterfactuals. External review earned its place |
| Band calibrated on average, not per circuit (6 of 12 outside 0.90–0.98) | Uncertainty that scales with line speed is right in shape but not enough. Circuit-specific error sources remain | V3-type per-circuit criteria are demanding; plan for circuit-level variance terms |
| D's operational failures (26 of 215 laps at Las Vegas) | Data cleaning (frozen frames) interacts with method design: methods that need an anchor inside the data window fail when cleaning removes the window | Report failure rates and common-success accuracy side by side (M06-12/13) |
| G2 on 6 circuits rested on one circuit; the 12-circuit G2 first "failed" because of a 35.9 km fold | Small panels can mislead, and intermediate products need physical sanity checks (`FoldError`) | Pre-specified expansion and sanity gates were essential |
| H1 non-diagnostic (E2) | A test that cannot detect the effect it is looking for (0 of 80 at 25 ms) cannot be read as negative evidence | Run power checks before interpreting mechanism tests |
| Sector accuracy says nothing about corners (M06-18) | Errors that are zero at both lines are invisible to every checkpoint test | Corner-level claims need a different kind of evidence (for example an independent position reference) |

**What M06 does deliver:**
- a leakage-aware, reproducible scoring harness;
- a 12-circuit development comparison of six registration methods, with honest failure accounting;
- a measured uncertainty model;
- a falsification record that shows which claims do **not** hold.

## 18. Recommendation

**I recommend closing M06 as a completed development-only milestone, with validation documented as blocked for a scientific reason.** The engineering work is complete, reproducible and verified:
- 12 circuits;
- frozen and published protocols;
- tests passing;
- an independent review of the release question.

The negative outcomes are research findings, not missing work:
- R0 unresolved;
- offset sensitivity;
- uncalibrated per-circuit bands;
- no corner-level claim.

Leaving M06 open would only make sense to run validation, and that first needs new work on the label-error pathway (§8.8). That belongs in a future, separately authorised milestone.

**Items for the owner:**
1. Review the published feature branch and decide whether to merge.
2. Decide whether the R0 follow-up (a label-error counterfactual, then validation) becomes future work.
3. Decide how D's anchor-coverage failures should be weighed in future comparisons (the frozen R-fail rule counts them fully; M06 also reports common-success accuracy).
