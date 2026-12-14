# Data dictionary

I use consistent names and units across the telemetry, classification and model outputs. Channel presence depends on the session and provider version.

## Direct or provider-reported fields

| Field | Unit | Meaning | Important limit |
|---|---|---|---|
| `Speed` | km/h | Car speed channel | Processed, sampled feed |
| `Throttle` | % | Throttle-pedal channel | Not delivered wheel torque |
| `Brake` | boolean | Brake on/off | Not pressure or deceleration |
| `RPM` | rpm | Engine speed | Does not directly expose energy deployment |
| `nGear` | integer | Selected gear | No inference of setup by itself |
| `X, Y, Z` | provider coordinates | Position feed | Not guaranteed independent GPS accuracy |
| `Time`, `SessionTime` | time | Sample or session reference | May use different clocks |
| `LapTime`, `Sector1Time` etc. | elapsed time | Official lap and sector timing | Only official timing-line observations |
| `Compound` | category | Tyre type | Context, not a universal invalidity rule |
| `TrackStatus` | code | Timing/flag context | Local exposure may require marshal-sector evidence |

## Qualifying evidence

| Field | Meaning |
|---|---|
| Q1/Q2/Q3 classified time | Official best counted time for that segment |
| Segment rank | Position within that qualifying segment, not eventual grid |
| Deciding lap | The identified lap that set the classified segment time |
| Race-control deletion | Official evidence potentially invalidating a lap |
| Battle A/B/C | Pole, Q3-advancement and Q2-advancement boundary |

## Derived quantities

| Quantity | Unit | Definition or caveat |
|---|---|---|
| Estimated driven distance | m | Speed integral for an individual lap |
| Shared reference station | m | Position along the constructed circuit reference |
| Tangential acceleration proxy | m/s² | Estimated from changes in speed over time |
| Curvature | 1/m | Derived from path geometry, sensitive to sampling |
| Lateral acceleration proxy | m/s² | \(v^2\kappa\), not a direct accelerometer signal |
| Signed time difference | ms or s | \(T_A-T_B\); negative means A is faster |
| Registration uncertainty | m or ms | Method- and sample-dependent estimate |
| Corner-time allocation | s | Model dependent; unresolved until supported |

For advanced corner measurements, consult the [typed measurement contracts](../src/apex/corner_analysis/contracts.py), [measurement uncertainty](measurement-uncertainty.md) and [M09 research](../research/m09/README.md). The [evidence model](../src/apex/evidence/model.py) defines qualification records. Unavailable physical states are not measured channels.

Source conventions: [FastF1 documentation](https://docs.fastf1.dev/).
