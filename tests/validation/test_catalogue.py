"""Reserved-session guard (D1, D2): reserved circuits never reach development; sealed never."""

import pandas as pd
import pytest

from apex.validation.catalogue import (
    Release,
    ReservedAccessError,
    assert_access,
    file_sha256,
    session_role,
)
from apex.validation.fastf1_adapter import INTERIOR, labels, mask_interior


@pytest.mark.parametrize("year,event,loc,sess,role", [
    (2025, "Italian Grand Prix", "Monza", "Q", "validation"),
    (2025, "Hungarian Grand Prix", "Budapest", "Q", "validation"),
    (2025, "Belgian Grand Prix", "Spa-Francorchamps", "SQ", "validation"),
    (2025, "Monaco Grand Prix", "Monaco", "Q", "sealed"),
    (2025, "São Paulo Grand Prix", "São Paulo", "Q", "sealed"),
    (2023, "Italian Grand Prix", "Monza", "Q", "reserved-circuit"),
    (2019, "Brazilian Grand Prix", "São Paulo", "Q", "reserved-circuit"),
    (2025, "Japanese Grand Prix", "Suzuka", "Q", "development"),
    (2024, "Emilia Romagna Grand Prix", "Imola", "Q", "development"),
])
def test_roles(year, event, loc, sess, role):
    assert session_role(year, event, loc, sess) == role


def test_development_refuses_reserved_circuits_in_any_season():
    with pytest.raises(ReservedAccessError):
        assert_access(2021, "Hungarian Grand Prix", "Budapest", "Q", purpose="development")
    assert assert_access(2026, "Azerbaijan Grand Prix", "Baku", "Q",
                         purpose="development") == "development"


def test_sealed_refused_even_with_release(tmp_path):
    p = tmp_path / "freeze.md"
    p.write_text("frozen")
    rel = Release(p, file_sha256(p))
    with pytest.raises(ReservedAccessError):
        assert_access(2025, "Monaco Grand Prix", "Monaco", "Q", purpose="validation",
                      release=rel)


def test_validation_needs_matching_release(tmp_path):
    p = tmp_path / "freeze.md"
    p.write_text("frozen")
    with pytest.raises(ReservedAccessError):
        assert_access(2025, "Italian Grand Prix", "Monza", "Q", purpose="validation")
    bad = Release(p, "0" * 64)
    with pytest.raises(ReservedAccessError):
        assert_access(2025, "Italian Grand Prix", "Monza", "Q", purpose="validation",
                      release=bad)
    ok = Release(p, file_sha256(p))
    assert assert_access(2025, "Italian Grand Prix", "Monza", "Q", purpose="validation",
                         release=ok) == "validation"


def _laps():
    td = pd.to_timedelta
    return pd.DataFrame(dict(
        Driver=["AAA", "BBB"], LapNumber=[3, 4],
        Sector1SessionTime=td([100.0, 200.0], unit="s"),
        Sector2SessionTime=td([130.0, 230.0], unit="s"),
        Sector1Time=td([30.0, 30.0], unit="s"), Sector2Time=td([30.0, 30.002], unit="s"),
        Sector3Time=td([25.0, 25.0], unit="s")))


def test_mask_interior_and_label_branch():
    laps = _laps()
    m = mask_interior(laps)
    assert all(m[c].isna().all() for c in INTERIOR)
    assert not laps[list(INTERIOR)].isna().any().any()       # pristine table untouched
    lab = labels(laps)
    assert lab.label_available.tolist() == [True, False]     # 2 ms inconsistency excluded
    assert lab.label_duration.iloc[0] == pytest.approx(30.0)
