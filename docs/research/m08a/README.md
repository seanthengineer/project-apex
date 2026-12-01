# M08A gallery: evidence governance and measurement integrity

All four figures use real FastF1 telemetry, with one exception: M08A-04 summarises the evidence registry. The data comes from development sessions and from M08 prospective sessions that are now previously exposed. **None of this is independent validation.** Each caption states what the figure does and does not establish. The full record is in the [report](report.md).

## M08A-01: where the position stream puts the car when the official line is crossed

[![K0 per-line error against the position displacement at the official line time](figures/m08a_01_line_displacement.png)](figures/m08a_01_line_displacement.png)

On 2,433 scored laps, K0's error at a withheld timing line tracks the error implied by where the position stream places the car at the official time (r ≈ 0.92). Both sides share the official time and the position feed, so this is a consistency check, not independent evidence. The blue points are laps where that displacement is under 50 m; the orange crosses are COTA 2018 laps whose position disagrees with the official line by more than 50 m at either proxy line.
- **Shows:** on the evaluated laps, K0's per-line error tracks the discrepancy implied by the position at the official line time. Both measurements use the position feed and the official timing.
- **Does not establish:** which record is wrong, or what causes the unexplained ~40 ms term. The line positions read official interior times, so they serve for evaluation only.

## M08A-02: COTA 2018 after the reference was repaired

[![COTA 2018 K0 duration errors on screened folds, by the lap's own position integrity](figures/m08a_02_cota_target_laps.png)](figures/m08a_02_cota_target_laps.png)

With M08's screened folds, K0's duration error is 74 ms RMS on the 84 laps whose position at the official S1 and S2 times lies at or below the 50 m proxy threshold, and 4,190 ms RMS on the 13 laps above it. The triangles mark the label-free target-lap flags.
- **Shows:** after reference screening, the largest errors are concentrated on laps with large position-versus-official-line disagreement; large residuals remain on those laps after the reference was screened.
- **Does not establish:** a valid exclusion policy. The flags miss 3 of the 13 laps above the threshold and flag 34 of the 84 at or below it.

## M08A-03: how D and K0 respond to a provider label error

[![Mean change of D's and K0's predicted duration per applied label error at Portimão and Paul Ricard](figures/m08a_03_d_response.png)](figures/m08a_03_d_response.png)

Label errors are written into the raw TimingData, and FastF1 re-derives the laps from it. At each tested error level, D's **mean** target-only duration change was negative at Portimão and positive at Paul Ricard. K0's target-only prediction moved by at most 0.21 ms.
- **Shows:** D's per-circuit slopes of about ±0.17 summarise a non-proportional response through the re-derived lap boundaries; opposing circuit responses can attenuate the pooled linear slope.
- **Does not establish:** how often such errors occur in real data, or that M06's contrast was contaminated.

## M08A-04: which concern reaches which claim

[![Claims against concerns with the derived eligibility](figures/m08a_04_claim_matrix.png)](figures/m08a_04_claim_matrix.png)

Each row is a registered claim and each column an open or mitigated integrity concern. A coloured cell gives the ceiling the concern imposes, and a grey cell marks a concern the claim relieves through its mitigation check. The last column is the derived eligibility.
- **Shows:** restriction is dependency-local. The unresolved label pathway reaches timing and comparison claims, but no direct speed, gear or classification observation.

## Records

- **Specifications:** [protocol v2.0](protocol-v2.md) (frozen, with [hashes](protocol-v2.sha256)) · [dataset ledger](dataset-ledger.md) · [evidence registry](evidence/registry.json) · [governance specification](../../../engineering/evidence-governance.md)
- **Results:** [`results/`](results/), with [MANIFEST.json](results/MANIFEST.json)
