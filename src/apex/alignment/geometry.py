"""Closed reference line, continuity-constrained projection and reference construction.

Station sigma is arc length (m) along the reference polyline, measured from vertex 0 and
taken modulo the closed length L. 'Lateral' is the signed perpendicular offset (m),
positive to the left of the direction of travel.
"""

from __future__ import annotations

import numpy as np

from apex.alignment.smoothing import penalized_fit

# Coordinates (m) below this magnitude, and segments longer than its inverse, cannot overflow
# or divide by zero in the nearest-point arithmetic (squares stay below 1e301).
_TAME = 1e150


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
        # Windowed projection binary-searches the segment midpoints. They never decrease:
        # s is a running sum, and rounding is monotone, so
        # fl(s[i] + seg[i]/2) <= fl(s[i] + seg[i]) = s[i+1] <= fl(s[i+1] + seg[i+1]/2).
        # Ties (vertex spacing below the resolution of the stations) are kept by the search.
        self._mid = self.s + 0.5 * self._seg
        self._all = np.arange(len(self.s))
        self._maxseg = float(self._seg.max())
        self._ax, self._ay = xy[:, 0].copy(), xy[:, 1].copy()
        self._dx, self._dy = self._d[:, 0].copy(), self._d[:, 1].copy()
        # Batched projection also evaluates segments the window then excludes. That is
        # harmless only when no such evaluation can overflow, underflow to a zero divisor or
        # meet infinity (which strict NumPy error handling would raise on, and the full search
        # would never meet); other lines and samples use the full search.
        self._tame = bool(np.all(np.isfinite(xy)) and np.abs(xy).max() < _TAME
                          and self._seg.min() > 1 / _TAME)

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
        for k in range(len(px)):
            cand = (self._all if sigma_pred is None
                    else self._window_candidates(sigma_pred[k], window))
            out_s[k], out_n[k] = self._nearest(px[k], py[k], cand)
        return np.mod(out_s, self.length), out_n

    def _reach(self, pred, window):
        """Half-width of a midpoint arc around `pred` holding every segment within the
        window: the window, the longest segment, and a rounding margin many orders above
        the error of the circular-distance arithmetic."""
        return window + self._maxseg + 1e-6 * (self.length + abs(pred)) + 1e-6

    def _window_superset(self, pred, window):
        """Ascending indices of every segment whose midpoint could lie within the window of
        `pred`, or None when the whole lap must be searched. No segment the exact test in
        `_window_candidates` accepts is ever left out."""
        p = float(pred)
        return self._arc(p, self._reach(p, window))

    def _arc(self, center, half):
        """Ascending indices of the segments whose midpoints lie within `half` (circular)
        of `center`, or None when that arc is not finite or covers half the lap."""
        length = self.length
        if not np.isfinite(center + half) or 2 * half >= length:   # NaN or inf, too
            return None
        c = float(np.mod(center, length))
        lo, hi = c - half, c + half
        mid, n = self._mid, len(self._mid)
        idx = np.arange(np.searchsorted(mid, lo, "left"), np.searchsorted(mid, hi, "right"))
        if lo < 0:
            idx = np.concatenate([idx, np.arange(np.searchsorted(mid, lo + length, "left"), n)])
        elif hi > length:
            idx = np.concatenate([np.arange(np.searchsorted(mid, hi - length, "right")), idx])
        return idx

    def _window_candidates(self, pred, window):
        """Indices, ascending, of the segments within +/- window (circular) of `pred`.

        The same test as a search over every segment, applied only to the neighbourhood
        `_window_superset` returns, so the selected segments are identical."""
        # Only a scalar prediction and window have a neighbourhood; any other shape the
        # arithmetic broadcasts is searched over the whole lap, as before.
        idx = (self._window_superset(pred, window)
               if np.ndim(pred) == 0 and np.ndim(window) == 0 else None)
        mid, seg = (self._mid, self._seg) if idx is None else (self._mid[idx], self._seg[idx])
        ds = np.abs(np.mod(mid - pred + self.length / 2, self.length) - self.length / 2)
        keep = np.nonzero(ds <= window + seg)[0]
        if len(keep) == 0:
            raise ValueError("Projection window contains no reference segments")
        return keep if idx is None else idx[keep]

    def _nearest(self, px, py, cand):
        """(unwrapped station, signed lateral offset) of the nearest point on the
        candidate segments to (px, py)."""
        a, d = self.xy[cand], self._d[cand]
        u = np.clip(((px - a[:, 0]) * d[:, 0] + (py - a[:, 1]) * d[:, 1])
                    / (self._seg[cand] ** 2), 0.0, 1.0)
        qx, qy = a[:, 0] + u * d[:, 0], a[:, 1] + u * d[:, 1]
        r2 = (px - qx) ** 2 + (py - qy) ** 2
        j = int(np.argmin(r2))
        s = self.s[cand[j]] + u[j] * self._seg[cand[j]]
        cross = d[j, 0] * (py - a[j, 1]) - d[j, 1] * (px - a[j, 0])
        return s, np.sign(cross) * np.sqrt(r2[j])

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
    block = None
    batched = ref._tame and np.ndim(window) == 0
    for k in range(len(x)):
        if k > 0:
            pred = sig[k - 1] + (u[k] - u[k - 1])
        if batched and (block is None or not block.covers(k, pred)):
            block = _TrackBlock.around(ref, x, y, u, k, pred, window)
            if block is not None and not block.covers(k, pred):
                block = None
        if block is None:
            # project_window for one point, without its per-call array handling
            s, n = ref._nearest(x[k], y[k], ref._window_candidates(pred, window))
        else:
            s, n = block.nearest(k, pred)
        sig[k] = pred + _wrapdiff(np.mod(s, ref.length), pred, ref.length)
        lat[k] = n
    return sig, lat


_BLOCK = 32      # samples whose nearest-point arithmetic is evaluated together
_SLACK = 30.0    # m of drift allowed between the projected and the predicted stations


class _TrackBlock:
    """The nearest-point arithmetic of up to _BLOCK consecutive samples against one shared
    neighbourhood of segments, evaluated at once.

    Each sample still applies the exact window test to its own prediction, and uses the
    block only when its whole search neighbourhood (`ReferenceLine._reach`) lies inside the
    shared one, so it selects the same segments and gets the same bits as a search of the
    whole lap; otherwise a new block is built around it. Element by element, the arithmetic
    is the same operations in the same order as `ReferenceLine._nearest`.
    """

    def __init__(self, ref, x, y, start, stop, center, half, idx, window):
        self.ref, self.start, self.stop = ref, start, stop
        self.center, self.half, self.window = center, half, window
        self.mid, self.seg, self.s = ref._mid[idx], ref._seg[idx], ref.s[idx]
        self.thr = window + self.seg
        ax, ay, dx, dy = ref._ax[idx], ref._ay[idx], ref._dx[idx], ref._dy[idx]
        px, py = x[start:stop, None], y[start:stop, None]
        self.u = np.clip(((px - ax) * dx + (py - ay) * dy) / (self.seg ** 2), 0.0, 1.0)
        qx, qy = ax + self.u * dx, ay + self.u * dy
        self.r2 = (px - qx) ** 2 + (py - qy) ** 2
        self.px, self.py = x[start:stop], y[start:stop]
        self.ax, self.ay, self.dx, self.dy = ax, ay, dx, dy

    @classmethod
    def around(cls, ref, x, y, u, start, pred, window):
        """A block from `start`, sized from the predicted advance, or None when its
        neighbourhood would not be finite or would cover half the lap."""
        stop = min(start + _BLOCK, len(x))
        px, py = x[start:stop], y[start:stop]
        if not (np.all(np.abs(px) < _TAME) and np.all(np.abs(py) < _TAME)):   # NaN too
            return None
        du = u[start:stop] - u[start]
        lo, hi = min(float(du.min()), 0.0), max(float(du.max()), 0.0)
        reach = ref._reach(abs(pred) + (hi - lo), window)
        center = pred + 0.5 * (lo + hi)
        half = 0.5 * (hi - lo) + reach + _SLACK
        idx = ref._arc(center, half)
        if idx is None or len(idx) == 0:
            return None
        return cls(ref, x, y, start, stop, center, half, idx, window)

    def covers(self, k, pred):
        """Whether sample k is in the block and its whole search neighbourhood lies inside
        the shared one (with a rounding margin; False for a NaN prediction)."""
        if not self.start <= k < self.stop:
            return False
        length = self.ref.length
        off = abs(float(np.mod(pred - self.center + length / 2, length)) - length / 2)
        tol = 1e-6 * (length + abs(pred) + abs(self.center)) + 1e-6
        return bool(off + self.ref._reach(pred, self.window) + tol <= self.half)

    def nearest(self, k, pred):
        """`ReferenceLine._nearest` over the segments within the window of `pred`."""
        length = self.ref.length
        ds = np.abs(np.mod(self.mid - pred + length / 2, length) - length / 2)
        loc = np.flatnonzero(ds <= self.thr)
        if len(loc) == 0:
            raise ValueError("Projection window contains no reference segments")
        row = k - self.start
        r2 = self.r2[row, loc]
        i = loc[int(np.argmin(r2))]
        s = self.s[i] + self.u[row, i] * self.seg[i]
        px, py = self.px[row], self.py[row]
        cross = self.dx[i] * (py - self.ay[i]) - self.dy[i] * (px - self.ax[i])
        return s, np.sign(cross) * np.sqrt(self.r2[row, i])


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
