# M06 execution progress record

Durable working record for the M06 execution assignment of 26 Nov 2026 ("PROJECT APEX: M06 FULL AUTONOMOUS RESEARCH EXECUTION"). It lets the work be resumed from the repository without the conversation. The approved design is [`proposal.md`](proposal.md) (owner approved D1–D12 on 26 Nov 2026, including B50 = 50 ms).

**Branch:** `feat/m06-cross-circuit` (local only, created from `origin/main` e50398b; no upstream, nothing committed).

## Reconciliation of the assignment with the proposal

| Assignment stage | Proposal stage(s) | Note |
|---|---|---|
| 0 Foundation and closure | 0a, 0b, 0c, 0e (E2) + closure check | Codex closure check of the sign corrections |
| 1 Error diagnosis | 0d (E1), H2–H12 diagnostics, F1 freeze | F1 (selection procedure) frozen before any download |
| 2 Candidates and protocol freeze | G1, 1b, candidate implementation | Frozen D stays the baseline |
| 3 Cross-circuit development | Stage 1, G2, Stage 2 | Acquisition only via ledger + gates |
| 4 Uncertainty and resolving power | K4, R2 sensitivity, R-B50 | No corner claims (§7.2) |
| 5 Protected validation | Stage 3 (validation) | Only if every release condition holds |
| 6 Audit | report package | Sealed test (proposal Stage 4) is **not** run in M06 |

**Binding consequences, recorded before any result:**
- The sealed test is inaccessible throughout M06 (assignment §5). Under the proposal (§4.4, R-V) **adoption requires the sealed test**, so no method can be *adopted* in M06; the best possible validation outcome is "validation passed; adoption pending the sealed test".
- Gate failures are not overridden by the execution authorisation (assignment §1). In particular the proposal's gate table makes **Stage 1 acquisition for method development conditional on G1 adoption**.
- D6 (scipy) is approved only if Stage 0c profiling shows the need.

## Freezes

| Freeze | Content | Frozen | SHA-256 |
|---|---|---|---|
| F0 | proposal §4.2, §6.1, §10.1 (whole file hashed) | 26 Nov 2026, at Stage 0 authorisation, before any M06 result | `19670641063b7069ecb35f01ddda3c0b1d5054d944f071b12b24a951ad006eeb` (`proposal.md`) |
| F1 | Selection procedure, eligible calendar, descriptors | 26 Nov 2026, before any download and before E1/E2/G1 results | [`selection/F1.sha256`](selection/F1.sha256) |
| F2 | Protected-access amendment ([`F2-validation-amendment.md`](F2-validation-amendment.md)): K0 vs frozen D, R-V, R-B50, frozen speed-only band (σ_t 0, σ_m 2.4283 m) | 27 Nov 2026, before any reserved access; **release not granted** (R0) | [`F2.sha256`](F2.sha256) (`a4e653a8…`) |

## Stage status

| Stage | Status | Evidence |
|---|---|---|
| Closure verification (Codex task-mwyb3ifa-hpsbe3) | **VERIFIED** (all five sign items; max deviation 0.11 ms in a toy model; constant-metre counterexample does not match the time-shift predictors) | §Codex log below |
| 0a Official-field and clock audit | running | `scripts/m06_stage0_audit.py` |
| 0b R-repro Suzuka | **PASS**: 1,400/1,400 published per-event errors, max difference 1.2e-5 ms | `outputs/generated/m06/stage0/repro_suzuka.json` |
| 0b R-repro Baku | First run **FAILED** (n 344 vs 338). Cause found: the guarded loader did not load race-control messages, so FastF1 did not flag 3 track-limit deletions (ALB 3, HAD 6, PER 4); M04 loaded messages. Defect fixed (`messages=True` default; historical paths use their original setting); rerun pending | `repro_baku_check.csv` (first run) |
| 0b R-perturb (Suzuka) | **PASS**: cohort, raw predictive inputs and 15 scored laps bit-identical with random interior fields. (A first run reported "raw False" from a check bug: dataclass equality treats NaN ≠ NaN; fixed with a NaN-aware comparison) | `sessions/2025_Japanese_Grand_Prix_Q/manifest.json` |
| 0b R-canary (Suzuka) | D **PASS** (200/200 events ≤ 1 ms). E-path **FAIL** as specified: 84.5 % ≤ 1 ms (median 0.45, max 1.8 ms, means 0.0 / −0.4 ms). E-path's anchors carry a 1 ms SD by design (`s_anchor`), so a 99 %-within-1-ms canary cannot hold for it; the harness indexing is verified by D. Reported as a failed criterion reflecting a method property, not reclassified; flagged to Codex | `analysis/primary_*.json` |
| 0c Profiling | C 0.89 → 0.10 s (banded), E-dist 0.29 → 0.09 s; E-path ~1.2 s dense (unchanged); Suzuka full run 737 s incl. 10 folds (~35 s each), cross-fold table and R-perturb; banded vs dense on 10 real laps: max 7.2e-9 m | `run.log` |
| Method C duration check | **PASS**: K0 S1→S2 duration RMS 34.93 ms, mean −2.2 ms; S1 point RMS 48.52 ms, all equal to Appendix A.3 (derived from the published M02b table) | `analysis/primary_session.csv` |
| 0b R-repro Baku (rerun) | **PASS**: n 338 for every method; mean, SD, p90, max equal to ≤ 4e-7 ms | `stage0/repro_baku.json` |
| 0b R-perturb / banded (Baku) | **PASS** (cohort, raw, scores identical); banded max 8.6e-9 m | `sessions/2026_Azerbaijan_Grand_Prix_Q/manifest.json` |
| 0b R-canary (Baku) | D **PASS** 338/338; E-path 98.2 % ≤ 1 ms (FAIL as specified; same reason as Suzuka) | |
| 0a Audit | Suzuka/Baku: lap and sector sums exact; S1/S2 duration residuals > 1 ms on 16/10 (Suzuka) and 13/12 (Baku) laps, max 136–199 ms (label rule excludes S2 inconsistencies); official times never coincide with a sample (≤ 3 % within 1 ms); cadence 0.24 s. **Anchor-free relative car/position lag: −0.12/−0.16 s (Suzuka, first/second half) and −0.07/−0.11 s (Baku)**, opposite in sign to the configured +0.09 s (M02a distance fit +0.085 s); the diagnostic recovers synthetic lags of +0.09 and −0.14 s within ±0.04 s. Unresolved (H10); frozen configs unchanged | `stage0/audit_*.json` |
| 0d E1 | Primary (start/finish-only fit, S1→S2 duration RMS, ms): Suzuka D 42.8, K0 34.9, K1b 33.4, K1c 49.0, E-path 32.7 (bias −24.9), E-dist 45.8, B 129.0; Baku D 64.2, K0 55.1, K1b 59.2, K1c 61.0, E-path 62.8, E-dist 56.0, B 191.4. Circuit-weighted: K0 45.0, K1b 46.3, E-path 47.8, D 53.5 | `analysis/primary_session.csv` |
| **0b gate (overall)** | **FAILED as specified**: R-repro and R-perturb pass; R-canary passes for D but fails for E-path (and is now also evaluated for E-dist). Per the gate table, harness defects found in Codex cycle 1 were fixed and every Stage 0 computation is being rerun | — |
| **G1 adoption** (first computation, before cycle-1 fixes) | R-adopt passed on each session (Suzuka K1b, gain 9.4 ms; Baku K0, gain 9.1 ms). **Superseded by the rerun below; computed while 0b had failed, so it is conditional** | `analysis/primary_*.json` |
| **G1 mechanism** | **NOT SUPPORTED** (R-mech): Suzuka M1 0.22, M2 slope 0.57 [0.47, 0.83]; Baku M1 0.02, slope 0.61 [0.40, 0.83]. H1 not attributed. Does not block acquisition | as above |
| 0e E2 | **R-E2 FAILED as specified**: 12 settings × 20 sessions per circuit, 0 failed rows. Recovery passes (median \|τ̂ − τ\| 7.3–8.7 ms, correct sign ≥ 0.965, all four signed amplitudes, both circuits). False positives: Baku G-metre 2 m 4/20 "supported" (limit ≤ 1); all other clock-free settings ≤ 1/20. Mechanism tests are reported as **non-diagnostic** (gate table); adoption path not blocked. Also: true ±25 ms shifts are "supported" in 0/80 sessions, and their slopes (0.54–0.62) match the real ones, so the earlier reading "not a pure time shift" is withdrawn | `analysis/e2_summary.json`, `e2_sessions_*.csv` |
| Stage 1 acquisition | **BLOCKED (data access)**: the F1 live-timing API returns HTTP 401 without the owner's F1 account authentication; no data obtained; no substitute source used. See ledger | `dataset-ledger.md` |
| G2 | **Not evaluable** (needs ≥ 6 circuits; only 2 development circuits) | — |
| Stage 5 validation | **Blocked**: release conditions not met (G2 not evaluated, F2 not frozen) and reserved sessions could not be downloaded anyway | — |

## Implementation decisions (recorded before the results they affect)

1. **Banded solver (Stage 0c).** Profiling one synthetic lap showed Method C's cost is the dense assembly (`D.T @ D`) and the dense solve inside `smoothing.penalized_fit` (≈ 0.7 of 0.8 s), not the projection loop (≈ 0.1 s). A numpy-only pentadiagonal LDLᵀ solver (`apex.alignment.banded`) is opt-in through `use_banded()` for the M06 path only; periodic fits (reference building) and covariance requests stay dense. **scipy is not needed (D6 not exercised).** Equivalence is tested (`tests/alignment/test_banded.py`) and re-checked on real laps in each session run (`--check-banded`). C: 0.89 → 0.10 s per fit; E-dist 0.29 → 0.09 s. E-path's dense 2m path-model system is unchanged.
2. **Module names.** The proposal's `apex.registration.shift` candidates live in `apex.validation.heldout`; the masking adapter is `apex.validation.fastf1_adapter` (the only FastF1 import in the package).
3. **E2 fold calibration (compute deviation).** In E2, reference **geometry** is the generating (real development) reference; the finish-line rotation and S1/S2 stations are estimated per LOTO fold by the `build_session_reference` median rule from the other teams' laps. Re-fitting geometry for every fold of ~440 simulated sessions would take ~80 h. Geometry error is therefore outside the E2 generators (limitation).
4. **E2 injection design.** A synthetic-circuit smoke test (figure-eight, not a development circuit; no real-reference E2 result existed) showed that random per-lap signs make the LOTO median line stations land on one mode of a bimodal distribution, biasing τ̂ by ≈ −36 ms for all laps while relative recovery was correct (difference between ±50 ms groups 99 ms). A common shift is absorbed by the fleet calibration and is not identifiable by construction. **Fixed design:** each simulated session injects the error into all laps of 3 random teams (of 10) with the session's **signed** amplitude; the other 7 teams are a clean calibration fleet; G-line shifts both interior lines for every lap (session-level). Recovery (R-E2) is evaluated on the affected laps per signed amplitude {±25, ±50 ms} and circuit; G-shift at 0 ms is reported as an extra clock-free control. Clock-free generator settings: G-metre 1 m and 2 m, G-line 1 m, G-path (scale 1.002–1.006, lateral 0–3 m), G-lag 50 ms, each with a random session sign; 20 sessions per setting and circuit.

## Codex log (implementation assignment: at most three substantive cycles)

| # | Job | Scope | Verdict |
|---|---|---|---|
| closure | task-mwyb3ifa-hpsbe3 | Proposal sign corrections only (separately authorised) | CLOSURE: VERIFIED |
| 1 | task-mwydx8q8-ehm35s | Stage 0 implementation, gate numbers, leakage, judgement calls | **"G1 RESULT DOES NOT STAND"**; all gate numbers reproduced exactly (D, K0, K1b, K1c, E-path RMS; R-adopt choices/gains; M1; M2 slopes and CIs) |

### Cycle 1 findings and responses

| # | Codex finding (classification) | Response |
|---|---|---|
| 1 | FastF1 derives lap `Time` from the earliest of S3ST, S2ST + S3T, S1ST + S2T + S3T and sets `LapStartTime` from the previous `Time`; masking after FastF1 leaves this path (verified defect, blocking) | **Path verified in `fastf1/_api.py`. Partly disputed:** the anchors encode only the lap time plus a per-lap clock offset common to the lap's events; S2T is not recoverable from start and finish, and deployment uses the same anchors. Not assumed harmless: an `--offset-test` shifts both anchors by ±20/±50 ms and measures each method's duration change. Unresolved until quantified; reported as a disagreement either way |
| 2 | Stage 0b failed (E-path canary) and G1 was used to authorise Stage 1 anyway (verified defect, blocking) | **Accepted.** 0b is recorded as FAILED as specified. My treating G1 as authority for the Stage 1 attempt was a process error; that attempt obtained no data (HTTP 401). Stage 1 now stays blocked for two independent reasons. Whether the E-path canary failure is a harness defect (Codex: D's pass cannot validate E's anchor fit) or a method property (mine) is an open disagreement |
| 3 | Canary drops failures from the denominator, omits E-dist; R-perturb never compares trajectories (verified defect) | Fixed: failures count against the canary, E-dist added, rows always emitted; R-perturb now compares C trajectories bit for bit |
| 4 | Padding extent unrecorded; fold cache keyed only by lap keys (verified defect) | Fixed: per-lap padding recorded; fold-cache key hashes calibration telemetry, anchors, team assignment, cleaning mode and config; manifest has a configuration ID. Padding is 4 samples (≈ 1 s), within the 6 s cap |
| 5 | Provider flags sit in predictive eligibility; float 1 ms label check (verified defect, minor) | Label check now integer-ms. Flag placement follows proposal §4.2 (predictive eligibility); §10.1 R-perturb calls them label-availability conditions. The cohort intersection is identical either way; both counts reported |
| 6 | Secondary masks consistent with F0 (disagreement, minor) | Agreed |
| 7 | R-cross edge cases; one exception path for all candidates; R-fail erases all-failed circuits; secondary drops failures (verified defect) | Fixed test-first: global unique-crossing rule, edge coverage, window spanning; per-candidate failures; all-failed circuits recorded; R-fail applied per secondary mask |
| 8 | Cross-fold C and M3 use local ±50 m windows; M3 exclusions and discards; missing comparators; single-session "supported" (verified defect) | Fixed: full R-cross window everywhere; mask-specific exclusions counted; M3 fails if > 5 % draws discarded; missing comparators dropped and counted; overall "supported" needs ≥ 2 sessions |
| 9 | Bootstrap panels can differ across methods; no LOCO sensitivity (verified defect, minor) | Fixed: complete-panel circuit bootstrap; LOCO sensitivity reported |
| 10 | D-res, rank/conditioning, availability table, matched-tuned comparators missing; banded check compares stations only (documentation) | D-res decomposition and (τ, b) design condition numbers now recorded per lap; banded check also compares C and D durations. Availability table written in the report. Matched-tuned comparators **not run**: no candidate is tuned (K0–K1c reuse frozen C), so a tuning advantage does not exist to match; recorded as a deviation |
| 11 | Lag diagnostic sign correct; centred chord, stale samples and boundary discards may bias it (methodological concern) | Added an interval-average estimator on cleaned laps with a wider grid; both estimators reported |
| 12 | E2 design change after a smoke test favours passing (methodological concern) | Accepted as a limitation: E2 results are labelled conditional, and the original all-laps mixed-sign design is now run as a reported stress setting ("G-shift-mixed") |
| 13 | E2 gate can misreport completion (verified defect) | Fixed: all 12 settings × 20 sessions required; empty panels fail; 0 ms excluded from the sign rule; SF-D R-cross inclusion applied in simulation |
| 14 | Baku R-repro diagnosis correct (documentation) | — |
| 15 | Duration rankings physically plausible; no wrap error (disagreement, minor) | Agreed |

## Dataset inventory

See [`dataset-ledger.md`](dataset-ledger.md). Every download is recorded there **before** it happens.

## Final reruns (after Codex cycles 1 and 2)

All Stage 0 computations were rerun twice with the corrected code (after cycle 1, and again after cycle 2). Primary numbers, R-adopt and R-mech are identical across reruns (no failures occurred). Additional checks in the final run: offset test (common start/finish shift ±20/±50 ms) and boundary test (±20 ms before FastF1 slicing; cohort unchanged, K0 change ≤ 0.03 ms). Results: [`report.md`](report.md) §7–8; tables in [`results/`](results/) (`scripts/m06_publish_results.sh`).

| Codex cycle 2 finding | Response |
|---|---|
| 2 padding cap; fold-cache order/teams | Fixed: 6 s cap enforced in the adapter; cache hashes insertion order and fold teams |
| 4 NaN in R-cross; K0 fails with the shift fit | Fixed test-first (`test_crossing_rejects_non_finite_trajectory`, `test_k0_survives_when_anchors_fall_outside_the_trajectory`) |
| 5 M3 exclusion set shared across masks | Fixed (mask-specific sets) |
| 7 rank and unit-dependent condition number | Fixed: scaled columns, numerical rank stored (median condition 85 / 81 under start/finish anchors) |
| 8 H10 on the old estimator | Fixed (interval estimator) |
| 9 E2 recovery completeness | Analysis fixed (all four signed amplitudes required). The simulation-side exception path is unchanged in the running E2 (rerunning would cost ~5 h); its effect is checked from the failed-row count: **0 failed rows of 24,000 per circuit**, so it had no effect |
| 10–12 boundary derivation; offset sensitivity of the margin | Disagreement kept; offset and boundary tests added; G1 reported as offset-sensitive (report §8.3) |
| 13 canary | Agreed outcome: 0b FAILED as specified |
| 14 ledger wording | Fixed |
| 16 G2 boolean with two circuits | Fixed: G2 "not evaluable" below 6 circuits and requires (iv); the stale two-circuit smoke output was deleted |
| 17 missing-data shared failure path | Fixed and rerun |

## Codex cycle 3 (final) findings and responses

Job `task-mwylfaxl-9qntyy`, verdict: "Keep M06 open. Two-circuit development result only. Gate 0b failed, executed E2 is non-diagnostic, and independent validation never started." All E2 per-setting counts and recovery medians reproduced exactly.

| Cycle 3 finding | Classification | Response |
|---|---|---|
| 1, 3, 5, 9 (cycle-2 #2, #5, #8, #17) | Verified fixes | None needed |
| 2 K0 still fails end to end when the shift fit fails (`_cond` on NaN rates) | Verified defect, high | Fixed test-first (`test_k0_scored_end_to_end_when_the_shift_fit_fails`): diagnostics return NaN, never fail a candidate. Real data had 0 failed rows and 0 NaN τ̂, so no published number changes |
| 4 rank tolerance; S2-withheld conditioning | Documentation | Fixed (report §4) |
| 6 E2 recovery can pass on missing affected laps | Verified defect, medium | Fixed in the analysis: 100 unique laps per simulated session and 600 affected rows per signed amplitude required; E2 analysis rerun. The simulation-side M3 exception path is recorded as a limitation (0 failed rows) |
| 7 ledger heading "G1 adoption PASSED" | Documentation | Fixed |
| 8 G2 `<6` check after scoring; three (iv) issues | Verified defect (ordering) / methodological | Ordering fixed (early exit). The (iv) issues are recorded in report §10 and the code; G2 never ran |
| 10 boundary-test scope | Methodological concern | Accepted: conclusion scoped to a uniform ±20 ms shift on these sessions; untested channels listed (report §8.3) |
| 11 E2 sign pooling; verdict for executed design | Methodological concern | Accepted: Baku false positives all +2 m (4/8 vs 0/12); pooled magnitudes still fail (4/40 > 2); verdict stated "for the executed design" |
| 12 E2 power and design meaning | Methodological concern | Accepted; wording in §8.6 |
| 13–19 overstated or stale sentences | Documentation | Fixed: H1/H4/H5/H6/H7/H8/H12 wording, stale driver-cluster CIs, anchor-spacing sentence, band transfer, sector-duration definition, E2 slope ranges (Baku real slope 0.607 is just below the 2 m range 0.63–1.21), checkpoint range 32.7–64.2 ms (1.85–3.63×), reproduction tolerances, lag wording, README headline qualifiers |
| 20 stage verdicts; "not ready to close" | Agreement | §15 kept; recommendation unchanged |

No further Codex cycle is authorised (three used).

## Continuation assignment (27 Nov 2026): "M06 Recovery and Continuation"

Owner instruction (27 Nov 2026): FastF1 authentication renewed; resolve gate 0b, investigate anchor-offset sensitivity and the implementer/reviewer disagreement on interior timing messages, verify FastF1 access, then resume the frozen selection and conditional acquisition rules and the remaining stages. No Codex cycles unless a new material blocking problem needs independent verification. No commits.

**FastF1 access (27 Nov 2026):** `python -m fastf1 auth f1tv --status` → sign-in method password; token valid (expires 2026-12-01); subscription active. The command prints status fields only (checked in `fastf1/__main__.py`); no credential was displayed, read or recorded.

### Pre-registration P1–P3 (written 27 Nov 2026 BEFORE any of the experiments below were run)

**Facts established from source before the experiments** (FastF1 3.9.2 `_api._laps_data_driver`): sector session times are message-arrival timestamps. Each lap end `Time` is the earliest of S3ST, S2ST + S3T and S1ST + S2T + S3T. The laps are then chained through the official `LapTime` in both directions, and S1ST/S2ST/S3ST are lowered to `Time[i−1]` + cumulative sector times where that is earlier. When the official durations are consistent, each candidate equals the true end plus the latency of one message, so S2T cancels algebraically. The anchors then carry the minimum message latency of the linked chain, not the label. Frozen E (proposal §2.1 calls its 1 ms anchors "near-hard"): anchor SD = v·s_anchor (≈ 0.08 m at 80 m/s) against a correction with λ_c = 10⁷.

**P1. Gate 0b: E canary diagnosis (harness defect or method property).**
- *T1 dose-response.* R-canary (all four anchors, target lines included, |e| at S1 and S2) for E-path and E-dist at s_anchor ∈ {1e-3 (frozen), 1e-4, 1e-5} s, all other settings frozen, through the identical `score_lap` canary path, on every cohort lap of both sessions (cached folds).
- *T2 negative control.* At s_anchor = 1e-5 s, both interior anchors are offset by +5 ms before the fit. The canary must then fail (< 50 % of events within 1 ms), which shows it can detect a 5 ms indexing or anchor error in E's path.
- **Decision rule.** "Harness verified for E's anchor path" if, on both sessions and for both variants: at 1e-5 s, ≥ 99 % of events are within 1 ms (the frozen threshold, unchanged); the median |e| does not increase as s_anchor decreases; and T2 fails as required.
  - If verified, then **amendment A1** applies: R-canary's E clause is evaluated on E at s_anchor = 1e-5 s (the "near-hard E" the frozen text names). The frozen-configuration E canary results are kept and reported as a measured method property (anchors honoured only to a stated tolerance). E-path and E-dist remain comparators, scored exactly as before (the primary mask withholds both interior lines, so the canary configuration never enters their scores).
  - Otherwise, gate 0b stays **failed** and the harness is investigated.
  - The original verdict "FAILED as specified" is preserved in every record.

**P2. Anchor-offset sensitivity (predefined framework: common shift of both target anchors, folds fixed, report §8.3).**
- *Grid.* δ ∈ {−60, −55, …, +60} ms for K0, K1b, K1c and D on every cohort lap; δ ∈ {−50, −20, 0, +20, +50} ms also for E-path and E-dist.
- *Report.* RMS by method and δ, rankings, the R-adopt choice and gain per δ, and the δ at which the margin of the chosen candidate over D falls below 5 ms and below 0.
- *Plausible range* P = [−p, +p], with p = max(20 ms, q95 of |Δ_end| rounded up to 5 ms). Δ_end = standard `Time` − line-only `Time` (P3) on cohort laps, pooled over both sessions.
- **Survival criterion.** "K0's (R-adopt's) improvement survives plausible offsets" if R-adopt passes on each session at every δ ∈ P on the 5 ms grid **and** under line-only anchors (P3). Otherwise it does not survive, and G1 adoption is reported as not robust. The oracle (label-fitted) δ that minimises D's RMS is reported as a stress case only.

**P3. Interior-message test (implementer/reviewer disagreement, finding 1).**
- *Line-only anchors.* FastF1's own parser (`_extended_timing_data.__wrapped__`) is re-run on the cached raw `TimingData` stream with every Sector "0" and "1" message removed **before** derivation. Lap boundaries then depend only on finish-line messages and `LapTime` chaining.
- *Rescoring.* The predictive branch is rebuilt end to end (slicing, eligibility, cleaning, anchors), with labels and calibration folds fixed. All six methods are scored with:
  - (V-lo) line-only anchors;
  - (V-lo-c) line-only anchors minus the session median Δ (per-lap content only).
- *Report.* The Δ distribution, its structure within runs, and its correlation with the label and with D's error. Also the per-method RMS and R-adopt under V-lo / V-lo-c against standard.
- **Interpretation rule.**
  - **No material leakage** if, under V-lo-c, no method's RMS changes by more than 2 ms and the R-adopt choice and pass are unchanged. (A method that used label information carried by interior messages would degrade once they are removed.)
  - A change larger than 2 ms is reported as anchor-content dependence, and the held-out claim is limited accordingly.

**P computed (before any offset or rescoring result):** cohort |Δ_end| q95 = 87.1 ms (Suzuka), 55.6 ms (Baku), **63.0 ms pooled → p = 65 ms**. Median |Δ_end| = 0 (54 % / 68 % of cohort laps unchanged). The offset grid was extended to ±65 ms to cover P (E-path and E-dist also at ±65 ms). Note: line-only parsing also loses `LapTime` on slow laps (FastF1 accepts > 150 s lap times only when sectors sum to them), which shortens the LapTime chains; Δ therefore measures interior-message content plus chain breaks.

### P1 result (27 Nov 2026): harness verified; amendment A1 applied; gate 0b PASS (amended)

Source: `outputs/generated/m06/analysis/followup_canary.json` (`scripts/m06_followup.py canary`). All four canary events per lap are on every cohort lap (Suzuka 100 laps, Baku 169 laps); there are no failures.

| Session / variant | s_anchor 1e-3 (frozen): ≤ 1 ms, median, max | 1e-4 | 1e-5 | Control +5 ms at 1e-5 |
|---|---|---|---|---|
| Suzuka E-path | 84.5 %, 0.45, 1.8 ms | 100 %, 0.0046, 0.018 | 100 %, 5e-5, 0.0013 | 0 %, median 5.00 |
| Suzuka E-dist | 67.0 %, 0.75, 4.9 ms | 100 %, 0.0078, 0.051 | 100 %, 9e-5, 0.0013 | 0 %, 5.00 |
| Baku E-path | 98.2 %, 0.25, 4.8 ms | 100 %, 0.0025, 0.049 | 100 %, 3e-5, 0.012 | 0 %, 5.00 |
| Baku E-dist | 53.8 %, 0.92, 11.4 ms | 100 %, 0.0094, 0.12 | 100 %, 1e-4, 0.0023 | 0 %, 5.00 |

- The frozen row reproduces the published canary failure exactly.
- The residual falls about 100× per 10× stiffening, the quadratic scaling of a finite anchor weight against the λ_c = 10⁷ correction.
- The negative control fails as required, so the canary detects a 5 ms anchor error in E's path.

**Diagnosis:** the frozen-E canary failure is a **method property**: its 1 ms anchors, called "near-hard" in proposal §2.1, are honoured only to ≤ 4.8 ms (E-path) and ≤ 11.4 ms (E-dist). It is **not a harness defect**. This settles the Codex cycle-1/2 disagreement: D's pass no longer has to stand in for E, because E's own anchor path is verified directly.

**A1 (post hoc, owner-requested on 27 Nov 2026, decision rule pre-registered above):**
- R-canary's E clause is evaluated on E at s_anchor = 1e-5 s: **PASS**.
- **Gate 0b: FAILED as specified (26 Nov, preserved) → PASS under A1 (27 Nov).**
- Frozen E-path/E-dist remain comparators with unchanged scores. Their finite anchor adherence is reported as a limitation of the published E configuration.

### P2 result (27 Nov 2026): R-adopt NOT robust to the pre-registered offset range at Baku

Source: `analysis/followup_offsets.json`, `followup_offsets_session.csv`. The δ = 0 row reproduces the published RMS values; there are no failures at any δ.
- **Suzuka:** R-adopt passes at every δ in ±65 ms. The choice is K1b for δ ≤ +25 ms and K0 above; the gain ranges from 8.2 to 10.4 ms. D's best δ in the grid (−65 ms) gives D 40.7 ms, against K0 34.9 and K1b 32.5 ms.
- **Baku:** R-adopt **fails at δ = −30 ms** (K0 gain 4.7 ms).
  - K0's margin over D falls below 5 ms for δ < −27.7 ms, and to 0.3 ms at −65 ms (D 55.4 ms, K0 55.1 ms).
  - For δ ≤ −35 ms, K1b is chosen with a gain of exactly 5.0 ms, on the threshold.
  - Positive δ (later target anchors) widens K0's margin to 19.8 ms at +65 ms.
- **Rankings:**
  - Suzuka: E-path < K1b < K0 < D < E-dist < K1c at every δ.
  - Baku: K0 first for δ ≥ −20 ms; K1b first at −50 and −65 ms; D last for δ ≥ 0 ms.
- **Verdict (pre-registered):** the improvement **does not survive** P = ±65 ms. G1 adoption is reported as **not robust**.
- *Interpretation (not a change to the verdict):*
  - Line-only anchors are always later than standard ones. Interior messages can only pull an anchor earlier, which corresponds to the positive-δ direction, where K0's margin grows.
  - The negative-δ failure requires target anchors about 30 ms earlier than the fleet calibration. No data in M06 measure such an offset; it stays an unquantified risk.

### P3 result (27 Nov 2026): pre-registered leakage rule FAILED as written; no evidence of label leakage

Source: `analysis/followup_lineonly.json`.
- **Coverage.** All 269 cohort laps were rescored under all variants, with the cohort unchanged. The rescored standard variant reproduces the published scores exactly (max difference 0.0 ms).
- **Δ_end.** The median is 0 (54 % and 68 % of laps are unchanged), so V-lo-c ≡ V-lo. On every cohort lap Δ_start = Δ_end (a common per-lap shift).
- **RMS change under line-only anchors:**
  - Suzuka: D +0.8, K1b +1.0, E +0.2 / +0.3, K0 0.00 ms. The R-adopt choice flips from K1b (gain 9.4) to K0 (gain 8.7).
  - Baku: D +2.7, K1b +2.8, K0 / K1c / E ≤ 0.01 ms. K0 stays the choice; its gain rises from 9.1 to 11.8 ms.
- **Rule verdict.** Choice changed (Suzuka) and change > 2 ms (Baku), so the rule **fails as written**: "anchor-content dependence" of D and K1b.
- **Additional diagnostics (post hoc, labelled as such):**
  - corr(Δ_end, D's standard error) = −0.02 / −0.06.
  - D's RMS is not lower on laps whose anchor was set by an interior message (Suzuka 43.5 vs 42.3 ms; Baku 65.7 vs 63.5 ms; driver-cluster CIs of the difference [−16.9, 18.2] and [−21.7, 30.8]).
  - Label information leaking through anchors would lower those errors. The data are instead consistent with line-only anchors being later and noisier (finish-line-message latency, plus FastF1's lap-time chain breaking on slow laps).
- **Reading of the disagreement.** No label leakage is detected (algebra, the synthetic FastF1 tests in `tests/validation/test_line_only.py`, and this diagnostic). The held-out errors of the anchor-using methods (D, K1b) depend on the anchor derivation by 0.8–2.8 ms RMS. K0's do not (0.00 ms), and R-adopt passes under line-only anchors on both sessions. This was not independently re-reviewed (no Codex budget), and it is reported as such.

### Gate re-evaluation and acquisition decision (27 Nov 2026, before any download)

- Gate 0b: **PASS (A1)**.
- G1 adoption (frozen R-adopt): **PASS** on both sessions, unchanged; also passes under line-only anchors.
- P2 robustness: **not robust** (Baku, δ ≤ −30 ms). Pre-registered consequence: reported, not blocking.
- G1 mechanism: unchanged (not supported, non-diagnostic).
- **Stage 1 acquisition:**
  - The frozen condition ("G1 adoption passes and owner approval") holds, with owner approval from the assignment §4 / D8 and the 27 Nov instruction. FastF1 authentication is valid.
  - The four F1-frozen sessions (ledger A1–A4) are acquired, using the frozen wet and quality rules and the frozen replacement list only.
- **Added reporting, pre-registered now:** each new session gets the same P2 offset grid and P3 line-only test, reported next to G2. The rules of G2 itself are unchanged.

### Stage 1 sessions and G2 on six circuits (27 Nov 2026)

**Sessions acquired and scored.** All four new sessions are scored into `outputs/generated/m06/sessions_v2/` (`--cross --perturb --check-banded 10`).

| Session | Cohort | Quality gates | R-perturb | Banded check (max station / duration diff) |
|---|---|---|---|---|
| Singapore 2026 | 127 laps, 11 teams | pass | pass | 5.9e-9 m / 4.0e-8 ms |
| Sakhir 2020 | 145, 10 | pass (cadence 0.22 s) | pass | 3.9e-9 m / 2.8e-8 ms |
| Jeddah 2025 | 86, 10 | pass | pass | 9.9e-9 m / 4.7e-8 ms |
| Montréal 2026 | 263, 11 | pass | pass | 5.4e-9 m / 2.5e-8 ms |

Suzuka and Baku were rescored into the same tree, with the new per-method crossing-rate columns. Their scores are **bit-identical** to the published ones (2,500 and 4,225 rows, max difference 0.0).

**G2 (frozen R-G2, nested LOCO) on six circuits: PASS as specified** (`analysis_v2/g2.json`).
- **Fold choice:** K0 in every fold.
- **(i)** Circuit-weighted improvement 11.9 ms, circuit-bootstrap CI [−29.7, −0.19] ms.
- **(ii)** Worst circuit +6.7 % (Marina Bay; limit 10 %).
- **(iii)** Pass.
- **(iv)** Speed-only coverage 0.945, interval score 315 against 363 for the constant band.
- **Per circuit, K0 − D (ms):** Baku −9.1, Jeddah −4.8, Marina Bay +4.8, Montréal −54.9, Sakhir +0.2, Suzuka −7.9.

**Fragility (reported, not a change to the verdict):**
- Montréal's −54.9 ms includes 3 D failures. On those laps the retained anchor lies outside the C time range, so D cannot be built, while K0 needs no target anchor. They are scored with the frozen R-fail penalty.
- Montréal unpenalised (D-success laps only): D 85.5 against K0 58.5 ms. G2 (i) then gives −7.3 ms, CI [−15.8, −0.19], which still passes.
- **Leaving Montréal out, the mean improvement is only 3.4 ms, below the 5 ms threshold.** The other leave-one-out means are 12.5–15.3 ms.
- K0 is not better than D at Marina Bay or Sakhir.

**Next: Stage 2 (F1 §6, pre-specified).** Circuits 5–10 are added after G2, and G2 is re-evaluated on the enlarged pool before any F2 freeze. Their sessions, from FastF1 schedule metadata under the F1 §4 season rule:
- Sochi: 2021 Russian GP Q;
- Paul Ricard: 2022 French GP Q;
- Mexico City: 2026 Mexico City GP Q;
- Las Vegas: 2026 Las Vegas GP Q;
- Portimão: 2021 Portuguese GP Q;
- Albert Park: 2026 Australian GP Q.

### P2/P3 on the six-circuit pool (reported, non-blocking; `analysis_v2/followup_*.json`)

| Session | R-adopt at δ = 0 | δ in P where R-adopt fails | Oracle δ for D (grid) | P3 RMS change, line-only (D / K1b / K0) | P3 rule |
|---|---|---|---|---|---|
| Suzuka 2025 | K1b, +9.4, pass | 0 of 27 | −65 (D 40.7 against K0 34.9) | +0.8 / +1.0 / 0.00 | fail (choice flip) |
| Baku 2026 | K0, +9.1, pass | 1 (−30) | −65 (55.4 against 55.1) | +2.7 / +2.8 / 0.00 | fail |
| Marina Bay 2026 | K1b, −0.8, **fail** | 25 | −65 (63.0 against 76.6) | +0.3 / +0.6 / 0.00 | pass |
| Sakhir 2020 | K1b, +4.1, **fail** | 18 | −65 (30.5 against 45.0) | **+42.1 / +37.8** / 0.00 | fail |
| Jeddah 2025 | K0, +4.8, **fail** | 14 | −65 (55.8 against 54.6) | +1.8 / +0.7 / 0.00 | fail |
| Montréal 2026 | K0, +54.9, pass | 0 | −65 (102.7 against 58.2) | +0.6 / +0.3 / 0.00 | pass |

**Observations:**
- **Systematic, label-fitted pattern (an oracle, not a method).** D's RMS falls monotonically as the target anchors are moved earlier on every circuit, with the minimum at or beyond the −65 ms grid edge. Part of D's deficit therefore behaves like a common target-anchor timing component. Its cause is unidentified; the lag-sign contradiction (H10) is one hypothesis.
- **Sakhir 2020.** Line-only anchors are up to 263 ms later (only 10 % of laps unchanged): finish-line messages lag far more than in 2025–26.
- **No label leakage seen.** On every session, corr(Δ_end, D's standard error) lies in [−0.06, 0.00].

### Stage 2 sessions, and a verified fold-construction defect (27 Nov 2026)

**Sessions.**
- Sochi 2021 Q was wet (92 %), so it was excluded and replaced by Sochi 2020 Q per F1 §4 (ledger B1, B1r).
- All six Stage 2 sessions pass the quality gates, R-perturb and the banded check:

| Session | Cohort laps | Teams |
|---|---|---|
| Sochi 2020 | 80 | 10 |
| Paul Ricard 2022 | 84 | 10 |
| Mexico City 2026 | 134 | 11 |
| Las Vegas 2026 | 215 | 11 |
| Portimão 2021 | 180 | 10 |
| Albert Park 2026 | 163 | 11 |

- Two session runs first crashed after scoring, inside the banded **check** (a candidate failed on a randomly picked check lap). That check-script defect is fixed: solver-dependent failures count as mismatches, failures under both solvers are skipped. Both sessions were rerun.

**Defect (verified; found when G2 on twelve circuits was first computed).** At Albert Park 2026, the Mercedes LOTO fold reference was 35,948.6 m long against 5,242.2 m for every other fold (S1 at 1,025 m against 1,737 m).
- **Cause.** `build_session_reference` seeds from the first calibration lap. Excluding Mercedes made HAD lap 2 the seed, and its raw path is 2.4 % too long. The refit then diverged.
- **Effect.**
  - All 13 Mercedes laps failed R-cross for K0.
  - D "succeeded" with errors of up to −21.8 s.
  - The R-fail penalty (2 × D's largest error) put every method's Melbourne RMS at about 10–12 s.

**Original G2 on twelve circuits (broken fold; kept in `outputs/generated/m06/superseded/aus_broken_fold/`): FAIL.**
- (i) −116.6 ms, CI [−43.4, +414.3]; (ii) worst circuit +16.8 % (Melbourne); (iii) fail; (iv) pass.
- Leave-one-out without Melbourne: mean improvement 27.6 ms.

**Fix (test-first, `tests/validation/test_folds.py`).**
- Seed rule: the first lap in pool order whose raw path length is within 1 % of the pool median (unchanged when the first lap qualifies).
- `FoldError` when any fold's reference length deviates from the median fold length by more than 1 %.

**Verification on all twelve sessions.** The rule changes exactly one seed: Melbourne Mercedes, HAD 2 → HAD 5. Every other session's cached folds are unchanged, and all pass the length check; the largest deviation is Montréal's 0.79 %, inside tolerance. Melbourne's folds were rebuilt, and its session, P2 and P3 were rerun. G2 is recomputed, and both the original and the corrected result are reported.

### Corrected G2 on twelve circuits (27 Nov 2026): PASS as specified

Source: `analysis_v2/g2.json` (fixed folds).

**Gate result.**
- **Fold choice:** K0 in every fold.
- **(i)** Improvement 29.6 ms, CI [−50.3, −11.5] ms.
- **(ii)** Worst circuit +6.7 % (Marina Bay).
- **(iii)** Pass.
- **(iv)** Speed-only coverage 0.948 against 0.950 for the constant band; interval score 356 against 402.
- **Per circuit, K0 − D (ms):** Las Vegas −114.0, Mexico City −68.4, Montréal −54.9, Melbourne −51.8, Paul Ricard −42.2, Baku −9.1, Suzuka −7.9, Jeddah −4.8, Portimão −3.8, Sochi −3.5, Sakhir +0.2, Marina Bay +4.8.
- **Robustness:** K0 is better at 10 of 12 circuits; leave-one-out means range from −21.9 to −32.7 ms; the median is −8.5 ms.

**What drives the margin.**
- Much of it comes from **D failures** under the frozen R-fail rule: Las Vegas 26, Melbourne 8, Montréal 3, Paul Ricard 2, Portimão 1, Mexico City 1. In each, the target anchor lies outside the cleaned telemetry coverage; frozen-frame removal is heavy at Las Vegas (5,476 samples).
- On laps where both methods succeed (`analysis_v2/unpenalised_both_success.csv`), K0 is better by 7.8 ms, CI [−13.2, −2.6], at 9 of 12 circuits.
- **E-path** (a comparator, not a candidate) has a circuit-weighted RMS of 60.1 ms against K0's 61.5, but is much worse at Portimão (95.4) and Las Vegas (83.5).

**P2/P3 on twelve circuits** (`analysis_v2/followup_*.json`).
- **P2:** R-adopt is robust over ±65 ms on 6 of 12 sessions.
  - It fails at δ = 0 at Sakhir, Jeddah, Marina Bay, Sochi and Portimão (session-level R-adopt is not a G2 criterion).
  - D's oracle δ is at the −65 ms grid edge on 9 of 12 sessions (−40 at Portimão, −30 at Las Vegas, −5 at Paul Ricard).
- **P3:** the rule fails on 9 of 12 sessions.
  - Line-only anchors change D by +0.3 to +95.2 ms, and are much worse on 2020–21 feeds: Sochi +38, Sakhir +42, Portimão +95.
  - K0's own errors are unchanged everywhere. Portimão's +52.6 ms in K0's RMS is the R-fail penalty on its one failed lap, which is tied to D's grown maximum error.
  - corr(Δ_end, D's standard error) ∈ [−0.06, +0.13]; no sign of label leakage.

**F2 frozen.** Candidate K0; speed-only band frozen; code hashes recorded.

**Stage 5: BLOCKED (not accessed).** Release condition "all leakage tests pass" is not met as pre-registered (P3), so owner decision R0 is required (F2 §9). No reserved or sealed session was downloaded, opened or inspected.

## Next execution step

Continuation complete (27 Nov 2026).

- **Checks:** `pytest -q` 359 passed; `ruff check .` clean; no broken links; F2 code hashes verified against the working tree.
- **Package:** report, README, results (`results/cross_circuit/`), figures M06-07 and M06-08, decision log and project-instructions status all updated.
- **Stage 5:** blocked on owner decision R0 (F2 §9).
- **Git:** nothing committed. Commit, publication and validation release all need owner approval.

## Final completion assignment (27 Nov 2026): "M06 Final Completion and GitHub Publication"

The owner authorises:
- one narrowly scoped, read-only Codex review of the R0 leakage question;
- validation, if R0 is legitimately resolved;
- a figure gallery and documentation;
- a commit and push to `feat/m06-cross-circuit` (no merge, no PR).

### Pre-registration LC (27 Nov 2026, written BEFORE implementation or any result)

**Why P3 cannot decide leakage.** Removing the interior messages changes the anchors' message **latency**, not only their information content. An anchor-using method therefore changes under P3 even when the label never reaches it. A synthetic regression test will demonstrate this: zero leakage by construction, P3-type change > 0. The P3 failure stays recorded as failed and is reclassified (amendment F2.1) as an **anchor-quality sensitivity analysis**.

**LC, label-counterfactual invariance test** (the leakage test proper; an R-perturb that acts before FastF1's derivation):
- **Counterfactual.** In the raw TimingData stream of every development session, the S1 line crossing of every lap is moved x later, consistently: S1T + x, S2T − x, and the S1 message arrives x later. S3 messages and LapTime are unchanged. Only the S1/S2 split, which is the label, changes; message latencies do not.
- **Settings.** x ∈ {+0.150, −0.150} s.
- **Pass, per session and x.** In the masked predictive branch, `LapStartTime`, `Time` and the provider flags used for eligibility (`IsAccurate`, `Deleted`, `TrackStatus`, pit times) are **bit-identical** for every lap, and so is the predictive-eligibility vector.
- **Validity control (the counterfactual must actually change the label).** The label-branch S2 duration changes by exactly −x (to 1 ms) on ≥ 90 % of label-available laps.
- **Negative control (power).** A deliberately leaky predictive branch, which adds 0.01 × (S2T − median S2T) to `Time`, must fail LC on every session.
- **R0 decision rule.** R0 is resolved ("no label pathway") only if:
  - LC passes on all 12 development sessions with both x;
  - both controls behave as specified;
  - the Codex review identifies no unresolved leakage pathway or defect in LC.
  Otherwise validation stays blocked and M06 is completed as development-only.

### LC result and Codex R0 review (27 Nov 2026)

**LC (as pre-registered):** passes on all 12 development sessions at both x = ±0.150 s.
- The predictive branch is bit-identical: boundaries, flags, eligibility and raw inputs.
- The label control moved 100 % of 3,035 label-available laps by exactly −x.
- The planted leak was detected on every session.
- Outputs: `outputs/generated/m06/lc/*.json`; published in `results/cross_circuit/lc/`.

**Codex R0 review** (job `task-mwz3lf9c-o58wcj`, owner-authorised exception, read-only). Verdict: **"R0: NOT RESOLVED – LC leaves a concrete shared-label-error pathway untested, its controls do not establish scoring-cohort coverage, and fold seeding depends on the held-out team."**

| # | Finding | Classification | Response |
|---|---|---|---|
| 1 | **Shared label-error pathway.** If the provider's S1/S2 durations are wrong (a − e, b + e) while receipt times are fixed, the S1-derived finish candidate moves by e, the scored label becomes b + e, and D consumes the shifted boundaries. LC moves the receipt time consistently, so it cannot see this. | Methodological concern, high | **Accepted.** This is a real gap: interior candidates set the anchor on 24–92 % of cohort laps (P3: share of laps whose anchor changes when interior messages are removed), so the pathway is potentially active. Its effect size is unmeasured. **R0 stays unresolved.** |
| 2–4 | Full provenance map of FastF1 interior influence (lap retention, long-lap acceptance, sector reconstruction, `_align_laps`, `IsAccurate`, `Deleted`, slicing, padding) | Methodological / documentation | Accepted; recorded in report §8.3 |
| 5 | LC pairs S1/S2 updates by a per-driver flag, not by FastF1 lap; re-sorting can cross attribution boundaries | Verified defect (LC) | **Accepted, not fixed:** LC is no longer decision-relevant (R0 is unresolved regardless). Its pass is reported only as evidence for its specific intervention, with this limitation |
| 6 | LC controls: the movement fraction is computed on the label intersection only; a uniform shift cancels in the median-centred planted leak; folds and predictions are not exercised | Verified defect (LC) | Accepted, not fixed (same reason); stated as limitations |
| 7 | P3's cause on real laps is unresolved: chains break; 4 Sochi cohort rows change `LapTime`; signed correlations can hide a pathway; no correlation with the label itself | Disagreement, high | Accepted. P3 is reported as endpoint sensitivity, with its cause unresolved |
| 8 | **The fold-seed median used the whole pool, including the held-out team** | Verified defect, high | **Fixed test-first** (`test_held_out_team_cannot_influence_its_own_fold_seed`). Verified on all 12 sessions: **no fold seed changes**, so every fold and published number is unchanged. `harness.py`'s hash now differs from F2 §8, so any future release needs a re-freeze |
| 9 | Replacing P3 by LC is only an interpretation change; "leakage could only favour D" is unsupported (K0 uses boundary-dependent slicing and projection; the R-fail penalty is tied to D) | Methodological concern, high | **Accepted.** The claim is withdrawn from all documents |

**R0 decision (pre-registered rule):** NOT RESOLVED, because Codex identified an unresolved pathway.
- **Stage 5 stays BLOCKED; no reserved session is accessed.**
- M06 is completed as a **development-only** milestone (owner instruction §3).
- F2 stays frozen and unused. F2.1 was not created. `scripts/m06_validate.py` (refuses without a release record) and `scripts/m06_validation_analyse.py` (dry-run on development data only) are kept for a future release.
- **What would resolve R0 in future work:**
  - a label-error counterfactual (durations ±e with receipt times fixed), measuring how much of a provider label error D's prediction absorbs;
  - or a validation design whose predictor cannot see interior-derived boundaries for any method (with a fair anchor for D);
  - then a fresh independent review.

### Final completion record (27 Nov 2026)

- **Figure gallery:** M06-09 to M06-19 (`scripts/m06_gallery.py`, data from `scripts/m06_figure_data.py`), each inspected visually and corrected for readability and caption accuracy. M06-07 and M06-08 were regenerated on 12 circuits.
- **Documentation:** M06 README (reader entry point and gallery); report §8.8 (R0), §17 (limitations and lessons), §18 (recommendation); main README M06 entries; decision log; the project instructions.
- **Status:** M06 complete as a development-only milestone; validation blocked (R0 not resolved). Commit and push to `feat/m06-cross-circuit` are authorised by the owner (final completion assignment §8); no merge, no PR.
