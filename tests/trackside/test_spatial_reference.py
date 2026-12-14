"""Reference tiers (R12): research calibration, relaxed laps of all teams, then any usable lap."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from synthetic_laps import lap_set, no_markers, store_of

from apex.trackside import spatial
from apex.trackside.jobs import Cancelled

TEAMS = {"TA", "TB"}


@pytest.fixture(scope="module")
def research():
    laps = store_of(lap_set(others=3))
    return spatial.first_tier(laps, TEAMS, no_markers())


@pytest.fixture(scope="module")
def relaxed():
    # Two other teams only: the research rule needs three, so it cannot calibrate.
    laps = store_of(lap_set(others=2))
    return spatial.first_tier(laps, TEAMS, no_markers())


@pytest.fixture(scope="module")
def relaxed_any():
    # No lap passes the research eligibility screen, but every lap has timing and positions.
    laps = store_of(lap_set(others=3, is_accurate=False))
    return laps, spatial.first_tier(laps, TEAMS, no_markers())


def test_the_research_tier_wins_when_it_can_calibrate(research):
    assert research.tier == "research"
    assert research.check["passed"] and research.notes == []
    # Neither selected team shapes the research reference.
    assert set(research.calibration["excluded_teams"]) == TEAMS
    assert {d[:1] for d in research.calibration["drivers"]} == {"C"}


def test_too_few_other_teams_fall_back_to_relaxed_laps_of_all_teams(relaxed):
    assert relaxed.tier == "relaxed"
    assert relaxed.calibration["excluded_teams"] == []
    assert {"AAA", "BBB"} <= set(relaxed.calibration["drivers"])
    assert relaxed.circuit.length == pytest.approx(5505, rel=0.01)


def test_research_length_rejection_keeps_a_usable_relaxed_reference(monkeypatch):
    from apex.comparison import calibration

    # Perturb the consistency metric by 3%, leaving the fitted geometry untouched.
    path_length = calibration._path_length
    monkeypatch.setattr(calibration, "_path_length", lambda lap: 1.03 * path_length(lap))
    laps = store_of(lap_set(others=3))
    with pytest.raises(calibration.ReferenceDivergenceError):
        spatial.build_tier("research", laps, TEAMS, no_markers())

    built = spatial.first_tier(laps, TEAMS, no_markers())

    assert built.tier == "relaxed"
    assert built.circuit.length == pytest.approx(5505, rel=0.01)
    assert built.check["length_ratio"] < 0.98
    assert built.zones


def test_laps_failing_the_research_screen_still_build_a_reference(relaxed_any):
    laps, built = relaxed_any
    assert not laps.eligibility.eligible.any()
    assert built.tier == "relaxed_any"
    assert built.circuit.length == pytest.approx(5505, rel=0.01)
    assert len(built.zones) >= 1 and built.check["reference_length_m"] == built.circuit.length


def test_every_tier_failing_names_each_failure():
    laps = store_of(lap_set(others=0, selected=False))
    with pytest.raises(spatial.ReferenceUnavailable) as error:
        spatial.first_tier(laps, set(), no_markers())
    assert set(error.value.failures) == set(spatial.TIERS)


def test_relaxed_any_needs_finite_start_and_end_anchors():
    from dataclasses import replace
    from apex.alignment.types import TimingAnchors
    from apex.corners.telemetry import LapTelemetry
    laps = {}
    for key, tel in lap_set(others=3).items():
        a = tel.raw.anchors
        broken = TimingAnchors(a.t_start, a.t_s1, a.t_s2, float("nan"))
        laps[key] = LapTelemetry(raw=replace(tel.raw, anchors=broken), throttle_pct=tel.throttle_pct,
                                 brake=tel.brake, gear=tel.gear, rpm=tel.rpm, meta=tel.meta)
    store = store_of(laps)
    with pytest.raises(ValueError, match="fewer than two"):
        spatial.build_tier("relaxed_any", store, set(), no_markers())


def test_an_unplaceable_marker_is_dropped_with_a_note_not_a_failure(monkeypatch):
    seen = []

    def build(store, calibration, markers, *, gaps=None):
        seen.append(set(markers["corners"].label))
        if "T9" in set(markers["corners"].label):
            raise ValueError("markers too far from the reference: ['T9']")
        return (SimpleNamespace(length=1.0), [], None, {"passed": True})

    monkeypatch.setattr(spatial, "build_battle_circuit", build)
    corners = pd.DataFrame({"label": ["T1", "T9"], "number": [1, 9], "letter": ["", ""],
                            "x_m": [0.0, 1e6], "y_m": [0.0, 1e6], "angle_deg": [0.0, 0.0]})
    markers = no_markers() | {"corners": corners}
    built = spatial.build_tier("research", store_of(lap_set(others=3)), TEAMS, markers)
    assert seen == [{"T1", "T9"}, {"T1"}]
    assert [n.code for n in built.notes] == ["markers_unplaced"]
    assert all(word not in built.notes[0].message.lower()
               for word in ("eligib", "calibration", "research"))


def test_bad_markers_in_both_categories_leave_the_other_markers_on_the_map(research):
    x, y = research.circuit.ref.xy[20]

    def markers(good, bad):
        return pd.DataFrame({"label": [good, bad], "number": [1, 9], "letter": ["", ""],
                             "x_m": [x, 1e6], "y_m": [y, 1e6], "angle_deg": [0.0, 0.0]})

    source = no_markers() | {"corners": markers("T1", "T9"),
                             "marshal_sectors": markers("MS1", "MS9")}
    laps = store_of(lap_set(others=3))

    built = spatial.build_tier("research", laps, TEAMS, source)

    assert built.circuit.corners.label.tolist() == ["T1"]
    assert built.circuit.marshal_sectors.label.tolist() == ["MS1"]
    assert [note.code for note in built.notes] == ["markers_unplaced"]
    assert source["corners"].label.tolist() == ["T1", "T9"]
    assert source["marshal_sectors"].label.tolist() == ["MS1", "MS9"]


def test_an_unreadable_marker_failure_drops_every_marker(monkeypatch):
    calls = []

    def build(geometry, profile, markers, *, gaps=None):
        calls.append(len(markers["corners"]) + len(markers["marshal_sectors"]))
        if len(calls) == 1:
            raise ValueError("markers too far from the reference: <unparseable>")
        return (SimpleNamespace(length=1.0), [], None)

    monkeypatch.setattr(spatial, "build_circuit", build)
    corners = pd.DataFrame({"label": ["T1"], "number": [1], "letter": [""], "x_m": [0.0],
                            "y_m": [0.0], "angle_deg": [0.0]})
    built = spatial.build_tier("relaxed", store_of(lap_set(others=3)), TEAMS,
                               no_markers() | {"corners": corners})
    assert calls == [1, 0] and [n.code for n in built.notes] == ["markers_unplaced"]


def test_other_build_errors_are_not_mistaken_for_marker_errors(monkeypatch):
    def build(store, calibration, markers, *, gaps=None):
        raise ValueError("reference length 9 m vs median calibration path 5 m")

    monkeypatch.setattr(spatial, "build_battle_circuit", build)
    with pytest.raises(ValueError, match="reference length"):
        spatial.build_tier("research", store_of(lap_set(others=3)), TEAMS, no_markers())


def test_the_ladder_reuses_a_cached_tier_and_keeps_new_ones(monkeypatch):
    built = []

    def tier_build(tier, store, teams, markers):
        built.append(tier)
        if tier == "research":
            raise ValueError("calibration laps come from 2 team(s)")
        return SimpleNamespace(tier=tier)

    monkeypatch.setattr(spatial, "build_tier", tier_build)
    kept = {}
    store = store_of(lap_set(others=3))
    first = spatial.first_tier(store, TEAMS, no_markers(), keep=lambda t, b: kept.setdefault(t, b))
    assert first.tier == "relaxed" and built == ["research", "relaxed"] and list(kept) == ["relaxed"]
    built.clear()
    again = spatial.first_tier(store, TEAMS, no_markers(),
                               lookup=lambda t: kept.get(t))
    assert again is first and built == ["research"]       # research is retried, relaxed is not


def test_cancellation_is_never_treated_as_a_tier_failure(monkeypatch):
    def tier_build(tier, store, teams, markers):
        raise Cancelled

    monkeypatch.setattr(spatial, "build_tier", tier_build)
    with pytest.raises(Cancelled):
        spatial.first_tier(store_of(lap_set(others=3)), TEAMS, no_markers())


def test_relaxed_calibration_applies_the_seed_rule_and_keeps_every_team(monkeypatch):
    store = store_of(lap_set(others=3))
    calibration = spatial.relaxed_calibration(store)
    assert calibration["excluded_teams"] == []
    assert set(calibration["teams"]) == {"TA", "TB", "T0", "T1", "T2"}
    assert calibration["n_geometry"] == len(calibration["geometry"]) == 5
    assert {"seed", "seed_moved", "median_path_m"} <= set(calibration)
    assert set(calibration["profile"]) <= set(calibration["geometry"])


def test_any_lap_calibration_skips_laps_without_position_anchors():
    store = store_of(lap_set(others=3, is_accurate=False))
    calibration = spatial.any_lap_calibration(store)
    assert len(calibration["geometry"]) == 5 and calibration["profile"]
    assert np.isfinite([store.laps[k].raw.anchors.t_end for k in calibration["geometry"]]).all()
