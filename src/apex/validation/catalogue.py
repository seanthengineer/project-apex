"""M06 session roles and the reserved-session guard (proposal §4.4, §8.3; decisions D1, D2).

Roles:
  development  any session whose circuit is not reserved (D1: reserved circuits are excluded
               from development in EVERY season and configuration)
  validation   2025 Italian GP Q (Monza), Hungarian GP Q, Belgian GP SQ and Q (Spa)
  sealed       2025 Monaco GP Q, Sao Paulo GP Q (Interlagos): never opened in M06

The guard must be called with event METADATA (name, location) before any session data is
requested. Validation access additionally needs a release record whose freeze hash matches
the frozen protocol file; sealed access is refused unconditionally in M06.
"""

from __future__ import annotations

import hashlib
import unicodedata
from dataclasses import dataclass
from pathlib import Path

# Normalised location / event-name tokens that identify a reserved CIRCUIT (any season).
RESERVED_CIRCUITS = {
    "monza": ("monza", "italian grand prix"),
    "hungaroring": ("budapest", "hungaroring", "mogyorod", "hungarian grand prix"),
    "spa": ("spa-francorchamps", "spa francorchamps", "belgian grand prix"),
    "monaco": ("monaco", "monte carlo", "monte-carlo", "monaco grand prix"),
    "interlagos": ("sao paulo", "interlagos", "sao paulo grand prix", "brazilian grand prix"),
}
VALIDATION_SESSIONS = {(2025, "monza", "Q"), (2025, "hungaroring", "Q"), (2025, "spa", "SQ"),
                       (2025, "spa", "Q")}
SEALED_SESSIONS = {(2025, "monaco", "Q"), (2025, "interlagos", "Q")}


class ReservedAccessError(PermissionError):
    """Raised when a request would touch a reserved (validation or sealed) circuit."""


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return " ".join(text.lower().replace("_", " ").split())


def reserved_circuit(event_name: str, location: str = "") -> str | None:
    """Reserved circuit key for an event, or None. Matching is deliberately conservative."""
    hay = f"{_norm(event_name)} | {_norm(location)}"
    for key, tokens in RESERVED_CIRCUITS.items():
        if any(tok in hay for tok in tokens):
            return key
    return None


def session_role(year: int, event_name: str, location: str, session: str) -> str:
    """'development', 'validation', 'sealed', or 'reserved-circuit' (D1 exclusion)."""
    key = reserved_circuit(event_name, location)
    if key is None:
        return "development"
    if (int(year), key, session) in SEALED_SESSIONS:
        return "sealed"
    if (int(year), key, session) in VALIDATION_SESSIONS:
        return "validation"
    return "reserved-circuit"


@dataclass(frozen=True)
class Release:
    """A validation release: path of the frozen protocol and its expected SHA-256."""

    protocol_path: Path
    sha256: str

    def verify(self) -> None:
        if file_sha256(self.protocol_path) != self.sha256:
            raise ReservedAccessError("frozen protocol hash mismatch: release not valid")


def file_sha256(path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def assert_access(year: int, event_name: str, location: str, session: str, *,
                  purpose: str, release: Release | None = None) -> str:
    """Raise ReservedAccessError unless the request is allowed. Returns the session role.

    purpose: 'development' or 'validation'. Development may touch only development roles.
    Validation may touch only the fixed validation panel and needs a verified release.
    Sealed sessions are refused in M06 whatever the purpose.
    """
    role = session_role(year, event_name, location, session)
    if role == "sealed":
        raise ReservedAccessError(f"sealed test session refused in M06: {year} {event_name}")
    if purpose == "development":
        if role != "development":
            raise ReservedAccessError(
                f"{year} {event_name} {session} is on a reserved circuit ({role}); "
                "excluded from development in every season (D1)")
        return role
    if purpose == "validation":
        if role != "validation":
            raise ReservedAccessError(f"{year} {event_name} {session} is not on the panel")
        if release is None:
            raise ReservedAccessError("validation access requires a verified release record")
        release.verify()
        return role
    raise ValueError(f"unknown purpose {purpose!r}")
