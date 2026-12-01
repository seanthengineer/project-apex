"""Eligibility rules (governance specification v1.0, section 6).

A claim's eligibility is the most restrictive of the ceilings set by:

  R1 class        causal claims are prohibited (APEX has no causal design); comparisons and
                  model-allocated time advantages are at most conditional; predictive claims
                  are at most conditional without independent validation
  R2 software     failed -> prohibited; not verified -> exploratory; partial -> conditional
  R3 measurement  disqualified -> prohibited; not assessed -> exploratory; qualified with
                  flags -> conditional
  R4 inference    FAIL, WITHDRAWN, NOT RESOLVED -> prohibited (the claim asserts what the
                  test did not establish); INCONCLUSIVE -> prohibited for comparisons,
                  temporal advantages and predictive claims (no winner may be declared),
                  exploratory otherwise; NOT EVALUABLE and UNTESTED -> exploratory;
                  REDUCED -> conditional
  R5 validation   predictive claims: independent -> no ceiling; development, prospective
                  development or synthetic -> conditional; none -> exploratory
  R6 concerns     every concern that is not closed and reaches the claim through its
                  dependency closure (and matches its class and sessions) caps it at the
                  concern's ceiling, or at its mitigated ceiling when the claim records the
                  concern's mitigation check as passed. A claim without a session roster
                  is treated as reaching every session-scoped concern

Restriction is dependency-local: a concern on the sector-label pathway never reaches a claim
whose dependencies do not include that pathway.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from apex.evidence.model import (
    Claim,
    ClaimClass,
    ConcernStatus,
    Eligibility,
    MeasurementStatus,
    SoftwareStatus,
    Validation,
    Verdict,
    most_restrictive,
)
from apex.evidence.registry import Registry

E = Eligibility
CC = ClaimClass

DIRECTIONAL = {CC.CONDITIONAL_COMPARISON, CC.ESTIMATED_TEMPORAL_ADVANTAGE,
               CC.PREDICTIVE_PERFORMANCE}


@dataclass(frozen=True)
class Reason:
    rule: str             # R1..R6
    source: str           # e.g. "class", "concern:C-R0"
    ceiling: Eligibility
    detail: str
    path: tuple[str, ...] = ()


@dataclass(frozen=True)
class Authorization:
    claim_id: str
    eligibility: Eligibility
    reasons: tuple[Reason, ...]

    @property
    def binding(self) -> tuple[Reason, ...]:
        """The reasons that set the final eligibility."""
        return tuple(r for r in self.reasons if r.ceiling == self.eligibility)

    @property
    def conditions(self) -> tuple[str, ...]:
        return tuple(r.detail for r in self.reasons if r.ceiling == E.CONDITIONAL)


def _class_rule(c: Claim):
    if c.claim_class == CC.CAUSAL_INTERPRETATION:
        return E.PROHIBITED, "causal interpretation: APEX has no causal design; a causal " \
                             "statement may appear only as a labelled, untested hypothesis"
    if c.claim_class == CC.ESTIMATED_TEMPORAL_ADVANTAGE:
        return E.CONDITIONAL, "a model-allocated time difference depends on the registration " \
                              "model"
    if c.claim_class == CC.CONDITIONAL_COMPARISON:
        return E.CONDITIONAL, "a comparison holds only under its stated conditions"
    if c.claim_class == CC.PREDICTIVE_PERFORMANCE and c.validation != Validation.INDEPENDENT:
        return E.CONDITIONAL, "predictive performance without independent validation"
    return E.SUPPORTED, "class permits a supported finding"


_SOFTWARE = {SoftwareStatus.FAILED: E.PROHIBITED, SoftwareStatus.NOT_VERIFIED: E.EXPLORATORY,
             SoftwareStatus.PARTIAL: E.CONDITIONAL}
_MEASUREMENT = {MeasurementStatus.DISQUALIFIED: E.PROHIBITED,
                MeasurementStatus.NOT_ASSESSED: E.EXPLORATORY,
                MeasurementStatus.QUALIFIED_WITH_FLAGS: E.CONDITIONAL}


def _inference_rule(c: Claim) -> Eligibility:
    v = c.verdict
    if v in (Verdict.FAIL, Verdict.WITHDRAWN, Verdict.NOT_RESOLVED):
        return E.PROHIBITED
    if v == Verdict.INCONCLUSIVE:
        return E.PROHIBITED if c.claim_class in DIRECTIONAL else E.EXPLORATORY
    if v in (Verdict.NOT_EVALUABLE, Verdict.UNTESTED):
        return E.EXPLORATORY
    if v == Verdict.REDUCED:
        return E.CONDITIONAL
    return E.SUPPORTED


def _validation_rule(c: Claim) -> Eligibility:
    if c.claim_class != CC.PREDICTIVE_PERFORMANCE or c.validation == Validation.INDEPENDENT:
        return E.SUPPORTED
    if c.validation == Validation.NONE:
        return E.EXPLORATORY
    return E.CONDITIONAL


def dependency_path(reg: Registry, start: tuple[str, ...], targets: tuple[str, ...]):
    """Shortest path from one of the claim's dependencies up the provenance graph to one of
    the target nodes, or None. Upstream edges only: a node depends on its upstream nodes."""
    goal = set(targets)
    q = deque((s, (s,)) for s in start)
    seen = set(start)
    while q:
        node, path = q.popleft()
        if node in goal:
            return path
        for up in reg.dependencies[node].upstream:
            if up not in seen:
                seen.add(up)
                q.append((up, path + (up,)))
    return None


def authorize(c: Claim, reg: Registry) -> Authorization:
    reasons: list[Reason] = []
    lvl, why = _class_rule(c)
    reasons.append(Reason("R1", "class", lvl, why))
    if c.software in _SOFTWARE:
        reasons.append(Reason("R2", "software", _SOFTWARE[c.software],
                              f"software status {c.software.value}"))
    if c.measurement in _MEASUREMENT:
        reasons.append(Reason("R3", "measurement", _MEASUREMENT[c.measurement],
                              f"measurement {c.measurement.value} for use "
                              f"'{c.measurement_use}'"))
    inf = _inference_rule(c)
    if inf != E.SUPPORTED:
        reasons.append(Reason("R4", "inference", inf, f"verdict {c.verdict.value}"
                              + (f" ({c.gate})" if c.gate else "")))
    val = _validation_rule(c)
    if val != E.SUPPORTED:
        reasons.append(Reason("R5", "validation", val, f"validation {c.validation.value}"))
    for k in sorted(reg.concerns):
        cn = reg.concerns[k]
        if cn.status == ConcernStatus.CLOSED:
            continue
        if cn.classes and c.claim_class not in cn.classes:
            continue
        # a claim without a session roster cannot show it avoids a session-scoped concern
        if cn.sessions and c.sessions and not set(cn.sessions) & set(c.sessions):
            continue
        path = dependency_path(reg, c.depends_on, cn.affects)
        if path is None:
            continue
        if cn.mitigation_check and c.check(cn.mitigation_check) == "pass":
            ceil = cn.mitigated_ceiling or E.SUPPORTED
            detail = f"{cn.title} (mitigated: {cn.mitigation_check} passed)"
        else:
            ceil = cn.ceiling
            detail = cn.title
        reasons.append(Reason("R6", f"concern:{cn.id}", ceil, detail, path))
    final = most_restrictive(*(r.ceiling for r in reasons))
    return Authorization(c.id, final, tuple(reasons))
