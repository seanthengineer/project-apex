"""The only apex.validation module that knows FastF1 (M06 masking adapter, proposal §4.2).

Two strictly separated branches per lap:
  label branch       pristine official fields -> labels (S1/S2 session times, Sector2Time)
  predictive branch  the laps table with ALL interior fields (INTERIOR) replaced BEFORE any
                     telemetry slicing, eligibility or feature construction; the predictive
                     LapTelemetry carries only the lap start and finish events and no sector
                     fields in its metadata.
The perturbation test (R-perturb) rebuilds the predictive branch from a table whose interior
fields hold random values and requires bit-identical outputs.

Calibration laps (other teams' laps, used to build the fold reference and line stations) are
a separate, full-anchor branch: in the deployed setting the same-session calibration fleet's
official sector times are legitimate inputs (proposal §4.2, "deployed setting").
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from apex.alignment.fastf1_adapter import _td, lap_flags
from apex.corners.fastf1_adapter import lap_telemetry_from_frames
from apex.validation.catalogue import Release, assert_access

INTERIOR = ("Sector1SessionTime", "Sector2SessionTime", "Sector1Time", "Sector2Time",
            "Sector3Time")
logging.getLogger("fastf1").setLevel(logging.ERROR)


def event_metadata(year: int, event: str | int, *, cache_dir, offline: bool) -> dict:
    """Event name, location and date from the FastF1 schedule (metadata only, no session)."""
    import fastf1

    fastf1.Cache.configure(cache_dir=str(cache_dir))
    if offline:
        fastf1.Cache.offline_mode(True)
    ev = fastf1.get_event(year, event)
    return dict(year=int(year), event=str(ev["EventName"]), location=str(ev["Location"]),
                country=str(ev["Country"]), round=int(ev["RoundNumber"]),
                date=str(pd.Timestamp(ev["EventDate"]).date()),
                format=str(ev.get("EventFormat", "")))


def load_session_guarded(year: int, event: str | int, session: str, *, purpose: str,
                         cache_dir, offline: bool, release: Release | None = None,
                         weather: bool = False, messages: bool = True):
    """messages=True is required for FastF1 to set the Deleted flag (race-control track-limit
    deletions); the M02b historical path loaded without messages."""
    import fastf1

    meta = event_metadata(year, event, cache_dir=cache_dir, offline=offline)
    role = assert_access(year, meta["event"], meta["location"], session, purpose=purpose,
                         release=release)
    Path(cache_dir).mkdir(parents=True, exist_ok=True)
    s = fastf1.get_session(year, meta["event"], session)
    s.load(laps=True, telemetry=True, weather=weather, messages=messages)
    meta.update(role=role, session=session, fastf1_version=fastf1.__version__,
                messages_loaded=messages)
    return s, meta


def qualifying_part(session) -> dict:
    """{laps index: 'Q1'|'Q2'|'Q3'|'SQ1'..} where FastF1 can split the session."""
    out = {}
    try:
        parts = session.laps.split_qualifying_sessions()
    except Exception:  # noqa: BLE001 - not every format splits; recorded as '?'
        return out
    prefix = "SQ" if session.name.lower().startswith("sprint") else "Q"
    for n, qq in enumerate(parts, start=1):
        for i in (qq.index if qq is not None else []):
            out[i] = f"{prefix}{n}"
    return out


def labels(laps: pd.DataFrame) -> pd.DataFrame:
    """LABEL BRANCH (pristine fields). Label availability: both interior session times present
    and S2ST - S1ST consistent with Sector2Time to <= 1 ms."""
    rows = []
    for _, lap in laps.iterrows():
        t1, t2 = _td(lap["Sector1SessionTime"]), _td(lap["Sector2SessionTime"])
        s2 = _td(lap["Sector2Time"])
        dur = t2 - t1
        # integer-millisecond comparison (official times are ms-resolved; avoids float
        # misclassification exactly at the 1 ms boundary)
        ok = bool(np.isfinite(t1) and np.isfinite(t2) and np.isfinite(s2)
                  and abs(round(dur * 1000) - round(s2 * 1000)) <= 1)
        reason = "" if ok else ("missing interior time" if not (np.isfinite(t1) and
                                np.isfinite(t2) and np.isfinite(s2)) else
                                "S2ST-S1ST inconsistent with Sector2Time (> 1 ms)")
        rows.append(dict(driver=str(lap["Driver"]), lap_number=int(lap["LapNumber"]),
                         t_s1=t1, t_s2=t2, sector2_time=s2, label_duration=dur,
                         sector1_time=_td(lap["Sector1Time"]),
                         sector3_time=_td(lap["Sector3Time"]),
                         label_available=ok, label_reason=reason))
    return pd.DataFrame(rows)


def mask_interior(laps: pd.DataFrame, *, rng: np.random.Generator | None = None) -> pd.DataFrame:
    """Copy of the laps table with every interior field set to NaT, or (perturbation test)
    to random values when rng is given."""
    out = laps.copy()
    for col in INTERIOR:
        if rng is None:
            out[col] = pd.NaT
        else:
            out[col] = pd.to_timedelta(rng.uniform(0, 7200, len(out)), unit="s")
    return out


def _predictive_meta(lap) -> dict:
    import fastf1

    return dict(driver=str(lap["Driver"]), team=str(lap["Team"]),
                lap_number=int(lap["LapNumber"]), lap_time=_td(lap["LapTime"]),
                compound=str(lap["Compound"]),
                tyre_life=float(lap["TyreLife"]) if pd.notna(lap["TyreLife"]) else None,
                fastf1_version=fastf1.__version__, **lap_flags(lap))


PAD_CAP_S = 6.0


def _frames(lap, pad):
    """Lap samples plus `pad` samples per side, capped at PAD_CAP_S outside the lap (proposal
    R-perturb). Laps are contiguous within a run (LapStartTime = previous Time), and eligible
    laps are never pit-out or pit-in laps, so the padding comes from the same run."""
    car = lap.get_car_data(pad=pad, pad_side="both")
    pos = lap.get_pos_data(pad=pad, pad_side="both")
    lo, hi = _td(lap["LapStartTime"]) - PAD_CAP_S, _td(lap["Time"]) + PAD_CAP_S
    cut = []
    for df in (car, pos):
        t = df["SessionTime"].dt.total_seconds().to_numpy()
        cut.append(df[(t >= lo) & (t <= hi)] if np.isfinite(lo) and np.isfinite(hi) else df)
    return cut[0], cut[1]


def predictive_laps(masked: pd.DataFrame, pad: int = 4):
    """PREDICTIVE BRANCH from an already-masked table: {key: LapTelemetry} with only the start
    and finish events, plus {key: failure note}."""
    out, notes = {}, {}
    for _, lap in masked.iterrows():
        key = (str(lap["Driver"]), int(lap["LapNumber"]))
        try:
            car, pos = _frames(lap, pad)
            out[key] = lap_telemetry_from_frames(
                car, pos, t_start=_td(lap["LapStartTime"]), t_s1=float("nan"),
                t_s2=float("nan"), t_end=_td(lap["Time"]), meta=_predictive_meta(lap))
        except Exception as e:  # noqa: BLE001 - recorded, never fatal
            notes[key] = f"telemetry unavailable: {type(e).__name__}"
    return out, notes


def calibration_laps(laps: pd.DataFrame, pad: int = 4):
    """CALIBRATION BRANCH (full anchors) for building other teams' fold references."""
    out, notes = {}, {}
    for _, lap in laps.iterrows():
        key = (str(lap["Driver"]), int(lap["LapNumber"]))
        try:
            car, pos = _frames(lap, pad)
            out[key] = lap_telemetry_from_frames(
                car, pos, t_start=_td(lap["LapStartTime"]),
                t_s1=_td(lap["Sector1SessionTime"]), t_s2=_td(lap["Sector2SessionTime"]),
                t_end=_td(lap["Time"]), meta=_predictive_meta(lap))
        except Exception as e:  # noqa: BLE001
            notes[key] = f"telemetry unavailable: {type(e).__name__}"
    return out, notes


INTERIOR_SECTOR_KEYS = ("0", "1")   # live-timing sector indices of S1 and S2 (S3 is "2")


def strip_interior_sector_messages(response: list) -> list:
    """Copy of a raw TimingData stream [(timestamp, content), ...] with every Sector "0" and
    "1" entry (sector values, their arrival timestamps and segments) removed for every driver.
    Finish-line (Sector "2"), LastLapTime, lap counts, pit and speed-trap content are kept.

    FastF1 ignores list-valued "Sectors" (initial snapshots without values), so only dict
    values are filtered. Used to derive lap boundaries that cannot depend on interior timing
    messages (M06 continuation P3; Codex cycle-1 finding 1)."""
    out = []
    for entry in response:
        if len(entry) < 2 or not isinstance(entry[1], dict) or "Lines" not in entry[1]:
            out.append(entry)
            continue
        content = dict(entry[1])
        lines = {}
        for drv, d in content["Lines"].items():
            if isinstance(d, dict) and isinstance(d.get("Sectors"), dict):
                d = dict(d)
                d["Sectors"] = {k: v for k, v in d["Sectors"].items()
                                if k not in INTERIOR_SECTOR_KEYS}
            lines[drv] = d
        content["Lines"] = lines
        out.append([entry[0], content])
    return out


def line_only_lap_boundaries(year: int, event: str, session: str, *, cache_dir,
                             offline: bool) -> pd.DataFrame:
    """Lap boundaries derived by FastF1's own parser from a TimingData stream without interior
    sector messages: per (driver, lap_number) LapStartTime and Time in seconds, plus LapTime.

    The raw stream is read through FastF1's HTTP cache; FastF1's lap-level post-processing
    (core.Session laps construction) is unchanged. Only this table is returned; the session
    object is discarded. Callers must have passed the access guard for this session."""
    import fastf1
    import fastf1._api as api

    fastf1.Cache.configure(cache_dir=str(cache_dir))
    if offline:
        fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(year, event, session)
    resp = api.fetch_page(s.api_path, "timing_data")
    if not isinstance(resp, list):
        raise RuntimeError("raw TimingData stream unavailable")
    stripped = strip_interior_sector_messages(resp)
    original = api._extended_timing_data
    unwrapped = getattr(original, "__wrapped__")        # parser without FastF1's pickle cache

    def patched(path, response=None, livedata=None):    # noqa: ARG001 - signature as FastF1's
        return unwrapped(path, response=stripped)

    api._extended_timing_data = patched
    try:
        s.load(laps=True, telemetry=False, weather=False, messages=False)
    finally:
        api._extended_timing_data = original
    laps = s.laps
    return pd.DataFrame(dict(driver=laps["Driver"].astype(str).to_numpy(),
                             lap_number=laps["LapNumber"].astype(int).to_numpy(),
                             lap_start_lo=[_td(x) for x in laps["LapStartTime"]],
                             time_lo=[_td(x) for x in laps["Time"]],
                             lap_time_lo=[_td(x) for x in laps["LapTime"]],
                             s1st_lo=[_td(x) for x in laps["Sector1SessionTime"]],
                             s2st_lo=[_td(x) for x in laps["Sector2SessionTime"]]))


def _clock_s(ts: str) -> float:
    """'HH:MM:SS.fff' stream timestamp -> seconds."""
    h, m, s = ts.split(":")
    return 3600 * int(h) + 60 * int(m) + float(s)


def _clock_str(x: float) -> str:
    x = round(x, 3)
    return f"{int(x // 3600):02d}:{int(x % 3600 // 60):02d}:{x % 60:06.3f}"


def _value_s(v: str) -> float:
    """Sector value 'SS.fff' or 'M:SS.fff' -> seconds."""
    if ":" in v:
        m, s = v.split(":")
        return 60 * int(m) + float(s)
    return float(v)


def _value_str(x: float, like: str) -> str:
    x = round(x, 3)
    return f"{int(x // 60)}:{x % 60:06.3f}" if ":" in like else f"{x:.3f}"


def counterfactual_split_stream(response: list, shift_s: float) -> list:
    """Label counterfactual (M06 LC test): every lap's S1 line crossing moved `shift_s` later,
    consistently, in a raw TimingData stream. For each driver, every Sector "0" value becomes
    S1T + shift and its message arrives `shift_s` later (same latency); the next Sector "1"
    value of that driver becomes S2T - shift (its message time unchanged). Finish-line
    messages, lap times and everything else are unchanged. The input is not modified.

    Under FastF1's derivation, lap boundaries must be invariant to this transform if no
    label (S1/S2 split) information reaches them."""
    out, moved, pending = [], [], {}
    for entry in response:
        if len(entry) < 2 or not isinstance(entry[1], dict) or "Lines" not in entry[1]:
            out.append(entry)
            continue
        content = dict(entry[1])
        lines = {}
        for drv, d in content["Lines"].items():
            sec = d.get("Sectors") if isinstance(d, dict) else None
            if isinstance(sec, dict):
                d, sec = dict(d), dict(sec)
                s0 = sec.get("0")
                if isinstance(s0, dict) and s0.get("Value"):
                    s0 = dict(s0)
                    s0["Value"] = _value_str(_value_s(s0["Value"]) + shift_s, s0["Value"])
                    moved.append([_clock_str(_clock_s(entry[0]) + shift_s),
                                  {"Lines": {drv: {"Sectors": {"0": s0}}}}])
                    del sec["0"]
                    pending[drv] = True
                s1 = sec.get("1")
                if isinstance(s1, dict) and s1.get("Value") and pending.get(drv):
                    s1 = dict(s1)
                    s1["Value"] = _value_str(_value_s(s1["Value"]) - shift_s, s1["Value"])
                    sec["1"] = s1
                    pending[drv] = False
                d["Sectors"] = sec
            lines[drv] = d
        content["Lines"] = lines
        out.append([entry[0], content])
    allv = out + moved
    order = sorted(range(len(allv)), key=lambda i: (_clock_s(allv[i][0]), i))
    return [allv[i] for i in order]


def derived_laps(year: int, event: str, session: str, *, transform, cache_dir,
                 offline: bool, messages: bool = True, telemetry: bool = False):
    """FastF1's laps table built from a transformed raw TimingData stream (FastF1's own parser
    and lap post-processing; other feeds unchanged). `transform(stream) -> stream`.
    Callers must have passed the access guard for this session."""
    import fastf1
    import fastf1._api as api

    fastf1.Cache.configure(cache_dir=str(cache_dir))
    if offline:
        fastf1.Cache.offline_mode(True)
    s = fastf1.get_session(year, event, session)
    resp = api.fetch_page(s.api_path, "timing_data")
    if not isinstance(resp, list):
        raise RuntimeError("raw TimingData stream unavailable")
    new = transform(resp)
    original = api._extended_timing_data
    unwrapped = getattr(original, "__wrapped__")

    def patched(path, response=None, livedata=None):    # noqa: ARG001 - FastF1's signature
        return unwrapped(path, response=new)

    api._extended_timing_data = patched
    try:
        s.load(laps=True, telemetry=telemetry, weather=False, messages=messages)
    finally:
        api._extended_timing_data = original
    return s.laps


def lap_context(session) -> pd.DataFrame:
    """Non-timing lap context for covariates (part, compound, tyre life, team)."""
    part = qualifying_part(session)
    rows = []
    for i, lap in session.laps.iterrows():
        rows.append(dict(driver=str(lap["Driver"]), lap_number=int(lap["LapNumber"]),
                         team=str(lap["Team"]), part=part.get(i, "?"),
                         compound=str(lap["Compound"]), lap_time=_td(lap["LapTime"])))
    return pd.DataFrame(rows)


def field_audit(session) -> pd.DataFrame:
    """Stage 0a official-field consistency per lap (all values in seconds)."""
    laps = session.laps.sort_values(["Driver", "LapNumber"])
    rows = []
    for drv, g in laps.groupby("Driver"):
        prev_time, prev_num = np.nan, None
        for _, lap in g.iterrows():
            ls, end = _td(lap["LapStartTime"]), _td(lap["Time"])
            s1t, s2t = _td(lap["Sector1SessionTime"]), _td(lap["Sector2SessionTime"])
            d1, d2, d3 = (_td(lap[c]) for c in ("Sector1Time", "Sector2Time", "Sector3Time"))
            lt = _td(lap["LapTime"])
            num = int(lap["LapNumber"])
            rows.append(dict(
                driver=str(drv), lap_number=num, team=str(lap["Team"]),
                start_vs_prev_end=(ls - prev_time) if prev_num == num - 1 else np.nan,
                s1_dur_resid=(s1t - ls) - d1, s2_dur_resid=(s2t - s1t) - d2,
                s3_dur_resid=(end - s2t) - d3, lap_resid=(end - ls) - lt,
                sum_sectors_resid=(d1 + d2 + d3) - lt,
                is_accurate=bool(lap["IsAccurate"]), pit_out=bool(pd.notna(lap["PitOutTime"])),
                pit_in=bool(pd.notna(lap["PitInTime"])),
                s1_sessiontime_missing=not np.isfinite(s1t),
                s2_sessiontime_missing=not np.isfinite(s2t)))
            prev_time, prev_num = end, num
    return pd.DataFrame(rows)
