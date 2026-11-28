# Research methodology

This document describes the common procedure I use when turning qualifying timing and telemetry into inspectable engineering results. Each research chapter supplies its own precise inclusion rules, numerical settings and outputs.

## 1. Identify the sporting comparison

I use the official **Grand Prix qualifying classification** and the correct season's knockout format to find three margins: the Q3 pole battle, the Q2 advancement boundary and the Q1 advancement boundary. I identify the exact counted laps in the relevant segment, including ties, deletions and exceptional session interruptions.

The final starting grid can differ from qualifying order because of later penalties. I do not substitute grid order for the official qualifying classification.

## 2. Obtain and verify source signals

I collect FastF1 timing, car telemetry and position channels for the selected session. Source provenance includes season, Grand Prix, session, driver identifiers, lap numbers, timing source and channel availability. I check official durations against available FIA qualifying records wherever the corresponding verification exists.

The main car channels are speed, throttle, brake state, gear and RPM. A timestamp or position from a processed provider feed is an observation with sampling limitations, not exact ground truth.

## 3. Apply quality controls

I check sample order, missing and non-finite values, irregular gaps, duplicate or frozen frames, deleted laps and unsuitable comparisons. Removed samples stay **unknown**. I do not interpolate blindly across a gap created by cleaning.

Flag, tyre and weather context is documented. These observations should qualify a conclusion when the evidence shows a material impact, not automatically invalidate every unaffected measurement.

## 4. Establish a shared circuit reference

A point labeled 500 m by one lap's speed integration need not be the same physical location as 500 m on another lap. I therefore build or select a common circuit station and register each lap to it, with calibration and error diagnostics. A reference curve is not a measurement of two distinct racing lines.

## 5. Identify corner phases and downstream behavior

I describe the approach, braking interval, minimum-speed region, throttle recovery and exit using explicit operational rules. The reference minimum-speed region is **not** automatically the geometric apex. I examine downstream speeds only where actual samples cover the specified distance.

I use the same rules across laps and expose insufficient evidence rather than invent an event boundary.

## 6. Keep timing categories separate

The official lap and sector durations are factual timing outcomes. Reconstructed passing times between timing lines depend on spatial alignment and numerical assumptions. For a shared distance coordinate \(s\), the idealized travel-time relation is

\[
T = \int \frac{1}{v(s)}\,ds .
\]

It is only meaningful where both speed and station are supported. I do not describe a model-derived corner-time margin as resolved when registration uncertainty dominates it.

## 7. Test robustness and interpret cautiously

I use synthetic known-answer inputs to test numerical implementation, repeated qualifying laps to examine variability and different circuits to expose configuration dependence. I report negative findings and sensitivity results alongside positive observations.

A faster exit on a selected lap cannot, by itself, identify driver skill, setup, traction, power-unit deployment or the causal source of the official lap-time gap.

## 8. Reproduce each claim

The chapter report defines its exact input set, analysis command, output files, source limitations, measurements and uncertainty. See [reproducibility](reproducibility.md), [tests](testing.md) and [limitations](limitations.md).
