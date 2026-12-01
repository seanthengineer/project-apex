"""M08A reserve evaluation (scripts/m08a_reserve_analyse.py): review cycles 1 and 2,
findings 16 and 22, written before the fixes. The evaluator must bind to the frozen reserve
and to a completed, hash-bound run with complete, unique cohort keys for every method, and
must reach NOT EVALUABLE through its entry point when every lap failed."""

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
ra = pytest.importorskip("m08a_reserve_analyse")

TAG = ra.RESERVE_TAG
METHODS = ("K0", "D", "K0-LO", "D-LO", "K0-scr", "D-scr")


def write_run(root: Path, tag: str, rows, *, session=None, cohort=None, passed=True,
              runner="m08a_prospective (staged fold namespace)", complete=True,
              tamper=False):
    d = root / tag
    d.mkdir(parents=True)
    pd.DataFrame(rows).to_csv(d / "scores.csv", index=False)
    (d / "gates.json").write_text(json.dumps(dict(passed=passed)))
    laps = sorted({(r["driver"], r["lap_number"]) for r in rows})
    pd.DataFrame(dict(driver=[k[0] for k in laps], lap_number=[k[1] for k in laps],
                      cohort=[True] * len(laps))).to_csv(d / "cohort.csv", index=False)
    (d / "m08_manifest.json").write_text(json.dumps(dict(
        session=session or tag, runner=runner,
        cohort=len(laps) if cohort is None else cohort)))
    if complete:
        files = {f: hashlib.sha256((d / f).read_bytes()).hexdigest()
                 for f in ("scores.csv", "gates.json", "m08_manifest.json", "cohort.csv")}
        (d / "run_complete.json").write_text(json.dumps(dict(
            session=session or tag, run_id="t", cohort=len(laps), files=files)))
    if tamper:
        (d / "gates.json").write_text(json.dumps(dict(passed=True, note="edited")))
    return d


def ok_rows(n=20, covered=True):
    rows = []
    for k in range(n):
        for m in METHODS:
            rows.append(dict(driver="X", lap_number=k + 2, mask="sf", method=m, team="T",
                             e_dur=1.0 if covered else 500.0, q_s1=60.0, q_s2=60.0,
                             fail=""))
    return rows


def failed_rows():
    return [dict(driver="X", lap_number=n, mask="sf", method=m, team="T",
                 fail="fold failure (FoldError, frozen M06 check)")
            for n in (2, 3) for m in METHODS]


def test_an_all_failure_run_is_not_evaluable_through_the_entry_point(tmp_path):
    write_run(tmp_path, TAG, failed_rows())
    v = ra.evaluate_reserve(tmp_path, TAG)
    assert v["verdict"] == "NOT EVALUABLE"


def test_a_complete_run_can_be_evaluated(tmp_path, monkeypatch):
    led = tmp_path / "ledger.md"
    led.write_text("| R1 | x | rule | development | purpose | downloaded | passed |\n")
    monkeypatch.setattr(ra, "LEDGER", led)
    write_run(tmp_path, TAG, ok_rows())
    assert ra.run_problems(tmp_path / TAG, TAG) == []
    assert ra.evaluate_reserve(tmp_path, TAG)["verdict"] in ("REPLICATED", "NOT REPLICATED")


def test_the_evaluator_refuses_any_session_but_the_frozen_reserve():
    with pytest.raises(SystemExit):
        ra.check_tag("2024_Spanish_Grand_Prix_Q")
    assert ra.check_tag(TAG) == TAG


@pytest.mark.parametrize("kw,rows", [
    (dict(session="2023_Austrian_Grand_Prix_Q"), None),
    (dict(runner="m08_prospective"), None),
    (dict(cohort=40), None),                                  # manifest says 40 laps, 20 scored
    (dict(complete=False), None),                             # no completion record
    (dict(tamper=True), None),                                # file changed after completion
    ({}, "duplicate"),
    ({}, "missing_method"),
])
def test_incomplete_or_inconsistent_runs_are_rejected(tmp_path, kw, rows):
    r = ok_rows()
    if rows == "duplicate":
        r = r + r[:1]
    elif rows == "missing_method":
        r = [x for x in r if not (x["method"] == "D" and x["lap_number"] == 2)]
    write_run(tmp_path, TAG, r, **kw)
    assert ra.run_problems(tmp_path / TAG, TAG)
    assert ra.evaluate_reserve(tmp_path, TAG)["verdict"] == "NOT EVALUABLE"


def test_the_ledger_must_record_an_acquisition(tmp_path):
    led = tmp_path / "ledger.md"
    led.write_text("| R1 | 2023 Spanish GP Q | rule | development | purpose | **failed** x | "
                   "NOT EVALUABLE |\n")
    assert not ra.acquisition_recorded(led)
    led.write_text("| R1 | 2023 Spanish GP Q | rule | development | purpose | downloaded 2 "
                   "Dec 2026 | gates passed |\n")
    assert ra.acquisition_recorded(led)
