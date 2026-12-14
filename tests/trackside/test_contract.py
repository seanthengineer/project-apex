"""The published v1 contract matches the models and exercises the exploratory cases."""
# ruff: noqa: E402
import importlib.util
import json
from pathlib import Path

import pytest

pytest.importorskip("fastapi")

from apex.trackside import models as m

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/trackside_contract.py"
CONTRACT = ROOT / "contracts/trackside/v1"
SESSION = "2026_Synthetic_Grand_Prix"


@pytest.fixture(scope="module")
def script():
    spec = importlib.util.spec_from_file_location("trackside_contract", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def responses():
    return json.loads((CONTRACT / "fixtures/workstation.json").read_text("utf8"))["responses"]


def test_published_files_are_regenerated_from_the_models(script):
    for typ in (m.Catalogue, m.SessionDetails, m.Comparison, m.Reference, m.Series,
                m.Observations, m.Job):
        stored = json.loads((CONTRACT / f"{typ.__name__}.schema.json").read_text("utf8"))
        assert stored == json.loads(json.dumps(m.Envelope[typ].model_json_schema()))
    for typ in (m.Selection, m.Failure):
        stored = json.loads((CONTRACT / f"{typ.__name__}.schema.json").read_text("utf8"))
        assert stored == json.loads(json.dumps(typ.model_json_schema()))
    published = json.loads((CONTRACT / "fixtures/workstation.json").read_text("utf8"))
    assert published == json.loads(json.dumps(script.fixture()))


def test_schema_version_stays_one(responses):
    assert {wire["schema_version"] for wire in responses.values()} == {1}
    assert m.Failure.model_fields["schema_version"].default == 1


def test_fixture_exercises_the_exploratory_cases(responses):
    details = m.Envelope[m.SessionDetails].model_validate(responses[f"/sessions/{SESSION}"]).data
    laps = {(lap.kind, lap.validity): lap for lap in details.laps}
    assert laps[("timed", "deleted")].reasons[0].message == "Deleted lap"
    assert laps[("timed", "unverified")].reasons[0].message == "Lap validity unverified"
    assert laps[("out_lap", "valid")].selectable
    no_time = laps[("no_time", "valid")]
    assert not no_time.selectable and no_time.timing.lap.value_ms is None
    battles = {b.code: b for b in details.battles}
    assert battles["A"].derivation == "discovery" and battles["A"].status == "complete"
    assert battles["B"].status == "rejected" and battles["B"].lap_ids["B"] is None
    assert battles["B"].reasons[0].message.startswith("Several provider laps")
    assert battles["C"].derivation == "provider_fallback" and battles["C"].status == "limited"
    fallback = m.Envelope[m.Comparison].model_validate(
        responses[f"/sessions/{SESSION}/comparison?mode=official&battle=C"]).data
    assert set(fallback.alignment.values()) == {"research", "approximate"}
    coverage = next(m.Envelope[m.Comparison].model_validate(wire).data
                    for path, wire in responses.items()
                    if "/comparison?mode=free" in path and "synthetic-coverage" in json.dumps(wire))
    assert coverage.durations["A"].basis == "telemetry_coverage"
    assert coverage.elapsed_end_ms == max(d.value_ms for d in coverage.durations.values())
    assert not {"restricted"} & {s.availability for s in m.Envelope[m.Catalogue].model_validate(
        responses["/catalog"]).data.sessions}


def test_fixture_exercises_the_spatial_tiers_and_exploratory_observations(responses):
    research = m.Envelope[m.Reference].model_validate(
        responses["/references/synthetic-reference-v1"]).data
    relaxed = m.Envelope[m.Reference].model_validate(
        responses["/references/synthetic-reference-relaxed-v1"]).data
    assert (research.tier, relaxed.tier) == ("research", "relaxed")
    paths = {path: m.Envelope[m.Comparison].model_validate(wire).data
             for path, wire in responses.items() if "/comparison?" in path}
    fallback = next(c for c in paths.values() if c.comparison_id == "synthetic-fallback-v1")
    assert fallback.reference_id == relaxed.reference_id
    assert "alignment_approximate_B" in [r.code for r in fallback.reasons]
    elapsed = next(c for c in paths.values() if c.comparison_id == "synthetic-elapsed-v1")
    assert elapsed.alignment == {"A": "speed_scaled", "B": "unavailable"}
    distance = m.Envelope[m.Series].model_validate(
        responses[f"/comparisons/{elapsed.comparison_id}/series?axis=distance"]).data
    assert distance.roles["A"].points and distance.roles["B"] is None
    zone = m.Envelope[m.Observations].model_validate(
        responses["/comparisons/synthetic-comparison-v1/zones/1"]).data
    by = {(i.quantity, i.scope): i for i in zone.observations}
    assert by["min_speed_kmh", "B"].evidence_level == "exploratory"
    assert by["min_speed_kmh", "B"].limitations == ["Approximate."]
    reversed_pair = by["min_speed_kmh", "pair"]
    assert reversed_pair.value is None and reversed_pair.range_low is not None
    for scope in ("A", "B", "pair"):
        item = by["corner_time", scope]
        assert item.evidence_level == "exploratory" and item.unit == "ms"
        assert item.label == "Zone time (approximate)" and item.resolution == 10
        assert item.limitations == ["Estimated from aligned positions at the zone boundaries; "
                                    "not an official timing split."]
    assert by["corner_time", "pair"].value == by["corner_time", "A"].value - by[
        "corner_time", "B"].value


def test_fixture_zones_follow_each_comparison_reference_and_role_order(responses):
    def zone(id_):
        return m.Envelope[m.Observations].model_validate(responses[f"/comparisons/{id_}/zones/1"]).data

    def values(data):
        return {item.scope: item.value for item in data.observations
                if item.quantity == "corner_time"}

    assert values(zone("synthetic-swapped-v1")) == {"A": 4600, "B": 4000, "pair": 600}
    fallback = zone("synthetic-fallback-v1")
    assert fallback.reference_id == "synthetic-reference-relaxed-v1"
    assert values(fallback) == {"A": 4000, "B": 4600, "pair": None}
    assert values(zone("synthetic-elapsed-v1")) == {"A": 4000}
    elapsed = m.Envelope[m.Series].model_validate(
        responses["/comparisons/synthetic-elapsed-v1/series?axis=elapsed"]).data
    assert elapsed.roles["B"].coverage["position"] == []
    assert all(point.station_m is None for point in elapsed.roles["B"].points)


def test_fixture_exercises_lap_weather_and_unavailable_measurements(responses):
    comp = m.Envelope[m.Comparison].model_validate(
        responses[f"/sessions/{SESSION}/comparison?mode=official&battle=A"]).data
    weather_a = comp.roles["A"].context.weather
    weather_b = comp.roles["B"].context.weather
    assert weather_a is not None and weather_b is not None
    assert all(getattr(weather_a, field) is not None for field in m.LapWeather.model_fields)
    assert weather_b.pressure_mbar is None
    assert weather_b.air_temp_c is not None and weather_b.rainfall is not None
    swapped = m.Envelope[m.Comparison].model_validate(
        responses[f"/sessions/{SESSION}/comparison?mode=free"
                  f"&lap_a={comp.roles['B'].lap_id}&lap_b={comp.roles['A'].lap_id}"]).data
    assert swapped.roles["A"].context.weather == weather_b
    assert swapped.roles["B"].context.weather == weather_a
    details = m.Envelope[m.SessionDetails].model_validate(responses[f"/sessions/{SESSION}"]).data
    out_lap = next(lap for lap in details.laps if lap.kind == "out_lap")
    assert out_lap.context.weather is None
