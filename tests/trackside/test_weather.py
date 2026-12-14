"""FastF1 weather association, partial-cache supplementation and unavailable-field handling."""
# ruff: noqa: E402
import numpy as np
import pandas as pd
import pytest

pytest.importorskip("fastapi")

from conftest import build_session, td

from apex.trackside import acquire, inventory, models as m, storage
from apex.trackside.config import Config
from apex.trackside.provider import Loaded, Provider
from apex.trackside.science import Prepared
from apex.trackside.storage import Store

SID = "2025_Synthetic_Grand_Prix"


def weather_frame(rows):
    """Build a FastF1-shaped session.weather_data DataFrame from dicts."""
    defaults = {
        "Time": td(0),
        "AirTemp": 21.5,
        "TrackTemp": 34.2,
        "Humidity": 58.0,
        "Pressure": 1013.2,
        "WindSpeed": 2.4,
        "WindDirection": 145,
        "Rainfall": False,
    }
    records = [{**defaults, **row} for row in rows]
    return pd.DataFrame(records)


def prepared_session(session):
    store = Store(Config.from_env().storage)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    return Prepared(Loaded(session, summary, "rev-weather", {}, None), Config.from_env(),
                    lambda *a, **k: None, store)


def test_lap_weather_associates_first_sample_within_lap_else_last_sample_before_end():
    session = build_session(car_samples=True)
    # In build_session:
    # - Q1 out lap (lap 1): [650s, 740s], Q1 flying lap (lap 2): [740s, 830s] (driver 1: 90.0s)
    # - Q2 flying lap (lap 5): [2240s, 2328s]
    # - Q3 flying lap (lap 8): [3440s, 3526s]
    session.weather_data = weather_frame([
        # Unsorted on purpose, plus a NaT timestamp row that must be ignored:
        {"Time": td(3460), "AirTemp": 18.4, "TrackTemp": 27.6, "Humidity": 79.5,
         "Pressure": 1009.8, "WindSpeed": 4.1, "WindDirection": 360, "Rainfall": True},
        {"Time": pd.NaT, "AirTemp": 99.0},
        # Two samples inside Q1 flying lap [740, 830]: first within lap (760s) must win:
        {"Time": td(815), "AirTemp": 99.9, "TrackTemp": 99.9},
        {"Time": td(760), "AirTemp": 22.3, "TrackTemp": 36.1, "Humidity": 54.2,
         "Pressure": 1014.5, "WindSpeed": 1.8, "WindDirection": 0, "Rainfall": False},
        # No sample inside Q2 flying lap [2240, 2328]: last sample <= end (2210s) must win:
        {"Time": td(2210), "AirTemp": 20.1, "TrackTemp": 31.9, "Humidity": 62.0,
         "Pressure": 1012.0, "WindSpeed": 2.9, "WindDirection": 215, "Rainfall": False},
        {"Time": td(2350), "AirTemp": 19.0, "TrackTemp": 29.0},
    ])
    inv = inventory.build(session, SID)
    assert inv.notes == []
    by_id = {lap.lap_id: lap for lap, _ in inventory.lap_models(
        inv, sid=SID, source_ref="ref", research_available=True)}

    # Q1 out lap [650, 740] ends before the earliest weather sample (760s) -> None
    assert by_id[f"{SID}:1:1"].context.weather is None

    # Q1 flying lap [740, 830] -> sample at 760s (including WindDirection == 0)
    q1 = by_id[f"{SID}:1:2"].context.weather
    assert q1 == m.LapWeather(
        air_temp_c=22.3, track_temp_c=36.1, humidity_pct=54.2,
        pressure_mbar=1014.5, wind_speed_ms=1.8, wind_direction_deg=0, rainfall=False)

    # Q2 flying lap [2240, 2328] -> fallback sample at 2210s
    q2 = by_id[f"{SID}:1:5"].context.weather
    assert q2 == m.LapWeather(
        air_temp_c=20.1, track_temp_c=31.9, humidity_pct=62.0,
        pressure_mbar=1012.0, wind_speed_ms=2.9, wind_direction_deg=215, rainfall=False)

    # Q3 flying lap [3440, 3526] -> sample at 3460s (including WindDirection == 360 & Rainfall True)
    q3 = by_id[f"{SID}:1:8"].context.weather
    assert q3 == m.LapWeather(
        air_temp_c=18.4, track_temp_c=27.6, humidity_pct=79.5,
        pressure_mbar=1009.8, wind_speed_ms=4.1, wind_direction_deg=360, rainfall=True)


def test_incomplete_and_startless_laps_associate_weather_from_available_session_timestamps():
    session = build_session(car_samples=True)
    # Make driver 1's Q1 out lap (lap 1, LapStartTime=650s) have Time=NaT (incomplete end;
    # LapClock bounds it by lap 2's LapStartTime=740s).
    session.laps.loc[(session.laps.DriverNumber == "1") & (session.laps.LapNumber == 1),
                     "Time"] = pd.NaT
    # Make driver 2's Q1 flying lap (lap 2, Time=830.1s, LapTime=90.1s) have LapStartTime=NaT.
    session.laps.loc[(session.laps.DriverNumber == "2") & (session.laps.LapNumber == 2),
                     "LapStartTime"] = pd.NaT
    session.weather_data = weather_frame([
        {"Time": td(700), "AirTemp": 24.0, "TrackTemp": 39.0},
        {"Time": td(780), "AirTemp": 23.5, "TrackTemp": 38.2},
    ])
    inv = inventory.build(session, SID)
    by_id = {lap.lap_id: lap for lap, _ in inventory.lap_models(
        inv, sid=SID, source_ref="ref", research_available=True)}
    assert by_id[f"{SID}:1:1"].context.weather.air_temp_c == 24.0
    assert by_id[f"{SID}:2:2"].context.weather.air_temp_c == 23.5


def test_invalid_or_missing_weather_measurements_degrade_per_field_without_inventing_zeros():
    session = build_session()
    # FastF1's parser substitutes 0.0 when a key is missing; Pressure=0.0 and Humidity=0.0 are
    # unphysical sentinels and must become None, while AirTemp=0.0 °C on a valid row is kept.
    # An all-zero FastF1 corrupt-dict row (every channel at conv(0)) must collapse to None.
    session.weather_data = weather_frame([
        {"Time": td(760), "AirTemp": 0.0, "TrackTemp": np.nan, "Humidity": 0.0,
         "Pressure": 0.0, "WindSpeed": -0.5, "WindDirection": 400, "Rainfall": np.nan},
        {"Time": td(2260), "AirTemp": 0.0, "TrackTemp": 0.0, "Humidity": 0.0,
         "Pressure": 0.0, "WindSpeed": 0.0, "WindDirection": 0, "Rainfall": False},
    ])
    inv = inventory.build(session, SID)
    by_id = {lap.lap_id: lap for lap, _ in inventory.lap_models(
        inv, sid=SID, source_ref="ref", research_available=True)}
    partial = by_id[f"{SID}:1:2"].context.weather
    assert partial == m.LapWeather(
        air_temp_c=0.0, track_temp_c=None, humidity_pct=None,
        pressure_mbar=None, wind_speed_ms=None, wind_direction_deg=None, rainfall=None)
    # An all-zero corrupt-row fallback from FastF1 is rejected altogether as None.
    assert by_id[f"{SID}:1:5"].context.weather is None


def test_stale_weather_before_feed_dropout_is_not_carried_forward_across_segments():
    session = build_session(car_samples=True)
    # Last weather sample at 1200s (Q1); Q2 flying lap starts at 2240s (1040s later > 300s cap).
    session.weather_data = weather_frame([
        {"Time": td(1200), "AirTemp": 26.0, "TrackTemp": 42.0, "Rainfall": False},
    ])
    inv = inventory.build(session, SID)
    by_id = {lap.lap_id: lap for lap, _ in inventory.lap_models(
        inv, sid=SID, source_ref="ref", research_available=True)}
    assert by_id[f"{SID}:1:5"].context.weather is None
    assert by_id[f"{SID}:1:8"].context.weather is None


def test_unloaded_weather_leaves_session_ready_and_weather_none(tmp_path):
    class UnloadedWeatherSession:
        @property
        def weather_data(self):
            raise RuntimeError("DataNotLoadedError: weather not loaded")

    session = build_session()
    session.__class__ = type("SessionWithoutWeather", (session.__class__, UnloadedWeatherSession), {})
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    prep = Prepared(Loaded(session, summary, "rev-no-weather", {}, None), config,
                    lambda *a, **k: None, Store(config.storage))
    assert prep.details.session.availability == "ready"
    assert prep.details.session.reasons == []
    assert all(lap.context.weather is None for lap in prep.details.laps)


def test_comparison_roles_preserve_and_swap_distinct_lap_weather(tmp_path):
    session = build_session(car_samples=True)
    session.weather_data = weather_frame([
        {"Time": td(760), "AirTemp": 25.4, "TrackTemp": 41.2, "Rainfall": False},
        {"Time": td(3460), "AirTemp": 19.2, "TrackTemp": 28.5, "Rainfall": True},
    ])
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    summary = m.SessionSummary(session_id=SID, season=2025, event="Synthetic Grand Prix",
                               round=3, circuit_label="Syntheticville", availability="ready",
                               modes=[])
    prep = Prepared(Loaded(session, summary, "rev-cmp", {}, None), config,
                    lambda *a, **k: None, Store(config.storage))
    forward = prep.comparison(m.Selection(mode="free", lap_a=f"{SID}:1:2", lap_b=f"{SID}:2:8"))
    assert forward.roles["A"].context.weather.air_temp_c == 25.4
    assert forward.roles["A"].context.weather.rainfall is False
    assert forward.roles["B"].context.weather.air_temp_c == 19.2
    assert forward.roles["B"].context.weather.rainfall is True

    swapped = prep.comparison(m.Selection(mode="free", lap_a=f"{SID}:2:8", lap_b=f"{SID}:1:2"))
    assert swapped.roles["A"].context.weather.air_temp_c == 19.2
    assert swapped.roles["B"].context.weather.air_temp_c == 25.4


def test_provider_supplements_missing_weather_into_acquisition_cache_without_touching_input_cache(
    tmp_path, monkeypatch
):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", allow_acquisition=False, last_year=2026)
    session = build_session()
    rel = session.api_path.removeprefix("/static/").strip("/")
    input_folder = config.input_cache / rel
    input_folder.mkdir(parents=True)
    (input_folder / "_extended_timing_data.ff1pkl").write_bytes(b"timing")
    (input_folder / "car_data.ff1pkl").write_bytes(b"car")

    provider_offline = Provider(config, Store(config.storage))
    item = provider_offline.summary(2025, "Synthetic Grand Prix", 3, "Syntheticville", "2025-03-15")
    provider_offline.summaries[item.session_id] = item
    provider_offline.source_files[item.session_id] = (config.input_cache, input_folder)

    calls = []
    cache_state = {"dir": config.input_cache, "offline": True}

    def fake_open(*args, **kwargs):
        s = build_session()
        s._weather_data = None

        def load_weather():
            target = cache_state["dir"] / rel / "weather_data.ff1pkl"
            if cache_state["offline"]:
                if target.is_file():
                    s.weather_data = weather_frame([{"Time": td(760), "AirTemp": 21.8}])
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"weather-bytes")
                s.weather_data = weather_frame([{"Time": td(760), "AirTemp": 21.8}])

        s._load_weather_data = load_weather
        return s

    import fastf1
    monkeypatch.setattr(acquire, "open_session", fake_open)
    monkeypatch.setattr(fastf1.Cache, "configure",
                        lambda cache_dir: cache_state.__setitem__("dir", tmp_path.__class__(cache_dir)))
    monkeypatch.setattr(fastf1.Cache, "offline_mode",
                        lambda flag: cache_state.__setitem__("offline", flag))

    # 1. With allow_acquisition=False and no weather_data.ff1pkl anywhere: loads offline cleanly without weather.
    loaded_off = provider_offline.load(item.session_id, lambda *a: calls.append(a))
    assert not acquire.has_weather(loaded_off.session)
    assert not (input_folder / "weather_data.ff1pkl").exists()
    rev_before = loaded_off.revision

    # 2. With allow_acquisition=True: supplements weather_data.ff1pkl into acquisition_cache ONLY.
    config_on = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                       tmp_path / "fia", allow_acquisition=True, last_year=2026)
    provider_online = Provider(config_on, Store(config_on.storage))
    provider_online.summaries[item.session_id] = item
    provider_online.source_files[item.session_id] = (config_on.input_cache, input_folder)

    loaded_on = provider_online.load(item.session_id, lambda *a: calls.append(a))
    assert acquire.has_weather(loaded_on.session)
    assert not (input_folder / "weather_data.ff1pkl").exists()
    assert (config_on.acquisition_cache / rel / "weather_data.ff1pkl").is_file()
    assert loaded_on.revision != rev_before

    # 3. Subsequent offline load reuses the supplemented weather_data.ff1pkl from acquisition_cache.
    loaded_cached = provider_offline.load(item.session_id, lambda *a: None)
    assert acquire.has_weather(loaded_cached.session)
    assert loaded_cached.revision == loaded_on.revision


def test_fingerprint_is_unchanged_when_input_cache_already_has_weather(tmp_path):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    session = build_session()
    rel = session.api_path.removeprefix("/static/").strip("/")
    input_folder = config.input_cache / rel
    input_folder.mkdir(parents=True)
    for name, content in [("_extended_timing_data.ff1pkl", b"t"), ("car_data.ff1pkl", b"c"),
                          ("weather_data.ff1pkl", b"w-primary")]:
        (input_folder / name).write_bytes(content)

    provider = Provider(config, Store(config.storage))
    item = provider.summary(2025, "Synthetic Grand Prix", 3, "Syntheticville", "2025-03-15")
    provider.summaries[item.session_id] = item
    provider.source_files[item.session_id] = (config.input_cache, input_folder)
    baseline = provider.fingerprint(item.session_id)

    # Even if acquisition_cache also has a file at the same relative path, primary wins and fingerprint stays identical.
    dup = config.acquisition_cache / rel / "weather_data.ff1pkl"
    dup.parent.mkdir(parents=True)
    dup.write_bytes(b"w-other")
    assert provider.fingerprint(item.session_id) == baseline
    assert storage.POLICY != "exploratory-1"


def test_service_upgrades_offline_partial_cache_session_with_weather_once_acquisition_is_enabled(
    tmp_path, monkeypatch
):
    from apex.trackside.jobs import ServiceError
    from apex.trackside.service import Service

    session = build_session()
    rel = session.api_path.removeprefix("/static/").strip("/")
    input_folder = tmp_path / "inputs" / rel
    input_folder.mkdir(parents=True)
    (input_folder / "_extended_timing_data.ff1pkl").write_bytes(b"timing")
    (input_folder / "car_data.ff1pkl").write_bytes(b"car")

    cache_state = {"dir": tmp_path / "inputs", "offline": True, "upstream_has_weather": True}

    def fake_open(*args, **kwargs):
        s = build_session()
        s._weather_data = None

        def load_weather():
            target = cache_state["dir"] / rel / "weather_data.ff1pkl"
            if cache_state["offline"]:
                if target.is_file():
                    s.weather_data = weather_frame([{"Time": td(760), "AirTemp": 21.8}])
            elif cache_state["upstream_has_weather"]:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(b"weather-bytes")
                s.weather_data = weather_frame([{"Time": td(760), "AirTemp": 21.8}])

        s._load_weather_data = load_weather
        return s

    import fastf1
    monkeypatch.setattr(acquire, "open_session", fake_open)
    monkeypatch.setattr(fastf1.Cache, "configure",
                        lambda cache_dir: cache_state.__setitem__("dir", tmp_path.__class__(cache_dir)))
    monkeypatch.setattr(fastf1.Cache, "offline_mode",
                        lambda flag: cache_state.__setitem__("offline", flag))

    # Step 1: Prepare offline -> stored in session-details with weather=None.
    cfg_off = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                     tmp_path / "fia", allow_acquisition=False, last_year=2026)
    svc_off = Service(cfg_off)
    item = svc_off.provider.summary(2025, "Synthetic Grand Prix", 3, "Syntheticville", "2025-03-15")
    svc_off.provider.summaries[item.session_id] = item
    svc_off.provider.source_files[item.session_id] = (cfg_off.input_cache, input_folder)
    try:
        svc_off._prepare(item.session_id, lambda *a, **k: None)
        assert all(lap.context.weather is None for lap in svc_off.details(item.session_id).laps)
    finally:
        svc_off.close()

    # Step 2: Reopen SAME storage with allow_acquisition=True -> must not serve stale weather=None!
    cfg_on = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", allow_acquisition=True, last_year=2026)
    svc_on = Service(cfg_on)
    svc_on.provider.summaries[item.session_id] = item
    svc_on.provider.source_files[item.session_id] = (cfg_on.input_cache, input_folder)
    try:
        with pytest.raises(ServiceError) as exc:
            svc_on.details(item.session_id)
        assert exc.value.detail.code == "session_pending"
        svc_on._prepare(item.session_id, lambda *a, **k: None)
        upgraded = svc_on.details(item.session_id)
        q1_fly = next(lap for lap in upgraded.laps if lap.lap_id.endswith(":1:2"))
        assert q1_fly.context.weather is not None and q1_fly.context.weather.air_temp_c == 21.8
    finally:
        svc_on.close()

    # Step 3: If upstream genuinely has no weather data for another partial session, it settles cleanly
    # and persists across process restarts without reverting to 409 session_pending.
    cache_state["upstream_has_weather"] = False
    (cfg_on.acquisition_cache / rel / "weather_data.ff1pkl").unlink()
    svc_none = Service(cfg_on)
    svc_none.provider.summaries[item.session_id] = item
    svc_none.provider.source_files[item.session_id] = (cfg_on.input_cache, input_folder)
    try:
        svc_none._prepare(item.session_id, lambda *a, **k: None)
        settled = svc_none.details(item.session_id)
        assert all(lap.context.weather is None for lap in settled.laps)
    finally:
        svc_none.close()

    svc_restarted = Service(cfg_on)
    svc_restarted.provider.summaries[item.session_id] = item
    svc_restarted.provider.source_files[item.session_id] = (cfg_on.input_cache, input_folder)
    try:
        after_restart = svc_restarted.details(item.session_id)
        assert all(lap.context.weather is None for lap in after_restart.laps)
        assert svc_restarted.provider.catalogue().sessions[0].availability == "ready"
    finally:
        svc_restarted.close()
