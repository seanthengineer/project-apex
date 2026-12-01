"""Regression tests for the first independent review of M08A (findings 2, 13, 14), written
before the fixes."""

import math

import numpy as np
import pytest

from apex.evidence.authorize import authorize
from apex.evidence.communication import callout_decision
from apex.evidence.numeric import equivalence
from apex.evidence.registry import RegistryError, build_registry

DEPS = [dict(id="feed.car", title="car", kind="feed"),
        dict(id="feed.position", title="position", kind="feed"),
        dict(id="tx.reference", title="reference", kind="transform",
             upstream=["feed.position", "feed.car"])]
CONCERNS = [dict(id="C-HOCK", title="corrupted reference", status="open",
                 affects=["tx.reference"], ceiling="prohibited",
                 sessions=["2019_German_Grand_Prix"])]
OK = [dict(name="car_feed_continuity", outcome="pass")]


def claim(**kw):
    base = dict(id="X", chapter="t", statement="s", claim_class="direct_observation",
                depends_on=["feed.car"], sources=["README.md"], analysis_version="t",
                software="tested", verdict="DESCRIPTIVE", validation="development",
                sessions=["2025_Japanese_Grand_Prix"], measurement_use="lap_speed_trace",
                checks=OK, basis=dict(time="car-feed time (s)"))
    base.update(kw)
    return base


def reg(*claims):
    return build_registry(dict(schema="1.0", dependencies=DEPS, concerns=CONCERNS,
                               claims=list(claims)))


# finding 2: a nonfinite mismatch can never be "within tolerance"
def test_equivalence_with_a_nonfinite_mismatch_is_not_within_tolerance():
    rep = equivalence(np.array([1.0, np.nan]), np.array([1.0, 2.0]), atol=10.0)
    assert rep.nonfinite_mismatch == 1 and not rep.within_tolerance


# finding 13: duplicate checks, measured status without a use, empty rosters
def test_registry_rejects_duplicate_check_names():
    c = claim(checks=[dict(name="car_feed_continuity", outcome="fail"),
                      dict(name="car_feed_continuity", outcome="pass")])
    with pytest.raises(RegistryError, match="duplicate check"):
        reg(c)


@pytest.mark.parametrize("status", ["qualified", "qualified_with_flags", "disqualified"])
def test_a_measured_status_needs_a_measurement_use(status):
    c = claim(measurement_use="", measurement=status)
    with pytest.raises(RegistryError, match="measurement use"):
        reg(c)


def test_a_claim_without_a_session_roster_is_reached_by_session_scoped_concerns():
    broad = claim(id="b", claim_class="derived_descriptor", depends_on=["tx.reference"],
                  sessions=[], unscoped=True)
    other = claim(id="o", claim_class="derived_descriptor", depends_on=["tx.reference"])
    r = reg(broad, other)
    assert authorize(r.claims["b"], r).eligibility.value == "prohibited"
    assert authorize(r.claims["o"], r).eligibility.value == "supported"


# finding 14: communication contract
def test_a_non_numeric_callout_needs_a_registered_qualitative_form():
    c = claim(id="n", statement="RUS was 9.5 km/h faster.")
    q = claim(id="q", callout_text="the speed trace is available for this lap")
    bad = claim(id="d", callout_text="faster by 9.5 km/h")
    r = reg(c, q)
    assert not callout_decision(r.claims["n"], authorize(r.claims["n"], r),
                                numeric=False).allowed
    assert callout_decision(r.claims["q"], authorize(r.claims["q"], r), numeric=False).allowed
    with pytest.raises(RegistryError, match="digit"):
        reg(bad)


@pytest.mark.parametrize("basis", ["n/a", "", "whenever"])
def test_a_callout_needs_a_recognised_time_basis(basis):
    c = claim(id="t", basis=dict(time=basis),
              uncertainty=dict(estimate=1.0, low=0.5, high=1.5, unit="ms"))
    r = reg(c)
    d = callout_decision(r.claims["t"], authorize(r.claims["t"], r))
    assert not d.allowed and "C5" in d.reason


def test_hindsight_claims_need_an_availability_time_or_a_post_session_label():
    c = claim(id="h", uncertainty=dict(estimate=1.0, low=0.5, high=1.5, unit="ms"))
    early = claim(id="e", available_from=600.0,
                  uncertainty=dict(estimate=1.0, low=0.5, high=1.5, unit="ms"))
    r = reg(c, early)
    d = callout_decision(r.claims["h"], authorize(r.claims["h"], r))
    assert d.allowed and d.label == "post-session analysis"
    a = authorize(r.claims["e"], r)
    assert not callout_decision(r.claims["e"], a, playback_time=500.0).allowed
    assert callout_decision(r.claims["e"], a, playback_time=700.0).allowed


def test_position_dependent_callouts_need_the_lap_s_own_integrity():
    checks = OK + [dict(name="position_reference_integrity", outcome="pass"),
                   dict(name="registration_agreement", outcome="pass")]
    u = dict(estimate=287.0, low=286.5, high=287.5, unit="km/h")
    a = claim(id="a", measurement_use="minimum_speed", checks=checks, uncertainty=u)
    b = claim(id="b", measurement_use="minimum_speed",
              checks=checks + [dict(name="position_target_integrity", outcome="pass",
                                     value="all voiced laps")],
              uncertainty=u)
    r = reg(a, b)
    da = callout_decision(r.claims["a"], authorize(r.claims["a"], r))
    assert not da.allowed and "C8" in da.reason
    assert callout_decision(r.claims["b"], authorize(r.claims["b"], r)).allowed


@pytest.mark.parametrize("lo,hi", [(2.0, 1.0), (math.nan, 1.0), (0.0, math.inf)])
def test_callout_rejects_invalid_intervals(lo, hi):
    c = claim(id="i", uncertainty=dict(estimate=1.0, low=lo, high=hi, unit="ms"))
    r = reg(c)
    d = callout_decision(r.claims["i"], authorize(r.claims["i"], r))
    assert not d.allowed and "C6" in d.reason


def test_conditional_callouts_carry_concrete_limitations():
    c = claim(id="c", claim_class="derived_descriptor", scope="one session, two drivers",
              checks=OK + [dict(name="flag:post-hoc analysis of exposed data",
                                outcome="pass")],
              uncertainty=dict(estimate=1.0, low=0.5, high=1.5, unit="ms"))
    r = reg(c)
    d = callout_decision(r.claims["c"], authorize(r.claims["c"], r))
    assert d.allowed and "one session, two drivers" in d.conditions
    assert "post-hoc analysis of exposed data" in d.conditions
