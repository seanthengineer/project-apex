"""Request and result contract of the M07 qualifying comparison backend.

A run is one Grand Prix qualifying session (always FastF1 session 'Q') and one or all of the
primary D-009 battles: A (pole, Q3 laps), B (Q3 advancement, Q2 laps), C (Q2 advancement, Q1
laps). Every battle ends in exactly one status:

  complete  supported session, verified deciding laps, usable telemetry and calibration
  limited   analysed, with an explicit material data or interpretation limitation
  rejected  not analysed; a specific reason says why (nothing is substituted)

Reasons carry a stable machine-readable code (REASONS) and a plain-English message, so that a
caller (or a future application) never has to read console output.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from apex.qualifying.battles import ComparisonRequest

PRIMARY_BATTLES = ("A", "B", "C")
STATUSES = ("complete", "limited", "rejected")

# code -> (severity, short description). Severity "rejected" or "limited" sets the status;
# "note" is recorded without changing it.
REASONS: dict[str, tuple[str, str]] = {
    # session level
    "protected_session": ("rejected", "reserved validation or sealed-test session (M06 firewall)"),
    "session_unavailable": ("rejected", "session could not be loaded (offline cache or provider)"),
    "unsupported_format": ("rejected", "qualifying format or field size not supported"),
    "segment_sequence": ("rejected", "session-status events do not map onto Q1/Q2/Q3 by rule"),
    "session_clock": ("rejected", "laps cannot be placed on the UTC clock"),
    "race_control_missing": ("rejected", "no race-control messages for the session"),
    "discovery_error": ("rejected", "battle discovery failed for another reason"),
    "no_telemetry_session": ("rejected", "the session has no car or position telemetry"),
    "classification_unavailable": ("rejected", "no official classification (FastF1 would derive "
                                               "it from lap times, making lap matching circular)"),
    # battle level: rejected
    "battle_not_comparable": ("rejected", "a battle driver has no official time in the segment"),
    "lap_not_identified": ("rejected", "the deciding lap is unmatched, ambiguous or its set "
                                       "time disagrees"),
    "deciding_lap_deleted": ("rejected", "the lap carrying the official time is flagged deleted"),
    "lap_validity_unresolved": ("rejected", "a race-control deletion with contradictory evidence "
                                            "touches the deciding lap"),
    "lap_segment_conflict": ("rejected", "the deciding lap's segment disagrees with FastF1's own "
                                         "segment split"),
    "lap_spans_suspension": ("rejected", "the deciding lap overlaps a red-flag suspension"),
    "lap_identity_mismatch": ("rejected", "FastF1 lap does not carry the official time"),
    "lap_anchor_missing": ("rejected", "an official timing event of a deciding lap is missing"),
    "internal_inconsistency": ("rejected", "a blocking internal consistency check failed"),
    "missing_sector_times": ("rejected", "official sector times missing or inconsistent"),
    "missing_telemetry": ("rejected", "no car or position telemetry for a deciding lap"),
    "unusable_after_cleaning": ("rejected", "too few reliable car samples after cleaning"),
    "insufficient_calibration": ("rejected", "too few independent calibration laps or teams"),
    "reference_divergent": ("rejected", "the circuit reference is physically inconsistent"),
    "registration_incomplete": ("rejected", "a registration method does not reconstruct the "
                                            "whole lap (M06 failure mode)"),
    "analysis_error": ("rejected", "the corner analysis failed"),
    "output_conflict": ("rejected", "the output folder exists and was not written by the "
                                    "backend"),
    "output_error": ("rejected", "the outputs could not be written"),
    "legacy_not_applicable": ("rejected", "legacy M04 replay is defined for Baku 2026 only"),
    # battle level: limited
    "battle_needs_review": ("limited", "M03 flagged the battle for review"),
    "lap_match_conflict": ("limited", "lap matched with conflicting validity evidence"),
    "deletion_evidence_conflict": ("limited", "a race-control deletion for a battle driver is "
                                              "unmatched, ambiguous or contradicts its lap"),
    "markers_unavailable": ("limited", "corner or marshal-sector markers unavailable"),
    "partial_coverage": ("limited", "a registration does not cover the whole lap: the "
                                  "uncovered start or finish section is not analysed"),
    "markers_mismatch": ("rejected", "circuit markers do not belong to the session's "
                                    "circuit (identity or geometry)"),
    "reference_profile_filled": ("limited", "part of the reference speed profile that defines "
                                            "the zones had fewer than 3 supporting laps"),
    "reference_phase_thin": ("note", "a reference entry or exit station rests on fewer than 3 "
                                     "calibration laps"),
    "clock_anchor_mismatch": ("limited", "session-status and race-control clock events differ "
                                         "in number, so ordinal pairing may mispair them"),
    "segment_not_corroborated": ("limited", "FastF1's own segment split is unavailable for a "
                                            "deciding lap"),
    "race_control_unavailable": ("limited", "no race-control messages: validity and local "
                                            "flags cannot be checked"),
    "lap_not_alignment_eligible": ("limited", "a deciding lap fails an alignment-quality rule"),
    "telemetry_gaps": ("limited", "material removed samples or long sampling gaps"),
    "consistency_check_failed": ("limited", "an internal consistency check failed"),
    "thin_calibration": ("limited", "calibration set smaller than the preferred size"),
    "figures_unavailable": ("limited", "figures could not be drawn"),
    # notes
    "fia_unverified": ("limited", "classification not verified against an FIA final qualifying "
                                  "classification document"),
    "fia_boundary_disagrees": ("limited", "FIA positions do not follow the knockout format "
                                          "re-derived from the FIA times"),
    "fia_differs": ("note", "FastF1 classification differs from the FIA document; the FIA "
                            "document is used"),
    "red_flag_context": ("note", "red-flag timeline of the battle segment against the two "
                                "drivers' laps (context, not a limitation)"),
    "red_flag_interrupted_attempt": ("note", "a battle driver's lap was in progress when "
                                            "the red flag was shown; the official result "
                                            "stands on the laps completed"),
    "yellow_flag_regions": ("note", "zones a deciding lap passed under a local flag; those "
                                   "zones are marked, the rest are unaffected"),
    "wet_conditions": ("note", "intermediate or wet tyres, or rainfall, during a deciding "
                              "lap (recorded context)"),
    "tyre_compounds_differ": ("note", "the two deciding laps used different compounds in "
                                     "wet conditions"),
    "fia_verified": ("note", "classification compared field by field with the FIA document"),
    "classification_origin_unknown": ("limited", "whether the classification is official or "
                                                 "derived from laps is unknown"),
    "track_status_not_green": ("note", "a yellow was shown somewhere during a deciding lap"),
    "zone_times_unresolved": ("note", "corner time allocation unresolved"),
    "calibration_screened": ("note", "calibration laps excluded by the M08 position-integrity "
                                     "screen before the reference was built"),


}


@dataclass(frozen=True)
class Reason:
    code: str
    message: str

    def __post_init__(self):
        if self.code not in REASONS:
            raise ValueError(f"unknown reason code {self.code!r}")

    @property
    def severity(self) -> str:
        return REASONS[self.code][0]

    def to_dict(self) -> dict:
        return {"code": self.code, "severity": self.severity, "message": self.message}


def _rel(path) -> str | None:
    """A path relative to the repository (never an absolute local path in a record)."""
    if path is None:
        return None
    root = Path(__file__).resolve().parents[3]
    try:
        return Path(path).resolve().relative_to(root).as_posix()
    except ValueError:
        return Path(path).name


def status_from(reasons) -> str:
    sev = {r.severity for r in reasons}
    return "rejected" if "rejected" in sev else "limited" if "limited" in sev else "complete"


@dataclass(frozen=True)
class QualifyingComparisonRequest:
    year: int
    event: str | int
    battle: str = "all"                 # "all", "A", "B" or "C"
    offline: bool = True                # cache only; online needs explicit owner authority
    output_dir: Path | None = None      # default outputs/generated/m07/<year>/<event>/
    cache_dir: Path | None = None       # default data/cache
    figures: bool = True
    timing_check: bool = False          # opt-in diagnostic: leave-one-team-out timing-line
                                        # error of method D (about 15-25 min per session)
    legacy_m04: bool = False            # regression mode: the published M04 path exactly
    position_screen: bool = False       # M08 opt-in: screen calibration laps for position
                                        # integrity before the reference (off = M07 exactly)
    supplemental: tuple[ComparisonRequest, ...] = ()   # explicitly approved extras only

    def __post_init__(self):
        if self.battle not in ("all", *PRIMARY_BATTLES):
            raise ValueError(f"battle must be 'all', 'A', 'B' or 'C', not {self.battle!r}")
        if not isinstance(self.year, int) or isinstance(self.year, bool):
            raise TypeError("year must be an integer season")
        if isinstance(self.event, str) and not self.event.strip():
            raise ValueError("event must name a Grand Prix or give its round number")
        if self.position_screen and self.legacy_m04:
            raise ValueError("the M08 position screen is not defined for the legacy M04 replay")

    @property
    def battles(self) -> tuple[str, ...]:
        return PRIMARY_BATTLES if self.battle == "all" else (self.battle,)


@dataclass
class BattleResult:
    battle: str                         # "A", "B", "C" or "S1", ...
    battle_id: str
    title: str
    segment: str | None
    status: str
    reasons: list[Reason]
    drivers: dict = field(default_factory=dict)     # role -> {driver, team, lap, official_ms}
    official: dict = field(default_factory=dict)    # times, margin, sector deltas
    summary: dict = field(default_factory=dict)     # headline numbers for the report
    tables: dict[str, pd.DataFrame] = field(default_factory=dict)
    figures: list[Path] = field(default_factory=list)
    output_dir: Path | None = None
    analysis: object | None = field(default=None, repr=False)   # in memory only

    def to_dict(self) -> dict:
        return {"battle": self.battle, "battle_id": self.battle_id, "title": self.title,
                "segment": self.segment, "status": self.status,
                "reasons": [r.to_dict() for r in self.reasons], "drivers": self.drivers,
                "official": self.official, "summary": self.summary,
                "tables": sorted(self.tables), "figures": [p.name for p in self.figures],
                "output_dir": _rel(self.output_dir)}


@dataclass
class ComparisonResult:
    request: QualifyingComparisonRequest
    session: dict                       # provenance, format, windows, classification source
    battles: list[BattleResult]
    reasons: list[Reason] = field(default_factory=list)   # session-level
    output_dir: Path | None = None
    # in memory only (M09): the prepared session (FastF1 session, discovery, lap store, race
    # control, markers) so a downstream analysis reuses it instead of preparing it again;
    # never serialised (to_dict ignores it)
    context: dict = field(default_factory=dict, repr=False, compare=False)

    @property
    def status(self) -> str:
        """rejected if the session failed or every battle was rejected; complete if every
        battle is complete; otherwise limited."""
        if status_from(self.reasons) == "rejected" or not self.battles:
            return "rejected"
        st = {b.status for b in self.battles}
        if st == {"rejected"}:
            return "rejected"
        return "complete" if st == {"complete"} else "limited"

    def battle(self, key: str) -> BattleResult:
        for b in self.battles:
            if b.battle == key:
                return b
        raise KeyError(key)

    def to_dict(self) -> dict:
        r = self.request
        return {"request": {"year": r.year, "event": r.event, "battle": r.battle,
                            "offline": r.offline, "legacy_m04": r.legacy_m04,
                            "timing_check": r.timing_check,
                            # M08 opt-in, recorded only when on (M07 records unchanged)
                            **({"position_screen": True} if r.position_screen else {})},
                "status": self.status, "reasons": [x.to_dict() for x in self.reasons],
                "session": self.session, "battles": [b.to_dict() for b in self.battles],
                "output_dir": _rel(self.output_dir)}
