# Corner-analysis tests

I test the path from two selected telemetry laps to a shared circuit reference and usable corner descriptors.

The suite covers reference geometry, position registration, speed and acceleration derivation, sampled braking and throttle transitions, frozen car-feed frames, gaps that cannot be bridged, minimum-speed support, gearing, flag exposure and exact official-sector accounting.

A valid test must reject unsupported interpolation and distinguish an observed transition from a transition that could have happened inside an unseen interval.

Run: `python -m pytest -q tests/corners`. See the [M04 corner atlas](../../docs/research/m04/README.md) for the full measurement definitions and visual examples.
