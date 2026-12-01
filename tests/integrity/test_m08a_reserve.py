"""M08A reserve evaluation (scripts/m08a_reserve_analyse.py): review cycle 1, finding 16,
written before the fixes. The evaluator must bind to the frozen reserve, validate the run's
provenance and handle a score table in which every lap failed."""

import json
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
ra = pytest.importorskip("m08a_reserve_analyse")

TAG = ra.RESERVE_TAG


def write_run(root: Path, tag: str, rows, *, session=None, runner="m08a_prospective "
              "(staged fold namespace)", passed=True):
    d = root / tag
    d.mkdir(parents=True)
    pd.DataFrame(rows).to_csv(d / "scores.csv", index=False)
    (d / "gates.json").write_text(json.dumps(dict(passed=passed)))
    (d / "m08_manifest.json").write_text(json.dumps(dict(session=session or tag,
                                                         runner=runner, cohort=2)))
    return d


def failed_rows():
    return [dict(driver="X", lap_number=n, mask="sf", method=m, team="T",
                 fail="fold failure (FoldError, frozen M06 check)")
            for n in (2, 3) for m in ("K0", "D", "K0-LO", "D-LO", "K0-scr", "D-scr")]


def test_an_all_failure_table_is_not_evaluable_not_a_crash(tmp_path):
    write_run(tmp_path, TAG, failed_rows())
    d = ra.load(tmp_path, TAG)
    assert d.e.isna().all()
    cov = ra.coverage(d, "K0")
    v = ra.reserve_verdict(cov, {"passed": True}, TAG)
    assert v["verdict"] == "NOT EVALUABLE"


def test_the_evaluator_refuses_any_session_but_the_frozen_reserve():
    with pytest.raises(SystemExit):
        ra.check_tag("2024_Spanish_Grand_Prix_Q")
    assert ra.check_tag(TAG) == TAG


def test_run_provenance_must_name_the_reserve_and_the_staged_runner(tmp_path):
    write_run(tmp_path, TAG, failed_rows(), session="2023_Austrian_Grand_Prix_Q")
    assert ra.run_problems(tmp_path / TAG, TAG)
    other = tmp_path / "b"
    write_run(other, TAG, failed_rows(), runner="m08_prospective")
    assert ra.run_problems(other / TAG, TAG)
    ok = tmp_path / "c"
    write_run(ok, TAG, failed_rows())
    assert ra.run_problems(ok / TAG, TAG) == []
