"""Lap preparation for the M07 backend: cleaning before registration and eligibility.

Cleaning (M05 amendment D1, permanent project rule since 26 Nov 2026): every unreliable car
sample (apex.corners.telemetry.unreliable_samples: the M04 stale rules plus the frozen-frame
rule) is removed from ALL car channels before a lap is registered, and the M04 stale rules are
re-run on the cleaned lap until no new sample is flagged (a fixed point). This is the same rule
as scripts/m05_analysis.clean_laps, promoted here so the backend does not depend on a
historical script; tests/comparison/test_cmp_laps.py checks the two agree sample for sample.
Removed times are kept in tel.meta["removed_car_t"], so the gap-aware rules never bridge them.

Legacy mode (regression only) keeps the raw laps, exactly as the published M04 atlas did.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from apex.corners.atlas import eligibility_table
from apex.corners.telemetry import (
    LapTelemetry,
    drop_samples,
    suspect_samples,
    unreliable_samples,
)

MIN_RETAINED = 3          # fewest car samples a cleaned lap needs (as in M05)
WET_COMPOUNDS = ("INTERMEDIATE", "WET")


def clean_lap(tel: LapTelemetry, min_retained: int = MIN_RETAINED):
    """(cleaned lap or None, removal mask on the raw samples, audit record)."""
    n = len(tel.car_t)
    mask = unreliable_samples(tel).copy()
    first = int(mask.sum())
    passes, converged = 0, False
    while not converged:
        if passes > n:
            raise RuntimeError("quality mask did not converge")
        if int((~mask).sum()) < min_retained:
            break
        extra = suspect_samples(drop_samples(tel, mask))
        converged = not extra.any()
        if not converged:
            mask[np.flatnonzero(~mask)[extra]] = True
            passes += 1
    usable = int((~mask).sum()) >= min_retained
    a = tel.raw.anchors
    in_lap = (tel.car_t >= a.t_start) & (tel.car_t <= a.t_end)
    rec = dict(samples=n, removed=int(mask.sum()), first_pass=first,
               second_pass=int(mask.sum()) - first, extra_passes=passes, usable=usable,
               in_lap_samples=int(in_lap.sum()), in_lap_removed=int((mask & in_lap).sum()))
    return (drop_samples(tel, mask) if usable else None), mask, rec


def in_lap_max_gap_s(tel: LapTelemetry) -> float:
    """Longest interval between retained car samples inside the timed lap (s)."""
    a = tel.raw.anchors
    t = tel.car_t[(tel.car_t >= a.t_start) & (tel.car_t <= a.t_end)]
    edges = np.concatenate([[a.t_start], t, [a.t_end]])
    return float(np.max(np.diff(edges))) if len(edges) > 1 else float("nan")


@dataclass
class LapStore:
    """Every lap of the session with telemetry: raw, cleaned (or raw in legacy mode),
    cleaning audit and alignment eligibility."""
    raw: dict                       # (driver, lap_number) -> LapTelemetry as loaded
    laps: dict                      # (driver, lap_number) -> lap used for registration
    masks: dict = field(default_factory=dict)
    cleaning: pd.DataFrame = field(default_factory=pd.DataFrame)
    eligibility: pd.DataFrame = field(default_factory=pd.DataFrame)
    legacy: bool = False

    def team_of(self, key) -> str:
        return str(self.raw[key].meta.get("team"))


def prepare_laps(tels_raw: dict, *, legacy: bool = False) -> LapStore:
    """Clean every lap (unless legacy) and evaluate alignment eligibility.

    Eligibility uses the official flags and the position samples (apex.alignment.quality),
    which cleaning does not touch; in the default mode a lap must also survive cleaning."""
    elig = eligibility_table(tels_raw)
    if not tels_raw:                    # no lap with telemetry: an empty, well-formed store
        elig = pd.DataFrame(columns=["driver", "lap_number", "team", "lap_time_s",
                                     "eligible", "reasons", "usable_after_cleaning"])
        return LapStore(raw={}, laps={}, eligibility=elig, legacy=legacy)
    if legacy:
        return LapStore(raw=tels_raw, laps=dict(tels_raw), eligibility=elig, legacy=True)
    laps, masks, rows = {}, {}, []
    for key, tel in tels_raw.items():
        clean, mask, rec = clean_lap(tel)
        masks[key] = mask
        rows.append(dict(driver=key[0], lap_number=key[1], **rec))
        if clean is not None:
            laps[key] = clean
    cleaning = pd.DataFrame(rows)
    usable = {k for k in laps}
    elig["usable_after_cleaning"] = [(d, int(n)) in usable
                                     for d, n in zip(elig.driver, elig.lap_number)]
    elig["eligible"] = elig["eligible"] & elig["usable_after_cleaning"]
    return LapStore(raw=tels_raw, laps=laps, masks=masks, cleaning=cleaning, eligibility=elig)
