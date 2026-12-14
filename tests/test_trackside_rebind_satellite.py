import copy

import pytest

from scripts.trackside_rebind_satellite import rebind


def _reference(key: str) -> dict:
    return {
        "reference_id": key,
        "session_id": "one-session",
        "circuit_id": "one-circuit",
        "length_m": 4,
        "line": [
            {"station_m": s, "x_m": x, "y_m": y}
            for s, x, y in [(0, 0, 0), (1, 1, 0), (2, 1, 1), (3, 0, 1), (4, 0, 0)]
        ],
    }


def _registration() -> dict:
    return {
        "sessionId": "one-session",
        "referenceId": "source",
        "attribution": "test",
        "fit": [{"stationM": 1, "latitude": 2, "longitude": 3, "source": "fit source"}],
        "check": [{"stationM": 2, "latitude": 4, "longitude": 5, "source": "independent"}],
    }


def test_rebind_keeps_independent_coordinates_and_changes_stations() -> None:
    source, target = _reference("source"), _reference("target")
    registration = _registration()
    target["length_m"] = 8
    for point in target["line"]:
        point["station_m"] *= 2
        point["x_m"], point["y_m"] = 10 - point["y_m"], 20 + point["x_m"]
    expected = copy.deepcopy(registration)
    expected["referenceId"] = "target"
    expected["fit"][0]["stationM"] = 2
    expected["check"][0]["stationM"] = 4
    result, difference, scale = rebind(source, target, registration, None)
    assert result == expected
    assert difference < 1e-10
    assert scale == pytest.approx(1)
    assert registration == _registration()


def test_rebind_detects_deviation_between_uniform_sample_stations() -> None:
    source, target = _reference("source"), _reference("target")
    target["line"].insert(2, {"station_m": 1.0002, "x_m": 2, "y_m": 0})
    target["line"].insert(3, {"station_m": 1.0004, "x_m": 1, "y_m": 0.0004})
    with pytest.raises(ValueError, match="geometry differs"):
        rebind(source, target, _registration(), None)


def test_rebind_requires_matching_identity_and_cross_session_evidence() -> None:
    source, target = _reference("source"), _reference("target")
    target["session_id"] = "another-session"
    with pytest.raises(ValueError, match="evidence"):
        rebind(source, target, _registration(), None)
    result, *_ = rebind(source, target, _registration(), "test layout evidence")
    assert result["sessionId"] == "another-session"
    with pytest.raises(ValueError, match="source reference"):
        rebind(target, source, _registration(), None)
    target["circuit_id"] = "other-circuit"
    with pytest.raises(ValueError, match="circuit identities"):
        rebind(source, target, _registration(), "test layout evidence")


def test_rebind_rejects_collapsed_target() -> None:
    source, target = _reference("source"), _reference("target")
    for point in target["line"]:
        point.update(x_m=0, y_m=0)
    with pytest.raises(ValueError, match="Degenerate reference transformation"):
        rebind(source, target, _registration(), None)
