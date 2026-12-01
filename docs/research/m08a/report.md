# M08A: evidence governance, measurement-integrity remediation and capability qualification

**Amendment to M08, 1 December 2026. Branch `feat/m08a-evidence-governance`, from the M08 head `d180815`.**

M08A is an additive amendment:
- **History kept.** Every M08 result, protocol, threshold and verdict keeps its original definition. The only historical text changed is the review-count wording in the M08 report and its chapter, with a dated erratum appended to the report (§12).
- **New criteria are prospective.** They are versioned:
  - the [evidence governance specification v1.0](../../../engineering/evidence-governance.md);
  - the [prospective evaluation specification v2.0](protocol-v2.md), frozen before the reserve request.

## 0. Status at a glance

| Question | Answer |
|---|---|
| Implementation | the planned components exist, each with the verified scope stated in its section: claim-level governance (`apex.evidence`), target-lap diagnostics (`apex.integrity.target`), fold-cache isolation (`apex.integrity.foldcache`, staged runners, checked R0 wrappers), G2 and G4 supplementary verification, R0 supplementary analysis, v2 failure semantics |
| Software verification | G2 supplementary: **PASS** on Sochi 2020 Q (K0 and D, start/finish), bitwise at the computation boundary. G4 supplementary: **PASS** on Hockenheim 2019 Q and Suzuka 2025 Q (offline default path, `--no-figures`). Fold-cache isolation: adversarial tests pass; every surviving validated-path fold file passes the frozen check. Suite, Ruff and CI in §13 |
| Historical verdicts | unchanged: G2 and G4 **FAIL as written**; T1 and T1c INCONCLUSIVE; T3 full panel NOT EVALUABLE; R0 **NOT RESOLVED** for K0, D, K0-LO and D-LO |
| Measurement qualification | per claim and per use (§5). Target-lap position integrity is now measured, as metadata |
| Research hypothesis acceptance | no new acceptance. The reserve re-evaluation (R1) is **NOT EVALUABLE**: FastF1 failed to load the reserve without signing in, and a later unauthenticated request to a previously acquired session endpoint returned HTTP 401 (§8) |
| Independent validation | **none**. M06's protected panel was never opened |
| Application eligibility | 41 registered claims: 9 supported, 13 conditional, 5 exploratory, 14 prohibited (§5) |

## 1. Baseline verification

I checked the stated M08 baseline against repository evidence before any change:
- **Commits.**
  - `feat/m08-timing-integrity` and its remote are at `d180815ae748852eabd44e0a5e632ac6290b1520`.
  - The protocol freeze is commit `0b4baab`, and the frozen protocol's SHA-256 is `b6c59da5be25…`. It matches both `protocol.sha256` and the file at `0b4baab`.
  - The published `main` is at `a20fe46` and is unchanged by this amendment.
- **Frozen code.** Every frozen method file listed in M08's `protocol.sha256` still matches its hash, including `m06_session.py`, `harness.py`, `catalogue.py` and the alignment code. The four M08 scripts that differ are the A1–A3 amendments already recorded at `d180815`.
- **Verdicts.** The M08 verdicts and the closure status (not confirmed at the last review) match the published report.

## 2. Governance architecture

The [specification](../../../engineering/evidence-governance.md) separates four dimensions: software verification, measurement qualification, research inference and application eligibility.
- **Machinery.**
  - A typed evidence contract;
  - use-specific measurement checks;
  - a 25-node provenance graph;
  - 12 concerns;
  - six eligibility rules (R1–R6);
  - an eight-rule communication contract (C1–C8).
- **Locality.** Restriction is dependency-local. An open concern restricts only claims that reach it through their dependencies, and the path is reported.
- **Guard.** The registry's eligibilities are reviewed values that a test recomputes.

## 3. Regression remediation (G2 and G4)

### 3.1 G2: where the 2.8 × 10⁻¹⁴ ms came from

M08 reported that its prospective runner reproduced M06's published Sochi 2020 scores to within 2.8 × 10⁻¹⁴ ms, not exactly. I located the boundary ([verification.json](results/g2/verification.json); `scripts/m08a_g2_verify.py`).

| Check | Result |
|---|---|
| M08 runner against M06's **original** run output | the complete roster (160 rows: 80 laps × K0 and D, unique keys, equal key sets): 480 of 480 values bitwise identical, every row text-identical |
| M08A staged runner against the same | 480 of 480 bitwise identical |
| M06 **published** copy against the original | 104 of 480 values differ, by at most 2.8 × 10⁻¹⁴ ms (up to 15 ULP on values near zero); no nonfinite mismatch |
| Replay of M06's publication step (**the root cause**) | `scripts/m06_publish_results.sh` line 36 reads the original with pandas' default (fast, not correctly rounded) float parser and writes it again. Replaying it reproduces the published file line for line (801 lines) |
| Materiality bound (supplementary) | the published-to-original differences lie far below 1000 × 4 × u × T_max = 2.3 × 10⁻⁹ ms (u = 2⁻⁵³; T_max = 5,185.9 s, the largest operand among the official event times and predicted crossings). The bound concerns arithmetic roundoff; the observed discrepancy was at most 2.8 × 10⁻¹⁴ ms, and the replay above is what explains it |
| Recomputation | e_dur equals e_s2 − e_s1 exactly on all 160 rows |
| Fold rebuild in a fresh process | 1 of 23,340 reference points differs, by 7.1 × 10⁻¹⁵ m (1 ULP), with no effect on any score |

**Disposition.**
- **The cause.** The discrepancy is a serialization artefact of M06's publication step, not a computation difference.
- **The frozen G2 verdict stands:** FAIL as written, because the published scores are not reproduced exactly.
- **Supplementary verification: PASS**, for Sochi 2020 Q, K0 and D, start/finish scores. Bitwise at the computation boundary; at the serialization boundary the difference is reproduced exactly by the publication replay.
- **Practice from now on.** Read numerical CSVs with `float_precision="round_trip"`. The M08A scripts that compare or score values (`m08a_g2_verify.py`, `m08a_target_laps.py`, `m08a_reserve_analyse.py`) do.

### 3.2 G4: four properties instead of one

I re-ran the M07 default path (no screen, offline, same cache, `--no-figures`) for Hockenheim 2019 and Suzuka 2025. There was one run at the M07 head `a20fe46` and two at the M08 head `d180815`, each in a clean worktree ([summary.json](results/g4/summary.json); `scripts/m08a_g4_verify.py`).

| Property | Result |
|---|---|
| Literal byte identity of every file (the frozen G4 wording) | **not met**: 20 of 22 and 78 of 80 files identical. `session.json` differs only in `session.runtime_s`; `manifest.json` only in `generated_utc`, `git.commit` and the hash of `session.json` |
| Scientific payload identity | **met**, M07 head against M08 head, both sessions |
| Serialized schema (CSV headers, JSON key structure) | **met** |
| Provenance correctness | **met**: each manifest names its producing commit and records `dirty: false`; its library versions equal the environment's; the SHA-256 and size of every output and of every listed FastF1 input (ten per session) match the files. The completeness of the input list itself is not independently checked |
| Repeat reproducibility (two runs, same commit) | **met**: payload identical, with the same two metadata-only differences |

**Disposition.**
- **The frozen G4 verdict stands:** FAIL as written. No reproduced run can satisfy it while run records embed their runtime.
- **Supplementary verification: PASS.** The offline default path with `--no-figures` reproduced the scientific payload and serialized schema on Hockenheim 2019 Q and Suzuka 2025 Q. Figures and other sessions were not re-run.
- **Separate finding.** Of the 79 files in the published Suzuka run snapshot (`docs/research/m07/runs/suzuka-2025`, commit `425ee82`), 23 match the re-runs, 31 differ and 25 (figures and the runtime manifest) were not produced by `--no-figures` runs. The 31 differ from the final M07 head too: the snapshot predates M07's final corrections, so this is documentation drift inside M07, not an M08 effect.

## 4. Fold-cache isolation

**Trigger (from M08 A3).** The frozen preparation `scripts/m06_session.prepare` writes the folds it builds to `<out>/folds_<pool_id>.pkl` and later loads any file of that name. Under M08 A1 the prospective runner patches the builder to return unchecked diagnostic folds after a `FoldError`. Those were written to the validated path and renamed afterwards.

**Reachability.** The M08 R0 runner, pointed at the prospective folder (`--std-root`), loads fold files through the same unpatched preparation. Contamination needed four conditions together:
1. a `FoldError`;
2. the patched M08 runner;
3. a reader of the same folder during the window, or after a crash before the rename;
4. the same pool identity.

The M08 completion-record guard skipped folders holding a stale `fold_checks.json`, and it built its path from the command line.

**Remedy, at the namespace boundary; the frozen code is unchanged.** `apex.integrity.foldcache` with `scripts/m08a_prospective.py`, and `scripts/m08a_r0_common.py` behind both R0 wrappers (`m08a_r0_reserve.py`, `m08a_r0_rerun.py`):
- the frozen preparation writes only into a process-unique staging folder that no consumer reads;
- the staging folder is seeded only with fold files carrying a matching SHA-256 verification record or, for legacy M06 caches without records, passing the frozen M06 consistency rule on load;
- publication and verified seeding (`seed_verified`) hold a per-folder lock; checked seeding (`seed_checked`) copies without the lock and judges only its private copy: a thread lock within a process, and across processes an operating-system byte-range lock on a persistent lock file, which the system releases if its holder dies. Concurrent publishers cannot pair one payload with another's record. A failed replace removes its temporary file and leaves at most a payload that fails its hash check (read as unverified);
- seeding judges the staged bytes, not the source path;
- diagnostic folds go only to `diagnostic/*.unchecked.pkl`;
- the output folder is named from the preparation's own session tag;
- the A1 builder patch is removed and the failure status reset after every preparation.

**A bypass found by the review, then narrowed.** The frozen R0 runner copies fold files from its M06 source folder into its `--std-root` without checking them. The first version of the M08A wrappers seeded a verified folder and then let that copy run. The wrappers now:
- refuse a caller-supplied `--std-root`;
- point the runner's copy at an empty folder created inside each run's private stage;
- judge the staged bytes the frozen loader will read, and keep a file only if they match a verification record. M06's own caches carry no record, so they are not seeded, and the frozen builder rebuilds those folds. The frozen copy loop itself still exists inside the frozen runner; the wrappers make it find nothing.

The 12 development re-runs (§7.2) were made before these fixes, from a shared standard-fold root. Their standard folds came from M06's own runs, which never used the A1 patch, and every surviving one passes the frozen check in the audit below.

The adversarial tests (`tests/integrity/test_foldcache.py`, 19 tests) cover:
- a concurrent reader polling the validated path during a diagnostic build;
- four publishers interleaving on one folder;
- a crash after the folds are written, and a replace that fails as a held-open Windows file does;
- malformed, tampered, unrecorded and vanishing files;
- stale completion records and a mismatched command-line event name;
- the builder patch and failure status after a preparation;
- the R0 wrappers' checked seeding and their refusal of `--std-root`.

**Equivalence.** The staged runner's Sochi 2020 dry run is byte-identical to the M08 dry run in `scores.csv`, `screened_folds.csv`, `line_only_boundaries.csv`, `position_survey.csv`, `cohort.csv` and `gates.json`. Its fold pool identity (`68b9f9afafb1`) equals M06's.

**Impact audit** ([summary.json](results/foldcache/summary.json)):
- **Coverage.** 62 fold files across the M06, M08 and M08A scratch roots: 61 at validated paths and 1 quarantined (COTA's diagnostic folds).
- **Result.** All 61 surviving validated-path files pass the frozen fold-length check, none matches the surviving quarantined file, and none is unreadable or empty. Historical fold reads were not recorded, so this is a snapshot of the files that exist, not a log of what each completed run read.

**Residual risk.** The M08 runners themselves are unchanged, because they are historical records. A new run must use the M08A runners. The legacy runners still carry the window, and the risk register records that.

## 5. Claim qualification

The [registry](evidence/registry.json) holds 41 claims from M01 to M08A ([claims.csv](results/claims/claims.csv), [dependency matrix](results/claims/dependency_matrix.csv)).

[![Claims against concerns](figures/m08a_04_claim_matrix.png)](figures/m08a_04_claim_matrix.png)

**The 12 concerns:**

| Concern | Status | Affects | Ceiling |
|---|---|---|---|
| C-R0 provider label pathway | open | sector labels, held-out scoring (comparisons, predictive, temporal) | conditional |
| C-D-BOUNDARY D responds to re-derived boundaries | open (Portimão, Paul Ricard) | method D (comparisons) | exploratory |
| C-K0-OFFSET K0 advantage not robust to clock offsets | open | method K0 (comparisons) | exploratory |
| C-HOCK-REF Hockenheim reference corrupted | mitigated by the opt-in screen | circuit reference (2019 German GP) | prohibited, conditional when screened |
| C-TARGET-POS displaced target-lap position | open (Hockenheim 2019, COTA 2018) | registration | exploratory, relieved by the lap's own integrity check |
| C-FROZEN-FRAMES frozen car-feed frames | mitigated by M05 cleaning | car feed | exploratory, relieved by the continuity check |
| C-LOCAL-TIMING corner-level time unresolved | open | zone time | exploratory |
| C-EMPIRICAL-40 unexplained ~40 ms term | open | registration (predictive) | conditional |
| C-FOLD-CACHE M08 A3 window | mitigated (§4) | fold cache | conditional, relieved by the audit |
| C-BAND-CALIBRATION band calibrated on average | open | F2 band | conditional |
| C-REG-DRIVER driver-specific registration | mitigated by multi-method agreement | event locations | exploratory |
| C-SINGLE-SESSION one session does not generalise | open | station reads, event locations (comparisons) | conditional |

**Selected outcomes:**
- **Supported:**
  - the official pole gap and tie decisions;
  - cleaned speed traces and gear observations;
  - Baku battle A's minimum speeds under the bracket rule;
  - COTA's screened fold lengths;
  - the G2 and G4 reproduction records.
- **Conditional:**
  - M05's repeated speed differences, which are single-session and reached by C-R0 through lap eligibility;
  - per-circuit K0 accuracy;
  - T2;
  - K0's pooled absorption;
  - Hockenheim battle A with the screen;
  - the M08A diagnostics.
- **Exploratory:**
  - M06's K0-beats-D result (D's boundary response and K0's offset sensitivity both reach it);
  - M02b's D-beats-E-path result, which predates frozen-frame cleaning;
  - P5;
  - T3 on the full panel;
  - the reserve R1.
- **Prohibited:**
  - M07's benchmark claim and its zone-time "where the lap was won" claims;
  - M04's Z3 advantage;
  - the withdrawn M05 T11–T12 reversal;
  - every causal statement;
  - T1's winner;
  - R0 "resolved";
  - COTA timing "corrected";
  - Hockenheim from the unscreened reference;
  - battle B event locations.

## 6. Target-lap position integrity and COTA 2018

### 6.1 Method

`apex.integrity.target` measures each lap's own position integrity, separately from reference construction. It is non-destructive: it returns metadata and changes no eligibility.
- **Label-free diagnostics:**
  - anchor deviation at the official start and finish, against the median of the **other** laps (leave-one-out);
  - M08's frozen kinematic drift;
  - consensus support;
  - a new **feed lag**: the time shift that maximises the correlation between the position-implied mean speed and the car's mean speed over 1 s windows. A constant time displacement keeps the stream kinematically consistent, so the drift test cannot see it, but the lag estimate does (synthetic test).
- **Evaluation-only truth.** The lap's position at the official S1 and S2 times, against the other laps. It reads interior labels, so it is never used to exclude a lap; doing so would open a new label pathway.

### 6.2 False flags against an interior-line proxy

All M07-eligible laps in the 20 selected development sessions were assessed, 2,948 in all ([confusion.csv](results/target_laps/confusion.csv), [per_session.csv](results/target_laps/per_session.csv)). No lap was prefiltered by these flags or by any screen outcome. The population is still conditioned on M05 cleaning and M07 eligibility, and the leave-one-out comparisons share each session's baseline.

| Diagnostic | False-flag rate (truth clean) | Sensitivity (truth displaced, 17 laps) |
|---|---|---|
| anchor | 0.6 % [0.4, 1.0] | 5 / 17 |
| kinematic | 1.0 % [0.7, 1.4] | 14 / 17 |
| consensus | 0.0 % | 0 / 17 |
| feed lag | 1.0 % [0.7, 1.4] | 16 / 17 |
| **any flag** | **1.6 % [1.2, 2.2]** | **16 / 17** |

Intervals are Wilson intervals. Laps share sessions and drivers, so they are descriptive, not clustered.
- **Where the displaced laps are.** All 17 are at Hockenheim 2019, so the sensitivity describes one circuit and is not a cross-circuit estimate.
- **Where the flags are.** 14 of the 20 sessions have no flag at all. Of the 48 false flags, 35 are at Hockenheim; the other 13 are in five 2026 sessions (Australia, Azerbaijan, Canada, Mexico City, Singapore) with 1 to 7 laps each.
- **Session offset.** Real sessions show a session-level feed lag of +0.15 to +0.23 s. Hockenheim (−0.43 s) and COTA (−0.33 s) are offset as whole sessions.

**The truth is itself imperfect.** It misses a fault that leaves the stream correct at both interior lines, and the Hockenheim start-line pattern is exactly such a fault. These rates therefore describe agreement with an interior-line truth, not absolute error rates.

### 6.3 Prediction consequences

On 2,433 scored development and prospective laps, K0's error at each withheld line tracks the error implied by where the position stream places the car at the official line time, −along/v ([consequences.csv](results/target_laps/consequences.csv); [M08A-01](figures/m08a_01_line_displacement.png)).
- **S1:** r = 0.92, residual RMS 28.8 ms, against an error RMS of 65.0 ms.
- **S2:** r = 0.91, residual RMS 29.7 ms.

This holds on laps whose displacement is below the 50 m truth threshold.

**What this does and does not show.** The two quantities share their inputs: the official line time and the position feed. For a crossing that K0 locates from position, converting the position at the official time into time by dividing by speed approximates the very discrepancy K0 is scored on. This is therefore a **consistency check on shared inputs**, not independent evidence. The association is strong (r ≈ 0.92), and the residual RMS is about 29 ms against an error RMS of about 63 ms. It does not identify which record is displaced, and it does not explain the ~40 ms term (registered as an untested, prohibited causal claim).

[![Line displacement against K0 error](figures/m08a_01_line_displacement.png)](figures/m08a_01_line_displacement.png)

### 6.4 COTA 2018

COTA 2018 is a previously exposed session, analysed post hoc ([cota_laps.csv](results/target_laps/cota_laps.csv); [M08A-02](figures/m08a_02_cota_target_laps.png)).
- **Where the error sits.** With M08's screened folds, K0's duration RMS is **74 ms on the 84 laps** whose position at S1 and S2 lies at or below the 50 m proxy threshold. It is **4,190 ms on the 13 laps** above it.
- **Where the largest errors sit.** After reference screening, the largest COTA errors were concentrated on the laps with large position-versus-official-line disagreement; the conditional RMS on the other 84 laps is 74 ms. A repaired reference does not correct target-lap timing.
- **The 13 laps.** Their errors follow the displacement-implied error (S1 r = 0.97, slope 0.94), which is the shared-input consistency of §6.3, not an independent explanation.
- **Label-free flags on COTA.** They catch 10 of the 13 displaced laps. They also flag 34 of the 84 laps that are clean by the proxy (40 %); none of those 34 carries the feed-lag flag, so they come from the anchor and kinematic checks. Why those checks fire on them is not established.
- **Not an acceptable screen as it stands.** TL-1 (protocol v2 §5) defines the frozen evaluation such a policy would need, and it is not evaluable on current data.

[![COTA target laps](figures/m08a_02_cota_target_laps.png)](figures/m08a_02_cota_target_laps.png)

## 7. R0 supplementary investigation

The frozen M08 R0 verdict, **NOT RESOLVED** for K0, D, K0-LO and D-LO, is unchanged. What follows is new evidence.

### 7.1 Source audit: pathways M08 had not isolated

`tests/integrity/test_fastf1_pathways_m08a.py` (22 executed tests) forces FastF1 3.9.2's own parser through the routes M08's audit left open. Rows are numbered as in [M08 report §6.1](../m08/report.md#61-where-a-label-can-travel-the-source-audit). The no-change checks compare values and missingness in the tested output columns, and the late-write checks compare the keyed lap numbers.

| Row | Pathway | Executed result |
|---|---|---|
| 23 | S1, S2 or S3 receipt-time change alone | no boundary, label or LapTime moves, whenever the forward chain (previous end + sector values) is earlier than the receipt, as it is with positive latency |
| 23 | an S2 write arriving after the lap's finish message | within about 5 s of the finish (the parser's previous-lap window) it stays with its lap; **beyond the window it is lost: the lap's S2 time and its label become unavailable** (a selection pathway) |
| 24 | S3T value error | negative error, when the S2 + S3T candidate wins: **the ends of three consecutive laps move by e, and no S1–S2 label moves**. Positive error: the sector sum breaks, LapTime is dropped, interior times fall back to receipts, and **the S1–S2 label moves by the receipt-latency difference (−0.10 s or +0.25 s)** |
| 25 | missing S2 write | not imputed, because the imputation branch needs equality with the previous lap; the label becomes unavailable |
| 25 | repeated S2 write with a changed value | the last value wins, LapTime is dropped, and **the label moves by 0.40 or 0.75 s**, far more than the 50 ms value change |
| 27 | multi-lap chaining | a label error on the last lap moves the ends of the two preceding laps |
| 22 | R-fail scoring | the penalty is twice the largest \|e\| of D on the circuit's retained laps. A label error changes every failed lap's penalty, for every method, by twice the change of that maximum: by twice the error when the largest lap's own label moves, by twice (new maximum − old maximum) when another lap becomes the maximum, and not at all when the maximum is unchanged |

**Still not isolated:**
- row 12, deletion propagation through `_set_laps_deleted_from_rcm`, which needs a full Session;
- row 26, `_align_laps` GapToLeader offsets and red-flag or pit-out start overrides, which need several drivers;
- successful same-value imputation, the terminal-lap and PitInTime fallbacks, pseudo-outlap removal and renumbering.

The audit is therefore still **not shown to be complete**, and R0 condition (a) remains unmet.

### 7.2 Development re-runs with the A2 runner

I re-ran consistent mode on M06's 12 development circuits with the unchanged A2 runner, into a separate root (`scripts/m08a_r0_rerun.py`).
- **Reproduction** ([reproduction.csv](results/r0/reproduction.csv)). For every gated method:
  - the pre-A2 predictions are reproduced **bitwise** in `std` and `cf_target` (1,746 of 1,746 per method);
  - they agree to ≤ 9.1 × 10⁻¹⁰ ms in `cf_full`, the rebuilt folds;
  - D-leak differs by design, because A2 recentred it.

  This closes M08's open item on seed and pool turnover in the pre-A2 runs.
- **Pool turnover.** No calibration lap left or joined the pool in any session ([pool_turnover.json](results/r0/pool_turnover.json)).
- **Calibration-only condition, now on all 12 development circuits** ([pooled_dev_a2.csv](results/r0/pooled_dev_a2.csv)):

| Method | cf_target β | cf_calib β | cf_full β |
|---|---|---|---|
| K0 | 0.000 [0.000, 0.000] | −0.008 [−0.014, −0.003] | −0.008 [−0.014, −0.003] |
| D | −0.005 [−0.037, +0.041] | −0.008 [−0.012, −0.006] | −0.013 [−0.047, +0.032] |
| K0-LO | 0 | −0.008 [−0.014, −0.003] | −0.008 [−0.014, −0.003] |
| D-LO | 0 | −0.008 [−0.012, −0.006] | −0.008 [−0.012, −0.006] |
| controls | D-all 1.000; D-leak 0.414 [0.238, 0.615]; planted +0.05 detected | | |

K0's target-only slope is close to zero (−2.6 × 10⁻⁶), with changes up to 0.21 ms; calibration accounts for nearly all of its pooled linear response. K0-LO and D-LO have exactly zero target-only change in these runs.

### 7.3 Conditional absorption and D at Portimão and Paul Ricard

Results by circuit, sign and size are in [conditional.csv](results/r0/conditional.csv), [sign_slopes.csv](results/r0/sign_slopes.csv), [d_decomposition.csv](results/r0/d_decomposition.csv) and [boundary_moves.csv](results/r0/boundary_moves.csv).
- **The derived boundaries do move.** FastF1's re-derivation from the counterfactual stream moves the lap start on 41 to 80 % of paired laps, and the end similarly.
  - **K0's target-lap duration barely moves**: it changes by more than 0.001 ms on 213 of 1,742 laps (5.5–25.1 % by circuit), by at most 0.21 ms, with a target-only slope of −2.6 × 10⁻⁶.
  - **D's moves on 43–82 % of laps.**
- **D's target-only slope is larger in magnitude than its calibration-only slope** on both circuits. On common complete cases (laps with all three conditions):
  - Portimão: β_target +0.176, β_calib −0.004, β_full +0.172;
  - Paul Ricard: β_target −0.147, β_calib −0.023, β_full −0.170.

  The fitted linear interaction slopes (of each lap's own difference full − target − calibration on the error) are close to zero on both circuits; the per-lap interaction residual has an RMS of 0.14 ms at Portimão and 0.46 ms at Paul Ricard.
- **The response is not proportional** ([M08A-03](figures/m08a_03_d_response.png)).
  - In the **target-only** condition, D's mean duration change at Portimão is **negative at every error level**: −88 ms at e = −150 and −22 ms at e = +150. At Paul Ricard it is **positive at every level**. Full-pipeline means differ, for example −3.9 ms at Paul Ricard at e = +50.
  - Split by sign, the **full-pipeline** slopes through the origin are +0.50 for negative errors and −0.13 for positive at Portimão, and the mirror image at Paul Ricard (−0.44 and +0.08).
  - A single linear β therefore misrepresents D's response on these circuits. The pooled slopes (K0 −0.008, D −0.013 in the full pipeline) are linear and panel-specific summaries. Individual changes reach 90 ms for K0 and 423 ms for D, and opposing per-circuit responses can cancel in a pooled slope.
- **Per fold** (held-out team), Portimão's full-pipeline slope ranges from −0.04 to +0.57. The response is concentrated in some teams' laps, consistent with lap-specific candidate selection in FastF1's boundary derivation.
- **The M06 contrast** RMS(K0) − RMS(D) changes per circuit by −6.9 to +11.7 ms in cf_target, −7.4 to +4.7 ms in cf_calib, and −5.2 to +12.7 ms in cf_full ([contrast.csv](results/r0/contrast.csv)). This measures **sensitivity**. It does **not** show that M06's contrast was contaminated, because how often provider label errors occur is unknown.

[![D response by error level](figures/m08a_03_d_response.png)](figures/m08a_03_d_response.png)

### 7.4 Residual uncertainty and verdict

**What has been established:**
- **K0's target-lap response to consistent label errors is negligible** (slope −2.6 × 10⁻⁶, changes up to 0.21 ms). Its calibration response is small and inside ±0.05 on every circuit.
- **D carries a real, circuit-specific, sign-asymmetric dependence** on FastF1's label-derived boundaries.
- **New label-reaching routes** exist through S3 values and repeated writes. They act through LapTime nulling and the receipt-time fallback, and are executed in fixtures. Their real-world frequency is unmeasured.

**What remains:**
- the routes of §7.1 that are still not isolated;
- the frequency of provider label errors;
- COTA 2018, which is still untestable, so condition (c) is not evaluable;
- no independent review finding no unresolved pathway.

**R0 remains NOT RESOLVED.** No subsequent assessment rewrites the frozen M08 decision.

## 8. Prospective specification v2 and the reserve

[Protocol v2.0](protocol-v2.md) was frozen with code hashes ([protocol-v2.sha256](protocol-v2.sha256)) before the reserve request. It defines:
- pipeline failure, method failure, reliability and conditional accuracy;
- unconditional and conditional coverage;
- paired-comparison eligibility;
- target-lap integrity as metadata only.

**Applied retrospectively to the six exposed M08 sessions** ([semantics.csv](results/prospective_v2/semantics.csv), [coverage.csv](results/prospective_v2/coverage.csv)). These are descriptive, previously exposed data.
- **K0 reliability.** 1.00 on Losail, Miami, Nürburgring, Imola and Istanbul; 0 at COTA, a pipeline failure. The mean over six is 0.83.
- **Coverage.** Conditional coverage is 0.955 over the five successful circuits; unconditional coverage is 0.796 over six. These are the two readings M08 A3 reported, now named.
- **Istanbul and D.** D's reliability there is 0.993. Its conditional RMS (41.4 ms) and R-fail RMS (59.6 ms) differ because of one failed lap. Under v2 that is a reliability difference, not an accuracy one.

**The reserve.** Selected by M08's frozen rule: the 2023 Spanish Grand Prix qualifying, Barcelona 2023 layout. Its unopened status was verified, and its ledger row was written before any request.
- **What happened.** The unauthenticated reserve load on 1 December 2026 at 17:22 UTC **failed**: FastF1 reported that it could not sign in and loaded no session data. A subsequent request to a previously acquired session endpoint (2020 Russian GP Q, downloaded by M08 on 30 November) was also answered with **HTTP 401**. When the provider changed its access policy is not established.
- **Ledger at the freeze.** The ledger as it stood when protocol v2 was frozen is preserved byte for byte as [`dataset-ledger.freeze.md`](dataset-ledger.freeze.md); its SHA-256 equals the one recorded in `protocol-v2.sha256`.
- **No credentials.** No credentials were used.
- **No replacement.** Under v2 §2, none was attempted.
- **What was retrieved.** Only the jolpica qualifying classification of 2023 round 7 (FastF1's results fallback). I did not examine it, and it is disclosed in the [ledger](dataset-ledger.md). No timing, lap, car, position or race-control data was obtained.

**R1 (replication of the corrected T3): NOT EVALUABLE.** M08 §10's reserve re-evaluation therefore remains outstanding, now for a reason outside the project: data access.

## 9. M09 capability readiness

The following table states what the planned advanced corner analysis may do with today's evidence.

| Operation | Eligibility today | Requirements |
|---|---|---|
| Entry speed (speed at a braking-zone station) | **supported** per lap | car-feed continuity, reference integrity (screen where flagged) and registration agreement |
| Braking behaviour: brake-onset **location** | **conditional** | the target lap's own position integrity must pass (`apex.integrity.target`); multi-method agreement within the registration spread (10–23 m at slow corners, M04); brake is binary status, not pressure |
| Minimum-speed value | **supported** per lap | the M07 bracket rule (≤ 0.6 s, nothing removed) |
| Minimum-speed comparison between drivers | **conditional** | single-session scope stated; laps share runs and tyres; no cause |
| Throttle reapplication point and exit speed | exit speed **supported** at a station; reapplication **location conditional** | throttle is a percentage, not torque; the location needs target-lap integrity and method agreement |
| Downstream straight speed retention | **supported** per lap; **conditional** as a comparison | M05 T16 shows the form: repeated on every lap, one session |
| Spatially aligned comparative descriptors | **conditional** | station basis in reference metres with uncertainty; never presented as precisely located when methods disagree |
| Corner-level timing estimates | **prohibited as findings** | allowed only as labelled, unresolved model outputs in research documents, until resolving power passes (C-LOCAL-TIMING; no zone currently passes) |

M09 can therefore proceed on **observed and derived telemetry descriptors** with per-lap integrity metadata. It cannot present corner-level time gains.

## 10. Race Radio evidence-consumption requirements

The contract is in [specification §8](../../../engineering/evidence-governance.md#8-evidence-to-communication-contract-downstream-read-only-consumers) and `apex.evidence.communication`.
- **Read-only.** The consumer reads registered claims; it never computes a quantity.
- **Suppression by default.** Only supported or conditional claims pass, with their conditions.
- **Precision and form.** Precision is set by the uncertainty, and temporal advantages are given as intervals only.
- **Provenance and timing.** Provenance is mandatory, and playback is anchored to the claim's time basis.
- **Hindsight.** Claims that need hindsight are labelled or delayed.
- **What may be voiced today.** Of the 41 claims, the communication rules permit only supported or conditional, non-causal, non-predictive claims with full provenance (`downstream_callout` in [claims.csv](results/claims/claims.csv)).
- **Scope.** This amendment implements no speech, audio, conversational or interface component.

## 11. Residual risk register

| # | Risk | Status | Consequence and handling |
|---|---|---|---|
| 1 | R0 provider-label pathway | NOT RESOLVED | timing and comparison claims at most conditional; rows 12, 26 and renumbering not isolated; error frequency unknown |
| 2 | D's boundary dependence (Portimão, Paul Ricard) | open | K0-against-D comparisons exploratory |
| 3 | Provider access (HTTP 401) | **new, external** | an unauthenticated load of the reserve failed, and a later unauthenticated request to a previously acquired session endpoint returned HTTP 401; new acquisitions may need authenticated access, which is a decision outside this amendment; the reserve re-evaluation is outstanding; cached data still reproduces every result |
| 4 | Reserve classification cached | disclosed | a future use of the 2023 Spanish GP must disclose the exposure |
| 5 | Target-lap faults | open | the diagnostics miss 3 of 13 displaced COTA laps and flag 40 % of COTA's clean laps; TL-1 undecided; position-dependent claims need the lap's own check |
| 6 | Position-against-official displacement dominates K0 per-line error | open, association | the ~40 ms term stays unexplained; causal claims prohibited |
| 7 | Legacy M08 runners still carry the fold-cache window; the frozen R0 runner copies M06 folds unchecked | mitigated | use the M08A runners and the checked R0 wrappers; the audit of surviving files is clean, but historical reads were not recorded |
| 8 | G2 and G4 literal verdicts | FAIL as written (historical) | supplementary verification passed |
| 9 | Fold rebuild not bitwise (1 ULP at 1 of 23,340 points) | minor | scores bitwise; the source of the floating-point nondeterminism is not identified |
| 10 | v2 failure semantics have only retrospective application | open | needs an unopened circuit |
| 11 | Published M07 Suzuka snapshot predates final M07 code | documentation drift | noted; payload identity was verified against the M07 head instead |
| 12 | Findings of the independent review | see §12 | |

## 12. Independent review

An independent, read-only technical review examined the code, statistics, tables and claims, and recomputed the key numbers from the files.

**Round 1: closure not confirmed, with 17 findings.** The reviewer reproduced:
- the G2 boundary and the publication replay;
- the G4 byte counts;
- the target-lap confusion table and the COTA split;
- the D slopes;
- the 0.955 and 0.796 coverages;
- the registry totals.

The amendment adds regression tests for the review's findings (`tests/evidence/test_evidence_review1.py`, `tests/integrity/test_foldcache.py`, `tests/integrity/test_m08a_reserve.py`, `tests/integrity/test_fastf1_pathways_m08a.py`). The table records the changes.

| # | Class, severity | Finding | Disposition |
|---|---|---|---|
| 1 | documentation, low | the erratum asserted that every round named the open routes | reworded to what the record shows (three rounds; routes identified across them) |
| 2 | defect, medium | the G2 verifier could certify an incomplete comparison | outer join, unique keys, the full 160-row roster required; nonfinite mismatches can never be "within tolerance" |
| 3 | concern, medium | the arithmetic bound was presented as the serialization explanation | the replay is the explanation; the bound is a materiality check, with T_max over all operands |
| 4 | defect, medium | G4 provenance checks narrower than claimed | input sizes, explicit `dirty: false` and runtime versions now checked; only the commit is stripped; the claim is scoped to the runs made |
| 5 | defect, **high** | the M08A R0 wrappers could load unverified folds through the frozen runner's M06 copy | checked staging root, unchecked copy disabled, `--std-root` refused (§4) |
| 6 | defect, **high** | fold publication could race; malformed records could raise; the builder patch outlived a preparation | per-folder lock; `is_verified` never raises; temporary files removed on failure; patch and status restored |
| 7 | documentation, medium | "no completed result read unchecked folds" exceeded a snapshot audit | reworded; unreadable files counted |
| 8 | defect, medium | fixture assertions could miss a lost value; the "late" write was inside the 5 s window; the R-fail statement was too general | missingness compared; both sides of the window tested (beyond it the label is lost); R-fail stated as the change of the maximum |
| 9 | defect, medium | "K0's target-lap β is exactly 0" | corrected: slope −2.6 × 10⁻⁶, changes up to 0.21 ms |
| 10 | concern, medium | D decomposition on different rows; condition of the sign figures unnamed | refitted on common complete cases with a per-lap interaction; conditions named |
| 11 | concern, medium | target rates describe a clustered proxy | population, Hockenheim concentration and session counts stated |
| 12 | defect, medium | line-displacement and COTA claims exceeded the measurement | described as a shared-input consistency check; no explanation asserted for the 34 flags |
| 13 | defect, **high** | registry accepted duplicate checks, asserted statuses without a use, and claims without rosters | rejected at load; empty rosters reach session-scoped concerns; rosters and the T2, F2 and D statements corrected |
| 14 | defect, **high** | the communication contract did not enforce C3–C7 | concrete limitations, no free-text numeric path, recognised time bases, availability and post-session labelling, interval validation, C8 position check |
| 15 | documentation, medium | freeze record and provider-timing wording | freeze-time ledger recovered byte for byte; wording limited to what was observed |
| 16 | defect, **high** | the reserve evaluator was not bound to the frozen reserve and could crash on an all-failure table | bound to the frozen tag, provenance validated, all-failure handled, single-session target study wired |
| 17 | documentation, low | "implementation complete" wording | replaced by the verified scope of each component |

The reviewer's R0 verdict was **NOT RESOLVED** for K0, D, K0-LO and D-LO.

**Round 2: closure not confirmed, with 23 items.** Of the 17 round-1 findings, the round rated 4 addressed and 13 partly addressed. It added six new items. It re-confirmed:
- the unchanged historical record;
- the G2 and G4 counts;
- the freeze-time ledger hash;
- the common-case D decomposition (to 7 × 10⁻¹⁵);
- the registry totals.

The amendment adds regression tests for its findings (`tests/evidence/test_evidence_review2.py`, `tests/integrity/test_m08a_g2.py`, and additions to the fold-cache, reserve, target and fixture tests).

| # | Finding | Change |
|---|---|---|
| 2 | G2 roster checked by row count only | every lap must carry exactly K0 and D |
| 3 | the arithmetic bound still entered the G2 pass | the pass rests on the replay and the bitwise checks; the bound is reported only |
| 5, 18 | the frozen copy loop could still find files; seeding checked the source path, not the staged bytes; legacy check too weak | the copy source is an empty folder inside the private stage; the staged bytes are judged; records required for the reserve; the legacy check needs a complete payload |
| 6, 19 | a killed process could wedge the lock; contention and access denial were conflated | an operating-system lock that dies with its holder; access errors raised, contention retried to a timeout; process-kill, timeout and payload-without-record cases tested |
| 7 | an unreadable file could abort the audit | read failures recorded and counted |
| 8 | late-write checks identified laps by row position | keyed lap numbers compared; the lost S2 time is shown not to be reassigned to another lap's `Sector2Time` |
| 9 | wrong unit for the K0 movement threshold | 0.001 ms; 213 of 1,742 laps |
| 10 | interaction described loosely | slopes and the per-lap residual RMS (0.14 and 0.46 ms) |
| 11 | unavailable diagnostics could read as clean | `assessed` and `truth_complete` fields |
| 13 | rosters not validated | canonical tags, a declared catalogue, explicit `unscoped` |
| 14, 21 | NaN times, blank provenance, qualitative temporal text and extreme intervals passed; the exported record dropped the conditions | each refused; `callout_record` exports the complete decision (`results/claims/callouts.json`) |
| 16, 22 | reserve evaluation not bound to a completed, consistent run; freeze-hash drift undisclosed | completion record with hashes, complete rosters, ledger acquisition, single entry point; implementation amendment V2-A2 with current hashes |
| 20 | overlapping preparations could mix their status | serialised in-process; the patch is never left installed |
| 12, 15, 17, 23 | public wording beyond the measurement; internal process narration | wording scoped to what was run and observed |

**Round 3 (closure check): closure not confirmed.** The reviewer confirmed:
- the historical record, unchanged;
- the G2 and G4 comparisons, the D decompositions, all 41 callout decisions and the 46-file manifest;
- that the open limitations are correctly disclosed: the legacy M08 cache window, unrecorded historical fold reads, unmeasured provider error frequency, open parser routes, COTA's missing R0 run, the single-circuit concentration of the target proxy, TL-1 and R1.

Its R0 verdict was **NOT RESOLVED** for K0, D, K0-LO and D-LO. It found that the software could still accept a mixed or inconsistent reserve run, seed a legacy fold with an incomplete roster, and export a callout without its availability time, and it listed public sentences that still overstated the code.

**Corrections after the closure review (not re-reviewed; at most three review rounds are used).** All were made with regression tests first (`tests/integrity/test_m08a_review3.py`):

| Item | Change |
|---|---|
| 24 | no write before the lock; process model documented (not re-entrant, no forking while held); a live holder in another process is tested |
| 25 | the reserve evaluator reads each bound file once and scores the same bytes; it checks the tag, the ledger acquisition, a well-formed record with a run id, typed and agreeing gates, the cohort file's keys and the cohort size; the runner removes a stale record and writes the new one atomically |
| 18, 5 | legacy fold seeding removed: only recorded files are seeded; the real frozen copy loop is exercised and finds nothing |
| 26 | canonical tags matched in full; strict boolean `unscoped`, exclusive of a roster; unique entries; a published registry with scoped claims requires its catalogue |
| 27 | blank claim id and non-finite availability refused at decision time; quantities in words refused on the qualitative path; safe rounding; the availability time is exported |
| 28 | unassessed or truth-incomplete laps are counted separately, never as true negatives; duplicate score keys refused; single sessions other than the reserve are not labelled reserve; reserve R0 withheld without an exact identity control |
| 29 | the protected-circuit check runs before any local lap store is reused |
| 2 | the G2 comparison is bound to the original M06 cohort keys |
| 30 | the quoted sentences corrected; figure legends use the proxy wording |

**Final closure status: NOT CONFIRMED** by the independent review. The corrections above answer its findings, but no reviewer has examined them.

## 13. Verification

| Check | Result |
|---|---|
| Local test suite (Windows 11, Python 3.13.17, FastF1 3.9.2, with the local cache), at the tree of the closure-correction commit | 729 passed, 0 failed |
| Ruff at the same tree | all checks passed |
| GitHub CI, commit `27dd4fd` (run 46718596196) | success: lint clean, 704 passed, 10 skipped |
| GitHub CI, commit `6483117`, the closure-correction commit (run 46723084974) | success: lint clean, 719 passed, 10 skipped |
| Ruff (`python -m ruff check .`) | all checks passed |
| GitHub CI, commit `3715525` (run 46707522369) | success: lint clean, 641 passed, 10 skipped (cache-dependent) |
| GitHub CI, commit `f715aef` (run 46713263927) | success: lint clean, 671 passed, 10 skipped |
| Filesystem behaviour on Windows | the fold-cache tests run on the real Windows filesystem locally: concurrent publishers, a killed lock holder (subprocess), replace failures, the staged runner |
| Frozen code | every frozen M06 and M08 method file still matches its hash in `docs/research/m08/protocol.sha256`, except the four M08 runner and analysis scripts amended under A1–A3, which are unchanged since `d180815` |
| Protected sessions | no Monza, Hungaroring, Spa, Monaco or Interlagos data in the cache or the HTTP cache; `session_role` still returns "validation" for Monza 2025 Q |
| Reproducibility | G2 and G4 supplementary checks (§3); the analyses reproduce their published tables from the scratch outputs |

The final commit's own suite, lint and CI results are listed below the review record (§12).

## 14. Reproduction

All commands run from the repository root with the project environment (Python 3.13, FastF1 3.9.2) and the cached data. The order matters where later steps read earlier outputs.

```
python scripts/m08a_g4_verify.py             # after the three M07 runs in outputs/generated/m08a/g4/
python scripts/m08a_prospective.py 2020 "Russian Grand Prix" --out-root outputs/generated/m08a/dryrun
python scripts/m08a_g2_verify.py
python scripts/m08a_fold_audit.py
python scripts/m08a_r0_rerun.py <year> "<event>" --modes consistent      # each M06 circuit
python scripts/m08a_r0_supplement.py
python scripts/m08a_target_laps.py && python scripts/m08a_target_laps.py --analyse
python scripts/m08a_reserve_analyse.py
python scripts/m08a_claims.py
python scripts/m08a_figures.py
python scripts/m08a_publish_manifest.py
```

**Provenance.** Result tables carry SHA-256 hashes in [`results/MANIFEST.json`](results/MANIFEST.json). No raw telemetry, cache, pickle or credential is committed.
