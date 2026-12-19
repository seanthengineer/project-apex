"""The vectorised archive decoder returns exactly what the per-element reference returns."""
from __future__ import annotations

import json
import math
import os
import random
import struct
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from apex.trackside import tracinginsights as ti


# ----------------------------------------------------------- the bee5d3e reference, verbatim
def ref_missing(value) -> bool:
    return value is None or value == "None" or (isinstance(value, float) and np.isnan(value))


def ref_values(items, kind: type = float) -> list:
    return [(np.nan if kind is float else None) if ref_missing(v) else kind(v) for v in items]


def ref_finite(value) -> bool:
    try:
        return not ref_missing(value) and math.isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def ref_complete(tel) -> bool:
    if not isinstance(tel, dict):
        return False
    channels = [tel.get(key) for key in ti.CAR_CHANNELS]
    if not all(isinstance(values, list) for values in channels):
        return False
    n = len(tel["time"])
    return n > 0 and all(len(values) == n and all(ref_finite(v) for v in values)
                         for values in channels)


# ----------------------------------------------------------------------------- helpers
def bits(value):
    if isinstance(value, float):
        return ("f", struct.pack("<d", value))
    return (type(value).__name__, value)


def outcome(fn, *args):
    try:
        result = fn(*args)
    except Exception as exc:              # the exception type is part of the contract
        return ("raises", type(exc))
    if isinstance(result, list):
        return ("list", [bits(v) for v in result])
    return ("value", type(result), result)


NEG_NAN = struct.unpack("<d", struct.pack("<Q", 0xFFF8000000000000))[0]
SCALARS = [0, 1, -7, 312, 2**53 - 1, 2**53, -(2**53), 2**53 + 1, -(2**53) - 1, 2**63, 2**63 + 1,
           10**400, 0.0, -0.0, 1.5, -273.15, 1e308, 5e-324, float("inf"), float("-inf"),
           float("nan"), NEG_NAN, True, False, None, "None", "1.5", " 2 ", "1_000", "nan", "x",
           "", [1.0], [], {"a": 1}]
NUMERIC = [0, 1, -7, 312, 4095, 0.0, -0.0, 1.5, 98.25, -1e-9, 1e300]


def random_lists(seed=20261219, count=20000):
    rng = random.Random(seed)
    for _ in range(count):
        n = rng.choice([0, 1, 2, 5, 40])
        if rng.random() < 0.6:              # mostly numeric, as real lap files are
            items = [rng.choice(NUMERIC) for _ in range(n)]
            if items and rng.random() < 0.5:
                items[rng.randrange(n)] = rng.choice(SCALARS)
        else:
            items = [rng.choice(SCALARS) for _ in range(n)]
        yield items


@pytest.fixture(autouse=True)
def _counter():
    ti._FAST_PATH_CALLS = 0
    yield


# ------------------------------------------------------------------------------- tests
def test_values_match_the_reference_for_json_values():
    for items in random_lists():
        for kind in (float, str):
            assert outcome(ti._values, items, kind) == outcome(ref_values, items, kind), items
    assert ti._FAST_PATH_CALLS > 1000          # reached: the fast path did most of the work


def test_values_match_the_reference_after_a_json_round_trip():
    for items in random_lists(seed=7, count=3000):
        try:
            text = json.dumps(items)
        except (ValueError, TypeError):
            continue
        parsed = json.loads(text)
        assert outcome(ti._values, parsed) == outcome(ref_values, parsed), parsed


def _tel(rng, n):
    return {key: [rng.choice(NUMERIC) for _ in range(n)] for key in ti.CAR_CHANNELS}


def test_complete_matches_the_reference():
    rng = random.Random(3)
    cases = [None, [], {}, "x", {"time": []}]
    for _ in range(4000):
        n = rng.choice([0, 1, 3, 30])
        tel = _tel(rng, n)
        roll = rng.random()
        key = rng.choice(ti.CAR_CHANNELS)
        if roll < 0.2 and n:
            tel[key][rng.randrange(n)] = rng.choice(SCALARS)
        elif roll < 0.3:
            tel[key] = tel[key][:-1]                   # ragged
        elif roll < 0.35:
            del tel[key]
        elif roll < 0.4:
            tel[key] = "not a list"
        cases.append(tel)
    for tel in cases:
        assert outcome(ti.complete, tel) == outcome(ref_complete, tel), tel
    assert ti._FAST_PATH_CALLS > 1000


def test_complete_returns_a_python_bool():
    tel = {key: [1.0, 2.0] for key in ti.CAR_CHANNELS}
    assert type(ti.complete(tel)) is bool and ti.complete(tel) is True
    assert ti._FAST_PATH_CALLS > 0


@pytest.mark.parametrize("items", [[2**53 + 1], [1, 2**63 + 1], [10**400], [0.5, -(2**53) - 1],
                                   [2**53], [1.5, 2**53]])
def test_large_integers_take_the_fallback(items):
    assert outcome(ti._values, items) == outcome(ref_values, items)
    assert outcome(ti.complete, {key: items for key in ti.CAR_CHANNELS}) \
        == outcome(ref_complete, {key: items for key in ti.CAR_CHANNELS})
    assert ti._FAST_PATH_CALLS == 0


@pytest.mark.parametrize("items", [[[1.0]], [True, 1.0], [False], [None, 1.0], ["1.5"]])
def test_nested_lists_bools_and_strings_take_the_fallback(items):
    assert outcome(ti._values, items) == outcome(ref_values, items)
    assert ti._FAST_PATH_CALLS == 0


def test_nan_is_canonicalised():
    result = ti._values([1.0, NEG_NAN, float("nan")])
    assert ti._FAST_PATH_CALLS == 1                    # reached: numeric input, fast path
    assert [bits(v) for v in result] == [bits(v) for v in ref_values([1.0, NEG_NAN, float("nan")])]
    assert struct.pack("<d", result[1]) == struct.pack("<d", np.nan)


def test_signed_zero_and_infinities_survive():
    items = [-0.0, float("inf"), float("-inf"), 0]
    assert [bits(v) for v in ti._values(items)] == [bits(v) for v in ref_values(items)]
    assert ti._FAST_PATH_CALLS == 1


def test_lap_samples_match_the_reference_channels():
    rng = random.Random(11)
    tel = _tel(rng, 50)
    tel["time"] = sorted(rng.uniform(0, 90) for _ in range(50))
    frame = ti.lap_samples(tel, pd.Timedelta(seconds=10), pd.Timestamp("2025-01-01", tz="UTC"))
    for column, key in (("RPM", "rpm"), ("Speed", "speed"), ("X", "x"), ("Z", "z")):
        expected = np.asarray(ref_values(tel[key]), dtype=float)
        assert frame[column].to_numpy().tobytes() == expected.tobytes()
    assert (frame["Brake"].to_numpy() == (np.asarray(ref_values(tel["brake"]), dtype=float) > 0)).all()


RECORDED = os.environ.get("APEX_BENCH_MIRROR")


@pytest.mark.skipif(not RECORDED, reason="no recorded archive mirror (APEX_BENCH_MIRROR)")
def test_recorded_lap_files_decode_identically():
    import gzip

    files = sorted(Path(RECORDED).rglob("*_tel.json*"))
    assert files
    for path in files:
        raw = path.read_bytes()
        body = gzip.decompress(raw) if path.suffix == ".gz" else raw
        data = json.loads(body)
        tel = data.get("tel", data) if isinstance(data, dict) else data
        assert outcome(ti.complete, tel) == outcome(ref_complete, tel), path
        if isinstance(tel, dict):
            for key in ti.CAR_CHANNELS:
                if isinstance(tel.get(key), list):
                    assert outcome(ti._values, tel[key]) == outcome(ref_values, tel[key]), path
