"""Tests operate on synthetic profiles, never on claimed F1 measurements."""
import math

import pytest

from apex.reports import comparison_report_markdown
from apex.time_delta import compare_segments, cumulative_time_delta, scan_exit_boundaries


def test_equal_profiles():
    assert cumulative_time_delta([0, 10, 20], [10, 10, 10], [10, 10, 10]) == [0, 0, 0]


def test_constant_speed_analytic():
    assert cumulative_time_delta([0, 50, 100], [10] * 3, [5] * 3)[-1] == pytest.approx(-10)


def test_partition_and_sign():
    r = compare_segments([0, 50, 100, 150, 200], [20] * 5, [10] * 5,
                         entry_m=0, exit_m=100, end_m=200)
    assert (r.corner_delta_s, r.downstream_delta_s, r.total_delta_s) == pytest.approx(
        (-5, -5, -10)
    )
    assert r.total_delta_s == pytest.approx(r.corner_delta_s + r.downstream_delta_s)


def test_off_grid():
    r = compare_segments([0, 100, 200], [20] * 3, [10] * 3,
                         entry_m=25, exit_m=75, end_m=175)
    assert r.total_delta_s == pytest.approx(-7.5)


@pytest.mark.parametrize(("x", "a", "b"), [
    ([0], [10], [10]),
    ([0, 0], [10, 10], [10, 10]),
    ([0, 10], [10], [10, 10]),
    ([0, 10], [10, 0], [10, 10]),
    ([0, 10], [10, -1], [10, 10]),
    ([0, math.inf], [10, 10], [10, 10]),
    ([0, 10], [math.nan, 10], [10, 10]),
])
def test_invalid_profiles(x, a, b):
    with pytest.raises(ValueError):
        cumulative_time_delta(x, a, b)


def test_invalid_boundaries():
    with pytest.raises(ValueError):
        compare_segments([0, 100], [10, 10], [20, 20],
                         entry_m=0, exit_m=100, end_m=100)


def test_exit_boundary_scan():
    r = scan_exit_boundaries([0, 50, 100, 150, 200], [20] * 5, [10] * 5,
                             entry_m=0, exits_m=[50, 100, 150], end_m=200)
    assert [v.corner_delta_s for v in r] == pytest.approx([-2.5, -5, -7.5])
    assert [v.total_delta_s for v in r] == pytest.approx([-10, -10, -10])


def test_duplicate_exit_rejected():
    with pytest.raises(ValueError):
        scan_exit_boundaries([0, 100], [10, 10], [20, 20],
                             entry_m=0, exits_m=[30, 30], end_m=100)


def test_report_provenance_and_disclaimer():
    r = compare_segments([0, 100, 200], [20] * 3, [10] * 3,
                         entry_m=0, exit_m=100, end_m=200)
    report = comparison_report_markdown(
        r, title="Synthetic check", provenance="Synthetic constant-speed data",
        alignment="Same distance grid", limitations="No actual F1 observations",
    )
    assert "Synthetic constant-speed data" in report
    assert "not causal evidence" in report
    with pytest.raises(ValueError):
        comparison_report_markdown(r, title="Invalid", provenance="",
                                   alignment="grid", limitations="none")
