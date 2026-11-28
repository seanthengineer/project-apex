# Theoretical framework

I base Project APEX on vehicle dynamics, kinematics and the limits of public telemetry. This page is a reading guide to the [complete theoretical framework](APEX_Theoretical_Framework.docx), which contains the deeper engineering treatment and references.

The document addresses Formula One cornering dynamics, tyre-force constraints, aerodynamic loads, vehicle control, track geometry, spatial time analysis and measurement uncertainty. I use those principles to decide which quantities are physically meaningful before building a telemetry comparison.

## 1. Motion and cornering

Lateral acceleration connects speed and cornering radius:

\[
a_y=\frac{v^2}{R}
\]

This relationship explains why speed cannot be evaluated independently of corner geometry. It does not provide the actual tyre force, grip limit or racing-line radius from public FastF1 data alone.

## 2. Tyre-force constraints

Braking and cornering draw on the available tyre-road force. Combined longitudinal and lateral demand therefore matters when interpreting entry speed, deceleration and throttle application. Simple friction-circle or friction-ellipse models are conceptual approximations, not measured tyre-force maps for a particular car.

## 3. Aerodynamics and mechanical context

Downforce and drag depend strongly on speed and vehicle state. Aerodynamics affects the balance between straight-line performance and cornering capability, but standard public telemetry does not directly measure downforce, ride height, steering angle or detailed setup.

## 4. How speed becomes elapsed time

With a defensible spatial reference, local travel time obeys

\[
T=\int_0^L\frac{1}{v(s)}\,ds
\]

where \(L\) is the distance along the reference and \(v(s)\) is the speed associated with that position. The integral becomes misleading if the two laps' distance coordinates do not identify the same location. This is the reason I investigate spatial registration and its error before interpreting corner-time differences.

## 5. What the measurements actually contain

FastF1 provides processed telemetry channels such as speed, throttle position, binary brake status, gear, RPM and position estimates. It does not expose every physical variable that governs vehicle behavior. I treat sample cadence, stale frames, interpolation and source timing as measurement constraints rather than hidden truths.

## 6. How theory enters the research

| Engineering principle | APEX application |
|---|---|
| Longitudinal kinematics | Approach, braking and exit-speed changes |
| Lateral dynamics | Minimum-speed regions and corner curvature |
| Tyre and aerodynamic constraints | Interpretation of speed and control traces, without assigning unique causes |
| Spatial integration | Lap and sector time reconstruction |
| Error propagation and sensitivity | Whether an apparent time difference is resolvable |
| Scientific falsification | Synthetic counterexamples and cross-circuit checks |

## Read the full work

For the complete literature synthesis, derivations and engineering discussion, see [APEX Theoretical Framework (Word document)](APEX_Theoretical_Framework.docx). This index summarizes the documented scope and its application to APEX; it is not a substitute for checking the Word document's exact equations and references.

Related: [M02 alignment](../m02/README.md), [engineering methodology](../../engineering/methodology.md), [research limitations](../../engineering/limitations.md).
