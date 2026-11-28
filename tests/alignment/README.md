# Alignment tests

I test whether different laps can be compared on a common circuit reference without silently introducing timing or position errors.

The tests cover basic time-delta arithmetic, synthetic known-answer geometry, reference construction, method E and simpler baselines, banded paths, smoothing, input-quality guards and official timing-line consistency.

A valid numerical method must preserve units, sign convention and monotonic time. It must also expose uncertainty when irregular sampling or positional ambiguity prevents a precise local comparison.

Run: `python -m pytest -q tests/alignment`. The [M02 research chapter](../../research/m02/README.md) explains why I performed these tests and what the development experiments established.
