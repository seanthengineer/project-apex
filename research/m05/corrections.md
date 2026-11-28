# M05 scientific corrections

I preserve these corrections because they materially change what the repeated-lap evidence supports. This is an account of the **numerical methods and results**, not an administrative review history.

## Why correction was necessary

The original registration path could integrate speed from frozen car-feed samples before those samples were excluded. Another path interpolated downstream speed across deleted observations. Either behavior can create apparently precise comparisons unsupported by the underlying feed.

## Corrected method

1. **Remove frozen samples before registration.** Registration and descriptor calculations receive the cleaned observations rather than speeds known to be stale.
2. **Treat data gaps as unknown.** A brake/throttle transition or downstream speed cannot be inferred as if two observations on opposite sides of a removed interval were adjacent.
3. **Enforce sample support for all methods.** A purported all-method separation must exist with valid observations under each required registration.
4. **Report the permutation calculation descriptively.** Laps from the same run or tyre set are dependent; simple relabelling does not rule out lap-to-lap variation.

## Effect on findings

| Result | Revised conclusion |
|---|---|
| Supported repeated corner contrasts | The 11 reported separations remain as descriptive evidence within the sampled laps |
| T16 following straight | Russell's greater speed at the supported +400 m location remains across the eligible laps |
| T11–T12 at +200 m | The earlier all-lap separation does **not** hold after cleaning and all-method checks; I classify it as unresolved |
| Corner-time allocation | All operational-zone time differences remain unresolved |
| Braking and throttle event claims | Gaps widen uncertainty brackets; hidden transitions are not invented |

## Verification

I preserve the corrected figures, numerical tables and regression fixtures in the [M05 research artifacts](../../docs/research/m05/README.md). The [repeatability tests](../../tests/repeatability/README.md) and [corner gap tests](../../tests/corners/README.md) check the corrected logic.

The original revision remains available in Git history. The published findings must follow the corrected data, not a historical image or uncorrected claim.
