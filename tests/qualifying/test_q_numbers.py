"""Canonical race numbers end to end (M07 final corrections): ingestion, deletions,
reinstatements, ties, the FIA sheet and final serialisation. "04" is car 4; "10" stays 10."""
import json

import pandas as pd
import pytest
from qsynth import T0, lap_frame, lap_rows

from apex.qualifying import (
    match_deletions,
    normalize_classification,
    parse_deletion_messages,
    select_counted_lap,
    validity_audit,
)
from apex.qualifying.classification import rank_segment
from apex.qualifying.fia_document import parse_classification
from apex.qualifying.numbers import car_number

GMT = pd.Timedelta(4, unit="h")


def _local(ts):
    return (ts + GMT).strftime("%H:%M:%S")


@pytest.mark.parametrize("raw, canon", [("04", "4"), ("07", "7"), ("10", "10"), (" 4 ", "4"),
                                        (4, "4"), ("4.0", "4"), (44, "44"), ("A1", "A1")])
def test_car_number_is_the_official_number(raw, canon):
    assert car_number(raw) == canon


def _car4():
    # car 4: out-lap, 100.000, cool-down, 99.500 (the official time), in-lap
    return lap_frame(lap_rows("4", "NOR", "Q1", [None, 100_000, 125_000, 99_500, None], T0))


def test_leading_zero_deletion_and_reinstatement_reach_the_same_car():
    laps = _car4()
    best = laps[laps.lap_time_ms == 99_500].iloc[0]
    inc = best.start_utc + pd.Timedelta(30, unit="s")
    msgs = pd.DataFrame([
        (inc + pd.Timedelta(60, unit="s"),
         f"CAR 04 (NOR) TIME 1:39.500 DELETED - TRACK LIMITS AT TURN 4 LAP 4 {_local(inc)}"),
        (inc + pd.Timedelta(300, unit="s"), "CAR 04 (NOR) TIME 1:39.500 REINSTATED")],
        columns=["time_utc", "message"])
    parsed = parse_deletion_messages(msgs, GMT)
    assert parsed.driver_number.tolist() == ["4", "4"]
    assert parsed.driver_number_raw.tolist() == ["04", "04"]          # provenance kept
    matched = match_deletions(parsed, laps)
    assert matched.lap_number.tolist() == [int(best.lap_number)] * 2   # lap numbers untouched
    audit = validity_audit(laps, matched)
    assert bool(audit.loc[audit.lap_number == best.lap_number, "valid"].iloc[0])  # reinstated
    sel = select_counted_lap(audit, "04", "Q1", 99_500, driver="NOR")
    assert sel.status == "matched" and sel.driver_number == "4"
    assert sel.lap_number == int(best.lap_number)


def test_deletion_without_reinstatement_still_deletes_car_4():
    laps = _car4()
    best = laps[laps.lap_time_ms == 99_500].iloc[0]
    inc = best.start_utc + pd.Timedelta(30, unit="s")
    msgs = pd.DataFrame([(inc + pd.Timedelta(60, unit="s"),
                          f"CAR 04 (NOR) TIME 1:39.500 DELETED - TRACK LIMITS AT TURN 4 LAP 4 "
                          f"{_local(inc)}")], columns=["time_utc", "message"])
    audit = validity_audit(laps, match_deletions(parse_deletion_messages(msgs, GMT), laps))
    assert not bool(audit.loc[audit.lap_number == best.lap_number, "valid"].iloc[0])


def test_identical_times_are_ranked_by_set_time_on_canonical_numbers():
    df = pd.DataFrame({"driver": ["NOR", "PIA"], "driver_number": ["04", "81"],
                       "team": ["M", "M"], "position": [1, 2], "Q3_ms": [72_000, 72_000]})
    cls = normalize_classification(df, ("Q3",))
    assert cls.driver_number.tolist() == ["4", "81"]
    rk = rank_segment(cls, "Q3", ["4", "81"],
                      set_times={"81": T0, "4": T0 + pd.Timedelta(5, unit="s")})
    assert rk.driver_number.tolist() == ["81", "4"]       # PIA set it first
    assert set(rk.tie_resolution) == {"set_time"}


def test_fia_sheet_number_with_a_leading_zero():
    sheet = ("NO DRIVER NAT ENTRANT Q1 LAPS % TIME Q2 LAPS TIME Q3 LAPS TIME\n"
             "1 04 Lando NORRIS Team 1:30.000 5 100.000 15:10:00\n"
             "2 10 Pierre GASLY Team 1:30.100 5 100.111 15:11:00\n"
             "POLE POSITION LAP\n")
    p = parse_classification(sheet)
    assert p.driver_number.tolist() == ["4", "10"]
    assert p.driver_number_raw.tolist() == ["04", "10"]


def test_serialised_battle_carries_the_official_number():
    """The battle shell built from a classification read with '04' serialises car 4."""
    from apex.comparison.engine import _battle_shell
    from apex.qualifying.battles import Battle
    from apex.qualifying.laps import LapSelection

    cls = normalize_classification(pd.DataFrame({
        "driver": ["NOR", "GAS"], "driver_number": ["04", "10"], "team": ["M", "A"],
        "position": [1, 2], "Q3_ms": [72_000, 72_100]}), ("Q3",))
    n_a, n_b = cls.driver_number.tolist()
    sel = LapSelection(driver="NOR", driver_number=n_a, segment="Q3", official_ms=72_000,
                       status="matched", lap_number=7)
    b = Battle(battle_id="2030-Test-Q:A", category="A", title="Pole", segment="Q3",
               primary=True, definition="Q3 1 vs 2", status="confirmed", driver_a="NOR",
               driver_b="GAS", number_a=n_a, number_b=n_b, team_a="M", team_b="A",
               rank_a=1, rank_b=2, time_a_ms=72_000, time_b_ms=72_100, delta_t_ms=-100,
               margin_ms=100, lap_a=sel, lap_b=None)
    d = _battle_shell(b, []).to_dict()
    text = json.dumps(d, default=str)
    assert d["drivers"]["A"]["number"] == "4" and d["drivers"]["B"]["number"] == "10"
    assert '"04"' not in text
    assert d["drivers"]["A"]["lap_number"] == 7            # the lap number is untouched
