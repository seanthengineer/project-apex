"""Typed version-one Trackside HTTP records."""
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, Field, model_validator

Role = Literal["A", "B"]
BattleCode = Literal["A", "B", "C"]
Segment = Literal["Q1", "Q2", "Q3"]
Axis = Literal["distance", "elapsed"]
Status = Literal["complete", "limited", "rejected"]
Channel = Literal["speed_kmh", "throttle_pct", "brake", "gear", "rpm", "drs_code"]
Evidence = Literal["measured", "supported", "exploratory", "unavailable"]
Stage = Literal["queued", "acquiring", "loading", "selecting", "calibrating",
                "registering", "qualifying", "publishing", "complete"]
Component = Literal["timing", "reference", "distance", "elapsed", "observations"]
PartStatus = Literal["pending", "ready", "unavailable"]
Alignment = Literal["research", "approximate", "speed_scaled", "unavailable"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Reason(Model):
    code: str
    message: str


class ErrorDetail(Reason):
    retryable: bool = False
    details: dict[str, str] | None = None


class Failure(Model):
    schema_version: Literal[1] = 1
    error: ErrorDetail


T = TypeVar("T", bound=Model)


class Envelope(Model, Generic[T]):
    schema_version: Literal[1] = 1
    revision: str
    data: T


class Provenance(Model):
    data_kind: Literal["provider", "synthetic"]
    source: str
    source_version: str | None = None
    method_version: str
    input_fingerprint: str
    source_refs: list[str] = Field(default_factory=list)
    evidence_scope: Literal["development", "synthetic"] = "development"


class SessionSummary(Model):
    session_id: str
    season: int
    event: str
    round: int
    kind: Literal["Q"] = "Q"
    circuit_id: str | None = None
    circuit_label: str
    date: str | None = None
    availability: Literal["ready", "limited", "discoverable", "restricted",
                          "temporarily_inaccessible", "unavailable"]
    modes: list[Literal["official", "free"]]
    reasons: list[Reason] = Field(default_factory=list)


class Catalogue(Model):
    sessions: list[SessionSummary]
    seasons: list[int]
    uncovered_seasons: list[int] = Field(default_factory=list)
    provenance: Provenance


class Driver(Model):
    driver_id: str
    car_number: str
    code: str
    name: str | None = None
    team: str | None = None


class TimingValue(Model):
    value_ms: int | None = None
    source: Literal["fia_verified", "provider_reported", "unavailable"] = "unavailable"
    source_ref: str | None = None


class Timing(Model):
    lap: TimingValue
    sectors: tuple[TimingValue, TimingValue, TimingValue]


class LapWeather(Model):
    air_temp_c: float | None = None
    track_temp_c: float | None = None
    humidity_pct: float | None = None
    pressure_mbar: float | None = None
    wind_speed_ms: float | None = None
    wind_direction_deg: int | None = None
    rainfall: bool | None = None


class LapContext(Model):
    track_status: str | None = None
    flag_notes: list[str] = Field(default_factory=list)
    tyre_compound: str | None = None
    tyre_life_laps: float | None = None
    condition_notes: list[str] = Field(default_factory=list)
    weather: LapWeather | None = None


class Lap(Model):
    """One provider lap. `reasons` are short notes for the user; none of them gates selection.

    kind: timed (a recorded lap time, not an out or in lap), out_lap, in_lap or no_time.
    validity: deleted (race control or provider), unverified (validity could not be
    checked, or a deletion may refer to the lap) or valid. `selectable` is true when the
    lap has a lap time or car samples inside its time bounds. `analysis_eligibility` is
    informational: candidate where the research rules would accept the lap.
    """
    lap_id: str
    driver_id: str
    lap_number: int
    segment: Segment | None = None
    kind: Literal["timed", "out_lap", "in_lap", "no_time"] = "timed"
    validity: Literal["valid", "deleted", "unverified"] = "valid"
    selectable: bool
    telemetry: Literal["available", "partial", "unavailable", "unknown"]
    analysis_eligibility: Literal["candidate", "restricted", "unknown"]
    reasons: list[Reason] = Field(default_factory=list)
    timing: Timing
    context: LapContext = Field(default_factory=LapContext)


class Classification(Model):
    source_ref: str | None = None
    verification: Literal["fia_verified", "provider_reported", "unavailable"]
    ranks: dict[Role, int | None]
    tie_break: str | None = None


class Battle(Model):
    """status "rejected" means a deciding lap could not be identified (see `reasons`).

    derivation: discovery (research battle discovery) or provider_fallback (built directly
    from the provider classification when discovery could not run).
    """
    battle_id: str
    code: BattleCode
    title: str
    segment: Segment
    derivation: Literal["discovery", "provider_fallback"] = "discovery"
    status: Status
    lap_ids: dict[Role, str | None]
    classification: Classification
    reasons: list[Reason] = Field(default_factory=list)


class SessionDetails(Model):
    session: SessionSummary
    drivers: list[Driver]
    laps: list[Lap]
    battles: list[Battle]
    provenance: Provenance


class Selection(Model):
    mode: Literal["official", "free"]
    battle: BattleCode | None = None
    lap_a: str | None = Field(default=None, max_length=180)
    lap_b: str | None = Field(default=None, max_length=180)

    @model_validator(mode="after")
    def validate_mode(self):
        if self.mode == "official":
            if self.battle is None or self.lap_a is not None or self.lap_b is not None:
                raise ValueError("Official Battle requires only a battle code.")
        elif self.battle is not None or not self.lap_a or not self.lap_b or self.lap_a == self.lap_b:
            raise ValueError("Free Comparison requires two distinct laps.")
        return self


class TimingDelta(Model):
    lap_ms: int | None = None
    sector_ms: tuple[int | None, int | None, int | None] = (None, None, None)


class ChannelInfo(Model):
    key: Channel
    label: str
    unit: str
    kind: Literal["continuous", "discrete"]
    source_ref: str | None = None
    availability_by_role: dict[Role, Literal["available", "partial", "unavailable"]]
    reasons: list[Reason] = Field(default_factory=list)


class Duration(Model):
    """Length of a lap's replay: the provider lap time, or the span its car samples cover."""
    value_ms: int
    basis: Literal["lap_time", "telemetry_coverage"]


def _no_durations() -> "dict[Role, Duration | None]":
    durations: dict[Role, Duration | None] = {"A": None, "B": None}
    return durations


def _unavailable_roles() -> dict[Role, Alignment]:
    alignment: dict[Role, Alignment] = {"A": "unavailable", "B": "unavailable"}
    return alignment


class Comparison(Model):
    """alignment says how each role's distance axis was obtained, independently per role:
    research (the research alignment, checked), approximate (position-projected, accepted when
    its stations increase over the lap), speed_scaled (speed-integrated distance scaled to the
    reference length), or unavailable (elapsed time only)."""
    comparison_id: str
    session_id: str
    mode: Literal["official", "free"]
    battle_id: str | None = None
    status: Status
    reasons: list[Reason] = Field(default_factory=list)
    reference_id: str | None = None
    roles: dict[Role, Lap | None]
    timing_delta: TimingDelta | None = None
    classification: Classification | None = None
    channels: list[ChannelInfo] = Field(default_factory=list)
    durations: dict[Role, Duration | None] = Field(default_factory=_no_durations)
    alignment: dict[Role, Alignment] = Field(default_factory=_unavailable_roles)
    elapsed_end_ms: int | None = None
    availability: dict[Component, PartStatus]
    provenance: Provenance


class ReferencePoint(Model):
    station_m: float
    x_m: float
    y_m: float


class TimingLine(Model):
    label: str
    station_m: float | None
    basis: Literal["reference_boundary", "registered_timing_line"]


class Marker(ReferencePoint):
    label: str
    offset_m: float
    source_ref: str


class Zone(Model):
    zone_id: int
    label: str
    corner_labels: list[str]
    start_m: float
    end_m: float
    entry_m: float | None
    min_speed_ref_m: float
    exit_m: float | None


class Reference(Model):
    """The circuit reference. `tier` records how it was built: research (laps of other teams,
    with the research calibration), relaxed (laps of all teams) or relaxed_any (any lap with
    position data). Every tier is checked against the laps' own path length."""
    reference_id: str
    session_id: str
    circuit_id: str | None
    length_m: float
    rotation_deg: float
    line: list[ReferencePoint]
    timing_lines: list[TimingLine]
    markers: list[Marker]
    zones: list[Zone]
    provenance: Provenance
    tier: Literal["research", "relaxed", "relaxed_any"] = "research"


class Point(Model):
    station_m: float | None
    elapsed_ms: float | None = None
    values: dict[Channel, bool | int | float | None]
    break_before: list[Channel | Literal["position"]] = Field(default_factory=list)


class LapSeries(Model):
    lap_id: str
    coverage: dict[Channel | Literal["position"], list[tuple[float, float]]]
    points: list[Point]


class Series(Model):
    comparison_id: str
    reference_id: str | None
    axis: Axis
    channels: list[ChannelInfo]
    roles: dict[Role, LapSeries | None]
    provenance: Provenance


class Samples(Model):
    n_a: int | None = None
    n_b: int | None = None
    spatial_step_m: float | None = None


class Measurement(Model):
    quantity: str
    label: str
    phase: str
    scope: Literal["A", "B", "pair", "cohort"]
    unit: str
    value: float | None = None
    range_low: float | None = None
    range_high: float | None = None
    range_kind: Literal["sampling", "method", "envelope", "lap_variability",
                        "statistical"] | None = None
    per_method: dict[str, float | None] = Field(default_factory=dict)
    resolution: float | None = None
    samples: Samples = Field(default_factory=Samples)
    missing: list[str] = Field(default_factory=list)
    evidence_level: Evidence
    limitations: list[str] = Field(default_factory=list)
    provenance: Provenance
    claim_id: str | None = None
    offset_m: float | None = None
    station_m: float | None = None

    @model_validator(mode="after")
    def enforce_withholding(self):
        if self.evidence_level == "unavailable" and any(
            v is not None for v in (self.value, self.range_low, self.range_high,
                                    *self.per_method.values())
        ):
            raise ValueError("Unavailable observations cannot carry numeric results.")
        return self


class Observations(Model):
    comparison_id: str
    reference_id: str
    zone_id: int
    observations: list[Measurement]
    downstream: list[Measurement]
    reasons: list[Reason] = Field(default_factory=list)


class Job(Model):
    job_id: str
    kind: Literal["session", "comparison", "catalogue"]
    session_id: str | None = None
    comparison_id: str | None = None
    state: Literal["queued", "running", "succeeded", "failed", "cancelled", "cancelling"]
    stage: Stage
    message: str
    result_url: str | None = None
    availability: dict[Component, PartStatus] = Field(default_factory=dict)
    error: ErrorDetail | None = None
    retry_after_ms: int | None = None
