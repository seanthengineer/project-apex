"""Small, non-destructive data inspection helpers for raw FastF1 feeds."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

import pandas as pd


@dataclass(frozen=True)
class FeedSummary:
    samples: int
    missing_columns: tuple[str, ...]
    null_counts: dict[str, int]
    missing_timestamps: int
    duplicate_timestamps: int
    out_of_order_timestamps: int
    median_interval_s: float | None
    source_counts: dict[str, int]


def summarize_feed(frame: pd.DataFrame, expected: Sequence[str]) -> FeedSummary:
    """Summarize availability and Date cadence without changing sample alignment.

    'Out-of-order' counts strictly negative differences between consecutive
    non-null Date samples in original row order. Duplicate timestamps are
    counted separately. No claim is made about calibrated channel accuracy.
    """
    if "Date" not in frame.columns:
        raise ValueError("Feed must include a Date column")
    if not pd.api.types.is_datetime64_any_dtype(frame["Date"]):
        raise ValueError("Date must have a pandas datetime dtype")

    timestamps = frame["Date"]
    valid = timestamps.dropna()
    diffs = valid.diff().dt.total_seconds().dropna()
    positive_intervals = diffs[diffs > 0]

    missing = tuple(channel for channel in expected if channel not in frame.columns)
    observed = ("Date",) + tuple(channel for channel in expected if channel in frame.columns)
    null_counts = {name: int(frame[name].isna().sum()) for name in dict.fromkeys(observed)}
    sources = (
        {str(key): int(count) for key, count in frame["Source"].value_counts(dropna=False).items()}
        if "Source" in frame.columns
        else {}
    )

    return FeedSummary(
        samples=len(frame),
        missing_columns=missing,
        null_counts=null_counts,
        missing_timestamps=int(timestamps.isna().sum()),
        duplicate_timestamps=int(valid.duplicated().sum()),
        out_of_order_timestamps=int((diffs < 0).sum()),
        median_interval_s=(
            round(float(positive_intervals.median()), 6)
            if not positive_intervals.empty
            else None
        ),
        source_counts=sources,
    )
