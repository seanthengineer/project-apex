"""Command-line runner: python -m apex.comparison --year 2026 --event "Azerbaijan Grand Prix"

Exit code 0 when the run is complete or limited, 2 when it is rejected. The full result is
written to outputs/generated/m07/<year>/<event>/ (session.json, report.md, per-battle folders).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from apex.comparison.contracts import QualifyingComparisonRequest
from apex.comparison.engine import run_qualifying_comparison


def parse(argv=None):
    p = argparse.ArgumentParser(prog="python -m apex.comparison",
                                description="APEX M07 qualifying comparison backend")
    p.add_argument("--year", type=int, required=True)
    p.add_argument("--event", required=True,
                   help="Grand Prix name (e.g. 'Japanese Grand Prix') or round number")
    p.add_argument("--battle", default="all", choices=("all", "A", "B", "C"))
    p.add_argument("--online", action="store_true",
                   help="allow FastF1 downloads (needs owner authorisation and a ledger entry)")
    p.add_argument("--output-dir", type=Path, default=None)
    p.add_argument("--cache-dir", type=Path, default=None)
    p.add_argument("--no-figures", action="store_true")
    p.add_argument("--timing-check", action="store_true",
                   help="also run the leave-one-team-out timing-line diagnostic (slow; it "
                        "never changes a verdict)")
    p.add_argument("--legacy-m04", action="store_true",
                   help="regression mode: reproduce the published M04 path")
    p.add_argument("--position-screen", action="store_true",
                   help="M08: screen calibration laps for position integrity before the "
                        "reference is built (off reproduces M07)")
    return p.parse_args(argv)


def main(argv=None) -> int:
    a = parse(argv)
    event = int(a.event) if a.event.isdigit() else a.event
    req = QualifyingComparisonRequest(year=a.year, event=event, battle=a.battle,
                                      offline=not a.online, output_dir=a.output_dir,
                                      cache_dir=a.cache_dir, figures=not a.no_figures,
                                      timing_check=a.timing_check,
                                      legacy_m04=a.legacy_m04,
                                      position_screen=a.position_screen)
    res = run_qualifying_comparison(request=req)
    print(f"status: {res.status}")
    for r in res.reasons:
        print(f"  {r.severity}: {r.code}: {r.message}")
    for b in res.battles:
        print(f"  battle {b.battle}: {b.status}")
    return 2 if res.status == "rejected" else 0


if __name__ == "__main__":
    sys.exit(main())
