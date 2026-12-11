"""Spatial tiers through the service: reference, per-role alignment, series and observations.

The session is the synthetic FastF1-like qualifying of conftest.py; its laps are pointed at
synthetic figure-eight laps with position feeds (synthetic_laps.py), so the reference, the
registration, the consistency checks and the measurement code all run for real.
"""
# ruff: noqa: E402
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi")

from conftest import build_session
from synthetic_laps import lap_set, no_markers, store_of

from apex.trackside import models as m, spatial
from apex.trackside.config import Config
from apex.trackside.provider import Loaded
from apex.trackside.science import Prepared
from apex.trackside.service import Service
from apex.trackside.storage import stable_id

SID = "2025_Synthetic_Grand_Prix"
SELECTED = {"A": ("AAA", 5), "B": ("BBB", 7)}
LAP_A, LAP_B = f"{SID}:1:2", f"{SID}:2:2"


class Reports:
    def __call__(self, stage=None, message=None, **_):
        pass


def frame_of(tel):
    """The elapsed frame the series code would build for a synthetic lap."""
    a = tel.raw.anchors
    return pd.DataFrame({
        "elapsed_ms": (tel.car_t - a.t_start) * 1000, "station_m": np.nan, "removed": False,
        "speed_kmh": tel.speed_kmh, "throttle_pct": tel.throttle_pct, "brake": tel.brake,
        "gear": tel.gear, "rpm": tel.rpm, "drs_code": np.nan})


def make_world(tmp_path, *, others, markers=None):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    service = Service(config)
    service.provider.fingerprint = lambda _sid: "rev-1"
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    prepared = Prepared(Loaded(build_session(car_samples=True), summary, "rev-1",
                               markers or no_markers(), None), config, lambda *a, **k: None,
                        service.store)
    store = store_of(lap_set(others=others))
    prepared._laps = store
    prepared._research = {(r.driver, int(r.lap_number)) for r in store.eligibility.itertuples()
                          if r.eligible}
    prepared.choices[LAP_A] = SimpleNamespace(driver="AAA", lap_number=5)
    prepared.choices[LAP_B] = SimpleNamespace(driver="BBB", lap_number=7)
    by_id = {LAP_A: SELECTED["A"], LAP_B: SELECTED["B"]}
    prepared._basic = lambda lap, report: frame_of(store.raw[by_id[lap.lap_id]])
    return SimpleNamespace(service=service, prepared=prepared, store=store, config=config)


def run(world, *, research=None, a=LAP_A, b=LAP_B):
    prepared = world.prepared
    if research is not None:
        prepared._research = set(research)
    comp = prepared.comparison(m.Selection(mode="free", lap_a=a, lap_b=b))
    world.service._process(prepared, comp, Reports(), "/url")
    return comp


def zones_of(world, comp):
    reference = world.service.store.read("reference", comp.reference_id, m.Reference)
    return [world.service.store.read("observations", f"{comp.comparison_id}:{z.zone_id}",
                                     m.Observations) for z in reference.zones]


def levels(zone, scope):
    return {i.quantity: i.evidence_level for i in zone.observations if i.scope == scope}


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    world = make_world(tmp_path_factory.mktemp("research"), others=3)
    yield world
    world.service.close()


@pytest.fixture(scope="module")
def research_run(world):
    return run(world, research=set(world.prepared._research))


def test_both_laps_on_the_research_path(world, research_run):
    comp = research_run
    assert comp.alignment == {"A": "research", "B": "research"}
    assert comp.availability == {key: "ready" for key in comp.availability}
    # the synthetic session has no race-control columns for flag context: that note is optional
    assert comp.status == "limited"
    reference = world.service.store.read("reference", comp.reference_id, m.Reference)
    assert reference.tier == "research"
    assert [r.code for r in comp.reasons if r.code.startswith(("alignment", "reference"))] == []
    distance = world.service.series(comp.comparison_id, "distance")
    assert distance.roles["A"].points and distance.roles["B"].points


def test_zone_times_cover_the_lap_and_their_difference_is_the_lap_gap(world, research_run):
    zones = zones_of(world, research_run)
    totals = {}
    for scope in ("A", "B", "pair"):
        values = [next(i for i in z.observations if i.quantity == "corner_time"
                       and i.scope == scope) for z in zones]
        assert all(v.evidence_level == "exploratory" and v.unit == "ms" for v in values)
        totals[scope] = sum(v.value for v in values)
    official = {role: world.store.raw[key].meta["lap_time_ms"] for role, key in SELECTED.items()}
    # Zones partition the lap: their times add to the lap time, to within the 10 ms rounding of
    # five zones and the interpolation between 0.2 s samples.
    for role in ("A", "B"):
        assert abs(totals[role] - official[role]) < 80, (role, totals[role], official[role])
    assert abs(totals["pair"] - (official["A"] - official["B"])) < 80


def test_research_laps_can_still_be_measured_values(world, research_run):
    members = [i for z in zones_of(world, research_run) for i in z.observations
               if i.scope in ("A", "B") and i.quantity != "corner_time"]
    assert members and {i.evidence_level for i in members} <= {"measured", "exploratory",
                                                              "unavailable"}
    assert all("Approximate." in i.limitations for i in members
               if i.evidence_level == "exploratory")


def test_one_approximate_lap_leaves_the_other_on_the_research_path(world, research_run):
    comp = run(world, research={SELECTED["A"]})
    assert comp.alignment == {"A": "research", "B": "approximate"}
    assert "alignment_approximate_B" in [r.code for r in comp.reasons]
    assert comp.availability["distance"] == "ready" and comp.availability["observations"] == "ready"
    distance = world.service.series(comp.comparison_id, "distance")
    assert distance.roles["A"].points and distance.roles["B"].points
    for zone in zones_of(world, comp):
        assert "measured" not in set(levels(zone, "B").values()) | set(levels(zone, "pair").values())
        assert levels(zone, "B")["corner_time"] in ("exploratory", "unavailable")


def test_laps_outside_the_research_store_are_approximate_and_never_measured(world, research_run):
    comp = run(world, research=set())
    assert comp.alignment == {"A": "approximate", "B": "approximate"}
    assert comp.reference_id == research_run.reference_id         # the reference is unchanged
    for zone in zones_of(world, comp):
        for scope in ("A", "B", "pair"):
            assert "measured" not in levels(zone, scope).values()
    values = [i for z in zones_of(world, comp) for i in z.observations if i.value is not None]
    assert values and all(i.evidence_level == "exploratory" for i in values)


def test_a_missing_lap_never_removes_the_other_one(world):
    world.prepared.choices[LAP_B] = SimpleNamespace(driver="ZZZ", lap_number=1)
    try:
        comp = run(world, research={SELECTED["A"]})
    finally:
        world.prepared.choices[LAP_B] = SimpleNamespace(driver="BBB", lap_number=7)
    assert comp.alignment == {"A": "research", "B": "unavailable"}
    assert comp.availability["reference"] == "ready" and comp.availability["distance"] == "ready"
    assert "alignment_unavailable_B" in [r.code for r in comp.reasons]
    distance = world.service.series(comp.comparison_id, "distance")
    assert distance.roles["A"].points and distance.roles["B"] is None
    for zone in zones_of(world, comp):
        assert [r.code for r in zone.reasons] == ["alignment_unavailable_B"]
        assert not [i for i in zone.observations if i.scope == "B"
                    and i.evidence_level != "unavailable"]
        assert levels(zone, "pair")["corner_time"] == "unavailable"
        assert levels(zone, "A")["corner_time"] == "exploratory"


def test_the_circuit_reference_does_not_depend_on_the_laps_registering(world):
    world.prepared.choices[LAP_A] = SimpleNamespace(driver="YYY", lap_number=1)
    world.prepared.choices[LAP_B] = SimpleNamespace(driver="ZZZ", lap_number=1)
    try:
        comp = run(world)
    finally:
        world.prepared.choices[LAP_A] = SimpleNamespace(driver="AAA", lap_number=5)
        world.prepared.choices[LAP_B] = SimpleNamespace(driver="BBB", lap_number=7)
    assert comp.availability["reference"] == "ready" and comp.reference_id
    assert comp.alignment == {"A": "unavailable", "B": "unavailable"}
    assert comp.availability["distance"] == "unavailable"
    assert comp.availability["observations"] == "unavailable"
    assert comp.availability["elapsed"] == "ready"
    assert world.service.reference(comp.reference_id).zones


def test_a_relaxed_reference_is_recorded_noted_and_reused_from_disk(tmp_path, monkeypatch):
    far = pd.DataFrame({"label": ["T1"], "number": [1], "letter": [""], "x_m": [1e6],
                        "y_m": [1e6], "angle_deg": [0.0]})
    # Two other teams: the research calibration cannot run. One marker lies off the circuit.
    world = make_world(tmp_path, others=2, markers=no_markers() | {"corners": far})
    try:
        comp = run(world)
        reference = world.service.store.read("reference", comp.reference_id, m.Reference)
        assert reference.tier == "relaxed"
        assert comp.alignment == {"A": "approximate", "B": "approximate"}
        notes = {r.code: r.message for r in comp.reasons}
        assert notes["reference_relaxed"] == "Circuit shape built from the laps of all teams."
        assert notes["markers_unplaced"] == "Some corner markers could not be placed on the circuit."
        assert comp.availability["reference"] == "ready" and not reference.markers
        # stored under its tier, never under the access policy; a new process reuses it
        key = world.prepared._reference_key("relaxed", ("TA", "TB"))
        assert key == stable_id("geometry", ["rev-1", "relaxed"])
        assert world.service.store.read("reference-inputs", key)
        tried = []

        def only_research(tier, *args):
            tried.append(tier)                  # a failed research tier is retried, quickly
            raise ValueError("calibration laps come from 2 team(s)")

        monkeypatch.setattr(spatial, "build_tier", only_research)
        fresh = Prepared(world.prepared.loaded, world.config, lambda *a, **k: None,
                         world.service.store)
        fresh._laps = world.store
        again = fresh._geometry({"TA", "TB"})
        assert again.tier == "relaxed" and again.reference == reference
        assert [n.code for n in again.notes] == ["markers_unplaced"] and tried == ["research"]
    finally:
        world.service.close()


def test_notes_and_zone_reasons_use_plain_language(world, research_run):
    comp = run(world, research=set())                     # approximate laps: the most notes
    words = ("eligib", "research", "method ", "registration", "calibration", "consistency",
             "evidence", "M09", "gate")
    texts = [r.message for r in comp.reasons]
    for zone in zones_of(world, comp):
        texts += [r.message for r in zone.reasons]
    assert texts and not [t for t in texts if any(w in t.lower() for w in words)], texts
    assert all(len(t) < 70 for t in texts)
