import os

import pytest
from fastapi.testclient import TestClient

from apex.trackside.api import create_app
from apex.trackside.config import Config
from apex.trackside.service import ROOT


@pytest.fixture
def production(monkeypatch, tmp_path):
    for key, value in {
        "ENV": "production", "REAL_DATA": "1", "ALLOW_ACQUISITION": "1",
        "FASTF1_ONLINE": "0", "STORAGE": str(tmp_path / "state"),
        "INPUT_CACHE": str(tmp_path / "inputs"), "FIA_DIR": str(tmp_path / "fia"),
        "ACCESS_KEY": "a"*64, "ADMIN_KEY": "b"*64,
    }.items():
        monkeypatch.setenv("TRACKSIDE_" + key, value)
    (tmp_path / "inputs").mkdir()
    (tmp_path / "fia").mkdir()


@pytest.mark.parametrize("key,value", [
    ("REAL_DATA", "0"), ("REAL_DATA", "yes"), ("WORKERS", "0"),
    ("JOB_TIMEOUT", "nan"), ("ENV", "prod"), ("STORAGE", "relative"),
    ("ACCESS_KEY", "short"), ("ADMIN_KEY", "a"*64), ("FASTF1_ONLINE", "1"),
    ("TRACINGINSIGHTS_WORKERS", "500"), ("ALLOW_ACQUISITION", ""),
])
def test_fail_closed(production, monkeypatch, key, value):
    monkeypatch.setenv("TRACKSIDE_" + key, value)
    with pytest.raises(ValueError):
        create_app()


def test_boundary(production):
    with TestClient(create_app()) as client:
        assert client.get("/readyz").status_code == 503  # empty catalogue
        assert client.get(ROOT + "/catalog").status_code == 403
        client.headers["x-trackside-key"] = "a"*64
        assert client.get(ROOT + "/catalog").status_code == 200
        assert client.delete(ROOT + "/jobs/shared").status_code == 403
        assert client.post(ROOT + "/catalog/refresh").status_code == 403
        assert client.post(ROOT + "/sessions/s/comparison",
                           content=iter([b"x"*9000]*2)).status_code == 413
        client.headers["x-trackside-admin"] = "b"*64
        assert client.delete(ROOT + "/jobs/missing").status_code == 404


def test_path_collision(production, monkeypatch, tmp_path):
    monkeypatch.setenv("TRACKSIDE_INPUT_CACHE", str(tmp_path))
    with pytest.raises(ValueError):
        Config.from_env()


@pytest.mark.skipif(os.name != "posix", reason="POSIX service directory permissions")
def test_production_rejects_shared_state_directory(production, tmp_path):
    state = tmp_path / "state"
    state.mkdir(mode=0o777)
    state.chmod(0o777)
    with pytest.raises(ValueError, match="mode 0700"):
        Config.from_env()


def test_production_factory_requires_opt_in(monkeypatch):
    from apex.trackside.api import production_app

    monkeypatch.delenv("TRACKSIDE_ENV", raising=False)
    with pytest.raises(ValueError, match="TRACKSIDE_ENV"):
        production_app()


def test_retention_preserves_provider_records_and_unrelated_files(tmp_path):
    from apex.trackside.operations import prune
    from apex.trackside.storage import Store

    store = Store(tmp_path)
    for namespace in ("comparison-final", "series", "tracinginsights-index", "catalogue"):
        store.write(namespace, "test", {"payload": 1})
    other = tmp_path / "series" / "other.json"
    other.write_text("keep")
    interrupted = tmp_path / "series" / "tmpab123_cd.tmp"
    interrupted.write_text("partial")
    prune(tmp_path, limit=1)
    assert store.read("comparison-final", "test") is None
    assert store.read("series", "test") is None
    assert store.read("tracinginsights-index", "test") and store.read("catalogue", "test")
    assert other.read_text() == "keep"
    assert not interrupted.exists()


def test_low_disk_pressure_retires_derived_records(tmp_path, monkeypatch):
    from apex.trackside import operations
    from apex.trackside.storage import Store

    store = Store(tmp_path)
    store.write("series", "test", {})
    store.write("alternate-timing", "test", {})
    monkeypatch.setattr(operations, "has_space", lambda _: False)
    operations.prune(tmp_path)
    assert store.read("series", "test") is None
    assert store.read("alternate-timing", "test") == {}
