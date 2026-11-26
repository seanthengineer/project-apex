# M05 scientific-integrity correction (26 November 2026)

**Status (updated 26 Nov 2026 after the merge):**
- **Published and merged into `main` on 26 Nov 2026** as [PR #1](https://github.com/seanthengineer/project-apex/pull/1), merge commit `37ed04a3e690d9f9a3745b4f02390662037066c0` (correction commit `94bb3389cd677facebcb9d25eff07de7249a3969`, branch `fix/m05-scientific-integrity`).
- GitHub Actions on the merge commit: [run 45892766765](https://github.com/seanthengineer/project-apex/actions/runs/45892766765) succeeded (lint passed; 298 passed, 5 skipped for lack of the local data cache).
- This is a published development milestone. It is **not independently validated**: nothing here is validated research, and the scientific findings below are unchanged by the merge.

**Authority:** owner assignment of 26 Nov 2026, which reopened M05 for a controlled correction.

**Process:** Independent review protocol.
- The coding assistant implemented the corrections.
- Codex audited and reviewed them independently, read-only, in three bounded cycles (§9).

**Related:**
- [Archived 15 Nov chapter](archive/2026-11-15-original/README.md)
- [Protocol amendments D1–D8](protocol.md#d-amendments-after-the-independent-audit-26-nov-2026)
- [Correction tables](results/correction/)
- [Current report](report.md)
- [Plan and review responses](../../superpowers/plans/2026-11-26-m05-scientific-integrity.md)

## 1. The original analysis (15 Nov 2026)

M05 compared every eligible push lap of Russell (8) and Leclerc (7) in 2026 Baku qualifying, with the lap as the unit.

**It reported:**
- **11 of 156 contrasts** exceeding within-driver variation under all four registration methods;
- a **lap-level relabelling calculation** (1/6,435 unrestricted, 1/1,200 within segments), described as ruling out lap-to-lap variation;
- **RUS faster on every lap** 200 m after T11–T12 ("emerges") and 400 m after T16;
- **all 10 zone-time allocations unresolved**;
- **frozen car-feed frames** removed from every channel. The removal was done after registration, and interpolation across the removed frames was still allowed.

The record is preserved unchanged in [`archive/2026-11-15-original/`](archive/2026-11-15-original/README.md).

## 2. The independent Codex audit (26 Nov 2026)

**Audit:** job `task-mwxa8ai7-cmwox7`, Codex session `01a216f0-e7f3-73a1-a4f0-375baee95313`. It was read-only, at commit `2464abc`.

**Confirmed as correct:**
- the frozen-frame detection rule;
- the relabelling arithmetic;
- the 11 contrasts on the saved data;
- the T16 gear and RPM pattern;
- the timing verdicts.

**Findings:**

| ID | Class (audit) | Severity | Finding |
|---|---|---|---|
| F1 | Verified defect | High | Registration used raw car speed before frozen samples were removed; quality exclusion and measurement used different data |
| F2 | Methodological | High | Laps share runs, tyre sets and session time: lap labels are not exchangeable, so the relabelling counts do not "rule out lap-to-lap variation" |
| F3 | Verified defect | Medium | Speeds were interpolated across removed frames (up to 81 m) and counted as supported lap values |
| F4 | Verified defect | Medium | Events, sustain, shares and acceleration treated retained samples on either side of removed data as adjacent; invalid throttle read as 0 % |
| F5 | Methodological | Medium | Four related methods are not four confirmations; the 104 ms screen ignores driver-specific bias; "not carried from the exit" over-reaches |
| F6 | Methodological | Low | T15 "approach speed" conflated the pre-deceleration maximum with the speed at braking, and implied equal minima |
| F7 | Verified defect | Low | Failure paths: all-NaN zones, missing keys, "too few laps" read as "overlapping", single-lap summaries |

## 3. Defects reproduced independently by the implementer

| ID | Reproduction (from the cached FastF1 observations or the saved bundle) | Result |
|---|---|---|
| F1 | Re-registered every lap from the retained samples | Zone times move by up to **117.6 ms** (RUS lap 25, B) and **90.7 ms** (RUS lap 8, B; the audit's figure). E-path moves by 8.0 ms; C and D by ≤ 0.13 ms (their stations come from the position feed, which is not frozen: 0 of 102 removed car samples has a repeated position sample) |
| F3 | Hand-built laps (`tests/repeatability/test_r_support.py`); the saved bundle | Samples at 0 m and 100 m across a removed frame gave 150 km/h at 50 m. In the cohort, 7 of 8 RUS laps were bridged at T11–T12 +50 m |
| F4 | Hand-built laps (`tests/corners/test_c_gaps.py`) | A 0.75 s gap across removed samples passed the 0.5 s sustain rule. A hidden release and re-application was ignored. Out-of-range throttle became a "pickup" |
| F7 | Hand-built laps | An all-NaN zone raised `IndexError`. A profile without a supported exit was classed "emerges" |
| F2, F5, F6 | Reasoning and recomputation | Confirmed as methodological issues (§7–8) |

Every reproduction is a regression test that fails on the 15 Nov code.

## 4. Corrective code changes

The gap-aware rules are an **explicit opt-in** (`apex.corners.gaps.GapPolicy`). The published M04 code path is unchanged.

**M04 integrity check.** Regenerating both M04 battles with the current code reproduces every published battle A table byte-for-byte. Battle C matches too, apart from one pre-existing difference (§8).

| Change | Where | Finding |
|---|---|---|
| Removal **before** registration; one quality mask to a fixed point (second-pass stale flags: 0 in this cohort) | `scripts/m05_analysis.py` (`clean_laps`) | F1 |
| `drop_samples` records removed times; `removed_between`, known-state sequences, supported interpolation | `src/apex/corners/gaps.py`, `telemetry.py` | F1, F3, F4 |
| Gap-aware descriptors (see below) | `src/apex/corners/descriptors.py` (`gaps=`) | F4, F7 |
| `speed_at(removed_after=…)`: no interpolation across removed or NaN samples; exact hits kept; optional spacing cap | `src/apex/repeatability/downstream.py` | F3 |
| `classify_profile(require_exit=True)`; `verdicts(required_methods=4)` (explicit "unsupported") | `downstream.py`, `stats.py` | F7 |
| Figures: grid speeds never bridged; statistics need ≥ 2 laps per station; lines and brake runs broken at removed samples; unsupported markers | `scripts/m05_figures.py` | F3, F7 |
| Review tables: no "separated" from one lap; team-mate laps cleaned before registration | `scripts/m05_review_checks.py` | F7, F1 |

**What the gap-aware descriptors change:**
- **Known-state sequences.** Transitions are found on each channel's sequence of known samples. Out-of-range throttle is unknown, never 0 % and never "not full".
- **Unobserved intervals.** An interval counts as unobserved if removed or unknown samples lie inside it, or if its spacing exceeds 0.6 s (about the p99 of raw in-lap spacing).
- **Brackets.** A bracket may span unobserved data when its ends have opposite states. It is **widened** where hidden data could supersede it. An event that could be wholly hidden is "ambiguous", never "absent".
- **Sustained full throttle** needs verified, contiguous support. A start at the minimum is reported as left-censored, and a start cut short by the zone end as truncated.
- **Speeds read at a station or a time** are not read across removed samples.
- **Minimum speed.** Its location extends to the full neighbouring station across a gap, and the three-point fit needs contiguous neighbours.
- **Derived quantities.** Acceleration is computed per contiguous block. Time shares use observed intervals only.

**Tests:** 42 new tests (303 in total, all passing locally; 6 added after review cycle 2, 2 after cycle 3 and 3 after the bounded verification):
- [`tests/corners/test_c_gaps.py`](../../../tests/corners/test_c_gaps.py);
- [`tests/repeatability/test_r_support.py`](../../../tests/repeatability/test_r_support.py);
- [`tests/repeatability/test_r_correction_pipeline.py`](../../../tests/repeatability/test_r_correction_pipeline.py);
- a published-record consistency test.

## 5. Updated results

**Attribution.** The analysis re-runs the published rules on the raw registration. This **reproduces the archived 15 Nov verdicts exactly** (160 corner rows, 15 downstream rows, 3 profiles; every Δ identical).

Each change can then be attributed, by comparing three runs:
- the published rules on the raw registration (as published);
- the published rules on the cleaned registration (F1 only);
- the corrected rules ([`original_vs_corrected_long.csv`](results/correction/original_vs_corrected_long.csv)).

| Result | 15 Nov | Corrected | Cause |
|---|---|---|---|
| Corner contrasts that "exceed" | 11 of 156 | **11 of 156, the same 11** | — |
| Z8 · T11–T12 zone-end speed | +7.5 km/h, 8 / 7 laps | **+7.7 km/h, 7 / 7 laps** (RUS lap 8 is bridged at the zone end); still separated under all methods | F3 |
| T11–T12 +200 m | RUS faster on every lap, all methods | **Not separated under all four methods.** C, D and E-path separate; B overlaps by 0.2 km/h (RUS lap 5, Q1: 253.4 against LEC lap 22, Q3: 253.6 km/h). Within each segment all four methods separate | **F1** |
| T11–T12 +50 m, +100 m | −6.1 km/h and overlapping (50 m) | **Unsupported**: bridged on 7 of 8 RUS laps at 50 m and 5 of 8 at 100 m | F3 |
| T11–T12 profile | "emerges" | **"unresolved"** | F1 |
| T16 +400 m | +4.8 km/h, separated | **unchanged**: +4.8 km/h, every method and every segment | — |
| T16 profile | "emerges" | **unchanged** | — |
| Zone times | 10 / 10 unresolved | **10 / 10 unresolved** (C and D change by ≤ 0.13 ms, B and E-path more) | F1 |
| Brake, lift and throttle event midpoints | e.g. RUS's final brake-on −11 m at T1; T11–T12 pickup +10 m | Many brackets **widened** (brake on 56, brake off 32, full throttle 92 and pickup 102 of 600 lap × method × zone cells), so midpoint differences shift (e.g. T1 −6 m; T11–T12 pickup +84 m). **No event verdict changes**; midpoints of widened brackets are not point estimates | F4 |
| Lap-level relabelling tail fractions | 1/6,435 and 1/1,200 | **1/6,435 and 1/1,200** on the corrected outputs; reinterpreted (§7) | F2 |
| Frozen-frame removal | 78 RUS, 24 LEC samples | unchanged (no second-pass flags; all 15 laps usable) | — |
| Coupled exit-to-gain association (protocol B2) | median ρ −0.89 over 24 cases (−1.00 to +0.19) | median ρ **−0.93** over 23 finite cases (−1.00 to −0.02); still coupled by construction, still not used | F3, F7 |

## 6. Findings that survive

**These survive every check below:**
- **The 11 corner contrasts.** They reduce to four groups:
  - LEC higher into T1 at the lap start;
  - RUS higher at the end of the T1→T2 and T13–T14→T15 runs;
  - RUS's highest sampled speed before detected deceleration into T15, 9 km/h higher;
  - T16 gear (RUS 3rd on 8/8, LEC 2nd on 7/7).
- **T16 +400 m:** RUS faster on every lap.

**The checks they survive:**
- every segment where both drivers have ≥ 2 supported laps (Z8's zone-end speed has 1 supported RUS lap in Q1 and cannot be tested there), and every leave-one-segment-out check ([`segment_pairs.csv`](results/review/segment_pairs.csv));
- excluding laps whose sampled extremes sit next to removed data;
- both bridge stress envelopes. Each gap is re-bridged both ways; the largest station half-widths are:
  - kinematic (monotone speed, acceleration ≤ +1.5 g, deceleration ≤ 6 g): B 2.5 m, E-path 1.5 m, C and D 0.07 m;
  - hold (unlimited acceleration): B 6.5 m, E-path 6.2 m, C and D 0.3 m.

  Mixed all-gap scenarios exceed the envelope by at most 0.03 m, so it is a scenario sensitivity, not a proven bound;
- the downstream spacing caps (60 m and 40 m).

**Two station-read speeds are sensitive to a driver-specific station shift** ([`station_perturbation_breaks.csv`](results/correction/station_perturbation_breaks.csv)):
- **T1, speed at the reference entry:** it breaks with a constant 2 m shift of LEC's stations, or an 8 m anchored-tent shift.
- **T2, speed at the reference entry:** it breaks with a 5 m constant (8 m tent) shift of RUS's stations.

The other separations, including T16 +400 m and the Z8 zone-end speed, hold up to the largest tested shift, 8 m. The **sampled maxima** at T1 and T2 do not depend on station and still separate. So the T1 and T2 entry observations survive through the sampled maxima, but their **fixed-station** versions are registration-sensitive.

**Unchanged:**
- **M04's pole-lap minimum-speed gaps** (T16, T5–T6) do not repeat.
- **No braking or exit event separates.**
- **All 10 zone times are unresolved.**

## 7. Findings that weaken or are withdrawn

1. **T11–T12 "emerges" is withdrawn.**
   - With registration from the cleaned laps, +200 m is separated under C, D and E-path but not under B. B is the method that integrates speed across the bridged frames.
   - The per-lap ordering under C, D and E-path, and within every segment, still favours RUS. The all-method classification does not. It is reported as **unresolved**, with RUS's median higher.
2. **"Rules out lap-to-lap variation" is withdrawn.**
   - **What the lap-level numbers are:** 1/6,435 and 1/1,200 are **exploratory relabelling references** under exchangeability.
   - **Why laps are not exchangeable:** laps of one run share a tyre set, a run plan and conditions; laps in different runs differ in session time.
   - **Run-level check** ([`run_level_reference.csv`](results/review/run_level_reference.csv)). Treating a driver's run on one soft set as the unit leaves 6 units. The observed run-level count (34 of 175 candidate items, including downstream stations) reaches the smallest tail fraction these enumerations can produce: **2/20 unrestricted and 2/8 within segments**. With one run per driver per segment, this session cannot support a stronger relabelling statement.
   - **Support behind the run-level count:** of the 175 candidate items, 7 have a run with no supported lap under some method (they cannot separate), and 11 more have a minimum of one lap behind a run median (14 items have at least one single-lap run). One of the 34 observed run-level separations rests on a single-lap run: the Z8 zone-end speed, whose Q1 RUS run has one supported lap. The published table reports these counts per item set, and the minimum support per observed separation.
   - **The paired segment contrasts** are the more informative check. Every headline item keeps its sign in each segment where both drivers have ≥ 2 supported laps, and survives leaving out any one segment. The exceptions:
     - Z8 zone-end speed cannot be tested within Q1 (1 RUS lap);
     - T11–T12 +200 m pooled fails when Q2 is left out.
   - **None of this separates driver from car, tyre use or run plan.**
3. **"The T16 downstream difference is not carried from the corner exit" is narrowed.** The gap **emerges between the reference exit and +400 m**; its cause is not identified.
4. **The T15 wording is narrowed.**
   - **Corrected wording:** RUS's maximum sampled speed before detected deceleration is 9 km/h higher (median).
   - **Why the old wording over-reached:**
     - the fixed-station approach speed (+6 to +9 km/h by method) overlaps under every method;
     - the sampled minima overlap (medians 89 and 90 km/h).
   - **What was withdrawn:** "brakes from +9 km/h higher … to the same minimum".
5. **"Four methods agree" is narrowed** to a sensitivity check across related registrations. D is C with timing-anchor corrections, and E-path and B share the speed integral.

## 8. Unresolved concerns (reported, not hidden)

- **The bridge is a model estimate.**
  - **Linear bridge:** linear in time across each removed interval.
  - **Position-based consistency check.** It compares the progress shown by the position feed (methods C and D) across each gap with the linear bridge.
    - **Limitation:** C and D still use car speed for projection and smoothing weights, so the check is not fully independent.
    - **Result:** the residuals lie within the gap-free spread of the same duration (|residual| ≤ 6.9 m; for 1.0–1.5 s windows the baseline SD is 3.6 m and the p95 is 7.2 m).
    - **Coverage:** one 0.40 s gap has no duration-matched baseline.
    - **Status:** consistency, not proof.
  - **Stress bands:** they assume a monotone speed history. Of 31 interior gaps, 29 have full throttle at both ends; the other two are in the slow T5–T6 complex.
- **The cadence limit (0.6 s) and the kinematic limits** are engineering choices. They are stated, and their effects are visible in the support tables.
- **Driver-specific systematic registration error** remains the binding constraint for station-read quantities and zone timing:
  - two entry-speed separations break under shifts of 2–5 m;
  - method C shows a 3 m between-driver offset at S2.
- **The 104 ms screen** assumes independent crossing errors. Adding a non-negative bias increment could only raise it. Since all 10 corrected zones are already unresolved, no verdict can change. A signed driver-specific bias correction could change the contrasts themselves and remains future work.
- **Car, power unit, tyre use, run plan and driver remain confounded.**
- **"Truncated" full throttle has no minimum duration** (rule inherited from M04; Codex closure review, §9b). A start at, or hidden just before, the zone end can qualify with almost no elapsed time. This does not occur at Baku: the two truncations have about 0.12 s and 0.14 s remaining. Changing it would need a protocol amendment.
- **M04 battle C `corner_markers.csv` (pre-existing; outside this correction).**
  - The published table carries provider marker coordinates (`x_m`, `y_m`, `angle_deg`). The current M04 script deliberately does not redistribute those.
  - The station values are identical.
  - **Owner decision (26 Nov 2026):** keep the original file unchanged. Earlier research is not rewritten only to standardise its format.

## 9. Independent review cycles

| Cycle | Codex job | Scope | Outcome |
|---|---|---|---|
| Audit | `task-mwxa8ai7-cmwox7` | Published M05 | F1–F7 (§2) |
| 1 | `task-mwxbh0hb-kqknrv` | Correction plan | "Proceed with changes". All 9 points accepted: event semantics, sustain support, bridge stress tests rather than bounds, one support rule, run-level floors 2/20 and 2/8, two-driver and anchored perturbations, explicit M04 gating, partial support, prose tied to results |
| 2 | `task-mwxcwwnr-y95ul0` | Implementation and regenerated results | See [§9a](#9a-cycle-2-findings-and-responses) |
| 3 | `task-mwxdyied-phjpim` | Fixes and final documentation consistency | "Not ready" → fixed; see [§9b](#9b-cycle-3-final-review-and-the-bounded-verification) |
| Verification | `task-mwxeni7b-8wdpor` | Only the two reopened event fixes | Confirmed; three edge cases fixed afterwards ([§9b](#9b-cycle-3-final-review-and-the-bounded-verification)) |
| Closure | `task-mwxrmnpe-ifxukz` | Only the three edge-case fixes (owner-authorized exception to the cycle bound) | "CLOSURE: VERIFIED"; one low-severity, pre-existing methodological concern ([§9b](#9b-cycle-3-final-review-and-the-bounded-verification)) |

### 9a. Cycle 2 findings and responses

**Verdict:** "fix then document".

**What Codex reproduced:**
- both archived verdict tables, byte-for-byte;
- the same 11 contrasts and Z8 support of 7 / 7 laps;
- the F1-only loss of T11–T12 +200 m under B (253.411 against 253.575 km/h);
- the T16 result, all ten unresolved zone times, the decisive station shifts (−2 m and −5 m) and the lap-level tail fractions;
- the M04 regeneration.

| # | Codex finding | Class | Response |
|---|---|---|---|
| 1 | The bridge bands used only "early" single-gap responses. A "late" re-bridge moved E-path 5.9 m (RUS lap 23), outside the 4.4 m band (19 speed comparisons). The superposition error was 0.052 m, not ≤ 0.05 | Verified defect, blocking | **Fixed.** Every gap is re-bridged both ways under both limits, and the envelope takes the larger response. It is then checked against all-early, all-late and alternating all-gap scenarios, and every excess is reported ([`bridge_band_summary.csv`](results/correction/bridge_band_summary.csv)). Interval reads also apply the 60 m rule. The envelope is described as a **scenario sensitivity**, not a proven bound |
| 2 | A widened brake-on bracket could end on an OFF sample, and the release search then started there, giving a release between two OFF samples (28 rows) | Verified defect, blocking | **Fixed in two steps.** First, the release search starts at the last known ON sample at or before the widened onset (lower end). Cycle 3 then found the upper end incomplete: a hidden later pulse could make the final release later. The bracket now extends to the first known OFF at or after the widened onset (§9b). Regression tests for both |
| 3 | Full-throttle truncation was judged by sample index, not the zone-end crossing; an unknown tail could pass as truncated; extended brackets could pass their reference | Verified defect, important | **Fixed.** The required end is min(t_f + 0.5 s, zone-end crossing time), with known support through it. Starts after the zone end are not reported. Last-type brackets are clipped to their reference. Cycle 3 added one case: a gap straddling the zone end now makes the start "ambiguous" (§9b). Regression tests added |
| 4 | The "second pass" test never needed a second pass; an all-removed lap crashed; the 20-pass cap was silent | Verified defect, important | **Fixed.** A real second-pass fixture; a checked fixed point (an error if it does not converge); laps left with < 3 samples are reported unusable and excluded; a test captures what registration receives |
| 5 | Deep-dive traces joined speeds across gaps; pooled-SD ribbons used cohort sizes rather than per-station support | Verified defect, important | **Fixed.** Traces are broken at removed samples, and ribbons are pooled with per-station finite counts |
| 6 | The gap audit is a position-based *consistency* check: C and D still use car speed for projection and weights. One 0.40 s gap has no matched baseline. Run reference: support counts needed | Methodological, important | **Accepted.** The wording is narrowed; the unmatched gap is flagged (`baseline_matched`); the run reference reports the support behind every run median |
| 7 | Z8 zone-end speed has 1 RUS lap in Q1. The association table had zero-pair rows. The coupled-gain summary was dated | Documentation, minor | **Fixed.** Q1 is marked unsupported (NaN, not "not separated"); only offsets defined for each zone are emitted; the corrected summary is given in §5 |

### 9b. Cycle 3 final review, and the bounded verification

**Cycle 3** (job `task-mwxdyied-phjpim`) returned **"not ready"**.

**What it confirmed:**
- the headline results: 11 of 156, T16 +400 m (+4.76 km/h), 10 / 10 zones unresolved, T11–T12 +200 m withdrawn (B overlaps by 0.164 km/h);
- the fixes for cleaning, clipping, gap breaks, pooled SD, association offsets, the baseline flag and the Q1 NaN;
- the two-sided envelope (largest excess 0.0286 m).

**What it reported, and the response:**

| # | Finding | Response |
|---|---|---|
| 1 | Brake release could precede a hidden later OFF→ON→OFF pulse (verified on LEC lap 16, Z5) | **Fixed.** The release bracket extends to the first known OFF at or after the widened onset, or is "ambiguous". Regression test |
| 2 | Full throttle "absent" when a start could hide in a gap straddling the zone end | **Fixed.** Such a gap sets a feasible earlier start ("ambiguous"). Regression test |
| 3 | Run-level support conflated empty and single-lap runs | **Fixed.** Counts reported separately (7 items with an empty run, 11 with a single-lap minimum, 14 with any single-lap run) |
| 4–6 | "Every segment" and "every lap" over-claims; stale numbers (13.3 m, 112 ms, −56.5 ms, 4.3 km/h, 7 of 8); the gallery's exit sentence; protocol D6 detail; the methodology wording; the M04 exception in report §13 | **Corrected** in every affected document and in the M05-02 caption |
| 7 | Archived result files were CRLF in the working tree; the archived prose copies had added notes | **Fixed.** Result files were rewritten from the `2464abc` blobs (0 hash mismatches); the notes moved to the archive README |

**Bounded verification** (job `task-mwxeni7b-8wdpor`). Scope: only fixes 1 and 2; it is not a further review cycle (protocol §7).
- **Confirmed:** both counterexamples close, including LEC lap 16 Z5.
- **Three narrower edge cases reported:**
  - a release bracket relabelled "widened" although unchanged (16 rows);
  - a full-throttle gap that starts before the minimum and spans the zone end, still read as "absent";
  - with no zone-end crossing, a gap too short for a 0.5 s run read as "ambiguous".
- **Fixed by the implementer afterwards, test-first, from Codex's exact counterexamples:** the label only changes when the bracket grows; the part of a gap after the minimum is checked; the sustain feasibility test is applied when there is no crossing. Three regression tests.
- **Closure review** (job `task-mwxrmnpe-ifxukz`). The owner authorized one read-only closure review of these three fixes only, as a stated exception to the bound of three cycles. Verdict: **"CLOSURE: VERIFIED"**.
  - **Method.** Codex rebuilt each pre-fix condition in memory and showed that each regression test fails at its assertion under the old rule and passes under the current code. It also probed adjacent cases: an unchanged against a grown bracket, gaps at, before and across the minimum and the zone end, and the tolerances of the feasibility test.
  - **Fix 1: verified.** Reverting it restores exactly the 16 spurious "widened" release labels (32 against 48). Bracket values are unchanged.
  - **Fix 2: verified, with a caveat (below).**
  - **Fix 3: verified.**
  - **Published results.** A read-only replay from the saved bundles reproduced every corrected table: 640 method-level contrasts, 160 verdict rows, 60 downstream contrasts, 15 downstream verdicts, and 40 + 10 zone-time rows (tolerance 1e-11). It also reproduced the widened counts (56 / 32 / 92 / 102). The three fixes change no verdict. Fixes 2 and 3 change none of the 600 descriptor rows; Fix 1 changes only the 16 labels.
  - **Methodological concern (low severity, pre-existing, not blocking).** The "truncated" full-throttle rule inherited from M04 ("or to the zone end") sets no minimum duration:
    - a known full sample exactly at the zone end qualifies with zero elapsed time;
    - a hidden start with any positive time before the zone end makes the start "ambiguous".

    This did not occur at Baku: the two published truncations have about 0.12 s and 0.14 s remaining. It is recorded as a limitation; a minimum truncated duration would need a protocol amendment.
  - **Not covered by the closure review:** FastF1 ingestion, the figures, the bridge stress tests and the perturbation sweep. Codex's sandbox could not run the two tests that need a writable temporary directory; they pass locally (303 passed).

**Disagreements:** none outstanding. Codex and the implementer agree on every finding above. The pre-existing M04 battle C `corner_markers.csv` is kept unchanged by owner decision (§8).

## 10. What this means for M05 and future validation

- **What still holds.** M05 still establishes which corner behaviours repeat across the laps of this session. That holds for the entry and approach speeds and for the T16 gear choice, and in every segment. The T16 downstream gap also repeats.
- **What changed.** Its statistical language is corrected to a descriptive relabelling reference, and one downstream claim is withdrawn.
- **What future work needs:**
  - registration that is robust to car-feed gaps;
  - driver-specific bias correction at the official lines;
  - independent sessions, under a frozen validation protocol, for any inferential claim.

**Independent verification:** the last three edge-case fixes were verified by a Codex closure review (§9b). The truncation rule's missing minimum duration remains a low-severity limitation.

**M06 remains unauthorized.**
