"""The session clock is computed once per live session and never keeps a session alive."""
from __future__ import annotations

import dataclasses
import gc
import threading
import weakref

import pandas as pd
import pytest

from apex.qualifying import fastf1_adapter as qfa


class _Session:
    """Identity-hashed like fastf1.core.Session and tracinginsights.Session."""

    def __init__(self):
        self.session_status = pd.DataFrame({"Time": pd.to_timedelta([0], unit="s"),
                                            "Status": ["Started"]})
        self.cycle = self                     # archive sessions are cyclic


@dataclasses.dataclass
class _Unhashable:                            # like openf1.Historical: __hash__ is None
    session_status: pd.DataFrame
    tag: int = 0


class _Slotted:                               # cannot be weakly referenced
    __slots__ = ("session_status",)

    def __init__(self):
        self.session_status = _Session().session_status


@pytest.fixture
def counted(monkeypatch):
    calls = []

    def estimate(status, messages):
        calls.append(len(status))
        return {"origin_utc": pd.Timestamp("2025-01-01", tz="UTC"), "n_pairs": 1, "spread_s": 0.0}

    monkeypatch.setattr(qfa, "estimate_session_clock", estimate)
    monkeypatch.setattr(qfa, "race_control_frame", lambda s: pd.DataFrame())
    qfa.session_clock.cache_clear()
    yield calls
    qfa.session_clock.cache_clear()


def test_cached_for_the_session_lifetime(counted, monkeypatch):
    s = _Session()
    first = qfa.session_clock(s)
    monkeypatch.setattr(qfa, "race_control_frame", lambda s: (_ for _ in ()).throw(AssertionError))
    assert qfa.session_clock(s) is first
    assert counted == [1]


def test_does_not_keep_the_session_alive(counted):
    s = _Session()
    qfa.session_clock(s)
    assert counted == [1]                     # reached: the clock was computed and cached
    ref = weakref.ref(s)
    del s
    gc.collect()
    assert ref() is None


def test_distinct_sessions_do_not_share_a_clock(counted):
    a, b = _Session(), _Session()
    qfa.session_clock(a)
    qfa.session_clock(b)
    assert counted == [1, 1]
    for _ in range(50):                       # a new object may reuse a dead object's id
        dead = _Session()
        qfa.session_clock(dead)
        del dead
        gc.collect()
        qfa.session_clock(_Session())
    assert len(counted) == 2 + 100


def test_unhashable_weakrefable_session_is_cached(counted):
    s = _Unhashable(_Session().session_status)
    with pytest.raises(TypeError):
        hash(s)
    first = qfa.session_clock(s)
    assert qfa.session_clock(s) is first
    assert counted == [1]


def test_non_weakrefable_input_is_computed_each_time(counted):
    s = _Slotted()
    qfa.session_clock(s)
    qfa.session_clock(s)
    assert counted == [1, 1]


def test_errors_are_not_cached(counted, monkeypatch):
    s = _Session()
    monkeypatch.setattr(qfa, "race_control_frame", lambda s: (_ for _ in ()).throw(ValueError("x")))
    with pytest.raises(ValueError):
        qfa.session_clock(s)
    monkeypatch.setattr(qfa, "race_control_frame", lambda s: pd.DataFrame())
    qfa.session_clock(s)
    assert counted == [1]


class _CollectingDict(dict):
    """Runs a garbage collection inside the cache's critical section, as automatic GC may."""

    def get(self, *args):
        gc.collect()
        return super().get(*args)


def test_collection_inside_the_cache_does_not_deadlock(counted):
    """A cyclic session freed by GC while the cache holds its lock runs its weakref callback
    on that same thread; the callback must never wait for the cache's lock."""
    done = threading.Event()
    cache = qfa.session_clock
    seen = {}

    def run():
        dying = _Session()                    # cyclic: freed only by a collection
        cache(dying)
        ref = weakref.ref(dying)
        gc.disable()
        try:
            del dying
            seen["pending"] = ref() is not None
            cache._entries = _CollectingDict(cache._entries)
            cache(_Session())                 # collects `dying` while holding the lock
            seen["collected"] = ref() is None
        finally:
            gc.enable()
        done.set()

    threading.Thread(target=run, daemon=True).start()
    finished = done.wait(20)
    if not finished:
        cache._lock = threading.Lock()        # free the teardown from the stuck thread
    cache._entries = dict(cache._entries)
    assert finished, "session_clock deadlocked in a weakref callback"
    assert seen == {"pending": True, "collected": True}   # reached: collected under the lock
    cache(_Session())                         # the dead entry is purged without error
