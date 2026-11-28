# FIA qualifying classification provenance

I use official FIA final qualifying classifications to establish the sporting results behind Project APEX's qualifying battles. These records identify classified drivers, segment times, positions and, when present, the local time of day at which a result was set.

## Source and redistribution

I link to the FIA documents and record source fingerprints to identify exactly which record I used. I do **not** commit complete FIA timing sheets or unlicensed transcriptions. Full local reference data belong in the ignored `data/reference/fia/local/` directory.

For the initial **2026 Azerbaijan Grand Prix qualifying** study, the reference is **FIA Document 51, Final Qualifying Classification**:

[Official FIA PDF](https://www.fia.com/system/files/decision-document/2026_azerbaijan_grand_prix_-_final_qualifying_classification.pdf)

SHA-256 of the reference document:
`48d1249cf27670429c9d71ff31b31f189f436ed04507dadb9940efbc6496b2a8`

## Comparison procedure

I compare driver identity, segment times, qualifying positions and deciding-lap set-time evidence with the timing provider. A difference is recorded and investigated rather than silently accepted. Official classifications establish the race result; they do not independently validate reconstructed telemetry positions or exact local corner times.

A minimal public reference fixture is available at [the Baku benchmark](../../../tests/qualifying/data/baku2026_benchmark.json). M07 extends FIA classification verification across the sessions supported by its own reviewed evidence.

## Local data policy

I store source URLs, versions and fingerprints with the analysis. I keep credentials, full source transcriptions and downloaded timing documents out of Git. I disclose unresolved verification rather than claiming an unavailable document was checked.
