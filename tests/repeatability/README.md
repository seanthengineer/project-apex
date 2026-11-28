# Repeatability tests

I test whether apparent differences between two drivers persist across eligible qualifying laps rather than arise from a single unusual attempt.

The suite checks lap inclusion rules, empty and small cohorts, permutation relabelling references, leave-one-lap-out stability, downstream sample support, profile classifications, timing bounds and all-method comparison verdicts.

Tests also protect the permanent rule that frozen samples must be removed before registration and must not be bridged by interpolation.

Run: `python -m pytest -q tests/repeatability`. See [M05](../../docs/research/m05/README.md) for the experiment and limitations of interpreting repeated laps.
