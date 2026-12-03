"""M09 evidence gate: may this measurement support this kind of statement?
(protocol docs/research/m09/protocol.md, sections C and D).

The gate qualifies MEASUREMENTS. It never accepts a scientific hypothesis: every claim it
builds carries the verdict DESCRIPTIVE, and inferential verdicts (repeatability, cohort
tests) are applied later to registered claims by apex.evidence.authorize.

Pipeline for one measurement
  1. checks    required checks come from apex.evidence.measurement.USE_REQUIREMENTS. Three
               are derived here from their inputs: registration_agreement (from the method
               readings), car_feed_continuity (from SampleSupport) and
               position_target_integrity (from apex.integrity.target). Caller records and
               derived records are merged conservatively (fail > not_assessed > pass); a pass
               without provenance counts as not_assessed. A missing check is not_assessed.
  2. status    apex.evidence.measurement.qualify on the merged checks (M08A, unchanged).
  3. ceiling   apex.evidence.authorize on a transient claim (verdict DESCRIPTIVE) against the
               M08A registry: rules R1-R6, with concerns reaching the measurement only through
               its own provenance nodes (contracts.USE_DEPENDENCIES).
  4. M09 rules gate rules that can only restrict:
               G1 no corner-level time advantage and no causal interpretation (prohibited)
               G2 a comparison's direction must hold under every registration method
                  (robust: no ceiling; alignment-sensitive: exploratory; reversed or within
                  resolution: prohibited as a directional statement; unsupported: exploratory)
Eligibility is the most restrictive ceiling. No argument can raise it: a claimed eligibility
or interpretation weaker than the derived one raises EligibilityUpgradeError.

Alignment uncertainty is measurement-specific: each method's reading carries its sampling
bracket, and the methods "agree" when their brackets overlap within the quantity's
resolution. Wider disagreement is disclosed as an envelope (a limitation, conditional);
it withholds a statement only when it changes the event's identity or the conclusion.
No fixed station tolerance (such as the 10-23 m seen at Baku slow corners) is applied.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from apex.corner_analysis.contracts import (
    ANALYSIS_VERSION,
    CHECK_NODES,
    OUTCOMES,
    USE_CLASS,
    USE_DEPENDENCIES,
    AlignmentAssessment,
    ComparisonAssessment,
    Measurement,
    MeasurementKey,
    MethodDifference,
    MethodReading,
    Qualification,
)
from apex.evidence.authorize import Reason, authorize, dependency_path
from apex.evidence.measurement import FLAG_PREFIX, USE_REQUIREMENTS, qualify
from apex.evidence.model import (
    RANK,
    Check,
    Claim,
    ClaimClass,
    Eligibility,
    MeasurementStatus,
    SoftwareStatus,
    Uncertainty,
    Validation,
    Verdict,
    most_restrictive,
)
from apex.evidence.registry import Registry, load_registry

E = Eligibility
CC = ClaimClass
REGISTRY_PATH = (Path(__file__).resolve().parents[3] / "docs" / "research" / "m08a"
                 / "evidence" / "registry.json")
GATE_SOURCE = "apex.corner_analysis.evidence_gate"

# M08A report section 11, risk 5: the label-free target diagnostics missed 3 of 13 displaced
# COTA 2018 laps. A pass is therefore recorded with this limitation.
TARGET_SENSITIVITY_FLAG = (FLAG_PREFIX + "target-lap diagnostics have incomplete sensitivity "
                           "(M08A: 3 of 13 displaced COTA 2018 laps not flagged)")

# Claim classes from least to most restrictive in M09 (predictive claims are out of scope).
CLASS_ORDER = (CC.DIRECT_OBSERVATION, CC.DERIVED_DESCRIPTOR, CC.CONDITIONAL_COMPARISON,
               CC.ESTIMATED_TEMPORAL_ADVANTAGE, CC.CAUSAL_INTERPRETATION)

COMPARISON_CEILING = {
    "robust": None,
    "alignment_sensitive": (E.EXPLORATORY, "the direction holds under some registration "
                            "methods only"),
    "reversed": (E.PROHIBITED, "registration methods give opposite directions"),
    "within_resolution": (E.PROHIBITED, "no direction is resolved under any registration "
                          "method; a directional statement is withheld"),
    "unsupported": (E.EXPLORATORY, "a registration method lacks a supported value, so the "
                    "direction cannot be checked under every alignment"),
}


class EligibilityUpgradeError(ValueError):
    """A caller asked for a weaker restriction than the evidence permits."""


@lru_cache(maxsize=1)
def default_registry() -> Registry:
    """The M08A evidence registry (read-only; its dependencies and concerns)."""
    return load_registry(REGISTRY_PATH)


# ------------------------------------------------------------------ derived checks
def target_check(t) -> Check:
    """position_target_integrity from an apex.integrity.target.TargetLapIntegrity record.

    Only the label-free diagnostics are read. The evaluation-truth fields (interior_dev_m,
    interior_along_m, truth_displaced) are never used: they read official interior timing
    labels, which would put a label pathway into eligibility (M06 R0)."""
    name = "position_target_integrity"
    src = "apex.integrity.target (label-free diagnostics)"
    if t is None:
        return Check(name, "not_assessed", "no target-lap diagnostics supplied", src)
    if not t.assessed:
        return Check(name, "not_assessed", "diagnostics undefined for this lap", src)
    flags = [n for n, f in (("anchor", t.flag_anchor), ("kinematic", t.flag_kinematic),
                            ("consensus", t.flag_consensus), ("feed lag", t.flag_lag)) if f]
    stats = (f"anchor {t.anchor_dev_m:.1f} m, drift {t.max_drift_m:.1f} m, support "
             f"{t.min_support:.2f}, feed lag {t.feed_lag_s:+.2f} s")
    if flags:
        return Check(name, "fail", "flagged: " + ", ".join(flags) + "; " + stats, src)
    return Check(name, "pass", stats, src)


def continuity_check(s) -> Check:
    """car_feed_continuity from SampleSupport (M07 station-read rule: the two bracketing
    retained samples are at most max_dt_s apart with nothing removed between them)."""
    name = "car_feed_continuity"
    dt = s.dt_s
    if not isinstance(dt, (int, float)) or dt != dt or dt < 0:
        return Check(name, "not_assessed", "bracket time separation undefined", s.source)
    if s.removed_inside:
        return Check(name, "fail", "samples removed inside the bracket", s.source)
    if dt > s.max_dt_s:
        return Check(name, "fail", f"bracket {dt:.3f} s > {s.max_dt_s} s", s.source)
    return Check(name, "pass", f"bracket {dt:.3f} s, nothing removed", s.source)


def merge_checks(checks) -> tuple[tuple[Check, ...], tuple[str, ...]]:
    """One record per check name, conservatively: fail > not_assessed > pass. A pass without
    a source is not provenance-backed and counts as not_assessed. Limitation flags pass
    through. Returns (checks, notes on downgraded or contradictory records)."""
    by: dict[str, list[Check]] = {}
    notes: list[str] = []
    for c in checks:
        if c.outcome not in OUTCOMES:
            raise ValueError(f"check {c.name!r}: outcome {c.outcome!r} not in {OUTCOMES}")
        if c.outcome == "pass" and not c.source.strip() and not c.name.startswith(FLAG_PREFIX):
            notes.append(f"{c.name}: pass recorded without provenance; counted as not_assessed")
            c = Check(c.name, "not_assessed", c.value, c.source)
        by.setdefault(c.name, []).append(c)
    out = []
    for name, cs in by.items():
        got = {c.outcome for c in cs}
        outcome = "fail" if "fail" in got else "not_assessed" if "not_assessed" in got \
            else "pass"
        if len(got) > 1:
            notes.append(f"{name}: contradictory records ({', '.join(sorted(got))}); "
                         f"resolved to {outcome}")
        keep = [c for c in cs if c.outcome == outcome]
        out.append(Check(name, outcome, "; ".join(dict.fromkeys(c.value for c in keep if c.value)),
                         "; ".join(dict.fromkeys(c.source for c in keep if c.source))))
    return tuple(out), tuple(notes)


# ------------------------------------------------------------------ alignment
def assess_alignment(m: Measurement) -> AlignmentAssessment:
    """Agreement of the registration methods for one measurement (see AlignmentAssessment)."""
    rs = [m.reading(x) for x in m.required_methods]
    missing = tuple(x for x, r in zip(m.required_methods, rs) if r is None or not r.supported)
    ok: list[MethodReading] = [r for r in rs if r is not None and r.supported]
    sup = tuple(r.method for r in ok)
    env = None
    if ok:
        env = Uncertainty(estimate=m.value, low=min(r.bracket[0] for r in ok),
                          high=max(r.bracket[1] for r in ok), unit=m.unit,
                          method="union of the sampling brackets over registration methods "
                                 + ", ".join(sup),
                          note="relative to the shared reference; method agreement is a "
                               "sensitivity check, not an absolute position accuracy")

    def done(outcome, detail, spread=None):
        return AlignmentAssessment(outcome, sup, missing, spread, env, detail)

    if missing:
        return done("insufficient_support", "unsupported under " + ", ".join(missing))
    if m.use == "event_location":
        unb = [r.method for r in ok if not r.bracketed]
        if unb:
            return done("insufficient_support", "no event bracket under " + ", ".join(unb))
        noid = [r.method for r in ok if not r.identity]
        if noid:
            return done("insufficient_support", "event identity not recorded under "
                        + ", ".join(noid))
    ids = {r.identity for r in ok if r.identity}
    if len(ids) > 1:
        return done("identity_changed", "methods read different events: "
                    + ", ".join(f"{r.method}={r.identity}" for r in ok))
    if m.categorical and len({r.value for r in ok}) > 1:
        return done("identity_changed", "categorical value differs by method: "
                    + ", ".join(f"{r.method}={r.value:g}" for r in ok))
    spread = max(r.bracket[0] for r in ok) - min(r.bracket[1] for r in ok)
    if spread <= m.resolution:
        return done("agree", f"brackets overlap within {m.resolution:g} {m.unit}", spread)
    return done("spread_disclosed", f"methods {spread:.3g} {m.unit} apart beyond their "
                f"sampling brackets (resolution {m.resolution:g} {m.unit})", spread)


def agreement_checks(a: AlignmentAssessment, unit: str) -> tuple[Check, ...]:
    name, src = "registration_agreement", GATE_SOURCE + ".assess_alignment"
    if a.outcome == "agree":
        return (Check(name, "pass", a.detail, src),)
    if a.outcome == "spread_disclosed":
        return (Check(name, "pass", a.detail, src),
                Check(f"{FLAG_PREFIX}registration spread {a.spread:.3g} {unit} beyond the "
                      "sampling brackets", "pass", a.detail, src))
    if a.outcome == "identity_changed":
        return (Check(name, "fail", a.detail, src),)
    return (Check(name, "not_assessed", a.detail, src),)


def _constant(value: float, like: Measurement) -> Measurement:
    """A fixed reference value (for example a reference station) read identically under every
    method; definitional, so it carries no checks of its own."""
    return Measurement(MeasurementKey(like.key.session, zone=like.key.zone,
                                      quantity=f"reference {value:g}"),
                       like.use, like.unit, like.basis,
                       tuple(MethodReading(x, float(value)) for x in like.required_methods),
                       0.0, like.categorical, like.primary, like.required_methods)


def compare_alignment(a: Measurement, b: Measurement | float,
                      resolution: float | None = None) -> ComparisonAssessment:
    """A - B under every registration method, by interval arithmetic on the brackets.

    A method resolves a direction when the whole difference interval lies on one side of zero
    by at least the resolution (lo > 0 and lo >= res, or hi < 0 and -hi >= res). For point
    readings this is the M07 speed rule; with resolution 0 it is the M07 station rule
    (disjoint brackets). Categorical values must give the same pair under every method."""
    if isinstance(b, Measurement):
        # reference metres and stations are defined per session reference, and a comparison
        # is between the same quantity of the same zone (protocol D.2, D.4)
        if (a.key.session, a.key.zone, a.key.quantity) != (b.key.session, b.key.zone,
                                                            b.key.quantity):
            raise ValueError("compare the same quantity of the same zone in one session: "
                             f"{a.key.label()} against {b.key.label()}")
    else:
        b = _constant(b, a)
    if a.use != b.use or a.unit != b.unit or a.categorical != b.categorical:
        raise ValueError("compare only measurements of the same use, unit and kind")
    if set(a.required_methods) != set(b.required_methods):
        raise ValueError("both sides must require the same registration methods")
    res = max(a.resolution, b.resolution) if resolution is None else float(resolution)
    if not (res == res and res >= 0):
        raise ValueError("resolution must be >= 0")
    per, unsupported, pairs = [], False, set()
    for x in a.required_methods:
        ra, rb = a.reading(x), b.reading(x)
        if ra is None or rb is None or not (ra.supported and rb.supported):
            unsupported = True
            continue
        lo, hi = ra.bracket[0] - rb.bracket[1], ra.bracket[1] - rb.bracket[0]
        pairs.add((ra.value, rb.value))
        d = 1 if (lo > 0 and lo >= res) else -1 if (hi < 0 and -hi >= res) else 0
        per.append(MethodDifference(x, lo, hi, d))
    env = None
    if per:
        est = None if a.value is None or b.value is None else a.value - b.value
        env = Uncertainty(estimate=est, low=min(p.low for p in per),
                          high=max(p.high for p in per), unit=a.unit,
                          method="A - B over registration methods and sampling brackets")
    if unsupported:
        return ComparisonAssessment("unsupported", 0, tuple(per), env, res)
    dirs = {p.direction for p in per}
    if a.categorical and len(pairs) > 1:
        outcome, direction = "alignment_sensitive", 0
    elif dirs in ({1}, {-1}):
        outcome, direction = "robust", dirs.pop()
    elif {1, -1} <= dirs:
        outcome, direction = "reversed", 0
    elif dirs == {0}:
        outcome, direction = "within_resolution", 0
    else:
        outcome, direction = "alignment_sensitive", 0
    return ComparisonAssessment(outcome, direction, tuple(per), env, res)


# ------------------------------------------------------------------ qualification
def _reaches(reg: Registry, start: tuple[str, ...], node: str) -> bool:
    return dependency_path(reg, start, (node,)) is not None


def _measurement_checks(m: Measurement, checks, target, reg: Registry):
    req = USE_REQUIREMENTS[m.use]
    derived: list[Check] = []
    al = None
    if "registration_agreement" in req:
        al = assess_alignment(m)
        derived += agreement_checks(al, m.unit)
    if m.support is not None:
        derived.append(continuity_check(m.support))
    if "position_target_integrity" in req or target is not None:
        tc = target_check(target)
        derived.append(tc)
        if tc.outcome == "pass" and "position_target_integrity" in req:
            derived.append(Check(TARGET_SENSITIVITY_FLAG, "pass", "", GATE_SOURCE))
    merged, notes = merge_checks(tuple(checks) + tuple(derived))
    have = {c.name for c in merged}
    # missingness is explicit in the record, never silent
    extra = [Check(n, "not_assessed", "no record supplied", GATE_SOURCE)
             for n in req if n not in have]
    for c in merged:
        if c.outcome != "fail" or c.name in req or c.name.startswith(FLAG_PREFIX):
            continue
        node = CHECK_NODES.get(c.name)
        if node is None or _reaches(reg, USE_DEPENDENCIES[m.use], node):
            # not required for this use, but evidence against something it is computed from
            extra.append(Check(f"{FLAG_PREFIX}{c.name} failed (upstream of {m.use})", "pass",
                               c.value, c.source))
        else:
            notes += (f"{c.name} failed but is not upstream of {m.use}; not applied",)
    return merged + tuple(extra), al, notes


def _class(base: ClaimClass, interpretation: ClaimClass | None) -> ClaimClass:
    if interpretation is None:
        return base
    if interpretation not in CLASS_ORDER:
        raise ValueError(f"{interpretation.value} is outside the M09 scope")
    if CLASS_ORDER.index(interpretation) < CLASS_ORDER.index(base):
        raise EligibilityUpgradeError(f"a {base.value} cannot be presented as "
                                      f"{interpretation.value}")
    return interpretation


def _gate_reasons(cls: ClaimClass, comp: ComparisonAssessment | None) -> list[Reason]:
    out = []
    if cls in (CC.ESTIMATED_TEMPORAL_ADVANTAGE, CC.CAUSAL_INTERPRETATION):
        out.append(Reason("G1", "m09-policy", E.PROHIBITED,
                          "M09 protocol D.5: no corner-level time advantage or causal "
                          "interpretation is authorized"))
    if comp is not None and COMPARISON_CEILING[comp.outcome] is not None:
        lvl, why = COMPARISON_CEILING[comp.outcome]
        out.append(Reason("G2", f"alignment:{comp.outcome}", lvl, why))
    return out


def _finish(*, key, other, use, unit, basis, cls, value, unc, status, checks, al, comp,
            sessions, notes, software, validation, registry, claimed, spatial) -> Qualification:
    claim = Claim(id=f"m09-gate:{key.label()}", chapter="M09", statement=f"{use} measurement",
                  claim_class=cls, depends_on=USE_DEPENDENCIES[use],
                  sources=("src/apex/corner_analysis/evidence_gate.py",),
                  analysis_version=ANALYSIS_VERSION, software=software, measurement=status,
                  verdict=Verdict.DESCRIPTIVE, validation=validation, sessions=sessions,
                  units=unit, measurement_use=use, checks=checks, uncertainty=unc)
    auth = authorize(claim, registry)
    reasons = tuple(auth.reasons) + tuple(_gate_reasons(cls, comp))
    elig = most_restrictive(*(r.ceiling for r in reasons))
    q = Qualification(key=key, use=use, unit=unit, basis=basis, claim_class=cls, value=value,
                      uncertainty=unc, status=status, checks=checks, alignment=al,
                      comparison=comp, eligibility=elig, reasons=reasons,
                      spatial_step_m=spatial, other=other, notes=tuple(notes))
    if claimed is not None:
        require(q, claimed)
    return q


def qualify_measurement(m: Measurement, checks=(), *, target=None,
                        interpretation: ClaimClass | None = None,
                        software: SoftwareStatus = SoftwareStatus.TESTED,
                        validation: Validation = Validation.DEVELOPMENT,
                        claimed: Eligibility | None = None) -> Qualification:
    """Qualify one measurement for its use and return the permitted eligibility.

    checks          caller-recorded Check objects (with provenance in `source`)
    target          the lap's apex.integrity.target.TargetLapIntegrity, or None
    interpretation  a claim class at least as restrictive as the use's own class
    claimed         an eligibility the caller intends to present; raises
                    EligibilityUpgradeError if it is weaker than the derived one"""
    reg = default_registry()
    base = USE_CLASS[m.use]
    cls = _class(base, interpretation)
    if cls == CC.CONDITIONAL_COMPARISON:
        raise ValueError("a comparison needs two measurements: use qualify_comparison")
    merged, al, notes = _measurement_checks(m, checks, target, reg)
    status = qualify(m.use, merged)
    unc = al.envelope if al is not None else None
    sessions = (m.key.session,) if m.key.session else ()
    spatial = m.support.spatial_step_m if m.support is not None else None
    return _finish(key=m.key, other=None, use=m.use, unit=m.unit, basis=m.basis, cls=cls,
                   value=m.value, unc=unc, status=status, checks=merged, al=al, comp=None,
                   sessions=sessions, notes=notes, software=software, validation=validation,
                   registry=reg, claimed=claimed, spatial=spatial)


def _combine(ca: tuple[Check, ...], cb: tuple[Check, ...]) -> tuple[Check, ...]:
    """Checks of a two-sided statement: a name passes only if it passes on both sides."""
    names = list(dict.fromkeys([c.name for c in ca] + [c.name for c in cb]))
    da, db = {c.name: c for c in ca}, {c.name: c for c in cb}
    out = []
    for n in names:
        if n.startswith(FLAG_PREFIX):
            c = da.get(n) or db[n]
            out.append(c)
            continue
        got = [x.outcome if x is not None else "not_assessed" for x in (da.get(n), db.get(n))]
        outcome = "fail" if "fail" in got else "not_assessed" if "not_assessed" in got \
            else "pass"
        src = "; ".join(f"{s}: {x.source}" for s, x in (("A", da.get(n)), ("B", db.get(n)))
                        if x is not None)
        out.append(Check(n, outcome, f"A {got[0]}, B {got[1]}", src))
    return tuple(out)


def qualify_comparison(a: Measurement, b: Measurement | float, checks_a=(), checks_b=(), *,
                       target_a=None, target_b=None, resolution: float | None = None,
                       interpretation: ClaimClass | None = None,
                       software: SoftwareStatus = SoftwareStatus.TESTED,
                       validation: Validation = Validation.DEVELOPMENT,
                       claimed: Eligibility | None = None) -> Qualification:
    """Qualify the directional statement "A is greater than / less than B" (A - B).

    `b` may be another lap's measurement of the same quantity, or a fixed value on the same
    basis (for example a reference station), which needs no checks of its own. Both sides
    are qualified as measurements; the statement additionally needs its direction to hold
    under every registration method (G2)."""
    reg = default_registry()
    base = (CC.ESTIMATED_TEMPORAL_ADVANTAGE if a.use == "zone_time_allocation"
            else CC.CONDITIONAL_COMPARISON)
    cls = _class(base, interpretation)
    comp = compare_alignment(a, b, resolution)
    ca, al_a, notes = _measurement_checks(a, checks_a, target_a, reg)
    if isinstance(b, Measurement):
        cb, _, notes_b = _measurement_checks(b, checks_b, target_b, reg)
        checks = _combine(ca, cb)
        notes = tuple(f"A: {n}" for n in notes) + tuple(f"B: {n}" for n in notes_b)
        sessions = ((a.key.session, b.key.session) if a.key.session and b.key.session
                    else ())
        sessions = tuple(dict.fromkeys(sessions))
        other = b.key
    else:
        checks = ca
        sessions = (a.key.session,) if a.key.session else ()
        other = MeasurementKey(a.key.session, zone=a.key.zone, quantity=f"reference {b:g}")
    status = qualify(a.use, checks)
    value = comp.envelope.estimate if comp.envelope is not None else None
    return _finish(key=a.key, other=other, use=a.use, unit=a.unit, basis=a.basis, cls=cls,
                   value=value, unc=comp.envelope, status=status, checks=checks, al=al_a,
                   comp=comp, sessions=sessions, notes=notes, software=software,
                   validation=validation, registry=reg, claimed=claimed, spatial=None)


# ------------------------------------------------------------------ reading the result
def require(q: Qualification, level: Eligibility) -> None:
    """Refuse to present `q` at `level` if the evidence permits only a stricter level."""
    if RANK[level] < RANK[q.eligibility]:
        raise EligibilityUpgradeError(f"{q.key.label()}: {level.value} requested, evidence "
                                      f"permits {q.eligibility.value}")


def binding_reasons(q: Qualification) -> tuple[Reason, ...]:
    """Every reason at the final eligibility."""
    return tuple(r for r in q.reasons if r.ceiling == q.eligibility)


def material_reasons(q: Qualification) -> tuple[Reason, ...]:
    """Reasons whose removal alone would relax the eligibility: the ones that change the
    interpretation and so belong beside the finding. A concern that ties with another
    restriction at the same level (for example C-R0 on a comparison, which R1 already makes
    conditional) is recorded but not material."""
    out = []
    for i, r in enumerate(q.reasons):
        rest = most_restrictive(*(x.ceiling for j, x in enumerate(q.reasons) if j != i))
        if RANK[rest] < RANK[q.eligibility]:
            out.append(r)
    return tuple(out)


def reaches_concern(q: Qualification, concern: str) -> bool:
    return any(r.source == f"concern:{concern}" for r in q.reasons)


def record(q: Qualification) -> dict:
    """Flat provenance row (protocol section G)."""
    u = q.uncertainty
    return {
        "session": q.key.session, "driver": q.key.driver, "lap": q.key.lap,
        "zone": q.key.zone, "quantity": q.key.quantity,
        "other": q.other.label() if q.other is not None else "",
        "use": q.use, "claim_class": q.claim_class.value, "unit": q.unit, "basis": q.basis,
        "value": q.value,
        "support_low": u.low if u is not None else None,
        "support_high": u.high if u is not None else None,
        "support_method": u.method if u is not None else "",
        "spatial_step_m": q.spatial_step_m,
        "alignment": q.alignment.outcome if q.alignment is not None else "",
        "comparison": q.comparison.outcome if q.comparison is not None else "",
        "checks": "; ".join(f"{c.name}={c.outcome}" for c in q.checks),
        "measurement_status": q.status.value,
        "eligibility": q.eligibility.value,
        "binding": "; ".join(f"{r.rule} {r.source}" for r in binding_reasons(q)),
        "material": "; ".join(f"{r.rule} {r.source}: {r.detail}" for r in material_reasons(q)),
        "notes": "; ".join(q.notes),
        "protocol_version": q.protocol_version, "analysis_version": q.analysis_version,
    }


__all__ = ["EligibilityUpgradeError", "MeasurementStatus", "TARGET_SENSITIVITY_FLAG",
           "agreement_checks", "assess_alignment", "binding_reasons", "compare_alignment",
           "continuity_check", "default_registry", "material_reasons", "merge_checks",
           "qualify_comparison", "qualify_measurement", "reaches_concern", "record",
           "require", "target_check"]
