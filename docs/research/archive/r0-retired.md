# R0: provider timing labels in held-out scoring

**Status: UNRESOLVED | INVESTIGATION RETIRED** (project owner decision, 3 December 2026, M09 finalization).

No new R0 experiment was run for this record. It summarises M06, M08 and M08A. R0 is not reopened without a new authorisation.

## 1. What R0 investigated

M06 scored its registration methods by withholding the official S1 and S2 timing lines and predicting when each lap crossed them. FastF1 derives each lap's start and finish times partly from the same provider sector messages that define the withheld labels. R0 asked whether a provider error in a sector time could reach both the prediction and the label it is scored against. If it could, held-out errors would look better than they are.

## 2. The timing errors R0 qualifies

The held-out errors below are empirical errors **at a withheld official timing line**, on development data:

| Study | Method | Error |
|---|---|---|
| M02b, Suzuka 2025 | D | SD 33.5 ms |
| M02b, Suzuka 2025 | E-path | SD 39.7 ms |
| M04, Baku 2026 | D | SD 56.9 ms |
| M04, Baku 2026 | E-path | SD 50.2 ms |
| M06, 12 circuits | K0 | circuit-weighted RMS 61.5 ms |
| M06, 12 circuits | D | circuit-weighted RMS 91.1 ms |

R0 asks whether these errors are trustworthy, not how large they are.

**A separate unexplained term.** M02b also found that E-path's stated uncertainty needed an empirical term of about 40 ms. Its proposed explanation (noisy official timing events) was contradicted: D and E-path errors correlate at only 0.18. That term remains unexplained. It is distinct from R0 and equally retired from active investigation.

## 3. What was established

- **M08:**
  - K0 barely responds to its own lap's label error: at most 0.21 ms with ordinary folds.
  - D moves by up to 432 ms, but not in proportion to the error on average. On single circuits it absorbs the label (about +0.18 at Portimão and −0.16 at Paul Ricard); these cancel in a pooled slope.
  - An S2-only error on every lap emptied the scored cohort on all four circuits tested: selection under that intervention.
  - The pooled linear label pathway is bounded.
- **M08A:**
  - Simulated label errors make FastF1 re-derive lap boundaries. K0's target-lap prediction moves by at most 0.21 ms; D follows the boundaries, and at Portimão and Paul Ricard its mean change kept the same sign at every tested error level (±20, ±50, ±150 ms), by tens of milliseconds.
  - Labels can also move through S3 values and repeated messages.
  - At COTA 2018 the largest residual errors sit on 13 target laps whose position stream disagrees with the official line (K0 4.2 s RMS on those laps, 74 ms on the other 84).

## 4. What remains unexplained

From the M08 record, never completed:
- a complete source audit;
- receipt-only S1 and S2 errors, S3 errors, and incomplete, repeated or imputed sector writes;
- FastF1's per-driver time alignment and red-flag starts;
- deletion matching, and the scoring pathway through failure penalties;
- a sign-, size- and circuit-specific bound for D;
- a counterfactual on a session like COTA 2018;
- a fresh independent review.

The cause of COTA 2018's poor accuracy on unflagged laps is also unexplained.

## 5. Why precise corner-time attribution is not supported

- **All timing evidence is at sector level.** A withheld line tests accuracy only at that line. Accurate sector totals do not certify corner times, because local errors can cancel (M06).
- **Registration methods disagree locally.** They differ by 10 to 23 m at Baku's slow corners. With δt = δσ / v, that is worth roughly 360 to 1,200 ms at 70 to 100 km/h (M04).
- **The error estimates themselves may be optimistic.** With R0 unresolved, even the line errors cannot be bounded.

So corner, zone and section time allocations stay **Unavailable** ([publication policy v2.0](../../../engineering/publication-policy.md)), and no error from this section is used as a ± margin ([uncertainty specification](../../../engineering/measurement-uncertainty.md)).

## 6. What remains usable

R0 restricts held-out timing accuracy, method comparisons and temporal advantages. It does not reach the following ([evidence governance](../../../engineering/evidence-governance.md)):
- cleaned speed traces and station speeds;
- minimum sampled speeds;
- gears;
- braking, lift, pickup and full-throttle locations, with their envelopes and the target-lap integrity check;
- repeated-lap contrasts and downstream speed profiles;
- official lap times, sector times and classification.

Speed, braking, throttle, gear and corner-comparison features may proceed. R0 does not block them.
