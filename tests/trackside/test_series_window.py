"""Elapsed series for laps without a recorded lap end (R10)."""
# ruff: noqa: E402
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi")

from apex.trackside import series


class Lap(dict):
    """A FastF1 lap row; `telemetry` stands in for Lap.get_car_data."""
    telemetry = None

    def get_car_data(self, **_kwargs):
        if self.telemetry is None:
            raise ValueError("Lap.get_car_data needs a lap end")
        return self.telemetry


def sec(value):
    return pd.Timedelta(float(value), unit="s")


def car_frame(start, stop, step=0.25):
    stamps = np.round(np.arange(start, stop + 1e-9, step), 3)
    n = len(stamps)
    return pd.DataFrame({
        # a moving car never repeats speed, rpm and gear exactly (that would be a frozen frame)
        "SessionTime": pd.to_timedelta(stamps, unit="s"), "Speed": 200.0 + 40 * np.sin(stamps / 5),
        "Throttle": np.full(n, 70.0), "Brake": np.zeros(n, dtype=bool),
        "nGear": np.full(n, 6), "RPM": np.full(n, 10500.0), "DRS": np.zeros(n)})


class Session:
    def __init__(self, laps, car):
        self.laps = pd.DataFrame(laps)
        self.car_data = car


def lap_row(number, start, end=None, driver="1"):
    return Lap(DriverNumber=driver, LapNumber=float(number), LapStartTime=sec(start),
               Time=sec(end) if end is not None else pd.NaT)


def session_with(laps, car_stop=400.0, car_start=90.0):
    return Session(laps, {"1": car_frame(car_start, car_stop)})


def test_a_lap_with_an_end_still_uses_the_provider_slice():
    lap = lap_row(3, 100, 190)
    lap.telemetry = car_frame(99.0, 191.0)           # padded like get_car_data(pad=4)
    session = session_with([lap])
    frame = series.from_fastf1(session, lap, 2025)
    assert frame.elapsed_ms.min() >= 0 and frame.elapsed_ms.max() <= 90_000
    assert frame.elapsed_ms.iloc[0] == 0.0 and frame.elapsed_ms.iloc[-1] == 90_000.0


def test_missing_lap_end_uses_the_next_lap_start():
    first, second = lap_row(3, 100), lap_row(4, 172.5, 260)
    frame = series.from_fastf1(session_with([first, second]), first, 2025)
    assert frame.elapsed_ms.max() == pytest.approx(72_500.0)
    assert frame.elapsed_ms.min() == 0.0


def test_the_next_lap_is_the_drivers_own_next_start():
    lap = lap_row(3, 100)
    other = lap_row(4, 130, 200, driver="2")
    mine = lap_row(4, 160, 250)
    session = Session([lap, other, mine], {"1": car_frame(90, 400)})
    frame = series.from_fastf1(session, lap, 2025)
    assert frame.elapsed_ms.max() == pytest.approx(60_000.0)


def test_without_a_next_lap_the_last_car_sample_ends_the_lap():
    lap = lap_row(9, 100)
    frame = series.from_fastf1(session_with([lap], car_stop=160.0), lap, 2025)
    assert frame.elapsed_ms.max() == pytest.approx(60_000.0)


def test_a_derived_end_is_capped_at_300_seconds():
    lap = lap_row(9, 100)
    frame = series.from_fastf1(session_with([lap], car_stop=900.0), lap, 2025)
    assert frame.elapsed_ms.max() == pytest.approx(300_000.0)
    later = lap_row(10, 700, 760)
    frame = series.from_fastf1(session_with([lap, later], car_stop=900.0), lap, 2025)
    assert frame.elapsed_ms.max() == pytest.approx(300_000.0)


def test_laps_without_a_start_or_car_data_have_an_empty_series():
    lap = lap_row(3, 100, 190)
    lap["LapStartTime"] = pd.NaT
    assert series.from_fastf1(session_with([lap]), lap, 2025).empty
    ok = lap_row(3, 100, 190)
    assert series.from_fastf1(Session([ok], {}), ok, 2025).empty
    far = lap_row(4, 5000, None)
    assert series.from_fastf1(session_with([far]), far, 2025).empty


def test_a_failing_provider_slice_falls_back_to_the_session_time_slice():
    lap = lap_row(3, 100, 190)                       # get_car_data raises (telemetry is None)
    frame = series.from_fastf1(session_with([lap]), lap, 2025)
    assert frame.elapsed_ms.min() == 0.0 and frame.elapsed_ms.max() == pytest.approx(90_000.0)
    assert frame.speed_kmh.between(160, 240).all()


def test_removed_samples_are_still_masked_in_the_fallback_slice():
    car = car_frame(90, 400)
    car.loc[car.SessionTime == sec(110.25), "SessionTime"] = sec(110.0)    # duplicate stamp
    lap = lap_row(3, 100)
    frame = series.from_fastf1(Session([lap], {"1": car}), lap, 2025)
    # both rows of the duplicate stamp are removed; one marker row remains as a break
    assert frame.removed.sum() == 1 and (frame.loc[frame.removed, "elapsed_ms"] == 10_000).all()
    frozen = car_frame(90, 400)
    run = (frozen.SessionTime >= sec(120)) & (frozen.SessionTime <= sec(121))
    frozen.loc[run, "Speed"] = 150.0                 # five identical samples, then a jump
    out = series.from_fastf1(Session([lap], {"1": frozen}), lap, 2025)
    hit = out[out.elapsed_ms.between(20_000, 21_000)]
    assert len(hit) == 5 and hit.removed.all()
    assert not out[out.elapsed_ms < 19_000].removed.any()

def test_clock_counts_samples_and_coverage():
    lap = lap_row(3, 100)
    clock = series.LapClock(session_with([lap], car_stop=170.0))
    window = clock.window(lap)
    assert window.basis == "last_sample"
    assert clock.count("1", window) == int((170 - 100) / 0.25) + 1
    assert clock.coverage_ms("1", window) == 70_000
    empty = clock.window(lap_row(4, 5000))
    assert empty is None
    ended = lap_row(5, 100, 140)
    assert clock.window(ended).basis == "lap_time"
    assert clock.coverage_ms("1", clock.window(ended)) == 40_000
    assert clock.count("9", clock.window(ended)) == 0
