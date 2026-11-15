"""Frozen car-feed frames (M05 review): detection, and removal of every car channel."""

import numpy as np

from apex.alignment.types import RawLap, TimingAnchors
from apex.corners.descriptors import lap_zone_table
from apex.corners.regions import CornerZone
from apex.corners.telemetry import (
    LapTelemetry,
    drop_samples,
    frozen_frames,
    suspect_samples,
    unreliable_samples,
)


def lap(speed, rpm, gear=None, throttle=None, brake=None):
    t = np.arange(len(speed)) * 0.25
    v = np.asarray(speed, float) / 3.6
    x = np.concatenate([[0.0], np.cumsum(0.5 * (v[1:] + v[:-1]) * 0.25)])
    raw = RawLap(car_t=t, speed_ms=v, pos_t=t, x=x, y=np.zeros_like(x), z=np.zeros_like(x),
                 anchors=TimingAnchors(t[0], np.nan, np.nan, t[-1]))
    n = len(speed)
    return LapTelemetry(raw=raw, throttle_pct=np.full(n, 100.0) if throttle is None else throttle,
                        brake=np.zeros(n, bool) if brake is None else brake,
                        gear=np.full(n, 8) if gear is None else gear, rpm=np.asarray(rpm, float))


def test_two_sample_repeat_is_caught_where_the_m04_rule_is_not():
    # 309, 309 with identical RPM (a 2-sample freeze), then a jump: the run, its first sample
    # and the sample after it are unreliable; the M04 rule (>= 3 or > 2.5 g) misses it
    speed = [300, 303, 306, 309, 309, 315, 318]
    rpm = [10500, 10600, 10700, 10799, 10799, 10950, 11000]
    t = lap(speed, rpm)
    assert not suspect_samples(t).any()
    assert frozen_frames(t).tolist() == [False, False, False, True, True, True, False]
    assert (unreliable_samples(t) == frozen_frames(t)).all()


def test_genuine_repeats_are_not_frozen():
    # equal speed but changing RPM (quantised speed) is a measurement, not a freeze
    t = lap([200, 200, 200, 201], [9000, 9050, 9100, 9150])
    assert not frozen_frames(t).any()
    # a stationary car is never flagged
    s = lap([0, 0, 0], [4000, 4000, 4000])
    assert not frozen_frames(s).any()


def test_drop_samples_removes_every_car_channel_and_keeps_positions():
    brake = np.array([False, False, False, True, True, False, False])
    t = lap([300, 303, 306, 309, 309, 315, 318], [10500, 10600, 10700, 10799, 10799, 10950,
                                                   11000], brake=brake)
    bad = frozen_frames(t)
    r = drop_samples(t, bad)
    assert len(r.car_t) == 4 and not r.brake.any()          # the artefact brake samples go
    assert np.array_equal(r.raw.pos_t, t.raw.pos_t)         # position feed unchanged
    assert r.raw.anchors == t.raw.anchors
    assert np.array_equal(r.speed_kmh, [300, 303, 306, 318])
    assert len(r.rpm) == len(r.gear) == len(r.throttle_pct) == 4


def test_removed_samples_count_as_unknown_not_as_off():
    # braking at 0.5-1.0 s; a frozen pair inside the brake run must not split it into two
    # applications: after removal the bracket spans the removed samples
    speed = [250, 240, 220, 200, 200, 185, 170, 160, 165, 175]
    rpm = [11000, 10800, 10400, 10000, 10000, 9600, 9200, 9000, 9100, 9300]
    brake = np.array([False, True, True, True, False, True, True, False, False, False])
    thr = np.array([100, 0, 0, 0, 0, 0, 0, 10, 60, 100], float)
    t = lap(speed, rpm, brake=brake, throttle=thr)
    st = np.cumsum(np.r_[0, np.full(9, 15.0)])
    z = CornerZone(zone_id=1, start_m=0.0, end_m=135.0, apex_ref_m=105.0, v_min_ref_kmh=160,
                   v_start_ref_kmh=250, v_end_ref_kmh=175, prominence_kmh=90,
                   entry_ref_m=10.0, exit_ref_m=130.0, name="TX")
    bad = frozen_frames(t)
    raw_events = lap_zone_table(t, st, [z]).iloc[0]
    clean = lap_zone_table(drop_samples(t, bad), st[~bad], [z]).iloc[0]
    # raw data: the (frozen) brake-off sample creates a spurious second application
    assert raw_events.brake_on_lo_m == st[4]
    # cleaned: one application, starting where braking really began
    assert clean.brake_on_lo_m == st[0] and clean.brake_on_hi_m == st[1]
