# Research limitations and measurement boundaries

I distinguish **directly recorded channels**, **derived quantities**, **model-based timing estimates** and **explanations that the data do not identify**. This is essential when comparing cars that differ in driver, setup, tyres, power-unit behavior or track conditions.

## What public telemetry does and does not measure

| Quantity | Evidence available | Limit |
|---|---|---|
| Speed | Processed FastF1 speed channel | Irregular sampling, source filtering and frozen frames can affect local values |
| Throttle | Pedal-channel percentage | Not drive torque or measured tyre force |
| Brake | Binary brake state | Not pedal pressure or braking force |
| Gear and RPM | Selected gear and engine-speed feed | Do not isolate traction, energy deployment or vehicle setup |
| Circuit position | Provider X/Y and reconstructed reference station | Not an independently verified racing line |
| Official lap and sectors | Published qualifying timing | Exact at official timing resolution, not a time stamp at every corner |
| Local corner time | Numerical reconstruction | Must include alignment and sampling uncertainty |
| Steering, slip, suspension, aero load | Not directly available in standard public feeds | Cannot infer these uniquely from observed speed |

## Measurement error

A track station inferred from processed telemetry can differ between alignment methods. Data gaps, timestamp jitter and smoothing can shift a braking event or minimum-speed position. I treat sample-supported event times as intervals where necessary.

An accurate **sector** reconstruction cannot establish accurate **corner** times if local errors cancel over the sector.

## Causality and comparability

Two laps differ for many reasons: car performance, fuel, tyre state, track evolution, traffic, driver inputs and energy deployment. Repeated laps can reveal stable patterns but do not isolate the driver from the car or environment. A red flag or yellow flag matters to the interpretation when it can be connected to a specific opportunity, lap or track region.

## Generalization and validation

A result from one corner, circuit, session or season does not establish a universal performance trait. A code test passing does not prove that a numerical model estimates an unobserved physical variable accurately. I report the supported domain and unresolved estimates within the individual [research chapters](../research/README.md).

I present Project APEX as an engineering investigation, not as a validated driver-ranking model or a source of causal attributions.
