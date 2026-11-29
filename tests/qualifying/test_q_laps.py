import pandas as pd
import pytest
from qsynth import T0, empty_matches, lap_frame, lap_rows

from apex.qualifying import (
    assign_segments,
    match_deletions,
    parse_deletion_messages,
    select_counted_lap,
    validity_audit,
)
from apex.qualifying.laps import (
    decode_track_status,
    estimate_session_clock,
    incidents_during,
    parse_incident_messages,
)

GMT = pd.Timedelta(4, unit="h")


def local(ts: pd.Timestamp) -> str:
    return (ts + GMT).strftime("%H:%M:%S")


def _laps():
    # D1 laps: 1 untimed out-lap, then 100.000, 125.000 (cool-down), 99.500, untimed in-lap
    return lap_frame(lap_rows("1", "AAA", "Q1", [None, 100_000, 125_000, 99_500, None], T0))


# ---------------------------------------------------------------- segments and clock

def test_lap_finishing_after_next_segment_boundary_rules():
    starts = {"Q1": T0, "Q2": T0 + pd.Timedelta(25, unit="min")}
    laps = lap_frame(lap_rows("1", "A", None, [100_000] * 2, T0 + pd.Timedelta(17, unit="min"))
                     + lap_rows("1", "A", None, [100_000], T0 + pd.Timedelta(26, unit="min"),
                                first_lap=3)
                     + lap_rows("1", "A", None, [100_000], T0 - pd.Timedelta(5, unit="min"),
                                first_lap=0))
    seg = assign_segments(laps, starts).tolist()
    assert seg == ["Q1", "Q1", "Q2", None]  # lap ending at 20:20 after a 20:00 flag stays Q1


def test_session_clock_from_paired_events():
    origin = pd.Timestamp("2030-06-01 11:47:14.004", tz="UTC")
    status = pd.DataFrame({"session_time": pd.to_timedelta(["00:16:45.991", "00:34:45.988",
                                                            "00:41:45.987", "00:56:46.032"]),
                           "status": ["Started", "Finished", "Started", "Finished"]})
    msgs = pd.DataFrame({"time_utc": [origin + pd.to_timedelta(x).round("1s") for x in
                                      ("00:16:45.991", "00:34:45.988", "00:41:45.987",
                                       "00:56:46.032")],
                         "message": ["GREEN LIGHT - PIT EXIT OPEN", "CHEQUERED FLAG",
                                     "GREEN LIGHT - PIT EXIT OPEN", "CHEQUERED FLAG"]})
    c = estimate_session_clock(status, msgs)
    assert c["n_pairs"] == 4 and c["spread_s"] < 0.1
    assert abs((c["origin_utc"] - origin).total_seconds()) < 0.05
    bad = msgs.copy()
    bad.loc[3, "time_utc"] += pd.Timedelta(10, unit="s")
    with pytest.raises(ValueError, match="disagree"):
        estimate_session_clock(status, bad)
    with pytest.raises(ValueError, match="fewer than two"):
        estimate_session_clock(status.iloc[:1], msgs.iloc[:1])


def test_track_status_decoding():
    assert decode_track_status("125") == "green, yellow, red flag"
    assert decode_track_status("") == "unknown"


# ---------------------------------------------------------------- race-control deletions

def _msg(rows):
    return pd.DataFrame(rows, columns=["time_utc", "message"])


def test_parse_deletion_message_forms():
    laps = _laps()
    inc = laps.loc[1, "start_utc"] + pd.Timedelta(40, unit="s")
    m = parse_deletion_messages(_msg([
        (inc + pd.Timedelta(2, unit="min"),
         f"CAR 1 (AAA) TIME 1:40.000 DELETED - TRACK LIMITS AT TURN 15 LAP 3 {local(inc)}"),
        (inc + pd.Timedelta(2, unit="min"),
         f"CAR 1 (AAA) LAP DELETED - DOUBLE YELLOW AT TURN 3 LAP 6 {local(inc)} (PIT)"),
        (inc + pd.Timedelta(3, unit="min"), "CAR 1 (AAA) TIME 1:40.000 REINSTATED"),
        (inc, "YELLOW IN TRACK SECTOR 5"),
    ]), GMT)
    assert m.action.tolist() == ["deleted", "deleted", "reinstated"]
    assert m.stated_time_ms.tolist()[:1] == [100_000]
    assert m.reason.tolist()[:2] == ["TRACK LIMITS AT TURN 15", "DOUBLE YELLOW AT TURN 3"]
    assert m.rc_lap.tolist()[:2] == [3, 6] and m.pit.tolist()[:2] == [False, True]
    assert m.incident_utc.iloc[0] == inc.floor("s")
    assert pd.isna(m.incident_utc.iloc[2])


def test_incident_clock_across_midnight():
    pub = pd.Timestamp("2030-06-01 20:00:30", tz="UTC")  # 00:00:30 local next day
    m = parse_deletion_messages(_msg([(pub, "CAR 1 (AAA) LAP DELETED - TRACK LIMITS AT TURN 1 "
                                            "LAP 2 23:59:50")]), GMT)
    assert m.incident_utc.iloc[0] == pd.Timestamp("2030-06-01 19:59:50", tz="UTC")


def test_deletions_matched_by_time_not_lap_number():
    laps = _laps()  # provider numbers 1..5; race control numbers each lap one higher
    inc = laps.loc[3, "start_utc"] + pd.Timedelta(30, unit="s")
    d = parse_deletion_messages(_msg([(inc + pd.Timedelta(2, unit="min"),
                                       f"CAR 1 (AAA) TIME 1:39.500 DELETED - TRACK LIMITS AT "
                                       f"TURN 2 LAP 5 {local(inc)}")]), GMT)
    m = match_deletions(d, laps)
    assert m.lap_number.tolist() == [4] and m.rc_lap_offset.tolist() == [1]
    assert m.match_method.tolist() == ["incident_time"] and bool(m.stated_time_agrees.iloc[0])


def test_stated_time_disambiguates_lap_boundary():
    laps = _laps()
    boundary = laps.loc[1, "end_utc"]  # incident printed at the line between laps 2 and 3
    d = parse_deletion_messages(_msg([(boundary + pd.Timedelta(1, unit="min"),
                                       f"CAR 1 (AAA) TIME 1:40.000 DELETED - TRACK LIMITS AT "
                                       f"TURN 20 LAP 3 {local(boundary)}")]), GMT)
    m = match_deletions(d, laps)
    assert m.lap_number.tolist() == [2]


def test_unmatched_deletion_is_reported_not_dropped():
    d = parse_deletion_messages(_msg([(T0 + pd.Timedelta(3, unit="h"),
                                       f"CAR 9 (ZZZ) LAP DELETED - TRACK LIMITS AT TURN 1 LAP 2 "
                                       f"{local(T0 + pd.Timedelta(3, unit="h"))}")]), GMT)
    m = match_deletions(d, _laps())
    assert m.match_method.tolist() == ["unmatched"] and m.lap_number.isna().all()


# ---------------------------------------------------------------- validity audit (crit. 6, 9)

def _matched(laps, lap_no, action="deleted", minutes=0):
    lap = laps[laps.lap_number == lap_no].iloc[0]
    return pd.DataFrame([{"message_utc": lap["end_utc"] + pd.Timedelta(1 + minutes, unit="min"),
                          "driver_number": "1", "action": action, "reason": "TRACK LIMITS",
                          "lap_number": lap_no}])


def test_audit_flags_both_conflict_directions():
    laps = _laps()
    laps.loc[laps.lap_number == 2, "provider_deleted"] = True  # provider only
    a = validity_audit(laps, _matched(laps, 4))                 # race control only
    lap2, lap4 = a[a.lap_number == 2].iloc[0], a[a.lap_number == 4].iloc[0]
    assert not lap2.valid and lap2.validity_conflict and "provider" in lap2.validity_note
    assert not lap4.valid and lap4.validity_conflict and "race control" in lap4.validity_note
    assert a[a.lap_number == 3].iloc[0].valid


def test_reinstatement_overrides_earlier_deletion():
    laps = _laps()
    m = pd.concat([_matched(laps, 4), _matched(laps, 4, "reinstated", minutes=5)])
    a = validity_audit(laps, m)
    lap4 = a[a.lap_number == 4].iloc[0]
    assert lap4.valid and not lap4.rc_deleted and lap4.rc_messages == 2


# ---------------------------------------------------------------- counted-lap selection (5, 8)

def test_selects_the_lap_with_the_official_time():
    a = validity_audit(_laps(), empty_matches())
    s = select_counted_lap(a, "1", "Q1", 99_500, driver="AAA")
    assert s.status == "matched" and s.lap_number == 4 and s.lap_time_ms == 99_500


def test_deleted_faster_lap_is_not_the_classified_lap():
    laps = _laps()
    a = validity_audit(laps, _matched(laps, 4))  # 99.500 deleted; official best is 100.000
    s = select_counted_lap(a, "1", "Q1", 100_000)
    assert s.status == "matched" and s.lap_number == 2


def test_unflagged_faster_lap_is_a_conflict():
    a = validity_audit(_laps(), empty_matches())
    s = select_counted_lap(a, "1", "Q1", 100_000)  # official time ignores the 99.500 lap
    assert s.status == "matched_with_conflict" and s.lap_number == 2
    assert any("faster lap" in n for n in s.notes)


def test_only_lap_with_official_time_is_flagged_deleted():
    laps = _laps()
    a = validity_audit(laps, _matched(laps, 4))
    s = select_counted_lap(a, "1", "Q1", 99_500)
    assert s.status == "matched_with_conflict" and s.lap_number == 4


def test_unmatched_and_missing_official_times():
    a = validity_audit(_laps(), empty_matches())
    assert select_counted_lap(a, "1", "Q1", 98_765).status == "unmatched"
    assert select_counted_lap(a, "1", "Q1", None).status == "no_official_time"
    assert select_counted_lap(a, "1", "Q2", 99_500).status == "unmatched"


def test_ambiguous_identical_laps_resolved_by_official_set_time():
    laps = lap_frame(lap_rows("1", "AAA", "Q1", [100_000, 130_000, 100_000], T0))
    a = validity_audit(laps, empty_matches())
    assert select_counted_lap(a, "1", "Q1", 100_000).status == "ambiguous"
    s = select_counted_lap(a, "1", "Q1", 100_000,
                           official_set_utc=laps.loc[2, "end_utc"].floor("s"))
    assert s.status == "matched" and s.lap_number == 3 and s.set_time_check == "confirmed"


def test_set_time_mismatch_is_a_conflict():
    a = validity_audit(_laps(), empty_matches())
    wrong = a.loc[a.lap_number == 4, "end_utc"].iloc[0] + pd.Timedelta(30, unit="s")
    s = select_counted_lap(a, "1", "Q1", 99_500, official_set_utc=wrong)
    assert s.status == "matched_with_conflict" and s.set_time_check == "mismatch"


def test_inaccurate_flag_is_noted_but_not_a_conflict():
    laps = _laps()
    laps.loc[laps.lap_number == 4, "is_accurate"] = False
    s = select_counted_lap(validity_audit(laps, empty_matches()), "1", "Q1", 99_500)
    assert s.status == "matched" and any("IsAccurate" in n for n in s.notes)


# ---------------------------------------------------------------- conditions (crit. 10)

def test_changing_conditions_do_not_invalidate_a_lap():
    laps = _laps()
    laps.loc[laps.lap_number == 4, "track_status"] = "1256"  # yellow, red flag, VSC on lap
    s = select_counted_lap(validity_audit(laps, empty_matches()), "1", "Q1", 99_500)
    assert s.status == "matched" and s.track_status == "1256"


def test_incident_messages_linked_to_lap():
    laps = _laps()
    lap = laps.loc[3]
    inc = lap["start_utc"] + pd.Timedelta(20, unit="s")
    msgs = _msg([(inc + pd.Timedelta(1, unit="min"),
                  f"INCIDENT INVOLVING CAR 1 (AAA) NOTED - YELLOW FLAG INFRINGEMENT ({local(inc)})"),
                 (inc + pd.Timedelta(5, unit="min"),
                  "FIA STEWARDS: INCIDENT INVOLVING CAR 1 (AAA) REVIEWED NO FURTHER "
                  f"INVESTIGATION - YELLOW FLAG INFRINGEMENT ({local(inc)})"),
                 (inc, f"INCIDENT INVOLVING CARS 7 (BBB) AND 8 (CCC) NOTED ({local(inc)})")])
    p = parse_incident_messages(msgs, GMT)
    assert p.outcome.tolist() == ["noted", "no further investigation", "noted"]
    hit = incidents_during(p, "AAA", lap["start_utc"], lap["end_utc"])
    assert len(hit) == 2
    assert incidents_during(p, "AAA", laps.loc[1, "start_utc"], laps.loc[1, "end_utc"]).empty


def test_car_number_with_a_leading_zero_is_the_same_car():
    """M07 closure review (Codex, 28 Nov 2026): CAR 04 and car 4 are the same car. The
    provider writes 4, so a deletion parsed as 04 matched no lap and was ignored."""
    laps = _laps()
    inc = laps.loc[1, "start_utc"] + pd.Timedelta(40, unit="s")
    m = parse_deletion_messages(_msg([
        (inc + pd.Timedelta(2, unit="min"),
         f"CAR 01 (AAA) TIME 1:40.000 DELETED - TRACK LIMITS AT TURN 15 LAP 3 {local(inc)}")]),
        GMT)
    assert m.driver_number.tolist() == ["1"]
