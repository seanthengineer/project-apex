"""M07 single-lap comparison rules, status aggregation and the request contract."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from apex.comparison.analysis import (
    GAPS,
    categorical_verdict,
    profile_label,
    duration_verdict,
    speed_on,
    speed_verdict,
    split_consistency,
    state_on,
    station_verdict,
    unresolved_zone_summary,
)
from apex.comparison.contracts import (
    REASONS,
    BattleResult,
    ComparisonResult,
    QualifyingComparisonRequest,
    Reason,
    status_from,
)
from apex.corners.telemetry import drop_samples

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "corners"))
from csynth import hand_lap  # noqa: E402


# ------------------------------------------------------------------ verdicts
@pytest.mark.parametrize("deltas, expected", [
    ([3.0, 2.5, 4.0, 3.1], "A higher"),
    ([-3.0, -2.5, -4.0, -3.1], "B higher"),
    ([3.0, 1.5, 4.0, 3.1], "method-dependent"),        # clears only under some methods
    ([3.0, -2.5, 4.0, 3.1], "method-dependent"),       # methods disagree on sign
    ([0.5, -0.5, 0.2, 0.1], "within resolution"),
    ([3.0, np.nan, 4.0, 3.1], "unsupported"),          # one method unsupported
])
def test_speed_verdict(deltas, expected):
    assert speed_verdict(deltas) == expected


def _brackets(rows):
    return pd.DataFrame(rows, columns=["lo_a", "hi_a", "lo_b", "hi_b"])


def test_station_verdict_needs_every_method_and_one_direction():
    later = _brackets([(110, 120, 90, 100)] * 4)
    assert station_verdict(later) == "A later"
    earlier = _brackets([(80, 90, 95, 105)] * 4)
    assert station_verdict(earlier) == "A earlier"
    # Codex plan review, finding 7: disjoint within each method but the ORDER reverses
    # between methods (midpoint differences -10 and +10 m) must not be called an order.
    reversed_ = _brackets([(110, 115, 95, 100), (110, 115, 95, 100),
                           (85, 90, 95, 100), (85, 90, 95, 100)])
    assert station_verdict(reversed_) == "unresolved"
    overlap = _brackets([(95, 105, 90, 100)] * 4)
    assert station_verdict(overlap) == "unresolved"
    missing = _brackets([(110, 120, 90, 100)] * 3 + [(np.nan, np.nan, 90, 100)])
    assert station_verdict(missing) == "unsupported"
    assert station_verdict(_brackets([(110, 120, 90, 100)] * 3)) == "unsupported"


def test_duration_verdict():
    assert duration_verdict(1.0, 1.2, 0.6, 0.8) == "A longer"
    assert duration_verdict(0.6, 0.8, 1.0, 1.2) == "B longer"
    assert duration_verdict(0.6, 1.0, 0.8, 1.2) == "overlapping"
    assert duration_verdict(np.nan, 1.0, 0.8, 1.2) == "unsupported"


# ------------------------------------------------------------------ reading at stations
def _lap(n=12, dt=0.25, v=180.0):
    """Speeds rise 1 km/h per sample: constant speed, RPM and gear would be flagged as a
    frozen feed by the M04 stale-sample rule."""
    t = np.arange(n) * dt
    tel, x = hand_lap(t, v + np.arange(n), np.full(n, 100.0), np.zeros(n, bool),
                      gear=np.array([3] * 6 + [4] * (n - 6)))
    return tel, x


def test_speed_on_reads_between_adjacent_samples():
    tel, x = _lap()
    v, sup = speed_on(tel, x, [0.5 * (x[2] + x[3])], GAPS)
    assert sup[0] == "ok" and v[0] == pytest.approx(182.5)


def test_speed_on_never_bridges_removed_samples():
    tel, x = _lap()
    mask = np.zeros(len(x), bool)
    mask[[4, 5]] = True
    clean = drop_samples(tel, mask)
    xs = np.delete(x, [4, 5])
    v, sup = speed_on(clean, xs, [x[4]], GAPS)
    assert np.isnan(v[0]) and sup[0] == "bridged"


def test_speed_on_rejects_a_natural_feed_gap_above_the_cadence_limit():
    """Codex plan review, finding 9: a 110 m bracket from a natural feed gap is not 'ok'."""
    t = np.array([0.0, 0.25, 0.5, 1.6, 1.85])           # 1.1 s gap, nothing removed
    tel, x = hand_lap(t, 180.0 + np.arange(5.0), np.full(5, 100.0), np.zeros(5, bool))
    v, sup = speed_on(tel, x, [0.5 * (x[2] + x[3])], GAPS)
    assert np.isnan(v[0]) and sup[0] == "cadence"
    v, sup = speed_on(tel, x, [x[3]], GAPS)              # an exact sample hit is kept
    assert sup[0] == "ok" and v[0] == pytest.approx(183.0)
    v, sup = speed_on(tel, x, [0.5 * (x[2] + x[3])], None)  # legacy M04 reading
    assert sup[0] == "ok"


def test_state_on_returns_a_gear_only_inside_one_state():
    tel, x = _lap()
    assert state_on(tel, x, tel.gear, 0.5 * (x[1] + x[2])) == 3
    assert np.isnan(state_on(tel, x, tel.gear, 0.5 * (x[5] + x[6])))   # 3 -> 4 transition
    assert state_on(tel, x, tel.gear, x[8]) == 4                          # exact hit
    mask = np.zeros(len(x), bool)
    mask[2] = True
    clean = drop_samples(tel, mask)
    xs = np.delete(x, [2])
    assert np.isnan(state_on(clean, xs, clean.gear, x[2]))               # across removed


# ------------------------------------------------------------------ zone times, consistency
def test_zone_times_are_never_promoted_in_default_mode():
    zs = pd.DataFrame(dict(zone_id=[1, 2], zone=["T1", "T2"], primary_delta_ms=[900.0, 5.0],
                           min_delta_ms=[850.0, -5.0], max_delta_ms=[950.0, 10.0],
                           method_spread_ms=[100.0, 15.0], indicative_sd_ms=[80.0, 80.0],
                           same_sign=[True, False], status=["indicative", "unresolved"]))
    out = unresolved_zone_summary(zs)
    assert set(out.status) == {"unresolved"}
    assert "indicative_sd_ms" not in out
    assert out.primary_delta_ms.tolist() == [900.0, 5.0]     # estimates kept, not hidden


def test_consistency_failures_split_into_blocking_and_local():
    cons = pd.DataFrame(dict(check=[
        "official sectors sum to the official lap difference", "zones partition [0, L]",
        "zone deltas sum to the lap model delta (D)",
        "D reproduces official S1/S2/finish gaps within 1.0 ms",
        "every zone has descriptors for both laps", "D registration monotone (X lap 1)"],
        passed=[True, False, True, True, False, False], detail=[""] * 6))
    block, local = split_consistency(cons)
    assert set(block.check) == {"zones partition [0, L]", "D registration monotone (X lap 1)"}
    assert list(local.check) == ["every zone has descriptors for both laps"]


# ------------------------------------------------------------------ contract
def test_status_aggregation():
    assert status_from([]) == "complete"
    assert status_from([Reason("zone_times_unresolved", "x")]) == "complete"
    assert status_from([Reason("telemetry_gaps", "x"), Reason("zone_times_unresolved", "")]) \
        == "limited"
    assert status_from([Reason("telemetry_gaps", "x"), Reason("missing_telemetry", "")]) \
        == "rejected"
    with pytest.raises(ValueError):
        Reason("not_a_code", "x")
    assert all(sev in ("rejected", "limited", "note") for sev, _ in REASONS.values())


def _b(status):
    return BattleResult(battle="A", battle_id="x:A", title="t", segment="Q3", status=status,
                        reasons=[])


def test_session_status_from_battles():
    req = QualifyingComparisonRequest(year=2026, event="Azerbaijan Grand Prix")
    assert ComparisonResult(req, {}, [_b("complete")] * 3).status == "complete"
    assert ComparisonResult(req, {}, [_b("complete"), _b("limited")]).status == "limited"
    assert ComparisonResult(req, {}, [_b("complete"), _b("rejected")]).status == "limited"
    assert ComparisonResult(req, {}, [_b("rejected")] * 2).status == "rejected"
    assert ComparisonResult(req, {}, []).status == "rejected"
    assert ComparisonResult(req, {}, [_b("complete")],
                            [Reason("protected_session", "x")]).status == "rejected"


@pytest.mark.parametrize("kw, err", [
    (dict(battle="D"), ValueError), (dict(battle="P2vP3"), ValueError),
    (dict(year="2026"), TypeError), (dict(year=True), TypeError), (dict(event=" "), ValueError),
])
def test_invalid_requests_are_refused(kw, err):
    base = dict(year=2026, event="Azerbaijan Grand Prix")
    with pytest.raises(err):
        QualifyingComparisonRequest(**{**base, **kw})


def test_request_battles():
    assert QualifyingComparisonRequest(2026, "X").battles == ("A", "B", "C")
    assert QualifyingComparisonRequest(2026, "X", battle="B").battles == ("B",)
    assert QualifyingComparisonRequest(2026, 17).offline is True    # cache-only by default


# ------------------------------------------------------------------ Codex cycle 2, findings 6-8
def test_speed_clearing_under_three_methods_only_is_not_within_resolution():
    assert speed_verdict([3, 3, 3, 1]) == "method-dependent"
    assert speed_verdict([1, 1.5, 0.5, 1.9]) == "within resolution"


def test_state_on_respects_the_cadence_limit():
    t = np.array([0.0, 0.25, 0.5, 1.5, 1.75])          # 1 s gap, same gear on both sides
    tel, x = hand_lap(t, 180.0 + np.arange(5.0), np.full(5, 100.0), np.zeros(5, bool),
                      gear=np.full(5, 4))
    mid = 0.5 * (x[2] + x[3])
    assert np.isnan(state_on(tel, x, tel.gear, mid, GAPS))
    assert state_on(tel, x, tel.gear, mid, None) == 4       # legacy reading


@pytest.mark.parametrize("pairs, expected", [
    ([(3, 2)] * 4, "differs"), ([(3, 3)] * 4, "same"),
    ([(3, 2), (3, 2), (3, 3), (3, 2)], "method-dependent"),
    ([(3, 2), (3, 2), (3, np.nan), (3, 2)], "unsupported"),
    # Codex cycle 3, finding 5: unequal under every method, but the pair swaps
    ([(3, 2), (2, 3), (3, 2), (3, 2)], "method-dependent"),
])
def test_gear_verdict_needs_every_method(pairs, expected):
    assert categorical_verdict(pairs) == expected


@pytest.mark.parametrize("seps, expected", [
    ([1, 1, 1, 1], "persists"),
    ([1, np.nan, 1, np.nan], "persists (2 of 4 stations unsupported or method-dependent)"),
    ([np.nan, 1, 1], "exit-unsupported (1 of 3 stations unsupported or method-dependent)"),
    ([0, 0, 1], "emerges"),
    # Codex cycle 3, finding 5: one supported station cannot show a profile
    ([1, np.nan, np.nan, np.nan],
     "insufficient support (3 of 4 stations unsupported or method-dependent)"),
])
def test_profile_label_reports_unsupported_stations(seps, expected):
    assert profile_label(seps) == expected


def test_parity_gate_fails_on_any_difference_or_absence():
    """Codex cycle 2, finding 10 and cycle 3, finding 6."""
    import importlib.util
    root = Path(__file__).resolve().parents[2]
    spec = importlib.util.spec_from_file_location("m07v",
                                                  root / "scripts" / "m07_verification.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    ok = {t: "identical" for t in m.PARITY_TABLES}
    rows = [dict(status_all="limited", status_alone="limited", reasons_equal=True, **ok),
            dict(status_all="limited", status_alone="complete", reasons_equal=True, **ok),
            dict(status_all="limited", status_alone="limited", reasons_equal=False, **ok),
            dict(status_all="limited", status_alone="limited", reasons_equal=True,
                 **dict(ok, corners="DIFFERENT")),
            dict(status_all="limited", status_alone="limited", reasons_equal=True,
                 **dict(ok, downstream="absent"))]
    assert list(m.parity_failures(pd.DataFrame(rows)).index) == [1, 2, 3, 4]


def test_primary_monotonicity_is_judged_over_the_official_lap():
    """Montreal 2026 BOR lap 11: a smoothing end effect after the finish line (inside the
    padding, never analysed) failed the whole-window M04 check. A recession inside the lap
    still fails."""
    from types import SimpleNamespace

    import numpy as np
    import pandas as pd

    from apex.comparison.analysis import monotone_within_lap

    t = np.linspace(-1.0, 11.0, 121)                      # lap from t=0 to t=10, padded 1 s
    def pa_with(sigma):
        tr = SimpleNamespace(t=t, sigma=sigma)
        tel = SimpleNamespace(raw=SimpleNamespace(anchors=SimpleNamespace(t_start=0.0,
                                                                          t_end=10.0)))
        return SimpleNamespace(tracks={"A": {"D": tr}}, tel={"A": tel}, labels={"A": "X lap 1"})
    cons = pd.DataFrame([dict(check="D registration monotone (X lap 1)", passed=False,
                              detail="")])
    after = 100.0 * t
    after[t > 10.5] = after[t <= 10.5][-1] - 0.05 * np.arange(1, (t > 10.5).sum() + 1)
    out = monotone_within_lap(cons, pa_with(after))
    assert bool(out.passed.iloc[0]) and "outside it" in out.detail.iloc[0]
    inside = 100.0 * t
    inside[50] = inside[49] - 1.0
    out = monotone_within_lap(cons, pa_with(inside))
    assert not bool(out.passed.iloc[0]) and "NOT monotone" in out.detail.iloc[0]



def test_conditions_are_never_limitations_by_themselves():
    """M07 final rules: red flags, yellow flags and wet conditions are context (notes)."""
    for code in ("red_flag_context", "red_flag_interrupted_attempt", "yellow_flag_regions",
                 "wet_conditions", "tyre_compounds_differ"):
        assert status_from([Reason(code, "x")]) == "complete", code
    for code in ("segment_interrupted", "yellow_flag_exposure", "wet_tyres"):
        assert code not in REASONS
