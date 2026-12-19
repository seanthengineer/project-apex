"""Decisive qualifying battles for Trackside: comparable once both deciding laps are known.

Tier 1 runs research discovery (`apex.comparison.discovery.discover`) and keeps its result.
A battle whose two deciding laps are identified is comparable: status limited or complete,
whatever the classification verification (FIA verified where a document is registered,
otherwise provider reported). Research evidence that used to reject a battle becomes a note.
A battle is `rejected` only when a deciding lap cannot be identified.

Tier 2 applies when discovery cannot run, for example when the provider classification lists
two drivers at one position (`duplicate official positions`). The battles are then built from
the provider classification alone, from official positions:

    A  P1 vs P2, Q3 times
    B  the last driver advancing from Q2 vs the first eliminated in Q2, Q2 times
    C  the same boundary for Q1, Q1 times

For B and C the advancing set is the drivers at provider positions 1..n (n = the segment's
advancement count) and the eliminated set is positions n+1..E (E = drivers entering the
segment). The final position cannot stand in for the segment rank (P10 is decided by Q3 times
and P15 by Q2 times), so role A is the advancing driver with the slowest official segment time
and role B the eliminated driver with the fastest. Each deciding lap is the unique lap (in that
segment, when segments are known) whose provider lap time equals the official time.
A duplicated or missing position in 1..n (membership unclear), a missing time, an exact tie
for the slowest or fastest time, or no or several matching laps makes the battle rejected with
one sentence. A duplicate is never resolved by time order and a position is never invented.
"""
import logging

import pandas as pd

from apex.comparison.engine import fia_reasons, lap_evidence_reasons
from apex.comparison.fastf1_adapter import official_classification
from apex.qualifying import fastf1_adapter as qualifying
from apex.qualifying.rules import UnsupportedFormatError, knockout_format

from . import models as m
from .classification import MATCHED_BY_ROUND

LOG = logging.getLogger(__name__)

TITLES = {"A": "Pole position battle", "B": "Q3 advancement boundary",
          "C": "Q2 advancement boundary"}
SHORT = {
    "fia_unverified": "Classification not checked against an FIA document.",
    "fia_differs": "The provider classification differs from the FIA document.",
    "fia_boundary_disagrees": "FIA positions disagree at an advancement boundary.",
    "lap_not_identified": "A deciding lap could not be confirmed.",
    "lap_validity_unresolved": "A deletion with unclear evidence touches a deciding lap.",
    "deciding_lap_deleted": "A deciding lap is flagged as deleted.",
    "segment_not_corroborated": "The provider segment split is missing for a deciding lap.",
    "lap_segment_conflict": "A deciding lap's segment disagrees with the provider split.",
    "lap_spans_suspension": "A deciding lap overlaps a red flag period.",
    "lap_match_conflict": "A deciding lap matched with conflicting validity evidence.",
    "deletion_evidence_conflict": "An unresolved deletion names a battle driver.",
    "battle_needs_review": "The official result has an unresolved detail.",
}
LAP_NOTES = ("lap_deleted", "lap_validity_unverified", "unresolved_deletion")
ROLE_PAIRS = (("A", "lap_a", "rank_a"), ("B", "lap_b", "rank_b"))


def _battle(sid, code, segment, status, derivation, laps, reasons, classification):
    return m.Battle(battle_id=f"{sid}:{code}", code=code, title=TITLES[code], segment=segment,
                    derivation=derivation, status=status, lap_ids=laps, reasons=reasons,
                    classification=classification)


def _lap_notes(role_laps, names):
    """Notes a deciding lap carries itself (deleted, unverified), named by driver and lap."""
    out = []
    for role, lap in role_laps.items():
        for note in lap.reasons if lap else ():
            if note.code in LAP_NOTES:
                out.append(m.Reason(code=note.code, message=(
                    f"{names[role]} lap {lap.lap_number}: {note.message}")))
    return out


# ---------------------------------------------------------------------------- tier 1

def _unidentified(battle, role, lap):
    who = getattr(battle, f"driver_{role.lower()}") or f"Driver {role}"
    if lap is None:
        return f"No lap evidence for {who}."
    if lap.status == "unmatched":
        return f"No provider lap carries {who}'s official {battle.segment} time."
    if lap.status == "ambiguous":
        return f"Several provider laps carry {who}'s official {battle.segment} time."
    if lap.lap_number is None:
        return f"{who}'s deciding lap could not be identified."
    return f"{who}'s deciding lap is missing from the lap list."


def _tier1(sid, session, laps, discovery, source_ref):
    fver = discovery.fia
    verified = fver is not None and fver.source is not None and fver.status == "agree"
    origin, ref = ("fia_verified", fver.source.url) if verified else ("provider_reported",
                                                                        source_ref)
    provider = official_classification(session)
    result = []
    for battle in discovery.analysis.battles:
        if battle.category not in TITLES:
            continue
        ids, reasons, names, role_laps = {}, [], {}, {}
        for role, lap_attr, _ in ROLE_PAIRS:
            selected = getattr(battle, lap_attr)
            lap_id = (f"{sid}:{selected.driver_number}:{selected.lap_number}"
                      if selected is not None and selected.lap_number is not None else None)
            ids[role] = lap_id if lap_id in laps else None
            names[role] = getattr(battle, f"driver_{role.lower()}")
            role_laps[role] = laps.get(ids[role])
            if ids[role] is None and battle.status != "not_comparable":
                reasons.append(m.Reason(code="lap_not_identified", message=_unidentified(
                    battle, role, selected)))
        if battle.status == "not_comparable":
            reasons = [m.Reason(code="battle_not_comparable", message=(
                f"A battle driver set no official {battle.segment} time."))]
        rejected = bool(reasons)
        if not rejected:
            if not verified and provider is False:
                reasons.append(m.Reason(code="classification_derived", message=(
                    "The provider derived positions from lap times.")))
            elif not verified and provider is None:
                reasons.append(m.Reason(code="classification_origin_unknown", message=(
                    "Whether the provider classification is official is unknown.")))
            reasons += _research_notes(battle, discovery, fver)
            reasons += _lap_notes(role_laps, names)
        result.append(_battle(
            sid, battle.category, battle.segment,
            "rejected" if rejected else "limited" if reasons else "complete", "discovery", ids,
            reasons, m.Classification(
                source_ref=ref, verification=origin,
                ranks={"A": battle.rank_a, "B": battle.rank_b},
                tie_break=battle.tie_resolution if battle.tie else None)))
    return result


def _research_notes(battle, discovery, fver):
    notes, seen = [], set()
    try:
        reviewed = fia_reasons(fver) + lap_evidence_reasons(battle, discovery)
    except Exception:  # noqa: BLE001 - optional evidence never rejects a battle
        LOG.warning("Battle evidence notes unavailable for %s", battle.battle_id, exc_info=True)
        return [m.Reason(code="battle_notes_unavailable",
                         message="Some battle evidence could not be reviewed.")]
    for reason in reviewed:
        if reason.severity not in ("limited", "rejected") or reason.code in seen:
            continue
        seen.add(reason.code)
        LOG.info("%s %s: %s", battle.battle_id, reason.code, reason.message)
        notes.append(m.Reason(code=reason.code, message=SHORT.get(
            reason.code, "Qualifying evidence needs review.")))
    return notes


# ---------------------------------------------------------------------------- tier 2

def _count_word(count):
    return {2: "two", 3: "three"}.get(count, str(count))


def _position_problem(classification, position):
    """A rejection sentence when `position` is not held by exactly one driver."""
    held = int((classification["position"] == position).sum())
    if held == 0:
        return f"Provider classification has no driver at P{position}."
    if held > 1:
        return f"Provider classification lists {_count_word(held)} drivers at P{position}."
    return None


def _match_lap(sid, laps, row, segment, known):
    """(lap id, rejection sentence): the unique lap, in `segment` when segments are known,
    whose provider lap time equals the driver's official segment time."""
    official = row[f"{segment}_ms"]
    if pd.isna(official):
        return None, f"{row['driver']} has no official {segment} time."
    mine = [lap for lap in laps.values()
            if lap.driver_id == f"{sid}:{row['driver_number']}"
            and lap.timing.lap.value_ms == int(official)
            and (not known or lap.segment == segment)]
    if not mine:
        return None, f"No provider lap matches {row['driver']}'s official {segment} time."
    if len(mine) > 1:
        return None, f"Several provider laps match {row['driver']}'s official {segment} time."
    return mine[0].lap_id, None


def _side(sid, classification, laps, position, segment, known):
    """(driver row, lap id, rejection sentence) for the driver at one position."""
    problem = _position_problem(classification, position)
    if problem:
        return None, None, problem
    row = classification[classification["position"] == position].iloc[0]
    lap_id, problem = _match_lap(sid, laps, row, segment, known)
    return row, lap_id, problem


def _cutoff_sides(sid, classification, laps, segment, advance, field, known):
    """Deciding drivers of an advancement boundary, from the provider classification.

    Advancing = positions 1..advance, eliminated = positions advance+1..field (field is the
    number of drivers entering the segment). Role A is the advancing driver with the slowest
    official segment time, role B the eliminated driver with the fastest. Membership of the
    advancing set must be unambiguous: every position 1..advance is held by one driver
    (the boundary position is reported first). A tie for the slowest or fastest time, or a
    missing time, is rejected; nothing is ordered by guesswork."""
    positions = [advance, *range(1, advance)]
    for position in positions:
        problem = _position_problem(classification, position)
        if problem:
            return {"A": (None, None, problem), "B": (None, None, problem)}
    column = f"{segment}_ms"
    position = classification["position"]
    advancing = classification[position <= advance]
    eliminated = classification[(position > advance) & (position <= field)]
    sides = {}
    missing = advancing[advancing[column].isna()]
    if len(missing):
        row = missing.iloc[0]
        sides["A"] = (row, None, f"{row['driver']} has no official {segment} time.")
    else:
        slowest = advancing[advancing[column] == advancing[column].max()]
        sides["A"] = _extreme(sid, laps, slowest, segment, known, "slowest")
    timed = eliminated[eliminated[column].notna()]
    if not len(timed):
        sides["B"] = (None, None, f"No eliminated driver has an official {segment} time.")
    else:
        fastest = timed[timed[column] == timed[column].min()]
        sides["B"] = _extreme(sid, laps, fastest, segment, known, "fastest")
    return sides


def _extreme(sid, laps, candidates, segment, known, word):
    if len(candidates) > 1:
        return None, None, f"Two drivers tie for the {word} official {segment} time."
    row = candidates.iloc[0]
    lap_id, problem = _match_lap(sid, laps, row, segment, known)
    return row, lap_id, problem


def _tier2(sid, session, laps, source_ref, season, round_number):
    classification = qualifying.classification_from_session(session)
    entrants = len(session.results)
    try:
        fmt = knockout_format(entrants, season=season, round_number=round_number)
    except UnsupportedFormatError:
        fmt = None
    known = any(lap.segment is not None for lap in laps.values())
    result = []
    for code in ("A", "B", "C"):
        if code == "A":
            segment, high, low = "Q3", 1, 2
            sides = {role: _side(sid, classification, laps, pos, segment, known)
                     for role, pos in (("A", high), ("B", low))}
        elif fmt is None:
            segment = {"B": "Q2", "C": "Q1"}[code]
            result.append(_battle(
                sid, code, segment, "rejected", "provider_fallback", {"A": None, "B": None},
                [m.Reason(code="unsupported_format", message=(
                    f"Qualifying format is not recognised for {entrants} entrants."))],
                m.Classification(source_ref=source_ref, verification="provider_reported",
                                 ranks={"A": None, "B": None})))
            continue
        else:
            segment, entering = ("Q2", fmt.rule("Q1").advance) if code == "B" else ("Q1", entrants)
            high = fmt.rule(segment).advance
            low = high + 1
            sides = _cutoff_sides(sid, classification, laps, segment, high, entering, known)
        ids = {role: side[1] for role, side in sides.items()}
        problems = [m.Reason(code="lap_not_identified", message=side[2])
                    for side in sides.values() if side[2]]
        if len(problems) == 2 and problems[0].message == problems[1].message:
            problems = problems[:1]                     # one membership problem, said once
        names = {role: side[0]["driver"] if side[0] is not None else None
                 for role, side in sides.items()}
        reasons = problems or (
            [m.Reason(code="provider_classification",
                      message="Built from provider classification and segment times.")]
            + _lap_notes({role: laps[i] for role, i in ids.items()}, names))
        result.append(_battle(
            sid, code, segment, "rejected" if problems else "limited", "provider_fallback", ids,
            reasons, m.Classification(source_ref=source_ref, verification="provider_reported",
                                      ranks={"A": high, "B": low})))
    return result

# ---------------------------------------------------------------------------- historical

def _historical(sid, analysis, laps, session_reasons, source_ref):
    result = []
    for battle in analysis.battles:
        if battle.category not in TITLES:
            continue
        ids, reasons = {}, []
        for role, lap_attr, _ in ROLE_PAIRS:
            selected = getattr(battle, lap_attr)
            lap_id = (f"{sid}:{selected.driver_number}:{selected.lap_number}"
                      if selected is not None and selected.lap_number is not None else None)
            ids[role] = lap_id if lap_id in laps else None
            if ids[role] is None:
                reasons.append(m.Reason(code="lap_not_identified", message=_unidentified(
                    battle, role, selected)))
            elif selected.status != "matched":
                reasons.append(m.Reason(code="lap_match_conflict", message=SHORT[
                    "lap_match_conflict"]))
        rejected = bool(reasons) and any(i is None for i in ids.values())
        result.append(_battle(
            sid, battle.category, battle.segment,
            "rejected" if rejected else "limited", "discovery", ids,
            reasons + list(session_reasons), m.Classification(
                source_ref=source_ref, verification="provider_reported",
                ranks={"A": battle.rank_a, "B": battle.rank_b},
                tie_break=battle.tie_resolution if battle.tie else None)))
    return result


# ---------------------------------------------------------------------------- entry point

def build(sid, session, laps, discovery, source_ref, *, season, round_number, historical=None):
    """(battles, session notes). `laps` maps lap id to the inventory's m.Lap.

    historical: (analysis, notes) for an OpenF1 session, which brings its own battle analysis.

    A classification matched by round (classification.verify_round) shows that each official
    time is a lap, not that it decided the classification: every battle of such a session
    carries that reason and none is complete.
    """
    battles, notes = _build(sid, session, laps, discovery, source_ref, season=season,
                            round_number=round_number, historical=historical)
    if getattr(session, "classification_basis", None) == "round":
        battles = [battle.model_copy(update={
            "reasons": [*battle.reasons, MATCHED_BY_ROUND],
            "status": "limited" if battle.status == "complete" else battle.status})
            for battle in battles]
    return battles, notes


def _build(sid, session, laps, discovery, source_ref, *, season, round_number, historical):
    if historical is not None:
        analysis, notes = historical
        return (_historical(sid, analysis, laps, notes, source_ref) if analysis else []), []
    if discovery is not None:
        try:
            return _tier1(sid, session, laps, discovery, source_ref), []
        except Exception:  # noqa: BLE001 - fall back to the provider classification
            LOG.warning("Discovery battles unavailable for %s", sid, exc_info=True)
    try:
        return _tier2(sid, session, laps, source_ref, season, round_number), []
    except Exception:  # noqa: BLE001
        LOG.warning("Provider battles unavailable for %s", sid, exc_info=True)
        return [], [m.Reason(code="battles_unavailable",
                             message="Official battles are unavailable for this session.")]
