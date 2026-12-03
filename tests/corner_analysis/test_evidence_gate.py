"""M09.2 evidence gate: synthetic known-answer and boundary tests.

Every input is synthetic. The numbers exercise the rules; none is an empirical tolerance."""

from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from apex.comparison.analysis import speed_verdict, station_verdict
from apex.corner_analysis import (
    EligibilityUpgradeError,
    Measurement,
    MeasurementKey,
    MethodReading,
    SampleSupport,
    qualify_comparison,
    qualify_measurement,
    record,
    require,
)
from apex.corner_analysis.contracts import USE_DEPENDENCIES
from apex.corner_analysis.evidence_gate import (
    TARGET_SENSITIVITY_FLAG,
    assess_alignment,
    compare_alignment,
    default_registry,
    material_reasons,
    merge_checks,
    reaches_concern,
)
from apex.corners.registration import METHODS
from apex.evidence.authorize import authorize
from apex.evidence.measurement import qualify
from apex.evidence.model import (
    Check,
    Claim,
    ClaimClass,
    Eligibility,
    MeasurementStatus,
    SoftwareStatus,
    Validation,
    Verdict,
)
from apex.integrity.target import TargetLapIntegrity

E = Eligibility
MS = MeasurementStatus
SESSION = "2024_Canadian_Grand_Prix"
REF = Check("position_reference_integrity", "pass", "length within 2 %", "synthetic reference")
GOOD = SampleSupport(dt_s=0.2, removed_inside=False, speed_ms=80.0, source="synthetic")


def key(q="brake_on", driver="AAA", lap=7, session=SESSION):
    return MeasurementKey(session, driver, lap, "Z4", q)


def reads(values, width=0.0, ident=""):
    out = []
    for m, v in zip(METHODS, values):
        if v is None or (isinstance(v, float) and math.isnan(v)):
            out.append(MethodReading(m, v, identity=ident))
        elif width:
            out.append(MethodReading(m, v, v - width / 2, v + width / 2, ident))
        else:
            out.append(MethodReading(m, v, identity=ident))
    return tuple(out)


def speed(values, *, support=GOOD, k=None):
    return Measurement(k or key("speed @entry"), "speed_at_station", "km/h",
                       "reference metres station", reads(values), 2.0, support=support)


def location(values, width=8.0, ident="Z4:brake_on", *, support=GOOD, k=None):
    return Measurement(k or key(), "event_location", "m", "reference metres",
                       reads(values, width, ident), 0.0, support=support)


def tli(**kw):
    base = dict(anchor_dev_m=12.0, max_drift_m=30.0, min_support=0.9, feed_lag_s=0.04,
                lag_corr=0.99, interior_dev_m=float("nan"), interior_along_m=float("nan"),
                flag_anchor=False, flag_kinematic=False, flag_consensus=False, flag_lag=False,
                truth_displaced=False, assessed=True, truth_complete=False)
    base.update(kw)
    return TargetLapIntegrity(**base)


# ------------------------------------------------------------------ single measurements
def test_fully_qualified_speed_is_supported():
    q = qualify_measurement(speed((200.0, 201.0, 201.5, 200.0)), (REF,))
    assert q.alignment.outcome == "agree"
    assert q.alignment.spread == pytest.approx(1.5)
    assert q.status == MS.QUALIFIED
    assert q.eligibility == E.SUPPORTED
    assert (q.uncertainty.low, q.uncertainty.high, q.value) == (200.0, 201.5, 201.5)


def test_missing_required_check_is_never_an_implicit_pass():
    q = qualify_measurement(speed((200.0,) * 4))           # no reference-integrity record
    assert q.status == MS.NOT_ASSESSED
    assert q.eligibility == E.EXPLORATORY
    assert any(r.rule == "R3" for r in material_reasons(q))
    # no sample support and no continuity record: also not assessed
    q2 = qualify_measurement(speed((200.0,) * 4, support=None), (REF,))
    assert dict((c.name, c.outcome) for c in q2.checks)["car_feed_continuity"] == "not_assessed"
    assert q2.eligibility == E.EXPLORATORY


def test_pass_without_provenance_counts_as_not_assessed():
    bare = Check("position_reference_integrity", "pass", "ok", "")
    q = qualify_measurement(speed((200.0,) * 4), (bare,))
    assert q.status == MS.NOT_ASSESSED
    assert any("without provenance" in n for n in q.notes)


def test_failed_checks_disqualify():
    removed = SampleSupport(dt_s=0.2, removed_inside=True, speed_ms=80.0, source="s")
    q = qualify_measurement(speed((200.0,) * 4, support=removed), (REF,))
    assert q.status == MS.DISQUALIFIED and q.eligibility == E.PROHIBITED
    slow = SampleSupport(dt_s=0.61, removed_inside=False, source="s")
    assert qualify_measurement(speed((200.0,) * 4, support=slow), (REF,)).eligibility \
        == E.PROHIBITED
    edge = SampleSupport(dt_s=0.6, removed_inside=False, source="s")   # boundary: <= 0.6 s
    assert qualify_measurement(speed((200.0,) * 4, support=edge), (REF,)).eligibility \
        == E.SUPPORTED


def test_contradictory_records_resolve_conservatively():
    checks, notes = merge_checks((Check("x", "pass", "", "a"),
                                  Check("x", "not_assessed", "", "b")))
    assert checks[0].outcome == "not_assessed" and "contradictory" in notes[0]
    checks, _ = merge_checks((Check("x", "fail", "", "a"), Check("x", "pass", "", "b")))
    assert checks[0].outcome == "fail"
    with pytest.raises(ValueError):
        merge_checks((Check("x", "passed", "", "a"),))
    # a caller cannot overrule the derived identity failure with its own pass
    m = location((1000.0,) * 4)
    m = replace(m, readings=m.readings[:3] + (MethodReading("E-path", 1000.0, 996.0, 1004.0,
                                                            "Z4:lift"),))
    own = Check("registration_agreement", "pass", "", "caller")
    q = qualify_measurement(m, (REF, own), target=tli())
    assert dict((c.name, c.outcome) for c in q.checks)["registration_agreement"] == "fail"
    assert q.eligibility == E.PROHIBITED


def test_spread_beyond_resolution_is_disclosed_not_withheld():
    q = qualify_measurement(speed((200.0, 203.0, 200.0, 200.0)), (REF,))
    assert q.alignment.outcome == "spread_disclosed" and q.alignment.spread == 3.0
    assert q.status == MS.QUALIFIED_WITH_FLAGS and q.eligibility == E.CONDITIONAL
    assert (q.uncertainty.low, q.uncertainty.high) == (200.0, 203.0)
    edge = qualify_measurement(speed((200.0, 202.0, 200.0, 200.0)), (REF,))   # spread == res
    assert edge.alignment.outcome == "agree" and edge.eligibility == E.SUPPORTED


def test_speed_observation_has_no_timing_label_dependency():
    q = qualify_measurement(speed((200.0,) * 4), (REF,))
    assert not reaches_concern(q, "C-R0")
    assert not reaches_concern(q, "C-LOCAL-TIMING")
    # a comparison reaches C-R0 through lap eligibility, but R1 already makes it
    # conditional, so R0 is recorded and not material
    c = qualify_comparison(speed((210.0,) * 4), speed((200.0,) * 4), (REF,), (REF,))
    assert c.eligibility == E.CONDITIONAL
    assert reaches_concern(c, "C-R0")
    assert not any(r.source == "concern:C-R0" for r in material_reasons(c))


def test_location_with_passing_target_integrity_is_conditional():
    q = qualify_measurement(location((1000.0, 1001.0, 1002.0, 1000.5)), (REF,), target=tli())
    assert q.alignment.outcome == "agree"
    assert any(c.name == TARGET_SENSITIVITY_FLAG for c in q.checks)
    assert q.status == MS.QUALIFIED_WITH_FLAGS
    assert q.claim_class == ClaimClass.DERIVED_DESCRIPTOR
    assert q.eligibility == E.CONDITIONAL


@pytest.mark.parametrize("target,status,elig", [
    (None, MS.NOT_ASSESSED, E.EXPLORATORY),
    (tli(assessed=False), MS.NOT_ASSESSED, E.EXPLORATORY),
    (tli(flag_lag=True, feed_lag_s=0.9), MS.DISQUALIFIED, E.PROHIBITED),
    (tli(flag_anchor=True, anchor_dev_m=80.0), MS.DISQUALIFIED, E.PROHIBITED),
])
def test_location_with_failed_or_absent_target_integrity(target, status, elig):
    q = qualify_measurement(location((1000.0,) * 4), (REF,), target=target)
    assert (q.status, q.eligibility) == (status, elig)


def test_evaluation_truth_fields_never_enter_eligibility():
    clean = qualify_measurement(location((1000.0,) * 4), (REF,), target=tli())
    truth = qualify_measurement(location((1000.0,) * 4), (REF,),
                                target=tli(truth_displaced=True, interior_dev_m=400.0,
                                           truth_complete=True))
    assert clean.eligibility == truth.eligibility == E.CONDITIONAL


def test_failed_target_check_concerns_a_station_read_but_unrelated_failures_do_not():
    q = qualify_measurement(speed((200.0,) * 4), (REF,), target=tli(flag_kinematic=True))
    assert q.status == MS.QUALIFIED_WITH_FLAGS and q.eligibility == E.CONDITIONAL
    other = Check("timing_resolving_power", "fail", "", "synthetic")
    q2 = qualify_measurement(speed((200.0,) * 4), (REF, other))
    assert q2.eligibility == E.SUPPORTED
    assert any("not upstream" in n for n in q2.notes)


# ------------------------------------------------------------------ alignment
def test_registration_disagreement_known_answers():
    disjoint = assess_alignment(location((1000.0, 1000.0, 1000.0, 1020.0)))
    assert disjoint.outcome == "spread_disclosed"
    assert disjoint.spread == pytest.approx(12.0)           # 1016 - 1004
    assert (disjoint.envelope.low, disjoint.envelope.high) == (996.0, 1024.0)
    overlap = assess_alignment(location((1000.0, 1003.0, 1006.0, 1004.0)))
    assert overlap.outcome == "agree" and overlap.spread == pytest.approx(-2.0)
    touching = assess_alignment(location((1000.0, 1000.0, 1000.0, 1008.0)))
    assert touching.outcome == "agree" and touching.spread == 0.0
    q = qualify_measurement(location((1000.0, 1000.0, 1000.0, 1020.0)), (REF,), target=tli())
    assert q.eligibility == E.CONDITIONAL                   # usable, with the envelope


@pytest.mark.parametrize("m,detail", [
    (location((1000.0, 1000.0, None, 1000.0)), "unsupported under D"),
    (location((1000.0, 1000.0, float("nan"), 1000.0)), "unsupported under D"),
    (location((1000.0,) * 4, width=0.0), "no event bracket"),
    (location((1000.0,) * 4, ident=""), "identity not recorded"),
])
def test_unsupported_or_ambiguous_samples(m, detail):
    a = assess_alignment(m)
    assert a.outcome == "insufficient_support" and detail in a.detail
    q = qualify_measurement(m, (REF,), target=tli())
    assert q.status == MS.NOT_ASSESSED and q.eligibility == E.EXPLORATORY


def test_categorical_disagreement_changes_identity():
    g = Measurement(key("gear @min"), "gear_at_station", "gear", "reference metres station",
                    reads((3.0, 3.0, 2.0, 3.0)), 0.0, categorical=True, support=GOOD)
    assert assess_alignment(g).outcome == "identity_changed"
    assert qualify_measurement(g, (REF,)).eligibility == E.PROHIBITED


# ------------------------------------------------------------------ comparisons
def test_comparison_robust_across_alignment_bracket():
    a = location((1000.0, 1002.0, 1001.0, 1003.0), width=4.0, k=key(driver="AAA"))
    b = location((1020.0, 1021.0, 1019.0, 1022.0), width=4.0, k=key(driver="BBB"))
    comp = compare_alignment(a, b)
    assert comp.outcome == "robust" and comp.direction == -1
    assert [(p.low, p.high) for p in comp.per_method] == [(-24.0, -16.0), (-23.0, -15.0),
                                                          (-22.0, -14.0), (-23.0, -15.0)]
    q = qualify_comparison(a, b, (REF,), (REF,), target_a=tli(), target_b=tli())
    assert q.claim_class == ClaimClass.CONDITIONAL_COMPARISON
    assert q.eligibility == E.CONDITIONAL
    assert (q.uncertainty.low, q.uncertainty.high) == (-24.0, -14.0)


def test_comparison_that_changes_under_permissible_alignment():
    a = location((1000.0,) * 4, width=4.0, k=key(driver="AAA"))
    sens = location((1006.0, 1006.0, 1006.0, 998.0), width=4.0, k=key(driver="BBB"))
    comp = compare_alignment(a, sens)
    assert comp.outcome == "alignment_sensitive"
    assert [p.direction for p in comp.per_method] == [-1, -1, -1, 0]
    q = qualify_comparison(a, sens, (REF,), (REF,), target_a=tli(), target_b=tli())
    assert q.eligibility == E.EXPLORATORY
    assert [r.rule for r in material_reasons(q)] == ["G2"]
    rev = location((1006.0, 1006.0, 1006.0, 990.0), width=4.0, k=key(driver="BBB"))
    assert compare_alignment(a, rev).outcome == "reversed"
    assert qualify_comparison(a, rev, (REF,), (REF,), target_a=tli(),
                              target_b=tli()).eligibility == E.PROHIBITED


def test_speed_comparison_resolution_boundary():
    within = compare_alignment(speed((201.0,) * 4), speed((200.0,) * 4))
    assert within.outcome == "within_resolution"
    assert qualify_comparison(speed((201.0,) * 4), speed((200.0,) * 4), (REF,),
                              (REF,)).eligibility == E.PROHIBITED
    edge = compare_alignment(speed((202.0,) * 4), speed((200.0,) * 4))   # exactly 2 km/h
    assert edge.outcome == "robust" and edge.direction == 1


def test_comparison_against_a_fixed_reference_station():
    a = location((1000.0, 1002.0, 1001.0, 1003.0), width=4.0)
    q = qualify_comparison(a, 1050.0, (REF,), target_a=tli())
    assert q.comparison.outcome == "robust" and q.comparison.direction == -1
    assert q.other.quantity == "reference 1050"
    assert q.eligibility == E.CONDITIONAL
    near = qualify_comparison(a, 1004.0, (REF,), target_a=tli())     # inside E-path bracket
    assert near.comparison.outcome == "alignment_sensitive"


def test_comparison_requires_same_session_zone_and_quantity():
    a = location((1000.0,) * 4)
    with pytest.raises(ValueError):                         # different session reference
        compare_alignment(a, location((1000.0,) * 4, k=key(session="2023_Japanese_Grand_Prix")))
    with pytest.raises(ValueError):                         # different event
        compare_alignment(a, location((1000.0,) * 4, k=key("full_throttle", driver="BBB")))
    with pytest.raises(ValueError):                         # different use and unit
        compare_alignment(speed((200.0,) * 4, k=key()), a)


def test_unsupported_side_makes_the_direction_uncheckable():
    a = speed((210.0, 210.0, None, 210.0))
    comp = compare_alignment(a, speed((200.0,) * 4))
    assert comp.outcome == "unsupported"


# ------------------------------------------------------------------ upgrades and policy
def test_unauthorized_eligibility_upgrades_are_rejected():
    m = location((1000.0,) * 4)
    with pytest.raises(EligibilityUpgradeError):
        qualify_measurement(m, (REF,), target=tli(), claimed=E.SUPPORTED)
    q = qualify_measurement(m, (REF,), target=tli(), claimed=E.CONDITIONAL)
    require(q, E.EXPLORATORY)                               # stricter is always allowed
    with pytest.raises(EligibilityUpgradeError):
        require(q, E.SUPPORTED)
    with pytest.raises(EligibilityUpgradeError):           # a location is not a direct read
        qualify_measurement(m, (REF,), target=tli(),
                            interpretation=ClaimClass.DIRECT_OBSERVATION)
    with pytest.raises(ValueError):
        qualify_measurement(m, (REF,), interpretation=ClaimClass.CONDITIONAL_COMPARISON)
    # a limitation flag recorded by the caller cannot stand in for a missing check
    flag = Check("flag:looks fine", "pass", "", "caller")
    assert qualify_measurement(m, (REF, flag)).eligibility == E.EXPLORATORY


def test_causal_and_temporal_interpretations_are_prohibited():
    q = qualify_measurement(speed((200.0,) * 4), (REF,),
                            interpretation=ClaimClass.CAUSAL_INTERPRETATION)
    assert q.eligibility == E.PROHIBITED
    assert {r.rule for r in q.reasons if r.ceiling == E.PROHIBITED} == {"R1", "G1"}
    zt = Measurement(key("zone time"), "zone_time_allocation", "s", "zone on reference",
                     reads((0.05, 0.04, 0.05, 0.06)), 0.0, support=GOOD)
    checks = (REF, Check("timing_resolving_power", "pass", "", "synthetic"))
    zq = qualify_measurement(zt, checks, target=tli())
    assert zq.claim_class == ClaimClass.ESTIMATED_TEMPORAL_ADVANTAGE
    assert zq.eligibility == E.PROHIBITED
    with pytest.raises(ValueError):
        qualify_measurement(speed((200.0,) * 4), (REF,),
                            interpretation=ClaimClass.PREDICTIVE_PERFORMANCE)


# ------------------------------------------------------------------ M08A compatibility
def test_gate_reproduces_m08a_authorization_when_no_gate_rule_applies():
    reg = default_registry()
    for target in (None, tli(), tli(flag_lag=True)):
        q = qualify_measurement(location((1000.0, 1001.0, 1000.0, 1001.0)), (REF,),
                                target=target)
        assert q.status == qualify("event_location", q.checks)
        claim = Claim(id="x", chapter="M09", statement="s",
                      claim_class=ClaimClass.DERIVED_DESCRIPTOR,
                      depends_on=USE_DEPENDENCIES["event_location"], sources=("s",),
                      analysis_version="v", software=SoftwareStatus.TESTED,
                      measurement=q.status, verdict=Verdict.DESCRIPTIVE,
                      validation=Validation.DEVELOPMENT, sessions=(SESSION,),
                      measurement_use="event_location", checks=q.checks)
        auth = authorize(claim, reg)
        assert q.eligibility == auth.eligibility
        assert q.reasons == auth.reasons


def test_session_scoped_m08a_concerns_still_apply():
    hock = key("speed @entry", session="2019_German_Grand_Prix")
    m = speed((200.0,) * 4, k=hock)
    assert qualify_measurement(m, (REF,), target=tli()).eligibility == E.PROHIBITED  # C-HOCK-REF
    screen = Check("position_reference_screen", "pass", "", "M08 screen")
    q = qualify_measurement(m, (REF, screen), target=tli())
    assert q.eligibility == E.CONDITIONAL                  # mitigated ceiling
    q_nt = qualify_measurement(m, (REF, screen))           # no target check: C-TARGET-POS
    assert q_nt.eligibility == E.EXPLORATORY
    # an unscoped measurement is treated as reaching every session-scoped concern
    anon = speed((200.0,) * 4, k=key("speed @entry", session=""))
    assert qualify_measurement(anon, (REF,)).eligibility == E.PROHIBITED


def test_software_status_still_restricts():
    q = qualify_measurement(speed((200.0,) * 4), (REF,), software=SoftwareStatus.NOT_VERIFIED)
    assert q.eligibility == E.EXPLORATORY


@pytest.mark.parametrize("seed", range(5))
def test_direction_rule_matches_m07_rules(seed):
    """Point readings with the 2 km/h resolution reproduce M07 speed_verdict; brackets with
    resolution 0 reproduce M07 station_verdict."""
    rng = np.random.default_rng(seed)
    sp = {"within_resolution": "within resolution",
          "alignment_sensitive": "method-dependent", "reversed": "method-dependent"}
    for _ in range(300):
        av = rng.integers(195, 206, 4).astype(float)
        bv = rng.integers(195, 206, 4).astype(float)
        comp = compare_alignment(speed(tuple(av)), speed(tuple(bv)))
        want = ("A higher" if comp.direction > 0 else "B higher") \
            if comp.outcome == "robust" else sp[comp.outcome]
        assert speed_verdict(av - bv) == want
        wa, wb = (float(rng.integers(1, 9)) for _ in range(2))
        a = location(tuple(rng.integers(990, 1010, 4).astype(float)), width=wa)
        b = location(tuple(rng.integers(990, 1010, 4).astype(float)), width=wb)
        comp = compare_alignment(a, b)
        rows = pd.DataFrame([{"lo_a": ra.bracket[0], "hi_a": ra.bracket[1],
                              "lo_b": rb.bracket[0], "hi_b": rb.bracket[1]}
                             for ra, rb in zip(a.readings, b.readings)])
        want = ("A later" if comp.direction > 0 else "A earlier") \
            if comp.outcome == "robust" else "unresolved"
        assert station_verdict(rows) == want


# ------------------------------------------------------------------ contracts
def test_contract_validation():
    with pytest.raises(ValueError):
        MethodReading("D", 1000.0, 1002.0, 1006.0)              # bracket excludes value
    with pytest.raises(ValueError):
        MethodReading("D", 1000.0, float("nan"), 1006.0)
    with pytest.raises(ValueError):
        Measurement(key(), "event_location", "m", "b", reads((1.0, 1.0, 1.0)) +
                    (MethodReading("D", 1.0),), 0.0)            # duplicate method
    with pytest.raises(ValueError):
        Measurement(key(), "nonsense", "m", "b", reads((1.0,) * 4))
    with pytest.raises(ValueError):
        Measurement(key(), "heldout_timing_error", "ms", "b", reads((1.0,) * 4))
    with pytest.raises(ValueError):
        Measurement(key(), "event_location", "m", "b", reads((1.0,) * 4), -1.0)


def test_record_carries_provenance_fields():
    q = qualify_measurement(location((1000.0, 1001.0, 1002.0, 1000.5)), (REF,), target=tli())
    r = record(q)
    for f in ("session", "driver", "lap", "zone", "quantity", "use", "unit", "basis", "value",
              "support_low", "support_high", "checks", "measurement_status", "eligibility",
              "material", "protocol_version", "analysis_version", "spatial_step_m"):
        assert f in r
    assert r["eligibility"] == "conditional" and r["protocol_version"] == "M09 protocol v1.0"
    assert r["spatial_step_m"] == pytest.approx(16.0)       # 80 m/s * 0.2 s
    assert (r["support_low"], r["support_high"]) == (996.0, 1006.0)
