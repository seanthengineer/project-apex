"""A relaxed circuit reference whose length diverges from the laps' own path is never published.

2018 United States Q (development diagnosis): car and position clocks disagree by up to ~1 s
lap to lap, the speed-integrated projection smears, and the rebuilt reference reached 8.66 km
against a 5.48 km median lap path. The research tier already rejects such a fit
(apex.comparison.calibration.REF_LENGTH_TOL); the relaxed tiers now apply the same rule."""
# ruff: noqa: E402
from types import SimpleNamespace

import pytest

pytest.importorskip("fastapi")

from apex.comparison.calibration import REF_LENGTH_TOL
from apex.trackside import spatial


def fit(monkeypatch, length, median):
    circuit = SimpleNamespace(length=length)
    monkeypatch.setattr(spatial, "build_circuit", lambda *a, **k: (circuit, ["zone"], None))
    store = SimpleNamespace(laps={("AAA", 1): object(), ("BBB", 2): object()})
    calibration = dict(geometry=[("AAA", 1), ("BBB", 2)], profile=[("AAA", 1)],
                       median_path_m=median)
    return spatial._fit("relaxed", store, calibration, markers={})


def test_a_reference_within_the_research_tolerance_is_kept(monkeypatch):
    circuit, zones, check = fit(monkeypatch, 5500.0, 5477.7)
    assert circuit.length == 5500.0 and check["passed"] is True
    assert check["tolerance"] == REF_LENGTH_TOL


@pytest.mark.parametrize("length", [8660.4, 7140.2, 5477.7 * (1 + REF_LENGTH_TOL) + 1])
def test_a_divergent_relaxed_reference_is_rejected(monkeypatch, length):
    with pytest.raises(ValueError, match="median calibration path"):
        fit(monkeypatch, length, 5477.7)


def test_without_a_median_path_the_reference_is_unchecked_as_before(monkeypatch):
    circuit, _, check = fit(monkeypatch, 8660.4, None)
    assert circuit.length == 8660.4 and "passed" not in check


def test_a_divergent_reference_fails_before_its_profile_laps_are_registered(monkeypatch):
    # 2018 United States Q on TracingInsights: the relaxed_any geometry fit (424 s) already
    # gives 28.6 km against a 6.2 km lap path; registering the 55 profile laps onto it took
    # another ~19 minutes before the tier failed. The length is the geometry fit's own, so the
    # rule is applied as soon as it exists.
    from synthetic_laps import lap_set, no_markers, store_of

    from apex.corners import atlas
    store = store_of(lap_set(others=3))
    calibration = spatial.relaxed_calibration(store)
    registered = []
    real = atlas.register
    monkeypatch.setattr(atlas, "register", lambda *a, **k: registered.append(1) or real(*a, **k))
    circuit, _, check = spatial._fit("relaxed", store, calibration, no_markers(),
                                     profile_method="C")
    assert check["passed"] and registered
    registered.clear()
    divergent = dict(calibration, median_path_m=circuit.length / 2)
    with pytest.raises(spatial.ReferenceDivergenceError, match="median calibration path"):
        spatial._fit("relaxed", store, divergent, no_markers(), profile_method="C")
    assert registered == []


def test_a_stored_divergent_reference_is_not_reused():
    assert spatial.length_consistent({"length_ratio": 1.0 + REF_LENGTH_TOL / 2})
    assert not spatial.length_consistent({"length_ratio": 8660.4 / 5477.7})
    assert spatial.length_consistent({"reference_length_m": 8660.4})   # no ratio recorded
