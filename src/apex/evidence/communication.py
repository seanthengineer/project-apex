"""Evidence-to-communication contract for downstream read-only consumers (governance
specification v1.0, section 8; the future Race Radio interface is one such consumer).

A consumer never computes a scientific quantity. It receives a claim and its authorization,
and asks `callout_decision` whether and how the claim may be voiced. Suppression is the
default: anything not explicitly permitted is withheld with a stated reason.

Rules
  C1  only SUPPORTED and CONDITIONAL claims may be communicated; EXPLORATORY and PROHIBITED
      claims are suppressed
  C2  causal interpretations are never communicated; predictive-performance claims only when
      SUPPORTED (independent validation), which no APEX claim currently is
  C3  a CONDITIONAL claim is voiced only with its concrete limitations: the conditional
      ceilings, the claim's scope and every limitation flag recorded in its checks
  C4  an estimated temporal advantage is voiced only as its interval, never a point value
  C5  provenance is mandatory: claim id, analysis version, source references, sessions and
      a recognised time basis for playback alignment (TIME_BASES)
  C6  numbers travel only through the numeric path: the estimate and a finite, ordered
      interval are required, and the value is rounded to the decimal place of the first
      significant figure of the half-width (two figures when that digit is 1). A callout
      without a number must use the claim's registered qualitative form (callout_text,
      which the registry checks contains no digit); there is no free-text path
  C7  hindsight: a claim with an availability time is suppressed before that time during
      playback; a hindsight claim without one is voiced only labelled "post-session
      analysis"
  C8  a position-dependent measurement (POSITION_USES) is voiced only when the lap's own
      position integrity check passed
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from apex.evidence.authorize import Authorization
from apex.evidence.measurement import FLAG_PREFIX
from apex.evidence.model import Claim, ClaimClass, Eligibility

QUALIFIER = {Eligibility.SUPPORTED: "", Eligibility.CONDITIONAL: "conditionally"}
TIME_BASES = ("session clock (s)", "car-feed time (s)", "official classification")
POSITION_USES = ("speed_at_station", "minimum_speed", "gear_at_station", "event_location",
                 "zone_time_allocation")
POST_SESSION = "post-session analysis"
NUMBER_WORDS = frozenset(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty sixty seventy "
    "eighty ninety hundred thousand million half quarter third dozen percent".split())


def display_decimals(half_width: float) -> int:
    """Decimal places for a value with the given uncertainty half-width (C6). Negative means
    rounding to tens, hundreds, ..."""
    if not (half_width > 0 and math.isfinite(half_width)):
        raise ValueError("half-width must be positive and finite")
    exp = math.floor(math.log10(half_width))
    lead = int(half_width / 10 ** exp)
    return -exp + (1 if lead == 1 else 0)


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
    text: str = ""
    label: str = ""
    provenance: dict = field(default_factory=dict)
    hindsight: bool = True
    available_from: float | None = None     # carried so a consumer can enforce C7


def callout_record(d: CalloutDecision) -> dict:
    """The structured record a downstream consumer receives (and nothing else): decision,
    reason, the approved text or numbers, qualifier, conditions, label and provenance."""
    return dict(claim_id=d.claim_id, allowed=d.allowed, eligibility=d.eligibility.value,
                reason=d.reason, qualifier=d.qualifier, conditions=list(d.conditions),
                text=d.text, value=d.value,
                interval=list(d.interval) if d.interval is not None else None,
                unit=d.unit, decimals=d.decimals, label=d.label, provenance=d.provenance,
                hindsight=d.hindsight, available_from=d.available_from)


def _provenance(c: Claim) -> dict:
    return dict(claim_id=c.id, analysis_version=c.analysis_version, sources=list(c.sources),
                sessions=list(c.sessions), time_basis=c.basis.get("time", ""),
                space_basis=c.basis.get("space", ""))


def limitations(c: Claim, auth: Authorization) -> tuple[str, ...]:
    """Concrete limitations to voice with a conditional claim (C3)."""
    out = list(auth.conditions)
    if c.scope:
        out.append(c.scope)
    out += [k.name[len(FLAG_PREFIX):] for k in c.checks if k.name.startswith(FLAG_PREFIX)]
    return tuple(dict.fromkeys(out))


def callout_decision(c: Claim, auth: Authorization, *, numeric: bool = True,
                     playback_time: float | None = None) -> CalloutDecision:
    """Whether and how claim `c` may be communicated. `numeric` asks for its value;
    `playback_time` is the session time (s) at which a playback would voice it."""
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
    missing = [k for k in ("claim_id", "analysis_version", "sources", "sessions")
               if not prov[k] or (isinstance(prov[k], str) and not prov[k].strip())]
    if c.available_from is not None and not math.isfinite(c.available_from):
        missing.append("finite availability time")
    if prov["time_basis"] not in TIME_BASES:
        missing.append("recognised time basis")
    if missing:
        return no(f"C5: provenance incomplete ({', '.join(missing)})")
    if c.measurement_use in POSITION_USES:
        pos = [k for k in c.checks if k.name == "position_target_integrity"]
        if not pos or pos[0].outcome != "pass" or not pos[0].value.strip():
            return no("C8: the voiced laps' own position integrity is flagged, not assessed "
                      "or not stated per lap")
    label = ""
    if playback_time is not None and not math.isfinite(playback_time):
        return no("C7: playback time must be a finite session time")
    if c.available_from is not None:
        if playback_time is not None and playback_time < c.available_from:
            return no("C7: the information did not exist yet at this playback time")
    elif c.hindsight:
        label = POST_SESSION
    out = dict(qualifier=QUALIFIER[auth.eligibility],
               conditions=limitations(c, auth) if auth.eligibility == Eligibility.CONDITIONAL
               else (), provenance=prov, hindsight=c.hindsight, label=label,
               available_from=c.available_from)
    if not numeric:
        if c.claim_class == ClaimClass.ESTIMATED_TEMPORAL_ADVANTAGE:
            return no("C4: a temporal advantage is voiced only as its numeric interval")
        if not c.callout_text:
            return no("C6: no registered qualitative form; numbers need the numeric path")
        words = set(c.callout_text.lower().replace("-", " ").split())
        if words & NUMBER_WORDS:
            return no("C6: a qualitative form may not state a quantity in words")
        return CalloutDecision(c.id, True, auth.eligibility, "qualitative form",
                               text=c.callout_text, **out)
    u = c.uncertainty
    vals = (u.estimate, u.low, u.high) if u is not None else (None,)
    if u is None or any(v is None or not math.isfinite(v) for v in vals) or \
            not (u.low <= u.estimate <= u.high) or not u.high > u.low:
        return no("C6: a numeric value needs a finite estimate inside a finite, ordered "
                  "interval")
    width = u.high - u.low
    if not (math.isfinite(width) and width > 0):
        return no("C6: the interval width is not a finite positive number")
    try:
        dec = display_decimals(width / 2)
        lo, hi = round(u.low, dec), round(u.high, dec)
        est = round(u.estimate, dec)
        if not all(math.isfinite(v) for v in (lo, hi, est)):
            raise OverflowError
    except (ValueError, OverflowError):
        return no("C6: the value cannot be rounded safely to its uncertainty")
    if c.claim_class == ClaimClass.ESTIMATED_TEMPORAL_ADVANTAGE:
        return CalloutDecision(c.id, True, auth.eligibility, "C4: interval only",
                               interval=(lo, hi), unit=u.unit, decimals=dec, **out)
    return CalloutDecision(c.id, True, auth.eligibility, "permitted",
                           value=est, interval=(lo, hi), unit=u.unit,
                           decimals=dec, **out)
