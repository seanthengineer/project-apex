"""M06 session harness: cleaning, eligibility, cohort, LOTO folds and per-lap scoring.

No FastF1 here. Inputs are LapTelemetry objects from apex.validation.fastf1_adapter.

Cohort (proposal §4.2): label availability (label branch) AND predictive eligibility (masked
branch: provider flags as given, position proximity checked ONLY at the retained start and
finish events, no zero-filled rows, usable after M05 cleaning). Fixed before any method runs
and identical for every method. Calibration laps use the full M02 alignment eligibility
(all four events) and are cleaned the same way.
"""

from __future__ import annotations

import time
from dataclasses import replace

import numpy as np
import pandas as pd

from apex.alignment.method_e import LineStations, MethodEConfig
from apex.alignment.quality import _largest_time_gap, alignment_eligibility
from apex.alignment.session import build_session_reference
from apex.corners.telemetry import LapTelemetry, drop_samples, suspect_samples, unreliable_samples
from apex.validation.heldout import (
    CrossingError,
    ab_variant,
    anchor_list,
    c_trajectory,
    candidates_from_c,
    crossings,
    e_variant,
    masked_anchors,
    with_anchors,
)

MIN_RETAINED = 3
FLAG_KEYS = ("is_accurate", "deleted", "track_status", "pit_in", "pit_out")
SF_METHODS = ("A", "B", "K0", "K1a", "K1b", "K1c", "D", "E-dist", "E-path", "E-time")
FAIL_SET = ("D", "K0", "K1b", "K1c", "E-path", "E-dist")   # R-fail fixed method set


def clean_lap(tel: LapTelemetry):
    """M05 amendment D1 cleaning (fixed point of the stale rules after unreliable_samples).
    Returns (cleaned LapTelemetry or None if < MIN_RETAINED samples remain, n_removed)."""
    n = len(tel.raw.car_t)
    mask = unreliable_samples(tel).copy()
    for _ in range(n + 1):
        if int((~mask).sum()) < MIN_RETAINED:
            return None, int(mask.sum())
        extra = suspect_samples(drop_samples(tel, mask))
        if not extra.any():
            return drop_samples(tel, mask), int(mask.sum())
        mask[np.flatnonzero(~mask)[extra]] = True
    raise RuntimeError("cleaning did not converge")


def predictive_eligibility(tel: LapTelemetry, anchor_tol: float = 0.75):
    """M02 eligibility with the proximity check ONLY at the retained start/finish events."""
    flags = {k: tel.meta.get(k) for k in FLAG_KEYS}
    ok, reasons = alignment_eligibility(flags, tel.raw, anchor_tol)
    # alignment_eligibility rejects NaN interior events by design; that reason is expected
    # for a masked lap and is replaced by the start/finish-only proximity rule.
    reasons = [r for r in reasons if r not in ("missing official timing event",)
               and not r.startswith("no position sample within")]
    a = tel.raw.anchors
    for t in (a.t_start, a.t_end):
        if not np.isfinite(t):
            reasons.append("missing start/finish event")
        elif np.min(np.abs(tel.raw.pos_t - t)) > anchor_tol:
            reasons.append(f"no position sample within {anchor_tol} s of start/finish")
    return len(reasons) == 0, reasons


def calibration_eligibility(tel: LapTelemetry):
    flags = {k: tel.meta.get(k) for k in FLAG_KEYS}
    return alignment_eligibility(flags, tel.raw)


def build_cohort(lab: pd.DataFrame, pred: dict, pred_notes: dict, clean: bool = True):
    """(cohort table, cleaned predictive laps). One row per lap of the labels table."""
    rows, tels = [], {}
    for r in lab.itertuples():
        key = (r.driver, r.lap_number)
        rec = dict(driver=r.driver, lap_number=r.lap_number, label_available=r.label_available,
                   label_reason=r.label_reason)
        if key not in pred:
            rec.update(pred_eligible=False, pred_reason=pred_notes.get(key, "no telemetry"),
                       removed_samples=np.nan)
        else:
            tel = pred[key]
            ok, reasons = predictive_eligibility(tel)
            removed = 0
            if ok and clean:
                tel, removed = clean_lap(tel)
                if tel is None:
                    ok, reasons = False, ["unusable after cleaning"]
            rec.update(pred_eligible=ok, pred_reason="; ".join(reasons),
                       removed_samples=removed, team=pred[key].meta.get("team"))
            if ok:
                tels[key] = tel
        rec["cohort"] = bool(rec["label_available"] and rec["pred_eligible"])
        rows.append(rec)
    return pd.DataFrame(rows), tels


def calibration_pool(calib: dict, clean: bool = True):
    """{key: cleaned full-anchor LapTelemetry} of laps passing the full M02 eligibility."""
    out = {}
    for key, tel in calib.items():
        ok, _ = calibration_eligibility(tel)
        if not ok:
            continue
        if clean:
            tel, _ = clean_lap(tel)
            if tel is None:
                continue
        out[key] = tel
    return out


SEED_PATH_TOL = 0.01    # seed lap's raw lap path within 1 % of the pool median path length
FOLD_LENGTH_TOL = 0.01  # each fold's reference length within 1 % of the median fold length


class FoldError(RuntimeError):
    """A LOTO fold reference is physically inconsistent with the other folds."""


def _path_length(raw) -> float:
    """Length (m) of a lap's raw position path between its official start and finish (the
    polyline build_session_reference starts from)."""
    m = (raw.pos_t >= raw.anchors.t_start) & (raw.pos_t < raw.anchors.t_end)
    xy = np.column_stack([raw.x[m], raw.y[m]])
    return float(np.sum(np.hypot(*np.diff(xy, axis=0).T))) if len(xy) > 1 else float("nan")


def build_folds(pool: dict, team_of: dict, teams, cfg: MethodEConfig, log=print):
    """LOTO: per team, reference and line stations from the OTHER teams' calibration laps.

    Seed rule (27 Nov 2026, after a verified divergence): build_session_reference starts from
    its first lap, so the first lap in pool order whose raw path length is within
    SEED_PATH_TOL of the median over THAT FOLD's calibration laps (the held-out team never
    enters; Codex R0 review, finding 8) is moved to the front (unchanged when the first lap
    already qualifies). Every fold's reference length must lie within FOLD_LENGTH_TOL of the
    median fold length, otherwise FoldError."""
    lengths = {k: _path_length(tel.raw) for k, tel in pool.items()}
    folds = {}
    for team in sorted(teams):
        t0 = time.time()
        keys = [k for k in pool if team_of[k] != team]
        med = float(np.nanmedian([lengths[k] for k in keys]))
        ok = [k for k in keys if abs(lengths[k] / med - 1.0) <= SEED_PATH_TOL]
        if ok and ok[0] != keys[0]:
            keys.remove(ok[0])
            keys.insert(0, ok[0])
        calib = [pool[k].raw for k in keys]
        folds[team] = build_session_reference(calib, cfg)
        log(f"  fold {team}: {len(calib)} calibration laps, seed {keys[0]}, "
            f"L={folds[team][0].length:.1f} m, S1={folds[team][1].s1:.1f}, "
            f"S2={folds[team][1].s2:.1f} ({time.time()-t0:.0f} s)")
    fl = np.array([f[0].length for f in folds.values()])
    bad = [t for t, f in folds.items() if abs(f[0].length / np.median(fl) - 1.0) > FOLD_LENGTH_TOL]
    if bad:
        raise FoldError(f"fold reference length inconsistent for {bad}: "
                        f"{[round(folds[t][0].length, 1) for t in bad]} vs median "
                        f"{np.median(fl):.1f} m")
    return folds


def _cond(q):
    """Condition number of the (tau, b) design [q_k / mean(q), 1] at the retained anchors
    (columns scaled to remove the m/s unit dependence)."""
    q = np.asarray(q, float)
    if not np.all(np.isfinite(q)):
        return float("nan")             # shift fit failed: no design to condition
    X = np.column_stack([q / np.mean(q), np.ones(len(q))])
    sv = np.linalg.svd(X, compute_uv=False)
    return float(sv[0] / sv[-1]) if sv[-1] > 0 else float("inf")


def _rank(q, tol=1e-3):
    """Numerical rank of the scaled design, absolute singular-value cutoff `tol`."""
    q = np.asarray(q, float)
    if not np.all(np.isfinite(q)):
        return -1                       # shift fit failed
    X = np.column_stack([q / np.mean(q), np.ones(len(q))])
    return int(np.linalg.matrix_rank(X, tol=tol))


def score_lap(tel: LapTelemetry, lab, ref, lines: LineStations, cfg: MethodEConfig, *,
              methods=SF_METHODS, secondary=True, canary=True):
    """Long rows (one per mask x method) and one lap-level estimate record.

    tel: the PREDICTIVE (start/finish only) cleaned lap. lab: label record with t_s1, t_s2.
    Errors in ms: point e = t_hat - t_official; duration e = (t2_hat - t1_hat) - label.
    Every crossing uses R-cross over [sigma_S1 - 50 m, sigma_S2 + 50 m] (heldout.crossings).
    """
    raw = tel.raw
    t_start, t_end = raw.anchors.t_start, raw.anchors.t_end
    t1, t2 = lab.t_s1, lab.t_s2
    rows = []
    est = dict(driver=lab.driver, lap_number=lab.lap_number,
               pad_before_s=float(t_start - min(raw.car_t[0], raw.pos_t[0])),
               pad_after_s=float(max(raw.car_t[-1], raw.pos_t[-1]) - t_end))
    c_err = ""
    try:
        tc, sc = c_trajectory(raw, ref, cfg)
    except Exception as e:  # noqa: BLE001 - every candidate built on C fails with it
        tc = sc = None
        c_err = f"C failed: {type(e).__name__}"
    lab_dur = t2 - t1

    def rec(mask, m, **kw):
        r = dict(driver=lab.driver, lap_number=lab.lap_number, mask=mask, method=m)
        r.update(kw)
        rows.append(r)

    # ---------------- primary mask: start/finish only
    anc = anchor_list(masked_anchors(t_start, t_end, t1, t2, "sf"), lines)
    trajs, notes = {}, {}
    if tc is not None:
        try:
            cand, e, fails = candidates_from_c(tc, sc, anc, cfg, return_failures=True)
        except Exception as ex:  # noqa: BLE001
            cand, e, fails = {}, None, {m: type(ex).__name__
                                        for m in ("K0", "K1a", "K1b", "K1c", "D")}
        trajs.update(cand)
        notes.update(fails)
        if e is not None:
            try:                        # diagnostics only: never fail a candidate
                est.update(tau_sf=e["tau"], b_sf=e["b"], m_start=e["m"][0], m_end=e["m"][-1],
                           q_start=e["q"][0], q_end=e["q"][-1], cond_sf=_cond(e["q"]),
                           rank_sf=_rank(e["q"]))
            except Exception as ex:  # noqa: BLE001
                est["fail_sf_diag"] = type(ex).__name__
    else:
        for m in ("K0", "K1a", "K1b", "K1c", "D"):
            notes[m] = c_err
    for m in methods:
        if m in trajs or m in notes:
            continue
        try:
            trajs[m] = (ab_variant(raw, ref, lines, cfg, m) if m in ("A", "B")
                        else e_variant(raw, ref, lines, cfg, m))
        except Exception as ex:  # noqa: BLE001
            notes[m] = type(ex).__name__
    for m in methods:
        if m in notes:
            rec("sf", m, fail=notes[m])
            continue
        t, s = trajs[m]
        try:
            h1, h2 = crossings(t, s, lines)
        except CrossingError as ex:
            rec("sf", m, fail=f"R-cross: {ex}")
            continue
        q = np.gradient(s, t)            # the method's own station rate (m/s), R-G2 (iv)
        rec("sf", m, e_s1=1e3 * (h1 - t1), e_s2=1e3 * (h2 - t2),
            e_dur=1e3 * ((h2 - h1) - lab_dur), q_s1=float(np.interp(h1, t, q)),
            q_s2=float(np.interp(h2, t, q)), fail="")
        if m == "K0":
            rm = np.asarray(tel.meta.get("removed_car_t", ()), float)
            est.update(v_s1=float(np.interp(h1, t, q)), v_s2=float(np.interp(h2, t, q)),
                       pos_gap_s1=_largest_time_gap(raw.pos_t, h1 - 1.0, h1 + 1.0),
                       pos_gap_s2=_largest_time_gap(raw.pos_t, h2 - 1.0, h2 + 1.0),
                       car_gap_s1=_largest_time_gap(raw.car_t, h1 - 1.0, h1 + 1.0),
                       car_gap_s2=_largest_time_gap(raw.car_t, h2 - 1.0, h2 + 1.0),
                       car_gap_sector=_largest_time_gap(raw.car_t, h1, h2),
                       removed_in_sector=int(np.sum((rm >= h1) & (rm <= h2))))
            if "tau_sf" in est and np.isfinite(est["tau_sf"]):
                # D-res (diagnostic only): D's station correction at the K0 crossings and its
                # time-shift part q * tau_hat; the residual part is the difference
                ta = np.array([a_ for a_, _ in anc])
                mm = np.array([est["m_start"], est["m_end"]])
                corr = np.interp([h1, h2], ta, mm)
                shift = np.interp([h1, h2], t, q) * est["tau_sf"]
                est.update(dcorr_s1=float(corr[0]), dcorr_s2=float(corr[1]),
                           dshift_s1=float(shift[0]), dshift_s2=float(shift[1]))
    # ---------------- secondary: single-line withholding (M02b design) + M3 inputs
    if secondary:
        for mask, idx, t_line in (("s1w", 0, t1), ("s2w", 1, t2)):
            anc3 = anchor_list(masked_anchors(t_start, t_end, t1, t2, mask), lines)
            cand, fails = {}, {}
            if tc is not None:
                try:
                    cand, e3, fails = candidates_from_c(tc, sc, anc3, cfg,
                                                        return_failures=True)
                    tcj = crossings(tc, sc, lines)[idx]
                    qj = float(np.interp(tcj, tc, np.gradient(sc, tc)))
                    iq = float(np.interp(tcj, e3["ta"], e3["q"]))
                    est.update({f"tau_{mask}": e3["tau"], f"b_{mask}": e3["b"],
                                f"iq_qj_{mask}": iq / qj, f"qj_{mask}": qj,
                                f"cond_{mask}": _cond(e3["q"]),
                                f"rank_{mask}": _rank(e3["q"])})
                except Exception as ex:  # noqa: BLE001
                    est[f"fail_{mask}"] = type(ex).__name__
            for m in ("K0", "K1a", "K1b", "K1c", "D"):
                if m not in cand:
                    rec(mask, m, fail=fails.get(m, c_err or "candidate failed"))
                    continue
                try:
                    rec(mask, m, e_line=1e3 * (crossings(*cand[m], lines)[idx] - t_line),
                        fail="")
                except CrossingError as ex:
                    rec(mask, m, fail=f"R-cross: {ex}")
            rraw = with_anchors(raw, masked_anchors(t_start, t_end, t1, t2, mask))
            try:
                tt = e_variant(rraw, ref, lines, cfg, "E-path")
                rec(mask, "E-path", e_line=1e3 * (crossings(*tt, lines)[idx] - t_line),
                    fail="")
            except Exception as ex:  # noqa: BLE001
                rec(mask, "E-path", fail=type(ex).__name__)
    # ---------------- canary: target lines deliberately included (near-hard anchors)
    if canary:
        anc4 = anchor_list(masked_anchors(t_start, t_end, t1, t2, "all"), lines)
        rraw = with_anchors(raw, masked_anchors(t_start, t_end, t1, t2, "all"))
        for m in ("D", "E-path", "E-dist"):
            try:
                if m == "D":
                    if tc is None:
                        raise RuntimeError(c_err)
                    tt = candidates_from_c(tc, sc, anc4, cfg)[0]["D"]
                else:
                    tt = e_variant(rraw, ref, lines, cfg, m)
                h1, h2 = crossings(*tt, lines)
                rec("all", m, e_s1=1e3 * (h1 - t1), e_s2=1e3 * (h2 - t2), fail="")
            except Exception as ex:  # noqa: BLE001
                rec("all", m, fail=type(ex).__name__)
    return rows, est


def frozen_d_config() -> MethodEConfig:
    """Frozen D / E comparators: corners.registration.DEFAULT_CONFIG (lag 0.09 s, lam_c 1e7)."""
    from apex.corners.registration import DEFAULT_CONFIG

    return replace(DEFAULT_CONFIG, compute_cov=False)
