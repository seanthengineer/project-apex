"""A recovered reference does not repair the scored laps' positions."""
from dataclasses import replace
from types import SimpleNamespace

import pytest

from apex.trackside import spatial


@pytest.mark.parametrize("tier", ["relaxed", "relaxed_any"])
def test_screen_before_relaxed_fit(monkeypatch, tier):
    from synthetic_laps import lap_set, store_of

    store = store_of(lap_set(others=4))
    bad = next(iter(store.laps))
    lap = store.laps[bad]
    store.laps[bad] = replace(lap, raw=replace(lap.raw, x=lap.raw.x + 1000))
    seen = []

    def fit(tier, store, calibration, *args):
        seen.append(calibration)
        return SimpleNamespace(), [], {}

    monkeypatch.setattr(spatial, "_fit", fit)
    result = spatial.build_tier(tier, store, [], {})
    assert bad not in seen[0]["geometry"]
    assert bad not in seen[0]["profile"]
    assert result.notes[0].code == "position_screen"
    tracks = {"B": object(), "C": object()}
    assert spatial.screened_tracks(result.calibration, bad, tracks) == {"B": tracks["B"]}
    assert "C" in tracks
    good = seen[0]["geometry"][0]
    assert spatial.screened_tracks(result.calibration, good, tracks) == tracks
