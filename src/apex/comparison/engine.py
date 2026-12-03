"""run_qualifying_comparison: one Grand Prix qualifying session -> battles -> corner analysis.

    result = run_qualifying_comparison(year=2026, event="Azerbaijan Grand Prix", battle="all",
                                       offline=True)
    result.status, [b.status for b in result.battles], result.battle("A").tables["corners"]

Steps (each one existing project code, connected in memory; no saved M03 table is read):
  1. firewall and session load (comparison.fastf1_adapter; cache-only by default)
  2. M03 discovery: battles and their deciding laps (comparison.discovery)
  3. every lap's telemetry, cleaned before registration (comparison.laps)
  4. the session's held-out timing diagnostic (comparison.calibration; never promotes a time)
  5. per battle: deciding-lap evidence checks, FastF1 identity check, calibration from other
     teams, gap-aware circuit model, M04 pair analysis with the M05 gap-aware rules, corner
     and downstream tables (comparison.analysis)
  6. status per battle with machine-readable reasons, tables, figures, report and manifest
Nothing is substituted: a battle that cannot be analysed is 'rejected' with its reason.
"""

from __future__ import annotations

import time
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from apex.comparison import fastf1_adapter as f1
from apex.comparison.analysis import (
    GAPS,
    RegistrationCoverageError,
    MIN_PHASE_LAPS,
    MAX_GAP_LIMIT_S,
    REMOVED_FRACTION_LIMIT,
    analyse_battle,
    split_consistency,
)
from apex.comparison.calibration import (
    M04_BAKU_SIGMA_EPS_S,
    PREFERRED_GEOMETRY_LAPS,
    PREFERRED_TEAMS,
    CalibrationError,
    ReferenceDivergenceError,
    build_battle_circuit,
    calibration_for,
    heldout_timing_errors,
    screen_calibration,
    timing_diagnostic,
)
from apex.comparison.contracts import (
    BattleResult,
    ComparisonResult,
    QualifyingComparisonRequest,
    Reason,
    status_from,
)
from apex.comparison.discovery import Discovery, battle_lap_records, discover
from apex.comparison.context import (
    conditions,
    flag_region_reason,
    flag_regions,
    mark_zones,
    red_flag_timeline,
)
from apex.comparison.laps import prepare_laps
from apex.corners import fastf1_adapter as cfa
from apex.qualifying.laps import SegmentSequenceError
from apex.qualifying.rules import UnsupportedFormatError
from apex.qualifying.numbers import car_number

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_OUTPUT = ROOT / "outputs" / "generated" / "m07"
DEFAULT_CACHE = ROOT / "data" / "cache"
FIA_DIR = ROOT / "data" / "reference" / "fia" / "local"


RUN_MARKER = ".apex-m07-run"     # written into every folder the backend owns


class OutputConflictError(RuntimeError):
    """The output folder exists, is not empty and was not written by the backend."""


def clear_run_dir(out_dir: Path) -> None:
    """Prepare the output folder of one run (Codex cycle 2, finding 9; cycle 3, finding 3).

    A folder holding the backend's ownership marker is removed and recreated, so the outputs
    and manifest describe this run only. A missing or empty folder is created. Any other
    existing folder is never touched: OutputConflictError."""
    import shutil

    out_dir = Path(out_dir)
    if out_dir.is_dir():
        if (out_dir / RUN_MARKER).exists():
            shutil.rmtree(out_dir)
        elif any(out_dir.iterdir()):
            raise OutputConflictError(f"{out_dir} exists and was not written by the backend; "
                                      "choose another output_dir")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / RUN_MARKER).write_text("apex.comparison run folder\n", encoding="utf-8")


def run_dir(out_root: Path, req, event_name: str) -> Path:
    """<root>/<year>/<event>[-legacy-m04][-position-screen][-battle-X]: one folder per kind of
    request, so a single-battle run never replaces an all-battle run and an M08 screened run
    never replaces a default run."""
    return Path(out_root) / str(req.year) / (
        slug(event_name) + ("-legacy-m04" if req.legacy_m04 else "")
        + ("-position-screen" if getattr(req, "position_screen", False) else "")
        + ("" if req.battle == "all" else f"-battle-{req.battle}"))


def slug(text: str) -> str:
    return "-".join("".join(c.lower() if c.isalnum() else " " for c in str(text)).split())


def run_qualifying_comparison(year: int | None = None, event=None, battle: str = "all",
                              offline: bool = True, *,
                              request: QualifyingComparisonRequest | None = None,
                              session=None, log=print, **options) -> ComparisonResult:
    """Run the backend for one session. `session` may pass an already-loaded FastF1 session
    (tests, notebooks); its event metadata still goes through the firewall."""
    req = request or QualifyingComparisonRequest(year=year, event=event, battle=battle,
                                                 offline=offline, **options)
    t0 = time.time()
    out_root = Path(req.output_dir) if req.output_dir else DEFAULT_OUTPUT

    def rejected(code, msg, info=None, out=None):
        res = ComparisonResult(request=req, session=info or {}, battles=[],
                               reasons=[Reason(code, msg)], output_dir=out)
        log(f"M07 | {req.year} {req.event}: rejected ({code}): {msg}")
        if out is not None:                 # a rejection always leaves its own record
            from apex.comparison.outputs import write_rejection
            write_rejection(res)
        return res

    if session is None:
        try:
            session = f1.open_session(req.year, req.event,
                                      cache_dir=req.cache_dir or DEFAULT_CACHE,
                                      offline=req.offline)
        except f1.ReservedAccessError as e:
            return rejected("protected_session", str(e))
        except f1.SessionUnavailableError as e:
            out = None
            if isinstance(req.event, str):      # record the rejection where a run would go
                out = run_dir(out_root, req, req.event)
                try:
                    clear_run_dir(out)
                except OutputConflictError:
                    out = None
            return rejected("session_unavailable", str(e), None, out)
    else:
        from apex.validation.catalogue import session_role
        role = session_role(req.year, str(session.event["EventName"]),
                            str(session.event["Location"]), "Q")
        if role != "development":
            return rejected("protected_session", f"session role '{role}' (M06 firewall)")
    info = f1.event_info(session)
    out_dir = run_dir(out_root, req, info["event"])
    try:
        clear_run_dir(out_dir)  # no stale files from an earlier run (Codex cycles 2 and 3)
    except OutputConflictError as e:
        return rejected("output_conflict", str(e), info, None)
    if req.legacy_m04 and (req.year, info["event"]) != (2026, "Azerbaijan Grand Prix"):
        return rejected("legacy_not_applicable",
                        "legacy mode replays the published M04 Baku 2026 analysis (its sigma "
                        "and zone heuristic are Baku-specific); it is not defined for other "
                        "sessions", info, out_dir)
    log(f"M07 | {req.year} {info['event']} ({info['location']}) Q | {info['entrants']} "
        f"entrants | legacy={req.legacy_m04}")
    origin = f1.official_classification(session)
    if origin is False:
        return rejected("classification_unavailable",
                        "FastF1 had no official qualifying positions for this session and "
                        "derived them from lap times; that cannot verify the deciding laps",
                        info, out_dir)

    # ---- 2. session clock (Codex cycle 2, finding 4: diagnostics kept on rejection; missing
    # race control, inconsistent anchors and other discovery failures are kept apart)
    counts = f1.clock_counts(session)
    info["clock"] = counts
    if counts["race_control_messages"] == 0:
        return rejected("race_control_missing", "no race-control messages: the UTC clock, "
                        "lap deletions and local flags cannot be established", info, out_dir)
    try:
        clock = f1.clock_evidence(session)
    except ValueError as e:
        return rejected("session_clock", f"{e} (counts {counts})", info, out_dir)
    info["clock"] = clock

    # ---- 3. M03 discovery
    try:
        disc = discover(session, year=req.year, fia_dir=FIA_DIR, supplemental=req.supplemental,
                        allow_interruptions=not req.legacy_m04)
    except UnsupportedFormatError as e:
        return rejected("unsupported_format", str(e), info, out_dir)
    except SegmentSequenceError as e:
        return rejected("segment_sequence", str(e), info, out_dir)
    except Exception as e:  # noqa: BLE001 - reported, never mislabelled as a clock failure
        return rejected("discovery_error", f"{type(e).__name__}: {e}", info, out_dir)
    info.update(format=disc.format.name, tie_rule=disc.format.tie_rule,
                classification_source=disc.classification_source, fia_note=disc.fia_note,
                fia_status=disc.fia.status if disc.fia is not None else "unavailable",
                fia_summary=disc.fia.summary if disc.fia is not None else {},
                segment_windows={s: dict(start_utc=w["start_utc"].isoformat(),
                                          end_utc=w["end_utc"].isoformat(),
                                          restarts=w["restarts"],
                                          suspended_utc=[x.isoformat() for x in
                                                         w["suspended_utc"]])
                                 for s, w in disc.windows.items()},
                interrupted_segments=disc.interrupted_segments, clock=clock,
                session_issues=list(disc.analysis.issues), session_notes=list(disc.notes))
    session_reasons = []
    if origin is None:
        session_reasons.append(Reason("classification_origin_unknown",
                                      "the session was not loaded through the backend, so it "
                                      "is unknown whether FastF1 derived the classification"))
    session_reasons += fia_reasons(disc.fia)
    if clock["started"] != clock["green_light"] or clock["finished"] != clock["chequered"]:
        # ordinal pairing (zip) can pair the wrong events when counts differ
        session_reasons.append(Reason("clock_anchor_mismatch",
                                      f"{clock['started']} 'Started' vs {clock['green_light']} "
                                      f"pit-exit-open messages, {clock['finished']} 'Finished' "
                                      f"vs {clock['chequered']} chequered flags; clock from "
                                      f"{clock['n_pairs']} pairs, spread {clock['spread_s']} s"))
    keys = set(req.battles) | {f"S{k}" for k in range(1, len(req.supplemental) + 1)}
    wanted = [b for b in disc.analysis.battles if b.battle_id.split(":")[-1] in keys]
    if not f1.has_telemetry(session):
        res = [_battle_shell(b, [Reason("missing_telemetry", "session has no telemetry")])
               for b in wanted]
        out = ComparisonResult(req, info, res, session_reasons
                               + [Reason("no_telemetry_session", "no car/position data")],
                               out_dir)
        _write(out, disc, None, None, log)
        return out

    # ---- 3. laps, 4. timing diagnostic
    _, tels_raw = cfa.all_lap_telemetry(session)
    store = prepare_laps(tels_raw, legacy=req.legacy_m04)
    log(f"  laps with telemetry {len(tels_raw)}; usable {len(store.laps)}; alignment-"
        f"eligible {int(store.eligibility.eligible.sum())} ({time.time() - t0:.0f} s)")
    heldout = None
    if req.legacy_m04:
        sigma = dict(sigma_eps_s=M04_BAKU_SIGMA_EPS_S, source="m04_published",
                     description="M04 published value (Baku 2026 held-out SD of method D), "
                                 "used only to replay the M04 zone-time heuristic")
    else:
        if req.timing_check:
            heldout = heldout_timing_errors(store)
        sigma = timing_diagnostic(heldout)
    info["timing_diagnostic"] = dict(sigma)
    log(f"  timing diagnostic: {sigma['description']} ({time.time() - t0:.0f} s)")
    circuit_id = f1.circuit_identity(session)
    info["circuit"] = circuit_id
    markers, marker_note = _markers(session, circuit_id)
    rc = cfa.race_control_frame(session)
    session_limits = [r for r in session_reasons if r.severity == "limited"]
    ctx = dict(session=session, disc=disc, store=store, sigma=sigma, info=info,
               session_limits=session_limits,
               markers=markers, marker_note=marker_note, rc=rc, circuit=circuit_id,
               weather=f1.weather_frame(session),
               colours=f1.team_colours(session), req=req, out_dir=out_dir, log=log)

    # ---- 5. battles
    results = [run_battle(b, ctx) for b in wanted]
    for r in results:
        log(f"  [{r.battle}] {r.title}: {r.status}"
            + "".join(f"\n      {x.severity}: {x.code}: {x.message[:160]}" for x in r.reasons))
    out = ComparisonResult(req, info, results, session_reasons, out_dir)
    out.context = ctx                   # in memory only (M09 reuses the prepared session)
    info["runtime_s"] = round(time.time() - t0, 1)
    _write(out, disc, store, heldout, log)
    log(f"  done in {time.time() - t0:.0f} s -> {out_dir}")
    return out


def _markers(session, circuit_id: dict):
    """The session's own circuit markers, labelled with the circuit key and year they were
    requested for, so a marker set can never be applied to another circuit unnoticed."""
    ident = dict(year=circuit_id["year"], circuit_key=circuit_id["circuit_key"])
    try:
        m = dict(cfa.circuit_markers(session), **ident)
    except Exception as e:  # noqa: BLE001 - recorded per battle
        empty = pd.DataFrame(columns=["label", "number", "letter", "x_m", "y_m", "angle_deg"])
        return ({"corners": empty, "marshal_sectors": empty.copy(), "rotation_deg": 0.0,
                 "source": "unavailable", **ident}, f"{type(e).__name__}: {e}")
    if not len(m["corners"]) and not len(m["marshal_sectors"]):
        return m, (f"the provider returned no corner or marshal-sector markers for circuit "
                   f"key {ident['circuit_key']} ({ident['year']}); zones keep data-defined "
                   "labels and no turn numbers are assigned")
    return m, None


def marker_identity_reasons(markers: dict, circuit: dict | None) -> list[Reason]:
    """Markers labelled for another circuit or year are refused before any use."""
    if circuit is None or markers.get("circuit_key") is None:
        return []
    got = (markers.get("year"), markers.get("circuit_key"))
    want = (circuit.get("year"), circuit.get("circuit_key"))
    if got != want:
        return [Reason("markers_mismatch", f"markers were requested for circuit key {got[1]} "
                                           f"({got[0]}), the session is circuit key {want[1]} "
                                           f"({want[0]})")]
    return []


def _battle_shell(b, reasons) -> BattleResult:
    key = b.battle_id.split(":")[-1]
    drivers = {}
    for r in ("A", "B"):
        lap = getattr(b, f"lap_{r.lower()}")
        drivers[r] = dict(driver=getattr(b, f"driver_{r.lower()}"),
                          number=getattr(b, f"number_{r.lower()}"),
                          team=getattr(b, f"team_{r.lower()}"),
                          segment_rank=getattr(b, f"rank_{r.lower()}"),
                          official_position=getattr(b, f"official_position_{r.lower()}"),
                          official_ms=getattr(b, f"time_{r.lower()}_ms"),
                          lap_number=None if lap is None else lap.lap_number,
                          lap_status=None if lap is None else lap.status)
    official = dict(margin_ms=b.margin_ms, delta_t_ms=b.delta_t_ms, tie=b.tie,
                    tie_resolution=b.tie_resolution, m03_status=b.status,
                    lap_evidence=b.lap_evidence, m03_issues=list(b.issues),
                    definition=b.definition)
    return BattleResult(battle=key, battle_id=b.battle_id, title=b.title, segment=b.segment,
                        status=status_from(reasons), reasons=list(reasons), drivers=drivers,
                        official=official)


def fia_reasons(fver) -> list[Reason]:
    """Session-level reasons from the FIA classification verification (apex.comparison.fia)."""
    if fver is None or fver.status == "unavailable":
        note = "no FIA verification ran" if fver is None else fver.summary.get("note", "")
        return [Reason("fia_unverified", "classification from FastF1 (Jolpica-Ergast results) "
                                         f"only: {note}")]
    s = fver.summary
    out = [Reason("fia_verified", f"{s['document']}: {s['fields_compared']} entry, identity, "
                                  f"position and time fields compared, {s['disagreements']} "
                                  f"disagree; {s['boundary_checks']} boundary and tie checks, "
                                  f"{s['boundary_disagreements']} disagree")]
    if fver.status == "differ":
        bad = fver.fields[(fver.fields.outcome == "disagree")
                          & fver.fields.check.isin(["entry", "identity", "position", "time"])]
        out.append(Reason("fia_differs", "; ".join(
            f"{r.driver or r.driver_number} {r.field}: FastF1 {r.fastf1}, FIA {r.fia}"
            + (f" ({r.detail})" if r.detail else "") for r in bad.itertuples())))
    struct = fver.fields[fver.fields.check.isin(["boundary", "tie"])
                         & (fver.fields.outcome == "disagree")]
    if len(struct):
        out.append(Reason("fia_boundary_disagrees", "; ".join(
            f"{r.field}: {r.detail}" for r in struct.itertuples())))
    return out


def _earliest_start(laps: pd.DataFrame, fallback=None):
    """Earliest start of the given audit laps, used to decide that a message preceded them.

    Only an earliest start that is established counts. If every lap's start is known, it is
    their minimum. If any start is unknown, that lap may have started earlier than every
    known one, so the result is the fallback (the segment start for the cutoff), taken
    together with the known starts, or None when there is no fallback: publication order is
    then unknown and nothing is ignored (Codex closure check, finding B2)."""
    if not len(laps) or "start_utc" not in laps.columns:
        return fallback
    known = laps.start_utc.dropna()
    if len(known) == len(laps):
        return known.min()
    if fallback is None or pd.isna(fallback):
        return None
    return min(known.min(), fallback) if len(known) else fallback


def _published_before(d, t) -> bool:
    """True only when the message time and t are both known and the message is earlier."""
    pub = getattr(d, "message_utc", None)
    return (t is not None and pd.notna(t) and pub is not None and pd.notna(pub)
            and pd.Timestamp(pub) < pd.Timestamp(t))


def _car(x) -> str:
    """Canonical race number (apex.qualifying.numbers.car_number)."""
    return car_number(x)


def _contradictory(d) -> bool:
    """A race-control deletion whose lap assignment is not supported by its own text: unmatched,
    ambiguous, or its stated lap time differs from the lap it was matched to."""
    return pd.isna(d.lap_number) or str(d.stated_time_agrees) == "False"


def lap_evidence_reasons(b, disc: Discovery) -> list[Reason]:
    """Deciding-lap evidence rules (Codex plan review cycle 1, findings 1 and 3; implementation
    review cycle 2, findings 1 and 2).

    Rejected: the lap is unmatched or ambiguous; it is flagged deleted on consistent evidence;
    a contradictory race-control deletion touches it or any other lap carrying the official
    time (matched to it, or stating that time), so its validity or identity is unresolved; its end disagrees with an official set time; its segment
    disagrees with FastF1's own split; it starts before its segment started; it overlaps a
    red-flag suspension [aborted, resumed].
    Limited: FastF1's split is unavailable for it (segment uncorroborated); a faster lap of the
    driver is not flagged deleted; any other contradictory deletion naming a battle driver in
    the battle segment (or with no lap assigned); M03 marked the battle for review."""
    out = []
    laps = {"A": b.lap_a, "B": b.lap_b}
    dl = disc.deletions
    audit = disc.audit
    seg_of = audit.assign(driver_number=audit.driver_number.map(_car)).set_index(
        ["driver_number", "lap_number"])["segment"]
    car_of = audit.driver_number.map(_car)
    for r, lap in laps.items():
        who = getattr(b, f"driver_{r.lower()}")
        if lap is None or lap.status not in ("matched", "matched_with_conflict"):
            out.append(Reason("lap_not_identified", f"{who}: " + (
                "no lap evidence" if lap is None else f"{lap.status}: {'; '.join(lap.notes)}")))
            continue
        # car numbers compared as numbers (Codex closure review: CAR 04 is car 4)
        mine = (dl[dl.driver_number.map(_car) == _car(lap.driver_number)] if len(dl)
                else dl)
        # every lap that carries the official time is a candidate; contradictory evidence on
        # ANY of them can steer the selection (Codex cycle 3, finding 1)
        cands = set(lap.candidate_laps or ()) | {lap.lap_number}
        cand_start = _earliest_start(audit[(car_of == _car(lap.driver_number))
                                           & audit.lap_number.isin(cands)])
        touching = [d for d in mine.itertuples() if _contradictory(d) and (
            (pd.notna(d.lap_number) and int(d.lap_number) in cands)
            or (pd.notna(d.stated_time_ms) and int(d.stated_time_ms) == lap.official_ms
                and not _published_before(d, cand_start)))]
        for d in touching:
            out.append(Reason("lap_validity_unresolved",
                              f"{who} lap {lap.lap_number}: '{d.message}' ({d.match_method}; "
                              f"stated time agrees with its matched lap: {d.stated_time_agrees})"))
        deleted_note = any(n.startswith("the only lap(s) with the official time are flagged "
                                        "deleted") for n in lap.notes)
        if lap.provider_deleted or ((lap.rc_deleted or deleted_note) and not touching):
            out.append(Reason("deciding_lap_deleted",
                              f"{who} lap {lap.lap_number}: race control deleted "
                              f"{lap.rc_deleted}, provider deleted {lap.provider_deleted}"))
        if lap.set_time_check == "mismatch":
            out.append(Reason("lap_not_identified",
                              f"{who} lap {lap.lap_number}: lap end differs from the official "
                              f"set time by {lap.set_time_offset_s:+.1f} s"))
        row = audit[(car_of == _car(lap.driver_number))
                    & (audit.lap_number == lap.lap_number)]
        prov = row["provider_segment"].iloc[0] if len(row) else None
        if prov is None or pd.isna(prov):
            out.append(Reason("segment_not_corroborated",
                              f"{who} lap {lap.lap_number}: FastF1's own segment split is "
                              f"unavailable, so the {lap.segment} assignment rests on the "
                              "session-status clock alone"))
        elif prov != lap.segment:
            out.append(Reason("lap_segment_conflict",
                              f"{who} lap {lap.lap_number}: assigned {lap.segment}, FastF1 "
                              f"split says {prov}"))
        w = disc.windows.get(lap.segment, {})
        if w.get("start_utc") is not None and lap.lap_start_utc < w["start_utc"]:
            out.append(Reason("lap_segment_conflict",
                              f"{who} lap {lap.lap_number} started {lap.lap_start_utc}, before "
                              f"{lap.segment} started ({w['start_utc']})"))
        for a, z in zip(w.get("suspended_utc", []), w.get("resumed_utc", [])):
            if z is None or pd.isna(z):         # not restarted: the suspension never ended
                z = pd.Timestamp.max.tz_localize("UTC")
            if lap.lap_start_utc < z and lap.lap_end_utc > a:
                out.append(Reason("lap_spans_suspension",
                                  f"{who} lap {lap.lap_number} ({lap.lap_start_utc} to "
                                  f"{lap.lap_end_utc}) overlaps the red-flag suspension {a} "
                                  f"to {z}"))
        if any(n.startswith("faster lap(s) not flagged deleted") for n in lap.notes):
            out.append(Reason("lap_match_conflict", f"{who}: " + "; ".join(
                n for n in lap.notes if n.startswith("faster lap"))))
        for d in mine.itertuples() if len(mine) else ():
            if not _contradictory(d) or d in touching:
                continue
            seg = (seg_of.get((_car(d.driver_number), int(d.lap_number)))
                   if pd.notna(d.lap_number) else None)
            # a deletion is published after its lap: one published before the driver started
            # any lap assigned to the battle segment cannot concern a lap of it (Sochi 2020 A;
            # Codex final check: the driver's earliest lap start, not the segment start)
            mine_seg = audit[(car_of == _car(lap.driver_number))
                             & (audit.segment == lap.segment)]
            first = _earliest_start(mine_seg, fallback=w.get("start_utc"))
            if seg is None and _published_before(d, first):
                continue
            # car numbers compared canonically here too (Codex closure check, finding A2)
            in_seg = seg == lap.segment or seg is None or (
                pd.notna(d.stated_time_ms) and ((car_of == _car(lap.driver_number))
                                                & (audit.segment == lap.segment)
                                                & (audit.lap_time_ms == d.stated_time_ms)).any())
            if in_seg:
                out.append(Reason("deletion_evidence_conflict",
                                  f"{d.driver}: '{d.message}' ({d.match_method}"
                                  + ("" if pd.isna(d.lap_number) else
                                     f", matched to lap {int(d.lap_number)}, stated time "
                                     f"agrees: {d.stated_time_agrees}") + ")"))
    if b.status == "needs_review":
        out.append(Reason("battle_needs_review", "; ".join(b.issues)))
    return out


def run_battle(b, ctx) -> BattleResult:
    """Analyse one battle; every failure becomes a reason, never an exception."""
    disc: Discovery = ctx["disc"]
    store, session, req = ctx["store"], ctx["session"], ctx["req"]
    reasons: list[Reason] = []
    res = _battle_shell(b, reasons)
    res.output_dir = ctx["out_dir"] / res.battle

    ctx_tables: dict = {}

    def done():
        res.status = status_from(reasons)
        res.reasons = reasons
        res.tables = {**(res.tables or {}), **{k: v for k, v in ctx_tables.items()
                                               if v is not None and len(v)}}
        return res

    if b.status == "not_comparable":
        reasons.append(Reason("battle_not_comparable", "; ".join(b.issues)))
        return done()
    reasons += list(ctx.get("session_limits", []))     # session-wide limitations apply
    reasons += lap_evidence_reasons(b, disc)
    # a red flag is context: its timeline against the two drivers' laps (M07 final rules);
    # a deciding lap overlapping the suspension is still rejected by lap_evidence_reasons
    timeline, rf = red_flag_timeline(b, disc)
    reasons += rf
    ctx_tables["context_timeline"] = timeline
    if not len(ctx["rc"]):
        reasons.append(Reason("race_control_unavailable", "no race-control messages loaded"))
    if ctx["marker_note"]:
        reasons.append(Reason("markers_unavailable", ctx["marker_note"]))
    if status_from(reasons) == "rejected":
        return done()

    # ---- lap identity against FastF1, the official time and the sector times
    laps = {"A": b.lap_a, "B": b.lap_b}
    used, raw, masks, selected = {}, {}, {}, {}
    cond_laps: dict = {}
    for r, lap in laps.items():
        key = (lap.driver, int(lap.lap_number))
        try:
            cfa.find_lap(session, lap.driver, int(lap.lap_number),
                         expected_lap_ms=lap.official_ms)
        except (LookupError, ValueError) as e:
            reasons.append(Reason("lap_identity_mismatch", str(e)))
            continue
        if key not in store.raw:
            reasons.append(Reason("missing_telemetry", f"{key[0]} lap {key[1]}: no car or "
                                  "position telemetry"))
            continue
        if key not in store.laps:
            reasons.append(Reason("unusable_after_cleaning", f"{key[0]} lap {key[1]}"))
            continue
        meta = store.raw[key].meta
        secs = [meta.get(k) for k in ("sector1_ms", "sector2_ms", "sector3_ms")]
        if any(s is None for s in secs) or sum(secs) != meta.get("lap_time_ms") \
                or meta.get("lap_time_ms") != lap.official_ms:
            reasons.append(Reason("missing_sector_times",
                                  f"{key[0]} lap {key[1]}: sectors {secs}, lap "
                                  f"{meta.get('lap_time_ms')} ms, official {lap.official_ms}"))
            continue
        a = store.raw[key].raw.anchors
        if not np.all(np.isfinite([a.t_start, a.t_s1, a.t_s2, a.t_end])) or not (
                a.t_start < a.t_s1 < a.t_s2 < a.t_end):
            reasons.append(Reason("lap_anchor_missing",
                                  f"{key[0]} lap {key[1]}: timing events {a}"))
            continue
        used[r], raw[r] = store.laps[key], store.raw[key]
        masks[r] = store.masks.get(key, np.zeros(len(raw[r].car_t), bool))
        selected[r] = dict(ms=lap.official_ms, segment=lap.segment,
                           set_time_check=lap.set_time_check, selection_status=lap.status)
        cond_laps[r] = (dict(meta, compound=meta.get("compound") or lap.compound,
                             tyre_life=lap.tyre_life), lap.lap_start_utc, lap.lap_end_utc)
    cond, cr = conditions(cond_laps, ctx.get("weather"))
    reasons += cr
    ctx_tables["conditions"] = cond
    if status_from(reasons) == "rejected":
        return done()
    teams = {str(raw[r].meta.get("team")) for r in ("A", "B")}

    # ---- calibration and circuit (other teams only)
    try:
        calib = calibration_for(store, teams)
        if req.position_screen:
            calib = screen_calibration(store, calib)
    except CalibrationError as e:
        reasons.append(Reason("insufficient_calibration", str(e)))
        return done()
    excl = calib.get("position_screen", {}).get("excluded", [])
    if excl:
        reasons.append(Reason("calibration_screened", f"{len(excl)} of "
                              f"{calib['position_screen']['screened']} calibration laps "
                              "excluded: " + "; ".join(
                                  f"{e['driver']} lap {e['lap_number']} ({'/'.join(e['reasons'])}"
                                  f", start/finish offset {e['anchor_dev_m']} m, window drift "
                                  f"{e['max_drift_m']} m)" for e in excl)))
    if calib["n_geometry"] < PREFERRED_GEOMETRY_LAPS or len(calib["teams"]) < PREFERRED_TEAMS:
        reasons.append(Reason("thin_calibration",
                              f"{calib['n_geometry']} geometry laps from "
                              f"{len(calib['teams'])} teams (preferred >= "
                              f"{PREFERRED_GEOMETRY_LAPS} and >= {PREFERRED_TEAMS})"))
    bad_markers = marker_identity_reasons(ctx["markers"], ctx.get("circuit"))
    if bad_markers:
        reasons += bad_markers
        return done()
    try:
        circuit, zones, ev, check = build_battle_circuit(
            store, calib, ctx["markers"], gaps=None if req.legacy_m04 else GAPS)
    except ReferenceDivergenceError as e:
        reasons.append(Reason("reference_divergent", str(e)))
        return done()
    except ValueError as e:
        if "markers too far from the reference" not in str(e):
            reasons.append(Reason("analysis_error", f"circuit model: ValueError: {e}"))
            return done()
        # M04 locate_markers: a marker more than 150 m from this session's own reference line
        # belongs to another circuit or coordinate frame
        reasons.append(Reason("markers_mismatch", f"{e} (M04 rule: more than 150 m from this "
                                                  "session's reference line)"))
        return done()
    except Exception as e:  # noqa: BLE001 - reported as a reason
        reasons.append(Reason("analysis_error", f"circuit model: {type(e).__name__}: {e}"))
        return done()
    if check["profile_points_filled"]:
        reasons.append(Reason("reference_profile_filled",
                              f"{check['profile_points_filled']} of {check['profile_points']} "
                              "reference-profile grid points had fewer than 3 supporting laps "
                              "and were interpolated before zone detection, in zones "
                              + ", ".join(f"Z{z}" for z in check["profile_filled_zones"])))
    thin = {z: s for z, s in check["phase_support"].items()
            if min(s["entry_laps"], s["exit_laps"]) < MIN_PHASE_LAPS}
    if thin:
        reasons.append(Reason("reference_phase_thin",
                              "reference entry or exit rests on fewer than "
                              f"{MIN_PHASE_LAPS} calibration laps in "
                              + ", ".join(f"Z{z} ({s['entry_laps']}/{s['exit_laps']} of "
                                          f"{s['laps']})" for z, s in thin.items())
                              + "; speeds read at those stations are reported unsupported"))

    # ---- pair analysis
    try:
        ba = analyse_battle(used["A"], used["B"], circuit, zones, raw=raw, masks=masks,
                            selected=selected, race_control=ctx["rc"], sigma=ctx["sigma"],
                            calibration=calib, reference_check=check, calibration_events=ev,
                            legacy=req.legacy_m04)
    except RegistrationCoverageError as e:
        reasons.append(Reason("registration_incomplete", str(e)))
        return done()
    except Exception as e:  # noqa: BLE001
        reasons.append(Reason("analysis_error", f"pair analysis: {type(e).__name__}: {e} | "
                              + traceback.format_exc(limit=3).replace("\n", " ")))
        return done()

    # ---- post-analysis checks
    for q in ba.lap_quality.itertuples():
        if str(q.track_status) not in ("1", "", "nan", "None"):
            reasons.append(Reason("track_status_not_green",
                                  f"{q.driver} lap {q.lap_number}: track status codes "
                                  f"{q.track_status} during the lap (session-wide); local "
                                  "exposure is judged from race-control sector messages"))
        if not q.alignment_eligible:
            reasons.append(Reason("lap_not_alignment_eligible",
                                  f"{q.driver} lap {q.lap_number}: {q.eligibility_reasons}"))
        if q.removed_fraction > REMOVED_FRACTION_LIMIT or q.max_in_lap_gap_s > MAX_GAP_LIMIT_S:
            reasons.append(Reason("telemetry_gaps",
                                  f"{q.driver} lap {q.lap_number}: {q.removed_in_lap} of "
                                  f"{q.in_lap_car_samples} in-lap car samples removed "
                                  f"({q.removed_fraction:.0%}), longest gap "
                                  f"{q.max_in_lap_gap_s:.2f} s"))
    fe = ba.flag_exposure
    if ("status" in fe and str(fe["status"].iloc[0]).startswith("not checked")
            and not any(r.code == "markers_unavailable" for r in reasons)):
        reasons.append(Reason("markers_unavailable", "no marshal-sector markers: the local "
                              "yellow-flag check could not run"))
    # a yellow flag is context for the zones its marshal sector overlaps, not for the lap
    regions = flag_regions(ba.flag_exposure, ba.zones, ba.circuit.length)
    reasons += flag_region_reason(regions, len(ba.zones))
    ctx_tables["flag_regions"] = regions
    cov = ba.coverage
    short = cov[(cov.missing_start_m > 0) | (cov.missing_end_m > 0)] if len(cov) else cov
    if len(short):
        reasons.append(Reason("partial_coverage", "; ".join(
            f"{c.lap} method {c.method}: reliable telemetry is registered from "
            f"{c.covers_from_m:.0f} to {c.covers_to_m:.0f} m of 0 to "
            f"{ba.circuit.length:.0f} m (missing {c.missing_start_m:.0f} m at the start, "
            f"{c.missing_end_m:.0f} m before the finish line)" for c in short.itertuples())
            + "; model times there are not computed and nothing is extrapolated"))
    block, local = split_consistency(ba.consistency)
    if len(block):
        reasons.append(Reason("internal_inconsistency",
                              "; ".join(f"{c.check} ({c.detail})" for c in block.itertuples())))
    if len(local):
        reasons.append(Reason("consistency_check_failed",
                              "; ".join(f"{c.check} ({c.detail})" for c in local.itertuples())))
    zs = ba.pair.zone_delta_summary
    n_un = int((zs.status == "unresolved").sum())
    reasons.append(Reason("zone_times_unresolved",
                          f"{n_un} of {len(zs)} zone time differences unresolved"
                          + (" (M04 heuristic, legacy replay)" if req.legacy_m04 else
                             " (model estimates between timing lines are never promoted)")))
    if len(block):                  # an invalid analysis leaves no usable-looking tables
        res.tables = {"consistency": ba.consistency}
        return done()
    _fill_result(res, ba)
    for name in ("corner_summary", "corners", "downstream", "zone_time_summary"):
        if name in res.tables:
            res.tables[name] = mark_zones(res.tables[name], regions)
    res.analysis = ba               # in memory only (not serialised)
    if req.figures and status_from(reasons) != "rejected":
        res.status, res.reasons = status_from(reasons), reasons   # figures show the status
        try:
            from apex.comparison.figures import draw_battle
            res.figures = draw_battle(res, ba, {**ctx, "flag_regions": regions})
        except Exception as e:  # noqa: BLE001
            reasons.append(Reason("figures_unavailable", f"{type(e).__name__}: {e} | "
                                  + traceback.format_exc(limit=4).replace("\n", " ")))
    return done()


def _fill_result(res: BattleResult, ba):
    pa = ba.pair
    o = pa.official.set_index("segment")
    res.official.update(sector_delta_ms={s: int(o.loc[s, "delta_ms"]) for s in o.index},
                        sector_times_ms={s: [int(o.loc[s, "time_a_ms"]),
                                             int(o.loc[s, "time_b_ms"])] for s in o.index})
    cl = ba.corner_long
    zs = pa.zone_delta_summary
    judged = cl[cl.rule.isin(["speed", "min_speed", "station", "gear", "duration"])]
    res.summary = dict(
        n_zones=len(ba.zones), reference_length_m=round(ba.circuit.length, 1),
        s1_station_m=round(ba.circuit.lines.s1, 1), s2_station_m=round(ba.circuit.lines.s2, 1),
        calibration=dict(geometry_laps=ba.calibration["n_geometry"],
                         profile_laps=ba.calibration["n_profile"],
                         teams=ba.calibration["teams"],
                         excluded_teams=ba.calibration["excluded_teams"],
                         seed=list(ba.calibration.get("seed", ())),
                         seed_moved=ba.calibration.get("seed_moved"),
                         **({"position_screen": ba.calibration["position_screen"]}
                            if "position_screen" in ba.calibration else {})),
        reference_check={k: (round(v, 4) if isinstance(v, float) else v)
                         for k, v in ba.reference_check.items()},
        zones_unresolved=int((zs.status == "unresolved").sum()),
        verdict_counts=judged.verdict.value_counts().to_dict(),
        downstream_zones=int(ba.downstream.zone_id.nunique()) if len(ba.downstream) else 0,
        downstream_profiles=ba.downstream_profiles.classification.value_counts().to_dict()
        if len(ba.downstream_profiles) else {},
        consistency_failed=ba.consistency.loc[~ba.consistency.passed, "check"].tolist(),
        removed_in_lap={q.driver: int(q.removed_in_lap) for q in ba.lap_quality.itertuples()})
    zones_df = pd.DataFrame([dict(zone_id=z.zone_id, name=z.name, start_m=z.start_m,
                                  entry_ref_m=z.entry_ref_m, apex_ref_m=z.apex_ref_m,
                                  exit_ref_m=z.exit_ref_m, end_m=z.end_m,
                                  length_m=z.end_m - z.start_m,
                                  v_min_ref_kmh=z.v_min_ref_kmh,
                                  v_start_ref_kmh=z.v_start_ref_kmh,
                                  v_end_ref_kmh=z.v_end_ref_kmh,
                                  entry_ref_laps=ba.reference_check["phase_support"]
                                  .get(z.zone_id, {}).get("entry_laps"),
                                  exit_ref_laps=ba.reference_check["phase_support"]
                                  .get(z.zone_id, {}).get("exit_laps"),
                                  profile_filled=z.zone_id in
                                  ba.reference_check["profile_filled_zones"],
                                  prominence_kmh=z.prominence_kmh,
                                  brake_fraction=z.brake_fraction,
                                  corners=" ".join(z.corners), kinks=" ".join(z.kinks))
                             for z in ba.zones])
    res.tables = {
        "official_sectors": pa.official, "checkpoints": pa.checkpoints, "zones": zones_df,
        "corners": ba.corner_long, "corner_summary": ba.corner_summary,
        "downstream": ba.downstream, "downstream_profiles": ba.downstream_profiles,
        "zone_time_deltas": pa.zone_delta_long, "zone_time_summary": zs,
        "descriptors_all_methods": pa.descriptors, "event_comparison": pa.event_comparison.assign(
            same_direction=(pa.event_comparison.diff_m_min > 0)
            | (pa.event_comparison.diff_m_max < 0)),
        "lap_quality": ba.lap_quality, "flag_exposure": ba.flag_exposure,
        "registration_coverage": ba.coverage,
        "consistency": ba.consistency, "sampling": pa.sampling,
        "corner_markers": ba.circuit.corners[[c for c in ("label", "number", "letter",
                                                          "station_m", "offset_m")
                                              if c in ba.circuit.corners.columns]],
        "calibration_laps": pd.DataFrame(
            [dict(driver=k[0], lap_number=k[1], role="geometry") for k in
             ba.calibration["geometry"]]
            + [dict(driver=k[0], lap_number=k[1], role="profile") for k in
               ba.calibration["profile"]]),
        "delta_curves": pd.DataFrame({"station_m": pa.curves["grid"],
                                      **{f"delta_ms_{m}": 1e3 * pa.curves[m]
                                         for m in pa.curves if m != "grid"}}),
    }


def _write(result: ComparisonResult, disc, store, heldout, log):
    """Write the record; a failure becomes a coded session-level rejection (the in-memory
    result is still returned), never an unhandled exception (Codex cycle 3, finding 3)."""
    from apex.comparison.outputs import write_outputs
    try:
        write_outputs(result, disc, store, heldout, battle_laps=battle_lap_records(disc))
    except Exception as e:  # noqa: BLE001
        log(f"  WARNING: writing outputs failed: {type(e).__name__}: {e}")
        result.reasons.append(Reason("output_error", f"{type(e).__name__}: {e}"))
