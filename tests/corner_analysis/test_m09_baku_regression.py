"""Historical regression for M09.3/M09.4 on cached Baku 2026 Q (development data; skipped
when the git-ignored caches are absent, as in CI).

1. M05 replication: the promoted cohort and downstream code, with the M05 reads, the M04
   circuit and the M05 eligible laps, reproduces the published M05 verdicts
   (docs/research/m05/results: 11 of 156 judged contrasts exceed; T16 +400 m separates).
2. M07 parity: the per-lap phase table of the deciding laps reproduces the M07 corner table
   of the same run (every method, every zone) and the M09 tables are deterministic.
These are regression checks, not new scientific results.
"""

from __future__ import annotations

import pickle
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
M04_BUNDLE = ROOT / "outputs" / "generated" / "m04" / "A" / "bundle.pkl"
M05_AUDIT = ROOT / "outputs" / "generated" / "m05" / "audit_bundle.pkl"
M05_RESULTS = ROOT / "docs" / "research" / "m05" / "results"
BAKU_CACHE = ROOT / "data" / "cache" / "2026"
DRIVERS = ("RUS", "LEC")

needs_m05 = pytest.mark.skipif(not (M04_BUNDLE.exists() and M05_AUDIT.exists()),
                               reason="M04/M05 Baku bundles not cached")
needs_baku = pytest.mark.skipif(not BAKU_CACHE.exists(), reason="Baku 2026 cache absent")


@pytest.fixture(scope="module")
def m05_replication():
    from apex.comparison.laps import prepare_laps
    from apex.corner_analysis.cohort import (
        M05_DESCRIPTORS,
        cohort_contrasts,
        descriptor_long,
    )
    from apex.corner_analysis.downstream import cohort_profiles, lap_speeds, long_table
    from apex.corner_analysis.phases import lap_table
    from apex.corner_analysis.session import register_lap

    m04 = pickle.loads(M04_BUNDLE.read_bytes())
    a = pickle.loads(M05_AUDIT.read_bytes())
    circuit, zones = m04["circuit"], m04["zones"]
    elig = a["audit"][a["audit"].eligible].sort_values(["driver", "lap_number"])
    keys = [(r.driver, int(r.lap_number)) for r in elig.itertuples()]
    store = prepare_laps({k: a["tels"][k] for k in keys})
    keys = [k for k in keys if k in store.laps]
    st = {k: register_lap(store.laps[k], circuit) for k in keys}
    info = elig[["driver", "lap_number", "segment", "lap_start_s"]]
    tables = {k: lap_table(store.laps[k], st[k], zones, reader="m05") for k in keys}
    desc = descriptor_long(tables, info)
    ct, ver, _ = cohort_contrasts(desc, DRIVERS, descriptors=M05_DESCRIPTORS)
    sp = {k: lap_speeds(store.laps[k], st[k], zones, reader="m05") for k in keys}
    dct, dver, prof = cohort_profiles(long_table(sp, info), DRIVERS, zones)
    return dict(ver=ver, dver=dver, prof=prof, keys=keys)


@needs_m05
def test_m05_corner_verdicts_reproduced(m05_replication):
    ver = m05_replication["ver"]
    pub = pd.read_csv(M05_RESULTS / "verdicts.csv")
    assert len(ver) == len(pub) == 160
    assert ver.verdict.value_counts().to_dict() == pub.verdict.value_counts().to_dict()
    assert int((ver.verdict == "exceeds").sum()) == 11
    assert int((ver.verdict != "too few laps").sum()) == 156
    m = ver.merge(pub, on=["zone_id", "descriptor"], suffixes=("", "_pub"))
    assert len(m) == 160
    assert (m.verdict == m.verdict_pub).all()
    ex = m[m.verdict == "exceeds"]
    assert (ex.direction == ex.direction_pub).all()
    ok = m.delta.notna() | m.delta_pub.notna()
    assert np.allclose(m.loc[ok, "delta"], m.loc[ok, "delta_pub"], atol=1e-9, equal_nan=True)


@needs_m05
def test_m05_relabelling_reference_reproduced(m05_replication):
    ex = m05_replication["ver"]
    ex = ex[ex.verdict == "exceeds"]
    # published per-contrast share of relabellings separated under method D (M05 review)
    pub = pd.read_csv(M05_RESULTS / "review" / "chance_calibration_per_contrast.csv")
    for null, col in (("exchangeable (all 15 laps)", "relabel_all"),
                      ("within segments (Q1/Q2/Q3 counts kept)", "relabel_within_segments")):
        p = pub[pub["null"] == null].set_index(["zone_id", "descriptor"])["p_separated_D"]
        for r in ex.itertuples():
            assert getattr(r, col) == pytest.approx(p[(r.zone_id, r.descriptor)], abs=1e-12)
    assert ex.relabel_all.min() == pytest.approx(1 / 6435)
    assert ex.relabel_within_segments.min() == pytest.approx(1 / 1200)


@needs_m05
def test_m05_downstream_t16_reproduced(m05_replication):
    dver, prof = m05_replication["dver"], m05_replication["prof"]
    pub = pd.read_csv(M05_RESULTS / "downstream_verdicts.csv")
    m = dver.merge(pub, on=["zone_id", "d_m"], suffixes=("", "_pub"))
    assert len(m) == len(pub)
    assert (m.verdict == m.verdict_pub).all()
    t16 = dver[(dver.zone == "T16") & (dver.d_m == 400.0)].iloc[0]
    assert t16.verdict == "exceeds" and t16.direction == 1        # RUS faster on every lap
    assert int((dver.verdict == "exceeds").sum()) == 1
    p = prof.set_index("zone").loc["T16"]
    assert p.classification == "emerges" and p.last_separated_d_m == 400.0
    pp = pd.read_csv(M05_RESULTS / "downstream_profiles.csv").set_index("zone")
    for z in prof.zone:
        assert prof.set_index("zone").loc[z, "classification"] == pp.loc[z, "classification"]


# ------------------------------------------------------------------ M07 parity (fresh run)
@pytest.fixture(scope="module")
def baku_a():
    from apex.corner_analysis.pipeline import analyse_battle
    from apex.corner_analysis.session import prepare_session
    ps = prepare_session(2026, "Azerbaijan Grand Prix", "A", log=lambda *_: None)
    return ps, analyse_battle(ps, "A", cohort=False)


SRC_TO_Q = {"@entry": "approach_ref_speed_kmh", "entry_speed_max_kmh": "entry_speed_max_kmh",
            "lift": "lift", "brake_on": "brake_on", "decel_onset": "decel_onset",
            "@entry_gear": "approach_ref_gear", "min_speed_kmh": "min_speed_kmh",
            "min_speed": "min_speed", "gear_at_min": "gear_at_min", "pickup": "pickup",
            "full_throttle": "full_throttle", "@exit": "exit_ref_speed_kmh",
            "@end": "end_speed_kmh"}


@needs_baku
def test_phase_values_match_m07_corner_table(baku_a):
    from apex.comparison.analysis import QUANTITIES
    from apex.corners.registration import METHODS
    ps, res = baku_a
    m07 = ps.analysis("A").corner_long
    label_src = {lab: src for _, lab, src, *_ in QUANTITIES}
    laps = res.laps.set_index(["role", "zone_id", "quantity"])
    n = 0
    for r in m07.itertuples():
        q = SRC_TO_Q.get(label_src[r.quantity])
        if q is None:
            continue
        a, b = laps.loc[("A", r.zone_id, q)], laps.loc[("B", r.zone_id, q)]
        for m in METHODS:
            va, vb = a.get(f"value_{m}"), b.get(f"value_{m}")
            d_new = (va - vb) if va is not None and vb is not None and pd.notna(va) \
                and pd.notna(vb) else np.nan
            d_old = m07.loc[r.Index, f"delta_{m}"]      # by name: "delta_E-path"
            if np.isfinite(d_old):
                assert d_new == pytest.approx(d_old, abs=1e-9), (r.zone_id, q, m)
                n += 1
            else:
                assert not np.isfinite(d_new), (r.zone_id, q, m)
    assert n > 200


@needs_baku
def test_every_measurement_has_an_explicit_qualification(baku_a):
    _, res = baku_a
    rec = res.laps[res.laps.observation.isin(["measured", "unsupported"])]
    assert len(rec)
    assert rec.eligibility.isin(["supported", "conditional", "exploratory", "prohibited"]).all()
    assert rec.measurement_status.notna().all()
    loc = rec[rec.use == "event_location"]
    assert not (loc.eligibility == "supported").any()          # protocol C.5
    assert "position_target_integrity" in loc.checks.iloc[0]
    assert not res.pair.astype(str).apply(lambda c: c.str.contains("zone_time")).any().any()


@needs_baku
def test_target_integrity_population_and_determinism(baku_a):
    from apex.corner_analysis.phases import lap_table, qualify_lap
    ps, res = baku_a
    tgt = ps.target()
    el = ps.store.eligibility
    assert set(tgt) == {(r.driver, int(r.lap_number)) for r in el[el.eligible].itertuples()
                        if (r.driver, int(r.lap_number)) in ps.store.laps}
    ba, key = ps.analysis("A"), res.keys["A"]
    # the deciding laps are diagnosed against the eligible panel even when M07 alignment
    # eligibility drops them for a session-wide track-status code (RUS lap 25 at Baku)
    for k in res.keys.values():
        assert ps.target_for(k) is not None and ps.target_for(k).assessed
    t = lap_table(ps.store.laps[key], ps.stations("A", key), ba.zones)
    again = qualify_lap(t, ba.zones, key, ps.session_id, target=ps.target_for(key),
                        ref_check=ba.reference_check, calibration=ba.calibration).records
    first = res.laps[res.laps.role == "A"].drop(columns="role").reset_index(drop=True)
    pd.testing.assert_frame_equal(first, again[first.columns])
