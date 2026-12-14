"""Persist reusable scientific inputs without pickling live Python objects."""
from dataclasses import asdict
from collections import OrderedDict

import numpy as np
import pandas as pd

from apex.alignment.geometry import ReferenceLine
from apex.alignment.method_e import LineStations, StationTrack
from apex.corners.circuit import CircuitModel
from apex.corners.regions import CornerZone

from .models import Reason


def arrays(frame: pd.DataFrame):
    split = frame.astype(object).where(pd.notna(frame), None).to_dict(orient="split")
    return {"columns": split["columns"], "data": split["data"]}


def geometry_record(circuit, zones, calibration, check, reference, notes=()):
    zone_rows = [
        {k: None if isinstance(v, float) and not np.isfinite(v) else v
         for k, v in asdict(zone).items()} for zone in zones
    ]
    result = {
        "reference": reference.model_dump(mode="json"),
        "xy_m": circuit.ref.xy.tolist(),
        "timing_lines": asdict(circuit.lines),
        "corners": arrays(circuit.corners),
        "marshal_sectors": arrays(circuit.marshal_sectors),
        "grid": circuit.grid.tolist(),
        "profile_kmh": [float(v) if np.isfinite(v) else None for v in circuit.profile_kmh],
        "profile_n": circuit.profile_n.tolist(),
        "rotation_deg": circuit.rotation_deg,
        "zones": zone_rows,
        "calibration": calibration,
        "check": check,
        "notes": [note.model_dump(mode="json") for note in notes],
    }
    return result


def read_geometry(record):
    zones = []
    for row in record["zones"]:
        fields = {k: tuple(v) if k in ("corners", "kinks") else np.nan if v is None else v
                  for k, v in row.items()}
        zones.append(CornerZone(**fields))
    model = CircuitModel(
        ref=ReferenceLine(record["xy_m"]), lines=LineStations(**record["timing_lines"]),
        corners=pd.DataFrame(**record["corners"]),
        marshal_sectors=pd.DataFrame(**record["marshal_sectors"]),
        grid=np.asarray(record["grid"], dtype=float),
        profile_kmh=np.asarray(record["profile_kmh"], dtype=float),
        profile_n=np.asarray(record["profile_n"], dtype=int),
        rotation_deg=record["rotation_deg"])
    check = record["check"]
    if "phase_support" in check:
        check["phase_support"] = {int(key): value for key, value in check["phase_support"].items()}
    research = record["reference"].get("tier", "research") == "research"
    if ((research and not check["passed"])
            or not np.isclose(model.length, check["reference_length_m"], rtol=0)):
        raise ValueError("Stored geometry and its reference check disagree.")
    return model, zones, record["calibration"], check


def read_notes(record):
    """Notes recorded while the reference was built (records from earlier versions have none)."""
    return [Reason.model_validate(note) for note in record.get("notes", [])]


def track_records(tracks):
    return {method: {"t": track.t.tolist(), "sigma": track.sigma.tolist(),
                     "monotone": bool(track.monotone), "t_start": float(track.t_start)}
            for method, track in tracks.items()}


def read_tracks(record, methods):
    if set(record) != set(methods):
        raise ValueError("Incomplete registration.")
    tracks = {}
    for method, track in record.items():
        t = np.asarray(track["t"], dtype=float)
        s = np.asarray(track["sigma"], dtype=float)
        if (t.ndim != 1 or t.shape != s.shape or len(t) < 2 or not np.isfinite(t).all()
                or not np.isfinite(s).all() or not (np.diff(t) > 0).all()):
            raise ValueError("Invalid cached track samples.")
        tracks[method] = StationTrack(method, t, s, bool(track["monotone"]),
                                      float(track["t_start"]))
    return tracks


class Recent(OrderedDict):
    """Keep the most recently reused in-memory intermediates bounded."""
    def __init__(self, limit):
        super().__init__()
        self.limit = limit

    def __getitem__(self, key):
        value = super().__getitem__(key)
        self.move_to_end(key)
        return value

    def __setitem__(self, key, value):
        super().__setitem__(key, value)
        self.move_to_end(key)
        if len(self) > self.limit:
            self.popitem(last=False)
