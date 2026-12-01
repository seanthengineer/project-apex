"""M08 circuit-reference robustness experiments (development data only).

  detect     synthetic contamination: one planted fault (spike, run, drift, timewarp) of a
             given size in one lap of a 30-lap clean calibration set; does each screen flag
             the faulty lap, and how many clean laps does it flag?  (6 circuits x 4 fault
             types x 6 sizes x 10 replicates)
  impact     reference length and timing-line stations when k in {1, 3} laps carry a large
             planted fault, built with the original builder ('none'), the M08 screen
             ('combined') and the robust fit ('trim'), against the same set without faults
  real       every development session: references from up to 80 eligible laps (all flagged
             laps kept in the draw) under none / combined / trim: length against the median
             raw path and the published length, retention, positional consistency of the
             unflagged laps, timing-line stations
  influence  Hockenheim 2019, M07 battle A calibration set: leave-one-lap-out reference
             length (how much each lap moves the reference)

Run:  python scripts/m08_reference_experiments.py <detect|impact|real|influence>
Writes outputs/generated/m08/reference/<what>.csv (git-ignored); reviewed tables are copied to
docs/research/m08/results/.
"""

from __future__ import annotations

import sys
import time

import numpy as np
import pandas as pd
from m08_common import DEVELOPMENT, GEN, ROOT, load_store, tag

from apex.alignment.method_e import integrate_speed, project_lap
from apex.alignment.session import build_session_reference
from apex.corners.registration import DEFAULT_CONFIG as CFG
from apex.integrity.position import (
    FAULTS,
    apply_screen,
    plant_fault,
    robust_session_reference,
    screen_laps,
)
from apex.validation.harness import SEED_PATH_TOL, _path_length

SEED = 20261130
OUT = GEN / "reference"
SYNTH_SESSIONS = ((2025, "Japanese Grand Prix"), (2020, "Russian Grand Prix"),
                  (2021, "Portuguese Grand Prix"), (2024, "British Grand Prix"),
                  (2026, "Azerbaijan Grand Prix"), (2023, "Dutch Grand Prix"))
SIZES = (10, 25, 50, 100, 200, 400)
TRIM_M = 25.0
PUBLISHED = {  # docs/research/m06/selection/descriptors.csv (public lap lengths, km)
    "2019_German_Grand_Prix": 4.574, "2020_Russian_Grand_Prix": 5.848,
    "2020_Sakhir_Grand_Prix": 3.543, "2021_Portuguese_Grand_Prix": 4.653,
    "2021_Russian_Grand_Prix": 5.848, "2022_French_Grand_Prix": 5.842,
    "2023_Austrian_Grand_Prix": 4.318, "2023_Dutch_Grand_Prix": 4.259,
    "2024_Chinese_Grand_Prix": 5.451, "2024_Canadian_Grand_Prix": 4.361,
    "2024_British_Grand_Prix": 5.891, "2024_Abu_Dhabi_Grand_Prix": 5.281,
    "2025_Japanese_Grand_Prix": 5.807, "2025_Saudi_Arabian_Grand_Prix": 6.174,
    "2026_Australian_Grand_Prix": 5.278, "2026_Canadian_Grand_Prix": 4.361,
    "2026_Azerbaijan_Grand_Prix": 6.003, "2026_Singapore_Grand_Prix": 4.940,
    "2026_Mexico_City_Grand_Prix": 4.304, "2026_Las_Vegas_Grand_Prix": 6.201,
}


def eligible(store):
    el = store.eligibility[store.eligibility.eligible]
    return [(r.driver, int(r.lap_number)) for r in el.itertuples()]


def seeded(keys, store):
    """M06 seed rule (first lap whose raw path is within 1 % of the median goes first)."""
    L = {k: _path_length(store.laps[k].raw) for k in keys}
    med = float(np.nanmedian(list(L.values())))
    ok = [k for k in keys if abs(L[k] / med - 1) <= SEED_PATH_TOL]
    if ok and ok[0] != keys[0]:
        keys = [ok[0]] + [k for k in keys if k != ok[0]]
    return keys


def clean_base(store, n, rng):
    keys = eligible(store)
    res = screen_laps([store.laps[k].raw for k in keys])
    ok = [k for k, r in zip(keys, res) if not r.flagged]
    pick = [ok[i] for i in sorted(rng.choice(len(ok), min(n, len(ok)), replace=False))]
    return seeded(pick, store)


def build(raws, screen):
    if screen == "trim":
        ref, lines, trimmed = robust_session_reference(raws, CFG, max_lateral_m=TRIM_M)
        return ref, lines, len(raws), trimmed
    kept, idx, _ = apply_screen(raws, screen)
    ref, lines = build_session_reference(kept, CFG)
    return ref, lines, len(kept), 0


def run_detect():
    rows = []
    for y, e in SYNTH_SESSIONS:
        t0 = time.time()
        st = load_store(y, e)
        rng = np.random.default_rng(SEED)
        base = clean_base(st, 30, rng)
        raws = [st.laps[k].raw for k in base]
        for kind in FAULTS:
            for size in SIZES:
                for rep in range(10):
                    i = int(rng.integers(1, len(raws)))
                    bad, truth = plant_fault(raws[i], rng, kind, float(size))
                    pool = raws[:i] + [bad] + raws[i + 1:]
                    res = screen_laps(pool)
                    others = [r for j, r in enumerate(res) if j != i]
                    rows.append(dict(session=tag(y, e), fault=kind, size_m=size, rep=rep,
                                     lap=f"{base[i][0]} {base[i][1]}",
                                     displaced=int(truth.sum()),
                                     anchor=res[i].flagged_anchor,
                                     kinematic=res[i].flagged_kinematic,
                                     consensus=res[i].flagged_consensus,
                                     combined=res[i].flagged,
                                     anchor_dev_m=res[i].anchor_dev_m,
                                     max_drift_m=res[i].max_drift_m,
                                     min_support=res[i].min_support,
                                     false_flags=sum(r.flagged for r in others),
                                     clean_laps=len(others)))
        print(f"detect {tag(y, e)} ({time.time() - t0:.0f} s)", flush=True)
    return pd.DataFrame(rows)


def run_impact():
    rows = []
    for y, e in SYNTH_SESSIONS:
        t0 = time.time()
        st = load_store(y, e)
        rng = np.random.default_rng(SEED + 1)
        base = clean_base(st, 30, rng)
        raws = [st.laps[k].raw for k in base]
        ref0, lines0, _, _ = build(raws, "none")
        rows.append(dict(session=tag(y, e), fault="none", size_m=0, k=0, screen="none",
                         length_m=ref0.length, d_length_m=0.0, d_s1_m=0.0, d_s2_m=0.0,
                         laps_used=len(raws), trimmed=0))
        for kind, size in (("run", 300.0), ("timewarp", 400.0)):
            for k in (1, 3):
                idx = sorted(rng.choice(np.arange(1, len(raws)), k, replace=False))
                pool = list(raws)
                for i in idx:
                    pool[i], _ = plant_fault(raws[i], rng, kind, size)
                for screen in ("none", "combined", "trim"):
                    try:
                        ref, lines, used, trimmed = build(pool, screen)
                        rec = dict(length_m=ref.length, d_length_m=ref.length - ref0.length,
                                   d_s1_m=lines.s1 - lines0.s1, d_s2_m=lines.s2 - lines0.s2,
                                   laps_used=used, trimmed=trimmed, error="")
                    except Exception as ex:  # noqa: BLE001 - recorded
                        rec = dict(error=f"{type(ex).__name__}: {ex}")
                    rows.append(dict(session=tag(y, e), fault=kind, size_m=size, k=k,
                                     screen=screen, **rec))
        print(f"impact {tag(y, e)} ({time.time() - t0:.0f} s)", flush=True)
    return pd.DataFrame(rows)


def consistency(ref, raws):
    """Median and 99th percentile |lateral offset| (m) of the laps' projected samples."""
    lat = []
    for r in raws:
        tg, u, _ = integrate_speed(r, CFG.lag, CFG.dt)
        _, _, la = project_lap(r, ref, tg, u, CFG.window)
        lat.append(np.abs(la))
    lat = np.concatenate(lat)
    return float(np.median(lat)), float(np.quantile(lat, 0.99))


def run_real():
    rows = []
    for y, e in DEVELOPMENT:
        t0 = time.time()
        st = load_store(y, e)
        keys = eligible(st)
        res = screen_laps([st.laps[k].raw for k in keys])
        flagged = [k for k, r in zip(keys, res) if r.flagged]
        rest = [k for k, r in zip(keys, res) if not r.flagged]
        rng = np.random.default_rng(SEED + 2)
        n = max(0, min(len(rest), 80 - len(flagged)))
        pick = flagged + [rest[i] for i in sorted(rng.choice(len(rest), n, replace=False))]
        pick = seeded(sorted(pick, key=keys.index), st)
        raws = [st.laps[k].raw for k in pick]
        clean_raws = [st.laps[k].raw for k in pick if k not in flagged][:40]
        med_path = float(np.nanmedian([_path_length(r) for r in raws]))
        base = None
        for screen in ("none", "combined", "trim"):
            try:
                ref, lines, used, trimmed = build(raws, screen)
                c50, c99 = consistency(ref, clean_raws)
                if base is None:
                    base = (lines.s1, lines.s2)
                rec = dict(length_m=ref.length, ratio_median_path=ref.length / med_path,
                           ratio_published=ref.length / (1000 * PUBLISHED[tag(y, e)]),
                           s1_m=lines.s1, s2_m=lines.s2, d_s1_vs_none_m=lines.s1 - base[0],
                           d_s2_vs_none_m=lines.s2 - base[1], laps_used=used, trimmed=trimmed,
                           lat_median_m=c50, lat_p99_m=c99, error="")
            except Exception as ex:  # noqa: BLE001 - recorded
                rec = dict(error=f"{type(ex).__name__}: {ex}")
            rows.append(dict(session=tag(y, e), screen=screen, laps_drawn=len(raws),
                             flagged_in_draw=len(flagged), eligible=len(keys),
                             median_path_m=med_path,
                             published_m=1000 * PUBLISHED[tag(y, e)], **rec))
        print(f"real {tag(y, e)}: flagged {len(flagged)} ({time.time() - t0:.0f} s)",
              flush=True)
    return pd.DataFrame(rows)


def run_influence():
    st = load_store(2019, "German Grand Prix")
    el = st.eligibility[st.eligibility.eligible & ~st.eligibility.team.isin(
        ["Mercedes", "Red Bull Racing"])]
    keys = seeded([(r.driver, int(r.lap_number)) for r in el.itertuples()], st)
    raws = [st.laps[k].raw for k in keys]
    res = screen_laps(raws)
    full, _ = build_session_reference(raws, CFG)
    rows = []
    for i, k in enumerate(keys):
        if i == 0:
            continue                    # the seed lap stays (the builder starts from it)
        ref, _ = build_session_reference(raws[:i] + raws[i + 1:], CFG)
        rows.append(dict(driver=k[0], lap_number=k[1], team=st.team_of(k),
                         length_without_m=ref.length, influence_m=full.length - ref.length,
                         anchor_dev_m=res[i].anchor_dev_m, max_drift_m=res[i].max_drift_m,
                         flagged=res[i].flagged))
    d = pd.DataFrame(rows)
    d.attrs["full_length_m"] = full.length
    print(f"influence: full reference {full.length:.1f} m from {len(keys)} laps", flush=True)
    return d.assign(full_length_m=full.length)


def main():
    what = sys.argv[1]
    OUT.mkdir(parents=True, exist_ok=True)
    fn = dict(detect=run_detect, impact=run_impact, real=run_real, influence=run_influence)
    d = fn[what]()
    d.to_csv(OUT / f"{what}.csv", index=False)
    print(f"wrote {OUT / (what + '.csv')} ({len(d)} rows; root {ROOT.name})")


if __name__ == "__main__":
    main()
