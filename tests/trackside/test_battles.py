"""Battles stay comparable once their deciding laps are identified (R8)."""
# ruff: noqa: E402
from types import SimpleNamespace

import pandas as pd
import pytest

pytest.importorskip("fastapi")

from conftest import build_session

from apex.comparison.discovery import discover
from apex.qualifying import fastf1_adapter as qualifying
from apex.trackside import battles, inventory

SID = "2025_Synthetic_Grand_Prix"


def prepared(session):
    inv = inventory.build(session, SID)
    models = {lap.lap_id: lap for lap, _ in inventory.lap_models(
        inv, sid=SID, source_ref="ref", research_available=True)}
    return models


def run(session, *, discovery="run", models=None):
    models = models or prepared(session)
    if discovery == "run":
        discovery = discover(session, year=2025, fia_dir=None)
    result, notes = battles.build(SID, session, models, discovery, "ref", season=2025,
                                  round_number=3)
    return {b.code: b for b in result}, notes


def british_like(session):
    """Two drivers at P15 and nobody at P16 shifted away: P15, P15, P16, P17, P18, P19."""
    pos = session.results.Position
    session.results.loc[pos >= 16, "Position"] = pos[pos >= 16] - 1
    return session


# ---------------------------------------------------------------------------- tier 1

def test_discovery_battles_are_comparable_and_provider_reported():
    result, notes = run(build_session())
    assert notes == [] and set(result) == {"A", "B", "C"}
    a = result["A"]
    assert a.derivation == "discovery" and a.segment == "Q3"
    assert a.status in ("limited", "complete") and a.title == "Pole position battle"
    assert a.lap_ids == {"A": f"{SID}:1:8", "B": f"{SID}:2:8"}
    assert a.classification.verification == "provider_reported"
    assert a.classification.ranks == {"A": 1, "B": 2}
    b, c = result["B"], result["C"]
    assert (b.segment, c.segment) == ("Q2", "Q1")
    assert b.lap_ids == {"A": f"{SID}:10:5", "B": f"{SID}:11:5"}
    assert c.lap_ids == {"A": f"{SID}:15:2", "B": f"{SID}:16:2"}


def test_rejected_research_evidence_becomes_a_note_not_a_rejection():
    session = build_session()
    session.laps.loc[(session.laps.DriverNumber == "1") & (session.laps.LapNumber == 8),
                     "Deleted"] = True
    result, _ = run(session)
    a = result["A"]
    assert a.status == "limited" and a.lap_ids["A"] == f"{SID}:1:8"
    codes = {r.code for r in a.reasons}
    assert "deciding_lap_deleted" in codes
    assert all(len(r.message) < 90 and "FIA" not in r.message.replace("FIA document", "")
               for r in a.reasons)
    assert result["B"].status == "limited"


def test_an_unverified_provider_classification_no_longer_rejects():
    session = build_session()
    session._apex_results_derived = True
    result, _ = run(session)
    assert result["A"].status == "limited" and result["A"].lap_ids["A"]
    assert "classification_derived" in {r.code for r in result["A"].reasons}
    assert result["A"].classification.verification == "provider_reported"
    session._apex_results_derived = None
    result, _ = run(session)
    assert "classification_origin_unknown" in {r.code for r in result["A"].reasons}


def test_an_fia_verified_battle_keeps_its_verification():
    session = build_session()
    discovery = discover(session, year=2025, fia_dir=None)
    discovery.fia = SimpleNamespace(
        status="agree", source=SimpleNamespace(url="https://example.test/fia.pdf"),
        summary={"document": "doc", "fields_compared": 3, "disagreements": 0,
                 "boundary_checks": 3, "boundary_disagreements": 0})
    result, _ = run(session, discovery=discovery)
    a = result["A"]
    assert a.classification.verification == "fia_verified"
    assert a.classification.source_ref == "https://example.test/fia.pdf"
    assert "fia_unverified" not in {r.code for r in a.reasons}


def test_an_unidentified_deciding_lap_is_rejected_with_one_sentence():
    session = build_session()
    session.laps = session.laps[~((session.laps.DriverNumber == "2")
                                  & (session.laps.LapNumber == 8))]
    result, _ = run(session)
    a = result["A"]
    assert a.status == "rejected" and a.derivation == "discovery"
    assert [r.message for r in a.reasons] == ["No provider lap carries DAB's official Q3 time."]
    assert a.lap_ids == {"A": f"{SID}:1:8", "B": None}
    assert result["B"].status == "limited"


def test_a_battle_driver_without_an_official_time_is_rejected():
    session = build_session()
    # Only one driver sets a Q3 time, so Q3 rank 2 is a driver without a time.
    session.results.loc[session.results.DriverNumber.isin([str(n) for n in range(2, 11)]),
                        "Q3"] = pd.NaT
    result, _ = run(session)
    a = result["A"]
    assert a.status == "rejected"
    assert [r.message for r in a.reasons] == ["A battle driver set no official Q3 time."]
    assert result["B"].status == "limited"

# ---------------------------------------------------------------------------- tier 2

def test_duplicate_positions_stop_discovery_but_not_the_battles():
    session = british_like(build_session())
    with pytest.raises(ValueError, match=r"duplicate official positions: \[15\]"):
        discover(session, year=2025, fia_dir=None)
    result, _ = run(session, discovery=None)
    a, b, c = result["A"], result["B"], result["C"]
    for battle in (a, b):
        assert battle.derivation == "provider_fallback" and battle.status == "limited"
        assert battle.classification.verification == "provider_reported"
    assert a.lap_ids == {"A": f"{SID}:1:8", "B": f"{SID}:2:8"}
    assert a.classification.ranks == {"A": 1, "B": 2}
    assert b.lap_ids == {"A": f"{SID}:10:5", "B": f"{SID}:11:5"}
    assert b.classification.ranks == {"A": 10, "B": 11} and b.segment == "Q2"
    assert c.status == "rejected" and c.derivation == "provider_fallback"
    assert [r.message for r in c.reasons] == ["Provider classification lists two drivers at P15."]
    # membership of the advancing set is ambiguous, so neither deciding lap is chosen
    assert c.lap_ids == {"A": None, "B": None}


def test_a_duplicate_is_never_resolved_by_time_order():
    session = british_like(build_session())
    drivers = session.results[session.results.Position == 15].DriverNumber.tolist()
    assert len(drivers) == 2
    result, _ = run(session, discovery=None)
    assert result["C"].status == "rejected" and result["C"].lap_ids["A"] is None


def test_a_missing_boundary_position_is_rejected_and_not_invented():
    session = build_session()
    session.results.loc[session.results.Position == 10, "Position"] = float("nan")
    result, _ = run(session, discovery=None)
    b = result["B"]
    assert b.status == "rejected"
    assert [r.message for r in b.reasons] == ["Provider classification has no driver at P10."]
    assert result["A"].status == "limited"


def test_fallback_laps_must_match_the_official_time_exactly_once():
    session = build_session()
    session.laps = session.laps[~((session.laps.DriverNumber == "1")
                                  & (session.laps.LapNumber == 8))]
    result, _ = run(session, discovery=None)
    assert result["A"].status == "rejected"
    assert result["A"].reasons[0].message == "No provider lap matches DAA's official Q3 time."
    session = build_session()
    again = session.laps[(session.laps.DriverNumber == "1") & (session.laps.LapNumber == 8)].copy()
    again["LapNumber"] = 10.0
    session.laps = pd.concat([session.laps, again], ignore_index=True)
    result, _ = run(session, discovery=None)
    assert result["A"].status == "rejected"
    assert result["A"].reasons[0].message == "Several provider laps match DAA's official Q3 time."


def test_the_lap_is_searched_in_the_battle_segment_when_segments_are_known():
    session = build_session()
    mine = session.laps[(session.laps.DriverNumber == "1") & (session.laps.LapNumber == 8)].copy()
    other = mine.copy()                       # same time, but in Q1: must not make it ambiguous
    other["LapNumber"] = 20.0
    other["Time"] = pd.Timedelta(786, unit="s")
    other["LapStartTime"] = pd.Timedelta(700, unit="s")
    session.laps = pd.concat([session.laps, other], ignore_index=True)
    result, _ = run(session, discovery=None)
    assert result["A"].status == "limited" and result["A"].lap_ids["A"] == f"{SID}:1:8"


def test_a_driver_without_an_official_segment_time_is_rejected():
    session = build_session()
    session.results.loc[session.results.DriverNumber == "2", "Q3"] = pd.NaT
    result, _ = run(session, discovery=None)
    assert result["A"].status == "rejected"
    assert result["A"].reasons[0].message == "DAB has no official Q3 time."


def test_fallback_works_when_the_segments_are_not_recorded(monkeypatch):
    monkeypatch.setattr(qualifying, "laps_from_session",
                        lambda s: (_ for _ in ()).throw(ValueError("clock")))
    result, _ = run(build_session(), discovery=None)
    assert result["A"].status == "limited" and result["A"].lap_ids["B"] == f"{SID}:2:8"


def test_an_unsupported_field_size_still_gives_the_pole_battle():
    session = build_session()
    session.results = session.results[session.results.Position <= 18]
    result, _ = run(session, discovery=None)
    assert result["A"].status == "limited" and result["A"].lap_ids["A"] == f"{SID}:1:8"
    for code in ("B", "C"):
        assert result[code].status == "rejected"
        assert result[code].reasons[0].message == (
            "Qualifying format is not recognised for 18 entrants.")


def test_fallback_notes_carry_the_deciding_laps_own_notes():
    session = build_session()
    session.laps.loc[(session.laps.DriverNumber == "1") & (session.laps.LapNumber == 8),
                     "Deleted"] = True
    result, _ = run(session, discovery=None)
    a = result["A"]
    assert a.status == "limited" and a.lap_ids["A"] == f"{SID}:1:8"
    assert "DAA lap 8: Deleted lap" in [r.message for r in a.reasons]
    assert a.reasons[0].code == "provider_classification"
    assert a.reasons[0].message == "Built from provider classification and segment times."


def test_a_session_without_a_classification_has_no_battles_and_a_note():
    session = build_session()
    session.results = session.results.drop(columns=["Position"])
    result, notes = run(session, discovery=None)
    assert result == {} and [n.code for n in notes] == ["battles_unavailable"]


def test_battle_helpers_never_leave_research_terms_in_messages():
    session = british_like(build_session())
    result, _ = run(session, discovery=None)
    forbidden = ("eligib", "M09", "evidence gate", "publication", "invalid")
    for battle in result.values():
        for reason in battle.reasons:
            assert not any(word in reason.message for word in forbidden)
    first, _ = run(build_session())
    for battle in first.values():
        for reason in battle.reasons:
            assert not any(word in reason.message for word in forbidden), reason


# ------------------------------------------- tier 2 follows the research battle definition

def set_q2(session, number, ms):
    """Change a driver's official Q2 time and the lap that set it."""
    session.results.loc[session.results.DriverNumber == number, "Q2"] = pd.Timedelta(ms, unit="ms")
    rows = (session.laps.DriverNumber == number) & (session.laps.LapNumber == 5)
    session.laps.loc[rows, "LapTime"] = pd.Timedelta(ms, unit="ms")


def test_the_advancing_driver_is_the_slowest_segment_time_not_the_final_p10():
    session = build_session()
    set_q2(session, "9", 88_900)           # P9 now has the slowest Q2 time of those advancing
    set_q2(session, "10", 88_800)          # P10 is faster than P9 in Q2
    result, _ = run(session, discovery=None)
    b = result["B"]
    assert b.status == "limited" and b.segment == "Q2"
    assert b.lap_ids == {"A": f"{SID}:9:5", "B": f"{SID}:11:5"}
    assert b.classification.ranks == {"A": 10, "B": 11}
    assert b.reasons[0].message == "Built from provider classification and segment times."


def test_the_eliminated_driver_is_the_fastest_segment_time_not_the_final_p11():
    session = build_session()
    set_q2(session, "11", 89_300)
    set_q2(session, "12", 88_950)          # P12 set the fastest Q2 time of the eliminated
    result, _ = run(session, discovery=None)
    assert result["B"].lap_ids == {"A": f"{SID}:10:5", "B": f"{SID}:12:5"}


def test_the_q1_boundary_uses_q1_times_over_all_entrants():
    session = build_session()
    for number, ms in (("14", 91_900), ("15", 91_800)):    # P14 slowest advancing in Q1
        session.results.loc[session.results.DriverNumber == number, "Q1"] = pd.Timedelta(
            ms, unit="ms")
        rows = (session.laps.DriverNumber == number) & (session.laps.LapNumber == 2)
        session.laps.loc[rows, "LapTime"] = pd.Timedelta(ms, unit="ms")
    result, _ = run(session, discovery=None)
    c = result["C"]
    assert c.status == "limited" and c.segment == "Q1"
    assert c.lap_ids == {"A": f"{SID}:14:2", "B": f"{SID}:16:2"}
    assert c.classification.ranks == {"A": 15, "B": 16}


@pytest.mark.parametrize("fast,slow", [("9", "10"), ("11", "12")])
def test_an_exact_tie_for_the_boundary_time_is_rejected(fast, slow):
    session = build_session()
    low = session.results.loc[session.results.DriverNumber == fast, "Q2"].iloc[0]
    session.results.loc[session.results.DriverNumber == slow, "Q2"] = low
    result, _ = run(session, discovery=None)
    word = "slowest" if fast == "9" else "fastest"
    assert result["B"].status == "rejected"
    assert [r.message for r in result["B"].reasons] == [
        f"Two drivers tie for the {word} official Q2 time."]
    assert result["A"].status == "limited"


def test_a_duplicate_inside_the_advancing_set_makes_membership_ambiguous():
    session = build_session()
    session.results.loc[session.results.DriverNumber == "5", "Position"] = 4.0
    result, _ = run(session, discovery=None)
    for code in ("B", "C"):
        assert result[code].status == "rejected"
        assert [r.message for r in result[code].reasons] == [
            "Provider classification lists two drivers at P4."]
        assert result[code].lap_ids == {"A": None, "B": None}
    assert result["A"].status == "limited"


def test_a_missing_position_inside_the_advancing_set_is_rejected():
    session = build_session()
    session.results.loc[session.results.DriverNumber == "3", "Position"] = float("nan")
    result, _ = run(session, discovery=None)
    assert [r.message for r in result["B"].reasons] == [
        "Provider classification has no driver at P3."]


def test_a_duplicate_among_the_eliminated_does_not_change_membership():
    session = build_session()
    session.results.loc[session.results.DriverNumber == "14", "Position"] = 15.0   # P15 twice
    result, _ = run(session, discovery=None)
    assert result["B"].status == "limited"      # eliminated in Q2 are still positions 11..15
    assert result["C"].status == "rejected"     # P15 is the Q1 boundary: advancing set unclear


def test_a_boundary_driver_without_a_segment_time_is_rejected():
    session = build_session()
    session.results.loc[session.results.DriverNumber == "3", "Q2"] = pd.NaT
    result, _ = run(session, discovery=None)
    assert [r.message for r in result["B"].reasons] == ["DAC has no official Q2 time."]
    session = build_session()
    session.results.loc[session.results.Position > 10, "Q2"] = pd.NaT
    result, _ = run(session, discovery=None)
    assert [r.message for r in result["B"].reasons] == [
        "No eliminated driver has an official Q2 time."]