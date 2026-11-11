# Figure gallery | M01.1

**Status:** M01.1 exploratory figures, created before the M02 alignment research. These plots show FastF1 telemetry, not validated corner-time differences. They do not establish why either lap was faster. The later [M02b study](../../docs/research/m02b/README.md) explains why comparing points at the same estimated distance can be misleading.

## Provenance (applies to every figure)

| Item | Value |
| --- | --- |
| Session | 2025 Japanese Grand Prix, Qualifying (Suzuka Circuit) |
| Data source | FastF1 3.9.2, local cache, car and position feeds |
| Lap selection | `session.laps.pick_drivers(code).pick_fastest()` |
| VER (dark blue) | Lap 16, 1:26.983, SOFT tyres, 323 car samples, 329 position samples |
| NOR (orange) | Lap 14, 1:26.995, SOFT tyres, 323 car samples, 330 position samples |
| Official gap | NOR minus VER = +0.012 s (NOR slower) |
| Car-data cadence | Median 0.24 s between samples (about 16.6 m at the median) |
| Processing | No smoothing or filtering. Figure 03 linearly interpolates speed in time onto position timestamps. |
| Generator | [`notebooks/03_figure_gallery.py`](../../notebooks/03_figure_gallery.py) |

**Distance axis used in Figures 01, 02, 04 and 05.** FastF1's `add_distance()` estimates distance by integrating each car's own speed over time. Each driver gets an independent axis: estimated lap lengths are 5,781.9 m (VER) and 5,775.6 m (NOR), against a published circuit length of 5.807 km. **The same distance value does not guarantee the same place on the track.**

---

## 01 | Speed vs estimated driven distance

![Speed vs estimated driven distance](01_speed_vs_distance.png)

**In plain English.** This is a lap drawn as a speed trace. Peaks are the straights where the cars reach over 300 km/h. Deep valleys are the corners where drivers slow down. The two traces follow a very similar overall shape. Separately, the official timing shows the laps were 0.012 s apart. The similarity of the traces does not by itself explain or measure that gap.

**Technical interpretation.** Car-data channel `Speed` (km/h), plotted against `Distance` (m) from `add_distance()`. Raw samples are joined with straight lines.

**Limitations.** The horizontal offsets between the lines, most visible late in the lap, may be partly distance-estimation drift rather than differences in driving. The 12 ms lap gap is far smaller than one sample interval (240 ms), so the trace cannot show where the gap was made. Minimum corner speeds may fall between samples.

## 02 | Throttle and brake status

![Throttle and brake status](02_throttle_brake.png)

**In plain English.** The top panel shows how far each driver pressed the accelerator, from 0% to 100%. The bottom panel marks when the brake was being used. Most of a Suzuka qualifying lap is at full throttle.

**Technical interpretation.** `Throttle` (%) is the reported pedal channel. `Brake` is a **boolean** on/off flag, drawn as filled lanes with `step="post"`, so each sample's state holds until the next sample. Brake was on for 36 samples (VER) and 34 (NOR).

**Limitations.** Throttle percentage is not engine torque or wheel force. Bar length shows how long the brake flag stayed on, **not** brake pressure or deceleration. Brake transitions fall somewhere between consecutive samples. 0.24 s is the **median** sampling interval, not a guaranteed uncertainty bound: individual intervals vary, and the true switching time is not recorded. The distance axis has the same alignment caveat as Figure 01.

## 03 | Telemetry path coloured by speed

![Telemetry path coloured by speed](03_track_map_speed.png)

**In plain English.** This is a bird's-eye view of each driver's path around Suzuka. Colour family tells you who is driving: blue is Verstappen and orange is Norris. Shade tells you how fast: lighter means slower, darker means faster. The pale patches are the slowest corners. Both maps use the same numerical speed range (70–330 km/h) but **different colour palettes**, so a blue shade and an orange shade cannot be matched by eye. To compare speeds between drivers, read each map against its own colour bar.

**Technical interpretation.** Position channels `X`, `Y` (raw FastF1 position units; `Z` not used). Car `Speed` is linearly interpolated in time (`SessionTime`) onto the position timestamps, because the two feeds are sampled at different moments and must not be paired by row. Each segment between two position samples is coloured by the mean of its endpoint speeds. Both maps map speed linearly onto the same fixed numerical range of 70 to 330 km/h, each through its own driver-tinted palette, which covers both laps' observed 74–325 km/h. The script raises an error rather than clipping data outside it. A neutral grey underlay keeps the circuit outline visible where segments are pale. All position samples report `Status = OnTrack`.

**Limitations.** The coordinate scale is not independently verified. Summed X/Y path lengths of 57,646 (VER) and 57,662 (NOR) units, divided by 10, give about 5,765 m. That is *consistent with* decimetre units but does not prove them. Two position samples per lap fall just outside the car-data time range, so their speed holds the nearest end value. Interpolated speeds are estimates between measured samples, not new measurements. Because the scale is linear and most of the lap is above 250 km/h, the fast sections look similar in shade, which faithfully reflects the data. The two maps should not be used to judge racing-line differences, which are at or below the resolution of the position feed.

## 04 | Gear selection

![Gear selection](04_gear.png)

**In plain English.** These panels show which gear each driver was in. Higher gears on the straights, lower gears in the slow corners. Both drivers' gear patterns are similar, with small differences in a few corners.

**Technical interpretation.** Integer channel `nGear`, drawn as a step function (`where="post"`), so each sample's gear holds until the next sample. The panels are drawn separately so identical values don't hide each other.

**Limitations.** Shift points fall somewhere between consecutive samples, and the exact shift time is not recorded. The median sampling interval of 0.24 s is not a guaranteed bound. A different gear in the same corner can reflect gearing, set-up or line choice, so it isn't evidence of better or worse driving. The distance axis has the same alignment caveat as Figure 01.

## 05 | Car telemetry overview

![Car telemetry overview](05_overview_dashboard.png)

**In plain English.** This is the whole lap on one page, from top to bottom: speed, accelerator, brake, gear and engine revs. Lining them up shows the rhythm of a lap: brake, downshift, slow, then back on the throttle and up through the gears.

**Technical interpretation.** These are the car-data channels `Speed` (km/h), `Throttle` (%), `Brake` (boolean), `nGear` (NOR dashed) and `RPM` (rev/min). The panels share one plotted x-axis, but **each driver's data sits on its own independently estimated distance coordinate** from `add_distance()`. The two laps have not been spatially aligned, so points at the same x-value are not guaranteed to be the same place on track. Each panel has its own single y-scale. DRS is not plotted because the meaning of its status codes has not been verified.

**Limitations.** All the caveats from Figures 01, 02 and 04 apply. RPM is engine speed, not road speed or power.

---

## Known open questions

1. **Short estimated lap distance.** Both estimates are 25–31 m short of 5.807 km. The cause is not yet explained.
2. **Start offset (explained).** The first car sample arrives 0.106 s after lap start for VER and 0.430 s for NOR. `add_distance()` counts from lap start, so the first plotted points sit at 8.3 m and 34.0 m. This reflects sampling timing, not a driving difference.
3. **FastF1 warnings.** FastF1 3.9.2 emits a NumPy `DeprecationWarning` (`fastf1/core.py:2219`). Figures are unaffected, but pin dependency versions before upgrading.

**Unmeasured quantities.** None of these figures measures brake pressure, steering angle, tyre forces, downforce or energy deployment.
