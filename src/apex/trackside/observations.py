"""Serialize M09 evidence through publication policy v2.0."""
import logging

import numpy as np
import pandas as pd

from apex.corner_analysis.downstream import lap_speeds, pair_speeds, qualify_lap_speeds
from apex.corner_analysis.phases import QUANTITY, lap_table, pair_comparisons, qualify_lap
from apex.corners.registration import METHODS

from .models import Measurement, Observations, Reason, Samples

LOG = logging.getLogger(__name__)


def _num(value):
    return None if value is None or pd.isna(value) or not np.isfinite(value) else float(value)


def serialize(row, scope, provenance, exit_m=None):
    bad = row.get("measurement_status") in ("disqualified", "not_applicable")
    quantity = row.get("quantity", "speed_at_station")
    spec = QUANTITY.get(quantity)
    unit = row.get("unit", spec.unit if spec else "km/h")
    eligibility = row.get("eligibility")
    offset = _num(row.get("d_m"))
    member = scope in {"A", "B"}
    kind = "sampling" if member else "envelope"
    if member:
        value = _num(row.get("value"))
        lo, hi = (_num(row.get(k)) for k in ("support_low", "support_high"))
        # A point value alone cannot promote an ineligible descriptor.
        admitted = not bad and value is not None and eligibility in {"supported", "conditional"}
        methods = {m: _num(row.get(f"value_{m}")) for m in METHODS} if admitted else {}
        level = "measured" if admitted else "unavailable"
        if admitted and row.get("support_method") == "method_spread":
            kind = "method"
        elif admitted and row.get("support_method") not in (None, "", "sampling"):
            kind = "envelope"
    else:
        cmp = row.get("comparison")
        value = _num(row.get("delta_kmh" if offset is not None else "delta"))
        lo, hi = (_num(row.get(k)) for k in ("delta_low", "delta_high"))
        paired = any(_num(row.get(f"delta_{m}")) is not None for m in METHODS)
        paired = paired or any(x is not None for x in (value, lo, hi))
        level = ("unavailable" if bad or not paired else
                 "measured" if cmp == "within_resolution" or (
                     cmp == "robust" and eligibility in {"supported", "conditional"})
                 else "exploratory")
        # v2.0 allows qualified exploratory envelopes and no direction within resolution.
        methods = {}
        if cmp == "within_resolution":
            value = None
            if lo is None or hi is None or not lo <= 0 <= hi:
                lo = hi = None
        elif level == "exploratory":
            value = None
        elif level == "measured":
            methods = {m: _num(row.get(f"delta_{m}")) for m in METHODS}
    if level == "unavailable":
        value = lo = hi = None
    if lo is None or hi is None:
        lo = hi = None
        kind = None
    limitations = [str(v) for k in ("material", "notes", "checks") if
                   (v := row.get(k)) is not None and pd.notna(v) and v]
    if scope == "pair" and row.get("comparison") == "within_resolution":
        limitations.append("No resolved difference.")
    missing = [] if level != "unavailable" else [
        str(row.get("measurement_status") or "measurement_unavailable")]
    return Measurement(
        quantity=quantity, label=spec.label if spec else "Downstream speed",
        phase=spec.phase if spec else "straight", scope=scope, unit=unit,
        value=value, range_low=lo, range_high=hi, range_kind=kind, per_method=methods,
        resolution=spec.resolution if spec else 2.0,
        samples=Samples(n_a=1 if scope in ("A", "pair") else None,
                        n_b=1 if scope in ("B", "pair") else None,
                        spatial_step_m=_num(row.get("spatial_step_m"))),
        missing=missing, evidence_level=level, limitations=limitations, provenance=provenance,
        offset_m=offset, station_m=exit_m + offset if exit_m is not None and offset is not None
        else None)


def measurements(bundle, key, tel, stations, target, session_id):
    phases = qualify_lap(lap_table(tel, stations, bundle.zones), bundle.zones, key, session_id,
                         target=target, ref_check=bundle.check, calibration=bundle.calibration)
    readings = lap_speeds(tel, stations, bundle.zones)
    if not len(readings):
        return phases, pd.DataFrame(), {}
    table, downstream = qualify_lap_speeds(readings, key, session_id, ref_check=bundle.check,
                                            target=target)
    return phases, table, downstream


def build(comp, bundle, records, targets, zone_flags):
    a, b = records["A"], records["B"]
    paired = pair_comparisons(a[0], b[0], bundle.zones, target_a=targets["A"],
                              target_b=targets["B"])
    downstream_pair = pair_speeds(a[2], b[2], a[0].key, b[0].key, target_a=targets["A"],
                                  target_b=targets["B"], recs_a=a[1], recs_b=b[1])
    phase = {"A": a[0].records, "B": b[0].records, "pair": paired}
    down = {"A": a[1], "B": b[1], "pair": downstream_pair}
    for zone in bundle.zones:
        exit_m = _num(zone.exit_ref_m)
        def by_zone(tables):
            return [serialize(row, scope, comp.provenance, exit_m)
                    for scope, table in tables.items() if "zone_id" in table
                    for row in table.loc[table.zone_id.eq(zone.zone_id)].to_dict("records")]
        obs = by_zone(phase)
        obs.append(Measurement(quantity="corner_time", label="Corner-time allocation",
                               phase="corner", scope="pair", unit="ms",
                               missing=["corner_time_unresolved"], evidence_level="unavailable",
                               provenance=comp.provenance))
        flags = zone_flags.get(zone.zone_id, [])
        yield Observations(comparison_id=comp.comparison_id, reference_id=comp.reference_id,
                           zone_id=zone.zone_id, observations=obs, downstream=by_zone(down),
                           reasons=[Reason(code="flag_context", message=s) for s in flags])
