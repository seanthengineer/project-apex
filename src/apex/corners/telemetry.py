"""Measured car channels of one lap, kept separate from everything derived.

LapTelemetry wraps the alignment RawLap (car-feed speed, position samples, official timing
events) and adds the other car-feed channels on the same timestamps:

  throttle_pct  Throttle pedal/request channel, percent (0-100). Not wheel torque.
  brake         Binary brake status (True/False). Not brake pressure or force.
  gear          Selected gear (integer).
  rpm           Engine speed (1/min).

All arrays are read-only copies; nothing here is interpolated. Derived quantities (for
example longitudinal acceleration) are computed by explicit functions and returned as new
arrays, never written back.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from apex.alignment.types import RawLap

G0 = 9.80665  # m/s^2, standard gravity (used only to express accelerations in g)


def _frozen(a, dtype) -> np.ndarray:
    arr = np.array(a, dtype=dtype, copy=True)
    arr.setflags(write=False)
    return arr


@dataclass(frozen=True)
class LapTelemetry:
    """Measured samples of one lap (plus padding). Car channels share raw.car_t."""

    raw: RawLap
    throttle_pct: np.ndarray
    brake: np.ndarray
    gear: np.ndarray
    rpm: np.ndarray
    meta: dict = field(default_factory=dict)

    def __post_init__(self):
        n = len(self.raw.car_t)
        brake = np.asarray(self.brake)
        if brake.dtype != bool:
            vals = np.unique(brake[~np.isnan(brake.astype(float))]) if brake.size else []
            if not set(np.asarray(vals, dtype=float).tolist()) <= {0.0, 1.0}:
                raise ValueError("brake must be boolean (or 0/1)")
        gear = np.asarray(self.gear, dtype=float)
        if gear.size and (np.any(~np.isfinite(gear)) or np.any(gear != np.round(gear))):
            raise ValueError("gear must be integral")
        object.__setattr__(self, "throttle_pct", _frozen(self.throttle_pct, float))
        object.__setattr__(self, "brake", _frozen(brake, bool))
        object.__setattr__(self, "gear", _frozen(gear, int))
        object.__setattr__(self, "rpm", _frozen(self.rpm, float))
        for name in ("throttle_pct", "brake", "gear", "rpm"):
            if len(getattr(self, name)) != n:
                raise ValueError(f"{name} length {len(getattr(self, name))} != car samples {n}")
        if not np.all(np.isfinite(self.throttle_pct)):
            raise ValueError("throttle_pct must be finite (out-of-range values are allowed "
                             "and flagged by throttle_valid)")

    @property
    def car_t(self) -> np.ndarray:
        return self.raw.car_t

    @property
    def speed_kmh(self) -> np.ndarray:
        """Speed channel in its native unit (km/h). FastF1 reports integers; the m/s
        conversion in RawLap is undone and rounded to remove floating-point residue."""
        return np.round(self.raw.speed_ms * 3.6, 6)

    @property
    def throttle_valid(self) -> np.ndarray:
        """True where the throttle value lies in the physical range 0-100 %."""
        return (self.throttle_pct >= 0) & (self.throttle_pct <= 100)

    @property
    def label(self) -> str:
        return f"{self.meta.get('driver', '?')} lap {self.meta.get('lap_number', '?')}"


def suspect_samples(tel: LapTelemetry, min_run: int = 3,
                    max_accel_g: float = 2.5) -> np.ndarray:
    """Car samples judged to be stale repeats rather than measurements (two explicit rules).

    A. Samples that repeat the previous sample's Speed, RPM AND gear exactly, inside a run
       of >= min_run identical samples (the first sample of the run is kept).
    B. Before a speed jump implying more than +max_accel_g between consecutive samples
       (traction-limited F1 acceleration is well below this), the samples that repeat the
       pre-jump speed exactly (the first of that constant-speed run is kept).

    Motivation (M04, Baku RUS lap 25): 180 km/h on four consecutive samples (three with
    identical 10821 rpm) under full throttle, then 231 km/h 0.28 s later (~+5 g). Engine
    speed is reported to 1 rpm, so exact repeats while moving are not plausible
    measurements. Stationary samples (speed 0) are never flagged.
    """
    v, r, g = tel.speed_kmh, tel.rpm, tel.gear
    t = tel.car_t
    n = len(v)
    same = np.zeros(n, dtype=bool)
    same[1:] = (v[1:] == v[:-1]) & (r[1:] == r[:-1]) & (g[1:] == g[:-1]) & (v[1:] > 0)
    out = np.zeros(n, dtype=bool)
    i = 1
    while i < n:
        if same[i]:
            j = i
            while j + 1 < n and same[j + 1]:
                j += 1
            if j - i + 2 >= min_run:          # run = sample i-1 plus repeats i..j
                out[i:j + 1] = True
            i = j + 1
        else:
            i += 1
    if n > 1:
        acc = np.diff(v) / 3.6 / np.diff(t)
        for i in np.flatnonzero(acc > max_accel_g * G0) + 1:
            j = i - 1
            while j - 1 >= 0 and v[j - 1] == v[i - 1] and v[j - 1] > 0:
                j -= 1
            out[j + 1:i] = True
    return out


def frozen_frames(tel: LapTelemetry) -> np.ndarray:
    """Broader frozen-feed rule (M05 review, 15 Nov 2026): every sample of a run of >= 2
    consecutive car samples with identical Speed, RPM AND gear while moving, INCLUDING the
    first sample of the run AND the first sample after it.

    Motivation (M05, Baku): Russell's car feed repeats identical speed and RPM for 2-4 samples
    at fixed track locations on most laps, followed by physically impossible jumps (up to
    +40 km/h in ~0.25 s). suspect_samples (>= 3 samples or a > 2.5 g jump) missed 35 of 55 such
    samples. Inside a frozen frame the brake and throttle channels are also unreliable (brake
    = True was recorded at 100 % throttle), so callers should treat ALL channels of these
    samples as unknown (see drop_samples), not only speed. A genuine first sample of a run
    cannot be told apart from a frozen one, so the whole run is excluded (conservative). The
    sample after a run is excluded too: in Baku it still carried brake = True at 100 % throttle
    (2 of 4 cases) and once an unchanged speed with only the RPM updated.
    suspect_samples is kept unchanged for the published M04 results.
    """
    v, r, g = tel.speed_kmh, tel.rpm, tel.gear
    n = len(v)
    rep = np.zeros(n, dtype=bool)
    if n > 1:
        rep[1:] = (v[1:] == v[:-1]) & (r[1:] == r[:-1]) & (g[1:] == g[:-1]) & (v[1:] > 0)
    first = np.zeros(n, dtype=bool)
    first[:-1] = rep[1:]
    after = np.zeros(n, dtype=bool)
    after[1:] = rep[:-1] & ~rep[1:]
    return rep | first | after


def unreliable_samples(tel: LapTelemetry) -> np.ndarray:
    """Union of the M04 stale-sample rules and the broader frozen-frame rule."""
    return suspect_samples(tel) | frozen_frames(tel)


def drop_samples(tel: LapTelemetry, mask) -> LapTelemetry:
    """A copy of the lap without the masked CAR samples (all car channels: speed, throttle,
    brake, gear, RPM). Position samples and timing anchors are unchanged. Events are then
    bracketed between the remaining reliable samples, i.e. masked samples count as unknown,
    never as 'off' or 'not full throttle'.

    The removed sample times are recorded in meta["removed_car_t"] (merged with any earlier
    removal), so that later steps can tell two retained samples that were neighbours in the
    feed from two that straddle removed data (apex.corners.gaps; M05 correction, 26 Nov 2026).
    """
    from dataclasses import replace

    mask = np.asarray(mask, dtype=bool)
    keep = ~mask
    raw = replace(tel.raw, car_t=tel.raw.car_t[keep], speed_ms=tel.raw.speed_ms[keep])
    meta = dict(tel.meta)
    prev = np.asarray(meta.get("removed_car_t", ()), dtype=float)
    meta["removed_car_t"] = tuple(np.sort(np.concatenate([prev, tel.raw.car_t[mask]])).tolist())
    return LapTelemetry(raw=raw, throttle_pct=tel.throttle_pct[keep], brake=tel.brake[keep],
                        gear=tel.gear[keep], rpm=tel.rpm[keep], meta=meta)


def _gaps(t, t_from, t_to):
    m = (t >= t_from) & (t <= t_to)
    tt = t[m]
    if len(tt) < 2:
        return dict(n=int(len(tt)), median_dt=np.nan, p95_dt=np.nan, max_gap=np.nan)
    d = np.diff(tt)
    return dict(n=int(len(tt)), median_dt=float(np.median(d)),
                p95_dt=float(np.percentile(d, 95)), max_gap=float(d.max()))


def sampling_summary(tel: LapTelemetry) -> dict:
    """Sampling statistics inside the timed lap (official start to finish), seconds."""
    a = tel.raw.anchors
    car = _gaps(tel.car_t, a.t_start, a.t_end)
    pos = _gaps(tel.raw.pos_t, a.t_start, a.t_end)
    in_lap = (tel.car_t >= a.t_start) & (tel.car_t <= a.t_end)
    return {
        "car_samples": car["n"], "car_median_dt_s": car["median_dt"],
        "car_p95_dt_s": car["p95_dt"], "car_max_gap_s": car["max_gap"],
        "pos_samples": pos["n"], "pos_median_dt_s": pos["median_dt"],
        "pos_p95_dt_s": pos["p95_dt"], "pos_max_gap_s": pos["max_gap"],
        "throttle_out_of_range": int(np.sum(~tel.throttle_valid & in_lap)),
        "suspect_repeated_samples": int(np.sum(suspect_samples(tel) & in_lap)),
        "car_zero_rows_in_lap": int(tel.raw.meta.get("car_zero_rows_in_lap", 0)),
        "pos_zero_rows_in_lap": int(tel.raw.meta.get("pos_zero_rows_in_lap", 0)),
    }


def longitudinal_acceleration(t, v_ms, half_window: float = 0.5,
                              min_samples: int = 3) -> np.ndarray:
    """DERIVED longitudinal acceleration (m/s^2) from the speed channel.

    At each sample, the slope of an ordinary least-squares line through all samples within
    +/- half_window seconds (irregular spacing handled exactly). Fewer than min_samples
    points gives NaN. With ~4 Hz samples quantised to 1 km/h, a 1 s window averages about
    five samples; sub-second transients (e.g. peak braking onset) are smoothed out.
    """
    t = np.asarray(t, dtype=float)
    v = np.asarray(v_ms, dtype=float)
    if t.shape != v.shape:
        raise ValueError("t and v_ms must have the same shape")
    out = np.full(len(t), np.nan)
    lo = np.searchsorted(t, t - half_window, side="left")
    hi = np.searchsorted(t, t + half_window, side="right")
    for i in range(len(t)):
        tt, vv = t[lo[i]:hi[i]], v[lo[i]:hi[i]]
        if len(tt) < min_samples:
            continue
        tc = tt - tt.mean()
        den = float(np.sum(tc * tc))
        if den > 0:
            out[i] = float(np.sum(tc * (vv - vv.mean())) / den)
    return out
