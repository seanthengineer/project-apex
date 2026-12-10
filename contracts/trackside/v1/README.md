# Trackside v1 coordination checkpoint

The JSON Schema files define the frontend wire contract. Use `fixtures/workstation.json` for Claude Code development or Playwright request interception. The keys under `responses` are API paths relative to `/api/trackside/v1`, including query strings. Choose the matching response for GET. Simulate POST with HTTP 202 and the job envelope. Use the corresponding comparison envelope as the successful result. The fixture includes Official Battle, free and swapped pairs, unequal durations, a sample gap, missing markers and aero, a withheld observation, a rejected battle and a temporary error.

Display **Synthetic development data** whenever `provenance.data_kind` is `synthetic`. These values and the circuit are generated for interface development. All rights-gated provider material stays outside the fixture.

Regenerate with `python scripts/trackside_contract.py` from the installed backend environment.
