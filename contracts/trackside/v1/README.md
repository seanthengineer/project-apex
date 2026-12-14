# Trackside v1 coordination checkpoint

The JSON Schema files define the frontend wire contract. Use `fixtures/workstation.json` for Claude Code development or Playwright request interception. The keys under `responses` are API paths relative to `/api/trackside/v1`, including query strings. Choose the matching response for GET. Simulate POST with HTTP 202 and the job envelope. Use the corresponding comparison envelope as the successful result. The fixture includes Official Battle, free and swapped pairs, unequal durations, a sample gap, missing markers and aero, a withheld observation, a temporary error and the exploratory cases below.

Exploratory access (additive, `schema_version` stays 1):

- `Lap.kind` (`timed`, `out_lap`, `in_lap`, `no_time`) and `Lap.validity` (`valid`, `deleted`, `unverified`) describe a lap. `Lap.reasons` are short notes, never gates. `Lap.selectable` is true when the lap has a lap time or car samples. The fixture has a deleted lap, an unverified lap, an out lap and a lap with neither time nor samples (not selectable).
- `Battle.derivation` is `discovery` or `provider_fallback` (battle C, built from the provider classification). `Battle.status` `rejected` means a deciding lap could not be identified (battle B, ambiguous).
- `Comparison.durations` gives the replay length per role: the provider `lap_time` or the span the car samples cover (`telemetry_coverage`, see the out lap comparison). `Comparison.alignment` gives `research`, `approximate`, `speed_scaled` or `unavailable` per role (the fallback battle has one approximate role).

Spatial tiers and approximate values (additive, `schema_version` stays 1):

- `Reference.tier` says how the circuit was built: `research` (laps of other teams), `relaxed` (laps of all teams) or `relaxed_any` (any lap with position data). The fallback comparison in the fixture uses a relaxed reference. The reference is available whenever any tier works, whether or not the selected laps align.
- `Comparison.alignment` is decided per role and independently: one role can be `research` while the other is `approximate` (position-projected), `speed_scaled` (distance scaled from speed only) or `unavailable` (elapsed telemetry only). Only roles with a distance axis appear in the distance series; the other role is `null` there (comparison `synthetic-elapsed-v1`). Each non-research role adds one short note (`alignment_approximate_B`, `alignment_speed_scaled_A`, `alignment_unavailable_B`).
- Observations show approximate values with their level instead of withholding them. A member value is `measured` when it is qualified and its lap is on the research path, otherwise `exploratory` with the limitation `Approximate.`; a measurement with removed or bridged car samples stays `unavailable`. A pair with a direction that holds under every alignment method is `measured`; one that does not is `exploratory` with its value and range; one whose methods disagree on the direction (`reversed`) is `exploratory` with no value and its range; one within the resolution has no value (`No resolved difference.`). Values are rounded to the quantity `resolution` (range ends outward).
- `corner_time` is a zone-time estimate (`Zone time (approximate)`, ms, resolution 10) for scopes `A`, `B` and `pair` (A minus B, positive when A is slower). It is always `exploratory` when present, never an official split, and `unavailable` where a zone boundary falls in removed or sparse car samples.
- A zone whose measurements fail carries only its zone time and the reason `zone_unavailable`; other zones are unaffected.
- `SessionSummary.availability` still lists `restricted` for compatibility, but the backend never emits it.
- `Lap.context.weather` carries per-lap FastF1 weather (`air_temp_c`, `track_temp_c`, `humidity_pct`, `pressure_mbar`, `wind_speed_ms`, `wind_direction_deg`, `rainfall`) associated by session timestamp, or `null` when weather data is unavailable. Individual unavailable channels are `null`.

Display **Synthetic development data** whenever `provenance.data_kind` is `synthetic`. These values and the circuit are generated for interface development. All rights-gated provider material stays outside the fixture.

Regenerate with `python scripts/trackside_contract.py` from the installed backend environment.
