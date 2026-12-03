# Measurement uncertainty specification

**Version 1.0, 3 December 2026 (M09 finalization).** A lightweight specification of what each APEX measurement's uncertainty is, where it comes from, and how an interface should display it. It uses only uncertainty already computed or documented in M04 to M09. It introduces no new model. Where a component cannot be quantified from the existing evidence, it is marked **unknown**.

Companion documents: [publication policy v2.0](publication-policy.md) (evidence levels) and [limitations](limitations.md).

## 1. Principles

- **Name the kind of range.** Every displayed range is one of:
  - **sampling**: the event or value lies between two retained samples;
  - **method**: the spread over the four registration methods B, C, D and E-path;
  - **envelope**: sampling and method combined (the union of every method's sampling bracket);
  - **lap variability**: the spread over a driver's eligible laps in one session;
  - **statistical**: a pre-registered interval, such as the cluster bootstrap.

  A range is never relabelled as another kind.
- **No universal percentage errors.**
- **No error from an unresolved discrepancy.** The unexplained timing error term and the retired R0 question ([record](../docs/research/archive/r0-retired.md)) are not converted into ± margins.
- **Interpolation creates no samples.** A value read between samples carries its sampling bracket. Removed (frozen-frame) samples are unknown, never bridged.

## 2. Sources shared by all measurements

| Component | Value | Source |
|---|---|---|
| Car-feed sampling | roughly 4 Hz; a location bracket is about speed × sample interval (about 20 m at 300 km/h) | M09 report section 7 |
| Station-read rule | two time-adjacent retained samples at most 0.6 s apart, nothing removed between | M07; M09 protocol |
| Speed quantisation | 1 km/h steps; comparison resolution 2 km/h (two steps) | M07; M09 protocol |
| Removed samples | frozen car-feed frames removed before registration; counted as unknown | M05 correction; `apex.corners.gaps` |
| Registration methods | B, C, D, E-path on a shared reference in reference metres; agreement is a sensitivity check, not absolute position accuracy | M04, M09 |
| Reference length | stations are "reference metres", not a verified racing line | M04 |
| Target-lap position integrity | label-free diagnostics; incomplete sensitivity (3 of 13 displaced COTA 2018 laps missed) | M08A; M09 gate |

## 3. Per measurement

| Measurement (unit) | Calculation | Range shown | Known limits | Unknown |
|---|---|---|---|---|
| **Speed at a station** (km/h) | car-feed speed read between two retained samples at the registered station | envelope over the four methods; resolution 2 km/h | processed provider channel; quantisation; station position depends on registration | absolute station position error |
| **Minimum sampled speed** (km/h) | lowest retained sample in the zone | sampling: the true minimum can lie between samples (parabolic estimate is derived, not observed); comparison resolution 2 km/h | a limitation flag where the search domain contains removed samples or an interval over 0.6 s (M09-A2) | true between-sample minimum |
| **Minimum-speed location** (m) | location of the lowest sampled speed, as a sampling bracket | envelope | not a geometric apex | lateral line |
| **Braking onset, lift, deceleration onset** (m) | the last off-to-on brake transition before the minimum, or the final lift from 98 % throttle, as a bracket [last sample before, first sample after]; deceleration onset is the earlier of the two | envelope; method spread reached 10–23 m at Baku slow corners (an observation, not a limit) | brake is on/off status, not pressure | brake force |
| **Throttle pickup, full-throttle recovery** (m) | pickup: the last sample below 20 % throttle before full throttle and the next sample (start of the final rise); full throttle: the first sample at or after the minimum with throttle at or above 98 % held for 0.5 s | envelope | throttle is the pedal channel, not torque; a sustain across removed data is withheld | wheel torque, traction |
| **Gear at a station or at the minimum** (gear) | sampled gear shared by the two time-adjacent samples that bracket the station | categorical; resolution 0; a different gear across methods changes identity | read near a shift can differ between methods | none beyond the read |
| **Deciding-lap comparison** (A−B, unit of the quantity) | difference under every method | envelope; outcome robust, alignment-sensitive, within resolution, reversed or unsupported; evidence level per policy section 3 | one lap per driver | repeatability (see cohort) |
| **Repeated-lap contrast** (A−B median) | M05 rule: complete separation under all four methods, leave-one-lap-out stability | lap variability (within-driver spread `s_w`); lap counts A v B; exact relabelling reference shown as descriptive only | laps share runs, tyre sets and session time; one session | between-session variation |
| **Downstream station speed** (km/h) | station reads at the reference exit and +50 to +800 m, where the straight is long enough (at most +400 m on the M09 showcase) | as speed; profile class (M05) | not gated (Exploratory) | cause of any difference |
| **Official lap and sector times** (s) | official classification and timing | exact at official resolution (1 ms) | not a timestamp at every corner | none |
| **Sector or line timing estimate** (ms) | registration reconstruction at a withheld official line | empirical held-out error, development only. At a withheld line (crossing time): Suzuka SD D 33.5 ms, E-path 39.7 ms; Baku SD D 56.9 ms, E-path 50.2 ms. For the withheld S1→S2 duration (a different quantity: the difference of two line errors): M06 circuit-weighted RMS K0 61.5 ms, D 91.1 ms | an error at the line or over the whole sector, not inside it; R0 retired unresolved, so these may be optimistic | corner-level error |
| **Corner or zone time** (ms) | not published | Unavailable | sector agreement does not certify corner times (M06) | the error itself |
| **Hypothesis estimate** (difference in proportions) | pre-registered test | statistical: 95 % cluster bootstrap, 10,000 resamples, seed 20261203 | development panel; associations only | out-of-panel behaviour |

## 4. Interface record (for M10)

Each displayed measurement should travel with this record. The fields map to existing M09 table columns.

| Field | Meaning | M09 source |
|---|---|---|
| `quantity`, `label`, `unit` | what is measured | `phase_pair.csv`, `phase_laps.csv` |
| `value` | the central value (method D or the sampled minimum) | `delta`, `value` |
| `range_low`, `range_high` | displayed range | `delta_low`, `delta_high` |
| `range_kind` | sampling, method, envelope, lap variability or statistical | this specification, section 3 |
| `per_method` | the value under each method | `delta_B`, `delta_C`, `delta_D`, `delta_E-path` |
| `resolution` | smallest difference resolved | `apex.corner_analysis.phases.QUANTITY` |
| `samples` | laps used (A v B) and the spatial step v·dt | `n_a`, `n_b`, `spatial_step_m` |
| `missing` | removed samples or unsupported methods | `checks`, `measurement_status`, `comparison` |
| `evidence_level` | Measured, Exploratory, Supported or Unavailable | publication policy section 3 |
| `limitations` | recorded limitation flags | `checks`, `notes` |
| `provenance` | session, laps, versions, claim id | G.1 provenance columns, `claims.json` |

**Display rules.**
- Show the range with its kind, for example "envelope over four methods".
- Show no value for Unavailable.
- Show "no resolved difference" with no direction when a comparison is within resolution.
- Never show a corner-time number.
