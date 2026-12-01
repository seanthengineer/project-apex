# M08A prospective evaluation specification v2.0

**Status: FROZEN on 1 December 2026, before the reserve session was requested.** The SHA-256 of this file and of the code that implements it are recorded in [`protocol-v2.sha256`](protocol-v2.sha256). I do not edit the frozen text. Amendments are appended in §9, with their date and reason.

**Relation to M08 protocol v1.0.** This specification is additive. [M08 protocol v1.0](../m08/protocol.md) and its amendments A1–A3 keep their wording, thresholds and verdicts. Every v1.0 result keeps its v1.0 definition. Nothing here changes T1, T1c, T2, T3, P4–P6, G2, G4 or the R0 verdict, and nothing reclassifies a historical outcome.

## 1. Purpose

This specification does two things:
1. It defines how a prospective evaluation treats failures, so that the ambiguity COTA 2018 exposed cannot recur. M08's T3 wording did not say how a circuit whose whole pipeline fails enters a circuit-weighted coverage gate.
2. It performs the re-evaluation that M08 protocol §10 requires after a post-evaluation correction, on one untouched reserve session. The correction is A3's T3 band, 2σ with the F2 penalty rule.

## 2. Reserve session

- **Selection.** I apply M08's frozen rule (v1.0 §4.1) unchanged.
  - The first reserve circuit is Barcelona (2023 layout, no T14 chicane).
  - Its season comes from rule 4. Counting the development set and the six M08 prospective sessions, 2023 holds 2 sessions, 2024 holds 4, 2025 holds 3 and 2026 holds 6. The least represented eligible season is therefore 2023.
  - The session is the **2023 Spanish Grand Prix qualifying**.
- **Unopened status, verified before this freeze.**
  - No 2023 Spanish Grand Prix folder exists in the FastF1 cache.
  - None of the 298 responses in the FastF1 HTTP cache refers to Barcelona, Catalunya, Spain, Mugello or the Bahrain GP layout. The only Sakhir responses belong to the 2020 Sakhir GP (outer layout), a development session.
  - No ledger or result in the repository names the session.
- **Firewall.** `apex.validation.catalogue.assert_access`, with purpose "development", runs before every request. It is unchanged, and Barcelona is not a protected circuit.
- **Limit.** The owner authorised **at most one** reserve acquisition. If the session fails the wet rule or a quality gate, or cannot be acquired, I acquire no replacement. Every reserve result is then **NOT EVALUABLE**. This is stricter than M08 rule 5, and it governs.
- **Previously opened sessions.** The six M08 prospective sessions are previously exposed development data. They are never treated as unseen.

## 3. Failure semantics (applies to every future prospective evaluation)

| Term | Definition |
|---|---|
| Unit of evidence | the circuit (one session) |
| Cohort | the M06 scored cohort: label available and predictive-eligible, fixed before any method runs. Laps excluded before scoring (wet rule, deletions, pit laps, missing official events) are reported as counts and never re-enter |
| Success | a lap with a finite duration error for the method |
| Method failure | a lap the method fails on its own (R-cross, anchor outside cleaned coverage, …) |
| Pipeline failure | every lap of every method of a family fails with a fold or reference failure (`FoldError`, build error): a whole-circuit failure |
| Reliability | successes ÷ cohort, per circuit and method. A pipeline failure gives 0. Reported per circuit and as the circuit mean over **all** circuits evaluated |
| Conditional accuracy | RMS of the successful laps' errors, without penalty, per circuit. Its circuit mean runs over circuits without a pipeline failure, and their number is always stated |
| Penalised accuracy | M06's frozen R-fail RMS. Kept as the historical definition and reported beside the conditional figure |
| Conditional coverage | share of successful K0 laps with \|e\| ≤ 2σ, σ from the frozen F2 band (σ_t = 0, σ_m = 2.4283 m, own crossing rates, circuit-median fill for an invalid rate) |
| Unconditional coverage | covered successful laps ÷ cohort. Failures count as uncovered, and a pipeline failure gives 0 |
| Frozen F2 coverage | the M08 A3 computation (R-fail errors with penalties). Reported for continuity |
| Paired comparison | only laps on which both methods succeed, on circuits where both pipelines succeed. A circuit where one method's pipeline fails is reported as a **reliability** difference, never an accuracy difference |
| Target-lap integrity | label-free diagnostics (§5) are recorded for every cohort lap as **metadata only**. They change no eligibility and no score under this specification |

Both the unconditional and the conditional figures are reported wherever both are defined. A gate written against one of them must name it.

Applied retrospectively to the six M08 sessions, these definitions give 0.955 conditional coverage on five circuits and 0.796 unconditional coverage over six, the two readings M08 A3 reported. These rows are labelled "previously exposed".

## 4. Reserve evaluation

### 4.1 Procedure (run once)

1. Write the ledger row, then download the session through FastF1, development purpose only, by running the runner below with `--online`.
2. `scripts/m08a_prospective.py 2023 "Spanish Grand Prix" --online`. This is the M08 runner's scientific pipeline, unchanged and imported, with the frozen preparation isolated in a staging namespace (§6). It applies the wet rule and the quality gates (M08 §4.1, rule 5) and records them.
3. `scripts/m08a_r0_reserve.py 2023 "Spanish Grand Prix" --modes identity,consistent`. This is the M08 A2 counterfactual runner, unchanged. It reads the standard folds only through a verified staging seed.
4. Analyse with `scripts/m08a_reserve_analyse.py` and `scripts/m08a_r0_supplement.py --reserve 2023_Spanish_Grand_Prix_Q`. Compute the target-lap evaluation truth with `scripts/m08a_target_laps.py`, as post-hoc evaluation only.

### 4.2 R1: replication of the corrected T3 computation

- **REPLICATED** if K0's conditional 2σ coverage on the reserve lies in [0.90, 0.98].
- **NOT REPLICATED** if it lies outside that range.
- **NOT EVALUABLE** if there is no evaluable reserve (gates, wet rule, acquisition, or a pipeline failure).

One circuit is one unit, so R1 is a replication check of the A3 correction, not a circuit-weighted gate. The unconditional and frozen F2 figures are reported beside it.

### 4.3 Reported without a verdict (single circuit)

- **Accuracy and reliability.** Per-method reliability, conditional and penalised RMS for K0, D, K0-LO, D-LO, K0-scr and D-scr, and the paired K0 − D difference with its sign.
- **Position screen.** P4–P6 quantities as M08 defines them (exclusions, the screened-minus-original difference, fold failures).
- **Target-lap integrity.** Flag counts for each diagnostic.

### 4.4 R0 on the reserve (supplementary)

- **Identity control.** Must be exact under the M08 A3 conditions. If it is not, the consistent results are not interpreted.
- **Absorption.** β for each method in cf_target, cf_calib and cf_full, with a fold-team bootstrap. This is one circuit and descriptive.
- **Verdict.** None of this changes R0. The frozen §6.6 rule requires the six prospective sessions of v1.0. COTA's pipeline failure leaves condition (c) NOT EVALUABLE there, and a reserve is not a v1.0 replacement, because COTA passed its gates.

## 5. Target-lap diagnostics (frozen settings)

`apex.integrity.target.TargetConfig()` is frozen as follows. Each lap is flagged if any one of these holds:
- the leave-one-out position at the official start or finish lies more than 50 m from the other laps' median point;
- the kinematic window drift exceeds 100 m (M08's frozen function);
- the minimum consensus support is below 0.5 (M08's frozen function);
- the feed lag satisfies |lag| > 0.5 s.

The feed lag is the shift that maximises the correlation between the position-implied mean speed and the car's mean speed over 1 s windows, corrected by the nominal 0.09 s lag.

**Evaluation truth.** A lap's position at the official S1 or S2 time lies more than 50 m from the other laps' median point. It reads interior labels, so it is never used to decide eligibility.

**Candidate policy TL-1, defined but not applied.** TL-1 would exclude a target lap carrying any label-free flag. It may be adopted only after a frozen evaluation on at least five unopened circuits shows:
- sensitivity ≥ 0.90 against the evaluation truth on laps where the truth is displaced;
- a false-flag rate ≤ 2 % on laps where it is not;
- no increase in the K0 − D contrast's dependence on the policy beyond ±2 ms.

One reserve circuit cannot evaluate TL-1. Its TL-1 status is therefore **NOT EVALUABLE** under this specification.

## 6. Fold-cache isolation

The reserve runs use `apex.integrity.foldcache`.
- The frozen preparation writes only into a process-unique staging folder that no consumer reads.
- Validated folds are published with a SHA-256 verification record.
- Diagnostic folds go only to `diagnostic/`.
- Readers accept only fold files whose record matches.

The frozen M06 preparation (`scripts/m06_session.py`) is unchanged.

## 7. What this specification cannot establish

- **Validation.** The reserve is development data from one circuit. It is not validation on M06's protected panel, which stays closed, and it is not a circuit-weighted gate.
- **R0.** No reserve result resolves R0.
- **Target-lap policy.** TL-1 remains undecided.

## 8. Code identity

The SHA-256 of every file that implements this specification is recorded in [`protocol-v2.sha256`](protocol-v2.sha256) at the freeze.

## 9. Amendments

None at the freeze.

### Amendment V2-A1 (1 December 2026, after the failed reserve request; no definition, threshold or computation changed)

- **Ledger.** The acquisition outcome was appended to [`dataset-ledger.md`](dataset-ledger.md) after the request, as the ledger requires. The hash in `protocol-v2.sha256` is that of the ledger at the freeze.
- **Output folder.** In `scripts/m08a_target_laps.py`, the published output folder was renamed from `results/target/` to `results/target_laps/`, because the repository's `.gitignore` excludes every folder named `target/`. Only that path and the docstring changed. The script's hash therefore differs from the freeze record. No reserve data existed when the change was made.

### Amendment V2-A2 (1 December 2026, after two independent review rounds; no definition, threshold or decision rule changed; no reserve data exists)

The original freeze record (`protocol-v2.sha256`) is kept unchanged. The current SHA-256 of every implementing file is recorded in [`protocol-v2-A2.sha256`](protocol-v2-A2.sha256). Implementation changes since the freeze:
- **Evaluator** (`scripts/m08a_reserve_analyse.py`). R1 is evaluated only through a single entry point, and only for the frozen reserve. It also needs:
  - a ledger row recording an acquisition;
  - a completed run of the staged runner, whose completion record (`run_complete.json`, written last) binds the scores, gates and manifest by hash;
  - unique cohort keys, every method present for every cohort lap, and a cohort size equal to the manifest's.

  Otherwise R1 is NOT EVALUABLE. This only narrows when a verdict can be given. A score table in which every lap failed now reaches NOT EVALUABLE instead of an error.
- **Runner** (`scripts/m08a_prospective.py`):
  - it writes the completion record;
  - it serialises overlapping preparations in one process;
  - it never leaves the A1 builder patch installed.

  Its scientific steps are unchanged.
- **Fold cache** (`src/apex/integrity/foldcache.py`):
  - a lock released by the operating system when its holder dies;
  - seeding that judges the staged bytes;
  - records required unless a legacy check is supplied.
- **R0 wrappers** (`scripts/m08a_r0_common.py`, new; `scripts/m08a_r0_reserve.py`):
  - a fresh checked standard-fold root, with the frozen runner's own copy pointed at an empty folder inside it;
  - for the reserve, records only.
- **Target diagnostics** (`src/apex/integrity/target.py`, `scripts/m08a_target_laps.py`). New fields `assessed` (all four label-free statistics defined) and `truth_complete` (truth defined at both lines). The flag definitions and thresholds of §5 are unchanged. The study can run one session and attach the staged runner's scores.
- **R0 analysis** (`scripts/m08a_r0_supplement.py`). The decomposition now uses common complete cases, with the per-lap interaction and its RMS.

### Amendment V2-A3 (1 December 2026, after the closure review; no definition, threshold or decision rule changed)

The record of protocol-v2-A2.sha256 is kept; current hashes are in [`protocol-v2-A3.sha256`](protocol-v2-A3.sha256).
- **Outcome of §1, item 2.** The re-evaluation on the reserve did not take place: the single authorised acquisition failed (see the [ledger](dataset-ledger.md)). R1 is NOT EVALUABLE.
- **Scope of the firewall statements (§2, §4.1).** `assert_access` runs on event metadata before every guarded session-data load. The target-lap study also checks the protected circuits before it reuses a local lap store.
- **Reserve data.** No timing, lap, car, position or race-control data of the reserve exists. Its jolpica classification fallback is cached.
- **R1 enforcement, as implemented** (`scripts/m08a_reserve_analyse.py`). `evaluate_reserve` itself checks:
  - the frozen tag and the ledger's acquisition record;
  - a well-formed completion record with a run id and the hash of the scores, gates, manifest and cohort file, read once and scored from the same bytes;
  - gates recorded as `true` in both the gate file and the manifest;
  - unique keys and every method on every scored lap;
  - the scored laps equal to the cohort file's cohort keys;
  - a cohort size that agrees across the manifest, the record and the scores.

  Anything else gives NOT EVALUABLE. The runner removes any stale completion record before a run and writes the new one atomically. Concurrent runs of the same session are not supported.
- **Seeding.** The R0 wrappers seed only fold files with a matching verification record, judged on the staged bytes. M06's record-less caches are no longer seeded; the frozen builder rebuilds them.
- **Target-lap counts.** Only assessed laps with a complete truth enter the confusion counts; the rest are reported as unassessed. All 3,736 current laps are both.
- **Reserve R0.** Consistent-mode results are withheld unless the identity control is exact.
