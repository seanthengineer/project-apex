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
