"""JSON evidence registry: dependencies (provenance graph), concerns and claims.

`load_registry` rejects an inconsistent registry: unknown enum values, duplicate ids,
dangling references, a cyclic provenance graph, a source file that does not exist, or a
recorded measurement status that disagrees with the status derived from its checks.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from apex.evidence.measurement import qualify
from apex.evidence.model import (
    Check,
    Claim,
    ClaimClass,
    Concern,
    ConcernStatus,
    Dependency,
    Eligibility,
    MeasurementStatus,
    SoftwareStatus,
    Uncertainty,
    Validation,
    Verdict,
)

SCHEMA_VERSION = "1.0"


class RegistryError(ValueError):
    pass


@dataclass(frozen=True)
class Registry:
    version: str
    dependencies: dict[str, Dependency]
    concerns: dict[str, Concern]
    claims: dict[str, Claim]


def _tuple(x) -> tuple:
    return tuple(x or ())


def _dep(d: dict) -> Dependency:
    return Dependency(d["id"], d["title"], d["kind"], _tuple(d.get("upstream")))


def _concern(d: dict) -> Concern:
    mc = d.get("mitigated_ceiling")
    return Concern(id=d["id"], title=d["title"], status=ConcernStatus(d["status"]),
                   affects=_tuple(d["affects"]), ceiling=Eligibility(d["ceiling"]),
                   classes=tuple(ClaimClass(c) for c in d.get("classes", ())),
                   sessions=_tuple(d.get("sessions")),
                   mitigation_check=d.get("mitigation_check"),
                   mitigated_ceiling=Eligibility(mc) if mc else None,
                   evidence=_tuple(d.get("evidence")), note=d.get("note", ""))


UNMEASURED = ("not_applicable", "not_assessed")


def _claim(d: dict) -> Claim:
    checks = tuple(Check(**c) for c in d.get("checks", ()))
    names = [c.name for c in checks]
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        raise RegistryError(f"{d['id']}: duplicate check names {dup}")
    text = d.get("callout_text", "")
    if any(ch.isdigit() for ch in text):
        raise RegistryError(f"{d['id']}: callout_text must not contain a digit (numbers "
                            "travel only through the uncertainty-limited numeric path)")
    use = d.get("measurement_use", "")
    if not use and d.get("measurement", "not_applicable") not in UNMEASURED:
        raise RegistryError(f"{d['id']}: measurement status {d['measurement']!r} needs a "
                            "measurement use whose checks derive it")
    if use:
        derived = qualify(use, checks)
        if "measurement" in d and MeasurementStatus(d["measurement"]) != derived:
            raise RegistryError(f"{d['id']}: recorded measurement status {d['measurement']} "
                                f"differs from the status derived from its checks "
                                f"({derived.value})")
        meas = derived
    else:
        meas = MeasurementStatus(d.get("measurement", "not_applicable"))
    u = d.get("uncertainty")
    return Claim(id=d["id"], chapter=d["chapter"], statement=d["statement"],
                 claim_class=ClaimClass(d["claim_class"]), depends_on=_tuple(d["depends_on"]),
                 sources=_tuple(d["sources"]), analysis_version=d["analysis_version"],
                 software=SoftwareStatus(d["software"]), measurement=meas,
                 verdict=Verdict(d["verdict"]), validation=Validation(d["validation"]),
                 sessions=_tuple(d.get("sessions")), units=d.get("units", ""),
                 basis=dict(d.get("basis", {})), quality_flags=_tuple(d.get("quality_flags")),
                 uncertainty=Uncertainty(**u) if u else None, measurement_use=use,
                 checks=checks, original_verdict=d.get("original_verdict", ""),
                 gate=d.get("gate", ""), scope=d.get("scope", ""),
                 hindsight=bool(d.get("hindsight", True)),
                 available_from=(float(d["available_from"]) if d.get("available_from")
                                 is not None else None),
                 callout_text=text)


def _unique(items, what):
    out = {}
    for x in items:
        if x.id in out:
            raise RegistryError(f"duplicate {what} id {x.id!r}")
        out[x.id] = x
    return out


def _acyclic(deps: dict[str, Dependency]):
    state: dict[str, int] = {}

    def visit(n, stack):
        if state.get(n) == 1:
            raise RegistryError(f"cyclic provenance graph: {' -> '.join(stack + [n])}")
        if state.get(n) == 2:
            return
        state[n] = 1
        for u in deps[n].upstream:
            visit(u, stack + [n])
        state[n] = 2

    for n in deps:
        visit(n, [])


def build_registry(data: dict, root: Path | None = None) -> Registry:
    try:
        deps = _unique((_dep(d) for d in data["dependencies"]), "dependency")
        concerns = _unique((_concern(d) for d in data["concerns"]), "concern")
        claims = _unique((_claim(d) for d in data["claims"]), "claim")
    except (KeyError, TypeError, ValueError) as ex:
        if isinstance(ex, RegistryError):
            raise
        raise RegistryError(f"malformed registry: {type(ex).__name__}: {ex}") from ex
    for d in deps.values():
        for u in d.upstream:
            if u not in deps:
                raise RegistryError(f"dependency {d.id}: unknown upstream {u!r}")
    _acyclic(deps)
    for cn in concerns.values():
        for a in cn.affects:
            if a not in deps:
                raise RegistryError(f"concern {cn.id}: unknown dependency {a!r}")
    for c in claims.values():
        for a in c.depends_on:
            if a not in deps:
                raise RegistryError(f"claim {c.id}: unknown dependency {a!r}")
        if not c.sources:
            raise RegistryError(f"claim {c.id}: no source reference")
        if root is not None:
            for s in c.sources:
                if not (root / s.split("#")[0]).exists():
                    raise RegistryError(f"claim {c.id}: source {s!r} does not exist")
    return Registry(str(data.get("version", "")), deps, concerns, claims)


def load_registry(path: Path, root: Path | None = None) -> Registry:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != SCHEMA_VERSION:
        raise RegistryError(f"registry schema {data.get('schema')!r}, expected "
                            f"{SCHEMA_VERSION!r}")
    return build_registry(data, root)
