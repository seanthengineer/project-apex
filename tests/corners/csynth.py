"""Synthetic helpers for apex.corners tests (no FastF1, no network).

hand_lap: a straight-line 'lap' with explicitly chosen car samples, for exact descriptor
tests (stations are passed directly, so registration plays no part).
synthetic_tel: a known-answer lap on the alignment figure-eight circuit, with brake and
throttle channels generated from the true speed profile, so true transition stations are
known: brake on where the profile decelerates, full throttle where it accelerates or is at
the speed limit, 40 % throttle while speed is constant below the limit (steady cornering).
"""

from __future__ import annotations

from functools import lru_cache

import numpy as np

from apex.alignment.method_e import LineStations
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap, speed_profile
from apex.alignment.types import RawLap, TimingAnchors
from apex.corners.telemetry import LapTelemetry

SLOPE_EPS = 2e-4  # (m/s)/m: profile slope treated as zero


def hand_lap(t, speed_kmh, throttle, brake, gear=None, *, meta=None, anchors=None):
    t = np.asarray(t, dtype=float)
    v = np.asarray(speed_kmh, dtype=float) / 3.6
    x = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * np.diff(t))])
    raw = RawLap(car_t=t, speed_ms=v, pos_t=t, x=x, y=np.zeros_like(x), z=np.zeros_like(x),
                 anchors=anchors or TimingAnchors(t[0], np.nan, np.nan, t[-1]),
                 meta=dict(meta or {}))
    gear = np.full(len(t), 3) if gear is None else gear
    return LapTelemetry(raw=raw, throttle_pct=throttle, brake=brake, gear=gear,
                        rpm=np.full(len(t), 10000.0), meta=dict(meta or {})), x


@lru_cache(maxsize=1)
def circuit():
    ref, kappa = figure_eight_circuit(step=2.0)
    sig, v = speed_profile(ref, kappa)
    return ref, kappa, (sig, v)


def channel_state(sig_q, profile):
    """(brake, throttle) implied by the true profile at stations sig_q."""
    sig, v = profile
    L = sig[-1] + (sig[1] - sig[0])
    slope = np.gradient(np.concatenate([v[-2:], v, v[:2]]),
                        np.concatenate([sig[-2:] - L, sig, sig[:2] + L]))[2:-2]
    sq = np.mod(sig_q, L)
    s = np.interp(sq, sig, slope, period=L)
    vq = np.interp(sq, sig, v, period=L)
    brake = s < -SLOPE_EPS
    at_limit = vq >= v.max() - 1e-6
    throttle = np.where(brake, 0.0, np.where((s > SLOPE_EPS) | at_limit, 100.0, 40.0))
    return brake, throttle


def synthetic_tel(seed=0, *, speed_offset=0.0, noise_free=False, driver="SYN", lap=1,
                  lag=0.09, **opt):
    """Car-feed lag defaults to 0.09 s, the value the registration assumes (M02a)."""
    ref, kappa, profile = circuit()
    opts = SimOptions(noise_free=noise_free, speed_offset=speed_offset, lag=lag, **opt)
    raw, truth = simulate_lap(ref, kappa, opts, seed=seed, profile=profile)
    car_sigma = np.interp(raw.car_t + (0 if noise_free else opts.lag), truth.t, truth.sigma)
    brake, throttle = channel_state(car_sigma, profile)
    a = raw.anchors
    ms = [int(round(1000 * x)) for x in (a.t_s1 - a.t_start, a.t_s2 - a.t_s1, a.t_end - a.t_s2)]
    meta = dict(driver=driver, lap_number=lap, sector1_ms=ms[0], sector2_ms=ms[1],
                sector3_ms=ms[2], lap_time_ms=int(round(1000 * (a.t_end - a.t_start))),
                is_accurate=True, deleted=False, track_status="1", pit_in=False,
                pit_out=False, team="T")
    tel = LapTelemetry(raw=raw, throttle_pct=throttle, brake=brake,
                       gear=np.full(len(raw.car_t), 4), rpm=np.full(len(raw.car_t), 1e4),
                       meta=meta)
    return tel, truth, car_sigma


def lines_for(truth) -> LineStations:
    return LineStations(s1=truth.s1, s2=truth.s2, length=truth.length)
