"""The windowed projection must give bit-identical results to the original full search.

`_full_project_window` and `_full_project_track` are verbatim copies of the implementation
before the windowed candidate search; the production code must reproduce them exactly.
"""

import numpy as np
import pytest

from apex.alignment import geometry
from apex.alignment.geometry import ReferenceLine, project_track


def _full_project_window(ref, px, py, sigma_pred=None, window=None):
    px, py = np.atleast_1d(px).astype(float), np.atleast_1d(py).astype(float)
    out_s, out_n = np.empty(len(px)), np.empty(len(px))
    mid = ref.s + 0.5 * ref._seg
    for k in range(len(px)):
        if sigma_pred is None:
            cand = np.arange(len(ref.s))
        else:
            ds = np.abs(np.mod(mid - sigma_pred[k] + ref.length / 2, ref.length)
                        - ref.length / 2)
            cand = np.nonzero(ds <= window + ref._seg)[0]
            if len(cand) == 0:
                raise ValueError("Projection window contains no reference segments")
        a, d = ref.xy[cand], ref._d[cand]
        u = np.clip(((px[k] - a[:, 0]) * d[:, 0] + (py[k] - a[:, 1]) * d[:, 1])
                    / (ref._seg[cand] ** 2), 0.0, 1.0)
        qx, qy = a[:, 0] + u * d[:, 0], a[:, 1] + u * d[:, 1]
        r2 = (px[k] - qx) ** 2 + (py[k] - qy) ** 2
        j = int(np.argmin(r2))
        out_s[k] = ref.s[cand[j]] + u[j] * ref._seg[cand[j]]
        cross = d[j, 0] * (py[k] - a[j, 1]) - d[j, 1] * (px[k] - a[j, 0])
        out_n[k] = np.sign(cross) * np.sqrt(r2[j])
    return np.mod(out_s, ref.length), out_n


def _wrapdiff(a, b, period):
    return np.mod(a - b + period / 2, period) - period / 2


def _full_project_track(ref, x, y, u, sigma_start, window):
    x, y, u = (np.asarray(a, dtype=float) for a in (x, y, u))
    sig = np.empty(len(x))
    lat = np.empty(len(x))
    pred = float(sigma_start)
    for k in range(len(x)):
        if k > 0:
            pred = sig[k - 1] + (u[k] - u[k - 1])
        s, n = _full_project_window(ref, x[k:k + 1], y[k:k + 1], np.array([pred]), window)
        sig[k] = pred + _wrapdiff(s[0], pred, ref.length)
        lat[k] = n[0]
    return sig, lat


def _circuit(rng, n=900, irregular=True):
    """A closed, wobbly loop with uneven vertex spacing (a few hundred metres to km)."""
    t = np.sort(rng.uniform(0, 2 * np.pi, n)) if irregular else np.linspace(0, 2 * np.pi, n,
                                                                            endpoint=False)
    r = 800 + 120 * np.sin(3 * t) + 40 * np.cos(7 * t)
    return ReferenceLine(np.column_stack([r * np.cos(t), r * np.sin(t)]))


def _figure_eight(n=1200):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    return ReferenceLine(np.column_stack([600 * np.sin(t), 300 * np.sin(2 * t)]))


def _drive(ref, rng, laps=2.3, start=0.0, noise=6.0, step=7.0):
    stations = start + np.arange(0, laps * ref.length, step)
    xy = ref.point_at(stations) + rng.normal(0, noise, (len(stations), 2))
    u = stations - stations[0] + rng.normal(0, 1.5, len(stations))
    return xy[:, 0], xy[:, 1], u, stations[0]


def _same(a, b):
    assert np.array_equal(a, b, equal_nan=True)
    # Signed zeros and NaN payloads aside, the bits must match exactly.
    assert np.array_equal(np.signbit(a), np.signbit(b))


@pytest.mark.parametrize("seed", range(6))
@pytest.mark.parametrize("window", [100.0, 25.0, 3.0])
def test_windowed_track_projection_is_bit_identical(seed, window):
    rng = np.random.default_rng(seed)
    ref = _circuit(rng)
    start = rng.uniform(-ref.length, 2 * ref.length)
    x, y, u, s0 = _drive(ref, rng, start=start)
    got = project_track(ref, x, y, u, s0, window)
    want = _full_project_track(ref, x, y, u, s0, window)
    _same(got[0], want[0])
    _same(got[1], want[1])


def test_crossover_and_wrap_start_stay_bit_identical():
    rng = np.random.default_rng(11)
    ref = _figure_eight()
    for start in (ref.length - 3.0, 0.0, -ref.length * 4 + 1.0, ref.length * 7.5):
        x, y, u, s0 = _drive(ref, rng, laps=1.4, start=start, noise=2.0)
        got = project_track(ref, x, y, u, s0, 100.0)
        want = _full_project_track(ref, x, y, u, s0, 100.0)
        _same(got[0], want[0])
        _same(got[1], want[1])


def test_window_wider_than_half_the_lap_matches_full_search():
    rng = np.random.default_rng(3)
    ref = _circuit(rng, n=200)
    x, y, u, s0 = _drive(ref, rng, laps=1.1)
    for window in (ref.length / 2, ref.length, 1e9, np.inf):
        got = project_track(ref, x, y, u, s0, window)
        want = _full_project_track(ref, x, y, u, s0, window)
        _same(got[0], want[0])
        _same(got[1], want[1])


def test_missing_positions_and_speeds_match_full_search():
    rng = np.random.default_rng(5)
    ref = _circuit(rng)
    x, y, u, s0 = _drive(ref, rng, laps=0.6)
    # A missing final position cannot feed a later prediction, so it survives as NaN.
    xl, yl = x.copy(), y.copy()
    xl[-1], yl[-1] = np.nan, np.nan
    got = project_track(ref, xl, yl, u, s0, 100.0)
    want = _full_project_track(ref, xl, yl, u, s0, 100.0)
    _same(got[0], want[0])
    _same(got[1], want[1])
    assert np.isnan(got[0][-1]) and np.isfinite(got[0][:-1]).all()
    # Anywhere else it makes the next prediction NaN, and both raise the same error;
    # so does a missing speed-integrated distance.
    xm, um = x.copy(), u.copy()
    xm[40], um[30] = np.nan, np.nan
    for xs, us in ((xm, u), (x, um)):
        with pytest.raises(ValueError, match="no reference segments"):
            _full_project_track(ref, xs, y, us, s0, 100.0)
        with pytest.raises(ValueError, match="no reference segments"):
            project_track(ref, xs, y, us, s0, 100.0)


def test_empty_window_raises_like_full_search():
    ref = _circuit(np.random.default_rng(1), n=50, irregular=False)
    far = ref.point_at(np.array([0.0]))[0]
    for window in (-1e6, np.nan):
        with pytest.raises(ValueError, match="no reference segments"):
            _full_project_window(ref, far[:1], far[1:], np.array([10.0]), window)
        with pytest.raises(ValueError, match="no reference segments"):
            ref.project_window(far[:1], far[1:], np.array([10.0]), window)
        with pytest.raises(ValueError, match="no reference segments"):
            project_track(ref, far[:1], far[1:], np.zeros(1), 10.0, window)


@pytest.mark.parametrize("seed", range(4))
def test_batched_window_projection_is_bit_identical(seed):
    rng = np.random.default_rng(100 + seed)
    ref = _circuit(rng)
    x, y, _, _ = _drive(ref, rng, laps=1.0, step=11.0)
    pred = np.arange(len(x)) * 11.0 + rng.normal(0, 20, len(x)) - ref.length
    for window in (100.0, 40.0):
        got = ref.project_window(x, y, pred, window)
        want = _full_project_window(ref, x, y, pred, window)
        _same(got[0], want[0])
        _same(got[1], want[1])
    got = ref.project_window(x, y)
    want = _full_project_window(ref, x, y)
    _same(got[0], want[0])
    _same(got[1], want[1])


def test_window_candidates_equal_the_full_predicate_and_stay_local():
    rng = np.random.default_rng(9)
    ref = _circuit(rng, n=2000)
    mid = ref.s + 0.5 * ref._seg
    for p in rng.uniform(-3 * ref.length, 3 * ref.length, 200).tolist() + [0.0, ref.length,
                                                                           -1e-300, 1e-300]:
        for window in (100.0, 3.0, ref.length / 2 - 2 * ref._seg.max(), ref.length / 2):
            ds = np.abs(np.mod(mid - p + ref.length / 2, ref.length) - ref.length / 2)
            want = np.nonzero(ds <= window + ref._seg)[0]
            got = ref._window_candidates(p, window)
            assert np.array_equal(got, want)
    # The search inspects a neighbourhood of the prediction, not the whole lap.
    assert len(ref._window_superset(0.5 * ref.length, 100.0)) < len(ref.s) / 4


def test_tied_midpoints_at_large_stations_match_full_search():
    # Vertex spacing far below the resolution of the station values (ulp 16 m at 1e17 m)
    # makes several segment midpoints equal; every tied segment must stay a candidate.
    xy = np.array([[0.0, 0.0], [5e16, 0.0], [1e17, 0.0], [1e17, 1.0], [1e17, 3.0],
                   [1e17, 6.0], [5e16, 6.0], [0.0, 6.0]])
    ref = ReferenceLine(xy)
    assert np.all(np.diff(ref._mid) >= 0) and np.any(np.diff(ref._mid) == 0)
    assert ref._window_superset(1e17, 10.0) is not None   # the windowed path is exercised
    px, py = np.array([1e17, 1e17 + 2.0, 1e17 - 1.0]), np.array([2.0, 4.5, 5.0])
    pred = np.full(3, 1e17)
    got = ref.project_window(px, py, pred, 10.0)
    want = _full_project_window(ref, px, py, pred, 10.0)
    _same(got[0], want[0])
    _same(got[1], want[1])


@pytest.mark.parametrize("last", [20.0, 7.3, 1e-3, 123.456])
def test_projection_onto_the_end_of_the_lap_wraps_like_full_search(last):
    # A point just past vertex 0, seen from the last segment only (segment 0 is outside
    # the window), projects to station L, which must wrap exactly as before.
    xy = np.array([[0.0, 0.0], [2.0, 0.0], [2.0, 50.0], [-last, 50.0], [-last, 0.0]])
    ref = ReferenceLine(xy)
    pred = ref.length - last / 2
    x, y, u = np.array([5.0]), np.array([0.3]), np.zeros(1)
    got = project_track(ref, x, y, u, pred, 0.5)
    want = _full_project_track(ref, x, y, u, pred, 0.5)
    _same(got[0], want[0])
    _same(got[1], want[1])


@pytest.mark.parametrize("block,slack", [(1, 30.0), (2, 0.0), (7, 5.0), (32, 30.0),
                                         (500, 300.0), (10_000, 0.0), (32, -60.0)])
def test_track_projection_does_not_depend_on_the_batching(monkeypatch, block, slack):
    # Batching is a speed device only: block size and slack change how often the shared
    # segment neighbourhood is rebuilt, never the result.
    monkeypatch.setattr(geometry, "_BLOCK", block)
    monkeypatch.setattr(geometry, "_SLACK", slack)
    rng = np.random.default_rng(block)
    for ref in (_circuit(rng), _figure_eight()):
        x, y, u, s0 = _drive(ref, rng, laps=1.7, start=rng.uniform(-2e4, 2e4), step=5.0)
        for window in (100.0, 12.0):
            got = project_track(ref, x, y, u, s0, window)
            want = _full_project_track(ref, x, y, u, s0, window)
            _same(got[0], want[0])
            _same(got[1], want[1])


def test_batched_track_projection_follows_a_reversing_or_jumping_prediction():
    # Speed-integrated distance that stalls, runs backwards and jumps forces the shared
    # neighbourhood to be rebuilt mid-block; the stations must still match exactly.
    rng = np.random.default_rng(21)
    ref = _circuit(rng)
    x, y, u, s0 = _drive(ref, rng, laps=1.2, step=6.0)
    u = u.copy()
    u[100:140] = u[100]                          # stall
    u[200:260] -= np.linspace(0, 400, 60)        # run backwards
    u[300:] += 900.0                             # jump
    got = project_track(ref, x, y, u, s0, 100.0)
    want = _full_project_track(ref, x, y, u, s0, 100.0)
    _same(got[0], want[0])
    _same(got[1], want[1])
