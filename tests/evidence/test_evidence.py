"""M08A evidence governance: authorization rules, registry integrity, communication contract
and numerical equivalence (apex.evidence)."""

import copy
import json
from pathlib import Path

import numpy as np
import pytest

from apex.evidence.authorize import authorize, dependency_path
from apex.evidence.communication import callout_decision, display_decimals
from apex.evidence.measurement import qualify
from apex.evidence.model import Check, Eligibility, MeasurementStatus, most_restrictive
from apex.evidence.numeric import equivalence, forward_error_bound_ms, ulp_distance
from apex.evidence.registry import RegistryError, build_registry, load_registry

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "docs" / "research" / "m08a" / "evidence" / "registry.json"
E = Eligibility

DEPS = [
    dict(id="feed.car", title="car feed", kind="feed"),
    dict(id="feed.position", title="position feed", kind="feed"),
    dict(id="feed.timing", title="timing messages", kind="feed"),
    dict(id="tx.labels", title="sector labels", kind="transform", upstream=["feed.timing"]),
    dict(id="tx.boundaries", title="lap boundaries", kind="transform", upstream=["feed.timing"]),
    dict(id="tx.reference", title="circuit reference", kind="transform",
         upstream=["feed.position", "feed.car", "tx.boundaries"]),
    dict(id="tx.registration", title="registration", kind="method",
         upstream=["tx.reference", "feed.car", "feed.position"]),
    dict(id="tx.scoring", title="held-out scoring", kind="method",
         upstream=["tx.registration", "tx.labels"]),
]
CONCERNS = [
    dict(id="C-R0", title="provider label pathway unresolved", status="open",
         affects=["tx.labels"], ceiling="exploratory",
         classes=["predictive_performance", "estimated_temporal_advantage",
                  "conditional_comparison"]),
    dict(id="C-REF", title="corrupted circuit reference", status="mitigated",
         affects=["tx.reference"], ceiling="prohibited", sessions=["2019_German_Grand_Prix"],
         mitigation_check="position_reference_screen", mitigated_ceiling="conditional"),
]
CAR_OK = [dict(name="car_feed_continuity", outcome="pass")]


def claim(**kw):
    base = dict(id="X", chapter="test", statement="s", claim_class="direct_observation",
                depends_on=["feed.car"], sources=["README.md"], analysis_version="t",
                software="tested", verdict="DESCRIPTIVE", validation="development",
                sessions=["2025_Japanese_Grand_Prix"], measurement_use="lap_speed_trace",
                checks=CAR_OK, basis=dict(time="session clock (s)"))
    base.update(kw)
    return base


def reg(*claims, concerns=CONCERNS, deps=DEPS):
    return build_registry(dict(schema="1.0", dependencies=deps, concerns=concerns,
                               claims=list(claims)))


def test_most_restrictive_orders_levels():
    assert most_restrictive(E.SUPPORTED, E.EXPLORATORY, E.CONDITIONAL) == E.EXPLORATORY
    assert most_restrictive() == E.SUPPORTED


def test_unresolved_label_pathway_restricts_timing_but_not_speed():
    speed = claim(id="speed")
    timing = claim(id="timing", claim_class="predictive_performance", depends_on=["tx.scoring"],
                   measurement_use="heldout_timing_error",
                   checks=[dict(name="official_record", outcome="pass"),
                           dict(name="position_reference_integrity", outcome="pass")],
                   verdict="PASS")
    r = reg(speed, timing)
    a_speed, a_timing = authorize(r.claims["speed"], r), authorize(r.claims["timing"], r)
    assert a_speed.eligibility == E.SUPPORTED
    assert not any(x.source == "concern:C-R0" for x in a_speed.reasons)
    assert a_timing.eligibility == E.EXPLORATORY
    r0 = [x for x in a_timing.reasons if x.source == "concern:C-R0"][0]
    assert r0.path == ("tx.scoring", "tx.labels")          # traceable dependency path


def test_a_corrupted_reference_restricts_only_its_session_and_the_screen_mitigates():
    spatial = dict(claim_class="derived_descriptor", depends_on=["tx.registration"],
                   measurement_use="lap_speed_trace")
    hock = claim(id="h", sessions=["2019_German_Grand_Prix"], **spatial)
    hock_scr = claim(id="hs", sessions=["2019_German_Grand_Prix"],
                     checks=CAR_OK + [dict(name="position_reference_screen", outcome="pass")],
                     **spatial)
    other = claim(id="o", sessions=["2025_Japanese_Grand_Prix"], **spatial)
    r = reg(hock, hock_scr, other)
    assert authorize(r.claims["h"], r).eligibility == E.PROHIBITED
    assert authorize(r.claims["hs"], r).eligibility == E.CONDITIONAL
    assert authorize(r.claims["o"], r).eligibility == E.SUPPORTED


def test_an_inconclusive_superiority_test_prohibits_a_winner_but_not_the_measurements():
    winner = claim(id="w", claim_class="conditional_comparison", verdict="INCONCLUSIVE",
                   depends_on=["tx.registration"])
    per_method = claim(id="m", claim_class="derived_descriptor", verdict="DESCRIPTIVE",
                       depends_on=["tx.registration"])
    r = reg(winner, per_method)
    assert authorize(r.claims["w"], r).eligibility == E.PROHIBITED
    assert authorize(r.claims["m"], r).eligibility == E.SUPPORTED


def test_a_failed_hypothesis_stays_visible_when_the_software_is_verified():
    c = claim(id="f", claim_class="conditional_comparison", verdict="FAIL",
              software="verified_bitwise", depends_on=["feed.car"])
    r = reg(c)
    a = authorize(r.claims["f"], r)
    assert a.eligibility == E.PROHIBITED
    assert r.claims["f"].software.value == "verified_bitwise"
    assert any(x.rule == "R4" and "FAIL" in x.detail for x in a.reasons)


def test_direct_observations_are_not_qualified_automatically():
    bad = claim(id="b", checks=[dict(name="car_feed_continuity", outcome="fail")])
    unk = claim(id="u", checks=[])
    flagged = claim(id="g", checks=CAR_OK + [dict(name="flag:short bracket", outcome="pass")])
    r = reg(bad, unk, flagged)
    assert authorize(r.claims["b"], r).eligibility == E.PROHIBITED
    assert authorize(r.claims["u"], r).eligibility == E.EXPLORATORY
    assert authorize(r.claims["g"], r).eligibility == E.CONDITIONAL


def test_class_and_validation_ceilings():
    causal = claim(id="c", claim_class="causal_interpretation", verdict="UNTESTED")
    pred_none = claim(id="p", claim_class="predictive_performance", verdict="PASS",
                      validation="none")
    pred_ind = claim(id="q", claim_class="predictive_performance", verdict="PASS",
                     validation="independent")
    temporal = claim(id="t", claim_class="estimated_temporal_advantage", verdict="PASS")
    unresolved = claim(id="n", claim_class="estimated_temporal_advantage",
                       verdict="NOT RESOLVED")
    r = reg(causal, pred_none, pred_ind, temporal, unresolved)
    got = {k: authorize(r.claims[k], r).eligibility for k in r.claims}
    assert got == dict(c=E.PROHIBITED, p=E.EXPLORATORY, q=E.SUPPORTED, t=E.CONDITIONAL,
                       n=E.PROHIBITED)


def test_closed_concerns_do_not_restrict():
    closed = copy.deepcopy(CONCERNS)
    closed[0]["status"] = "closed"
    c = claim(id="p", claim_class="predictive_performance", depends_on=["tx.scoring"],
              verdict="PASS", validation="independent", measurement_use="")
    r = reg(c, concerns=closed)
    assert authorize(r.claims["p"], r).eligibility == E.SUPPORTED


def test_measurement_qualification():
    assert qualify("lap_speed_trace", (Check("car_feed_continuity", "pass"),)) == \
        MeasurementStatus.QUALIFIED
    assert qualify("event_location", (Check("car_feed_continuity", "pass"),)) == \
        MeasurementStatus.NOT_ASSESSED
    with pytest.raises(ValueError):
        qualify("not a use", ())


def _set(d, path, value):
    d[path[0]][path[1]][path[2]] = value


@pytest.mark.parametrize("mutate,msg", [
    (lambda d: _set(d, ("claims", 0, "depends_on"), ["nope"]), "unknown dependency"),
    (lambda d: _set(d, ("dependencies", 0, "upstream"), ["tx.registration"]), "cyclic"),
    (lambda d: d["claims"].append(dict(d["claims"][0])), "duplicate"),
    (lambda d: _set(d, ("claims", 0, "sources"), []), "no source"),
    (lambda d: (_set(d, ("claims", 0, "measurement"), "qualified"),
                _set(d, ("claims", 0, "checks"), [])), "differs from the status derived"),
    (lambda d: _set(d, ("claims", 0, "verdict"), "MAYBE"), "malformed"),
])
def test_registry_rejects_inconsistent_records(mutate, msg):
    d = dict(schema="1.0", dependencies=copy.deepcopy(DEPS), concerns=copy.deepcopy(CONCERNS),
             claims=[claim()])
    mutate(d)
    with pytest.raises(RegistryError, match=msg):
        build_registry(d)


def test_registry_checks_source_paths(tmp_path):
    d = dict(schema="1.0", dependencies=DEPS, concerns=CONCERNS,
             claims=[claim(sources=["missing.md"])])
    with pytest.raises(RegistryError, match="does not exist"):
        build_registry(d, root=tmp_path)


def test_dependency_path_is_none_when_unreachable():
    r = reg(claim())
    assert dependency_path(r, ("feed.car",), ("tx.labels",)) is None


def test_communication_contract():
    temporal = claim(id="t", claim_class="estimated_temporal_advantage", verdict="PASS",
                     uncertainty=dict(estimate=12.3, low=4.1, high=20.5, unit="ms"))
    speed = claim(id="s", uncertainty=dict(estimate=287.46, low=286.9, high=288.0, unit="km/h"))
    nounc = claim(id="n")
    noprov = claim(id="v", basis={}, uncertainty=dict(estimate=1.0, low=0.5, high=1.5))
    causal = claim(id="c", claim_class="causal_interpretation", verdict="UNTESTED")
    r = reg(temporal, speed, nounc, noprov, causal)
    d = {k: callout_decision(r.claims[k], authorize(r.claims[k], r)) for k in r.claims}
    assert d["t"].allowed and d["t"].value is None and d["t"].interval == (4.0, 20.0)
    assert d["t"].qualifier == "conditionally" and d["t"].conditions
    assert d["s"].allowed and d["s"].value == 287.5 and d["s"].decimals == 1
    assert not d["n"].allowed and "C6" in d["n"].reason
    assert not d["v"].allowed and "C5" in d["v"].reason
    assert not d["c"].allowed and "C1" in d["c"].reason
    # review cycle 1, finding 14: no free-text path; a registered qualitative form is needed
    assert not callout_decision(r.claims["n"], authorize(r.claims["n"], r),
                                numeric=False).allowed
    with pytest.raises(ValueError):
        callout_decision(r.claims["s"], authorize(r.claims["t"], r))


def test_display_decimals():
    assert display_decimals(0.55) == 1
    assert display_decimals(0.15) == 2          # leading 1: two significant figures
    assert display_decimals(8.2) == 0
    assert display_decimals(35.0) == -1
    with pytest.raises(ValueError):
        display_decimals(0.0)


def test_ulp_distance_and_equivalence():
    a = np.array([1.0, -2.0, 0.0, np.nan])
    b = np.array([np.nextafter(1.0, 2.0), np.nextafter(-2.0, -3.0), -0.0, np.nan])
    u = ulp_distance(a, b)
    assert u[0] == 1 and u[1] == 1 and u[2] == 0 and np.isnan(u[3])
    rep = equivalence(a, b, atol=1e-12)
    assert not rep.bitwise_equal and rep.within_tolerance and rep.max_ulps == 1
    assert rep.verdict.startswith("numerically equivalent")
    same = equivalence(a, a.copy(), atol=0.0)
    assert same.bitwise_equal and same.verdict == "bitwise identical"
    bad = equivalence(np.array([1.0, np.nan]), np.array([1.0, 2.0]), atol=1.0)
    assert bad.nonfinite_mismatch == 1 and bad.verdict == "not equivalent"
    with pytest.raises(ValueError):
        equivalence(np.array([]), np.array([]), atol=0)


def test_forward_error_bound_is_far_below_any_material_difference():
    b = forward_error_bound_ms(4000.0)
    assert 1e-10 < b < 1e-8


def test_the_published_registry_is_consistent_and_its_eligibilities_are_reviewed():
    r = load_registry(REGISTRY, root=ROOT)
    raw = json.loads(REGISTRY.read_text(encoding="utf-8"))
    expected = {c["id"]: c["expected_eligibility"] for c in raw["claims"]}
    got = {k: authorize(c, r).eligibility.value for k, c in r.claims.items()}
    assert got == expected
    assert len(r.claims) >= 25 and len(set(got.values())) == 4
