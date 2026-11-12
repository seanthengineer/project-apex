"""Synthetic qualifying fixtures (no network, no FastF1). Imported by test_q_*.py."""

from __future__ import annotations

import pandas as pd

T0 = pd.Timestamp("2030-06-01 14:00:00", tz="UTC")


def knockout_table(q1: dict, q2: dict, q3: dict, adv=(16, 10), positions: dict | None = None,
                   set_utc: dict | None = None) -> pd.DataFrame:
    """Classification from per-segment times {code: ms or None}.

    Official positions follow the knockout rule unless given explicitly: Q3 participants by Q3
    time (untimed last), then Q2-eliminated by Q2 time, then Q1-eliminated by Q1 time.
    Participation is implied by dict membership.
    """
    codes = list(q1)
    if positions is None:
        def order(times, members):
            timed = sorted((m for m in members if times.get(m) is not None),
                           key=lambda m: times[m])
            return timed + [m for m in members if times.get(m) is None]
        q3_order = order(q3, list(q3))
        q2_elim = [m for m in order(q2, list(q2)) if m not in q3]
        q1_elim = [m for m in order(q1, codes) if m not in q2]
        positions = {c: i + 1 for i, c in enumerate(q3_order + q2_elim + q1_elim)}
    rows = []
    for i, c in enumerate(codes):
        row = {"driver": c, "driver_number": str(i + 1), "team": f"T{i // 2}",
               "position": positions.get(c), "Q1_ms": q1.get(c), "Q2_ms": q2.get(c),
               "Q3_ms": q3.get(c)}
        for seg in ("Q1", "Q2", "Q3"):
            if set_utc is not None:
                row[f"{seg}_set_utc"] = set_utc.get((seg, c), pd.NaT)
        rows.append(row)
    return pd.DataFrame(rows)


def field(n=22, adv=(16, 10)):
    """A clean n-driver session: D01 fastest everywhere, 50 ms steps, distinct per segment."""
    codes = [f"D{i:02d}" for i in range(1, n + 1)]
    q1 = {c: 90_000 + 50 * i for i, c in enumerate(codes)}
    q2 = {c: 89_500 + 40 * i for i, c in enumerate(codes[: adv[0]])}
    q3 = {c: 89_000 + 30 * i for i, c in enumerate(codes[: adv[1]])}
    return q1, q2, q3


def lap_rows(driver_number: str, driver: str, segment: str, times_ms, start: pd.Timestamp,
             first_lap: int = 1, **flags) -> list[dict]:
    """Consecutive laps (None = untimed lap of 120 s) starting at `start`."""
    rows, t = [], start
    for k, ms in enumerate(times_ms):
        dur = pd.Timedelta(ms if ms is not None else 120_000, unit="ms")
        rows.append({"driver": driver, "driver_number": driver_number,
                     "lap_number": first_lap + k, "lap_time_ms": ms, "start_utc": t,
                     "end_utc": t + dur, "provider_deleted": False,
                     "provider_deleted_reason": "", "is_accurate": True, "track_status": "1",
                     "compound": "SOFT", "tyre_life": float(k + 1), "pit_in": False,
                     "pit_out": False, "segment": segment, **flags})
        t = t + dur
    return rows


def lap_frame(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    df["lap_time_ms"] = pd.array(df["lap_time_ms"], dtype="Int64")
    df["start_utc"] = pd.to_datetime(df["start_utc"], utc=True)
    df["end_utc"] = pd.to_datetime(df["end_utc"], utc=True)
    return df


def empty_matches() -> pd.DataFrame:
    return pd.DataFrame(columns=["message_utc", "driver_number", "action", "reason",
                                 "lap_number"])

