"""M09.5C: the figure showcase follows amendment M09-A1 rule A1.5 (availability, never
results), and the panel-level scaffold renders."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m09_figures as mf  # noqa: E402
import m09_panel as panel  # noqa: E402


def _state(tmp_path, monkeypatch, tables):
    monkeypatch.setattr(panel, "GEN", tmp_path)
    st = {"slots": {f"P{i}": {"session": f"S{i}"} for i in (1, 2, 3)}}
    (tmp_path / "state.json").write_text(json.dumps(st))
    for (sid, name), df in tables.items():
        d = tmp_path / sid / "tables" / "A"
        d.mkdir(parents=True, exist_ok=True)
        df.to_csv(d / f"{name}.csv", index=False)


def test_showcase_is_the_first_slot_with_battle_a_and_a_cohort(tmp_path, monkeypatch):
    one = pd.DataFrame({"x": [1]})
    _state(tmp_path, monkeypatch, {("S1", "phase_laps"): one, ("S2", "phase_laps"): one,
                                   ("S2", "cohort_verdicts"): one, ("S3", "phase_laps"): one,
                                   ("S3", "cohort_verdicts"): one})
    assert mf.showcase() == ("P2", "S2")


def test_showcase_falls_back_to_the_first_analysed_battle_a(tmp_path, monkeypatch):
    one = pd.DataFrame({"x": [1]})
    _state(tmp_path, monkeypatch, {("S2", "phase_laps"): one, ("S3", "phase_laps"): one})
    assert mf.showcase() == ("P2", "S2")


def test_showcase_none_without_analysed_battles(tmp_path, monkeypatch):
    _state(tmp_path, monkeypatch, {})
    assert mf.showcase() is None


def test_panel_figure_scaffold_states_the_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(mf, "FIG", tmp_path)
    fig, top, bottom = mf.plain(2.0, "t", "s")
    texts = " ".join(t.get_text() for t in fig.texts)
    assert "not independently validated" in texts and "not a geometric apex" in texts
    assert "time differences are not findings" in texts
    assert 0 < bottom < top < 1
    assert mf.save(fig, "scaffold").exists()
