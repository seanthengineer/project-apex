"""M04 two-driver corner analysis (development; nothing here is independently validated).

Layers: measured channels (telemetry), shared circuit representation (circuit),
operational corner regions (regions), comparison coordinate built on the M02 alignment
methods (registration), bracketed corner descriptors (descriptors), official versus
model-dependent time differences (timing), local flag exposure (flags) and the pair
pipeline (atlas). Only fastf1_adapter imports FastF1.
"""

from apex.corners.atlas import PairAnalysis, analyse_pair, build_circuit, select_calibration
from apex.corners.circuit import CircuitModel, locate_markers, reference_profile, rotate_xy
from apex.corners.descriptors import EventThresholds, lap_zone_table, zone_events
from apex.corners.regions import CornerZone, define_zones, minima_prominence, zones_frame
from apex.corners.registration import METHODS, PRIMARY_METHOD, car_stations, register_all
from apex.corners.telemetry import LapTelemetry, longitudinal_acceleration, sampling_summary
from apex.corners.timing import official_sector_deltas, zone_deltas

__all__ = [
    "PairAnalysis", "analyse_pair", "build_circuit", "select_calibration",
    "CircuitModel", "locate_markers", "reference_profile", "rotate_xy",
    "EventThresholds", "lap_zone_table", "zone_events",
    "CornerZone", "define_zones", "minima_prominence", "zones_frame",
    "METHODS", "PRIMARY_METHOD", "car_stations", "register_all",
    "LapTelemetry", "longitudinal_acceleration", "sampling_summary",
    "official_sector_deltas", "zone_deltas",
]
