# Trackside v1 coordination checkpoint

The JSON Schema files define the frontend wire contract. Use `fixtures/workstation.json` for Claude Code development or Playwright request interception. The keys under `responses` are API paths relative to `/api/trackside/v1`, including query strings. Choose the matching response for GET. Simulate POST with HTTP 202 and the job envelope. Use the corresponding comparison envelope as the successful result. The fixture includes Official Battle, free and swapped pairs, unequal durations, a sample gap, missing markers and aero, a withheld observation, a temporary error and the exploratory cases below.

Exploratory access (additive, `schema_version` stays 1):

- `Lap.kind` (`timed`, `out_lap`, `in_lap`, `no_time`) and `Lap.validity` (`valid`, `deleted`, `unverified`) describe a lap. `Lap.reasons` are short notes, never gates. `Lap.selectable` is true when the lap has a lap time or car samples. The fixture has a deleted lap, an unverified lap, an out lap and a lap with neither time nor samples (not selectable).
- `Battle.derivation` is `discovery` or `provider_fallback` (battle C, built from the provider classification). `Battle.status` `rejected` means a deciding lap could not be identified (battle B, ambiguous).
- `Comparison.durations` gives the replay length per role: the provider `lap_time` or the span the car samples cover (`telemetry_coverage`, see the out lap comparison). `Comparison.alignment` gives `research`, `approximate`, `speed_scaled` or `unavailable` per role (the fallback battle has one approximate role).
- `SessionSummary.availability` still lists `restricted` for compatibility, but the backend never emits it.

Display **Synthetic development data** whenever `provenance.data_kind` is `synthetic`. These values and the circuit are generated for interface development. All rights-gated provider material stays outside the fixture.

Regenerate with `python scripts/trackside_contract.py` from the installed backend environment.
