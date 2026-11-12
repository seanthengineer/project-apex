"""Decisive qualifying battles (D-009): identification, margins and structured outputs.

Categories (knockout format with three segments S1, S2, S3, e.g. Q1/Q2/Q3):
    A  pole battle            S3 rank 1 vs S3 rank 2, S3 laps
    B  S3 advancement cutoff  S2 rank n2 (last advancing) vs S2 rank n2+1 (first eliminated)
    C  S2 advancement cutoff  S1 rank n1 vs S1 rank n1+1
Each segment is ranked on its own official times; a driver's final qualifying position is
never used as a proxy for a segment rank. Supplemental comparisons are only those explicitly
requested (ComparisonRequest); nothing is selected by threshold.

Sign convention (project-wide): driver A is the higher-ranked driver in the battle segment,
delta_t_ms = T_A - T_B (so <= 0; positive would mean A slower) and margin_ms = T_B - T_A >= 0.

Battle status:
    confirmed       official times and ranks consistent; both laps matched without conflict
    official_only   computed from the classification; no lap evidence supplied
    needs_review    computed, but an issue is listed (tie by official order, lap conflict, ...)
    not_comparable  a required driver has no official time in the segment; no substitute
lap_evidence grades the lap identification separately: 'exact lap time + official set time',
'exact lap time only' (set times unavailable) or 'uncertain' (always with needs_review).
"""

from __future__ import annotations

import dataclasses
from collections.abc import Iterable
from dataclasses import dataclass, field

import pandas as pd

from apex.qualifying.classification import rank_segment
from apex.qualifying.laps import LapSelection, no_time_category, select_counted_lap
from apex.qualifying.rules import KnockoutFormat

CATEGORY_TITLES = {"A": "Pole position battle", "B": "Q3 advancement boundary",
                   "C": "Q2 advancement boundary", "supplemental": "Supplemental comparison"}


@dataclass(frozen=True)
class ComparisonRequest:
    """An explicitly approved additional comparison (never chosen automatically)."""
    segment: str
    driver_a: str
    driver_b: str
    label: str
    rationale: str
    approved_by: str


@dataclass
class Battle:
    battle_id: str
    category: str
    title: str
    segment: str
    primary: bool
    definition: str
    status: str
    driver_a: str | None = None
    driver_b: str | None = None
    number_a: str | None = None
    number_b: str | None = None
    team_a: str | None = None
    team_b: str | None = None
    rank_a: int | None = None
    rank_b: int | None = None
    official_position_a: int | None = None
    official_position_b: int | None = None
    time_a_ms: int | None = None
    time_b_ms: int | None = None
    delta_t_ms: int | None = None
    margin_ms: int | None = None
    tie: bool = False
    tie_resolution: str = "none"
    lap_evidence: str = "none"  # strength of the lap identification (see _lap_evidence)
    lap_a: LapSelection | None = None
    lap_b: LapSelection | None = None
    issues: tuple[str, ...] = ()


@dataclass
class QualifyingAnalysis:
    session_label: str
    format: KnockoutFormat
    classification: pd.DataFrame
    segment_ranks: dict[str, pd.DataFrame]
    selections: dict[tuple[str, str], LapSelection]
    battles: list[Battle]
    issues: list[str] = field(default_factory=list)   # conflicts: affected battles need review
    notes: list[str] = field(default_factory=list)    # documented fallbacks, not conflicts


def _int(v):
    return None if v is None or pd.isna(v) else int(v)


def _official_checks(fmt: KnockoutFormat, seg: str, ranks: pd.DataFrame,
                     advancers: list[str], next_timed: set[str]) -> list[str]:
    """Cross-check rule-based advancement and segment order against official positions."""
    issues = []
    adv = fmt.rule(seg).advance
    stays = ranks if adv is None else ranks[~ranks["driver_number"].isin(advancers)]
    pos = stays["official_position"]
    if pos.isna().any():
        issues.append(f"{seg}: unclassified driver(s) "
                      f"{stays.loc[pos.isna(), 'driver'].tolist()} have no official position")
    expected = list(range(1 if adv is None else adv + 1,
                          (1 if adv is None else adv + 1) + len(stays)))
    if pos.notna().all() and [int(p) for p in pos] != expected:
        issues.append(f"{seg}: segment order of drivers whose final position was decided here "
                      f"({stays['driver'].tolist()}) does not reproduce official positions "
                      f"{expected[0]}-{expected[-1]}")
    if adv is not None:
        stray = sorted(next_timed - set(advancers))
        if stray:
            issues.append(f"{seg}: driver(s) {stray} set a time in the next segment without "
                          "advancing by rule")
    return issues


def _lap_evidence(a: LapSelection | None, b: LapSelection | None) -> str:
    """Grade the lap identification behind a battle.

    'exact lap time + official set time': both laps match the official time exactly and both
        official set times (time of day) confirm the lap (+/-2 s);
    'exact lap time only': both match exactly, but at least one set time is unavailable;
    'uncertain': a lap is missing, unmatched, ambiguous or in conflict (battle needs review).
    """
    if a is None or b is None or a.status != "matched" or b.status != "matched":
        return "uncertain"
    if a.set_time_check == b.set_time_check == "confirmed":
        return "exact lap time + official set time"
    return "exact lap time only"


def _battle(ranks: pd.DataFrame, rank_a: int, rank_b: int, *, battle_id: str, category: str,
            primary: bool, definition: str, title: str | None = None,
            selections: dict | None, extra_issues: Iterable[str] = ()) -> Battle:
    seg = ranks["segment"].iloc[0] if len(ranks) else ""
    b = Battle(battle_id=battle_id, category=category, title=title or CATEGORY_TITLES[category],
               segment=seg, primary=primary, definition=definition, status="official_only")
    issues = list(extra_issues)
    rows = {int(r["segment_rank"]): r for _, r in ranks.iterrows()}
    if rank_a not in rows or rank_b not in rows:
        b.status = "not_comparable"
        b.issues = tuple(issues + [f"{seg} has {len(rows)} participants; ranks {rank_a} and "
                                   f"{rank_b} are not both present"])
        return b
    ra, rb = rows[rank_a], rows[rank_b]
    b.driver_a, b.driver_b = ra["driver"], rb["driver"]
    b.number_a, b.number_b = ra["driver_number"], rb["driver_number"]
    b.team_a, b.team_b = ra["team"], rb["team"]
    b.rank_a, b.rank_b = rank_a, rank_b
    b.official_position_a = _int(ra["official_position"])
    b.official_position_b = _int(rb["official_position"])
    b.time_a_ms, b.time_b_ms = _int(ra["time_ms"]), _int(rb["time_ms"])
    if selections is not None:
        b.lap_a = selections.get((seg, b.number_a))
        b.lap_b = selections.get((seg, b.number_b))
    missing = [r["driver"] for r in (ra, rb) if pd.isna(r["time_ms"])]
    if missing:
        b.status = "not_comparable"
        b.issues = tuple(issues + [f"{', '.join(missing)} set no official time in {seg}; "
                                   "no replacement driver is substituted"])
        return b
    b.delta_t_ms = b.time_a_ms - b.time_b_ms
    b.margin_ms = -b.delta_t_ms
    b.tie = b.margin_ms == 0
    hows = {ra["tie_resolution"], rb["tie_resolution"]} - {"none"}
    if b.tie:
        b.tie_resolution = "set_time" if hows == {"set_time"} else "official_order"
        if b.tie_resolution == "official_order":
            issues.append("identical official times; order taken from the official "
                          "classification because set times were unavailable or equal")
    if selections is not None:
        b.lap_evidence = _lap_evidence(b.lap_a, b.lap_b)
        for lap in (b.lap_a, b.lap_b):
            if lap is None:
                issues.append("no lap evidence for one driver")
            elif lap.status != "matched":
                issues.append(f"{lap.driver} lap selection: {lap.status}: "
                              + "; ".join(lap.notes))
    b.issues = tuple(issues)
    if issues:
        b.status = "needs_review"
    elif selections is not None:
        b.status = "confirmed"
    return b


def analyse_qualifying(classification: pd.DataFrame, fmt: KnockoutFormat, *, session_label: str,
                       audit: pd.DataFrame | None = None,
                       supplemental: Iterable[ComparisonRequest] = ()) -> QualifyingAnalysis:
    """Rank every segment independently and identify battles A, B, C (+ approved extras).

    classification: normalised (classification.normalize_classification).
    audit: optional lap validity audit (laps.validity_audit, with a 'segment' column). When
        given, the lap that set each official time is located and attached to the battles,
        and its end time is used as tie-break evidence if the classification has no set time.
    """
    if len(classification) != fmt.entrants:
        raise ValueError(f"format expects {fmt.entrants} entrants, classification has "
                         f"{len(classification)}")
    segs = fmt.segment_names
    cls = classification.set_index("driver_number")
    selections: dict[tuple[str, str], LapSelection] = {}
    if audit is not None:
        for seg in segs:
            for num, r in cls.iterrows():
                if pd.notna(r[f"{seg}_ms"]):
                    selections[(seg, num)] = select_counted_lap(
                        audit, num, seg, int(r[f"{seg}_ms"]), driver=r["driver"],
                        official_set_utc=r.get(f"{seg}_set_utc"))

    issues: list[str] = []
    notes: list[str] = []
    ranks: dict[str, pd.DataFrame] = {}
    participants = list(classification["driver_number"])
    previous_rank = None
    for i, seg in enumerate(segs):
        set_times = None
        if f"{seg}_set_utc" not in classification.columns and audit is not None:
            set_times = {num: sel.lap_end_utc for (s, num), sel in selections.items()
                         if s == seg and sel.lap_end_utc is not None}
        cats = None
        if audit is not None and previous_rank is not None:
            cats = {num: no_time_category(audit, num, seg) for num in participants
                    if pd.isna(cls.loc[num, f"{seg}_ms"])}
        r = rank_segment(classification, seg, participants, set_times=set_times,
                         previous_rank=previous_rank, no_time_category=cats)
        if (r["tie_resolution"] == "no_time_rule_v").any():
            sub = r[r["tie_resolution"] == "no_time_rule_v"]
            notes.append(f"{seg}: B2.4.3(a)(v) applied with PROVISIONAL categories derived from "
                         "provider lap rows (" + ", ".join(
                             f"{d}={c}" for d, c in zip(sub["driver"], sub["no_time_category"]))
                         + "); cross-checked against official positions")
        if (r["tie_resolution"] == "no_time_official_order").any():
            names = r.loc[r["tie_resolution"] == "no_time_official_order", "driver"].tolist()
            notes.append(f"{seg}: drivers without a time {names} ordered by official position "
                         "(B2.4.3(a)(v) categories unavailable, or B2.4.3(b) unclassified "
                         "order not derivable here)")
        previous_rank = dict(zip(r["driver_number"], r["segment_rank"]))
        ranks[seg] = r
        adv = fmt.rule(seg).advance
        advancers = list(r["driver_number"].iloc[:adv]) if adv is not None else []
        next_timed = set()
        if adv is not None:
            nxt = segs[i + 1]
            next_timed = set(cls.index[cls[f"{nxt}_ms"].notna()])
        issues += _official_checks(fmt, seg, r, advancers, next_timed)
        if adv is not None:
            participants = advancers
    seg_issue = {seg: [x for x in issues if x.startswith(f"{seg}:")] for seg in segs}

    sel = selections if audit is not None else None
    battles = []
    final = segs[-1]
    battles.append(_battle(ranks[final], 1, 2, battle_id=f"{session_label}:A", category="A",
                           primary=True, selections=sel, extra_issues=seg_issue[final],
                           definition=f"{final} rank 1 vs {final} rank 2, {final} laps"))
    for cat, seg in (("B", segs[1]), ("C", segs[0])):
        n = fmt.rule(seg).advance
        battles.append(_battle(
            ranks[seg], n, n + 1, battle_id=f"{session_label}:{cat}", category=cat,
            primary=True, selections=sel, extra_issues=seg_issue[seg],
            title=f"{segs[segs.index(seg) + 1]} advancement boundary",
            definition=f"{seg} rank {n} (last advancing) vs {seg} rank {n + 1} "
                       f"(first eliminated), {seg} laps"))
    for k, req in enumerate(supplemental, start=1):
        r = ranks.get(req.segment)
        if r is None:
            raise KeyError(f"unknown segment {req.segment}")
        codes = dict(zip(r["driver"], r["segment_rank"]))
        absent = [d for d in (req.driver_a, req.driver_b) if d not in codes]
        if absent:
            battles.append(Battle(battle_id=f"{session_label}:S{k}", category="supplemental",
                                  title=req.label, segment=req.segment, primary=False,
                                  definition=req.rationale, status="not_comparable",
                                  issues=(f"{absent} did not take part in {req.segment}",)))
            continue
        ra, rb = sorted((int(codes[req.driver_a]), int(codes[req.driver_b])))
        adj = "adjacent ranks" if rb - ra == 1 else f"non-adjacent ranks {ra} and {rb}"
        battles.append(_battle(
            r, ra, rb, battle_id=f"{session_label}:S{k}", category="supplemental",
            primary=False, title=req.label, selections=sel, extra_issues=seg_issue[req.segment],
            definition=f"{req.segment} rank {ra} vs rank {rb} ({adj}); approved by "
                       f"{req.approved_by}: {req.rationale}"))
    return QualifyingAnalysis(session_label=session_label, format=fmt,
                              classification=classification, segment_ranks=ranks,
                              selections=selections, battles=battles, issues=issues,
                              notes=notes)


# ----------------------------------------------------------------------------- outputs

def _plain(v):
    if isinstance(v, pd.Timestamp):
        return None if pd.isna(v) else v.isoformat()
    if v is None or (not isinstance(v, (str, bool, tuple, list, dict)) and pd.isna(v)):
        return None
    if isinstance(v, tuple):
        return [_plain(x) for x in v]
    if hasattr(v, "item"):
        return v.item()
    return v


def selection_record(sel: LapSelection | None) -> dict:
    if sel is None:
        return {}
    return {k: _plain(v) for k, v in dataclasses.asdict(sel).items()}


def battles_frame(analysis: QualifyingAnalysis) -> pd.DataFrame:
    rows = []
    for b in analysis.battles:
        rec = {k: _plain(v) for k, v in dataclasses.asdict(b).items()
               if k not in ("lap_a", "lap_b", "issues")}
        for side in ("a", "b"):
            lap = getattr(b, f"lap_{side}")
            rec[f"lap_number_{side}"] = None if lap is None else lap.lap_number
            rec[f"lap_status_{side}"] = None if lap is None else lap.status
        rec["issues"] = " | ".join(b.issues)
        rows.append(rec)
    return pd.DataFrame(rows)


def segments_frame(analysis: QualifyingAnalysis) -> pd.DataFrame:
    fmt = analysis.format
    frames = []
    for seg, r in analysis.segment_ranks.items():
        f = r.copy()
        adv = fmt.rule(seg).advance
        f["outcome"] = ("classified" if adv is None else
                        f["segment_rank"].map(lambda k, a=adv: "advanced" if k <= a
                                              else "eliminated"))
        f["set_utc"] = f["set_utc"].map(_plain)
        frames.append(f)
    return pd.concat(frames, ignore_index=True)


def selections_frame(analysis: QualifyingAnalysis) -> pd.DataFrame:
    rows = [selection_record(s) for s in analysis.selections.values()]
    df = pd.DataFrame(rows)
    if len(df):
        df["notes"] = df["notes"].map(lambda x: " | ".join(x or []))
        df["candidate_laps"] = df["candidate_laps"].map(lambda x: ",".join(map(str, x or [])))
    return df


def analysis_json(analysis: QualifyingAnalysis) -> dict:
    """Deterministic JSON-ready summary (battles with their lap evidence)."""
    out = {"session": analysis.session_label, "format": dataclasses.asdict(analysis.format),
           "sign_convention": "delta_t_ms = T_A - T_B, A = higher-ranked driver in the battle "
                              "segment; positive would mean A slower. margin_ms = T_B - T_A.",
           "session_issues": list(analysis.issues), "session_notes": list(analysis.notes),
           "battles": []}
    for b in analysis.battles:
        rec = {k: _plain(v) for k, v in dataclasses.asdict(b).items()
               if k not in ("lap_a", "lap_b")}
        rec["lap_a"], rec["lap_b"] = selection_record(b.lap_a), selection_record(b.lap_b)
        out["battles"].append(rec)
    return out
