"""The feasibility gate stops the study when it fails, and the published M05 tables are
internally consistent (the latter skip until the chapter is published locally)."""

import importlib.util
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
RES = ROOT / "docs/research/m05/results"
needs_results = pytest.mark.skipif(not (RES / "verdicts.csv").exists(),
                                   reason="M05 results not published")


def _module(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(ROOT / "scripts"))


def test_analysis_refuses_to_run_when_the_gate_fails(tmp_path):
    mod = _module("m05_analysis")
    (tmp_path / "feasibility.json").write_text(json.dumps({"outcome": "C"}))
    (tmp_path / "audit_bundle.pkl").write_bytes(pickle.dumps({"audit": None, "tels": {}}))
    with pytest.raises(SystemExit, match="feasibility gate failed"):
        mod.stage_analyse(None, {}, tmp_path)
    assert not (tmp_path / "verdicts.csv").exists()


def test_figures_refuse_to_draw_when_the_gate_fails(tmp_path, monkeypatch):
    mod = _module("m05_figures")
    (tmp_path / "feasibility.json").write_text(json.dumps({"outcome": "C"}))
    monkeypatch.setattr(mod, "OUT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["m05_figures.py"])
    with pytest.raises(SystemExit, match="feasibility gate failed"):
        mod.main()
    assert mod.CHAPTER == ROOT / "docs" / "research" / "m05"


@needs_results
def test_published_cohort_and_audit_agree():
    audit = pd.read_csv(RES / "lap_audit.csv")
    feas = json.loads((RES / "feasibility.json").read_text())
    elig = audit[audit.eligible]
    assert feas["n"] == {d: int((elig.driver == d).sum()) for d in feas["drivers"]}
    assert feas["outcome"] in ("A", "B")
    assert (elig.reasons.isna() | (elig.reasons.astype(str) == "")).all()
    assert (audit[~audit.eligible].reasons.astype(str).str.len() > 0).all()
    assert "start_utc" not in audit.columns           # published table carries no clock


@needs_results
def test_published_verdicts_respect_the_rules():
    v = pd.read_csv(RES / "verdicts.csv")
    feas = json.loads((RES / "feasibility.json").read_text())
    n = feas["n"]
    ex = v[v.verdict == "exceeds"]
    # every 'exceeds' is separated under all four methods and LOO-stable
    assert (ex.methods_separated == ex.methods).all() and (ex.methods == 4).all()
    assert ex.loo_stable.all()
    # the lap is the unit: no contrast has more observations than eligible laps
    assert (v.n_a.dropna() <= n["RUS"]).all() and (v.n_b.dropna() <= n["LEC"]).all()
    # minimum-speed differences under 2 km/h are never 'exceeds'
    ms = ex[ex.descriptor == "min_speed_kmh"]
    assert (ms.delta.abs() >= 2.0).all()
    # direction agrees with the sign of the median difference
    assert (np.sign(ex.delta) == ex.direction).all()


@needs_results
def test_published_downstream_and_timing_tables():
    d = pd.read_csv(RES / "downstream_verdicts.csv")
    assert set(d.d_m) <= {0.0, 50.0, 100.0, 200.0, 400.0, 800.0}
    prof = pd.read_csv(RES / "downstream_profiles.csv")
    assert set(prof.classification) <= {"persists", "fades", "emerges", "reverses",
                                        "unresolved", "persists-intermittent", "unsupported"}
    z = pd.read_csv(RES / "zone_time_summary.csv")
    supported = z.status.str.startswith("supported")
    assert (z.loc[supported, "delta_min_ms"].abs() > z.loc[supported, "threshold_ms"]).all() \
        or not supported.any()
    s = pd.read_csv(RES / "sector_verdicts.csv")
    assert set(s.descriptor) == {"sector1_ms", "sector2_ms", "sector3_ms", "lap_time_ms"}
    c = pd.read_csv(RES / "contrasts_all_methods.csv")
    pd_g = c[(c.descriptor == "peak_decel_g") & (c.status == "ok")]
    assert (pd_g.median_a.abs() < 6).all()        # g, not m/s^2 (unit conversion)
