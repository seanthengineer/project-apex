"""Two-driver corner atlas pipeline (no FastF1 imports; see corners.fastf1_adapter).

1. Calibration laps (select_calibration): alignment-eligible laps (apex.alignment.quality,
   no pace filter) from teams OTHER than those being compared, so neither compared lap
   shapes the reference geometry, timing-line stations or corner regions. A pace-filtered
   subset (lap time <= pace_ratio x fastest calibration lap) defines the speed profile.
2. Circuit model (build_circuit): session reference + timing-line stations, markers on
   stations, reference speed profile (method D registration), zones and reference phases.
3. Pair analysis (analyse_pair): register both laps with every method, extract zone
   descriptors per method, compare bracketed events, compute official and model DeltaT.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apex.alignment.method_e import MethodEConfig
from apex.alignment.quality import alignment_eligibility
from apex.alignment.session import build_session_reference
from apex.corners.circuit import CircuitModel, locate_markers, reference_profile
from apex.corners.descriptors import (
    STATION_EVENTS,
    EventThresholds,
    compare_station_event,
    lap_zone_table,
)
from apex.corners.regions import attach_reference_phases, define_zones
from apex.corners.registration import (
    DEFAULT_CONFIG,
    METHODS,
    PRIMARY_METHOD,
    car_stations,
    register,
    register_all,
)
from apex.corners.telemetry import LapTelemetry, sampling_summary, suspect_samples
from apex.corners.timing import (
    SIGMA_EPS_S,
    checkpoint_table,
    delta_curves,
    official_sector_deltas,
    zone_deltas,
)


def eligibility_table(tels: dict) -> pd.DataFrame:
    """Alignment eligibility of every lap (keys (driver, lap_number))."""
    rows = []
    for key, tel in tels.items():
        flags = {k: tel.meta.get(k) for k in ("is_accurate", "deleted", "track_status",
                                                 "pit_in", "pit_out")}
        ok, reasons = alignment_eligibility(flags, tel.raw)
        lt = tel.meta.get("lap_time_ms")
        rows.append(dict(driver=key[0], lap_number=key[1], team=tel.meta.get("team"),
                         lap_time_s=lt / 1000 if lt is not None else np.nan, eligible=ok,
                         reasons="; ".join(reasons)))
    return pd.DataFrame(rows)


def select_calibration(elig: pd.DataFrame, exclude_teams, *, pace_ratio: float = 1.03):
    """(geometry keys, profile keys) of calibration laps, excluding the given teams."""
    c = elig[elig["eligible"] & ~elig["team"].isin(list(exclude_teams))]
    if len(c) < 2:
        raise ValueError("fewer than two calibration laps after exclusions")
    geom = [(r.driver, int(r.lap_number)) for r in c.itertuples()]
    fastest = c["lap_time_s"].min()
    p = c[c["lap_time_s"] <= pace_ratio * fastest]
    prof = [(r.driver, int(r.lap_number)) for r in p.itertuples()]
    return geom, prof


def build_circuit(geom_tels: list, profile_tels: list, markers: dict, *,
                  cfg: MethodEConfig = DEFAULT_CONFIG, grid_step_m: float = 5.0,
                  prominence_kmh: float = 15.0,
                  thr: EventThresholds = EventThresholds(), gaps=None,
                  profile_method: str | None = None, reference_check=None):
    """Return (CircuitModel, zones, calibration events table).

    gaps (opt-in, M07): an apex.corners.gaps.GapPolicy for laps cleaned before registration;
    the reference profile then never interpolates across removed samples and the calibration
    events (reference entry / exit phases) use the gap-aware descriptor rules. None keeps the
    published M04 path.
    profile_method (opt-in): the registration method of the speed-profile laps. None keeps the
    research method, PRIMARY_METHOD; Trackside passes a fallback method for merged telemetry.
    reference_check (opt-in): called with the reference length (m) as soon as the geometry fit
    gives it, before any marker placement or profile registration; it raises to stop the build.
    None keeps the published path."""
    method = profile_method or PRIMARY_METHOD
    ref, lines = build_session_reference([t.raw for t in geom_tels], cfg)
    if reference_check is not None:
        reference_check(ref.length)
    corners = locate_markers(ref, markers["corners"])
    ms = locate_markers(ref, markers["marshal_sectors"])
    grid = np.arange(0.0, ref.length, grid_step_m)
    stations = [car_stations(register(t, ref, lines, method, cfg), t, cfg.lag)
                for t in profile_tels]
    speeds = [np.where(suspect_samples(t), np.nan, t.speed_kmh) for t in profile_tels]
    removed = None
    if gaps is not None:
        from apex.corners.gaps import removed_between
        removed = [removed_between(t) for t in profile_tels]
    prof, n = reference_profile(stations, speeds, grid, removed_list=removed)
    circuit = CircuitModel(
        ref=ref, lines=lines, corners=corners, marshal_sectors=ms, grid=grid,
        profile_kmh=prof, profile_n=n, rotation_deg=float(markers.get("rotation_deg", 0.0)),
        info=dict(n_geometry_laps=len(geom_tels), n_profile_laps=len(profile_tels),
                  marker_source=markers.get("source", ""), registration=method,
                  prominence_kmh=prominence_kmh, grid_step_m=grid_step_m))
    zones = define_zones(grid, prof, ref.length, prominence_kmh=prominence_kmh)
    ev = pd.concat([lap_zone_table(t, s, zones, thr, gaps=gaps)
                    for t, s in zip(profile_tels, stations)], ignore_index=True)
    zones = attach_reference_phases(zones, ev, corners)
    return circuit, zones, ev


@dataclass
class PairAnalysis:
    labels: dict                        # role -> "RUS lap 25"
    tel: dict                           # role -> LapTelemetry
    tracks: dict                        # role -> {method: StationTrack}
    stations: dict                      # role -> {method: car-sample stations}
    descriptors: pd.DataFrame           # role, method, zone descriptors
    event_comparison: pd.DataFrame      # bracketed station events, A vs B
    official: pd.DataFrame              # exact sector deltas (ms)
    checkpoints: pd.DataFrame           # model DeltaT at timing lines vs official
    zone_delta_long: pd.DataFrame
    zone_delta_summary: pd.DataFrame
    sampling: pd.DataFrame
    curves: dict = field(default_factory=dict)  # grid + method -> DeltaT(sigma) (s)


def analyse_pair(tel_a: LapTelemetry, tel_b: LapTelemetry, circuit: CircuitModel, zones, *,
                 methods=METHODS, cfg: MethodEConfig = DEFAULT_CONFIG,
                 thr: EventThresholds = EventThresholds(), sigma_eps_s: float = SIGMA_EPS_S,
                 curve_step_m: float = 5.0, gaps=None, partial: bool = False,
                 registered_tracks: dict | None = None) -> PairAnalysis:
    """gaps: optional apex.corners.gaps.GapPolicy for the M05 gap-aware descriptors (M07 uses
    it with laps cleaned before registration); None keeps the published M04 path.
    partial (opt-in, M07): model times are NaN where a registration does not cover the
    station (apex.corners.timing.time_at) instead of raising; False keeps M04.
    registered_tracks may supply tracks already registered to this exact reference."""
    tel = {"A": tel_a, "B": tel_b}
    tracks = registered_tracks
    if tracks is None:
        tracks = {r: register_all(t, circuit.ref, circuit.lines, methods, cfg)
                  for r, t in tel.items()}
    stations = {r: {m: car_stations(tr, tel[r], cfg.lag) for m, tr in tracks[r].items()}
                for r in tel}
    desc = []
    for r in tel:
        for m in methods:
            d = lap_zone_table(tel[r], stations[r][m], zones, thr, gaps=gaps)
            d.insert(0, "method", m)
            d.insert(0, "role", r)
            desc.append(d)
    desc = pd.concat(desc, ignore_index=True)
    comp = pd.concat([compare_station_event(desc[desc.role == "A"], desc[desc.role == "B"], e)
                      for e in STATION_EVENTS], ignore_index=True)
    official = official_sector_deltas(tel_a.meta, tel_b.meta)
    checks = checkpoint_table(tracks["A"], tracks["B"], circuit.lines, official, partial)
    zl, zs = zone_deltas(tracks["A"], tracks["B"], zones, primary=PRIMARY_METHOD,
                         sigma_eps_s=sigma_eps_s, partial=partial)
    grid = np.arange(0.0, circuit.length, curve_step_m)
    curves = {"grid": grid, **delta_curves(tracks["A"], tracks["B"], grid, partial)}
    samp = pd.DataFrame([dict(role=r, lap=tel[r].label, **sampling_summary(tel[r]))
                         for r in tel])
    return PairAnalysis(labels={r: tel[r].label for r in tel}, tel=tel, tracks=tracks,
                        stations=stations, descriptors=desc, event_comparison=comp,
                        official=official, checkpoints=checks, zone_delta_long=zl,
                        zone_delta_summary=zs, sampling=samp, curves=curves)


def consistency_report(pa: PairAnalysis, zones, length: float, *,
                       primary: str = PRIMARY_METHOD, tol_ms: float = 1.0) -> pd.DataFrame:
    """Internal-consistency checks that every figure and table relies on."""
    rows = []

    def add(name, ok, detail=""):
        rows.append(dict(check=name, passed=bool(ok), detail=str(detail)))

    o = pa.official.set_index("segment")
    add("official sectors sum to the official lap difference",
        o.loc[["S1", "S2", "S3"], "delta_ms"].sum() == o.loc["lap", "delta_ms"]
        if "lap" in o.index else False, o["delta_ms"].to_dict())
    starts = [z.start_m for z in zones]
    ends = [z.end_m for z in zones]
    add("zones partition [0, L]", starts[0] == 0.0 and abs(ends[-1] - length) < 1e-9
        and all(abs(e - s) < 1e-9 for e, s in zip(ends[:-1], starts[1:])),
        f"{len(zones)} zones")
    fin = pa.checkpoints[pa.checkpoints.checkpoint == "finish"].set_index("method")
    for m, g in pa.zone_delta_long.groupby("method"):
        add(f"zone deltas sum to the lap model delta ({m})",
            abs(g.delta_ms.sum() - fin.loc[m, "model_delta_ms"]) < 1e-6,
            f"{g.delta_ms.sum():.3f} vs {fin.loc[m, 'model_delta_ms']:.3f} ms")
    p = pa.checkpoints[pa.checkpoints.method == primary]
    add(f"{primary} reproduces official S1/S2/finish gaps within {tol_ms} ms",
        bool((p.error_ms.abs() < tol_ms).all()), p.set_index("checkpoint").error_ms.round(3)
        .to_dict())
    d = pa.descriptors[pa.descriptors.method == primary]
    add("every zone has descriptors for both laps",
        all(len(d[d.role == r]) == len(zones) for r in ("A", "B"))
        and bool((d.status == "ok").all()), d.status.value_counts().to_dict())
    for r, tr in pa.tracks.items():
        add(f"{primary} registration monotone ({pa.labels[r]})", tr[primary].monotone)
    return pd.DataFrame(rows)
