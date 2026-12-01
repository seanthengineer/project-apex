"""M08 opt-in position screen in the M07 backend: default unchanged, screen reported (G4)."""

import numpy as np
import pandas as pd
import pytest

from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap
from apex.comparison.calibration import CalibrationError, screen_calibration
from apex.comparison.contracts import REASONS, ComparisonResult, QualifyingComparisonRequest
from apex.comparison.laps import LapStore
from apex.corners.telemetry import LapTelemetry
from apex.integrity.position import plant_fault


def tel(raw, team):
    n = len(raw.car_t)
    return LapTelemetry(raw=raw, throttle_pct=np.zeros(n), brake=np.zeros(n, bool),
                        gear=np.full(n, 5), rpm=np.full(n, 10000.0), meta=dict(team=team))


@pytest.fixture(scope="module")
def store():
    ref, kappa = figure_eight_circuit()
    laps, raw = {}, {}
    for i in range(9):
        r, _ = simulate_lap(ref, kappa, SimOptions(lag=0.09, t0=1000.0 + 200 * i), seed=i)
        if i == 4:
            r, _ = plant_fault(r, np.random.default_rng(4), "timewarp", 450.0)
        k = (f"D{i}", 2)
        laps[k] = raw[k] = tel(r, f"T{i % 3}")
    return LapStore(raw=raw, laps=laps, eligibility=pd.DataFrame())


def test_request_default_is_off_and_records_are_unchanged():
    req = QualifyingComparisonRequest(year=2026, event="Azerbaijan Grand Prix")
    assert req.position_screen is False
    d = ComparisonResult(req, {}, [], [], None).to_dict()["request"]
    assert "position_screen" not in d                         # M07 records byte-identical
    on = QualifyingComparisonRequest(year=2026, event="Azerbaijan Grand Prix",
                                     position_screen=True)
    assert ComparisonResult(on, {}, [], [], None).to_dict()["request"]["position_screen"]
    assert REASONS["calibration_screened"][0] == "note"


def test_screened_runs_never_share_a_folder_with_default_runs(tmp_path):
    """Review cycle 1, finding 13: a screened run must not replace the default run."""
    from apex.comparison.engine import run_dir

    a = QualifyingComparisonRequest(year=2019, event="German Grand Prix")
    b = QualifyingComparisonRequest(year=2019, event="German Grand Prix", position_screen=True)
    assert run_dir(tmp_path, a, "German Grand Prix") != run_dir(tmp_path, b, "German Grand Prix")
    assert run_dir(tmp_path, a, "German Grand Prix").name == "german-grand-prix"


def test_screen_with_legacy_replay_is_refused():
    with pytest.raises(ValueError):
        QualifyingComparisonRequest(year=2026, event="Azerbaijan Grand Prix", legacy_m04=True,
                                    position_screen=True)


def test_screen_calibration_excludes_only_the_faulty_lap_and_says_why(store):
    keys = list(store.laps)
    calib = dict(geometry=keys, profile=keys[:5], teams=["T0", "T1", "T2"],
                 excluded_teams=[], n_geometry=len(keys), n_profile=5)
    out = screen_calibration(store, calib)
    ex = out["position_screen"]["excluded"]
    assert [(e["driver"], e["lap_number"]) for e in ex] == [("D4", 2)]
    assert "anchor" in ex[0]["reasons"] and ex[0]["anchor_dev_m"] > 300
    assert ("D4", 2) not in out["geometry"] and ("D4", 2) not in out["profile"]
    assert out["n_geometry"] == 8 and out["n_profile"] == 4
    assert calib["geometry"] == keys                          # the input is not modified


def test_screen_calibration_refuses_when_too_few_teams_remain(store):
    keys = [k for k in store.laps if store.team_of(k) in ("T0", "T1")]
    calib = dict(geometry=keys, profile=keys, teams=["T0", "T1"], excluded_teams=[],
                 n_geometry=len(keys), n_profile=len(keys))
    with pytest.raises(CalibrationError):
        screen_calibration(store, calib)
