"""M09 measurement contracts (protocol docs/research/m09/protocol.md, sections B, C and G).

A Measurement is one quantity of one lap (for example the braking onset of driver X, lap 7,
zone Z4), read under every registration method. The evidence gate (evidence_gate.py) turns
it, its recorded checks and the lap's target integrity into a Qualification.

What is reused rather than redefined
  apex.evidence.model      Check, Uncertainty, Eligibility, MeasurementStatus, ClaimClass
  apex.evidence.measurement USE_REQUIREMENTS (the checks each analytical use needs)
  apex.evidence.authorize  Reason (one restriction record for M08A rules and M09 gate rules)
  apex.corners.registration METHODS (B, C, D, E-path) and PRIMARY_METHOD (D)
M07's battle Reason/status codes describe whole battles; they are not needed at this layer.

Units are documentation strings (km/h, m, gear, s); bases name what a value is measured
against (for example "reference metres", the shared circuit reference of the session).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from apex.corners.registration import METHODS, PRIMARY_METHOD
from apex.evidence.authorize import Reason
from apex.evidence.measurement import USE_REQUIREMENTS
from apex.evidence.model import (
    Check,
    ClaimClass,
    Eligibility,
    MeasurementStatus,
    Uncertainty,
)

PROTOCOL_VERSION = "M09 protocol v1.0"
ANALYSIS_VERSION = "apex.corner_analysis 0.1 (M09.2 evidence gate)"

# Analytical uses in M09 scope -> the provenance nodes of the M08A registry they are computed
# from. R6 concerns reach a measurement only through these nodes (dependency-local).
USE_DEPENDENCIES: dict[str, tuple[str, ...]] = {
    "speed_at_station": ("tx.station_reads",),
    "minimum_speed": ("tx.station_reads",),
    "gear_at_station": ("tx.station_reads",),
    "event_location": ("tx.event_locations",),
    "lap_speed_trace": ("tx.car_cleaning",),
    "zone_time_allocation": ("tx.zone_time",),
}

# The least restrictive claim class a use can carry. A location is derived from registration,
# so it can never be presented as a direct observation (that would escape concerns scoped to
# derived descriptors, such as C-REG-DRIVER).
USE_CLASS: dict[str, ClaimClass] = {
    "speed_at_station": ClaimClass.DIRECT_OBSERVATION,
    "minimum_speed": ClaimClass.DIRECT_OBSERVATION,
    "gear_at_station": ClaimClass.DIRECT_OBSERVATION,
    "lap_speed_trace": ClaimClass.DIRECT_OBSERVATION,
    "event_location": ClaimClass.DERIVED_DESCRIPTOR,
    "zone_time_allocation": ClaimClass.ESTIMATED_TEMPORAL_ADVANTAGE,
}

# Each check is evidence about one provenance node; used to decide whether a failed check
# that the use does not require still concerns the measurement (dependency-local).
CHECK_NODES: dict[str, str] = {
    "car_feed_continuity": "feed.car",
    "position_reference_integrity": "tx.circuit_reference",
    "position_target_integrity": "feed.position",
    "registration_agreement": "tx.registration",
    "clock_alignment": "feed.timing_messages",
    "official_record": "feed.classification",
    "timing_resolving_power": "tx.zone_time",
}

OUTCOMES = ("pass", "fail", "not_assessed")


@dataclass(frozen=True)
class MeasurementKey:
    """Input identity. `session` uses the registry form, e.g. "2024_Canadian_Grand_Prix";
    an empty session is treated as reaching every session-scoped concern."""

    session: str = ""
    driver: str = ""
    lap: int | None = None
    zone: str = ""
    quantity: str = ""

    def label(self) -> str:
        lap = "" if self.lap is None else f" lap {self.lap}"
        return f"{self.session} {self.driver}{lap} {self.zone} {self.quantity}".strip()


def _finite(x) -> bool:
    return (x is not None and isinstance(x, (int, float)) and not isinstance(x, bool)
            and math.isfinite(x))


@dataclass(frozen=True)
class MethodReading:
    """One registration method's reading. `value` None (or NaN) means unsupported under this
    method. [low, high] is the event bracket in the same unit (for a location: the stations of
    the last sample before and the first sample at the event); a point reading has none.
    `identity` names what was read (the event, phase or zone it belongs to)."""

    method: str
    value: float | None
    low: float | None = None
    high: float | None = None
    identity: str = ""

    def __post_init__(self):
        if not self.supported:
            return
        for b in (self.low, self.high):
            if b is not None and not _finite(b):
                raise ValueError(f"method {self.method}: non-finite bracket bound {b}")
        lo, hi = self.bracket
        if not lo <= float(self.value) <= hi:   # type: ignore[arg-type]
            raise ValueError(f"method {self.method}: bracket [{self.low}, {self.high}] does not "
                             f"contain the value {self.value}")

    @property
    def supported(self) -> bool:
        return _finite(self.value)

    @property
    def bracketed(self) -> bool:
        return self.low is not None and self.high is not None

    @property
    def bracket(self) -> tuple[float, float]:
        """(low, high); only meaningful for a supported reading."""
        v = float("nan") if self.value is None else float(self.value)
        lo = v if self.low is None else float(self.low)
        hi = v if self.high is None else float(self.high)
        return lo, hi


@dataclass(frozen=True)
class SampleSupport:
    """The two retained car samples that bracket the reading (primary method): their time
    separation, whether samples were removed between them, and the local speed. Gives the
    car_feed_continuity check (M07 station-read rule) and the spatial step v * dt."""

    dt_s: float
    removed_inside: bool
    speed_ms: float | None = None
    max_dt_s: float = 0.6           # M05 amendment D / M07 cadence limit
    source: str = "bracketing samples (M07 station-read rule)"

    @property
    def spatial_step_m(self) -> float | None:
        v, dt = self.speed_ms, self.dt_s
        if v is not None and _finite(v) and _finite(dt):
            return float(v) * float(dt)
        return None


@dataclass(frozen=True)
class Measurement:
    """One quantity of one lap under every registration method.

    `resolution` (in `unit`, >= 0) is the smallest difference the quantity resolves: the
    quantisation-based M07 value for speeds (2 km/h), 0 for locations (their sampling
    resolution is carried by the event brackets), 0 for categorical values."""

    key: MeasurementKey
    use: str
    unit: str
    basis: str
    readings: tuple[MethodReading, ...]
    resolution: float = 0.0
    categorical: bool = False
    primary: str = PRIMARY_METHOD
    required_methods: tuple[str, ...] = METHODS
    support: SampleSupport | None = None

    def __post_init__(self):
        if self.use not in USE_REQUIREMENTS:
            raise ValueError(f"unknown measurement use {self.use!r}")
        if self.use not in USE_DEPENDENCIES:
            raise ValueError(f"use {self.use!r} is outside the M09 measurement scope")
        if not (_finite(self.resolution) and self.resolution >= 0):
            raise ValueError("resolution must be a finite number >= 0")
        names = [r.method for r in self.readings]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.key.label()}: duplicate method readings {names}")
        if not self.required_methods or self.primary not in self.required_methods:
            raise ValueError("the primary method must be one of the required methods")

    def reading(self, method: str) -> MethodReading | None:
        for r in self.readings:
            if r.method == method:
                return r
        return None

    @property
    def value(self) -> float | None:
        r = self.reading(self.primary)
        if r is None or r.value is None or not r.supported:
            return None
        return float(r.value)


@dataclass(frozen=True)
class AlignmentAssessment:
    """How the registration methods place this measurement.

    outcome  agree                 every method supported, same identity, and the brackets
                                   overlap within the resolution
             spread_disclosed      as agree, but the methods are further apart than the
                                   sampling resolution: usable, with the envelope disclosed
             identity_changed      the methods read different events (or categorical values)
             insufficient_support  a required method is unsupported, unbracketed (locations)
                                   or carries no event identity (locations)
    The envelope is relative to the shared reference; agreement between related registration
    methods is a sensitivity check, never evidence of absolute position accuracy."""

    outcome: str
    supported: tuple[str, ...]
    missing: tuple[str, ...]
    spread: float | None            # max(low) - min(high) over methods (<= 0: brackets overlap)
    envelope: Uncertainty | None
    detail: str


@dataclass(frozen=True)
class MethodDifference:
    method: str
    low: float          # bounds of A - B under this method (interval arithmetic on brackets)
    high: float
    direction: int      # +1 A greater, -1 B greater, 0 not resolved


@dataclass(frozen=True)
class ComparisonAssessment:
    """A - B under every permissible alignment (each registration method).

    outcome  robust               the same direction under every method
             alignment_sensitive  resolved under some methods, not under others
             reversed             opposite directions under different methods
             within_resolution    resolved under no method
             unsupported          a required method lacks a value on either side"""

    outcome: str
    direction: int
    per_method: tuple[MethodDifference, ...]
    envelope: Uncertainty | None
    resolution: float


@dataclass(frozen=True)
class Qualification:
    """The gate's result for one measurement or one comparison. Eligibility is derived by the
    M08A rules plus the M09 gate rules (which can only restrict, never relax)."""

    key: MeasurementKey
    use: str
    unit: str
    basis: str
    claim_class: ClaimClass
    value: float | None
    uncertainty: Uncertainty | None
    status: MeasurementStatus
    checks: tuple[Check, ...]
    alignment: AlignmentAssessment | None
    comparison: ComparisonAssessment | None
    eligibility: Eligibility
    reasons: tuple[Reason, ...]
    spatial_step_m: float | None = None
    other: MeasurementKey | None = None          # side B of a comparison
    notes: tuple[str, ...] = field(default=())
    protocol_version: str = PROTOCOL_VERSION
    analysis_version: str = ANALYSIS_VERSION
