# Qualifying selection tests

I test the sporting interpretation before trusting any telemetry comparison. The code must find the pole battle, the Q2 advancement boundary and the Q1 advancement boundary using the applicable field size and qualifying segment.

Tests cover classifications with ties or missing times, deleted laps, lap-identity evidence, invalid or ambiguous time matches and deterministic selection. The Baku reference fixture protects known results; cache-dependent checks need the local session source.

Run: `python -m pytest -q tests/qualifying`. See [M03 battle discovery](../../docs/research/m03/README.md) for examples, ranked fields and the official-timing context.
