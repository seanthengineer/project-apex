"""Measurement qualification: is a telemetry measurement fit for a stated analytical use?

A measurement is never qualified merely because it is directly observed: each use names the
integrity checks its feed and alignment must pass (governance specification, section 5).
The checks are computed elsewhere (apex.corners, apex.comparison, apex.integrity) and
recorded here by name. A check missing from the record counts as 'not_assessed'.

Check names
  car_feed_continuity        frozen car-feed frames removed and never bridged (M05 D1); the
                             value is read inside a time-adjacent bracket of at most 0.6 s
                             with nothing removed (M07 station-read rule)
  position_reference_integrity  the circuit reference passed the reference checks (2 %
                             length check; with the opt-in M08 screen where required)
  position_target_integrity  the lap's own position stream shows no anchor, kinematic,
                             consensus or feed-lag flag (apex.integrity.target)
  clock_alignment            the session clock anchors agree (M07 clock spread)
  registration_agreement     the station or event is located consistently by the related
                             registration methods (M05/M07 multi-method agreement)
  official_record            the value is an official timing or classification record,
                             cross-checked against the FIA document where one exists
  timing_resolving_power     the time difference exceeds the resolving power of the
                             registration (M04/M07 4 sigma rule; default-off in M07)
"""

from __future__ import annotations

from apex.evidence.model import Check, MeasurementStatus

USE_REQUIREMENTS: dict[str, tuple[str, ...]] = {
    # official records
    "official_timing": ("official_record",),
    # car-feed values at a place on the lap
    "speed_at_station": ("car_feed_continuity", "position_reference_integrity",
                         "registration_agreement"),
    "minimum_speed": ("car_feed_continuity", "position_reference_integrity",
                      "registration_agreement"),
    "gear_at_station": ("car_feed_continuity", "position_reference_integrity",
                        "registration_agreement"),
    # where something happens (location claims need the lap's own position integrity)
    "event_location": ("car_feed_continuity", "position_reference_integrity",
                       "position_target_integrity", "registration_agreement"),
    # car-feed values not tied to a place
    "lap_speed_trace": ("car_feed_continuity",),
    # times
    "sector_duration": ("official_record", "clock_alignment"),
    "zone_time_allocation": ("car_feed_continuity", "position_reference_integrity",
                             "position_target_integrity", "registration_agreement",
                             "timing_resolving_power"),
    # method-level measurements (errors at withheld official lines)
    "heldout_timing_error": ("official_record", "position_reference_integrity"),
    "position_feed_diagnosis": ("car_feed_continuity",),
    # label-error counterfactual responses (the identity control must be exact)
    "counterfactual_response": ("counterfactual_identity",),
}

FLAG_PREFIX = "flag:"     # a check named flag:<text> passes with a recorded limitation


def qualify(use: str, checks: tuple[Check, ...]) -> MeasurementStatus:
    """Status of a measurement for `use` from its recorded checks.

    DISQUALIFIED if any required check failed; NOT_ASSESSED if any is missing or not run;
    QUALIFIED_WITH_FLAGS if all passed and a limitation flag is recorded; else QUALIFIED.
    """
    if use not in USE_REQUIREMENTS:
        raise ValueError(f"unknown measurement use {use!r}")
    got = {c.name: c.outcome for c in checks}
    req = USE_REQUIREMENTS[use]
    if any(got.get(n) == "fail" for n in req):
        return MeasurementStatus.DISQUALIFIED
    if any(got.get(n) != "pass" for n in req):
        return MeasurementStatus.NOT_ASSESSED
    if any(c.name.startswith(FLAG_PREFIX) for c in checks):
        return MeasurementStatus.QUALIFIED_WITH_FLAGS
    return MeasurementStatus.QUALIFIED
