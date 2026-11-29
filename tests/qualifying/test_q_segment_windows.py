"""Segment windows from the session-status feed, including red-flag interruptions (M07).

The M03 rule (exactly one 'Started' per segment) stays the default. The opt-in M07 rule
accepts a segment that is suspended by 'Aborted' and resumed by the next 'Started', but only
when the whole status sequence is well formed.
"""

import pandas as pd
import pytest

from apex.qualifying.laps import SegmentSequenceError, segment_windows

SEGS = ("Q1", "Q2", "Q3")


def status(*events):
    """(seconds, status) pairs -> normalised status frame."""
    return pd.DataFrame({"session_time": [pd.Timedelta(s, unit="s") for s, _ in events],
                         "status": [e for _, e in events]})


CLEAN = status((0, "Inactive"), (100, "Started"), (1200, "Finished"), (1500, "Inactive"),
               (1600, "Started"), (2500, "Finished"), (2800, "Inactive"), (2900, "Started"),
               (3600, "Finished"), (3700, "Finalised"), (3800, "Ends"))
# Suzuka 2025 Q pattern: Q2 red-flagged and restarted.
RED_Q2 = status((0, "Inactive"), (100, "Started"), (1200, "Finished"), (1500, "Inactive"),
                (1600, "Started"), (1900, "Aborted"), (2000, "Inactive"), (2300, "Started"),
                (2900, "Finished"), (3100, "Inactive"), (3200, "Started"), (3900, "Finished"),
                (4000, "Finalised"), (4100, "Ends"))


def test_clean_session_windows():
    w = segment_windows(CLEAN, SEGS)
    assert [x.segment for x in w] == list(SEGS)
    assert [x.start.total_seconds() for x in w] == [100, 1600, 2900]
    assert [x.end.total_seconds() for x in w] == [1200, 2500, 3600]
    assert all(x.restarts == 0 and not x.interrupted for x in w)


def test_m03_default_rejects_an_interrupted_session():
    with pytest.raises(SegmentSequenceError, match="interrupted"):
        segment_windows(RED_Q2, SEGS)


def test_interruption_rule_keeps_the_restart_inside_the_same_segment():
    w = segment_windows(RED_Q2, SEGS, allow_interruptions=True)
    q1, q2, q3 = w
    assert q2.start.total_seconds() == 1600          # first Started of Q2, not the restart
    assert q2.end.total_seconds() == 2900
    assert q2.restarts == 1 and q2.interrupted
    assert [s.total_seconds() for s in q2.suspended] == [1900]
    assert q3.start.total_seconds() == 3200 and not q3.interrupted
    assert not q1.interrupted


def test_two_interruptions_in_different_segments():
    s = status((100, "Started"), (300, "Aborted"), (400, "Started"), (1200, "Finished"),
               (1600, "Started"), (2500, "Finished"), (2900, "Started"), (3000, "Aborted"),
               (3100, "Started"), (3600, "Finished"))
    w = segment_windows(s, SEGS, allow_interruptions=True)
    assert [x.restarts for x in w] == [1, 0, 1]
    assert [x.start.total_seconds() for x in w] == [100, 1600, 2900]


@pytest.mark.parametrize("events, msg", [
    # segment ends while still suspended (no restart before the chequered flag)
    (((100, "Started"), (300, "Aborted"), (1200, "Finished"), (1600, "Started"),
      (2500, "Finished"), (2900, "Started"), (3600, "Finished")), "suspended"),
    # a fourth segment
    (((100, "Started"), (1200, "Finished"), (1600, "Started"), (2500, "Finished"),
      (2900, "Started"), (3600, "Finished"), (3700, "Started"), (3800, "Finished")), "segment"),
    # only two segments
    (((100, "Started"), (1200, "Finished"), (1600, "Started"), (2500, "Finished")), "2 of 3"),
    # Started twice without an Aborted in between
    (((100, "Started"), (200, "Started"), (1200, "Finished"), (1600, "Started"),
      (2500, "Finished"), (2900, "Started"), (3600, "Finished")), "Started"),
    # session ends while suspended
    (((100, "Started"), (1200, "Finished"), (1600, "Started"), (2500, "Finished"),
      (2900, "Started"), (3000, "Aborted")), "suspended"),
])
def test_malformed_sequences_are_rejected(events, msg):
    with pytest.raises(SegmentSequenceError, match=msg):
        segment_windows(status(*events), SEGS, allow_interruptions=True)


def test_events_out_of_time_order_are_rejected():
    s = status((100, "Started"), (50, "Finished"), (1600, "Started"), (2500, "Finished"),
               (2900, "Started"), (3600, "Finished"))
    with pytest.raises(SegmentSequenceError, match="order"):
        segment_windows(s, SEGS, allow_interruptions=True)


def test_suspension_intervals_carry_their_restart_times():
    """Codex cycle 2, finding 1: a lap wholly inside a suspension must be detectable, so each
    'Aborted' is paired with the 'Started' that resumed the segment."""
    w = segment_windows(RED_Q2, SEGS, allow_interruptions=True)[1]
    assert [(a.total_seconds(), b.total_seconds()) for a, b in w.suspensions] == [(1900, 2300)]
    assert segment_windows(CLEAN, SEGS)[1].suspensions == ()
