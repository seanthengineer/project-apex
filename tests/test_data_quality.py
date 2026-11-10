"""Synthetic feed inspection tests. No live FastF1 network access required."""

import pandas as pd
import pytest

from apex.data_quality import summarize_feed


def test_regular_feed_reports_sample_cadence():
    frame = pd.DataFrame({
        "Date": pd.to_datetime([
            "2025-04-05 06:00:00.000",
            "2025-04-05 06:00:00.250",
            "2025-04-05 06:00:00.500",
        ]),
        "Speed": [280.0, 285.0, 290.0],
        "Source": ["car", "car", "car"],
    })
    result = summarize_feed(frame, ["Speed", "Brake"])
    assert result.samples == 3
    assert result.missing_columns == ("Brake",)
    assert result.null_counts == {"Date": 0, "Speed": 0}
    assert result.median_interval_s == pytest.approx(0.25)
    assert result.source_counts == {"car": 3}
    assert result.duplicate_timestamps == 0


def test_duplicate_and_out_of_order_stamps_flagged():
    frame = pd.DataFrame({
        "Date": pd.to_datetime([
            "2025-04-05 06:00:01",
            "2025-04-05 06:00:01",
            "2025-04-05 06:00:00",
            None,
        ]),
        "X": [1.0, 2.0, None, 4.0],
    })
    result = summarize_feed(frame, ["X"])
    assert result.missing_timestamps == 1
    assert result.duplicate_timestamps == 1
    assert result.out_of_order_timestamps == 1
    assert result.null_counts["X"] == 1


def test_missing_date_column_rejected():
    with pytest.raises(ValueError, match="Date"):
        summarize_feed(pd.DataFrame({"Speed": [1, 2]}), ["Speed"])


def test_nondatetime_date_rejected():
    with pytest.raises(ValueError, match="datetime"):
        summarize_feed(pd.DataFrame({"Date": ["not-a-date"]}), [])


def test_empty_timestamp_feed_reports_no_cadence():
    frame = pd.DataFrame({"Date": pd.to_datetime([]), "Source": []})
    result = summarize_feed(frame, [])
    assert result.samples == 0
    assert result.median_interval_s is None
