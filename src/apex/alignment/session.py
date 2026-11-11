"""Session-level reference line and timing-line stations from calibration laps.

Procedure (docs/m02-validation-protocol.md section 5):
1. Start from one calibration lap's raw in-lap positions; their vertex 0 lies near the line.
2. Repeat: project every calibration lap with the continuity window, pool (station, x, y),
   refit periodic x(sigma), y(sigma); rotate so the finish line is station 0.
3. Each timing-line station = median over laps of the speed-propagated telemetry station at
   the official event time.
Callers choose the calibration laps (e.g. leave-one-team-out) to avoid leakage.
"""

from __future__ import annotations

import numpy as np

from apex.alignment.geometry import ReferenceLine, build_reference
from apex.alignment.method_e import LineStations, MethodEConfig, integrate_speed, project_lap
from apex.alignment.types import RawLap


def _wrap(x, period):
    return np.mod(x + period / 2, period) - period / 2


def event_station(raw: RawLap, ref: ReferenceLine, cfg: MethodEConfig, t: float,
                  k: int = 6) -> float:
    """Telemetry station at time t: median of nearby projected samples propagated by u(t)."""
    tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
    tp, sp, _ = project_lap(raw, ref, tg, u, cfg.window)
    near = np.argsort(np.abs(tp - t))[:k]
    return float(np.median(sp[near] + np.interp(t, tg, u) - np.interp(tp[near], tg, u)))


def _initial_reference(raw: RawLap) -> ReferenceLine:
    m = (raw.pos_t >= raw.anchors.t_start) & (raw.pos_t < raw.anchors.t_end)
    xy = np.column_stack([raw.x[m], raw.y[m]])
    keep = np.concatenate([[True], np.any(np.diff(xy, axis=0) != 0, axis=1)])
    return ReferenceLine(xy[keep])


def build_session_reference(raws: list[RawLap], cfg: MethodEConfig, *, n_iter: int = 2,
                            step: float = 2.5, lam: float = 200.0):
    """Return (ReferenceLine with finish line at station 0, LineStations)."""
    if len(raws) < 2:
        raise ValueError("At least two calibration laps are required")
    ref = _initial_reference(raws[0])
    for _ in range(n_iter):
        S, X, Y = [], [], []
        for raw in raws:
            tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
            tp, sp, _ = project_lap(raw, ref, tg, u, cfg.window)
            S.append(sp)
            m = (raw.pos_t >= tg[0]) & (raw.pos_t <= tg[-1])
            X.append(raw.x[m])
            Y.append(raw.y[m])
        ref = build_reference(np.concatenate(S), np.concatenate(X), np.concatenate(Y),
                              period=ref.length, step=step, lam=lam)
        fl = []
        for raw in raws:
            fl.append(_wrap(event_station(raw, ref, cfg, raw.anchors.t_start), ref.length))
            fl.append(_wrap(event_station(raw, ref, cfg, raw.anchors.t_end), ref.length))
        ref = ref.rotate(float(np.median(fl)))
    s1 = [np.mod(event_station(r, ref, cfg, r.anchors.t_s1), ref.length) for r in raws
          if np.isfinite(r.anchors.t_s1)]
    s2 = [np.mod(event_station(r, ref, cfg, r.anchors.t_s2), ref.length) for r in raws
          if np.isfinite(r.anchors.t_s2)]
    return ref, LineStations(s1=float(np.median(s1)), s2=float(np.median(s2)),
                             length=ref.length)
