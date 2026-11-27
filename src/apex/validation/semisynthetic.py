"""M06 E2 semi-synthetic recovery (proposal §6.2, §10.1 R-E2).

A simulated session = 10 teams x 2 drivers x 5 laps on a REAL development reference, with
speed profiles drawn from that circuit's real cohort laps (one profile per simulated driver;
laps of a driver differ by a small uniform speed offset). Official events are exact truth;
the generator injects ONE error type into the telemetry (per-lap random sign):

  G-shift  per-lap time shift tau of the position timestamps BEFORE projection (+tau: the
           stamped position is the true position tau earlier, i.e. C runs tau late)
  G-metre  per-lap constant along-track displacement b of every position sample (clock-free)
  G-line   per-session line-station shift: official S1/S2 events generated at s_j + d
  G-path   per-lap speed scale in [1.002, 1.006] and lateral driven-line offset in [0, A] m
  G-lag    per-lap car-to-position relative lag: car feed lag 0.09 +/- 0.05 s (cfg keeps 0.09)
  G-mix    25 ms shift + 1 m displacement (independent signs)

Fold calibration (documented compute deviation): the reference GEOMETRY is the generating
reference; the finish-line rotation and S1/S2 stations are estimated per LOTO fold by the
build_session_reference median rule (session.event_station) from the other teams' laps.
Re-fitting the geometry for every fold of ~400 simulated sessions (~80 h) is not affordable;
geometry error is therefore not part of these generators.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from apex.alignment.geometry import ReferenceLine, project_track
from apex.alignment.method_e import LineStations, MethodEConfig, integrate_speed, project_lap
from apex.alignment.synthetic import SimOptions, simulate_lap
from apex.validation.heldout import (
    CrossingError,
    c_trajectory,
    candidates_from_c,
    crossings,
    shift_estimates,
)

GENERATORS = ("G-shift", "G-metre", "G-line", "G-path", "G-lag", "G-mix")
CLOCK_FREE = ("G-metre", "G-line", "G-path", "G-lag")


@dataclass(frozen=True)
class Spec:
    generator: str
    amplitude: float          # ms (shift), m (metre, line, path lateral), s (lag)


def _wrap(x, period):
    return np.mod(x + period / 2, period) - period / 2


def _displace(raw, truth, ref: ReferenceLine, b: float):
    """Move every position sample b metres along the reference (keeps its lateral vector).
    Stations come from the continuity projection (figure-eight safe), seeded from the truth."""
    if b == 0:
        return raw
    xy = np.column_stack([raw.x, raw.y])
    u = np.concatenate([[0.0], np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))])
    s0 = float(np.interp(raw.pos_t[0], truth.t, truth.sigma))
    s, _ = project_track(ref, raw.x, raw.y, u, s0, 100.0)
    p0 = ref.point_at(s)
    p1 = ref.point_at(s + b)
    x = raw.x + (p1[:, 0] - p0[:, 0])
    y = raw.y + (p1[:, 1] - p0[:, 1])
    return replace(raw, x=np.round(x, 1), y=np.round(y, 1))


def simulate_session(ref: ReferenceLine, kappa, profiles, spec: Spec, lines_frac, seed: int,
                     n_affected: int = 3):
    """Return list of dicts: raw, truth, team, driver, lap, injected tau (s) and b (m).

    Design (fixed before any real-reference run; see docs/research/m06/progress.md): the
    error is injected into ALL laps of `n_affected` randomly chosen teams with the session's
    SIGNED amplitude; the other teams form a clean calibration fleet. A common shift of every
    lap is absorbed by the LOTO line stations and is not identifiable by construction, and
    random per-lap signs make the fleet median land on one mode of a bimodal distribution.
    G-line is a session-level shift of both interior lines for every lap.
    """
    rng = np.random.default_rng(seed)
    laps = []
    affected = set(rng.choice(10, n_affected, replace=False).tolist())
    if spec.generator == "G-shift-mixed":       # stress case: EVERY lap, random sign
        affected = set(range(10))
    d_line = spec.amplitude if spec.generator == "G-line" else 0.0
    prof_idx = rng.choice(len(profiles), 20, replace=len(profiles) < 20)
    for team in range(10):
        hit = team in affected
        for dslot in range(2):
            drv = 2 * team + dslot
            prof = profiles[prof_idx[drv]]
            for k in range(5):
                lap_seed = int(rng.integers(0, 2**31 - 1))
                opts = SimOptions(lag=0.09, speed_offset=float(rng.uniform(-0.3, 0.3)),
                                  t0=1000.0 + 150.0 * (5 * drv + k),
                                  timing_lines=tuple(lines_frac))
                scale, lat = float(rng.uniform(1.002, 1.006)), float(rng.uniform(0, 1))
                tau, b = 0.0, 0.0
                if hit and spec.generator == "G-shift":
                    tau = spec.amplitude / 1e3
                elif spec.generator == "G-shift-mixed":
                    tau = float(rng.choice([-1.0, 1.0])) * spec.amplitude / 1e3
                elif hit and spec.generator == "G-metre":
                    b = spec.amplitude
                elif hit and spec.generator == "G-path":
                    opts = replace(opts, speed_scale=scale, lateral_amp=lat * spec.amplitude)
                elif hit and spec.generator == "G-lag":
                    opts = replace(opts, lag=0.09 + spec.amplitude)
                elif hit and spec.generator == "G-mix":
                    tau, b = np.sign(spec.amplitude) * 0.025, 1.0
                raw, truth = simulate_lap(ref, kappa, opts, seed=lap_seed, profile=prof)
                if tau:
                    raw = replace(raw, pos_t=raw.pos_t + tau)
                if b:
                    raw = _displace(raw, truth, ref, b)
                if d_line:
                    a = raw.anchors
                    t1 = float(np.interp(truth.s1 + d_line, truth.sigma, truth.t))
                    t2 = float(np.interp(truth.s2 + d_line, truth.sigma, truth.t))
                    raw = replace(raw, anchors=replace(a, t_s1=round(t1, 3), t_s2=round(t2, 3)))
                laps.append(dict(raw=raw, truth=truth, team=team, driver=drv, lap=k,
                                 tau=tau, b=b, affected=hit))
    return laps


def _event_stations(raw, ref, cfg):
    """session.event_station for the four events, computed with one projection."""
    tg, u, _ = integrate_speed(raw, cfg.lag, cfg.dt)
    tp, sp, _ = project_lap(raw, ref, tg, u, cfg.window)
    a = raw.anchors
    out = []
    for t in (a.t_start, a.t_s1, a.t_s2, a.t_end):
        near = np.argsort(np.abs(tp - t))[:6]
        out.append(float(np.median(sp[near] + np.interp(t, tg, u) - np.interp(tp[near], tg, u))))
    return out


def analyse_session(laps, ref: ReferenceLine, cfg: MethodEConfig):
    """Per-lap rows: tau_hat (SF), C point errors at S1/S2 (fold coordinates), comparator,
    D single-withheld errors and M3 predictors. Errors in ms."""
    L = ref.length
    pre = []
    for d in laps:
        raw = d["raw"]
        try:
            ev = _event_stations(raw, ref, cfg)
            tc, sc = c_trajectory(raw, ref, cfg)
            pre.append(dict(ev=ev, tc=tc, sc=sc))
        except Exception:  # noqa: BLE001 - counted as failure
            pre.append(None)
    teams = sorted({d["team"] for d in laps})
    folds = {}
    for T in teams:
        oth = [p for p, d in zip(pre, laps) if p is not None and d["team"] != T]
        rot = float(np.median([_wrap(e, L) for p in oth for e in (p["ev"][0], p["ev"][3])]))
        s1 = float(np.median([np.mod(p["ev"][1] - rot, L) for p in oth]))
        s2 = float(np.median([np.mod(p["ev"][2] - rot, L) for p in oth]))
        folds[T] = (rot, LineStations(s1=s1, s2=s2, length=L))

    def c_err(i, T):
        p, d = pre[i], laps[i]
        rot, ln = folds[T]
        a = d["raw"].anchors
        h1, h2 = crossings(p["tc"], p["sc"] - rot, ln)        # full R-cross window
        return 1e3 * (h1 - a.t_s1), 1e3 * (h2 - a.t_s2)

    rows = []
    for i, d in enumerate(laps):
        if pre[i] is None:
            rows.append(dict(team=d["team"], driver=d["driver"], lap=d["lap"], fail="pre"))
            continue
        T = d["team"]
        rot, ln = folds[T]
        a = d["raw"].anchors
        tc, sc = pre[i]["tc"], pre[i]["sc"] - rot
        rec = dict(team=T, driver=d["driver"], lap=d["lap"], tau_true=1e3 * d["tau"],
                   b_true=d["b"], affected=d["affected"], fail="")
        try:
            sf = [(a.t_start, 0.0), (a.t_end, L)]
            est = shift_estimates(tc, sc, sf, cfg)
            # R-mech inclusion as on real data: exclude laps whose SF D violates R-cross
            dsf = candidates_from_c(tc, sc, sf, cfg)[0]["D"]
            crossings(*dsf, ln)
            rec["tau_hat"] = 1e3 * est["tau"]
            rec["e_s1"], rec["e_s2"] = c_err(i, T)
            comp = []
            for j, dd in enumerate(laps):
                if dd["team"] != T and pre[j] is not None:
                    try:
                        comp.append(c_err(j, T))
                    except CrossingError:
                        pass
            comp = np.array(comp)
            rec["comp_s1"], rec["comp_s2"] = comp.mean(axis=0)
            for mask, line, t_line in (("s1w", ln.s1, a.t_s1), ("s2w", ln.s2, a.t_s2)):
                anc = [(a.t_start, 0.0), (a.t_end, L)]
                anc.insert(1, (a.t_s2, ln.s2) if mask == "s1w" else (a.t_s1, ln.s1))
                cand, e3 = candidates_from_c(tc, sc, anc, cfg)
                idx = 0 if mask == "s1w" else 1
                rec[f"eD_{mask}"] = 1e3 * (crossings(*cand["D"], ln)[idx] - t_line)
                tcj = crossings(tc, sc, ln)[idx]
                qj = float(np.interp(tcj, tc, np.gradient(sc, tc)))
                iq = float(np.interp(tcj, e3["ta"], e3["q"]))
                rec[f"tau3_{mask}"] = 1e3 * e3["tau"]
                rec[f"lev_{mask}"] = 1.0 - iq / qj
        except Exception as ex:  # noqa: BLE001
            rec["fail"] = type(ex).__name__
        rows.append(rec)
    return rows
