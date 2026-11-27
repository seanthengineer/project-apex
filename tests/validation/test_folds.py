"""LOTO fold construction: seed-lap rule and fold sanity check (M06 continuation; defect found
at 2026 Australian GP Q, where one fold's seed lap had a 2.4 % longer raw path and the
reference refit diverged to 6.9x the lap length)."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

import apex.validation.harness as h
from apex.alignment.geometry import ReferenceLine
from apex.alignment.method_e import LineStations, MethodEConfig
from apex.alignment.synthetic import SimOptions, figure_eight_circuit, simulate_lap


@pytest.fixture(scope="module")
def laps():
    ref, kappa = figure_eight_circuit()
    out = [simulate_lap(ref, kappa, SimOptions(noise_free=True), seed=s)[0] for s in range(6)]
    bad = replace(out[0], x=out[0].x * 1.10, y=out[0].y * 1.10)    # path 10 % too long
    return [bad] + out[1:]


def _pool(raws, teams):
    pool = {(f"D{i}", 1): SimpleNamespace(raw=r) for i, r in enumerate(raws)}
    team_of = {k: t for k, t in zip(pool, teams)}
    return pool, team_of


def _stub(seen):
    def build(raws, cfg):
        seen.append(raws[0])
        r = ReferenceLine(np.column_stack([raws[0].x, raws[0].y]))
        return r, LineStations(1.0, 2.0, r.length)
    return build


def test_fold_seed_skips_a_lap_with_an_inconsistent_path(laps, monkeypatch):
    seen = []
    monkeypatch.setattr(h, "build_session_reference", _stub(seen))
    pool, team_of = _pool(laps, ["A", "B", "B", "C", "C", "A"])
    h.build_folds(pool, team_of, ["B", "C"], MethodEConfig(), log=lambda *_: None)
    assert all(s is not laps[0] for s in seen)          # the corrupted lap never seeds a fold
    assert seen[0] is laps[3] and seen[1] is laps[1]    # first consistent lap in pool order


def test_seed_unchanged_when_the_first_lap_is_consistent(laps, monkeypatch):
    seen = []
    monkeypatch.setattr(h, "build_session_reference", _stub(seen))
    pool, team_of = _pool(laps[1:4], ["A", "B", "C"])
    h.build_folds(pool, team_of, ["B", "C"], MethodEConfig(), log=lambda *_: None)
    assert seen[0] is laps[1] and seen[1] is laps[1]    # historical behaviour preserved


def test_held_out_team_cannot_influence_its_own_fold_seed(laps, monkeypatch):
    """Codex R0 review, finding 8: the seed median must be computed WITHOUT the held-out team.
    Non-A path lengths: B1 +1.2 %, the rest exact -> fold median 1.0 -> B1 is not a valid seed.
    Team A's long laps (+3 %) would lift a full-pool median to +1.2 % and admit B1."""
    base = laps[1]
    sc = lambda f: replace(base, x=base.x * f, y=base.y * f)  # noqa: E731
    raws = [sc(1.012), sc(1.0), sc(1.0), sc(1.0), sc(1.03), sc(1.03), sc(1.03)]
    pool, team_of = _pool(raws, ["B", "B", "C", "C", "A", "A", "A"])
    seen = []
    monkeypatch.setattr(h, "build_session_reference", _stub(seen))
    h.build_folds(pool, team_of, ["A"], MethodEConfig(), log=lambda *_: None)
    assert seen[0] is raws[1]


def test_fold_with_divergent_reference_length_is_rejected(laps, monkeypatch):
    def build(raws, cfg):
        length = 35948.6 if len(raws) == 2 else 5242.2  # one fold diverges
        return SimpleNamespace(length=length), LineStations(1.0, 2.0, length)
    monkeypatch.setattr(h, "build_session_reference", build)
    pool, team_of = _pool(laps[:4], ["A", "A", "B", "C"])
    with pytest.raises(h.FoldError):
        h.build_folds(pool, team_of, ["A", "B", "C"], MethodEConfig(), log=lambda *_: None)
