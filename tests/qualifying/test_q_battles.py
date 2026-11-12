import json

import pandas as pd
import pytest
from qsynth import T0, empty_matches, field, knockout_table, lap_frame, lap_rows

from apex.qualifying import (
    ComparisonRequest,
    analyse_qualifying,
    knockout_format,
    normalize_classification,
    validity_audit,
)
from apex.qualifying.battles import analysis_json, battles_frame, segments_frame

SEGS = ("Q1", "Q2", "Q3")


def run(q1, q2, q3, n=None, adv=(16, 10), audit=None, supplemental=(), **kw):
    t = normalize_classification(knockout_table(q1, q2, q3, adv=adv, **kw), SEGS)
    fmt = knockout_format(n or len(q1))
    return analyse_qualifying(t, fmt, session_label="test", audit=audit,
                              supplemental=supplemental)


def by_cat(a):
    return {b.category if b.primary else b.battle_id.split(":")[-1]: b for b in a.battles}


# ---------------------------------------------------------------- criteria 1, 3, 11

def test_three_primary_battles_in_a_22_car_session():
    q1, q2, q3 = field(22)
    a = run(q1, q2, q3)
    b = by_cat(a)
    assert (b["A"].driver_a, b["A"].driver_b, b["A"].margin_ms) == ("D01", "D02", 30)
    assert (b["B"].rank_a, b["B"].rank_b, b["B"].driver_a, b["B"].driver_b) == (10, 11, "D10",
                                                                              "D11")
    assert (b["C"].rank_a, b["C"].rank_b, b["C"].driver_a, b["C"].driver_b) == (16, 17, "D16",
                                                                              "D17")
    assert b["B"].margin_ms == 40 and b["C"].margin_ms == 50
    for x in b.values():
        assert x.delta_t_ms == -x.margin_ms  # T_A - T_B, A ahead
        assert x.status == "official_only" and not x.issues
    assert a.issues == []


@pytest.mark.parametrize("n,cut1", [(20, 15), (24, 17)])
def test_alternate_field_sizes(n, cut1):
    q1, q2, q3 = field(n, adv=(cut1, 10))
    b = by_cat(run(q1, q2, q3, adv=(cut1, 10)))
    assert (b["C"].rank_a, b["C"].rank_b) == (cut1, cut1 + 1)
    assert (b["B"].rank_a, b["B"].rank_b) == (10, 11)


def test_sprint_qualifying_segments():
    q1, q2, q3 = field(20, adv=(15, 10))
    t = knockout_table(q1, q2, q3, adv=(15, 10)).rename(
        columns={"Q1_ms": "SQ1_ms", "Q2_ms": "SQ2_ms", "Q3_ms": "SQ3_ms"})
    t = normalize_classification(t, ("SQ1", "SQ2", "SQ3"))
    a = analyse_qualifying(t, knockout_format(20, sprint=True), session_label="sq")
    assert [x.segment for x in a.battles] == ["SQ3", "SQ2", "SQ1"]
    assert a.battles[1].title == "SQ3 advancement boundary"


def test_one_millisecond_margin_exact():
    q1, q2, q3 = field(22)
    q3["D02"] = q3["D01"] + 1
    assert by_cat(run(q1, q2, q3))["A"].margin_ms == 1


# ---------------------------------------------------------------- criterion 2: independence

def test_segment_rank_not_replaced_by_final_position():
    """Baku-like: a driver advances 15th in Q1, sets no Q2 time and is classified 16th.
    The Q1 boundary must be Q1 rank 16 vs 17, not final P16 vs P17."""
    q1, q2, q3 = field(22)
    codes = list(q1)
    # D16 is 15th in Q1 (faster than D15), then sets no Q2 time
    q1["D16"], q1["D15"] = q1["D15"] - 5, q1["D16"] - 5
    q2["D16"] = None
    a = run(q1, q2, q3)
    assert a.classification.set_index("driver").loc["D16", "position"] == 16
    c = by_cat(a)["C"]
    assert (c.driver_a, c.driver_b) == ("D15", "D17")
    assert c.official_position_a < 16 and c.official_position_b == 17
    assert c.margin_ms == q1["D17"] - q1["D15"]
    r2 = a.segment_ranks["Q2"]
    assert r2.iloc[-1].driver == "D16" and not r2.iloc[-1].timed
    assert codes[15] == "D16"


# ---------------------------------------------------------------- criterion 7: ties

def test_tie_at_boundary_uses_set_time_and_reports_zero_margin():
    q1, q2, q3 = field(22)
    q2["D11"] = q2["D10"]
    q3["D11"] = q3.pop("D10")  # D11 set the identical time first, so D11 reached Q3
    sets = {("Q2", "D10"): T0 + pd.Timedelta(40, unit="min"),
            ("Q2", "D11"): T0 + pd.Timedelta(35, unit="min")}
    a = run(q1, q2, q3, set_utc=sets)
    b = by_cat(a)["B"]
    assert b.tie and b.margin_ms == 0 and b.tie_resolution == "set_time"
    assert (b.driver_a, b.driver_b) == ("D11", "D10")
    assert b.status == "official_only" and a.issues == []


def test_tie_without_set_times_defers_to_official_order_and_needs_review():
    q1, q2, q3 = field(22)
    q2["D11"] = q2["D10"]
    b = by_cat(run(q1, q2, q3))["B"]
    assert b.tie and b.margin_ms == 0 and b.tie_resolution == "official_order"
    assert b.status == "needs_review" and "official classification" in b.issues[0]


# ---------------------------------------------------------------- criterion 8: missing times

def test_driver_without_q1_time_is_classified_behind_all_timed_drivers():
    q1, q2, q3 = field(22)
    q1["D17"] = None  # e.g. all laps deleted: classified last, so Q1 rank 17 is D18
    a = run(q1, q2, q3)
    assert a.segment_ranks["Q1"].iloc[-1].driver == "D17"
    c = by_cat(a)["C"]
    assert (c.driver_a, c.driver_b, c.status) == ("D16", "D18", "official_only")
    assert a.issues == []


def test_boundary_rank_without_time_is_not_comparable_and_not_replaced():
    q1, q2, q3 = field(22)
    for k in ("D11", "D12", "D13", "D14", "D15", "D16"):
        q2[k] = None  # only ten Q2 times: rank 11 has no time
    b = by_cat(run(q1, q2, q3))["B"]
    assert b.status == "not_comparable" and b.margin_ms is None
    assert b.driver_b == "D11" and "no replacement" in b.issues[0]


def test_pole_battle_with_too_few_q3_times():
    q1, q2, q3 = field(22)
    for k in list(q3)[1:]:
        q3[k] = None
    a = by_cat(run(q1, q2, q3))["A"]
    assert a.status == "not_comparable" and a.margin_ms is None


def test_field_size_mismatch_is_rejected():
    q1, q2, q3 = field(22)
    t = normalize_classification(knockout_table(q1, q2, q3), SEGS)
    with pytest.raises(ValueError, match="expects 20"):
        analyse_qualifying(t, knockout_format(20), session_label="x")


# ---------------------------------------------------------------- criterion 9: conflicts

def test_official_positions_inconsistent_with_segment_times_are_flagged():
    q1, q2, q3 = field(22)
    pos = {c: i + 1 for i, c in enumerate(q1)}
    pos["D17"], pos["D18"] = 18, 17  # official order contradicts Q1 times of eliminated drivers
    a = run(q1, q2, q3, positions=pos)
    assert any(i.startswith("Q1:") and "does not reproduce" in i for i in a.issues)
    assert by_cat(a)["C"].status == "needs_review"
    assert by_cat(a)["A"].status == "official_only"


def test_driver_timed_in_next_segment_without_advancing_is_flagged():
    q1, q2, q3 = field(22)
    q2["D18"] = 95_000  # Q1 rank 18 should not appear in Q2
    pos = {c: i + 1 for i, c in enumerate(q1)}
    a = run(q1, q2, q3, positions=pos)
    assert any("without advancing" in i for i in a.issues)


# ---------------------------------------------------------------- supplemental comparisons

def test_supplemental_only_when_explicitly_requested():
    q1, q2, q3 = field(22)
    assert all(b.primary for b in run(q1, q2, q3).battles)
    req = ComparisonRequest("Q3", "D03", "D02", "P2 vs P3", "close margin", "owner")
    s = by_cat(run(q1, q2, q3, supplemental=[req]))["S1"]
    assert not s.primary and s.category == "supplemental"
    assert (s.driver_a, s.driver_b, s.rank_a, s.rank_b) == ("D02", "D03", 2, 3)
    assert "adjacent ranks" in s.definition


def test_supplemental_with_absent_driver():
    q1, q2, q3 = field(22)
    req = ComparisonRequest("Q3", "D01", "D20", "x", "y", "owner")
    s = by_cat(run(q1, q2, q3, supplemental=[req]))["S1"]
    assert s.status == "not_comparable"


# ---------------------------------------------------------------- lap evidence integration

def _audit_for(q1, q2, q3, deleted_faster=None):
    rows, start = [], {"Q1": T0, "Q2": T0 + pd.Timedelta(25, unit="min"),
                       "Q3": T0 + pd.Timedelta(50, unit="min")}
    for i, c in enumerate(q1):
        for seg, q in (("Q1", q1), ("Q2", q2), ("Q3", q3)):
            if q.get(c) is not None:
                times = [None, q[c] + 900, None, q[c]]
                if deleted_faster == (seg, c):
                    times.append(q[c] - 300)
                rows += lap_rows(str(i + 1), c, seg, times, start[seg],
                                 first_lap=1 + 10 * SEGS.index(seg))
    laps = lap_frame(rows)
    if deleted_faster:
        seg, c = deleted_faster
        sel = (laps.driver == c) & (laps.segment == seg) & (laps.lap_number % 10 == 5)
        laps.loc[sel, "provider_deleted"] = True
    return validity_audit(laps, empty_matches())


def test_battles_confirmed_with_lap_evidence_and_deleted_laps_ignored():
    q1, q2, q3 = field(22)
    audit = _audit_for(q1, q2, q3, deleted_faster=("Q1", "D17"))
    a = run(q1, q2, q3, audit=audit)
    for b in a.battles:
        assert b.status == "confirmed", b.issues
        assert b.lap_a.status == b.lap_b.status == "matched"
    c = by_cat(a)["C"]
    assert c.lap_b.lap_number == 4 and c.lap_b.lap_time_ms == q1["D17"]


def test_missing_lap_evidence_makes_battle_need_review():
    q1, q2, q3 = field(22)
    audit = _audit_for(q1, q2, q3)
    audit = audit[~((audit.driver == "D02") & (audit.segment == "Q3"))]
    a = by_cat(run(q1, q2, q3, audit=audit))["A"]
    assert a.status == "needs_review" and a.lap_b.status == "unmatched"
    assert a.lap_evidence == "uncertain"


def test_ambiguous_lap_evidence_makes_battle_need_review():
    q1, q2, q3 = field(22)
    audit = _audit_for(q1, q2, q3)
    extra = audit[(audit.driver == "D01") & (audit.segment == "Q3")
                  & (audit.lap_time_ms == q3["D01"])].copy()
    extra["lap_number"] += 5  # a second lap with the identical official time, no set time
    extra["start_utc"] += pd.Timedelta(5, unit="min")
    extra["end_utc"] += pd.Timedelta(5, unit="min")
    a = by_cat(run(q1, q2, q3, audit=pd.concat([audit, extra], ignore_index=True)))["A"]
    assert a.lap_a.status == "ambiguous" and a.status == "needs_review"
    assert a.lap_evidence == "uncertain" and a.margin_ms == 30  # official margin unaffected


def test_set_time_mismatch_makes_battle_need_review():
    q1, q2, q3 = field(22)
    audit = _audit_for(q1, q2, q3)
    sets = {("Q3", "D01"): T0 + pd.Timedelta(3, unit="h"),  # nowhere near the lap
            ("Q3", "D02"): pd.NaT}
    a = by_cat(run(q1, q2, q3, audit=audit, set_utc=sets))["A"]
    assert a.lap_a.set_time_check == "mismatch" and a.status == "needs_review"
    assert a.lap_evidence == "uncertain"


def test_lap_evidence_grading():
    q1, q2, q3 = field(22)
    audit = _audit_for(q1, q2, q3)
    a = by_cat(run(q1, q2, q3, audit=audit))["A"]
    assert a.status == "confirmed" and a.lap_evidence == "exact lap time only"
    lap_end = {c: audit[(audit.driver == c) & (audit.segment == "Q3")
                        & (audit.lap_time_ms == q3[c])].end_utc.iloc[0] for c in ("D01", "D02")}
    sets = {("Q3", c): t.floor("s") for c, t in lap_end.items()}
    a = by_cat(run(q1, q2, q3, audit=audit, set_utc=sets))["A"]
    assert a.lap_evidence == "exact lap time + official set time"
    assert by_cat(run(q1, q2, q3))["A"].lap_evidence == "none"  # no lap evidence supplied


# ---------------------------------------------------------------- B2.4.3(a)(v) and (b)

def _two_untimed_q2(positions_swap: bool):
    """D15 (Q1 rank 15) never leaves the pits in Q2; D16 (Q1 rank 16) starts a flying lap but
    sets no time. Rule (v): D16 (category A) ranks ahead of D15 (category C)."""
    q1, q2, q3 = field(22)
    q2["D15"] = q2["D16"] = None
    pos = {c: i + 1 for i, c in enumerate(q1)}
    if positions_swap:  # official classification applying rule (v)
        pos["D15"], pos["D16"] = 16, 15
    rows = []
    for i, c in enumerate(q1):
        if q1.get(c) is not None:
            rows += lap_rows(str(i + 1), c, "Q1", [None, q1[c]], T0)
        if q2.get(c) is not None:
            rows += lap_rows(str(i + 1), c, "Q2", [None, q2[c]],
                             T0 + pd.Timedelta(25, unit="min"), first_lap=11)
        if q3.get(c) is not None:
            rows += lap_rows(str(i + 1), c, "Q3", [None, q3[c]],
                             T0 + pd.Timedelta(50, unit="min"), first_lap=21)
    rows += lap_rows("16", "D16", "Q2", [None, None], T0 + pd.Timedelta(25, unit="min"),
                     first_lap=11)  # out-lap + aborted flying lap; D15 has no Q2 rows
    return q1, q2, q3, pos, validity_audit(lap_frame(rows), empty_matches())


def test_rule_v_applied_from_lap_evidence_matches_official_order():
    q1, q2, q3, pos, audit = _two_untimed_q2(positions_swap=True)
    a = run(q1, q2, q3, positions=pos, audit=audit)
    r2 = a.segment_ranks["Q2"]
    assert r2.driver.tolist()[-2:] == ["D16", "D15"]
    assert r2.no_time_category.tolist()[-2:] == ["A", "C"]
    assert a.issues == []
    # safeguard: derived categories are reported as provisional, never silently
    assert len(a.notes) == 1 and "PROVISIONAL" in a.notes[0] and "D16=A" in a.notes[0]
    assert by_cat(a)["B"].status == "confirmed"


def test_rule_v_contradicting_official_order_is_flagged():
    q1, q2, q3, pos, audit = _two_untimed_q2(positions_swap=False)
    a = run(q1, q2, q3, positions=pos, audit=audit)
    assert any(i.startswith("Q2:") and "does not reproduce" in i for i in a.issues)
    assert by_cat(a)["B"].status == "needs_review"


def test_rule_v_without_lap_evidence_is_a_documented_fallback():
    q1, q2, q3, pos, _ = _two_untimed_q2(positions_swap=True)
    a = run(q1, q2, q3, positions=pos)
    assert a.segment_ranks["Q2"].driver.tolist()[-2:] == ["D16", "D15"]  # official order
    assert a.issues == [] and len(a.notes) == 1 and "B2.4.3(a)(v)" in a.notes[0]


def test_unclassified_107_percent_order_is_not_derived_but_flagged():
    """B2.4.3(b)(i): Q1-eliminated drivers beyond 107% are unclassified and ordered from an
    earlier lap-time classification session (not loaded). If the official order then differs
    from Q1 time order, M03 flags it rather than guessing."""
    q1, q2, q3 = field(22)
    q1["D21"] = 97_500  # > 107% of 90.000 s
    q1["D22"] = 97_600
    pos = {c: i + 1 for i, c in enumerate(q1)}
    pos["D21"], pos["D22"] = 22, 21  # order from an earlier session
    a = run(q1, q2, q3, positions=pos)
    assert any(i.startswith("Q1:") and "does not reproduce" in i for i in a.issues)
    c = by_cat(a)["C"]
    assert (c.driver_a, c.driver_b, c.margin_ms) == ("D16", "D17", 50)  # boundary unaffected
    assert c.status == "needs_review"


# ---------------------------------------------------------------- criterion 12: outputs

def test_outputs_are_deterministic_and_labelled():
    q1, q2, q3 = field(22)
    audit = _audit_for(q1, q2, q3)
    req = [ComparisonRequest("Q3", "D02", "D03", "P2 vs P3", "close", "owner")]
    a1 = run(q1, q2, q3, audit=audit, supplemental=req)
    a2 = run(q1, q2, q3, audit=audit, supplemental=req)
    j1 = json.dumps(analysis_json(a1), sort_keys=True, default=str)
    assert j1 == json.dumps(analysis_json(a2), sort_keys=True, default=str)
    bf = battles_frame(a1)
    pd.testing.assert_frame_equal(bf, battles_frame(a2))
    assert {"battle_id", "category", "primary", "status", "delta_t_ms", "margin_ms",
            "lap_number_a", "lap_number_b"} <= set(bf.columns)
    assert bf.primary.tolist() == [True, True, True, False]
    seg = segments_frame(a1)
    assert seg.groupby("segment").outcome.value_counts().to_dict() == {
        ("Q1", "advanced"): 16, ("Q1", "eliminated"): 6, ("Q2", "advanced"): 10,
        ("Q2", "eliminated"): 6, ("Q3", "classified"): 10}
    assert "T_A - T_B" in analysis_json(a1)["sign_convention"]
