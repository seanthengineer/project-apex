# Data acquisition and provenance

I select the exact Grand Prix qualifying session, then identify which provider records are needed to reproduce the intended comparison.

For each real session I record the season, Grand Prix, session identifier, driver/car identifiers, deciding lap numbers, source version and relevant official FIA classification. A classification verifies the sporting result; it does not independently validate the physical precision of a telemetry position or local corner time.

I use FastF1 as the primary telemetry source. Caches remain local and excluded from Git. Small derived evidence and source fingerprints may be published when allowed; full FIA documents and credentials are not copied into the repository.

I check whether the selected source contains enough timing, car, position and flag data before drawing comparisons. Missing data produces an explicit limitation, not substituted observations.

See [reproducibility](reproducibility.md) and the [FIA source policy](../data/reference/fia/README.md).
