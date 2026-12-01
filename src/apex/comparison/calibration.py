"""Calibration laps, circuit reference and the indicative timing-error scale per session.

Calibration (M04 rule, apex.corners.atlas.select_calibration): alignment-eligible laps from
teams OTHER than the two compared teams, so neither compared lap shapes the reference
geometry, the timing-line stations or the corner zones. Laps at most 3 % slower than the
fastest calibration lap define the reference speed profile.

Seed rule (M06, 27 Nov 2026, after a verified divergence at Albert Park): the reference fit
starts from its first lap, so the first lap whose raw path length is within 1 % of the median
over the calibration laps is moved to the front (no change when the first lap qualifies).

Reference sanity check (M07): the reference length must lie within REF_LENGTH_TOL of the
median raw path length of the geometry laps. A divergent fit (M06 saw 35.9 km for a 5.2 km
lap) is rejected, never analysed.

Indicative timing error sigma_eps (M04 rule, M04 Baku check reduced to the primary method):
leave-one-team-out, each eligible lap is registered with S1 (then S2) withheld and the
predicted crossing time is compared with the official one; sigma_eps = SD of these errors.
It describes error AT timing lines only, not between them, and inherits M06's unresolved R0
question on provider timing labels. It is a development indicator, not a validated error.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from apex.alignment.session import build_session_reference
from apex.alignment.types import RawLap
from apex.comparison.laps import LapStore
from apex.corners.atlas import build_circuit, select_calibration
from apex.corners.registration import DEFAULT_CONFIG, PRIMARY_METHOD, register
from apex.corners.telemetry import LapTelemetry
from apex.validation.harness import SEED_PATH_TOL, _path_length

MIN_CALIBRATION_TEAMS = 3       # below this: rejected
PREFERRED_GEOMETRY_LAPS = 20    # below this (or PREFERRED_TEAMS): limited
PREFERRED_TEAMS = 5
REF_LENGTH_TOL = 0.02
M04_BAKU_SIGMA_EPS_S = 0.05688286971497657   # M04 published value (provenance.json)


class CalibrationError(ValueError):
    """Too few independent calibration laps or teams."""


class ReferenceDivergenceError(ValueError):
    """The fitted circuit reference is physically inconsistent with the calibration laps."""


def seed_first(keys: list, store: LapStore) -> tuple[list, dict]:
    """Apply the M06 seed rule to an ordered list of geometry keys."""
    lengths = {k: _path_length(store.laps[k].raw) for k in keys}
    med = float(np.nanmedian(list(lengths.values())))
    ok = [k for k in keys if abs(lengths[k] / med - 1.0) <= SEED_PATH_TOL]
    out = list(keys)
    moved = bool(ok) and ok[0] != keys[0]
    if moved:
        out.remove(ok[0])
        out.insert(0, ok[0])
    return out, dict(median_path_m=med, seed=out[0], seed_moved=moved,
                     seed_candidates=len(ok))


def calibration_for(store: LapStore, exclude_teams) -> dict:
    """Geometry and profile keys for one battle, with counts. Raises CalibrationError."""
    elig = store.eligibility
    try:
        geom, prof = select_calibration(elig, exclude_teams)
    except ValueError as e:
        raise CalibrationError(str(e)) from None
    teams = sorted({store.team_of(k) for k in geom})
    if len(teams) < MIN_CALIBRATION_TEAMS:
        raise CalibrationError(f"calibration laps come from {len(teams)} team(s) "
                               f"({', '.join(teams)}); at least {MIN_CALIBRATION_TEAMS} needed")
    seed = {}
    if not store.legacy:
        geom, seed = seed_first(geom, store)
    return dict(geometry=geom, profile=prof, teams=teams,
                drivers=sorted({k[0] for k in geom}), excluded_teams=sorted(exclude_teams),
                n_geometry=len(geom), n_profile=len(prof), **seed)


def screen_calibration(store: LapStore, calib: dict, screen: str = "combined") -> dict:
    """M08 opt-in position-integrity screen of a battle's calibration set
    (apex.integrity.position.apply_screen; default off in the M07 backend).

    Flagged geometry laps are removed from both the geometry and the profile sets; the M06
    seed rule is re-applied to what remains; the record lists every excluded lap and why.
    Raises CalibrationError when fewer than two laps or MIN_CALIBRATION_TEAMS teams remain."""
    from apex.integrity.position import apply_screen

    geom = list(calib["geometry"])
    _, kept, res = apply_screen([store.laps[k].raw for k in geom], screen)
    keep = [geom[i] for i in kept]
    excluded = []
    for i, k in enumerate(geom):
        if i in kept:
            continue
        r = res[i] if res is not None else None
        why = ([w for w, f in (("anchor", r.flagged_anchor), ("kinematic", r.flagged_kinematic),
                                ("consensus", r.flagged_consensus)) if f] if r else [])
        excluded.append(dict(driver=k[0], lap_number=k[1], team=store.team_of(k), reasons=why,
                             anchor_dev_m=None if r is None else round(r.anchor_dev_m, 1),
                             max_drift_m=None if r is None else round(r.max_drift_m, 1)))
    teams = sorted({store.team_of(k) for k in keep})
    if len(keep) < 2 or len(teams) < MIN_CALIBRATION_TEAMS:
        raise CalibrationError(f"after the position-integrity screen {len(keep)} calibration "
                               f"laps from {len(teams)} team(s) remain")
    out = dict(calib)
    seed = {}
    if not store.legacy:
        keep, seed = seed_first(keep, store)
    gone = {(e["driver"], e["lap_number"]) for e in excluded}
    out.update(geometry=keep, profile=[k for k in calib["profile"] if k not in gone],
               teams=teams, drivers=sorted({k[0] for k in keep}), n_geometry=len(keep),
               n_profile=len([k for k in calib["profile"] if k not in gone]),
               position_screen=dict(screen=screen, excluded=excluded,
                                    screened=len(geom)), **seed)
    return out


def build_battle_circuit(store: LapStore, calib: dict, markers: dict, *, gaps=None):
    """(CircuitModel, zones, calibration events, check record). Raises
    ReferenceDivergenceError when the reference length is inconsistent. gaps: the M05 gap
    policy (default mode), so the reference profile and reference phases never bridge removed
    samples; None reproduces M04."""
    circuit, zones, ev = build_circuit([store.laps[k] for k in calib["geometry"]],
                                       [store.laps[k] for k in calib["profile"]], markers,
                                       gaps=gaps)
    med = float(np.nanmedian([_path_length(store.laps[k].raw) for k in calib["geometry"]]))
    ratio = circuit.length / med
    n = np.asarray(circuit.profile_n)
    filled = circuit.grid[n < 3]
    filled_zones = sorted({z.zone_id for z in zones for x in filled
                           if z.start_m <= x <= z.end_m})
    support = {}
    for z in zones:
        e = ev[ev.zone_id == z.zone_id]
        support[z.zone_id] = dict(laps=int(len(e)),
                                  entry_laps=int(e["decel_onset_m"].notna().sum()),
                                  exit_laps=int(e["full_throttle_m"].notna().sum()))
    check = dict(reference_length_m=circuit.length, median_path_length_m=med,
                 length_ratio=ratio, tolerance=REF_LENGTH_TOL,
                 passed=bool(abs(ratio - 1.0) <= REF_LENGTH_TOL),
                 profile_laps_min=int(n.min()), profile_laps_median=float(np.median(n)),
                 profile_points_filled=int((n < 3).sum()), profile_points=int(n.size),
                 profile_filled_zones=filled_zones, phase_support=support)
    if not check["passed"]:
        raise ReferenceDivergenceError(
            f"reference length {circuit.length:.1f} m vs median calibration path {med:.1f} m "
            f"(ratio {ratio:.3f}, tolerance {REF_LENGTH_TOL:.0%})")
    return circuit, zones, ev, check


def _withheld(tel: LapTelemetry, which: str) -> LapTelemetry:
    raw = RawLap(**{**tel.raw.__dict__, "anchors": tel.raw.anchors.withhold(which)})
    return LapTelemetry(raw=raw, throttle_pct=tel.throttle_pct, brake=tel.brake,
                        gear=tel.gear, rpm=tel.rpm, meta=tel.meta)


def heldout_timing_errors(store: LapStore, method: str = PRIMARY_METHOD) -> pd.DataFrame:
    """Leave-one-team-out errors (ms) at withheld S1 and S2 lines, for one method (the M04
    Baku procedure, scripts/m04_baku_timing_check.py, on the laps of this store)."""
    el = store.eligibility[store.eligibility.eligible]
    keys = [(r.driver, int(r.lap_number)) for r in el.itertuples()]
    team = {k: store.team_of(k) for k in keys}
    rows = []
    for t in sorted(set(team.values())):
        calib = [k for k in keys if team[k] != t]
        if len(calib) < 2:
            continue
        if not store.legacy:
            calib, _ = seed_first(calib, store)
        ref, lines = build_session_reference([store.laps[k].raw for k in calib], DEFAULT_CONFIG)
        for k in (k for k in keys if team[k] == t):
            tel = store.laps[k]
            for w, s_line, t_line in (("s1", lines.s1, tel.raw.anchors.t_s1),
                                      ("s2", lines.s2, tel.raw.anchors.t_s2)):
                try:
                    tr = register(_withheld(tel, w), ref, lines, method)
                    err, note = 1e3 * (tr.time_at(np.array([s_line]))[0] - t_line), ""
                except Exception as e:  # noqa: BLE001 - recorded per lap, never fatal
                    err, note = np.nan, type(e).__name__
                rows.append(dict(driver=k[0], lap_number=k[1], team=t, line=w, method=method,
                                 err_ms=err, note=note))
    return pd.DataFrame(rows, columns=["driver", "lap_number", "team", "line", "method",
                                       "err_ms", "note"])


def timing_diagnostic(errors: pd.DataFrame | None, *, min_events: int = 20) -> dict:
    """Summary of the session's held-out timing-line errors: a DEVELOPMENT DIAGNOSTIC only.

    After the M07 plan review (Codex cycle 1, finding 8) this is never used to promote a
    modelled corner time: the check withholds one timing line at a time on green, eligible
    laps, so it neither transports to corner boundaries nor establishes the error covariance
    the M04 4-sigma rule assumes, and M06 R0 is unresolved. No value is carried over from
    another session."""
    if errors is None or not len(errors):
        return dict(source="not run", n_events=0, description="no session timing check run")
    e = errors["err_ms"].dropna()
    out = dict(source="session", n_events=int(len(e)),
               failures=int(errors["err_ms"].isna().sum()),
               teams=int(errors["team"].nunique()), laps=int(errors[["driver", "lap_number"]]
                                                             .drop_duplicates().shape[0]))
    if len(e) < min_events:
        out["description"] = f"only {len(e)} held-out events; too few to summarise"
        return out
    sd = float(np.std(e, ddof=1))
    out.update(sd_ms=sd, mean_ms=float(e.mean()),
               s1_mean_ms=float(errors.loc[errors.line == "s1", "err_ms"].mean()),
               s2_mean_ms=float(errors.loc[errors.line == "s2", "err_ms"].mean()),
               p90_abs_ms=float(e.abs().quantile(0.9)), max_abs_ms=float(e.abs().max()),
               description=(f"leave-one-team-out held-out timing-line error of method "
                            f"{PRIMARY_METHOD}: SD {sd:.1f} ms, mean {e.mean():+.1f} ms over "
                            f"{len(e)} withheld S1/S2 events (development diagnostic at "
                            "timing lines only; not a corner-time error)"))
    return out
