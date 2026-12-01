"""Regression tests for the third (closure) review of M08A, written before the fixes:
items 2, 5, 18, 24, 25, 28 and 29."""

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import pytest

from apex.integrity import foldcache as fc

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


# item 24: no write before the lock; contention between live processes times out
def test_the_lock_needs_no_pre_lock_write(tmp_path, monkeypatch):
    final = tmp_path / "T"
    final.mkdir()
    writes = []
    real = fc.os.write
    monkeypatch.setattr(fc.os, "write", lambda fd, b: writes.append(b) or real(fd, b))
    with fc._locked(final, timeout_s=5):
        pass
    assert writes == []


def test_a_live_holder_in_another_process_makes_a_waiter_time_out(tmp_path):
    final = tmp_path / "T"
    final.mkdir()
    code = ("import sys, time; sys.path.insert(0, r'%s'); "
            "from apex.integrity import foldcache as fc; "
            "cm = fc._locked(__import__('pathlib').Path(r'%s')); cm.__enter__(); "
            "print('held', flush=True); time.sleep(30)") % (str(ROOT / "src"), str(final))
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    try:
        assert p.stdout.readline().strip() == "held"
        t0 = time.monotonic()
        with pytest.raises(TimeoutError):
            with fc._locked(final, timeout_s=0.5):
                pass
        assert time.monotonic() - t0 < 5
    finally:
        p.kill()
        p.wait()


# items 5 and 18: the real frozen copy loop finds nothing; no legacy fold is ever seeded
def test_the_real_frozen_runner_sees_only_seeded_files_at_preparation(tmp_path, monkeypatch):
    common = pytest.importorskip("m08a_r0_common")
    m06 = tmp_path / "m06" / "2020_Russian_Grand_Prix_Q"
    m06.mkdir(parents=True)
    (m06 / "folds_decoy.pkl").write_bytes(b"unchecked M06 cache file")
    seen = {}

    def fake_prepare(year, event, session, *, online=False, out_root=None):
        seen["files"] = sorted(p.name for p in Path(out_root).rglob("folds_*.pkl"))
        raise RuntimeError("stop after preparation")
    monkeypatch.setattr(common.tc, "prepare", fake_prepare)
    with pytest.raises(RuntimeError, match="stop after preparation"):
        common.run(["2020", "Russian Grand Prix", "--modes", "identity"], tmp_path / "gen",
                   lambda tag: [m06.parent / tag])
    assert seen["files"] == []                 # neither the copy loop nor the seed took it


# item 25: the reserve evaluator
ra = pytest.importorskip("m08a_reserve_analyse")
TAG = ra.RESERVE_TAG
METHODS = ("K0", "D", "K0-LO", "D-LO", "K0-scr", "D-scr")


def bundle(root, *, n=20, cohort_csv_n=None, done_cohort=None, gates_passed=True,
           manifest_gates_passed=True, run_id="r1", garbage_marker=False):
    d = root / TAG
    d.mkdir(parents=True)
    rows = [dict(driver="X", lap_number=k + 2, mask="sf", method=m, team="T", e_dur=1.0,
                 q_s1=60.0, q_s2=60.0, fail="") for k in range(n) for m in METHODS]
    pd.DataFrame(rows).to_csv(d / "scores.csv", index=False)
    m = cohort_csv_n if cohort_csv_n is not None else n
    pd.DataFrame(dict(driver=["X"] * m, lap_number=[k + 2 for k in range(m)],
                      cohort=[True] * m)).to_csv(d / "cohort.csv", index=False)
    (d / "gates.json").write_text(json.dumps(dict(passed=gates_passed)))
    (d / "m08_manifest.json").write_text(json.dumps(dict(
        session=TAG, runner="m08a_prospective (staged fold namespace)", cohort=n,
        gates=dict(passed=manifest_gates_passed))))
    files = {f: hashlib.sha256((d / f).read_bytes()).hexdigest()
             for f in ("scores.csv", "gates.json", "m08_manifest.json", "cohort.csv")}
    rec = dict(session=TAG, run_id=run_id, cohort=done_cohort if done_cohort else n,
               files=files)
    (d / "run_complete.json").write_text("{trunc" if garbage_marker else json.dumps(rec))
    return d


@pytest.fixture
def ledger_ok(tmp_path, monkeypatch):
    led = tmp_path / "ledger.md"
    led.write_text("| R1 | 2023 Spanish GP Q | rule | development | purpose | downloaded | "
                   "gates passed |\n")
    monkeypatch.setattr(ra, "LEDGER", led)
    return led


def test_a_consistent_bundle_can_be_evaluated(tmp_path, ledger_ok):
    bundle(tmp_path / "r")
    assert ra.evaluate_reserve(tmp_path / "r", TAG)["verdict"] in ("REPLICATED",
                                                                   "NOT REPLICATED")


@pytest.mark.parametrize("kw", [dict(cohort_csv_n=25), dict(done_cohort=40),
                                dict(gates_passed="false"), dict(manifest_gates_passed=False),
                                dict(run_id=""), dict(garbage_marker=True)])
def test_inconsistent_or_malformed_bundles_are_not_evaluable(tmp_path, ledger_ok, kw):
    bundle(tmp_path / "r", **kw)
    assert ra.evaluate_reserve(tmp_path / "r", TAG)["verdict"] == "NOT EVALUABLE"


def test_the_evaluator_itself_checks_the_tag_and_the_acquisition(tmp_path, ledger_ok):
    bundle(tmp_path / "r")
    other = "2024_Spanish_Grand_Prix_Q"
    (tmp_path / "r" / TAG).rename(tmp_path / "r" / other)
    assert ra.evaluate_reserve(tmp_path / "r", other)["verdict"] == "NOT EVALUABLE"
    bundle(tmp_path / "s")
    ledger_ok.write_text("| R1 | 2023 Spanish GP Q | rule | development | purpose | "
                         "**failed** | NOT EVALUABLE |\n")
    assert ra.evaluate_reserve(tmp_path / "s", TAG)["verdict"] == "NOT EVALUABLE"


# item 28: unassessed rows never count; single-session runs are not labelled reserve
def test_unassessed_or_truth_incomplete_rows_are_excluded_from_the_confusion(tmp_path):
    tl = pytest.importorskip("m08a_target_laps")
    base = dict(session="s", flag_anchor=False, flag_kinematic=False, flag_consensus=False,
                flag_lag=False, flagged=False, truth_displaced=False, interior_dev_m=1.0)
    d = pd.DataFrame([dict(base, assessed=True, truth_complete=True),
                      dict(base, assessed=False, truth_complete=False)])
    c = tl.confusion(d)
    row = c[c.diagnostic == "flagged"].iloc[0]
    assert row.laps == 1 and row.true_neg == 1 and row.unassessed == 1


def test_reserve_r0_is_withheld_without_an_exact_identity_control(tmp_path, monkeypatch):
    sup = pytest.importorskip("m08a_r0_supplement")
    monkeypatch.setattr(sup, "RESERVE", tmp_path)
    monkeypatch.setattr(sup, "OUT", tmp_path / "out")
    (tmp_path / "out").mkdir()
    (tmp_path / TAG / "consistent").mkdir(parents=True)
    out = sup.reserve(TAG)
    assert out.get("withheld") and "identity" in out["withheld"]


# item 29: no store reuse for a protected circuit
def test_store_reuse_refuses_protected_circuits(tmp_path):
    tl = pytest.importorskip("m08a_target_laps")
    with pytest.raises(PermissionError):
        tl.load_store(2025, "Italian Grand Prix")


# item 2: the G2 roster is bound to the original cohort keys
def test_g2_keys_must_equal_the_original_cohort(tmp_path):
    g2 = pytest.importorskip("m08a_g2_verify")
    keys = {("X", k) for k in range(80)}
    assert g2.cohort_problems(keys, keys) == []
    shifted = {("X", k) for k in range(1, 81)}
    assert g2.cohort_problems(shifted, keys)
