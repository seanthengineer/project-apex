"""M07 Multi-Season Qualifying Comparison Backend (D-010).

One call connects M03 battle discovery to the M04 corner atlas in memory, with the M05
frozen-frame and gap-aware rules, for any supported Grand Prix qualifying session:

    from apex.comparison import run_qualifying_comparison
    result = run_qualifying_comparison(year=2026, event="Azerbaijan Grand Prix", battle="all",
                                       offline=True)

Command line: python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix"
Only fastf1_adapter imports FastF1. Development analysis; nothing here is independently
validated, and corner time allocation is reported as unresolved unless it clears the rule.
"""

from apex.comparison.contracts import (
    PRIMARY_BATTLES,
    REASONS,
    BattleResult,
    ComparisonResult,
    QualifyingComparisonRequest,
    Reason,
)
from apex.comparison.engine import run_qualifying_comparison

__all__ = ["PRIMARY_BATTLES", "REASONS", "BattleResult", "ComparisonResult",
           "QualifyingComparisonRequest", "Reason", "run_qualifying_comparison"]
