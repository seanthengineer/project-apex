"""Regression tests for the second independent review of M08A (findings 13 and 21), written
before the fixes."""

import math

import pytest

from apex.evidence.authorize import authorize
from apex.evidence.communication import callout_decision, callout_record
from apex.evidence.registry import RegistryError, build_registry

DEPS = [dict(id="feed.car", title="car", kind="feed"),
        dict(id="tx.zone", title="zone time", kind="method", upstream=["feed.car"])]
OK = [dict(name="car_feed_continuity", outcome="pass")]
U = dict(estimate=1.0, low=0.5, high=1.5, unit="ms")


def claim(**kw):
    base = dict(id="X", chapter="t", statement="s", claim_class="direct_observation",
                depends_on=["feed.car"], sources=["README.md"], analysis_version="t",
                software="tested", verdict="DESCRIPTIVE", validation="development",
                sessions=["2025_Japanese_Grand_Prix"], measurement_use="lap_speed_trace",
                checks=OK, basis=dict(time="car-feed time (s)"), uncertainty=U)
    base.update(kw)
    return base


def reg(*claims, extra=None):
    d = dict(schema="1.0", dependencies=DEPS, concerns=[], claims=list(claims))
    d.update(extra or {})
    return build_registry(d)


def decide(c, **kw):
    r = reg(c)
    return callout_decision(r.claims[c["id"]], authorize(r.claims[c["id"]], r), **kw)


# finding 21
def test_non_finite_playback_or_availability_times_are_refused():
    assert not decide(claim(id="a", available_from=600.0), playback_time=math.nan).allowed
    with pytest.raises(RegistryError, match="available_from"):
        reg(claim(id="b", available_from=math.nan))


@pytest.mark.parametrize("bad", [dict(sources=["README.md", " "]),
                                 dict(sessions=["2025_Japanese_Grand_Prix", ""]),
                                 dict(analysis_version="   ")])
def test_blank_provenance_entries_are_refused(bad):
    with pytest.raises(RegistryError, match="blank"):
        reg(claim(id="p", **bad))


def test_temporal_claims_have_no_qualitative_path():
    c = claim(id="t", claim_class="estimated_temporal_advantage", verdict="PASS",
              depends_on=["tx.zone"], measurement_use="",
              callout_text="the gain is two milliseconds")
    d = decide(c, numeric=False)
    assert not d.allowed and "C4" in d.reason


def test_extreme_intervals_are_suppressed_without_raising():
    d = decide(claim(id="e", uncertainty=dict(estimate=0.0, low=-1e308, high=1e308)))
    assert not d.allowed and "C6" in d.reason


def test_position_checks_must_state_their_lap_coverage():
    checks = OK + [dict(name="position_reference_integrity", outcome="pass"),
                   dict(name="registration_agreement", outcome="pass")]
    no_cov = claim(id="n", measurement_use="minimum_speed",
                   checks=checks + [dict(name="position_target_integrity", outcome="pass")])
    cov = claim(id="c", measurement_use="minimum_speed",
                checks=checks + [dict(name="position_target_integrity", outcome="pass",
                                      value="all voiced laps: HAM 15, VER 13")])
    assert not decide(no_cov).allowed and "C8" in decide(no_cov).reason
    assert decide(cov).allowed


def test_the_structured_callout_record_carries_everything_a_consumer_needs():
    c = claim(id="r", claim_class="derived_descriptor", scope="one session",
              checks=OK + [dict(name="flag:post-hoc", outcome="pass")])
    rec = callout_record(decide(c))
    for k in ("claim_id", "allowed", "eligibility", "qualifier", "conditions", "value",
              "interval", "unit", "label", "provenance", "reason", "text"):
        assert k in rec
    assert rec["label"] == "post-session analysis" and "one session" in rec["conditions"]


# finding 13
def test_a_claim_must_declare_a_roster_or_be_explicitly_unscoped():
    with pytest.raises(RegistryError, match="roster"):
        reg(claim(id="u", sessions=[]))
    reg(claim(id="v", sessions=[], unscoped=True))


@pytest.mark.parametrize("bad", ["2025 Japanese GP", "2025_Japanese_Grand_Prix_Q", "Suzuka"])
def test_roster_entries_must_be_canonical_session_tags(bad):
    with pytest.raises(RegistryError, match="session"):
        reg(claim(id="s", sessions=[bad]))


def test_roster_entries_must_belong_to_the_declared_catalogue():
    with pytest.raises(RegistryError, match="catalogue"):
        reg(claim(id="k", sessions=["2025_Japanese_Grand_Prix"]),
            extra=dict(sessions_catalogue=["2026_Azerbaijan_Grand_Prix"]))
