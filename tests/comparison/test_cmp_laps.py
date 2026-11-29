"""Lap cleaning in the M07 backend equals the published M05 rule (scripts/m05_analysis.py),
and the M06 dataset firewall refuses protected sessions before any data is requested."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

from apex.comparison.laps import clean_lap, prepare_laps

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "corners"))
from csynth import hand_lap  # noqa: E402


def _m05():
    spec = importlib.util.spec_from_file_location("m05_analysis",
                                                  ROOT / "scripts" / "m05_analysis.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(ROOT / "scripts"))
    spec.loader.exec_module(mod)
    return mod


def _frozen_lap(seed):
    """A lap with frozen feed frames (repeated speed, RPM, gear) and a stale run before an
    impossible jump, at random places."""
    rng = np.random.default_rng(seed)
    n = 80
    t = np.cumsum(rng.uniform(0.2, 0.3, n))
    v = 150 + 60 * np.sin(np.linspace(0, 6, n)) + rng.normal(0, 0.4, n).round()
    rpm = 9000 + 30 * np.arange(n) + rng.integers(0, 20, n)
    gear = np.clip((v // 45).astype(int), 2, 8)
    for i in rng.choice(np.arange(3, n - 6), 4, replace=False):
        k = rng.integers(2, 4)
        v[i:i + k], rpm[i:i + k], gear[i:i + k] = v[i], rpm[i], gear[i]
    j = 60
    v[j:j + 3] = v[j]
    rpm[j:j + 3] = rpm[j]
    gear[j:j + 3] = gear[j]
    v[j + 3] = v[j] + 30                                    # > 2.5 g jump
    tel, _ = hand_lap(t, v, np.full(n, 100.0), np.zeros(n, bool), gear=gear,
                      meta=dict(driver="SYN", lap_number=seed))
    from dataclasses import replace
    return replace(tel, rpm=rpm.astype(float))


@pytest.mark.parametrize("seed", range(6))
def test_clean_lap_matches_the_m05_rule(seed):
    m05 = _m05()
    tel = _frozen_lap(seed)
    clean, mask, rec = clean_lap(tel)
    ref_clean, ref_masks, ref_audit = m05.clean_laps({("SYN", seed): tel})
    assert np.array_equal(mask, ref_masks[("SYN", seed)])
    assert mask.sum() > 0
    assert np.array_equal(clean.car_t, ref_clean[("SYN", seed)].car_t)
    assert clean.meta["removed_car_t"] == ref_clean[("SYN", seed)].meta["removed_car_t"]
    assert rec["removed"] == int(ref_audit.removed.iloc[0])


def test_unusable_lap_is_reported_not_returned():
    n = 5
    t = np.arange(n) * 0.25
    tel, _ = hand_lap(t, np.full(n, 200.0), np.full(n, 100.0), np.zeros(n, bool))
    clean, mask, rec = clean_lap(tel)
    assert clean is None and not rec["usable"] and mask.sum() >= n - 2


def test_prepare_laps_legacy_keeps_raw_laps():
    tel = _frozen_lap(1)
    s = prepare_laps({("SYN", 1): tel}, legacy=True)
    assert s.laps[("SYN", 1)] is tel and s.legacy
    s2 = prepare_laps({("SYN", 1): tel})
    assert len(s2.laps[("SYN", 1)].car_t) < len(tel.car_t)


# ------------------------------------------------------------------ firewall
@pytest.mark.parametrize("year, event", [
    (2025, "Italian Grand Prix"), (2025, "Hungarian Grand Prix"), (2025, "Belgian Grand Prix"),
    (2025, "Monaco Grand Prix"), (2024, "Monaco Grand Prix"), (2025, "Sao Paulo Grand Prix"),
    (2023, "São Paulo Grand Prix"), (2021, "Italian Grand Prix"),
])
def test_firewall_refuses_protected_sessions_before_loading(year, event, monkeypatch):
    import apex.comparison.fastf1_adapter as f1

    def boom(*a, **k):
        raise AssertionError("FastF1 must not be touched for a protected session")

    import fastf1
    monkeypatch.setattr(fastf1, "get_session", boom)
    with pytest.raises(f1.ReservedAccessError):
        f1.open_session(year, event, cache_dir=ROOT / "data" / "cache", offline=True)


def test_engine_reports_protected_session_as_rejected(monkeypatch):
    import fastf1

    from apex.comparison import run_qualifying_comparison
    monkeypatch.setattr(fastf1, "get_session", lambda *a, **k: (_ for _ in ()).throw(
        AssertionError("not reached")))
    res = run_qualifying_comparison(2025, "Monaco Grand Prix", log=lambda *a: None)
    assert res.status == "rejected"
    assert [r.code for r in res.reasons] == ["protected_session"]
    assert res.battles == []


def test_incident_times_are_utc_even_when_no_message_has_a_clock():
    """Suzuka 2025: no incident message carries a clock time, so the parsed column was
    tz-naive and comparing it with UTC lap times raised TypeError."""
    import pandas as pd

    from apex.comparison.discovery import incidents_utc
    from apex.qualifying.laps import incidents_during, parse_incident_messages

    msgs = pd.DataFrame({"time_utc": [pd.Timestamp("2025-04-05 06:10:00", tz="UTC")],
                         "message": ["INCIDENT INVOLVING CAR 1 (VER) NOTED - TRACK LIMITS"]})
    inc = incidents_utc(parse_incident_messages(msgs, pd.Timedelta(hours=9)))
    t = pd.Timestamp("2025-04-05 06:00:00", tz="UTC")
    assert len(incidents_during(inc, "VER", t, t + pd.Timedelta(minutes=2))) == 0


# ------------------------------------------------------------------ classification provenance
class _FakeSession:
    """Mimics FastF1's fallback: it fills results from laps only if every Position is NaN."""

    def __init__(self, positions):
        import pandas as pd
        self.results = pd.DataFrame({"Position": positions, "DriverId": ["a", None]})

    def _calculate_quali_like_session_results(self, force=False):
        if self.results["Position"].isna().all() or force:
            self.results["Position"] = [1.0, 2.0]


def test_provenance_detects_fastf1_deriving_results_from_laps():
    """Codex cycle 2, finding 3: DriverId cannot tell official from lap-derived results."""
    import numpy as np

    from apex.comparison.fastf1_adapter import official_classification, watch_results_origin
    s = _FakeSession([np.nan, np.nan])
    watch_results_origin(s)
    s._calculate_quali_like_session_results()          # what Session.load() calls
    assert official_classification(s) is False


def test_provenance_accepts_official_results_despite_a_missing_identifier():
    from apex.comparison.fastf1_adapter import official_classification, watch_results_origin
    s = _FakeSession([1.0, 2.0])                       # one live-timing-only entrant: no id
    watch_results_origin(s)
    s._calculate_quali_like_session_results()
    assert official_classification(s) is True


def test_provenance_unknown_without_the_watch():
    from apex.comparison.fastf1_adapter import official_classification
    assert official_classification(_FakeSession([1.0, 2.0])) is None


def test_prepare_laps_with_no_laps_is_empty_not_an_error():
    s = prepare_laps({})
    assert s.laps == {} and len(s.eligibility) == 0 and "eligible" in s.eligibility
