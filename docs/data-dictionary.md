# Data dictionary | FastF1 and derived quantities

**Status:** Working reference, based on public FastF1 conventions. Verify availability in the exact retrieved session before use.

| Name | Unit | Tier | Interpretation and caution |
| --- | --- | --- | --- |
| Speed | km/h | Published car-data channel | Convert to m/s; processed feed may have sampling and interpolation limits |
| Throttle | % | Published car-data channel | Driver input proxy; not drive torque |
| Brake | Boolean | Published car-data channel | On/off, **not** brake pedal pressure or braking force |
| RPM | rpm | Published car-data channel | Engine rotational speed |
| nGear | integer | Published car-data channel | Selected gear |
| DRS | status code, where available | Conditional / historical | Not equivalent to actual downforce or drag; availability evolves |
| X, Y, Z | positional units / circuit coordinate system | Published position feed | No guarantee of high precision; do not assume geographic GPS meters without verifying conventions |
| Time / SessionTime | timedelta | Timing / generated alignment | Use consistent reference and monotonic samples |
| Distance | m (estimated) | Derived by FastF1 or calculation | Usually integrated from speed; not automatically a shared track station |
| Longitudinal/tangential acceleration proxy | m/s² | Derived | `dv/dt` is **tangential acceleration**, not full body-fixed longitudinal IMU signal |
| Path curvature | 1/m | Derived | Geometry-sensitive, noisy under numerical differentiation |
| Lateral acceleration proxy | m/s² or g | Derived | `v² × curvature`; not a directly measured onboard lateral G channel |
| Cumulative time difference | s | Derived | Positive `T_A−T_B` = A slower |
| Steering wheel / road-wheel angle | degrees/rad | Unavailable directly | Cannot assert exact driver steering from public FastF1 |
| Tire slip angle, tire friction utilization | rad / % | Unavailable directly | Requires additional calibration/measurements |
| Individual wheel loads and brake pressure | N / bar | Unavailable directly | Not in public standard feed |
| Downforce, center of pressure, ride height | N / m | Unavailable directly | Do not estimate uniquely from speed alone |
| Hybrid deployment / active aero state | varying | Not reliably available publicly | Session/year-specific restrictions, particularly for 2026 |

## Qualifying classification fields (planned use under D-009)

The battle definitions in [D-009](decision-log.md#d-009-decisive-qualifying-margins-11-november-2026) depend on these fields. Their use is planned; nothing below is implemented yet. Verify names and availability per season.

| Name | Unit | Tier | Interpretation and caution |
| --- | --- | --- | --- |
| Position (session results) | integer | Official classification | Qualifying classification. Not the starting grid after penalties |
| Q1, Q2, Q3 (session results) | timedelta | Official timing | Best time per segment. Missing if the driver did not set a time or did not take part |
| LapTime, Sector1–3Time (laps) | timedelta | Official timing | Exact on the official clock. The deciding lap is the one that set the classified segment time |
| Deleted, DeletedReason (laps) | bool / text | Race-control derived | Deleted laps cannot decide a battle; check their effect on the classification |
| TrackStatus (laps) | code string | Timing | Non-green running invalidates comparisons |
| Compound, TyreLife, FreshTyre (laps) | text / laps / bool | Timing | Covariates, not controls |

M02b-derived quantities (station σ, reconstructed passing time, section ΔT and their uncertainties) are **estimates**. Their definitions are in the [M02b report §2](research/m02b/report.md#2-mathematical-formulation).

## Provenance checklist

For each dataset log: data source and version, UTC retrieval date, year/event/session, lap IDs, selected channels, interpolation/resampling, quality exclusions, units and uncertainties.

Reference: [FastF1 documentation](https://docs.fastf1.dev/) and [source repository](https://github.com/theOehrly/Fast-F1). The available feed and fields can change.
