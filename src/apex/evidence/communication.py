"""Evidence-to-communication contract for downstream read-only consumers (governance
specification v1.0, section 8; the future Race Radio interface is one such consumer).

A consumer never computes a scientific quantity. It receives a claim, its authorization and
an optional value already present in the claim's record, and asks `callout_decision` whether
and how the claim may be voiced. Suppression is the default: anything not explicitly
permitted is withheld with a stated reason.

Rules
  C1  only SUPPORTED and CONDITIONAL claims may be communicated; EXPLORATORY and PROHIBITED
      claims are suppressed
  C2  causal interpretations are never communicated; predictive-performance claims only when
      SUPPORTED (independent validation), which no APEX claim currently is
  C3  a CONDITIONAL claim is voiced only with its qualifier (its conditions, in words)
  C4  an estimated temporal advantage is voiced only as its interval, never a point value
  C5  provenance is mandatory: claim id, analysis version, source references, sessions and
      a time basis for playback alignment; a claim missing any of them is suppressed
  C6  numeric precision follows the uncertainty: the value is rounded to the decimal place
      of the first significant figure of the half-width (two figures when that digit is 1);
      a numeric value without an uncertainty is suppressed
  C7  hindsight: a claim derived from the whole session (for example, which lap decided
      pole) carries `hindsight=True` and may be voiced during playback only after
      `available_from`, or labelled as post-session analysis
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from apex.evidence.authorize import Authorization
from apex.evidence.model import Claim, ClaimClass, Eligibility

QUALIFIER = {
    Eligibility.SUPPORTED: "",
    Eligibility.CONDITIONAL: "conditionally",
}


def display_decimals(half_width: float) -> int:
    """Decimal places for a value with the given uncertainty half-width (C6). Negative means
    rounding to tens, hundreds, ..."""
    if not (half_width > 0 and math.isfinite(half_width)):
        raise ValueError("half-width must be positive and finite")
    exp = math.floor(math.log10(half_width))
    lead = int(half_width / 10 ** exp)
    return -exp + (1 if lead == 1 else 0)


def round_to(value: float, decimals: int) -> float:
    return round(value, decimals) if decimals >= 0 else round(value, decimals)


@dataclass(frozen=True)
class CalloutDecision:
    claim_id: str
    allowed: bool
    eligibility: Eligibility
    reason: str
    qualifier: str = ""
    conditions: tuple[str, ...] = ()
    value: float | None = None
    interval: tuple[float, float] | None = None
    unit: str = ""
    decimals: int | None = None
    provenance: dict = field(default_factory=dict)
    hindsight: bool = True


def _provenance(c: Claim) -> dict:
    return dict(claim_id=c.id, analysis_version=c.analysis_version, sources=list(c.sources),
                sessions=list(c.sessions), time_basis=c.basis.get("time", ""),
                space_basis=c.basis.get("space", ""))


def callout_decision(c: Claim, auth: Authorization, *, numeric: bool = True) -> CalloutDecision:
    """Whether and how claim `c` may be communicated. `numeric` asks for its value."""
    def no(reason):
        return CalloutDecision(c.id, False, auth.eligibility, reason, hindsight=c.hindsight)

    if auth.claim_id != c.id:
        raise ValueError("authorization belongs to another claim")
    if auth.eligibility in (Eligibility.EXPLORATORY, Eligibility.PROHIBITED):
        return no(f"C1: eligibility {auth.eligibility.value}")
    if c.claim_class == ClaimClass.CAUSAL_INTERPRETATION:
        return no("C2: causal interpretations are never communicated")
    if c.claim_class == ClaimClass.PREDICTIVE_PERFORMANCE and \
            auth.eligibility != Eligibility.SUPPORTED:
        return no("C2: predictive performance without independent validation")
    prov = _provenance(c)
    missing = [k for k in ("analysis_version", "sources", "sessions", "time_basis")
               if not prov[k]]
    if missing:
        return no(f"C5: provenance incomplete ({', '.join(missing)})")
    out = dict(qualifier=QUALIFIER[auth.eligibility], conditions=auth.conditions,
               provenance=prov, hindsight=c.hindsight)
    if not numeric:
        return CalloutDecision(c.id, True, auth.eligibility, "permitted without a value", **out)
    u = c.uncertainty
    if u is None or u.estimate is None or u.half_width is None or not u.half_width > 0:
        return no("C6: a numeric value needs an estimate and an uncertainty interval")
    dec = display_decimals(u.half_width)
    lo, hi = round_to(u.low, dec), round_to(u.high, dec)
    if c.claim_class == ClaimClass.ESTIMATED_TEMPORAL_ADVANTAGE:
        return CalloutDecision(c.id, True, auth.eligibility, "C4: interval only",
                               interval=(lo, hi), unit=u.unit, decimals=dec, **out)
    return CalloutDecision(c.id, True, auth.eligibility, "permitted",
                           value=round_to(u.estimate, dec), interval=(lo, hi), unit=u.unit,
                           decimals=dec, **out)
