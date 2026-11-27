"""Frozen M06 decision rules (R-fail, R-adopt, R-mech, circuit weighting) on toy tables."""

import numpy as np
import pandas as pd
import pytest

from apex.validation.stats import (
    apply_rfail,
    circuit_boot_diff,
    circuit_table,
    circuit_weighted,
    r_adopt,
    r_mech_overall,
    r_mech_session,
    session_table,
)


def _long(rows):
    return pd.DataFrame(rows, columns=["circuit", "session", "driver", "lap_number", "method",
                                       "e", "fail"])


def test_rfail_penalty_is_twice_d_max_and_all_fail_laps_removed():
    rows = []
    for lap, (d, k0) in enumerate([(10.0, 5.0), (-20.0, 7.0), (5.0, np.nan)]):
        rows.append(("X", "s", "AAA", lap, "D", d, ""))
        rows.append(("X", "s", "AAA", lap, "K0", k0, "" if np.isfinite(k0) else "R-cross"))
        for m in ("K1b", "K1c", "E-path", "E-dist"):
            rows.append(("X", "s", "AAA", lap, m, 1.0, ""))
    for m in ("D", "K0", "K1b", "K1c", "E-path", "E-dist"):     # lap 9: every method fails
        rows.append(("X", "s", "AAA", 9, m, np.nan, "boom"))
    out, rep = apply_rfail(_long(rows))
    assert rep["laps_removed_all_failed"] == 1 and 9 not in set(out.lap_number)
    k0 = out[(out.method == "K0")].set_index("lap_number").e_scored
    assert k0[2] == pytest.approx(40.0)                       # 2 x max|e_D| = 2 x 20


def test_circuit_weighting_averages_sessions_then_circuits():
    st = pd.DataFrame(dict(circuit=["A", "A", "B"], session=["a1", "a2", "b1"],
                           method="D", rms=[10.0, 30.0, 50.0], n=1, failures=0))
    ct = circuit_table(st)
    assert circuit_weighted(ct)["D"] == pytest.approx((20.0 + 50.0) / 2)


def test_session_table_rms():
    df = _long([("X", "s", "A", i, "D", e, "") for i, e in enumerate([3.0, 4.0])])
    df["failed"], df["e_scored"] = False, df.e
    assert session_table(df).rms.iloc[0] == pytest.approx(np.sqrt(12.5))


@pytest.mark.parametrize("rms,choice,passed", [
    (dict(K0=30.0, K1b=29.5, K1c=40.0, D=40.0), "K0", True),    # K0 within 1 ms of best
    (dict(K0=34.9, K1b=33.4, K1c=49.0, D=42.8), "K1b", True),
    (dict(K0=38.0, K1b=37.5, K1c=37.9, D=40.0), "K0", False),   # gain < 5 ms
])
def test_r_adopt(rms, choice, passed):
    st = pd.DataFrame([dict(method=m, rms=v, failures=0) for m, v in rms.items()])
    r = r_adopt(st)
    assert (r["choice"], r["passed"]) == (choice, passed)


def test_circuit_boot_diff_sign():
    ct = pd.DataFrame(dict(circuit=list("ABCD") * 2, method=["D"] * 4 + ["K0"] * 4,
                           rms=[40, 50, 45, 60, 30, 41, 37, 49.0]))
    r = circuit_boot_diff(ct, "K0")
    assert r["diff"] == pytest.approx(-9.5) and r["hi"] < 0


def test_r_mech_supported_when_tau_explains_errors_and_not_otherwise():
    rng = np.random.default_rng(0)
    rows, rows3 = [], []
    for d in range(10):
        for lap in range(4):
            tau = rng.normal(0, 30)
            for line in ("s1", "s2"):
                rows.append(dict(driver=f"D{d}", lap_number=lap, line=line, tau=tau,
                                 resp=tau + rng.normal(0, 5), comp=rng.normal(0, 2)))
            rows3.append(dict(driver=f"D{d}", lap_number=lap, line="s1", lev=0.5,
                              pred=0.5 * tau, resp=0.5 * tau + rng.normal(0, 3)))
    m1, m3 = pd.DataFrame(rows), pd.DataFrame(rows3)
    assert r_mech_session(m1, m3)["outcome"] == "supported"
    m1n = m1.assign(resp=rng.normal(0, 30, len(m1)))
    assert r_mech_session(m1n, m3)["outcome"] == "not supported"
    assert r_mech_session(m1[m1.driver < "D5"], m3)["outcome"] == "inconclusive"


def test_r_mech_overall():
    assert r_mech_overall(["supported", "supported"]) == "supported"
    assert r_mech_overall(["supported", "not supported"]) == "not supported"
    assert r_mech_overall(["supported", "inconclusive"]) == "inconclusive"
