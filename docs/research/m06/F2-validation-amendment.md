# F2: M06 protected-access (validation) amendment

**Status: FROZEN 27 Nov 2026, before any reserved session was downloaded, opened or inspected.** Hash: [`F2.sha256`](F2.sha256). This file is never edited after freezing. Any change needs a new, dated amendment (F2.1), with the reason recorded before any reserved access.

**Release: NOT GRANTED. Blocked pending owner decision R0 (§9).** Freezing fixes the plan. It does not authorise access.

## 1. Basis

- **Proposal** [`proposal.md`](proposal.md): F0 hash `19670641…` unchanged; §4.4, §10 (R-V, R-B50); assignment §5 (release conditions).
- **Development requirements met before this freeze:**
  - gate 0b PASS under amendment A1 (`progress.md`, P1);
  - G1 adoption PASS (frozen R-adopt);
  - G2 PASS on 6 circuits, then **re-evaluated after Stage 2 additions: PASS on 12 circuits** (after the verified fold-seed defect fix; the original, pre-fix result is kept);
  - F1 selection followed, with one wet replacement.
- **Development pool (12 circuits, one Q session each):** Suzuka 2025, Baku 2026, Marina Bay 2026, Sakhir 2020, Jeddah 2025, Montréal 2026, Sochi 2020, Paul Ricard 2022, Mexico City 2026, Las Vegas 2026, Portimão 2021, Albert Park 2026.

## 2. Panel (unchanged from the M02 draft and proposal §4.4)

| Role | Sessions |
|---|---|
| Primary | 2025 Italian GP Q (Monza), 2025 Hungarian GP Q (Hungaroring), 2025 Belgian GP Q (Spa) |
| Secondary (reported separately) | 2025 Belgian GP Sprint Qualifying |
| Sealed test | 2025 Monaco GP Q, 2025 São Paulo GP Q: **inaccessible throughout M06**; no M06 result may be described as passing it |

**Disposition (R-V):** if a primary session is missing, fails a quality gate (F1 §5) or is wet (≥ 20 % INTERMEDIATE/WET timed laps), the panel is **inconclusive**. No substitution.

## 3. Methods (frozen)

- **Candidate: K0** (Method C unchanged), selected by R-adopt on the 12-circuit circuit-weighted RMS:

  | Method | K0 | K1b | K1c |
  |---|---|---|---|
  | RMS (ms) | 61.5 | 86.4 | 92.8 |

- **Baseline:** frozen D = `apex.corners.registration.DEFAULT_CONFIG` (lag 0.09 s, λ_c = 10⁷), with frozen frames removed before registration (M05 D1).
- **Comparators (descriptive only, not gated):** K1b, K1c, E-path, E-dist.
- **Fold references:** LOTO `build_session_reference` defaults, with the fold seed rule and fold-length check of 27 Nov 2026 (`harness.build_folds`; `FoldError` → the session is **inconclusive**, never repaired after access).

## 4. Scoring (frozen; the same code as development)

- **Primary quantity:** start/finish-only fit, withheld S1→S2 duration error (ms) = predicted (t_S2 − t_S1) − official `Sector2Time`. The five interior fields are masked before slicing.
- **Cohort:** label availability ∩ predictive eligibility, fixed before any method runs.
- **Failures:** R-cross and R-fail exactly as proposal §10.1, with the fixed failure set {D, K0, K1b, K1c, E-path, E-dist}.
- **Aggregation:** sessions within circuit, then circuits equal-weighted.
- **Inference:** the circuit-level k = 3 summary is descriptive. Within session, driver-cluster bootstrap (R-boot convention).

## 5. Acceptance (R-V and R-B50, unchanged)

- **V1.** The circuit-weighted improvement of K0 over D is ≥ 5 ms (primary sessions).
- **V2.** No primary circuit is worse than D.
- **V3.** Band coverage of |e| ≤ 2σ̂ lies in [0.90, 0.98] on **each** primary circuit. Because R-G2 (iv) passed on development, the band is speed-only:
  - σ² = σ_t² + σ_m²(1/q_S1² + 1/q_S2²), with q the K0 trajectory rate at its own predicted crossings;
  - **frozen parameters** (circuit-weighted Gaussian ML on 1,742 successful K0 laps from the 12 development circuits): σ_t = 0 ms (at the grid boundary) and σ_m = 2.4283 m;
  - failed laps count with their R-fail penalty error, as in development.
- **Outcome.** Pass only if V1–V3 all hold. Otherwise fail, or inconclusive under §2 disposition.
- **Adoption.** Not possible in M06: adoption requires the sealed test, which M06 cannot open.
- **R-B50.** K0's per-circuit duration RMS is compared with 17.68 ms on each primary circuit. "Met" only if met on all three. **No corner-level implication.**

## 6. Leakage and integrity checks run on each validation session

- **Guard:** `assert_access(purpose="validation", release=Release(F2.md, sha256))`.
- **R-perturb** must pass. If it fails, the session is inconclusive.
- **P2 and P3** (offset grid; line-only anchors) are reported descriptively. They do not alter V1–V3.

## 7. Revision

At most one documented, owner-approved revision after a validation failure (proposal §4.4). The revised method could only face the sealed test, which is outside M06.

## 8. Code identity at freeze (SHA-256, first 16 hex)

| File | Hash |
|---|---|
| `src/apex/validation/harness.py` | `1354ac9da6dcfaaa` |
| `src/apex/validation/heldout.py` | `8dbb06f208c0c6d3` |
| `src/apex/validation/fastf1_adapter.py` | `4c6bf5ec82dc75b0` |
| `src/apex/validation/stats.py` | `173e050d3a08fedd` |
| `src/apex/validation/catalogue.py` | `c4b7616a6cc7004f` |
| `src/apex/alignment/method_e.py` | `11f7f4bc0b4f9cb4` |
| `src/apex/alignment/session.py` | `f1a15ce807398a91` |
| `src/apex/alignment/baselines.py` | `15ae2af0a03b714b` |
| `src/apex/alignment/banded.py` | `4ae698bafab7921f` |
| `src/apex/corners/registration.py` | `8eb1c459d92aa086` |
| `scripts/m06_session.py` | `6b094a2c85cddd99` |
| `scripts/m06_analyse.py` | `1d053c8aac5d7d66` |

## 9. Release conditions (assignment §5) at freeze

| Condition | Status |
|---|---|
| Development and protocol requirements | **Met** (G2 on 12 circuits) |
| Amendment completed and frozen | **Met** (this file) |
| Candidate and frozen D finalised | **Met** (K0; DEFAULT_CONFIG) |
| Metrics, eligibility, missing data, statistics, acceptance fixed | **Met** (§3–§5) |
| Validation data not previously opened for development | **Met** (guard; the cache contains no reserved session) |
| **All leakage tests pass** | **NOT MET as pre-registered.** R-perturb passes on all 12 development sessions. The continuation's P3 interior-message rule (pre-registered 27 Nov 2026) **fails as written on 9 of 12 sessions**. D and K1b change by up to +95 ms without interior messages, while K0's own errors are unchanged everywhere. The diagnostics show no label leakage (corr(Δ, D error) ∈ [−0.06, +0.13]). The rule cannot tell label leakage from anchor-quality degradation, but it was pre-registered as the test, so the condition is not objectively satisfied. |

**R0 (owner decision required before any release record).** Either:
- accept that the P3 failure reflects anchor quality rather than label leakage, as the diagnostics indicate. The argument: K0, the candidate, does not use target anchors; any leakage could only favour the baseline D and would make V1 conservative. Or:
- require further work first, for example an independent review, or a different validation design that removes the target-lap anchor dependence of D.

Until R0 is recorded, Stage 5 is **blocked**, and no reserved session may be accessed.
