"""End-to-end battle pipeline of the M07 backend on synthetic laps (no FastF1, no network).

The figure-eight test circuit (apex.alignment.synthetic) with brake and throttle channels from
the true speed profile (tests/corners/csynth.py). Driver A's lap is 1 m/s faster everywhere
than driver B's, so the official gap, its sign and the corner speed differences are known.
Calibration laps come from six other teams. The battle, its deciding-lap evidence and the
session discovery are built by hand, exactly as apex.comparison.discovery would build them.
"""

import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from apex.comparison import engine
from apex.comparison.contracts import QualifyingComparisonRequest
from apex.comparison.discovery import Discovery
from apex.comparison.laps import prepare_laps
from apex.corners.telemetry import LapTelemetry
from apex.qualifying.battles import Battle
from apex.qualifying.laps import LapSelection

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "corners"))
from csynth import circuit as synthetic_circuit  # noqa: E402
from csynth import synthetic_tel  # noqa: E402

T0 = pd.Timestamp("2030-06-01 14:00:00", tz="UTC")


def _lap(seed, driver, team, lap=1, speed_offset=0.0, **meta):
    tel, _, _ = synthetic_tel(seed, driver=driver, lap=lap, speed_offset=speed_offset)
    m = dict(tel.meta, team=team, compound="SOFT", **meta)
    m["sector3_ms"] = m["lap_time_ms"] - m["sector1_ms"] - m["sector2_ms"]  # exact sum
    # csynth's constant RPM and gear with quantised speed would look like a frozen car feed
    # (identical speed, RPM and gear); real RPM varies from sample to sample.
    rpm = 5000.0 + 30.0 * tel.speed_kmh + 0.37 * np.arange(len(tel.car_t))
    return LapTelemetry(raw=replace(tel.raw, meta=m), throttle_pct=tel.throttle_pct,
                        brake=tel.brake, gear=tel.gear, rpm=rpm, meta=m)


@pytest.fixture(scope="module")
def laps():
    out = {("AAA", 5): _lap(100, "AAA", "TA", 5, 1.0),
           ("BBB", 7): _lap(101, "BBB", "TB", 7, 0.0)}
    k = 0
    for t in range(6):
        for d in range(2):
            for lap in (2, 3):
                drv = f"C{t}{d}"
                out[(drv, lap)] = _lap(200 + k, drv, f"T{t}", lap, speed_offset=0.2 * (k % 3))
                k += 1
    return out


def _selection(tel, segment="Q3", status="matched", **kw):
    m = tel.meta
    start = T0 + pd.to_timedelta(float(tel.raw.anchors.t_start), unit="s")
    end = start + pd.to_timedelta(int(m["lap_time_ms"]), unit="ms")
    base = dict(driver=m["driver"], driver_number=m["driver"], segment=segment,
                official_ms=m["lap_time_ms"], status=status, lap_number=m["lap_number"],
                lap_time_ms=m["lap_time_ms"], lap_start_utc=start, lap_end_utc=end,
                set_time_check="unavailable", rc_deleted=False, provider_deleted=False,
                is_accurate=True, track_status="1", compound="SOFT")
    base.update(kw)
    return LapSelection(**base)


def _battle(laps, *, sel_a=None, sel_b=None, status="confirmed", segment="Q3"):
    a, b = laps[("AAA", 5)], laps[("BBB", 7)]
    sa = sel_a or _selection(a, segment)
    sb = sel_b or _selection(b, segment)
    ta, tb = a.meta["lap_time_ms"], b.meta["lap_time_ms"]
    return Battle(battle_id="2030-Synthetic GP-Q:A", category="A", title="Pole position battle",
                  segment=segment, primary=True, definition="Q3 rank 1 vs Q3 rank 2, Q3 laps",
                  status=status, driver_a="AAA", driver_b="BBB", number_a="AAA",
                  number_b="BBB", team_a="TA", team_b="TB", rank_a=1, rank_b=2,
                  time_a_ms=ta, time_b_ms=tb, delta_t_ms=ta - tb, margin_ms=tb - ta,
                  lap_a=sa, lap_b=sb)


def _disc(laps, *, restarts=0, suspended=(), deletions=None, start=T0):
    """suspended: (aborted, resumed) UTC pairs."""
    rows = [dict(driver_number=k[0], lap_number=k[1], segment="Q3", provider_segment="Q3",
                 lap_time_ms=v.meta["lap_time_ms"]) for k, v in laps.items()]
    windows = {"Q3": dict(start_utc=start, end_utc=T0 + pd.to_timedelta(3600, unit="s"),
                          restarts=restarts, suspended_utc=[a for a, _ in suspended],
                          resumed_utc=[r for _, r in suspended])}
    dl = deletions if deletions is not None else pd.DataFrame(
        columns=["driver_number", "driver", "match_method", "lap_number",
                 "stated_time_ms", "stated_time_agrees", "message"])
    return Discovery(analysis=None, format=None, audit=pd.DataFrame(rows), deletions=dl,
                     race_control=pd.DataFrame(), incidents=pd.DataFrame(), windows=windows,
                     classification_source="synthetic", crosscheck=pd.DataFrame(),
                     fia_note="synthetic")


def _marshal_sectors():
    """Three marshal-sector markers placed on the synthetic figure-eight reference, so the
    local yellow-flag check can run (a circuit without them is 'limited')."""
    ref = synthetic_circuit()[0]
    xy = ref.point_at(np.array([0.15, 0.5, 0.85]) * ref.length)
    return pd.DataFrame({"label": ["MS1", "MS2", "MS3"], "number": [1, 2, 3],
                         "letter": ["", "", ""], "x_m": xy[:, 0], "y_m": xy[:, 1],
                         "angle_deg": [0.0, 0.0, 0.0]})


def _ctx(laps, tmp_path, *, store=None, disc=None, figures=False):
    empty = pd.DataFrame(columns=["label", "number", "letter", "x_m", "y_m", "angle_deg"])
    rc = pd.DataFrame([dict(time_utc=T0, session_time_s=0.0, category="Flag", flag="GREEN",
                            scope="Track", sector=np.nan, message="GREEN LIGHT - PIT EXIT OPEN")])
    return dict(session=None, disc=disc or _disc(laps), store=store or prepare_laps(laps),
                sigma=dict(source="not run", description="no session timing check run"),
                info=dict(event="Synthetic Grand Prix", location="figure eight",
                          fastf1="n/a"),
                markers={"corners": empty, "marshal_sectors": _marshal_sectors(),
                         "rotation_deg": 0.0, "source": "synthetic"},
                marker_note=None, rc=rc, colours={"TA": "#3671C6", "TB": "#FF8000"},
                req=QualifyingComparisonRequest(2030, "Synthetic", figures=figures),
                out_dir=tmp_path, log=lambda *a: None)


@pytest.fixture(autouse=True)
def _find_lap(monkeypatch, laps):
    def find(session, driver, lap_number, expected_lap_ms=None):
        tel = next(t for (d, n), t in laps.items() if d == driver and n == lap_number)
        if expected_lap_ms is not None and tel.meta["lap_time_ms"] != expected_lap_ms:
            raise ValueError("lap identity not confirmed")
        return tel
    monkeypatch.setattr(engine.cfa, "find_lap", find)


def codes(res):
    return [r.code for r in res.reasons]


@pytest.fixture(scope="module")
def complete(laps, tmp_path_factory):
    import apex.comparison.engine as eng
    mp = pytest.MonkeyPatch()
    mp.setattr(eng.cfa, "find_lap", lambda s, d, n, expected_lap_ms=None: None)
    try:
        res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path_factory.mktemp("b"),
                                                     figures=True))
    finally:
        mp.undo()
    return res


def test_full_battle_is_complete_with_known_signs(complete, laps):
    res = complete
    assert res.status == "complete", res.reasons
    assert [r.code for r in res.reasons if r.severity != "note"] == []
    assert "zone_times_unresolved" in codes(res)
    off = res.tables["official_sectors"].set_index("segment")
    a, b = laps[("AAA", 5)].meta, laps[("BBB", 7)].meta
    assert off.loc["lap", "delta_ms"] == a["lap_time_ms"] - b["lap_time_ms"] < 0   # A faster
    zs = res.tables["zone_time_summary"]
    assert set(zs.status) == {"unresolved"}
    mins = res.tables["corners"]
    mins = mins[mins.quantity == "minimum sampled speed"]
    assert (mins.delta > 0).mean() > 0.6               # A is 1 m/s (3.6 km/h) faster
    assert {"A higher"} >= set(mins.verdict) - {"within resolution"}
    cs = res.tables["checkpoints"]
    d = cs[cs.method == "D"].set_index("checkpoint")
    assert abs(d.loc["finish", "error_ms"]) < 1.0       # D reproduces the official gap


def test_full_battle_tables_and_calibration_exclude_compared_teams(complete):
    res = complete
    for name in ("corners", "corner_summary", "downstream_profiles", "lap_quality", "zones",
                 "calibration_laps", "delta_curves", "consistency"):
        assert name in res.tables
    cal = res.summary["calibration"]
    assert cal["excluded_teams"] == ["TA", "TB"]
    assert not {"TA", "TB"} & set(cal["teams"])
    assert not res.tables["calibration_laps"].driver.isin(["AAA", "BBB"]).any()
    assert res.summary["reference_check"]["passed"]


def test_figures_render_for_a_synthetic_battle(complete):
    """The full inventory: every figure type, one atlas page per six zones, and a
    following-straights figure exactly when a zone qualifies."""
    names = [p.name for p in complete.figures]
    n_pages = -(-complete.summary["n_zones"] // 6)
    expected = (["m07_A_01_circuit_speed_maps.png", "m07_A_02_lap_overlay.png"]
                + [f"m07_A_03_corner_atlas_p{i}.png" for i in range(1, n_pages + 1)]
                + ["m07_A_04_corner_phase_summary.png", "m07_A_05_event_locations.png"]
                + (["m07_A_06_following_straights.png"]
                   if len(complete.tables["downstream_profiles"]) else [])
                + ["m07_A_07_timing.png", "m07_A_08_data_quality.png"])
    assert names == expected
    assert all(p.exists() and p.stat().st_size > 20_000 for p in complete.figures)
    assert sorted(p.name for p in complete.figures[0].parent.iterdir()) == sorted(expected)


# ------------------------------------------------------------------ failure matrix
def test_not_comparable_battle_is_rejected(laps, tmp_path):
    b = _battle(laps, status="not_comparable")
    b.issues = ("BBB set no official time in Q3; no replacement driver is substituted",)
    res = engine.run_battle(b, _ctx(laps, tmp_path))
    assert res.status == "rejected" and codes(res) == ["battle_not_comparable"]


@pytest.mark.parametrize("kw, code", [
    (dict(status="unmatched", lap_number=None), "lap_not_identified"),
    (dict(status="ambiguous"), "lap_not_identified"),
    (dict(rc_deleted=True, status="matched_with_conflict"), "deciding_lap_deleted"),
    (dict(provider_deleted=True), "deciding_lap_deleted"),
    (dict(set_time_check="mismatch", set_time_offset_s=12.0), "lap_not_identified"),
])
def test_invalid_deciding_lap_is_rejected_never_substituted(laps, tmp_path, kw, code):
    sel_b = _selection(laps[("BBB", 7)], **kw)
    res = engine.run_battle(_battle(laps, sel_b=sel_b), _ctx(laps, tmp_path))
    assert res.status == "rejected" and code in codes(res)
    assert not res.tables


def test_lap_in_the_wrong_segment_is_rejected(laps, tmp_path):
    disc = _disc(laps)
    disc.audit.loc[disc.audit.driver_number == "BBB", "provider_segment"] = "Q2"
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path, disc=disc))
    assert res.status == "rejected" and "lap_segment_conflict" in codes(res)


def test_lap_spanning_a_red_flag_is_rejected(laps, tmp_path):
    sel = _selection(laps[("BBB", 7)])
    t = sel.lap_start_utc + pd.to_timedelta(20, unit="s")
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path, disc=_disc(
        laps, restarts=1, suspended=[(t, t + pd.to_timedelta(900, unit="s"))])))
    assert res.status == "rejected"
    assert {"lap_spans_suspension", "segment_interrupted"} <= set(codes(res))


def test_contradictory_deletion_evidence_limits_the_battle(laps):
    dl = pd.DataFrame([dict(driver_number="BBB", driver="BBB", match_method="unmatched",
                            lap_number=pd.NA, stated_time_ms=pd.NA, stated_time_agrees=None,
                            message="CAR BBB TIME 1:30.000 DELETED - TRACK LIMITS")])
    reasons = engine.lap_evidence_reasons(_battle(laps), _disc(laps, deletions=dl))
    assert [r.code for r in reasons] == ["deletion_evidence_conflict"]
    assert reasons[0].severity == "limited"


def test_faster_undeleted_lap_limits_the_battle(laps):
    sel = _selection(laps[("BBB", 7)], status="matched_with_conflict",
                     notes=("faster lap(s) not flagged deleted, so validity metadata is "
                            "incomplete: lap 6",))
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel), _disc(laps))
    assert [r.code for r in reasons] == ["lap_match_conflict"]


def test_official_order_tie_needs_review_is_limited(laps):
    b = _battle(laps, status="needs_review")
    b.issues = ("identical official times; order taken from the official classification",)
    reasons = engine.lap_evidence_reasons(b, _disc(laps))
    assert [r.code for r in reasons] == ["battle_needs_review"]


def test_lap_identity_mismatch_is_rejected(laps, tmp_path, monkeypatch):
    monkeypatch.setattr(engine.cfa, "find_lap", lambda *a, **k: (_ for _ in ()).throw(
        ValueError("LapTime 90001 ms != expected 90000 ms")))
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path))
    assert res.status == "rejected" and set(codes(res)) == {"lap_identity_mismatch"}


def test_missing_telemetry_is_rejected(laps, tmp_path):
    store = prepare_laps({k: v for k, v in laps.items() if k != ("BBB", 7)})
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path, store=store))
    assert res.status == "rejected" and "missing_telemetry" in codes(res)


def test_missing_sector_time_is_rejected(laps, tmp_path):
    bad = dict(laps)
    t = laps[("BBB", 7)]
    m = dict(t.meta, sector2_ms=None)
    bad[("BBB", 7)] = LapTelemetry(raw=t.raw, throttle_pct=t.throttle_pct, brake=t.brake,
                                   gear=t.gear, rpm=t.rpm, meta=m)
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path, store=prepare_laps(bad)))
    assert res.status == "rejected" and "missing_sector_times" in codes(res)


def test_insufficient_calibration_is_rejected(laps, tmp_path):
    few = {k: v for k, v in laps.items() if v.meta["team"] in ("TA", "TB", "T0", "T1")}
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path, store=prepare_laps(few)))
    assert res.status == "rejected" and "insufficient_calibration" in codes(res)


def test_wet_tyres_are_recorded(laps, tmp_path):
    wet = dict(laps)
    t = laps[("AAA", 5)]
    m = dict(t.meta, compound="INTERMEDIATE")
    wet[("AAA", 5)] = LapTelemetry(raw=t.raw, throttle_pct=t.throttle_pct, brake=t.brake,
                                   gear=t.gear, rpm=t.rpm, meta=m)
    few = {k: v for k, v in wet.items() if v.meta["team"] in ("TA", "TB", "T0")}
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path, store=prepare_laps(few)))
    assert "wet_tyres" in codes(res)           # recorded before calibration fails
    assert np.isin(["insufficient_calibration"], codes(res)).all()


# ------------------------------------------------------------------ Codex cycle 2, findings 1-2
def _sec(x):
    return pd.to_timedelta(x, unit="s")


def test_lap_wholly_inside_a_suspension_is_rejected(laps):
    """The red flag falls BEFORE the lap starts and the restart AFTER it ends: no 'Aborted'
    lies inside the lap, but the lap overlaps the suspension."""
    sel = _selection(laps[("BBB", 7)])
    pair = (sel.lap_start_utc - _sec(1), sel.lap_end_utc + _sec(600))
    reasons = engine.lap_evidence_reasons(_battle(laps), _disc(laps, restarts=1,
                                                                suspended=[pair]))
    assert "lap_spans_suspension" in [r.code for r in reasons]


def test_lap_after_the_restart_is_accepted(laps):
    sel = _selection(laps[("BBB", 7)])
    pair = (sel.lap_start_utc - _sec(900), sel.lap_start_utc - _sec(1))
    reasons = engine.lap_evidence_reasons(_battle(laps), _disc(laps, restarts=1,
                                                                suspended=[pair]))
    assert reasons == []


def test_lap_starting_before_its_segment_is_rejected(laps):
    sel = _selection(laps[("BBB", 7)])
    reasons = engine.lap_evidence_reasons(_battle(laps),
                                          _disc(laps, start=sel.lap_start_utc + _sec(5)))
    assert "lap_segment_conflict" in [r.code for r in reasons]


def test_missing_fastf1_split_leaves_the_segment_uncorroborated(laps):
    disc = _disc(laps)
    disc.audit.loc[disc.audit.driver_number == "AAA", "provider_segment"] = None
    reasons = engine.lap_evidence_reasons(_battle(laps), disc)
    assert [(r.code, r.severity) for r in reasons] == [("segment_not_corroborated", "limited")]


def _deletion(laps, **kw):
    d = dict(driver_number="BBB", driver="BBB", match_method="incident_time", lap_number=7,
             stated_time_ms=laps[("BBB", 7)].meta["lap_time_ms"] + 1000,
             stated_time_agrees=False, message="CAR BBB TIME 1:31.000 DELETED - TRACK LIMITS")
    d.update(kw)
    return pd.DataFrame([d])


def test_contradictory_deletion_on_the_deciding_lap_leaves_validity_unresolved(laps):
    """The matcher put a deletion on lap 7 although the stated time differs by 1 s; the audit
    then marks lap 7 deleted. That is not evidence that lap 7 was deleted."""
    sel = _selection(laps[("BBB", 7)], rc_deleted=True, status="matched_with_conflict",
                     notes=("the only lap(s) with the official time are flagged deleted: x",))
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel),
                                          _disc(laps, deletions=_deletion(laps)))
    codes_ = [r.code for r in reasons]
    assert "lap_validity_unresolved" in codes_ and "deciding_lap_deleted" not in codes_


def test_deletion_stating_the_deciding_time_but_matched_elsewhere_is_unresolved(laps):
    dl = _deletion(laps, lap_number=3, stated_time_ms=laps[("BBB", 7)].meta["lap_time_ms"])
    reasons = engine.lap_evidence_reasons(_battle(laps), _disc(laps, deletions=dl))
    assert "lap_validity_unresolved" in [r.code for r in reasons]


def test_consistent_deletion_of_the_deciding_lap_is_a_deleted_lap(laps):
    dl = _deletion(laps, stated_time_ms=laps[("BBB", 7)].meta["lap_time_ms"],
                   stated_time_agrees=True)
    sel = _selection(laps[("BBB", 7)], rc_deleted=True, status="matched_with_conflict")
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel), _disc(laps, deletions=dl))
    assert [r.code for r in reasons] == ["deciding_lap_deleted"]


def test_incomplete_registration_is_a_specific_rejection(laps, tmp_path, monkeypatch):
    """M06 failure mode (Las Vegas): a registration does not cover the whole reference lap,
    so the finish-line gap cannot be evaluated. Reported by method and lap, not as a generic
    analysis error."""
    import apex.comparison.analysis as an

    real = an.register_all

    def short(tel, ref, lines, methods, cfg):
        out = real(tel, ref, lines, methods, cfg)
        if tel.meta["driver"] == "BBB":
            tr = out["C"]
            keep = tr.sigma < 0.9 * ref.length
            out["C"] = replace(tr, t=tr.t[keep], sigma=tr.sigma[keep])
        return out
    monkeypatch.setattr(an, "register_all", short)
    monkeypatch.setattr(an, "analyse_pair", lambda *a, **k: (_ for _ in ()).throw(
        ValueError("Requested station outside reconstructed coverage")))
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path))
    assert res.status == "rejected"
    r = [x for x in res.reasons if x.code == "registration_incomplete"]
    assert r and "BBB lap 7" in r[0].message and "C" in r[0].message


# ------------------------------------------------------------------ Codex cycle 3, finding 1
def test_contradictory_deletion_on_an_equal_time_candidate_rejects(laps):
    """Laps 7 and 8 carry the same official time; a contradictory deletion was matched to lap
    7, so the validity audit removed it and the selector chose lap 8. Choosing between equal-
    time laps on contradictory evidence is a substitution risk, so the battle is rejected."""
    sel = _selection(laps[("BBB", 7)], lap_number=8, candidate_laps=(7, 8))
    dl = _deletion(laps, lap_number=7)
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel), _disc(laps, deletions=dl))
    assert "lap_validity_unresolved" in [r.code for r in reasons]


def test_flag_check_without_marshal_sectors_is_not_a_negative_result(complete, laps):
    """Codex cycle 3, finding 2: the synthetic circuit has no marshal-sector markers, so the
    local yellow-flag check did not run and the report must not say 'no flags'."""
    from apex.comparison.analysis import flag_exposure
    from apex.comparison.contracts import ComparisonResult, QualifyingComparisonRequest
    from apex.comparison.report import battle_report

    ba = complete.analysis
    assert complete.tables["flag_exposure"].status.iloc[0] == \
        "no sector flags during either lap"                 # with markers the check runs
    bare = replace(ba.circuit, marshal_sectors=ba.circuit.marshal_sectors.iloc[0:0])
    fe, _ = flag_exposure(ba.pair, bare, _ctx(laps, None)["rc"])
    assert fe.status.iloc[0].startswith("not checked")
    tables = dict(complete.tables, flag_exposure=fe)
    shown = replace(complete, tables=tables)
    text = battle_report(ComparisonResult(QualifyingComparisonRequest(2030, "Synthetic"),
                                          {"event": "Synthetic GP"}, [shown]), shown)
    assert "**not checked**" in text and "none during either lap" not in text


# ------------------------------------------- Codex cycle 3, finding 1: closure reproduction
def test_equal_time_substitution_reproduced_through_the_m03_selector(laps):
    """Reproduces the cycle-3 blocking defect on the real M03 path, not a hand-built selection.

    BBB laps 7 and 8 both carry the official time. A race-control deletion is matched to lap 7
    although its stated time differs (contradictory evidence). The M03 validity audit marks
    lap 7 invalid, so the selector returns lap 8 with status 'matched' and no note: on its
    own, nothing downstream would see that the identity of the deciding lap rested on
    contradictory evidence. Before the correction the evidence rule checked only the selected
    lap (8), so the battle passed. Now any lap carrying the official time is a candidate and
    the battle is rejected with lap_validity_unresolved."""
    from apex.qualifying.laps import select_counted_lap, validity_audit

    off = laps[("BBB", 7)].meta["lap_time_ms"]
    rows = pd.DataFrame([dict(driver_number="BBB", lap_number=n, segment="Q3",
                              lap_time_ms=off, provider_deleted=False, is_accurate=True,
                              start_utc=T0, end_utc=T0, track_status="1")
                         for n in (7, 8)])
    matched = pd.DataFrame([dict(driver_number="BBB", lap_number=7, action="deleted",
                                 reason="TRACK LIMITS", message_utc=T0)])
    audit = validity_audit(rows, matched)
    sel = select_counted_lap(audit, "BBB", "Q3", off, driver="BBB")
    # the hazard: a clean-looking selection of the other equal-time lap
    assert sel.status == "matched" and sel.lap_number == 8 and sel.candidate_laps == (7, 8)
    assert sel.notes == ()

    battle_sel = _selection(laps[("BBB", 7)], lap_number=8, candidate_laps=sel.candidate_laps)
    dl = _deletion(laps, lap_number=7)                    # stated time disagrees with lap 7
    disc = _disc(laps, deletions=dl)
    # pre-correction rule: only the selected lap was checked (no candidate information)
    before = engine.lap_evidence_reasons(
        _battle(laps, sel_b=replace(battle_sel, candidate_laps=())), disc)
    assert "lap_validity_unresolved" not in [r.code for r in before]
    # corrected rule
    after = engine.lap_evidence_reasons(_battle(laps, sel_b=battle_sel), disc)
    hit = [r for r in after if r.code == "lap_validity_unresolved"]
    assert hit and hit[0].severity == "rejected" and "BBB lap 8" in hit[0].message


def test_consistent_deletion_of_one_equal_time_lap_is_not_a_substitution(laps):
    """Boundary of the correction: when the deletion of lap 7 is consistent with its own text,
    the official time stands on lap 8, so the evidence rule must not reject the battle."""
    off = laps[("BBB", 7)].meta["lap_time_ms"]
    sel = _selection(laps[("BBB", 7)], lap_number=8, candidate_laps=(7, 8))
    dl = _deletion(laps, lap_number=7, stated_time_ms=off, stated_time_agrees=True)
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel), _disc(laps, deletions=dl))
    # (lap 8 is not in the synthetic audit, so its segment is uncorroborated: a limitation)
    assert not [r for r in reasons if r.severity == "rejected"]
    assert "deletion_evidence_conflict" not in [r.code for r in reasons]


def test_unmatched_deletion_stating_the_official_time_rejects_equal_time_selection(laps):
    """A deletion with no lap assigned but stating the official time touches every candidate."""
    off = laps[("BBB", 7)].meta["lap_time_ms"]
    sel = _selection(laps[("BBB", 7)], lap_number=8, candidate_laps=(7, 8))
    dl = _deletion(laps, lap_number=np.nan, stated_time_ms=off, stated_time_agrees=np.nan,
                   match_method="unmatched")
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel), _disc(laps, deletions=dl))
    assert "lap_validity_unresolved" in [r.code for r in reasons]


def test_deletion_naming_the_car_with_a_leading_zero_still_reaches_the_evidence_gate(laps):
    """Codex closure review, 28 Nov 2026: a deletion for car 04 was ignored when the provider
    writes 4, so an unmatched deletion stating the official time did not reject the battle.
    The gate compares car numbers as numbers."""
    off = laps[("BBB", 7)].meta["lap_time_ms"]
    sel = _selection(laps[("BBB", 7)], driver_number="4", lap_number=8, candidate_laps=(7, 8))
    dl = _deletion(laps, driver_number="04", lap_number=np.nan, stated_time_ms=off,
                   stated_time_agrees=np.nan, match_method="unmatched")
    reasons = engine.lap_evidence_reasons(_battle(laps, sel_b=sel), _disc(laps, deletions=dl))
    assert "lap_validity_unresolved" in [r.code for r in reasons]


# ------------------------------- no reuse of another event circuit model or markers (remediation)
def _markers_at(fractions):
    ref = synthetic_circuit()[0]
    xy = ref.point_at(np.array(fractions) * ref.length)
    n = len(fractions)
    return pd.DataFrame({"label": [f"MS{k + 1}" for k in range(n)], "number": list(range(1, n + 1)),
                         "letter": [""] * n, "x_m": xy[:, 0], "y_m": xy[:, 1],
                         "angle_deg": [0.0] * n})


def test_markers_labelled_for_another_circuit_are_refused(laps, tmp_path):
    ctx = _ctx(laps, tmp_path)
    ctx["circuit"] = dict(year=2030, circuit_key=7)
    ctx["markers"] = dict(ctx["markers"], year=2030, circuit_key=8)
    res = engine.run_battle(_battle(laps), ctx)
    assert res.status == "rejected" and "markers_mismatch" in codes(res)


def test_markers_from_another_circuit_geometry_are_refused(laps, tmp_path):
    """Correctly labelled markers that do not lie on this session reference line (here moved
    2 km) come from another circuit or coordinate frame: refused, never projected."""
    ctx = _ctx(laps, tmp_path)
    ms = ctx["markers"]["marshal_sectors"].copy()
    ms["x_m"] += 2000.0
    ctx["markers"] = dict(ctx["markers"], marshal_sectors=ms)
    res = engine.run_battle(_battle(laps), ctx)
    assert res.status == "rejected" and "markers_mismatch" in codes(res)


def test_two_events_in_one_process_never_share_a_circuit_model(laps, tmp_path):
    """Event Y (four calibration teams, its own markers) gives the same circuit model and tables
    whether it runs alone or straight after event X (six teams, other markers)."""
    y_laps = {k: v for k, v in laps.items() if not k[0].startswith(("C4", "C5"))}

    def ctx_for(lap_set, fractions, key, sub):
        c = _ctx(lap_set, tmp_path / sub, store=prepare_laps(lap_set))
        c["circuit"] = dict(year=2030, circuit_key=key)
        c["markers"] = dict(c["markers"], marshal_sectors=_markers_at(fractions), year=2030,
                            circuit_key=key)
        return c

    y_alone = engine.run_battle(_battle(laps), ctx_for(y_laps, (0.3, 0.6, 0.9), 2, "y1"))
    x = engine.run_battle(_battle(laps), ctx_for(laps, (0.15, 0.5, 0.85), 1, "x"))
    y_after = engine.run_battle(_battle(laps), ctx_for(y_laps, (0.3, 0.6, 0.9), 2, "y2"))
    for r in (y_alone, x, y_after):
        assert r.status != "rejected", r.reasons
    sy, sx = (r.analysis.circuit.marshal_sectors.station_m.to_numpy()
              for r in (y_after, x))
    assert np.allclose(sy, y_alone.analysis.circuit.marshal_sectors.station_m.to_numpy())
    assert not np.allclose(sy, sx)
    assert len(y_after.analysis.calibration["teams"]) == 4
    assert len(x.analysis.calibration["teams"]) == 6
    assert y_after.analysis.circuit.ref.length == y_alone.analysis.circuit.ref.length
    pd.testing.assert_frame_equal(y_after.tables["corner_summary"],
                                  y_alone.tables["corner_summary"])


# ------------------------- partial coverage (remediation of the three rejected sweep battles)
def test_lap_whose_registration_stops_before_the_line_keeps_its_covered_part(laps, tmp_path,
                                                                            monkeypatch):
    """Melbourne C / Las Vegas A pattern: removed frozen frames leave one lap without reliable
    samples over its last metres, so a registration ends before the finish line. The covered
    part is analysed; the uncovered end is reported (partial_coverage, limited); model times
    there are NaN, never extrapolated; whole-lap checks of that method are not evaluable."""
    import apex.corners.atlas as atlas

    real = atlas.register_all

    def short(tel, ref, lines, methods, cfg):
        out = real(tel, ref, lines, methods, cfg)
        if tel.meta["driver"] == "BBB":
            tr = out["C"]
            keep = tr.sigma < 0.97 * ref.length
            out["C"] = replace(tr, t=tr.t[keep], sigma=tr.sigma[keep])
        return out
    monkeypatch.setattr(atlas, "register_all", short)
    res = engine.run_battle(_battle(laps), _ctx(laps, tmp_path))
    assert res.status == "limited", res.reasons
    assert "partial_coverage" in codes(res) and "registration_incomplete" not in codes(res)
    assert "internal_inconsistency" not in codes(res)
    cov = res.tables["registration_coverage"].set_index(["role", "method"])
    assert cov.loc[("B", "C"), "missing_end_m"] > 0
    assert cov.loc[("A", "C"), "missing_end_m"] == 0 and cov.loc[("B", "D"), "missing_end_m"] == 0
    fin = res.tables["checkpoints"].set_index(["checkpoint", "method"])
    assert np.isnan(fin.loc[("finish", "C"), "model_delta_ms"])
    assert np.isfinite(fin.loc[("finish", "D"), "model_delta_ms"])
    zl = res.tables["zone_time_deltas"]
    last = zl[zl.zone_id == zl.zone_id.max()].set_index("method")
    assert np.isnan(last.loc["C", "delta_ms"]) and np.isfinite(last.loc["D", "delta_ms"])
    cons = res.tables["consistency"]
    assert not cons[~cons.evaluable].empty and cons[~cons.evaluable].check.str.contains(
        "(C)", regex=False).all()


def test_default_timing_still_refuses_stations_outside_coverage():
    """The M04 path is unchanged: without partial=True an uncovered station raises."""
    from apex.alignment.method_e import StationTrack  # noqa: F401 - type of the track below
    from apex.corners.timing import time_at

    class Track:
        def covers(self, s):
            return 0.0 <= float(np.atleast_1d(s)[0]) <= 10.0

        def time_at(self, s):
            s = np.atleast_1d(s)
            if not all(0.0 <= x <= 10.0 for x in s):
                raise ValueError("Requested station outside reconstructed coverage")
            return s / 10.0
    with pytest.raises(ValueError):
        time_at(Track(), [5.0, 12.0])
    out = time_at(Track(), [5.0, 12.0], partial=True)
    assert out[0] == 0.5 and np.isnan(out[1])


def test_unmatched_deletion_published_before_the_segment_started_is_not_in_it(laps):
    """Sochi 2020 battle A: an unmatched deletion of a 13:52.728 lap (the lap spanning the Q2
    red flag) was published at 12:50:32 UTC; Q3 started at 12:59:00. A deletion is published
    after its lap, so it cannot concern a lap of a segment that had not started. Published
    after the segment start, the same deletion still limits the battle."""
    early = _deletion(laps, lap_number=np.nan, stated_time_ms=832728, stated_time_agrees=np.nan,
                      match_method="unmatched", message_utc=T0 - pd.Timedelta(8, unit="min"))
    reasons = engine.lap_evidence_reasons(_battle(laps), _disc(laps, deletions=early))
    assert "deletion_evidence_conflict" not in [r.code for r in reasons]
    late = early.assign(message_utc=T0 + pd.Timedelta(8, unit="min"))
    reasons = engine.lap_evidence_reasons(_battle(laps), _disc(laps, deletions=late))
    assert "deletion_evidence_conflict" in [r.code for r in reasons]
