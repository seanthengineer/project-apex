"""M04 Two-Driver Corner Atlas: analysis run for one M03 battle (default: pole, A).

Development case: 2026 Azerbaijan GP qualifying (Baku), FastF1 car + position telemetry.
Lap identities come from M03's tracked results (docs/research/m03/results/selected_laps.csv);
each lap's FastF1 LapTime must equal the M03 official time to the millisecond.

Run from the repository root:
    python scripts/m04_corner_atlas.py                # battle A (RUS vs LEC, Q3)
    python scripts/m04_corner_atlas.py --battle C     # any other M03 battle id suffix
Outputs: outputs/generated/m04/<battle>/ (git-ignored scratch). Figures and the reviewed
summary tables are produced and published by scripts/m04_figures.py.
"""

from __future__ import annotations

import argparse
import json
import logging
import pickle
import time
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from apex.corners import fastf1_adapter as fa
from apex.corners.atlas import (
    analyse_pair,
    build_circuit,
    eligibility_table,
    select_calibration,
)
from apex.corners.circuit import marshal_sector_spans
from apex.corners.descriptors import EventThresholds, lap_zone_table
from apex.corners.flags import exposure_table, sector_flag_intervals
from apex.corners.regions import define_zones, zones_frame
from apex.corners.registration import DEFAULT_CONFIG, METHODS, PRIMARY_METHOD
from apex.corners.telemetry import sampling_summary
from apex.corners.timing import SIGMA_EPS_S, largest_window_change

ROOT = Path(__file__).resolve().parents[1]
M03 = ROOT / "docs" / "research" / "m03" / "results"
CACHE = ROOT / "data" / "cache"
YEAR, EVENT, SESSION = 2026, "Azerbaijan Grand Prix", "Q"
logging.getLogger("fastf1").setLevel(logging.ERROR)

def m03_battle(suffix: str) -> pd.DataFrame:
    sel = pd.read_csv(M03 / "selected_laps.csv", dtype={"driver_number": str})
    rows = sel[sel["battle_id"].str.endswith(f":{suffix}")]
    if set(rows["role"]) != {"A", "B"} or len(rows) != 2:
        raise LookupError(f"M03 battle {suffix!r} not found with roles A and B")
    return rows.set_index("role")


def threshold_sensitivity(pa, zones) -> pd.DataFrame:
    rows = []
    base = EventThresholds()
    for label, thr in (("baseline (98 %, 20 %)", base),
                       ("full throttle 95 %", replace(base, full_throttle_pct=95.0)),
                       ("full throttle 99.5 %", replace(base, full_throttle_pct=99.5)),
                       ("pickup 10 %", replace(base, pickup_pct=10.0)),
                       ("pickup 40 %", replace(base, pickup_pct=40.0)),
                       ("sustain 1.0 s", replace(base, sustain_s=1.0))):
        for r in ("A", "B"):
            d = lap_zone_table(pa.tel[r], pa.stations[r][PRIMARY_METHOD], zones, thr)
            for _, z in d.iterrows():
                rows.append(dict(variant=label, role=r, zone_id=z.zone_id,
                                 decel_onset_m=z.get("decel_onset_m"),
                                 pickup_m=z.get("pickup_m"),
                                 full_throttle_m=z.get("full_throttle_m")))
    df = pd.DataFrame(rows)
    b = df[df.variant.str.startswith("baseline")].set_index(["role", "zone_id"])
    out = []
    for v, g in df.groupby("variant", sort=False):
        g = g.set_index(["role", "zone_id"])
        rec = {"variant": v}
        for c in ("decel_onset_m", "pickup_m", "full_throttle_m"):
            d = (g[c] - b[c]).abs()
            rec[f"{c}_median_shift"] = float(d.median()) if d.notna().any() else np.nan
            rec[f"{c}_max_shift"] = float(d.max()) if d.notna().any() else np.nan
            rec[f"{c}_n_changed"] = int((d > 0.5).sum())
        out.append(rec)
    return pd.DataFrame(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--battle", default="A")
    ap.add_argument("--online", action="store_true", help="allow FastF1 downloads")
    args = ap.parse_args()
    t0 = time.time()
    out = ROOT / "outputs" / "generated" / "m04" / args.battle
    out.mkdir(parents=True, exist_ok=True)

    bat = m03_battle(args.battle)
    session = fa.load_session(YEAR, EVENT, SESSION, cache_dir=CACHE, offline=not args.online)
    laps, rows = {}, []
    for role in ("A", "B"):
        r = bat.loc[role]
        lap = fa.find_lap(session, r.driver, int(r.provider_lap_number),
                          expected_lap_ms=int(r.official_ms))
        laps[role] = fa.lap_telemetry_from_fastf1(lap)
        meta = laps[role].meta
        rows.append(dict(role=role, battle_id=r.battle_id, driver=r.driver, team=r.team,
                         segment=r.segment, provider_lap_number=int(r.provider_lap_number),
                         official_ms=int(r.official_ms), fastf1_lap_ms=meta["lap_time_ms"],
                         sector1_ms=meta["sector1_ms"], sector2_ms=meta["sector2_ms"],
                         sector3_ms=meta["sector3_ms"], compound=meta["compound"],
                         tyre_life_laps=meta["tyre_life"], track_status=meta["track_status"],
                         is_accurate=meta["is_accurate"],
                         **{f"official_{k}": v for k, v in meta["speed_trap_kmh"].items()},
                         lap_start_s=laps[role].raw.anchors.t_start,
                         lap_end_s=laps[role].raw.anchors.t_end))
    selected = pd.DataFrame(rows)
    selected.to_csv(out / "selected_laps.csv", index=False)
    print(selected[["role", "driver", "provider_lap_number", "official_ms",
                    "fastf1_lap_ms"]].to_string(index=False), flush=True)

    # ---- calibration laps (other teams only) and circuit model
    _, tels = fa.all_lap_telemetry(session)
    elig = eligibility_table(tels)
    exclude = sorted(set(selected["team"]))
    geom_keys, prof_keys = select_calibration(elig, exclude)
    elig["geometry_calibration"] = [(d, n) in set(geom_keys) for d, n in
                                    zip(elig.driver, elig.lap_number)]
    elig["profile_calibration"] = [(d, n) in set(prof_keys) for d, n in
                                   zip(elig.driver, elig.lap_number)]
    elig.to_csv(out / "calibration_laps.csv", index=False)

    # session-wide prevalence of stale repeated car samples (inside timed laps)
    sus = pd.DataFrame([dict(driver=k[0], lap_number=k[1],
                             suspect=sampling_summary(t)["suspect_repeated_samples"],
                             eligible=bool(e))
                        for (k, t), e in zip(tels.items(), elig.eligible)])
    dq = pd.DataFrame([dict(
        laps_with_telemetry=len(sus), laps_with_suspect_samples=int((sus.suspect > 0).sum()),
        suspect_samples_total=int(sus.suspect.sum()),
        eligible_laps_with_suspect_samples=int(((sus.suspect > 0) & sus.eligible).sum()),
        compared_laps=" ".join(f"{r.driver}{r.provider_lap_number}:"
                               f"{sampling_summary(laps[r.role])['suspect_repeated_samples']}"
                               for r in selected.itertuples()))])
    dq.to_csv(out / "data_quality_summary.csv", index=False)
    print("data quality:", dq.to_dict("records")[0], flush=True)
    markers = fa.circuit_markers(session)
    circuit, zones, calib_ev = build_circuit([tels[k] for k in geom_keys],
                                             [tels[k] for k in prof_keys], markers)
    calib_ev.to_csv(out / "calibration_events.csv", index=False)
    Z = zones_frame(zones)
    Z.to_csv(out / "zones.csv", index=False)
    # published table: derived stations only (provider marker X/Y are not redistributed)
    circuit.corners[["label", "number", "letter", "station_m", "offset_m"]].to_csv(
        out / "corner_markers.csv", index=False)
    circuit.marshal_sectors.to_csv(out / "marshal_sectors.csv", index=False)
    pd.DataFrame({"station_m": circuit.grid, "profile_kmh": circuit.profile_kmh,
                  "n_laps": circuit.profile_n}).to_csv(out / "reference_profile.csv",
                                                       index=False)
    print(f"reference L={circuit.length:.1f} m S1={circuit.lines.s1:.1f} "
          f"S2={circuit.lines.s2:.1f}; {len(geom_keys)} geometry laps, {len(prof_keys)} "
          f"profile laps; {len(zones)} zones ({time.time() - t0:.0f} s)", flush=True)
    print(Z[["zone_id", "name", "kinks", "start_m", "entry_ref_m", "apex_ref_m", "exit_ref_m",
             "end_m", "v_min_ref_kmh", "prominence_kmh", "brake_fraction"]]
          .round(1).to_string(index=False), flush=True)

    sens_rows = []
    for p in (10.0, 15.0, 20.0, 30.0):
        zz = define_zones(circuit.grid, circuit.profile_kmh, circuit.length, prominence_kmh=p)
        sens_rows.append(dict(prominence_kmh=p, n_zones=len(zz),
                              apex_stations_m=" ".join(f"{z.apex_ref_m:.0f}" for z in zz)))
    pd.DataFrame(sens_rows).to_csv(out / "zone_definition_sensitivity.csv", index=False)
    calib_summary = pd.DataFrame([dict(
        laps_total=len(elig), alignment_eligible=int(elig.eligible.sum()),
        excluded_teams="; ".join(exclude), geometry_laps=len(geom_keys),
        geometry_drivers=len({k[0] for k in geom_keys}), profile_laps=len(prof_keys),
        profile_drivers=len({k[0] for k in prof_keys}), pace_ratio=1.03,
        reference_length_m=circuit.length, s1_station_m=circuit.lines.s1,
        s2_station_m=circuit.lines.s2,
        compared_laps_alignment_eligible="; ".join(
            f"{d}{n}: {bool(e)} ({why})" for d, n, e, why in elig[
                elig.apply(lambda r: (r.driver, r.lap_number) in
                           {(x.driver, x.provider_lap_number) for x in selected.itertuples()},
                           axis=1)][["driver", "lap_number", "eligible", "reasons"]]
            .itertuples(index=False)))])
    calib_summary.to_csv(out / "calibration_summary.csv", index=False)

    # ---- indicative single-lap timing error sigma_eps: the Baku held-out check for the
    # primary method if it has been run (scripts/m04_baku_timing_check.py), else M02b Suzuka
    ho = ROOT / "outputs" / "generated" / "m04" / "timing_check" / "baku_heldout_summary.csv"
    if ho.exists():
        sd = pd.read_csv(ho).set_index("method").loc[PRIMARY_METHOD, "sd_ms"]
        sigma_eps = float(sd) / 1000.0
        sigma_src = (f"Baku 2026 Q leave-one-team-out held-out timing-line SD of method "
                     f"{PRIMARY_METHOD} ({sd:.1f} ms; M04 development check)")
    else:
        sigma_eps = SIGMA_EPS_S
        sigma_src = "M02b Suzuka empirical held-out timing-line error (development)"
    print(f"sigma_eps = {1e3 * sigma_eps:.1f} ms from {sigma_src}", flush=True)

    # ---- pair analysis
    pa = analyse_pair(laps["A"], laps["B"], circuit, zones, sigma_eps_s=sigma_eps)
    pa.descriptors.to_csv(out / "descriptors_all_methods.csv", index=False)
    prim = pa.descriptors[pa.descriptors.method == PRIMARY_METHOD]
    prim.to_csv(out / "descriptors_primary.csv", index=False)
    pa.event_comparison.to_csv(out / "event_comparison.csv", index=False)
    pa.official.to_csv(out / "official_sectors.csv", index=False)
    pa.checkpoints.to_csv(out / "checkpoints.csv", index=False)
    pa.zone_delta_long.to_csv(out / "zone_deltas.csv", index=False)
    pa.zone_delta_summary.to_csv(out / "zone_delta_summary.csv", index=False)
    pa.sampling.to_csv(out / "sampling.csv", index=False)
    curves = pd.DataFrame({"station_m": pa.curves["grid"],
                           **{f"delta_ms_{m}": 1e3 * pa.curves[m] for m in METHODS}})
    curves.to_csv(out / "delta_curves.csv", index=False)
    steps = []
    for m in METHODS:
        for w in (60.0, 120.0):
            j, s0 = largest_window_change(pa.curves[m], pa.curves["grid"], w)
            steps.append(dict(method=m, window_m=w, largest_change_ms=1e3 * j,
                              at_station_m=s0))
    pd.DataFrame(steps).to_csv(out / "delta_step_indicators.csv", index=False)

    # descriptor sensitivity across methods (station events) for both laps
    ev_cols = [c for c in pa.descriptors.columns if c.endswith("_m") and not
               c.endswith(("_lo_m", "_hi_m"))]
    sens = (pa.descriptors.groupby(["role", "zone_id"])[ev_cols]
            .agg(lambda x: float(np.nanmax(x) - np.nanmin(x)) if np.isfinite(x).any()
                 else np.nan).reset_index())
    sens.to_csv(out / "descriptor_sensitivity.csv", index=False)
    threshold_sensitivity(pa, zones).to_csv(out / "threshold_sensitivity.csv", index=False)

    # ---- local yellow-flag exposure
    rc = fa.race_control_frame(session)
    intervals = sector_flag_intervals(rc)
    spans = marshal_sector_spans(circuit.marshal_sectors, circuit.length, widen=True)
    lap_window = (min(selected.lap_start_s) - 5, max(selected.lap_end_s) + 5)
    near = intervals[(intervals.off_s >= lap_window[0]) & (intervals.on_s <= lap_window[1])]
    exp = pd.concat([exposure_table(pa.tracks[r][PRIMARY_METHOD], spans, near, circuit.length,
                                    driver=pa.labels[r]) for r in ("A", "B")],
                    ignore_index=True) if len(near) else pd.DataFrame(
        [dict(status="no sector flags during either lap")])
    exp.to_csv(out / "flag_exposure.csv", index=False)
    ts = fa.track_status_frame(session)
    ts.to_csv(out / "track_status.csv", index=False)

    # ---- provenance
    prov = fa.provenance(session)
    m03_prov = json.loads((M03 / "provenance.json").read_text(encoding="utf-8"))
    t0_m03 = pd.Timestamp(m03_prov["session_clock_origin_utc"]).tz_localize(None)
    prov.update(
        battle=args.battle, m03_source="docs/research/m03/results/selected_laps.csv",
        m03_clock_origin_utc=str(t0_m03),
        m03_clock_minus_fastf1_t0_ms=round(
            (t0_m03 - pd.Timestamp(session.t0_date)).total_seconds() * 1e3, 1),
        circuit_markers=markers["source"], map_rotation_deg=markers["rotation_deg"],
        registration_methods=list(METHODS), primary_method=PRIMARY_METHOD,
        method_config={k: getattr(DEFAULT_CONFIG, k) for k in
                       ("lam_c", "lam_n", "lam_pos", "s_g", "s_tau", "lag", "window",
                        "path_model")},
        event_thresholds=EventThresholds().__dict__, sigma_eps_s=sigma_eps,
        sigma_eps_source=sigma_src,
        runtime_s=round(time.time() - t0, 1))
    (out / "provenance.json").write_text(json.dumps(prov, indent=2, default=str),
                                         encoding="utf-8")

    # ---- figure bundle (scratch only; contains per-sample telemetry, never committed)
    bundle = dict(circuit=circuit, zones=zones, pair=pa, selected=selected,
                  flag_intervals=near, flag_exposure=exp, track_status=ts,
                  calib_events=calib_ev, provenance=prov)
    (out / "bundle.pkl").write_bytes(pickle.dumps(bundle))

    print("\nofficial:\n" + pa.official.to_string(index=False))
    print("\ncheckpoints:\n" + pa.checkpoints.round(1).to_string(index=False))
    print("\nzone deltas:\n" + pa.zone_delta_summary.round(1).to_string(index=False))
    print("\nflag exposure:\n" + exp.to_string(index=False))
    print("\nsampling:\n" + pa.sampling.round(3).to_string(index=False))
    print(f"\ndone in {time.time() - t0:.0f} s -> {out}")


if __name__ == "__main__":
    main()
