import numpy as np
import pytest

from scripts.trackside_visual_registration import _close, align

ROUTE = np.array([0j, 420 + 0j, 510 + 140j, 250 + 310j, 100 + 120j, 0j])


def test_visual_screen_recovers_similarity_and_checks_both_directions():
    rotation = np.exp(.3j)
    geographic = ROUTE * rotation + 500 + 200j
    geographic = _close(np.roll(geographic[:-1], 2)[::-1])
    scale, _, evidence = align(ROUTE, geographic, 1.0)
    assert abs(scale - rotation) < .005
    assert evidence["eligible"]
    # Add an outside detour to the source route.
    alternate = np.insert(geographic, 2, geographic[1] + 200 + 220j)
    assert not align(ROUTE, alternate, 1.0)[2]["eligible"]


def test_visual_screen_rejects_degenerate_and_reflected_routes():
    with pytest.raises(ValueError, match="Degenerate"):
        align(np.zeros(4), ROUTE, 1.0)
    assert not align(ROUTE, ROUTE.conjugate(), 1.0)[2]["eligible"]
