"""Simpler alignment methods, benchmarked against Method E (no uncertainty model).

A  speed-integrated distance anchored at the official lap start
B  A rescaled so the finish anchor lands on the reference length (normalised progress)
C  projected position stations smoothed in time; no timing anchors
D  C plus a piecewise-linear correction in time through the available timing anchors
"""

from __future__ import annotations

import numpy as np

from apex.alignment.geometry import ReferenceLine
from apex.alignment.method_e import (
    LineStations,
    MethodEConfig,
    StationTrack,
    anchor_observations,
    integrate_speed,
    project_lap,
)
from apex.alignment.smoothing import penalized_fit
from apex.alignment.types import RawLap


def _track(name, raw, t, sigma):
    return StationTrack(method=name, t=t, sigma=sigma,
                        monotone=bool(np.all(np.diff(sigma) > 0)), t_start=raw.anchors.t_start)


def method_a(raw: RawLap, ref: ReferenceLine, lines: LineStations, cfg: MethodEConfig):
    tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
    return _track("A", raw, tg, u - np.interp(raw.anchors.t_start, tg, u))


def method_b(raw: RawLap, ref: ReferenceLine, lines: LineStations, cfg: MethodEConfig):
    tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
    u0, u1 = np.interp([raw.anchors.t_start, raw.anchors.t_end], tg, u)
    return _track("B", raw, tg, (u - u0) * lines.length / (u1 - u0))


def _smoothed_projection(raw, ref, cfg):
    tg, u, v = integrate_speed(raw, cfg.lag, cfg.dt)
    tp, sp, _ = project_lap(raw, ref, tg, u, cfg.window)
    vp = np.interp(tp, tg, v)
    w = 1.0 / (cfg.s_g**2 + (vp * cfg.s_tau) ** 2)
    nodes = np.arange(tp[0], tp[-1] + cfg.t_step, cfg.t_step)
    f, _ = penalized_fit(tp, sp, w, nodes, cfg.lam_pos)
    keep = (tg >= nodes[0]) & (tg <= nodes[-1])
    return tg[keep], np.interp(tg[keep], nodes, f)


def method_c(raw: RawLap, ref: ReferenceLine, lines: LineStations, cfg: MethodEConfig):
    t, s = _smoothed_projection(raw, ref, cfg)
    return _track("C", raw, t, s)


def method_d(raw: RawLap, ref: ReferenceLine, lines: LineStations, cfg: MethodEConfig):
    t, s = _smoothed_projection(raw, ref, cfg)
    anchors = anchor_observations(raw, lines, t)
    ta = np.array([a for a, _ in anchors])
    corr = np.array([sa for _, sa in anchors]) - np.interp(ta, t, s)
    return _track("D", raw, t, s + np.interp(t, ta, corr))
