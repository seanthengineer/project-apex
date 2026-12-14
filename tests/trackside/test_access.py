"""Trackside opens every Grand Prix qualifying session: no reserved-session gate (R1-R4)."""
# ruff: noqa: E402
import pytest

pytest.importorskip("fastapi")

import fastf1

from apex.comparison import fastf1_adapter as adapter
from apex.trackside import acquire, models as m, openf1, provider as provider_module
from apex.trackside.config import Config
from apex.trackside.jobs import ServiceError
from apex.trackside.provider import Provider
from apex.trackside.storage import Store

RESERVED = [
    (2025, "Italian Grand Prix", "Monza"), (2025, "Hungarian Grand Prix", "Budapest"),
    (2025, "Belgian Grand Prix", "Spa-Francorchamps"), (2025, "Monaco Grand Prix", "Monaco"),
    (2025, "Sao Paulo Grand Prix", "Interlagos"), (2023, "Spanish Grand Prix", "Barcelona"),
    (2019, "Italian Grand Prix", "Monza"),
]


def make_provider(tmp_path):
    config = Config(tmp_path / "store", tmp_path / "inputs", tmp_path / "writes",
                    tmp_path / "fia", last_year=2026)
    return Provider(config, Store(config.storage)), config


@pytest.mark.parametrize("year,event,location", RESERVED)
def test_reserved_and_barcelona_sessions_are_discoverable(tmp_path, year, event, location):
    provider, _ = make_provider(tmp_path)
    item = provider.summary(year, event, 5, location, f"{year}-05-05")
    assert item.availability == "discoverable"
    assert item.modes == ["official", "free"] and item.reasons == []
    provider.summaries[item.session_id] = item
    assert provider.get(item.session_id) is item
    assert provider.catalogue().sessions[0].availability == "discoverable"


def test_the_protection_rule_no_longer_exists():
    assert not hasattr(provider_module, "protected")
    assert not hasattr(openf1, "protected")


def test_stored_restricted_catalogue_records_are_rederived_as_discoverable(tmp_path):
    provider, config = make_provider(tmp_path)
    item = provider.summary(2025, "Italian Grand Prix", 16, "Monza", "2025-09-06")
    stale = item.model_copy(update={
        "availability": "restricted", "modes": [],
        "reasons": [m.Reason(code="protected_session", message="This session is reserved.")]})
    baseline = provider.catalogue().model_copy(update={"sessions": [stale]})
    provider.store.write("catalogue", "schedule", baseline)
    reloaded = Provider(config, Store(config.storage))
    (record,) = reloaded.catalogue().sessions
    assert record.availability == "discoverable"
    assert record.modes == ["official", "free"] and record.reasons == []
    reloaded.get(record.session_id)


def test_restricted_stays_in_the_enum_but_is_never_emitted(tmp_path):
    assert "restricted" in m.SessionSummary.model_fields["availability"].annotation.__args__
    provider, _ = make_provider(tmp_path)
    for year, event, location in RESERVED:
        assert provider.summary(year, event, 1, location, "2025-01-01").availability != "restricted"


class OpenSession:
    """A loaded-session stand-in for fastf1.get_session."""

    def __init__(self, event="Italian Grand Prix", location="Monza", name="Qualifying",
                 laps=3, telemetry=True):
        self.event = {"EventName": event, "Location": location}
        self.name = name
        self._laps = laps
        self.car_data = {"1": object()} if telemetry else {}
        self.pos_data = {"1": object()} if telemetry else {}
        self.loaded = None

    @property
    def laps(self):
        return list(range(self._laps))

    def load(self, **kwargs):
        self.loaded = kwargs


def patch_fastf1(monkeypatch, session):
    calls = []
    monkeypatch.setattr(fastf1, "get_session",
                        lambda year, event, kind: calls.append((year, event, kind)) or session)
    monkeypatch.setattr(fastf1.Cache, "configure", lambda **kwargs: None)
    monkeypatch.setattr(fastf1.Cache, "offline_mode", lambda flag: None)
    return calls


@pytest.mark.parametrize("year,event", [(2025, "Italian Grand Prix"), (2025, "Monaco Grand Prix"),
                                       (2025, "Belgian Grand Prix"), (2023, "Spanish Grand Prix")])
def test_acquire_opens_reserved_circuits_without_the_m06_guard(tmp_path, monkeypatch, year, event):
    session = OpenSession(event=event)
    calls = patch_fastf1(monkeypatch, session)
    opened = acquire.open_session(year, event, cache_dir=tmp_path / "cache", offline=True)
    assert opened is session and calls == [(year, event, "Q")]
    assert session.loaded["telemetry"] is True and session.loaded["laps"] is True
    # The research adapter keeps its guard: it must refuse the same circuit.
    with pytest.raises(adapter.ReservedAccessError):
        adapter.open_session(2025, "Italian Grand Prix", cache_dir=tmp_path / "other",
                             offline=True)


def test_acquire_reports_provider_failures_as_unavailable(tmp_path, monkeypatch):
    def broken(*_):
        raise RuntimeError("no schedule")

    monkeypatch.setattr(fastf1, "get_session", broken)
    monkeypatch.setattr(fastf1.Cache, "configure", lambda **kwargs: None)
    monkeypatch.setattr(fastf1.Cache, "offline_mode", lambda flag: None)
    with pytest.raises(adapter.SessionUnavailableError):
        acquire.open_session(2025, "Italian Grand Prix", cache_dir=tmp_path, offline=True)
    patch_fastf1(monkeypatch, OpenSession(laps=0))
    with pytest.raises(adapter.SessionUnavailableError):
        acquire.open_session(2025, "Italian Grand Prix", cache_dir=tmp_path, offline=True)


@pytest.mark.parametrize("session,offline", [
    (OpenSession(event="Belgian Grand Prix"), True),          # another event
    (OpenSession(name="Sprint Qualifying"), True),             # not "Qualifying"
    (OpenSession(telemetry=False), False),                     # online without telemetry
])
def test_identity_checks_are_kept(session, offline):
    meta = {"year": 2025, "event": session.event["EventName"], "location": "Monza", "round": 1}
    with pytest.raises(adapter.SessionUnavailableError):
        acquire.check_identity(session, meta, 2025, "Italian Grand Prix", offline=offline)


def test_identity_accepts_a_matching_offline_session_without_telemetry():
    session = OpenSession(telemetry=False)
    meta = {"year": 2025, "event": "Italian Grand Prix", "location": "Monza", "round": 1}
    acquire.check_identity(session, meta, 2025, "Italian Grand Prix", offline=True)
    with pytest.raises(adapter.SessionUnavailableError):
        acquire.check_identity(session, meta | {"year": 2024}, 2025, "Italian Grand Prix",
                               offline=True)


def test_provider_loads_a_formerly_reserved_session(tmp_path, monkeypatch):
    from conftest import build_session

    provider, config = make_provider(tmp_path)
    item = provider.summary(2025, "Italian Grand Prix", 16, "Monza", "2025-09-06")
    provider.summaries[item.session_id] = item
    session = build_session()
    session.event["EventName"], session.event["Location"] = "Italian Grand Prix", "Monza"
    session.car_data, session.pos_data = {"1": object()}, {"1": object()}
    folder = config.acquisition_cache / session.api_path.removeprefix("/static/").strip("/")
    folder.mkdir(parents=True)
    (folder / "_extended_timing_data.ff1pkl").write_bytes(b"timing")
    (folder / "car_data.ff1pkl").write_bytes(b"car")
    monkeypatch.setattr(acquire, "open_session", lambda *a, **k: session)
    loaded = provider.load(item.session_id, lambda *_: None)
    assert loaded.summary.availability == "ready"
    assert loaded.summary.circuit_label == "Monza"


def test_openf1_keeps_its_identity_check_but_not_a_reserved_check(monkeypatch):
    item = provider_module.Provider.summary(2025, "Italian Grand Prix", 16, "Monza",
                                            "2025-09-06T13:00:00+00:00")
    source = {"session_key": 9, "location": "Monza", "circuit_key": 1,
              "date_start": "2025-09-06T13:00:00+00:00"}
    served = []

    def fake(endpoint, params):
        served.append(endpoint)
        if endpoint == "sessions":
            return [source]
        return [{"row": 1}]

    monkeypatch.setattr(openf1, "request", fake)
    data = openf1.OpenF1._fetch_timing(item, lambda *_: None)
    assert data["session"] == source
    assert {"drivers", "laps", "race_control", "session_result"} <= set(served)
    monkeypatch.setattr(openf1, "request", lambda endpoint, params: [])
    with pytest.raises(ServiceError) as error:
        openf1.OpenF1._fetch_timing(item, lambda *_: None)
    assert error.value.detail.code == "historical_identity_unverified"
