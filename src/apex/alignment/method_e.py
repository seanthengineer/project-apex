"""Method E: anchored fused station estimation (development prototype).

For one lap, estimate station sigma(t) on the shared reference (m, finish line = 0) as

    sigma(t) = u(t) + c(q(t))

u(t)  speed-integrated local progression: trapezoidal integral of the raw Speed channel
      (m/s), with the car clock shifted by a fixed lag (car sample at t describes t + lag).
c     slowly varying correction (m), estimated by penalised weighted least squares from
      (i) raw position samples projected onto the reference with a continuity window, and
      (ii) official timing events (lap start, S1, S2, finish) at their line stations.
q     abscissa of the correction: q = u ("distance" domain, default; corrections act per
      metre travelled) or q = t ("time" domain, the M02a prototype; comparison only).

Observation noise: position s_i^2 = s_g^2 + (v_i * s_tau)^2 [geometry + timestamp jitter];
anchors s_k = v_k * s_anchor (near-hard). Penalty lam * integral c''(q)^2 dq.
The posterior covariance of c yields station, time and section-time uncertainties
(model-based; calibrate against held-out anchors before trusting them).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from apex.alignment.geometry import ReferenceLine, project_track
from apex.alignment.smoothing import interp_matrix, penalized_fit, second_difference
from apex.alignment.types import RawLap


@dataclass(frozen=True)
class LineStations:
    """Timing-line stations on the reference (m). The finish line is station 0 / length."""

    s1: float
    s2: float
    length: float


@dataclass(frozen=True)
class MethodEConfig:
    lam_c: float = 1e6      # distance-domain penalty (m)
    lam_t: float = 1e3      # time-domain penalty (E-time variant)
    lam_pos: float = 0.01   # baseline C: smoothing of projected stations in time
    s_g: float = 1.0        # m, geometric/reference noise of a position sample
    s_tau: float = 0.033    # s, position timestamp jitter (M02a measurement, Suzuka)
    s_anchor: float = 0.001  # s, official timing event (near-hard constraint)
    lag: float = 0.09       # s, car-feed lag (M02a estimate)
    u_step: float = 5.0     # m, correction grid spacing (distance domain)
    t_step: float = 0.05    # s, correction grid spacing (time domain)
    dt: float = 0.01        # s, integration / output grid
    window: float = 100.0   # m, projection continuity window
    domain: str = "distance"
    compute_cov: bool = True  # False skips the posterior covariance (bulk evaluation)
    # Path model (distance domain only): an unobserved, smooth driven-line offset n(u) from
    # the reference changes station progress by n * kappa per metre (kappa = reference
    # curvature). Prior: n ~ N(0, s_n^2) per ell_n metres, smoothness lam_n * int n''^2.
    path_model: bool = False
    s_n: float = 3.0        # m
    ell_n: float = 50.0     # m
    lam_n: float = 1e4      # m^3


@dataclass
class StationTrack:
    """Reconstructed (not measured) station history of one lap."""

    method: str
    t: np.ndarray            # session time grid (s)
    sigma: np.ndarray        # reconstructed station (m), unwrapped, finish line = 0
    monotone: bool
    t_start: float           # official lap start time (s)
    q_of_t: np.ndarray | None = None
    nodes: np.ndarray | None = None
    cov: np.ndarray | None = None
    residuals: dict = field(default_factory=dict)

    def __post_init__(self):
        self.rate = np.gradient(self.sigma, self.t)  # station rate (m/s)
        self._sig_mono = np.maximum.accumulate(self.sigma)

    def station_at(self, t):
        return np.interp(t, self.t, self.sigma)

    def covers(self, sigma) -> bool:
        sigma = np.atleast_1d(sigma)
        return bool(np.all(sigma >= self._sig_mono[0]) and np.all(sigma <= self._sig_mono[-1]))

    def time_at(self, sigma):
        sigma = np.atleast_1d(np.asarray(sigma, dtype=float))
        if not self.covers(sigma):
            raise ValueError("Requested station outside reconstructed coverage")
        return np.interp(sigma, self._sig_mono, self.t)

    def _node_weights(self, t):
        q = np.interp(t, self.t, self.q_of_t)
        h = self.nodes[1] - self.nodes[0]
        i0 = np.clip(((q - self.nodes[0]) // h).astype(int), 0, len(self.nodes) - 2)
        f = (q - self.nodes[i0]) / h
        W = np.zeros((len(q), len(self.nodes)))
        W[np.arange(len(q)), i0] = 1 - f
        W[np.arange(len(q)), i0 + 1] = f
        return W

    def time_sd(self, sigma):
        """Model-based 1-sigma uncertainty of the passing time at each station (s)."""
        if self.cov is None:
            return np.full(np.atleast_1d(sigma).shape, np.nan)
        t = self.time_at(sigma)
        W = self._node_weights(t)
        var = np.einsum("ij,jk,ik->i", W, self.cov, W)
        return np.sqrt(np.maximum(var, 0)) / np.interp(t, self.t, self.rate)

    def interval_var(self, s_from, s_to):
        """Variance of t(s_to) - t(s_from) for paired arrays of stations."""
        s_from, s_to = np.atleast_1d(s_from), np.atleast_1d(s_to)
        if self.cov is None:
            return np.full(s_to.shape, np.nan)
        t1, t2 = self.time_at(s_from), self.time_at(s_to)
        W1 = self._node_weights(t1) / np.interp(t1, self.t, self.rate)[:, None]
        W2 = self._node_weights(t2) / np.interp(t2, self.t, self.rate)[:, None]
        D = W2 - W1  # dt = -dc / rate, the sign cancels in the variance
        return np.maximum(np.einsum("ij,jk,ik->i", D, self.cov, D), 0)

    def section_time(self, s1: float, s2: float):
        """(elapsed time between stations, model-based 1-sigma) in seconds."""
        t = self.time_at(np.array([s1, s2]))
        return float(t[1] - t[0]), float(np.sqrt(self.interval_var(s1, s2)[0]))


def integrate_speed(raw: RawLap, lag: float, dt: float):
    """Speed-integrated distance u (m) on a regular grid of the lag-corrected car clock."""
    tc = raw.car_t + lag
    tg = np.arange(tc[0], tc[-1], dt)
    v = np.interp(tg, tc, raw.speed_ms)
    u = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * dt)])
    return tg, u, v


def project_lap(raw: RawLap, ref: ReferenceLine, tg, u, window):
    """Project raw position samples inside the car-feed coverage. Returns t, sigma, lateral."""
    m = (raw.pos_t >= tg[0]) & (raw.pos_t <= tg[-1])
    tp = raw.pos_t[m]
    up = np.interp(tp, tg, u)
    s0 = up[0] - np.interp(raw.anchors.t_start, tg, u)
    sig, lat = project_track(ref, raw.x[m], raw.y[m], up, s0, window)
    return tp, sig, lat


def anchor_observations(raw: RawLap, lines: LineStations, tg):
    a = raw.anchors
    pairs = [(a.t_start, 0.0), (a.t_s1, lines.s1), (a.t_s2, lines.s2), (a.t_end, lines.length)]
    return [(t, s) for t, s in pairs if np.isfinite(t) and tg[0] <= t <= tg[-1]]


def _fit_with_path_model(q_obs, y_obs, w, nodes, ref: ReferenceLine, cfg: MethodEConfig):
    """Joint fit of the smooth correction c(u) and a driven-line offset field n(u).

    Total correction: c(u) + integral_0^u kappa(sigma(u')) n(u') du'  (linearised path-length
    ratio of a laterally offset line). kappa is evaluated at a first-pass station estimate.
    Returns the total correction on the nodes and its posterior covariance.
    """
    m, h = len(nodes), nodes[1] - nodes[0]
    c1, _ = penalized_fit(q_obs, y_obs, w, nodes, cfg.lam_c)
    kappa = ref.curvature(nodes + c1)
    T = np.tril(np.full((m, m), h))
    T[:, 0] = 0.5 * h
    T[np.arange(m), np.arange(m)] = 0.5 * h
    T[0, 0] = 0.0
    G = T * kappa[None, :]                       # (G n)_j = int_0^{u_j} kappa n du
    H = interp_matrix(q_obs, nodes)
    X = np.hstack([H, H @ G])
    D = second_difference(m)
    P = np.zeros((2 * m, 2 * m))
    P[:m, :m] = (cfg.lam_c / h**3) * (D.T @ D)
    P[m:, m:] = (cfg.lam_n / h**3) * (D.T @ D) + (h / (cfg.s_n**2 * cfg.ell_n)) * np.eye(m)
    A = X.T @ (w[:, None] * X) + P
    theta = np.linalg.solve(A, X.T @ (w * y_obs))
    Q = np.hstack([np.eye(m), G])
    total = Q @ theta
    cov = Q @ np.linalg.inv(A) @ Q.T if cfg.compute_cov else None
    return total, cov


def fit_method_e(raw: RawLap, ref: ReferenceLine, lines: LineStations,
                 cfg: MethodEConfig = MethodEConfig()) -> StationTrack:
    tg, u, v = integrate_speed(raw, cfg.lag, cfg.dt)
    tp, sp, lat = project_lap(raw, ref, tg, u, cfg.window)
    anchors = anchor_observations(raw, lines, tg)
    ta = np.array([t for t, _ in anchors])
    sa = np.array([s for _, s in anchors])

    t_obs = np.concatenate([tp, ta])
    y_obs = np.concatenate([sp, sa]) - np.interp(t_obs, tg, u)
    v_obs = np.maximum(np.interp(t_obs, tg, v), 1.0)
    s_obs = np.concatenate([np.sqrt(cfg.s_g**2 + (v_obs[:len(tp)] * cfg.s_tau) ** 2),
                            v_obs[len(tp):] * cfg.s_anchor])
    w = 1.0 / s_obs**2

    if cfg.domain == "distance":
        q_t, step, lam = u, cfg.u_step, cfg.lam_c
    elif cfg.domain == "time":
        q_t, step, lam = tg, cfg.t_step, cfg.lam_t
    else:
        raise ValueError("domain must be 'distance' or 'time'")
    q_obs = np.interp(t_obs, tg, q_t)
    nodes = np.arange(np.floor(q_obs.min() / step) * step, q_obs.max() + step, step)
    if cfg.path_model and cfg.domain != "distance":
        raise ValueError("path_model requires domain='distance'")
    if cfg.path_model:
        c, cov = _fit_with_path_model(q_obs, y_obs, w, nodes, ref, cfg)
    else:
        c, cov = penalized_fit(q_obs, y_obs, w, nodes, lam, return_cov=cfg.compute_cov)

    keep = (q_t >= nodes[0]) & (q_t <= nodes[-1])
    t_out = tg[keep]
    sigma = u[keep] + np.interp(q_t[keep], nodes, c)
    resid = sp - (np.interp(tp, tg, u) + np.interp(np.interp(tp, tg, q_t), nodes, c))
    return StationTrack(
        method=f"E-{cfg.domain}", t=t_out, sigma=sigma,
        monotone=bool(np.all(np.diff(sigma) > 0)), t_start=raw.anchors.t_start,
        q_of_t=q_t[keep], nodes=nodes, cov=cov,
        residuals={"t": tp, "sigma_obs": sp, "resid": resid, "lateral": lat,
                   "s_eff": s_obs[:len(tp)], "anchor_t": ta,
                   "anchor_resid": sa - np.interp(ta, t_out, sigma)},
    )
