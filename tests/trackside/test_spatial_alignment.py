"""Per-role alignment tiers (R13): research, approximate, speed_scaled, unavailable."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from synthetic_laps import lap_set, make_lap, no_markers, store_of

from apex.alignment.method_e import LineStations, StationTrack
from apex.alignment.types import TimingAnchors
from apex.corners.registration import METHODS
from apex.corners.telemetry import LapTelemetry
from apex.trackside import spatial

LINES = LineStations(s1=1800.0, s2=3700.0, length=5500.0)
CIRCUIT = SimpleNamespace(ref=None, lines=LINES, length=LINES.length)
BUILT = SimpleNamespace(tier="research", circuit=CIRCUIT, zones=[])


def track(tel, method="D", *, offset_s=0.0, reverse_inside=False):
    """A registration passing exactly through the lap's official events (as method D does),
    extended linearly before the start and after the finish."""
    a = tel.raw.anchors
    when = np.array([a.t_start, a.t_s1, a.t_s2, a.t_end])
    where = np.array([0.0, LINES.s1, LINES.s2, LINES.length])
    t = np.union1d(np.linspace(a.t_start - 1.0, a.t_end + 1.0, 600), when)   # kinks on the grid
    slope0 = (where[1] - where[0]) / (when[1] - when[0])
    slope1 = (where[3] - where[2]) / (when[3] - when[2])
    sigma = np.interp(t, when, where)
    sigma = np.where(t < a.t_start, (t - a.t_start) * slope0, sigma)
    sigma = np.where(t > a.t_end, LINES.length + (t - a.t_end) * slope1, sigma)
    if reverse_inside:
        mid = len(t) // 2
        sigma[mid:mid + 5] = sigma[mid] - np.arange(5)
    return StationTrack(method, t, sigma + offset_s * slope0, True, a.t_start)


def all_tracks(tel, **faults):
    return {m: track(tel, m, **(faults.get(m, {}))) for m in METHODS}


def role(tel, *, in_store=True, tracks=None):
    return spatial.RoleInput(tel, all_tracks(tel) if tracks is None else tracks, in_store)


def lap(seed=1, **meta):
    return make_lap(seed, f"D{seed}", f"T{seed}", seed, **meta)


def clean_target(_role):
    return SimpleNamespace(assessed=True, flag_anchor=False, flag_kinematic=False,
                           flag_consensus=False, flag_lag=False, anchor_dev_m=1.0,
                           max_drift_m=1.0, min_support=1.0, feed_lag_s=0.0)


def failed_target(_role):
    return replace_target(clean_target(_role), flag_anchor=True)


def replace_target(target, **changes):
    return SimpleNamespace(**(vars(target) | changes))


@pytest.fixture(autouse=True)
def passing_pair_check(monkeypatch):
    calls = []

    def check(tel, tracks, built):
        calls.append(sorted(tel))
        return True, []

    monkeypatch.setattr(spatial, "pair_check", check)
    return calls


# ---------------------------------------------------------------- the per-lap checks
def test_a_consistent_lap_has_no_blocking_failure():
    tel = lap()
    assert spatial.role_failures(tel, all_tracks(tel), CIRCUIT) == []


def test_sectors_that_do_not_sum_fail_the_lap():
    tel = lap()
    tel.meta["sector3_ms"] += 1
    assert any("sum" in why for why in spatial.role_failures(tel, all_tracks(tel), CIRCUIT))


def test_a_registration_missing_the_official_line_fails_the_lap():
    tel = lap()
    tracks = all_tracks(tel, D=dict(offset_s=0.05))
    assert any("S1" in why or "S2" in why for why in spatial.role_failures(tel, tracks, CIRCUIT))


def test_a_line_outside_the_registration_is_not_a_failure():
    tel = lap()
    a = tel.raw.anchors
    d = track(tel)
    keep = d.t <= a.t_s2 + 5.0                         # the registration stops before the finish
    short = StationTrack("D", d.t[keep], d.sigma[keep], True, a.t_start)
    assert spatial.role_failures(tel, {**all_tracks(tel), "D": short}, CIRCUIT) == []


def test_station_must_increase_inside_the_lap_but_not_outside_it():
    tel = lap()
    a = tel.raw.anchors
    d = track(tel)
    dipped = d.sigma.copy()
    dipped[(d.t > a.t_s1) & (d.t < a.t_s1 + 0.1)] -= 50.0      # a step backwards inside the lap
    assert not spatial.monotone_inside(StationTrack("D", d.t, dipped, True, a.t_start), a)
    padded = d.sigma.copy()
    padded[d.t > a.t_end] = padded[d.t > a.t_end][0]            # flat after the finish only
    assert spatial.monotone_inside(StationTrack("D", d.t, padded, True, a.t_start), a)


def test_an_open_lap_end_is_not_required_for_the_station_test():
    tel = lap()
    a = tel.raw.anchors
    assert spatial.monotone_inside(track(tel), TimingAnchors(a.t_start, a.t_s1, a.t_s2, np.nan))


# ---------------------------------------------------------------- tier assignment
def tiers(result):
    return result.tiers


def test_two_clean_laps_stay_on_the_research_path(passing_pair_check):
    a, b = lap(1), lap(2)
    result = spatial.assign({"A": role(a), "B": role(b)}, BUILT, clean_target)
    assert result.tiers == {"A": "research", "B": "research"} and result.reasons == []
    assert result.published["A"].method == "D"
    assert passing_pair_check == [["A", "B"]]


def test_a_failed_pair_report_downgrades_only_the_lap_that_fails_its_own_checks(monkeypatch):
    monkeypatch.setattr(spatial, "pair_check", lambda *a: (False, []))
    a, b = lap(1), lap(2)
    b.meta["sector3_ms"] += 1
    result = spatial.assign({"A": role(a), "B": role(b)}, BUILT, clean_target)
    assert result.tiers == {"A": "research", "B": "approximate"}
    assert result.published["B"].method == "C"
    assert [r.code for r in result.reasons] == ["alignment_approximate_B"]
    assert result.reasons[0].message == "Distance for role B is approximate."


def test_the_pair_report_decides_for_two_laps_that_pass_it(passing_pair_check):
    a, b = lap(1), lap(2)
    b.meta["sector3_ms"] += 1                     # the lap's own check would fail ...
    result = spatial.assign({"A": role(a), "B": role(b)}, BUILT, clean_target)
    assert result.tiers == {"A": "research", "B": "research"}   # ... but the pair report passed
    assert passing_pair_check == [["A", "B"]]


def test_a_lone_candidate_is_judged_by_its_own_checks(passing_pair_check):
    a, b = lap(1), lap(2)
    b.meta["sector3_ms"] += 1
    result = spatial.assign({"A": role(a, in_store=False), "B": role(b)}, BUILT, clean_target)
    assert result.tiers == {"A": "approximate", "B": "approximate"}
    assert spatial.assign({"A": role(a, in_store=False), "B": role(lap(2))}, BUILT,
                          clean_target).tiers == {"A": "approximate", "B": "research"}
    assert passing_pair_check == []               # one candidate: there is no pair to report on


def test_an_unattributable_pair_failure_downgrades_both_laps(monkeypatch):
    monkeypatch.setattr(spatial, "pair_check", lambda *a: (False, []))
    result = spatial.assign({"A": role(lap(1)), "B": role(lap(2))}, BUILT, clean_target)
    assert result.tiers == {"A": "approximate", "B": "approximate"}


def test_partial_coverage_noted_by_the_pair_report_is_kept(monkeypatch):
    note = SimpleNamespace(code="partial_coverage", message="Some corner coverage is unavailable.")
    monkeypatch.setattr(spatial, "pair_check", lambda *a: (True, [note]))
    result = spatial.assign({"A": role(lap(1)), "B": role(lap(2))}, BUILT, clean_target)
    assert result.tiers == {"A": "research", "B": "research"} and result.reasons == [note]


def test_a_target_integrity_failure_downgrades_only_that_lap():
    result = spatial.assign({"A": role(lap(1)), "B": role(lap(2))}, BUILT,
                            lambda r: failed_target(r) if r == "A" else clean_target(r))
    assert result.tiers == {"A": "approximate", "B": "research"}


def test_an_unassessable_lap_is_not_a_failed_lap():
    def boom(_role):
        raise RuntimeError("synthetic")

    result = spatial.assign({"A": role(lap(1)), "B": role(lap(2))}, BUILT, boom)
    assert result.tiers == {"A": "research", "B": "research"}


def test_a_lap_outside_the_research_store_is_approximate_while_the_other_is_research():
    result = spatial.assign({"A": role(lap(1)), "B": role(lap(2), in_store=False)}, BUILT,
                            clean_target)
    assert result.tiers == {"A": "research", "B": "approximate"}


def test_a_relaxed_reference_gives_no_research_alignment():
    built = SimpleNamespace(tier="relaxed", circuit=CIRCUIT, zones=[])
    result = spatial.assign({"A": role(lap(1)), "B": role(lap(2))}, built, clean_target)
    assert result.tiers == {"A": "approximate", "B": "approximate"}


def test_target_integrity_is_not_read_for_laps_that_are_not_research_candidates():
    asked = []
    spatial.assign({"A": role(lap(1), in_store=False), "B": role(lap(2), in_store=False)},
                   BUILT, lambda r: asked.append(r))
    assert asked == []


def test_a_station_history_going_backwards_is_not_approximate_but_speed_scaled():
    tel = lap()
    tracks = all_tracks(tel, C=dict(reverse_inside=True))
    result = spatial.assign({"A": role(tel, in_store=False, tracks=tracks)}, BUILT, clean_target)
    assert result.tiers == {"A": "speed_scaled"} and result.published["A"].method == "B"
    assert result.reasons[0].message == "Distance for role A is estimated from speed only."


def test_without_method_c_or_b_the_lap_has_elapsed_telemetry_only():
    tel = lap()
    tracks = {m: t for m, t in all_tracks(tel).items() if m not in ("B", "C")}
    result = spatial.assign({"A": role(tel, in_store=False, tracks=tracks)}, BUILT, clean_target)
    assert result.tiers == {"A": "unavailable"} and result.published["A"] is None
    assert result.reasons[0].message == "Distance alignment is unavailable for role A."


def test_speed_scaled_needs_the_lap_end_anchor():
    tel = lap()
    a = tel.raw.anchors
    open_end = LapTelemetry(raw=replace(tel.raw, anchors=TimingAnchors(a.t_start, a.t_s1, a.t_s2,
                                                                       np.nan)),
                            throttle_pct=tel.throttle_pct, brake=tel.brake, gear=tel.gear,
                            rpm=tel.rpm, meta=tel.meta)
    only_b = {"B": track(open_end, "B")}
    assert spatial.assign({"A": role(open_end, in_store=False, tracks=only_b)}, BUILT,
                          clean_target).tiers == {"A": "unavailable"}
    only_c = {"C": track(open_end, "C")}
    assert spatial.assign({"A": role(open_end, in_store=False, tracks=only_c)}, BUILT,
                          clean_target).tiers == {"A": "approximate"}      # an open end is fine


def test_car_only_lap_reaches_speed_scaled_alignment_after_frozen_frames_are_removed():
    time = np.arange(10.0, 14.25, 0.25)
    speed = np.arange(150.0, 150.0 + len(time))
    rpm = np.arange(10000.0, 10000.0 + len(time))
    speed[6], rpm[6] = speed[5], rpm[5]
    car = pd.DataFrame({"SessionTime": pd.to_timedelta(time, unit="s"), "Speed": speed,
                        "RPM": rpm, "Throttle": 80, "Brake": False, "nGear": 4})

    class CarOnlyLap(dict):
        def get_car_data(self, **kwargs):
            return car

        def get_pos_data(self, **kwargs):
            raise KeyError(self["DriverNumber"])

    sample = CarOnlyLap(Driver="TSA", DriverNumber="71", Team="Test", LapNumber=5,
                        LapStartTime=pd.Timedelta(seconds=10.25), Time=pd.Timedelta(seconds=13.75),
                        Sector1SessionTime=pd.Timedelta(seconds=11.25),
                        Sector2SessionTime=pd.Timedelta(seconds=12.25),
                        LapTime=pd.Timedelta(seconds=3.5), Sector1Time=pd.Timedelta(seconds=1),
                        Sector2Time=pd.Timedelta(seconds=1), Sector3Time=pd.Timedelta(seconds=1.5),
                        Compound="SOFT", TyreLife=2.0, IsAccurate=True, Deleted=False,
                        TrackStatus="1", PitInTime=pd.NaT, PitOutTime=pd.NaT,
                        SpeedI1=np.nan, SpeedI2=np.nan, SpeedFL=np.nan, SpeedST=np.nan)
    session = SimpleNamespace(laps=SimpleNamespace(iterrows=lambda: iter([(0, sample)])))
    key = ("TSA", 5)

    raw = spatial.lap_telemetry(session)
    assert key in raw
    assert not any(getattr(raw[key].raw, k).size for k in ("pos_t", "x", "y", "z"))
    store = spatial.prepare_session_laps(session)
    assert store.eligibility.empty
    tel = store.laps[key]
    np.testing.assert_array_equal(store.raw[key].car_t, time)
    assert tel.meta["removed_car_t"] == (11.25, 11.5, 11.75)
    assert not np.isin(tel.car_t, tel.meta["removed_car_t"]).any()

    tracks = spatial.role_tracks(tel, CIRCUIT)
    result = spatial.assign({"A": role(tel, in_store=False, tracks=tracks)}, BUILT, clean_target)
    assert set(tracks) == {"B"}
    assert result.tiers == {"A": "speed_scaled"}
    assert result.published["A"].method == "B"


def test_research_raw_lap_still_requires_position_samples():
    with pytest.raises(ValueError, match="pos_t must be strictly increasing"):
        replace(lap().raw, pos_t=[], x=[], y=[], z=[])


def test_a_role_without_telemetry_is_unavailable_and_never_removes_the_other():
    result = spatial.assign({"A": spatial.RoleInput(None, {}), "B": role(lap(2))}, BUILT,
                            clean_target)
    assert result.tiers == {"A": "unavailable", "B": "research"}


def test_notes_use_plain_language():
    result = spatial.assign({"A": role(lap(1), in_store=False), "B": role(lap(2), in_store=False,
                                                                          tracks={})}, BUILT,
                            clean_target)
    for reason in result.reasons:
        assert not any(w in reason.message.lower() for w in
                       ("method", "research", "eligib", "registration", "consistency"))


def test_a_registration_with_non_finite_stations_is_not_usable():
    tel = lap()
    good = track(tel, "C")
    bad = StationTrack("C", good.t, np.where(good.t > good.t[100], np.nan, good.sigma), True,
                       tel.raw.anchors.t_start)
    assert spatial.usable(good) and not spatial.usable(bad)
    assert not spatial.usable(StationTrack("C", good.t, good.sigma, True, float("nan")))


def test_method_stations_mark_missing_methods_as_unknown():
    tel = lap()
    tracks = {"C": track(tel, "C")}
    stations = spatial.method_stations(tel, tracks)
    assert set(stations) == set(METHODS)
    assert np.isfinite(stations["C"]).any() and np.isnan(stations["B"]).all()
    assert len(stations["B"]) == len(tel.car_t)


def test_registration_methods_fail_independently(monkeypatch):
    tel = lap()

    def flaky(tel, ref, lines, method, cfg):
        if method == "B":
            raise ValueError("synthetic")
        return track(tel, method)

    monkeypatch.setattr(spatial, "register", flaky)
    tracks = spatial.role_tracks(tel, CIRCUIT)
    assert set(tracks) == {"C", "D", "E-path"}


# ---------------------------------------------------------------- against real registration
@pytest.fixture(scope="module")
def real():
    laps = lap_set(others=3)
    store = store_of(laps)
    built = spatial.first_tier(store, {"TA", "TB"}, no_markers())
    tracks = {r: spatial.role_tracks(store.laps[k], built.circuit)
              for r, k in (("A", ("AAA", 5)), ("B", ("BBB", 7)))}
    return store, built, tracks


def test_real_laps_register_with_every_method_and_pass_the_pair_report(real, monkeypatch):
    store, built, tracks = real
    monkeypatch.undo()                                   # use the real pair report
    assert all(set(t) == set(METHODS) for t in tracks.values())
    tel = {"A": store.laps[("AAA", 5)], "B": store.laps[("BBB", 7)]}
    passed, notes = spatial.pair_check(tel, tracks, built)
    assert passed and notes == []
    result = spatial.assign({r: spatial.RoleInput(tel[r], tracks[r], True) for r in tel},
                            built, clean_target)
    assert result.tiers == {"A": "research", "B": "research"}
    for r in tel:
        assert spatial.role_failures(tel[r], tracks[r], built.circuit) == []


def test_a_real_lap_with_a_broken_sector_split_is_approximate_alone(real, monkeypatch):
    store, built, tracks = real
    monkeypatch.undo()
    a, b = store.laps[("AAA", 5)], store.laps[("BBB", 7)]
    broken = LapTelemetry(raw=a.raw, throttle_pct=a.throttle_pct, brake=a.brake, gear=a.gear,
                          rpm=a.rpm, meta=dict(a.meta, sector3_ms=a.meta["sector3_ms"] + 1))
    result = spatial.assign({"A": spatial.RoleInput(broken, tracks["A"], True),
                             "B": spatial.RoleInput(b, tracks["B"], True)}, built, clean_target)
    assert result.tiers == {"A": "approximate", "B": "research"}
