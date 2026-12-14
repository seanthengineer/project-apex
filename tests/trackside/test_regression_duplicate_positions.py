"""2023 British Grand Prix qualifying: research discovery fails on `duplicate official
positions: [15]`, yet Trackside must still list drivers and laps, compare freely and offer
every battle that does not touch P15 (R5, R7, R8, R9).

The synthetic regression needs no data. The real-session regression reads the FastF1 cache of
the qualifying session and is skipped where it is absent; it never downloads anything."""
# ruff: noqa: E402
import os
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from conftest import build_session

from apex.comparison.discovery import discover
from apex.trackside import acquire, models as m
from apex.trackside.config import Config
from apex.trackside.provider import Loaded
from apex.trackside.science import Prepared
from apex.trackside.storage import Store

HERE = Path(__file__).resolve()
SESSION_PATH = "2023/2023-07-09_British_Grand_Prix/2023-07-08_Qualifying/car_data.ff1pkl"


def cache_root():
    candidates = [os.getenv("TRACKSIDE_ACQUISITION_CACHE"),
                  HERE.parents[2] / "outputs/tmp/trackside-runtime/fastf1/cache",
                  HERE.parents[5] / "outputs/tmp/trackside-runtime/fastf1/cache"]
    for candidate in candidates:
        if candidate and (Path(candidate) / SESSION_PATH).is_file():
            return Path(candidate)
    return None


def prepare(session, tmp_path, *, sid, event, season, round_number, location):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    summary = m.SessionSummary(session_id=sid, season=season, event=event, round=round_number,
                               circuit_label=location, availability="ready", modes=[])
    return Prepared(Loaded(session, summary, "rev-1", {}, None), config, lambda *a, **k: None,
                    Store(config.storage))


def check_battles(details, sid, expected):
    battles = {b.code: b for b in details.battles}
    for code in ("A", "B"):
        assert battles[code].derivation == "provider_fallback"
        assert battles[code].status == "limited"
        assert battles[code].classification.verification == "provider_reported"
    assert battles["A"].lap_ids == expected["A"] and battles["B"].lap_ids == expected["B"]
    assert battles["C"].status == "rejected"
    assert [r.message for r in battles["C"].reasons] == [
        "Provider classification lists two drivers at P15."]
    assert battles["C"].lap_ids["A"] is None


def test_synthetic_duplicate_position_session(tmp_path):
    session = build_session(car_samples=True)
    pos = session.results.Position
    session.results.loc[pos >= 16, "Position"] = pos[pos >= 16] - 1      # two drivers at P15
    with pytest.raises(ValueError, match=r"duplicate official positions: \[15\]"):
        discover(session, year=2025, fia_dir=None)
    sid = "2025_Synthetic_Grand_Prix"
    prepared = prepare(session, tmp_path, sid=sid, event="Synthetic Grand Prix", season=2025,
                       round_number=3, location="Syntheticville")
    details = prepared.details
    assert len(details.drivers) == 20 and len(details.laps) == len(session.laps)
    assert all(lap.selectable for lap in details.laps)               # car samples everywhere
    assert details.session.modes == ["official", "free"]
    assert details.session.availability == "limited"
    assert [r.code for r in details.session.reasons] == ["battles_from_provider"]
    check_battles(details, sid, {"A": {"A": f"{sid}:1:8", "B": f"{sid}:2:8"},
                                 "B": {"A": f"{sid}:10:5", "B": f"{sid}:11:5"}})
    comp = prepared.comparison(m.Selection(mode="free", lap_a=f"{sid}:1:8", lap_b=f"{sid}:2:8"))
    frames, reasons = prepared.basic(comp, lambda *a, **k: None)
    assert reasons == [] and all(len(frame) for frame in frames.values())
    assert prepared.comparison(m.Selection(mode="official", battle="B")).status == "limited"
    rejected = prepared.comparison(m.Selection(mode="official", battle="C"))
    assert rejected.status == "rejected" and rejected.roles == {"A": None, "B": None}
    assert rejected.reasons[0].message == "Provider classification lists two drivers at P15."


@pytest.mark.skipif(cache_root() is None, reason="2023 British Grand Prix cache not present")
def test_real_2023_british_grand_prix_qualifying(tmp_path):
    import fastf1

    root = cache_root()
    try:
        session = acquire.open_session(2023, "British Grand Prix", cache_dir=root, offline=True)
    finally:
        fastf1.Cache.offline_mode(False)
    with pytest.raises(ValueError, match=r"duplicate official positions: \[15\]"):
        discover(session, year=2023, fia_dir=None)
    sid = "2023_British_Grand_Prix"
    prepared = prepare(session, tmp_path, sid=sid, event="British Grand Prix", season=2023,
                       round_number=10, location="Silverstone")
    details = prepared.details
    assert len(details.drivers) == 20
    assert {d.code for d in details.drivers} >= {"VER", "NOR", "PIA", "BOT", "PER", "MAG"}
    assert len(details.laps) == len(session.laps) == 386
    assert sum(lap.selectable for lap in details.laps) == 386
    assert details.session.modes == ["official", "free"]
    check_battles(details, sid, {"A": {"A": f"{sid}:1:25", "B": f"{sid}:4:25"},
                                 # B: RUS (P6, slowest Q2 time of the ten advancing) vs HUL (P11, fastest eliminated)
                                 "B": {"A": f"{sid}:63:15", "B": f"{sid}:27:16"}})
    comp = prepared.comparison(m.Selection(mode="free", lap_a=f"{sid}:1:25",
                                           lap_b=f"{sid}:4:25"))
    assert {k: v.value_ms for k, v in comp.durations.items()} == {"A": 86_720, "B": 86_961}
    assert comp.timing_delta.lap_ms == 86_720 - 86_961 and comp.elapsed_end_ms == 86_961
    frames, reasons = prepared.basic(comp, lambda *a, **k: None)
    assert reasons == [] and set(frames) == {"A", "B"}
    assert all(len(frame) > 300 and (~frame.removed).sum() > 300 for frame in frames.values())
    official = prepared.comparison(m.Selection(mode="official", battle="A"))
    assert official.status == "limited" and official.roles["A"].lap_id == f"{sid}:1:25"
