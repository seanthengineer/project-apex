"""Timing-label provenance: counterfactual TimingData streams and absorption statistics (M08 R0).

M06 R0 question: can information in the official sector labels reach a "held-out" prediction
through FastF1's derived lap boundaries? FastF1 (_api._laps_data_driver, 3.9.2) sets each lap
end to the EARLIEST of
    c3 = S3 message receipt time
    c2 = S2 receipt time + S3T
    c1 = S1 receipt time + S2T + S3T
(and the lap-count message), then chains ends through LapTime in both directions, and
recomputes S1ST/S2ST as previous end + S1T (+ S2T) when that is earlier than the receipt
time. A provider error in the SECTOR VALUES therefore moves c1 (through S2T) and the sync
corrections, while the label (S2ST - S1ST, required to equal S2T within 1 ms) moves with it.

Counterfactual streams (raw TimingData [(timestamp, content), ...]; input never modified):

  consistent  label error: S1T - e, S2T + e for one lap, receipt times FIXED (the pathway the
              M06 R0 review said LC could not see). LapTime and the sector sum are unchanged.
  s2only      inconsistent label error: S2T + e only (the sector sum and LapTime disagree).
  physical    corrected LC: the S1 line crossing moved x later (S1T + x, S2T - x, S1 message
              x later), with an independent x per lap (no common shift that could cancel).
  identity    e = 0 for every lap through the same rewriting (machinery negative control).

Each S1 value message of a driver is paired with that driver's next S2 value message; the
pair is the unit that receives one error. `pair_laps` then attaches each pair to a FastF1 lap
by driver, the exact S1T and S2T values and the receipt time inside the lap window, so every
lap carries the error that was actually applied to it (M06 R0 review: LC paired by a
per-driver flag).
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

MODES = ("identity", "consistent", "s2only", "physical")
ERRORS_MS = (-150, -50, -20, 20, 50, 150)


def clock_s(ts: str) -> float:
    h, m, s = ts.split(":")
    return 3600 * int(h) + 60 * int(m) + float(s)


def clock_str(x: float) -> str:
    x = round(x, 3)
    return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}"


def value_s(v: str) -> float:
    if ":" in v:
        m, s = v.split(":")
        return 60 * int(m) + float(s)
    return float(v)


def value_str(x: float, like: str) -> str:
    x = round(x, 3)
    return f"{int(x // 60)}:{x % 60:06.3f}" if ":" in like else f"{x:.3f}"


def _sector_value(d, k):
    sec = d.get("Sectors") if isinstance(d, dict) else None
    if isinstance(sec, dict):
        v = sec.get(k)
        if isinstance(v, dict) and v.get("Value"):
            return v["Value"]
    return None


@dataclass(frozen=True)
class SectorPair:
    driver: str          # racing number as in the stream
    s1_ts: str           # S1 message receipt timestamp
    s1_value: str
    s2_ts: str | None    # S2 message receipt timestamp (None: no S2 before the next S1)
    s2_value: str | None


def sector_pairs(response: list) -> list[SectorPair]:
    """Every S1 value message with the same driver's next S2 value message, in stream order."""
    open_: dict[str, list] = {}
    pairs: list[SectorPair] = []
    for entry in response:
        if len(entry) < 2 or not isinstance(entry[1], dict) or "Lines" not in entry[1]:
            continue
        for drv, d in entry[1]["Lines"].items():
            v0, v1 = _sector_value(d, "0"), _sector_value(d, "1")
            if v0 is not None:
                if drv in open_:            # an S1 without a following S2: incomplete pair
                    ts0, val0 = open_.pop(drv)
                    pairs.append(SectorPair(drv, ts0, val0, None, None))
                open_[drv] = [entry[0], v0]
            if v1 is not None and drv in open_:
                s1_ts, s1v = open_.pop(drv)
                pairs.append(SectorPair(drv, s1_ts, s1v, entry[0], v1))
    pairs += [SectorPair(d, ts, v, None, None) for d, (ts, v) in open_.items()]
    return pairs


def draw_errors(pairs: list[SectorPair], seed: int, values_ms=ERRORS_MS) -> dict:
    """{(driver, s1_ts): error in seconds}, i.i.d. uniform over values_ms (deterministic)."""
    rng = np.random.default_rng(seed)
    e = rng.choice(np.asarray(values_ms, float), size=len(pairs)) / 1000.0
    return {(p.driver, p.s1_ts): float(x) for p, x in zip(pairs, e)}


def counterfactual_stream(response: list, mode: str, errors: dict) -> list:
    """The raw stream with every complete pair rewritten according to `mode` and its error
    (seconds; key (driver, s1_ts)). Incomplete pairs (no S2) are left unchanged."""
    if mode not in MODES:
        raise ValueError(f"unknown mode {mode!r}")
    pairs = {(p.driver, p.s1_ts): p for p in sector_pairs(response) if p.s2_ts is not None}
    s2_of = {(p.driver, p.s2_ts): k for k, p in pairs.items()}
    out, moved = [], []
    for entry in response:
        if len(entry) < 2 or not isinstance(entry[1], dict) or "Lines" not in entry[1]:
            out.append(entry)
            continue
        content = dict(entry[1])
        lines = {}
        for drv, d in content["Lines"].items():
            sec = d.get("Sectors") if isinstance(d, dict) else None
            if not isinstance(sec, dict):
                lines[drv] = d
                continue
            d, sec = dict(d), dict(sec)
            k1 = (drv, entry[0])
            if k1 in pairs and _sector_value(d, "0") is not None:
                e = 0.0 if mode == "identity" else errors[k1]
                s0 = dict(sec["0"])
                if mode == "consistent":
                    s0["Value"] = value_str(value_s(s0["Value"]) - e, s0["Value"])
                elif mode == "physical":
                    s0["Value"] = value_str(value_s(s0["Value"]) + e, s0["Value"])
                else:   # s2only / identity: value rewritten through the same formatter
                    s0["Value"] = value_str(value_s(s0["Value"]), s0["Value"])
                if mode == "physical":       # the S1 message arrives e later
                    moved.append([clock_str(clock_s(entry[0]) + e),
                                  {"Lines": {drv: {"Sectors": {"0": s0}}}}])
                    del sec["0"]
                else:
                    sec["0"] = s0
            k2 = s2_of.get((drv, entry[0]))
            if k2 is not None and _sector_value(d, "1") is not None:
                e = 0.0 if mode == "identity" else errors[k2]
                s1 = dict(sec["1"])
                delta = {"consistent": e, "s2only": e, "physical": -e, "identity": 0.0}[mode]
                s1["Value"] = value_str(value_s(s1["Value"]) + delta, s1["Value"])
                sec["1"] = s1
            d["Sectors"] = sec
            lines[drv] = d
        content["Lines"] = lines
        out.append([entry[0], content])
    if not moved:
        return out
    allv = out + moved
    order = sorted(range(len(allv)), key=lambda i: (clock_s(allv[i][0]), i))
    return [allv[i] for i in order]


def pair_laps(pairs: list[SectorPair], laps: pd.DataFrame, errors: dict) -> pd.DataFrame:
    """Attach each complete pair to the FastF1 lap it belongs to.

    laps: FastF1 laps of the STANDARD parse with DriverNumber, Driver, LapNumber, Sector1Time,
    Sector2Time, LapStartTime, Time (timedeltas). A pair matches the lap of the same car whose
    S1T and S2T equal the pair's values to the millisecond and whose window [LapStartTime - 5 s,
    Time + 5 s] contains the S1 receipt time (FastF1 credits values up to 5 s late to the
    previous lap). Returns one row per lap: driver, lap_number, e_s, pair status."""
    def ms(x):
        return np.round(x.dt.total_seconds().to_numpy() * 1000)

    L = pd.DataFrame(dict(num=laps["DriverNumber"].astype(str).to_numpy(),
                          driver=laps["Driver"].astype(str).to_numpy(),
                          lap_number=laps["LapNumber"].astype(int).to_numpy(),
                          s1=ms(laps["Sector1Time"]), s2=ms(laps["Sector2Time"]),
                          lo=laps["LapStartTime"].dt.total_seconds().to_numpy(),
                          hi=laps["Time"].dt.total_seconds().to_numpy()))
    rows, used = [], set()
    for p in pairs:
        if p.s2_ts is None:
            continue
        t = clock_s(p.s1_ts)
        c = L[(L.num == p.driver) & (L.s1 == round(value_s(p.s1_value) * 1000))
              & (L.s2 == round(value_s(p.s2_value) * 1000))]
        lo = c.lo.fillna(c.hi - 200.0)      # a first lap has no start: bound by its end
        c = c[(lo - 5.0 <= t) & (t <= c.hi + 5.0)]
        status = "paired" if len(c) == 1 else "ambiguous" if len(c) > 1 else "unmatched"
        if status == "paired":
            key = (c.driver.iloc[0], int(c.lap_number.iloc[0]))
            if key in used:
                status = "duplicate"
            else:
                used.add(key)
                rows.append(dict(driver=key[0], lap_number=key[1], car=p.driver,
                                 s1_ts=p.s1_ts, e_s=errors[(p.driver, p.s1_ts)],
                                 pair_status=status))
                continue
        rows.append(dict(driver=None, lap_number=None, car=p.driver, s1_ts=p.s1_ts,
                         e_s=errors[(p.driver, p.s1_ts)], pair_status=status))
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ predictions
def predict_crossings(raw, ref, lines, cfg, *, all_anchors=None) -> dict:
    """{method: (t_S1_hat, t_S2_hat) or failure string} on one fold reference, using the M06
    held-out definitions unchanged (apex.validation.heldout): K0 and D from the lap's own
    start/finish anchors only; 'D-all' (positive control, only when all_anchors=(t_s1, t_s2)
    is given) additionally uses the official S1/S2 times as anchors, so it must absorb a
    label error completely."""
    from apex.validation.heldout import (
        CrossingError,
        anchor_list,
        c_trajectory,
        candidates_from_c,
        crossings,
        masked_anchors,
    )

    a = raw.anchors
    out = {}
    try:
        tc, sc = c_trajectory(raw, ref, cfg)
    except Exception as ex:  # noqa: BLE001 - every C-based method fails with it
        return {m: f"C failed: {type(ex).__name__}" for m in ("K0", "D", "D-all")}
    sets = [("sf", None)]
    if all_anchors is not None:
        sets.append(("all", all_anchors))
    for mask, extra in sets:
        t1, t2 = extra if extra is not None else (np.nan, np.nan)
        anc = anchor_list(masked_anchors(a.t_start, a.t_end, t1, t2, mask), lines)
        try:
            cand, _, fails = candidates_from_c(tc, sc, anc, cfg, return_failures=True)
        except Exception as ex:  # noqa: BLE001
            cand, fails = {}, {"K0": type(ex).__name__, "D": type(ex).__name__}
        names = {"K0": "K0", "D": "D"} if mask == "sf" else {"D": "D-all"}
        for src, dst in names.items():
            if src in fails or src not in cand:
                out[dst] = fails.get(src, "candidate failed")
                continue
            try:
                out[dst] = crossings(*cand[src], lines)
            except CrossingError as ex:
                out[dst] = f"R-cross: {ex}"
    return out


# ------------------------------------------------------------------ absorption statistics
def absorption(delta_pred_ms, e_ms, groups, *, n_boot: int = 2000, seed: int = 0) -> dict:
    """Slope beta of the prediction change on the applied label error (OLS with intercept;
    beta = 0: the prediction ignores the label error; beta = 1: it absorbs it entirely), with
    a percentile bootstrap CI resampling whole groups (folds / circuits), never laps."""
    d = np.asarray(delta_pred_ms, float)
    e = np.asarray(e_ms, float)
    g = np.asarray(groups)
    ok = np.isfinite(d) & np.isfinite(e)
    d, e, g = d[ok], e[ok], g[ok]
    if len(d) < 3 or np.var(e) == 0:
        return dict(n=int(len(d)), beta=np.nan, lo=np.nan, hi=np.nan, max_abs_delta_ms=np.nan)

    def slope(dd, ee):
        ee0 = ee - ee.mean()
        return float(np.sum(ee0 * (dd - dd.mean())) / np.sum(ee0 ** 2))

    b = slope(d, e)
    ug = np.unique(g)
    rng = np.random.default_rng(seed)
    bs = []
    idx = {u: np.flatnonzero(g == u) for u in ug}
    for _ in range(n_boot):
        pick = np.concatenate([idx[u] for u in rng.choice(ug, len(ug), replace=True)])
        if np.var(e[pick]) > 0:
            bs.append(slope(d[pick], e[pick]))
    lo, hi = (np.quantile(bs, [0.025, 0.975]) if bs else (np.nan, np.nan))
    return dict(n=int(len(d)), groups=int(len(ug)), beta=b, lo=float(lo), hi=float(hi),
                max_abs_delta_ms=float(np.max(np.abs(d))),
                rms_delta_ms=float(np.sqrt(np.mean(d ** 2))))
