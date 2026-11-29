import datetime as dt

import numpy as np
import pandas as pd
import pytest
from qsynth import knockout_table

from apex.qualifying import (
    KnockoutFormat,
    SegmentRule,
    UnsupportedFormatError,
    compare_classifications,
    duration_to_ms,
    format_ms,
    knockout_format,
    normalize_classification,
    rank_segment,
)
from apex.qualifying.classification import classification_from_fia_transcription

SEGS = ("Q1", "Q2", "Q3")


# ---------------------------------------------------------------- formats (criteria 3, 4)

@pytest.mark.parametrize("n,q1,q2", [(20, 15, 10), (22, 16, 10), (24, 17, 10)])
def test_knockout_advancement_counts(n, q1, q2):
    f = knockout_format(n)
    assert f.segment_names == ("Q1", "Q2", "Q3")
    assert (f.rule("Q1").advance, f.rule("Q2").advance, f.rule("Q3").advance) == (q1, q2, None)


def test_sprint_format_uses_sq_names():
    assert knockout_format(20, sprint=True).segment_names == ("SQ1", "SQ2", "SQ3")


@pytest.mark.parametrize("kwargs", [dict(entrants=18), dict(entrants=21),
                                    dict(entrants=20, season=2005),
                                    dict(entrants=22, season=2016, round_number=1)])
def test_unsupported_formats_are_declared(kwargs):
    with pytest.raises(UnsupportedFormatError):
        knockout_format(**kwargs)


def test_2016_later_rounds_supported():
    assert knockout_format(22, season=2016, round_number=3).rule("Q1").advance == 16


def test_explicit_format_validation():
    with pytest.raises(ValueError):
        KnockoutFormat("bad", 20, (SegmentRule("Q1", 25), SegmentRule("Q2", None)))
    with pytest.raises(ValueError):
        KnockoutFormat("bad", 20, (SegmentRule("Q1", 15), SegmentRule("Q2", 5)))
    f = KnockoutFormat("two-part", 12, (SegmentRule("Q1", 8), SegmentRule("Q2", None)))
    assert f.previous("Q2") == "Q1" and f.previous("Q1") is None


# ---------------------------------------------------------------- exact durations (crit. 11)

@pytest.mark.parametrize("value,ms", [
    ("1:42.526", 102_526), ("1:43.363", 103_363), ("59.999", 59_999), ("2:00.000", 120_000),
    (pd.Timedelta("0 days 00:01:43.364"), 103_364), (dt.timedelta(seconds=103, microseconds=1000),
                                                     103_001),
    (np.timedelta64(103_364, "ms"), 103_364), (103_364, 103_364), (np.int64(5), 5)])
def test_duration_to_ms_exact(value, ms):
    assert duration_to_ms(value) == ms


@pytest.mark.parametrize("value", [None, pd.NaT, "", float("nan"), pd.NA])
def test_duration_missing(value):
    assert duration_to_ms(value) is None


def test_duration_rejects_inexact_inputs():
    with pytest.raises(TypeError):
        duration_to_ms(103.364)
    with pytest.raises(ValueError):
        duration_to_ms(pd.Timedelta(103_364_500, unit="us"))
    with pytest.raises(ValueError):
        duration_to_ms("1:43.36")


def test_one_millisecond_margin_survives_parsing():
    # the 1 ms Baku Q3 gap; binary floats would give 0.0009999999999763531
    assert duration_to_ms("1:43.364") - duration_to_ms("1:43.363") == 1
    assert 103.364 - 103.363 != 0.001


def test_format_ms():
    assert format_ms(102_526) == "1:42.526"
    assert format_ms(59_001) == "59.001"
    assert format_ms(None) == "no time"


# ---------------------------------------------------------------- normalisation

def test_normalize_rejects_duplicates_and_missing_columns():
    q1, q2, q3 = {"A": 1000, "B": 1001}, {}, {}
    t = knockout_table(q1, q2, q3)
    with pytest.raises(ValueError):
        normalize_classification(t.drop(columns="team"), SEGS)
    dup = t.copy()
    dup.loc[1, "position"] = 1
    with pytest.raises(ValueError, match="duplicate official positions"):
        normalize_classification(dup, SEGS)
    dup = t.copy()
    dup.loc[1, "driver_number"] = "1"
    with pytest.raises(ValueError, match="duplicate driver_number"):
        normalize_classification(dup, SEGS)


def test_compare_classifications_reports_every_field_and_disagreements():
    q1 = {"A": 90_000, "B": 90_100}
    a = normalize_classification(knockout_table(q1, {}, {}), SEGS)
    b = a.copy()
    b.loc[b.driver == "B", "Q1_ms"] = 90_101
    c = compare_classifications(a, b, SEGS)
    assert len(c) == 2 * 4
    bad = c[~c.agree]
    assert len(bad) == 1 and bad.iloc[0]["field"] == "Q1_ms"
    assert (bad.iloc[0]["primary"], bad.iloc[0]["reference"]) == (90_100, 90_101)
    missing = compare_classifications(a, a[a.driver == "A"], SEGS)
    assert (~missing.agree).sum() == 2  # position and Q1_ms of the missing car


def test_fia_transcription_set_times_to_utc():
    df = pd.DataFrame({"position": [1, 2], "driver_number": ["63", "16"],
                       "driver": ["RUS", "LEC"], "entrant": ["M", "F"],
                       "q1": ["1:43.615", "1:44.360"], "q1_set_local": ["16:20:37", None],
                       "q2": [None, None], "q3": [None, None]})
    t = classification_from_fia_transcription(df, local_date="2026-09-25",
                                              gmt_offset=pd.Timedelta(4, unit="h"))
    assert t.loc[0, "Q1_set_utc"] == pd.Timestamp("2026-09-25 12:20:37", tz="UTC")
    assert pd.isna(t.loc[1, "Q1_set_utc"])
    assert t.Q1_ms.tolist() == [103_615, 104_360]


# ---------------------------------------------------------------- segment ranking (crit. 2, 7)

def _cls(q1, q2=None, q3=None, **kw):
    return normalize_classification(knockout_table(q1, q2 or {}, q3 or {}, **kw), SEGS)


def test_rank_segment_uses_only_that_segment():
    # B is faster than A in Q1 but slower in Q2; official positions follow Q2 for both.
    t = _cls({"A": 90_100, "B": 90_000, "C": 91_000}, {"A": 89_000, "B": 89_500}, {},
             positions={"A": 1, "B": 2, "C": 3})
    r1 = rank_segment(t, "Q1", ["1", "2", "3"])
    assert r1.driver.tolist() == ["B", "A", "C"]
    assert r1.gap_to_previous_ms.tolist()[1:] == [100, 900]


def test_identical_time_resolved_by_who_set_it_first():
    s = {("Q1", "A"): pd.Timestamp("2030-01-01 12:10", tz="UTC"),
         ("Q1", "B"): pd.Timestamp("2030-01-01 12:05", tz="UTC")}
    t = _cls({"A": 90_000, "B": 90_000, "C": 90_500}, positions={"A": 2, "B": 1, "C": 3},
             set_utc=s)
    r = rank_segment(t, "Q1", ["1", "2", "3"])
    assert r.driver.tolist() == ["B", "A", "C"]
    assert r.tie_resolution.tolist()[:2] == ["set_time", "set_time"]
    assert r.gap_to_previous_ms.tolist()[1] == 0  # never an invented non-zero gap


def test_identical_time_without_set_times_follows_official_order_and_is_flagged():
    t = _cls({"A": 90_000, "B": 90_000}, positions={"A": 2, "B": 1})
    r = rank_segment(t, "Q1", ["1", "2"])
    assert r.driver.tolist() == ["B", "A"]
    assert set(r.tie_resolution) == {"official_order"}
    assert r.tie_group_size.tolist() == [2, 2]


def test_untimed_participants_rank_last_in_official_order():
    t = _cls({"A": 90_000, "B": None, "C": 90_200, "D": None},
             positions={"A": 1, "C": 2, "D": 3, "B": 4})
    r = rank_segment(t, "Q1", ["1", "2", "3", "4"])
    assert r.driver.tolist() == ["A", "C", "D", "B"]
    assert r.timed.tolist() == [True, True, False, False]
    # Q1 (no previous period): B2.4.3(a)(v) does not apply; such drivers are unclassified
    # under B2.4.3(b) and their order is taken from the official classification.
    assert r.tie_resolution.tolist()[2:] == ["no_time_official_order"] * 2


# ---------------------------------------------------------------- B2.4.3(a)(v) no-time order

def _q2_with_three_untimed(positions):
    q1 = {"A": 90_000, "B": 90_100, "C": 90_200, "D": 90_300, "E": 90_400}
    q2 = {"A": 89_000, "B": None, "C": None, "D": None}
    return _cls(q1, q2, positions=positions)


def test_rule_v_orders_by_category_then_previous_period():
    # B (Q1 rank 2) never left the pits; C (rank 3) left but no flying lap; D (rank 4) started
    # a flying lap. Rule (v): D (A), C (B), B (C), regardless of their Q1 order.
    t = _q2_with_three_untimed({"A": 1, "D": 2, "C": 3, "B": 4, "E": 5})
    r = rank_segment(t, "Q2", ["1", "2", "3", "4"],
                     previous_rank={"1": 1, "2": 2, "3": 3, "4": 4},
                     no_time_category={"2": "C", "3": "B", "4": "A"})
    assert r.driver.tolist() == ["A", "D", "C", "B"]
    assert set(r.tie_resolution[1:]) == {"no_time_rule_v"}
    assert r.no_time_category.tolist()[1:] == ["A", "B", "C"]


def test_rule_v_same_category_uses_previous_period_order():
    t = _q2_with_three_untimed({"A": 1, "B": 2, "C": 3, "D": 4, "E": 5})
    r = rank_segment(t, "Q2", ["1", "2", "3", "4"],
                     previous_rank={"1": 1, "2": 2, "3": 3, "4": 4},
                     no_time_category={"2": "C", "3": "C", "4": "C"})
    assert r.driver.tolist() == ["A", "B", "C", "D"]


def test_rule_v_without_categories_falls_back_to_official_order():
    t = _q2_with_three_untimed({"A": 1, "D": 2, "B": 3, "C": 4, "E": 5})
    r = rank_segment(t, "Q2", ["1", "2", "3", "4"],
                     previous_rank={"1": 1, "2": 2, "3": 3, "4": 4},
                     no_time_category={"2": "C"})  # incomplete -> not applied
    assert r.driver.tolist() == ["A", "D", "B", "C"]
    assert set(r.tie_resolution[1:]) == {"no_time_official_order"}


def test_rule_v_rejects_unknown_category():
    t = _q2_with_three_untimed({"A": 1, "B": 2, "C": 3, "D": 4, "E": 5})
    with pytest.raises(ValueError, match="no-time categories"):
        rank_segment(t, "Q2", ["1", "2", "3", "4"], previous_rank={"1": 1},
                     no_time_category={"2": "X"})


def test_single_untimed_driver_is_simply_last():
    t = _cls({"A": 90_000, "B": 90_100}, {"A": 89_000, "B": None})
    r = rank_segment(t, "Q2", ["1", "2"], previous_rank={"1": 1, "2": 2})
    assert r.driver.tolist() == ["A", "B"] and r.tie_resolution.tolist()[1] == "no_time"


def test_rank_segment_rejects_unknown_participants():
    with pytest.raises(KeyError):
        rank_segment(_cls({"A": 90_000}), "Q1", ["99"])


def test_tie_rule_cites_the_regulations_of_the_session_season():
    """Canada 2024 Q3: RUS and VER both 1:12.000; the earlier set time ranks first. The
    provenance must cite that season's article, not the 2026 one; an unchecked season says so."""
    from apex.qualifying.rules import knockout_format

    r24 = knockout_format(20, season=2024).tie_rule
    assert "2024" in r24 and "39.4(a)(iv)" in r24 and "2026" not in r24
    r26 = knockout_format(22, season=2026).tie_rule
    assert "B2.4.3(a)(iv)" in r26
    r19 = knockout_format(20, season=2019).tie_rule
    assert "set the time first" in r19 and "not checked" in r19 and "B2.4.3" not in r19
