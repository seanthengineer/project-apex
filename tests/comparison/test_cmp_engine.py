"""Session-level engine paths on a stub session (no FastF1 data): clock and race-control
failures, provenance, rejection records and stale-output removal (Codex cycle 2, findings
3, 4 and 9)."""

import json
from types import SimpleNamespace

import pandas as pd
import pytest

from apex.comparison import run_qualifying_comparison
from apex.comparison.engine import RUN_MARKER, OutputConflictError, clear_run_dir


class _Stub(SimpleNamespace):
    __hash__ = object.__hash__          # the M03 session clock is cached per session object


def _session(messages=(), status=("Started", "Finished") * 3, derived=False):
    t = pd.to_timedelta([100.0 * i for i in range(len(status))], unit="s")
    n = len(messages)
    return _Stub(
        event={"EventName": "Synthetic Grand Prix", "Location": "Nowhere",
               "EventDate": pd.Timestamp("2030-06-01"), "RoundNumber": 1, "Country": "X",
               "EventFormat": "conventional"},
        session_info={}, name="Qualifying", date=None,
        results=pd.DataFrame({"TeamName": ["T"] * 20, "TeamColor": ["112233"] * 20}),
        session_status=pd.DataFrame({"Time": t, "Status": list(status)}),
        race_control_messages=pd.DataFrame({
            "Time": [pd.Timestamp("2030-06-01 14:00")] * n, "Category": ["Other"] * n,
            "Flag": [None] * n, "Message": list(messages)}),
        _apex_results_derived=derived)


def _run(tmp_path, s):
    return run_qualifying_comparison(2030, "Synthetic Grand Prix", session=s,
                                     output_dir=tmp_path, log=lambda *a: None)


def test_missing_race_control_is_its_own_rejection_with_a_record(tmp_path):
    res = _run(tmp_path, _session())
    assert res.status == "rejected"
    assert [r.code for r in res.reasons] == ["race_control_missing"]
    rec = json.loads((res.output_dir / "session.json").read_text(encoding="utf-8"))
    assert rec["status"] == "rejected" and rec["session"]["clock"]["started"] == 3
    assert (res.output_dir / "manifest.json").exists()


def test_clock_failure_keeps_its_diagnostics(tmp_path):
    res = _run(tmp_path, _session(messages=["SOMETHING ELSE"]))
    assert [r.code for r in res.reasons] == ["session_clock"]
    assert "counts" in res.reasons[0].message
    assert res.session["clock"]["race_control_messages"] == 1


def test_lap_derived_classification_is_rejected(tmp_path):
    res = _run(tmp_path, _session(derived=True))
    assert [r.code for r in res.reasons] == ["classification_unavailable"]


def test_a_rerun_removes_the_previous_runs_files(tmp_path):
    d = tmp_path / "2030" / "synthetic-grand-prix"
    (d / "A").mkdir(parents=True)
    (d / RUN_MARKER).write_text("x", encoding="utf-8")         # a folder the backend owns
    (d / "A" / "corners.csv").write_text("stale", encoding="utf-8")
    res = _run(tmp_path, _session())
    assert not (d / "A" / "corners.csv").exists()
    manifest = json.loads((res.output_dir / "manifest.json").read_text(encoding="utf-8"))
    assert all("corners" not in o["path"] for o in manifest["outputs"])


def test_clear_run_dir_never_touches_a_folder_it_did_not_write(tmp_path):
    """Codex cycle 3, finding 3: a generic file name (session.json) is not proof of ownership;
    only the backend marker is."""
    (tmp_path / "keep.txt").write_text("x", encoding="utf-8")
    (tmp_path / "session.json").write_text("{}", encoding="utf-8")
    with pytest.raises(OutputConflictError):
        clear_run_dir(tmp_path)
    assert (tmp_path / "keep.txt").exists() and (tmp_path / "session.json").exists()


def test_a_foreign_output_folder_is_a_coded_rejection(tmp_path):
    d = tmp_path / "2030" / "synthetic-grand-prix"
    d.mkdir(parents=True)
    (d / "notes.txt").write_text("mine", encoding="utf-8")
    res = _run(tmp_path, _session())
    assert [r.code for r in res.reasons] == ["output_conflict"]
    assert (d / "notes.txt").read_text(encoding="utf-8") == "mine"


def test_single_battle_runs_do_not_replace_the_all_battle_folder(tmp_path):
    res = run_qualifying_comparison(2030, "Synthetic Grand Prix", battle="B",
                                    session=_session(), output_dir=tmp_path,
                                    log=lambda *a: None)
    assert res.output_dir.name == "synthetic-grand-prix-battle-B"


def test_legacy_mode_is_refused_outside_baku_2026(tmp_path):
    res = run_qualifying_comparison(2030, "Synthetic Grand Prix", session=_session(
        messages=["GREEN LIGHT - PIT EXIT OPEN"]), legacy_m04=True, output_dir=tmp_path,
        log=lambda *a: None)
    assert [r.code for r in res.reasons] == ["legacy_not_applicable"]


@pytest.mark.parametrize("event", ["Monaco Grand Prix", "Italian Grand Prix"])
def test_a_loaded_protected_session_is_still_refused(tmp_path, event):
    s = _session()
    s.event = dict(s.event, EventName=event, Location="Monte Carlo" if "Monaco" in event
                   else "Monza")
    res = run_qualifying_comparison(2025, event, session=s, output_dir=tmp_path,
                                    log=lambda *a: None)
    assert [r.code for r in res.reasons] == ["protected_session"]
    assert not any(tmp_path.iterdir())
