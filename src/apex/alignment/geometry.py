"""Closed reference line, continuity-constrained projection and reference construction.

Station sigma is arc length (m) along the reference polyline, measured from vertex 0 and
taken modulo the closed length L. 'Lateral' is the signed perpendicular offset (m),
positive to the left of the direction of travel.
"""

from __future__ import annotations

import numpy as np

from apex.alignment.smoothing import penalized_fit


class ReferenceLine:
    """Closed polyline. The first vertex is not repeated at the end."""

    def __init__(self, xy: np.ndarray):
        xy = np.asarray(xy, dtype=float)
        if xy.ndim != 2 or xy.shape[1] != 2 or len(xy) < 3:
            raise ValueError("xy must be an (n>=3, 2) array")
        self.xy = xy
        nxt = np.roll(xy, -1, axis=0)
        self._d = nxt - xy
        self._seg = np.linalg.norm(self._d, axis=1)
        if np.any(self._seg <= 0):
            raise ValueError("Consecutive reference vertices must differ")
        self.s = np.concatenate([[0.0], np.cumsum(self._seg)[:-1]])
        self.length = float(self._seg.sum())

    def point_at(self, sigma: np.ndarray) -> np.ndarray:
        sigma = np.mod(np.asarray(sigma, dtype=float), self.length)
        i = np.clip(np.searchsorted(self.s, sigma, side="right") - 1, 0, len(self.s) - 1)
        u = (sigma - self.s[i]) / self._seg[i]
        return self.xy[i] + u[:, None] * self._d[i]

    def project_window(self, px, py, sigma_pred=None, window=None):
        """Project points onto the reference.

        If sigma_pred is given, only segments within +/- window (circular) of the predicted
        station are searched; this is what prevents wrong-branch matches at crossovers.
        Returns (sigma in [0, L), signed lateral offset).
        """
        px, py = np.atleast_1d(px).astype(float), np.atleast_1d(py).astype(float)
        out_s, out_n = np.empty(len(px)), np.empty(len(px))
        mid = self.s + 0.5 * self._seg
        for k in range(len(px)):
            if sigma_pred is None:
                cand = np.arange(len(self.s))
            else:
                ds = np.abs(np.mod(mid - sigma_pred[k] + self.length / 2, self.length)
                            - self.length / 2)
                cand = np.nonzero(ds <= window + self._seg)[0]
                if len(cand) == 0:
                    raise ValueError("Projection window contains no reference segments")
            a, d = self.xy[cand], self._d[cand]
            u = np.clip(((px[k] - a[:, 0]) * d[:, 0] + (py[k] - a[:, 1]) * d[:, 1])
                        / (self._seg[cand] ** 2), 0.0, 1.0)
            qx, qy = a[:, 0] + u * d[:, 0], a[:, 1] + u * d[:, 1]
            r2 = (px[k] - qx) ** 2 + (py[k] - qy) ** 2
            j = int(np.argmin(r2))
            out_s[k] = self.s[cand[j]] + u[j] * self._seg[cand[j]]
            cross = d[j, 0] * (py[k] - a[j, 1]) - d[j, 1] * (px[k] - a[j, 0])
            out_n[k] = np.sign(cross) * np.sqrt(r2[j])
        return np.mod(out_s, self.length), out_n

    def curvature(self, sigma, smooth: float = 10.0) -> np.ndarray:
        """Signed curvature (1/m, left turns positive) at stations, moving-average smoothed
        over about `smooth` metres."""
        heading = np.arctan2(self._d[:, 1], self._d[:, 0])
        dtheta = np.mod(np.roll(heading, -1) - heading + np.pi, 2 * np.pi) - np.pi
        ds = 0.5 * (self._seg + np.roll(self._seg, -1))
        k_vertex = np.roll(dtheta / ds, 1)  # curvature at vertex i (between seg i-1 and i)
        n = max(1, int(round(smooth / np.mean(self._seg))))
        if n > 1:
            kern = np.ones(n) / n
            k_vertex = np.convolve(np.concatenate([k_vertex[-n:], k_vertex, k_vertex[:n]]),
                                   kern, mode="same")[n:-n]
        sigma = np.mod(np.asarray(sigma, dtype=float), self.length)
        return np.interp(sigma, self.s, k_vertex, period=self.length)

    def rotate(self, sigma0: float) -> "ReferenceLine":
        """Return the same closed curve with station 0 moved to old station sigma0."""
        sigma0 = float(np.mod(sigma0, self.length))
        p0 = self.point_at(np.array([sigma0]))[0]
        i = int(np.searchsorted(self.s, sigma0, side="right"))
        xy = np.vstack([p0, self.xy[i:], self.xy[:i]])
        if np.linalg.norm(xy[1 % len(xy)] - p0) < 1e-9:
            xy = np.delete(xy, 1, axis=0)
        if np.linalg.norm(xy[-1] - p0) < 1e-9:
            xy = xy[:-1]
        return ReferenceLine(xy)


def _wrapdiff(a, b, period):
    return np.mod(a - b + period / 2, period) - period / 2


def project_track(ref: ReferenceLine, x, y, u, sigma_start: float, window: float):
    """Project a time-ordered sample sequence with continuity.

    u : speed-integrated distance (m) at each sample, used to predict the next station.
    sigma_start : predicted unwrapped station of the first sample.
    Returns unwrapped stations (continuous, may exceed [0, L)) and lateral offsets.
    """
    x, y, u = (np.asarray(a, dtype=float) for a in (x, y, u))
    sig = np.empty(len(x))
    lat = np.empty(len(x))
    pred = float(sigma_start)
    for k in range(len(x)):
        if k > 0:
            pred = sig[k - 1] + (u[k] - u[k - 1])
        s, n = ref.project_window(x[k:k + 1], y[k:k + 1], np.array([pred]), window)
        sig[k] = pred + _wrapdiff(s[0], pred, ref.length)
        lat[k] = n[0]
    return sig, lat


def build_reference(stations, x, y, *, period: float, step: float = 2.5,
                    lam: float = 50.0) -> ReferenceLine:
    """Fit x(sigma), y(sigma) as periodic penalised splines to pooled samples.

    stations : current station estimates of each pooled sample (m, any unwrapping).
    lam      : smoothing in m^3 (penalty on x'' and y'' per metre of station).
    """
    s = np.mod(np.asarray(stations, dtype=float), period)
    n = int(round(period / step))
    grid = np.arange(n) * (period / n)
    w = np.ones_like(s)
    fx, _ = penalized_fit(s, x, w, grid, lam, periodic=True, period=period)
    fy, _ = penalized_fit(s, y, w, grid, lam, periodic=True, period=period)
    return ReferenceLine(np.column_stack([fx, fy]))
