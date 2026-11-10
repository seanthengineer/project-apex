# Methodology | Working research plan

**Status:** Design specification. The data acquisition, corner extraction, full baseline and empirical validation are pending.

## 1. Select comparable observations

Record the year, event, session, driver, lap number and status, compound and stint (where available), weather and track conditions, and data-provider versions. Prefer clean laps under comparable circumstances. Identify traffic, pit activity, flags, degraded tires, differing cars, and energy deployment as confounders.

## 2. Inspect available measurements

Start with FastF1 Speed (km/h), Throttle (percent), Brake (boolean), nGear, RPM, available DRS if applicable, timestamps, and position X/Y/Z. Never assume all channels exist for all session years.

Convert speed to SI units: `v_m_s = Speed / 3.6`. Convert timestamps into consistent elapsed seconds.

## 3. Align laps spatially

For an initial numerical baseline, use a **common, strictly increasing distance grid** and positive speeds sampled on that grid. A generic lap's integrated driven distance is not necessarily a common circuit station across different racing lines. For comparisons, the track alignment must be independently justified.

Interpolation and filtering should be documented. Do not represent interpolated channels as new direct sensor readings.

## 4. Define corners operationally

Use entry, minimum-speed, geometric/curvature proxies and exit as **distinct possible locations**. Specify explicit detection thresholds, a clear chosen exit reference and downstream interval. Validate visually and with manual reference cases before automatic segmentation claims.

## 5. Compute time differences

For a comparable spatial coordinate `s` and positive speed profiles:

```text
T_A(s) = integral from s0 to s of [1 / v_A(xi)] dxi
DeltaT(s) = T_A(s) - T_B(s)
```

Positive `DeltaT` means **A takes longer**. Approximate integrals numerically and compare against analytic constant-speed baselines. If different trajectories are evaluated by their own traveled arc lengths, additional alignment and path-length accounting are required.

## 6. Characterize downstream persistence

Evaluate segment time difference at operational corner exit and again at defined downstream checkpoints. A shift in the delta does not uniquely identify its physical cause. Compare against the simplest full-segment baseline and alternative segment boundaries.

## 7. Test sensitivity and uncertainty

Vary window boundaries, distance sampling, filtering and lap pairing. Report how much conclusions change, not merely the best-looking plot.

## 8. Interpret conservatively

Use "associated with" or "consistent with" unless a credible causal design supports stronger language. Estimate only quantities supported by observations. Report missing channels and uncontrolled confounders.

### Current implementation

Small generic numerical utilities may support the workflow before FastF1 session ingestion. These are **not yet empirical F1 findings**.
