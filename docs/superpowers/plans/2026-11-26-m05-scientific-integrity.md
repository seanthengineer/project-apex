# M05 scientific-integrity correction: plan (26 Nov 2026)

**Authority:** owner assignment of 26 Nov 2026 ("M05 Scientific Integrity Correction and Permanent Independent Review Engineering Protocol"). Local work only: no commit, push, merge or M06.

**Defect register:** the independent Codex audit of 26 Nov 2026 (job `task-mwxa8ai7-cmwox7`, Codex session `01a216f0-e7f3-73a1-a4f0-375baee95313`), findings F1–F7.

**Branch:** `fix/m05-scientific-integrity`, from `2464abc`.

## Reproduced before planning (from the saved M05 bundle, read-only)

- **F1:** re-registering each lap from the retained car samples changes zone times by up to **90.70 ms (RUS lap 8, B)**, **117.6 ms (RUS lap 25, B)** and **8.0 ms (E-path)**. C and D change by ≤ 0.13 ms, because they use the position feed.
  - Position samples never repeat during removed frames (0 of 102 removed car samples), so the position feed is not frozen.
- **Removed frames.** There are 31 interior runs. The gap between the retained neighbours is a median of 1.12 s and up to **2.32 s**. Raw in-lap car sampling: median 0.24 s, p99 0.56 s, max 1.24 s.
- **Out-of-range throttle:** a single sample in the cohort (RUS lap 21, 104 %), inside a frozen frame.

## Design

### G. Gap bookkeeping (new `apex.corners.gaps`; `drop_samples` records removed times)

- `drop_samples` stores the removed car-sample times in `meta["removed_car_t"]`, merged across repeated calls.
- `removed_between(tel)` returns a bool array of length n − 1: True where removed samples lie strictly between retained samples k and k+1. Without removed samples it is all False.
- **M04 must not change.** Every new behaviour below triggers only where samples were removed, or where throttle is out of range. M04 tables are checked byte-for-byte by recomputing the M04 pair descriptors.

### F1. Registration after removal

- **Primary:** register every lap on `drop_samples(raw, unreliable)`. The speed integral then bridges each removed interval linearly in time. Positions and anchors are unchanged.
- **Bridge sensitivity:** two extreme monotone reconstructions, used for **registration only** and never for descriptors:
  - **hold-before:** v = v_prev across the gap, then a step;
  - **hold-after:** a step to v_next at the gap start.

  If the true speed is monotone in the gap, its integral lies between these two. The full verdict pipeline is re-run under each, and any verdict that changes is labelled bridge-sensitive.
- **Station of every raw sample** comes from the cleaned track, for the audits.

### F3. Interpolation support

- `speed_at` gets `removed_after` (per input sample). A target is unsupported (NaN, with reason "bridged") if its two bracketing finite samples have removed samples or NaN-speed samples between them.
- It also returns the bracket spacing.
- The pre-specified 60 m nearest-sample rule is kept.
- **Sensitivity:** a bracket-spacing cap on raw gaps (none / 60 m / 40 m).
- The same rule applies in `zone_events` to exit-reference speed, zone-end speed and the 1 s exit-acceleration endpoint. These are NaN only where the bracket spans removed samples.

### F4. Descriptor continuity (`apex.corners.descriptors`)

A transition bracket may span removed samples when its two endpoints have **opposite** known states: the transition lies inside the bracket. An event becomes **ambiguous** (NaN plus an ambiguity flag) when removed samples, or unknown throttle, could hide a later or earlier transition that would supersede it:

- **lift and pickup** (last-type before a reference sample): ambiguous if a gap or unknown state lies between the bracket's hi sample and the reference;
- **brake on** (last off→on before the minimum): ambiguous if a gap lies between k_on and the minimum;
- **brake off** (first on→off after brake on): ambiguous if a gap lies before its bracket;
- **full throttle (sustain):**
  - a known not-full sample inside [t_f, t_f + sustain] rejects the candidate, as before;
  - otherwise, if any gap or unknown throttle lies between f and the first sample at or after t_f + sustain (or the zone end), the event is ambiguous;
  - a gap between the minimum and f also makes it ambiguous, since a sustained full period could be hidden;
- **out-of-range throttle** is unknown, never 0 % and never "not full";
- **acceleration** (peak deceleration) is computed per contiguous block between removed intervals;
- **time shares** exclude intervals that span removed samples;
- **sampled extremes** (approach max, minimum): they remain sampled values. A separate diagnostics function (M05 only, so the M04 schema is unchanged) records the gap count in the entry window and whether a gap is adjacent to the minimum. A sensitivity check excludes the flagged laps.

### F7. Failure paths

- `zone_events`: no finite speed in the zone gives status "no valid speed".
- `lap_zone_table` returns a fixed column schema.
- M05 aggregation: "too few laps" and unsupported stations become NaN, never 0 ("overlapping"). Empty profiles are reported as "unsupported" without raising an error.

### F2. Exchangeability (interpretation plus a restricted reference)

- Keep the lap-level 1/6,435 and 1/1,200 counts as exploratory relabelling references, renamed as such everywhere.
- **Add a run-level reference.** The unit is a driver's run on one soft set (RUS 3, LEC 3): run median per descriptor, separation of run medians under all four methods, and the exact count distribution over:
  - C(6, 3) = 20 unrestricted run relabellings (smallest attainable p = 1/20);
  - 2³ = 8 within-segment swaps (smallest attainable p = 1/8).
- This shows how few independent units exist. It is not a more favourable test.
- Remove "rules out lap-to-lap variation" from every document.

### F5. Dependent methods, threshold and wording

- **Agreement wording:** "agreement across four related registrations (a sensitivity check), not four confirmations".
- **Driver-specific station-shift sensitivity:** shift every LEC station by δ ∈ {−5, −3, +3, +5} m under all methods, re-run descriptors and downstream speeds, and report which "exceeds" and downstream separations survive.
  - 3 m is the C offset difference observed at S2; 5 m is generous.
- **104 ms:** described as a model-based resolution screen under independent errors. Since all 10 zones are already unresolved, a bias term can only raise the threshold, so no verdict can change.
- **"Not carried from the corner exit"** becomes "the gap emerges between the reference exit and +400 m".

### F6. T15 wording

"RUS's maximum sampled speed before detected deceleration was 9 km/h higher (median), with overlapping sampled minimum speeds." The fixed-station approach speed (+8.6 km/h, 0/4 methods separated) is reported separately.

## Preservation

- Copy the 15 Nov results, figures, README and report to `docs/research/m05/archive/2026-11-15-original/` before regenerating.
- Protocol §1–8 and change record B1–B6 stay verbatim; a new section D adds the dated amendments.
- New dated record: `docs/research/m05/correction-2026-11-26.md`.

## Codex plan review (cycle 1, job `task-mwxbh0hb-kqknrv`): "proceed with changes"

Every point is accepted. The design changes are below.

1. **Event semantics.** These are implemented as an explicit gap-aware opt-in (`GapPolicy`, used by M05 only; the M04 code path is unchanged).
   - **Known-state sequence.** Each channel's events are found on the sequence of samples whose state is known. An interval between consecutive known samples is **unobserved** if it contains:
     - removed samples;
     - unknown-state samples (out-of-range throttle);
     - or a spacing longer than the cadence limit.
   - **Last-type events** (lift, brake on, pickup) use the last observed A→B pair before the reference sample X.
     - The bracket's hi is extended to the first known B sample after the last unobserved interval before X.
     - The lo cannot move earlier: an observed A→B pair proves a transition at or after it.
     - With no observed pair: "ambiguous" if any unobserved interval lies in the window, "absent" otherwise.
   - **Brake off** is searched after the brake-on bracket's hi, which is exact.
     - Its lo moves back to the start of the first unobserved interval after that point.
   - **Dependent outputs.**
     - Deceleration onset is [min lo, min hi]. If either component is ambiguous, the onset is ambiguous.
     - The approach-speed window ends at the onset's lo, and the approach speed is NaN if the onset is ambiguous.
     - Brake duration bounds come from the widened brackets.
     - Peak deceleration is NaN if the onset is ambiguous.
2. **Sustained full throttle.**
   - **Confirmed:** known-full samples from f up to the first known sample at or after t_f + sustain, contiguous under the cadence limit (0.6 s, about the p99 of raw in-lap spacing), with no unobserved interval in between.
   - **Truncated:** the zone ends first.
   - **Left-censored:** f is the minimum-speed sample.
   - **Feasible hidden starts:** an unobserved interval or unconfirmed full sample before f is a feasible start if no known not-full sample lies in its sustain window. Such a start widens the lo to the known sample before it.
3. **Bridging.** The linear bridge is the primary **model estimate**; the hold and kinematic profiles are named stress tests.
   - **Gap audit:** the position-derived progress across each gap (methods C and D, from the independent position feed), compared with the linear bridge, against same-duration intervals without gaps as a baseline.
   - **Independent per-gap variation:** for B, closed-form adversarial bands per target; for E-path, superposition of single-gap responses.
   - **T11–T12 +200 m** is checked explicitly.
4. **One support rule** for speed interpolation, derivative and parabola support, applied to tables and figures.
   - It is broken by removed samples or NaN speed between time-adjacent finite samples. Exact sample hits are kept.
   - **Second-pass suspect samples** are folded into the removal mask until it stops changing, and audited.
   - The 60 m nearest-sample rule stays. Spacing caps are a sensitivity check.
5. **F2.**
   - **Run-level enumeration:** descriptive; smallest attainable p values 2/20 and 2/8.
   - **Preferred evidence:** paired segment contrasts with push counts, tyre ages and leave-one-segment-out.
   - **Lap-level tail fractions:** recomputed on the corrected outputs. 1/6,435 and 1/1,200 are kept as historical values.
6. **F5 station perturbations.**
   - **Shifted:** either driver, by a constant or by an anchor-respecting tent that is 0 at the anchored lines for D and E-path.
   - **Reported:** the smallest shift that breaks each headline verdict.
   - **Timing screen:** re-run first; the bias argument applies only to a non-negative increment.
7. **M04 integrity.** The fixed schema and the new behaviour exist only in the opt-in. M04 battles A and C are recomputed and compared byte-for-byte with their published results, including calibration and sensitivity tables.
8. **Partial support.**
   - **Profiles:** `classify_profile` needs a supported exit for exit-relative classes; an unsupported exit gives "exit-unsupported".
   - **All-method verdicts:** need all four methods with support; otherwise "unsupported".
   - **Guards:** for the association table and zone timing.
9. **Prose** is regenerated from the corrected tables.

## Codex implementation review (cycle 2, job `task-mwxcwwnr-y95ul0`): "fix then document"

**Accepted and fixed:**
1. Bridge envelope built from both directions under both limits, checked against mixed scenarios.
2. Brake release searched from the last known ON sample.
3. Full-throttle end taken from the zone-end crossing time.
4. A real second-pass test, a checked fixed point and unusable-lap handling.
5. Figure traces broken at gaps; pooled SD from per-station counts.
6. Gap audit described as a consistency check; run-level support counts reported.
7. Documentation fixes.

Details in the [correction record §9a](../../research/m05/correction-2026-11-26.md#9a-cycle-2-findings-and-responses).

## Verification

- TDD regression tests for each defect:
  - F1: registration uses retained samples;
  - F3: bridged target;
  - F4: 0.75 s sustain case, hidden brake transition, out-of-range throttle, block-wise acceleration;
  - F7: empty, edge and fully masked inputs.
- Full pytest and ruff.
- Original-versus-corrected tables.
- Sensitivity tables: bridge, shift, bracket cap, flagged-lap exclusion.
- M04 byte-identity check.
- Link and image check; no prohibited files.
