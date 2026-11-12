"""M03 decisive qualifying battle discovery (D-009).

Layers: sporting rules and formats (rules), official classification parsing, comparison and
independent segment ranking (classification), lap-level validity evidence and counted-lap
selection (laps), battle identification, margins and outputs (battles).
Only fastf1_adapter imports FastF1. All durations are exact integer milliseconds.

This package identifies battles and the laps that decided them. It makes no claim about
where on the lap a margin arose.
"""

from apex.qualifying.battles import (
    Battle,
    ComparisonRequest,
    QualifyingAnalysis,
    analyse_qualifying,
)
from apex.qualifying.classification import (
    compare_classifications,
    duration_to_ms,
    format_ms,
    normalize_classification,
    rank_segment,
)
from apex.qualifying.laps import (
    LapSelection,
    assign_segments,
    match_deletions,
    parse_deletion_messages,
    select_counted_lap,
    validity_audit,
)
from apex.qualifying.rules import (
    KnockoutFormat,
    SegmentRule,
    UnsupportedFormatError,
    knockout_format,
)

__all__ = [
    "Battle", "ComparisonRequest", "KnockoutFormat", "LapSelection", "QualifyingAnalysis",
    "SegmentRule", "UnsupportedFormatError", "analyse_qualifying", "assign_segments",
    "compare_classifications", "duration_to_ms", "format_ms", "knockout_format",
    "match_deletions", "normalize_classification", "parse_deletion_messages", "rank_segment",
    "select_counted_lap", "validity_audit",
]
