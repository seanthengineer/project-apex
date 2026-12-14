# M06: Cross-circuit registration accuracy

[Project APEX](../../README.md) · [Research index](../README.md) · [Milestones](../../milestones/README.md) · [Previous: M05](../m05/README.md) · [Next: M07](../m07/README.md)

## Abstract

I investigated whether spatial registration methods can reconstruct official sector durations reliably across different circuits. The goal is to measure the **error in the inferred time coordinate**, rather than assume that a visually smooth telemetry overlay gives accurate corner timing.

## Research question

How much does the timing-reconstruction error vary by circuit and method, and can the observed performance support precise two-driver corner-time conclusions?

## Data and methodology

The development study uses **12 circuits** and qualifying laps from multiple seasons. I compare reconstructed S1-to-S2 elapsed durations with the official sector duration, using appropriate held-out timing-line procedures and circuit-level summaries.

I test method behavior under clock offsets, missing data, reference changes and negative-control cases. I separate development error from independent validation, which requires its own protected evaluation.

## Results

| Measurement | Development finding |
|---|---|
| Circuit-weighted RMS, candidate K0 | Approximately **61.5 ms** |
| Circuit-weighted RMS, frozen Method D | Approximately **91.1 ms** |
| Circuit comparison | K0 has the lower error on **10 of 12 circuits** |
| Principal restriction | An unresolved source-leakage pathway prevents independent validation |
| Corner-time conclusion | Accurate sector totals do not certify local corner-time estimates |

These results describe the development sample. They do not establish a validated accuracy guarantee for a new circuit or an individual corner.

### Across the circuit set

[![S1-to-S2 reconstruction accuracy across circuits with uncertainty and failure details.](../../docs/research/m06/figures/m06_08_cross_circuit.png)](../../docs/research/m06/figures/m06_08_cross_circuit.png)

*The same method does not perform equally on every circuit. The apparent average advantage partly reflects operational failures of Method D.*

### Why plausible predictions can be wrong

[![Examples of reconstructive failure despite visually plausible timing traces.](../../docs/research/m06/figures/m06_17_plausible_but_wrong.png)](../../docs/research/m06/figures/m06_17_plausible_but_wrong.png)

*Good-looking registration is not evidence of exact local timing.*

### Sector agreement is insufficient for corner claims

[![Synthetic example where local timing errors cancel at the sector boundaries.](../../docs/research/m06/figures/m06_18_sector_vs_corner.png)](../../docs/research/m06/figures/m06_18_sector_vs_corner.png)

*The sector boundary error can be zero while intermediate corner errors remain substantial. This figure is a synthetic demonstration, not measured car-to-car timing ground truth.*

## Interpretation

The M06 tests established important failure modes, measurable errors and a narrower range of defensible timing claims. I do not promote the development winner into a validated local-time method merely because it scored better in this sample. The unanswered validation question remains a scientific limitation.

## Further evidence

- [Complete M06 technical report](../../docs/research/m06/report.md)
- [All 19 figures and development observations](../../docs/research/m06/README.md)
- [Cross-circuit tests](../../tests/validation/README.md)
- [Measurement limitations](../../engineering/limitations.md)
