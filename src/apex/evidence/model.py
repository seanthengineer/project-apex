"""Typed evidence contract (governance specification v1.0, section 4).

Every value is plain data so that a registry round-trips through JSON. Units and bases are
strings because they are documentation for the reader, not inputs to arithmetic.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Eligibility(StrEnum):
    """Application eligibility, from least to most restrictive."""

    SUPPORTED = "supported"        # may be presented as a finding, at the stated precision
    CONDITIONAL = "conditional"    # may be presented only with its conditions attached
    EXPLORATORY = "exploratory"    # research documents only, labelled exploratory
    PROHIBITED = "prohibited"      # must not be presented as a finding anywhere


RANK = {Eligibility.SUPPORTED: 0, Eligibility.CONDITIONAL: 1, Eligibility.EXPLORATORY: 2,
        Eligibility.PROHIBITED: 3}


def most_restrictive(*levels: Eligibility) -> Eligibility:
    return max(levels, key=RANK.__getitem__, default=Eligibility.SUPPORTED)


class ClaimClass(StrEnum):
    DIRECT_OBSERVATION = "direct_observation"              # a recorded channel or record
    DERIVED_DESCRIPTOR = "derived_descriptor"              # computed from observations
    CONDITIONAL_COMPARISON = "conditional_comparison"      # A against B, under conditions
    ESTIMATED_TEMPORAL_ADVANTAGE = "estimated_temporal_advantage"   # model-allocated time
    PREDICTIVE_PERFORMANCE = "predictive_performance"      # accuracy of a method or model
    CAUSAL_INTERPRETATION = "causal_interpretation"        # X caused Y


class SoftwareStatus(StrEnum):
    BITWISE = "verified_bitwise"        # bit-identical reproduction
    NUMERICAL = "verified_numerical"    # equal within a justified floating-point tolerance
    PAYLOAD = "verified_payload"        # scientific payload identical; run metadata differs
    TESTED = "tested"                   # covered by passing tests; no reproduction record
    PARTIAL = "partial"                 # some required verification missing
    FAILED = "failed"                   # a verification failed
    NOT_VERIFIED = "not_verified"


class MeasurementStatus(StrEnum):
    QUALIFIED = "qualified"                         # every required check passed
    QUALIFIED_WITH_FLAGS = "qualified_with_flags"   # passed, with a recorded limitation
    NOT_ASSESSED = "not_assessed"                   # a required check was not run
    DISQUALIFIED = "disqualified"                   # a required check failed
    NOT_APPLICABLE = "not_applicable"               # the claim reads no measurement


class Verdict(StrEnum):
    """Research-inference outcome. The first seven are the historical verdict names, kept
    with their original meaning; the last three describe claims without a gate."""

    PASS = "PASS"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"
    NOT_EVALUABLE = "NOT EVALUABLE"
    NOT_RESOLVED = "NOT RESOLVED"
    REDUCED = "REDUCED"
    RESOLVED = "RESOLVED"
    DESCRIPTIVE = "DESCRIPTIVE"     # an observation; no hypothesis was tested
    WITHDRAWN = "WITHDRAWN"         # retracted by a recorded correction
    UNTESTED = "UNTESTED"           # a hypothesis with no test yet


class Validation(StrEnum):
    NONE = "none"
    SYNTHETIC = "synthetic"
    DEVELOPMENT = "development"
    PROSPECTIVE_DEVELOPMENT = "prospective_development"   # unopened sessions, frozen rules
    INDEPENDENT = "independent"                           # protected panel, frozen release


class ConcernStatus(StrEnum):
    OPEN = "open"
    MITIGATED = "mitigated"     # a check exists; claims that pass it are relieved
    CLOSED = "closed"


@dataclass(frozen=True)
class Uncertainty:
    estimate: float | None = None
    low: float | None = None
    high: float | None = None
    unit: str = ""
    method: str = ""
    note: str = ""

    @property
    def half_width(self) -> float | None:
        if self.low is None or self.high is None:
            return None
        return (self.high - self.low) / 2


@dataclass(frozen=True)
class Check:
    """One measurement-qualification check (outcome 'pass', 'fail' or 'not_assessed')."""

    name: str
    outcome: str
    value: str = ""
    source: str = ""


@dataclass(frozen=True)
class Dependency:
    """A node of the provenance graph: a provider feed, a transformation or a method.
    `upstream` lists the nodes it is computed from."""

    id: str
    title: str
    kind: str
    upstream: tuple[str, ...] = ()


@dataclass(frozen=True)
class Concern:
    """An unresolved or mitigated integrity problem. It restricts only claims that reach one
    of its `affects` nodes through their dependencies, in the listed classes (all classes when
    empty) and sessions (all sessions when empty)."""

    id: str
    title: str
    status: ConcernStatus
    affects: tuple[str, ...]
    ceiling: Eligibility
    classes: tuple[ClaimClass, ...] = ()
    sessions: tuple[str, ...] = ()
    mitigation_check: str | None = None
    mitigated_ceiling: Eligibility | None = None
    evidence: tuple[str, ...] = ()
    note: str = ""


@dataclass(frozen=True)
class Claim:
    """One finding as an evidence record. `original_verdict` preserves the historical
    wording verbatim; `verdict` maps it onto the Verdict vocabulary."""

    id: str
    chapter: str
    statement: str
    claim_class: ClaimClass
    depends_on: tuple[str, ...]
    sources: tuple[str, ...]
    analysis_version: str
    software: SoftwareStatus
    measurement: MeasurementStatus
    verdict: Verdict
    validation: Validation
    sessions: tuple[str, ...] = ()
    units: str = ""
    basis: dict = field(default_factory=dict)
    quality_flags: tuple[str, ...] = ()
    uncertainty: Uncertainty | None = None
    measurement_use: str = ""
    checks: tuple[Check, ...] = ()
    original_verdict: str = ""
    gate: str = ""
    scope: str = ""
    hindsight: bool = True          # derived after the session from the whole session
    available_from: float | None = None   # session time (s) from which the claim is knowable
    callout_text: str = ""          # registered qualitative form (no digits) for a callout
    unscoped: bool = False          # explicitly not tied to sessions (empty roster allowed)

    def check(self, name: str) -> str | None:
        for c in self.checks:
            if c.name == name:
                return c.outcome
        return None
