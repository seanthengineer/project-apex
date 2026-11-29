"""M03 battle discovery as an in-memory step of the M07 backend.

The steps are those of scripts/m03_battle_discovery.py, unchanged in their rules: the FastF1
classification normalised to exact milliseconds; the knockout format from the classified field
size (apex.qualifying.rules); laps assigned to segments; race-control deletions matched to
laps; the lap validity audit; and analyse_qualifying, which ranks every segment independently
and locates the lap that set each official time. Nothing here reads a saved M03 table.

Differences from the M03 script, all explicit:
  * segment windows use apex.qualifying.laps.segment_windows; with allow_interruptions=True a
    red-flag 'Aborted' / restart stays inside its segment (documented M07 rule). Without it the
    M03 behaviour is reproduced exactly;
  * the FIA verification (apex.comparison.fia) runs for every session registered in
    data/reference/fia/sources.csv whose local transcription is present; otherwise the
    classification is labelled as not verified against an FIA document.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from apex.qualifying import (
    analyse_qualifying,
    assign_segments,
    compare_classifications,
    knockout_format,
    match_deletions,
    normalize_classification,
    parse_deletion_messages,
    validity_audit,
)
from apex.qualifying import fastf1_adapter as qfa
from apex.qualifying.battles import QualifyingAnalysis
from apex.qualifying.fia_document import read_transcription
from apex.qualifying.laps import decode_track_status, parse_incident_messages
from apex.qualifying.rules import KnockoutFormat

from .fastf1_adapter import driver_names
from .fia import FiaVerification, fia_classification, load_registry
from .fia import unavailable as fia_unavailable
from .fia import verify as verify_fia

SEGMENTS = ("Q1", "Q2", "Q3")


def incidents_utc(incidents: pd.DataFrame) -> pd.DataFrame:
    """Incident times as tz-aware UTC. parse_incident_messages yields a tz-naive column when no
    message carries a clock time (all NaT; found at Suzuka 2025), which cannot be compared with
    the UTC lap times."""
    out = incidents.copy()
    out["incident_utc"] = pd.to_datetime(out["incident_utc"], utc=True)
    return out


def session_label(year: int, event_name: str) -> str:
    """Battle-id prefix, identical to M03's (e.g. '2026-Azerbaijan Grand Prix-Q')."""
    return f"{year}-{event_name}-Q"


@dataclass
class Discovery:
    analysis: QualifyingAnalysis
    format: KnockoutFormat
    audit: pd.DataFrame                 # every provider lap with segment and validity
    deletions: pd.DataFrame
    race_control: pd.DataFrame
    incidents: pd.DataFrame
    windows: dict                       # segment -> start/end UTC, restarts
    classification_source: str
    crosscheck: pd.DataFrame
    fia_note: str
    notes: list = field(default_factory=list)
    fia: FiaVerification | None = None

    @property
    def interrupted_segments(self) -> list[str]:
        return [s for s, w in self.windows.items() if w["restarts"] > 0]


def discover(session, *, year: int, fia_dir: Path | None = None, supplemental=(),
             allow_interruptions: bool = True, registry: dict | None = None) -> Discovery:
    """Run M03 discovery on a loaded session. Raises UnsupportedFormatError,
    SegmentSequenceError or ValueError (session clock) for unsupported sessions."""
    event = str(session.event["EventName"])
    fmt = knockout_format(len(session.results), season=year,
                          round_number=int(session.event["RoundNumber"]))
    provider = normalize_classification(qfa.classification_from_session(session, SEGMENTS),
                                        SEGMENTS)
    windows = qfa.segment_windows_utc(session, SEGMENTS, allow_interruptions=allow_interruptions)
    gmt = qfa.gmt_offset(session)
    cls, crosscheck = provider.copy(), pd.DataFrame()
    source = "FastF1 results (not verified: no FIA document available)"
    src = (registry if registry is not None else load_registry()).get((year, event))
    if src is None:
        fver = fia_unavailable("no FIA final qualifying classification is registered for this "
                               "session (data/reference/fia/sources.csv)")
    elif fia_dir is None or not (Path(fia_dir) / src.transcription).exists():
        fver = fia_unavailable(f"{src.label} is registered, but its local transcription "
                               f"{src.transcription} is not present (scripts/m07_fia_fetch.py)")
    else:
        parsed = read_transcription(Path(fia_dir) / src.transcription)
        fia = fia_classification(parsed, provider, gmt_offset=gmt,
                                 session_start_utc=windows[SEGMENTS[0]]["start_utc"])
        fver = verify_fia(provider, parsed, fia, fmt, driver_names(session), src)
        crosscheck = compare_classifications(provider, fia, SEGMENTS)
        if fver.status != "agree":
            cls = fia.copy()            # documented M03 rule: the FIA document is authoritative
            # FastF1 entrants absent from the FIA sheet stay at the back only if FastF1 gives
            # them no time either (they took no part); a timed one makes analyse_qualifying
            # fail loudly, because the two records then disagree on who qualified
            extra = provider[~provider.driver_number.isin(fia.driver_number)].copy()
            times = [f"{s}_ms" for s in SEGMENTS]
            if len(extra) and extra[times].isna().all().all():
                extra["position"] = pd.array(range(len(fia) + 1, len(fia) + 1 + len(extra)),
                                             dtype="Int64")
                extra["status"] = "not on the FIA classification (no time)"
                cls = pd.concat([cls, extra[[c for c in cls.columns if c in extra.columns]]],
                                ignore_index=True)
        set_cols = ["driver_number"] + [f"{s}_set_utc" for s in SEGMENTS]
        cls = cls.drop(columns=[c for c in set_cols[1:] if c in cls.columns]).merge(
            fia[set_cols], on="driver_number", how="left")
        cls = cls[[c for c in fia.columns if c in cls.columns]]
        source = ("FastF1 results (agree with the FIA document)" if fver.status == "agree"
                  else "FIA document (authoritative; FastF1 differs)")
    fia_note = fver.source.label if fver.source is not None else fver.summary["note"]

    laps = qfa.laps_from_session(session)
    laps["segment"] = assign_segments(laps, {s: w["start_utc"] for s, w in windows.items()})
    rcm = qfa.race_control_frame(session)
    deletions = match_deletions(parse_deletion_messages(rcm, gmt), laps)
    audit = validity_audit(laps, deletions)
    audit["track_status_decoded"] = audit.track_status.map(decode_track_status)
    analysis = analyse_qualifying(cls, fmt, session_label=session_label(year, event),
                                  audit=audit, supplemental=supplemental)
    notes = list(analysis.notes)
    for s, w in windows.items():
        if w["restarts"]:
            notes.append(f"{s} was suspended {w['restarts']} time(s) by a red flag and "
                         "restarted; laps stay in their segment (M07 interruption rule)")
    return Discovery(analysis=analysis, format=fmt, audit=audit, deletions=deletions,
                     race_control=rcm, incidents=incidents_utc(parse_incident_messages(rcm, gmt)),
                     windows=windows, classification_source=source, crosscheck=crosscheck,
                     fia_note=fia_note, notes=notes, fia=fver)


def battle_lap_records(disc: Discovery) -> pd.DataFrame:
    """One row per battle lap, as M03's selected_laps table (lap evidence and conditions)."""
    from apex.qualifying.classification import format_ms
    from apex.qualifying.laps import incidents_during

    rows = []
    rcm, audit = disc.race_control, disc.audit
    for b in disc.analysis.battles:
        for side in ("a", "b"):
            lap = getattr(b, f"lap_{side}")
            if lap is None or lap.lap_number is None:
                continue
            row = audit[(audit.driver_number == lap.driver_number)
                        & (audit.lap_number == lap.lap_number)].iloc[0]
            flags = rcm[(rcm.category == "Flag") & (rcm.time_utc >= lap.lap_start_utc)
                        & (rcm.time_utc <= lap.lap_end_utc)]
            flags = flags[~flags.message.str.startswith("CLEAR")]
            rows.append({
                "battle_id": b.battle_id, "category": b.category, "role": side.upper(),
                "driver": lap.driver, "driver_number": lap.driver_number,
                "team": getattr(b, f"team_{side}"), "segment": lap.segment,
                "segment_rank": getattr(b, f"rank_{side}"),
                "official_time": format_ms(lap.official_ms), "official_ms": lap.official_ms,
                "official_set_utc": None if lap.official_set_utc is None
                else lap.official_set_utc.isoformat(),
                "provider_lap_number": lap.lap_number, "lap_time_ms": lap.lap_time_ms,
                "lap_start_utc": lap.lap_start_utc.isoformat(),
                "lap_end_utc": lap.lap_end_utc.isoformat(),
                "set_time_offset_s": round(lap.set_time_offset_s, 3)
                if lap.set_time_offset_s is not None else None,
                "set_time_check": lap.set_time_check, "selection_status": lap.status,
                "rc_deleted": lap.rc_deleted, "provider_deleted": lap.provider_deleted,
                "is_accurate": lap.is_accurate, "track_status": lap.track_status,
                "track_status_decoded": decode_track_status(lap.track_status),
                "rc_flags_during_lap": "; ".join(flags.message.tolist()),
                "steward_incidents_during_lap": " || ".join(incidents_during(
                    disc.incidents, lap.driver, lap.lap_start_utc, lap.lap_end_utc).message),
                "compound": lap.compound, "tyre_life_laps": lap.tyre_life,
                **{s: None if pd.isna(row[s]) else int(row[s])
                   for s in ("sector1_ms", "sector2_ms", "sector3_ms")},
                "notes": " | ".join(lap.notes)})
    return pd.DataFrame(rows)
