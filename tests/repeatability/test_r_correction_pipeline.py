"""M05 correction pipeline (26 Nov 2026): cleaning before registration (F1), one quality
mask (F3), anchored station perturbations (F5) and explicit unsupported states (F7)."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "corners"))
from csynth import hand_lap  # noqa: E402

from apex.corners.gaps import removed_between  # noqa: E402


def _module(name):
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.path.remove(str(ROOT / "scripts"))


A = _module("m05_analysis")


def frozen_lap():
    # a 2-sample freeze (309, 309 with identical RPM and gear) then a jump
    t = np.arange(9) * 0.25
    v = np.array([300, 303, 306, 309, 309, 315, 318, 320, 322], float)
    tel, x = hand_lap(t, v, np.full(9, 100.0), np.zeros(9, bool))
    rpm = np.array([10500, 10600, 10700, 10799, 10799, 10950, 11000, 11050, 11100], float)
    from dataclasses import replace
    return replace(tel, rpm=rpm), x


def test_cleaning_happens_before_registration_and_records_the_gap():
    tel, _ = frozen_lap()
    clean, masks, audit = A.clean_laps({("RUS", 1): tel})
    c, m = clean[("RUS", 1)], masks[("RUS", 1)]
    assert m.tolist() == [False, False, False, True, True, True, False, False, False]
    # the registration input is the cleaned lap: the frozen speeds are not in it
    assert 309.0 not in c.speed_kmh.tolist()
    assert removed_between(c).tolist() == [False, False, True, False, False]
    assert audit.second_pass.iloc[0] == 0


def _second_pass_lap():
    # samples a, b, c are identical (speed, RPM, gear) but separated in the feed by frozen
    # frames (F F + the sample after): the first pass removes the frames, which makes a, b, c
    # adjacent; the M04 stale rule then flags b and c on the cleaned lap (second pass)
    v = [300, 301, 312, 312, 315, 301, 322, 322, 326, 301, 330, 334, 338, 342]
    rpm = [9000, 9100, 9500, 9500, 9600, 9100, 9800, 9800, 9900, 9100, 10000, 10100,
           10200, 10300]
    t = np.arange(len(v)) * 0.25
    tel, _ = hand_lap(t, np.asarray(v, float), np.full(len(v), 100.0), np.zeros(len(v), bool))
    from dataclasses import replace
    return replace(tel, rpm=np.asarray(rpm, float))


def test_second_pass_flags_are_folded_into_one_mask():
    from apex.corners.telemetry import suspect_samples, unreliable_samples
    tel = _second_pass_lap()
    first = unreliable_samples(tel)
    assert first.tolist()[:10] == [False, False, True, True, True, False, True, True, True,
                                   False]
    clean, masks, audit = A.clean_laps({("RUS", 2): tel})
    assert audit.second_pass.iloc[0] == 2 and audit.extra_passes.iloc[0] >= 1
    assert masks[("RUS", 2)][[5, 9]].all()               # b and c joined the mask
    assert not suspect_samples(clean[("RUS", 2)]).any()  # no NaN speed left inside
    assert audit.removed.iloc[0] == int(masks[("RUS", 2)].sum())


def test_a_lap_with_almost_everything_removed_is_reported_not_crashed():
    t = np.arange(12) * 0.25
    tel, _ = hand_lap(t, np.full(12, 250.0), np.full(12, 100.0), np.zeros(12, bool))
    from dataclasses import replace
    tel = replace(tel, rpm=np.full(12, 10000.0))       # one long freeze
    clean, masks, audit = A.clean_laps({("RUS", 3): tel})
    assert ("RUS", 3) not in clean
    assert not audit.usable.iloc[0] and audit.status.iloc[0].startswith("unusable")


def test_registration_receives_the_cleaned_laps(monkeypatch):
    seen = {}

    def fake_register_all(tel, ref, lines, methods, cfg):
        seen["speeds"] = tel.speed_kmh.tolist()
        seen["removed"] = tel.meta.get("removed_car_t")

        class Tr:
            t = np.array([0.0, 100.0])
            sigma = np.array([0.0, 1000.0])
        return {m: Tr() for m in methods}

    monkeypatch.setattr(A, "register_all", fake_register_all)
    monkeypatch.setattr(A, "car_stations", lambda tr, tel, lag=0.0: np.zeros(len(tel.car_t)))
    tel, _ = frozen_lap()

    class Circ:
        ref = lines = None
    tels, masks, removal, keys, tracks, stations = A.clean_and_register(
        {("RUS", 1): tel}, Circ, [("RUS", 1)])
    assert 309.0 not in seen["speeds"] and len(seen["removed"]) == 3
    assert keys == [("RUS", 1)]


def test_tent_perturbation_is_zero_at_the_anchored_lines():
    class Lines:
        s1, s2, length = 2000.0, 4000.0, 6000.0
    st = {("LEC", 1): {"D": np.array([0.0, 1000.0, 2000.0, 3000.0, 4000.0, 5000.0])},
          ("RUS", 1): {"D": np.array([1000.0])}}
    keys = list(st)
    p = A.perturbed(st, keys, "LEC", 5.0, "tent", Lines, Lines.length)
    assert p[("LEC", 1)]["D"].tolist() == [0.0, 1005.0, 2000.0, 3005.0, 4000.0, 5005.0]
    assert p[("RUS", 1)]["D"].tolist() == [1000.0]          # the other driver is untouched
    c = A.perturbed(st, keys, "LEC", -3.0, "const", Lines, Lines.length)
    assert np.allclose(c[("LEC", 1)]["D"] - st[("LEC", 1)]["D"], -3.0)


def test_interval_speed_spans_the_band_and_refuses_unsupported_times():
    t = np.arange(9) * 0.25
    v = np.array([100, 110, 120, 130, 140, 150, 160, 170, 180], float)
    tel, x = hand_lap(t, v, np.full(9, 100.0), np.zeros(9, bool))
    st = np.arange(9) * 10.0
    lo, hi = A.interval_speed(tel, st, np.zeros(9), 25.0)
    assert lo == pytest.approx(125.0) and hi == pytest.approx(125.0)
    lo, hi = A.interval_speed(tel, st, np.full(9, 10.0), 40.0)
    assert lo == pytest.approx(130.0, abs=0.2) and hi == pytest.approx(150.0, abs=0.2)
    from apex.corners.telemetry import drop_samples
    m = np.zeros(9, bool)
    m[4] = True
    c = drop_samples(tel, m)
    lo, hi = A.interval_speed(c, st[~m], np.zeros(8), 40.0)
    assert np.isnan(lo) and np.isnan(hi)                  # 40 m lies in the removed frame


def test_strict_judgement_marks_missing_methods_and_unsupported_exits():
    rows, ds = [], []
    for drv, base in (("RUS", 10.0), ("LEC", 0.0)):
        for lap in range(3):
            for m in ("B", "C", "D", "E-path"):
                r = dict(driver=drv, lap_number=lap, method=m, zone_id=1, segment="Q1")
                for col in list(A.STATION_DESC.values()) + list(A.VALUE_DESC.values()):
                    for c in col:
                        if c:
                            r[c] = np.nan
                r["min_speed_kmh"] = base + lap
                if m == "E-path" and drv == "RUS" and lap > 0:
                    r["min_speed_kmh"] = np.nan                 # one method unsupported
                rows.append(r)
                for d in (0.0, 50.0):
                    ds.append(dict(driver=drv, lap_number=lap, method=m, zone_id=1,
                                   d_m=d, summary_station=True,
                                   speed_kmh=np.nan if d == 0.0 else base + lap))

    class Z:
        zone_id, name = 1, "TX"
    ct, ver, dct, dver, prof = A.judge(pd.DataFrame(rows), pd.DataFrame(ds), [Z])
    vm = ver[ver.descriptor == "min_speed_kmh"].iloc[0]
    assert vm.verdict == "unsupported"
    assert prof.classification.iloc[0] == "exit-unsupported"
    _, ver2, _, _, prof2 = A.judge(pd.DataFrame(rows), pd.DataFrame(ds), [Z], strict=False)
    assert ver2[ver2.descriptor == "min_speed_kmh"].verdict.iloc[0] == "overlapping"
    # the published rule read the unsupported exit as "not separated" (0), so a profile
    # with no exit evidence was classed as emerging (the F7 conflation)
    assert prof2.classification.iloc[0] == "emerges"
