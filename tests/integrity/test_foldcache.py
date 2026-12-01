"""M08A fold-cache isolation (apex.integrity.foldcache and the staged M08A runner).

Adversarial fixtures for the M08 A3 window: the frozen preparation writes fold files to its
output folder, and under amendment A1 those can be unchecked diagnostic folds. Every test
asserts that nothing unverified is ever readable at the validated path."""

import json
import sys
import threading
import time
from pathlib import Path

import pytest

from apex.integrity import foldcache as fc

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))


def write_fold(d: Path, name="folds_abc123.pkl", payload=b"folds"):
    d.mkdir(parents=True, exist_ok=True)
    (d / name).write_bytes(payload)
    return d / name


def validated_readable(final_dir: Path) -> list[str]:
    """What a reader that trusts only verified files could load."""
    return [f.name for f in final_dir.glob("folds_*.pkl") if fc.is_verified(f)]


def test_diagnostic_build_never_reaches_the_validated_path(tmp_path):
    final = tmp_path / "root" / "2018_X_Q"
    seen, stop = [], threading.Event()

    def reader():          # polls the validated namespace for the whole build and publish
        while not stop.is_set():
            seen.extend(f.name for f in final.glob("folds_*.pkl"))
            time.sleep(0.0005)

    t = threading.Thread(target=reader)
    t.start()
    stage = fc.staging_dir(tmp_path / "root")
    write_fold(stage / "2018_X_Q", payload=b"diagnostic folds")     # frozen prepare writes
    pub = fc.publish(stage / "2018_X_Q", final, "diagnostic", error="FoldError")
    fc.discard(stage)
    stop.set()
    t.join()
    assert seen == []
    assert not list(final.glob("folds_*.pkl"))
    assert (final / "diagnostic" / "folds_abc123.unchecked.pkl").read_bytes() == \
        b"diagnostic folds"
    assert pub["files"][0]["status"] == "diagnostic"


def test_validated_publish_is_verified_and_reseeded(tmp_path):
    stage = fc.staging_dir(tmp_path / "root")
    write_fold(stage / "T", payload=b"good folds")
    final = tmp_path / "root" / "T"
    fc.publish(stage / "T", final, "validated", run_id="r1")
    fc.discard(stage)
    assert validated_readable(final) == ["folds_abc123.pkl"]
    stage2 = fc.staging_dir(tmp_path / "root")
    assert fc.seed_verified(final, stage2 / "T") == ["folds_abc123.pkl"]
    assert (stage2 / "T" / "folds_abc123.pkl").read_bytes() == b"good folds"


def test_unrecorded_or_tampered_files_are_never_seeded(tmp_path):
    final = tmp_path / "root" / "T"
    write_fold(final, "folds_legacy.pkl", b"a file left by an interrupted M08 run")
    stage = fc.staging_dir(tmp_path / "root")
    write_fold(stage / "T", payload=b"good")
    fc.publish(stage / "T", final, "validated")
    (final / "folds_abc123.pkl").write_bytes(b"tampered")             # record now stale
    stage2 = fc.staging_dir(tmp_path / "root")
    assert fc.seed_verified(final, stage2 / "T") == []
    assert not fc.is_verified(final / "folds_legacy.pkl")


def test_a_stale_completion_record_does_not_matter(tmp_path):
    """The M08 guard skipped a folder holding fold_checks.json; the record-based seed does
    not look at completion records at all."""
    final = tmp_path / "root" / "T"
    write_fold(final, "folds_left.pkl", b"diagnostic, crash before rename")
    (final / "fold_checks.json").write_text("{}")
    stage = fc.staging_dir(tmp_path / "root")
    assert fc.seed_verified(final, stage / "T") == []


def test_parallel_runs_get_distinct_staging_folders(tmp_path):
    a = fc.staging_dir(tmp_path / "root")
    b = fc.staging_dir(tmp_path / "root")
    assert a != b and a.parent == b.parent and a.parent.name == ".staging"


def test_discard_refuses_paths_outside_staging(tmp_path):
    with pytest.raises(ValueError):
        fc.discard(tmp_path / "root" / "T")


def test_audit_classifies_namespaces(tmp_path):
    root = tmp_path / "root"
    write_fold(root / "T", "folds_plain.pkl")
    write_fold(root / "T", "folds_q.unchecked.pkl")
    stage = fc.staging_dir(root)
    write_fold(stage / "T", "folds_v.pkl", b"v")
    fc.publish(stage / "T", root / "T", "validated")
    rows = {r["path"]: r for r in fc.audit(root)}
    assert rows["T/folds_plain.pkl"]["namespace"] == "validated_path"
    assert not rows["T/folds_plain.pkl"]["verified"]
    assert rows["T/folds_q.unchecked.pkl"]["namespace"] == "quarantined"
    assert rows["T/folds_v.pkl"]["verified"]
    assert any(r["namespace"] == "staging" for r in rows.values())


@pytest.fixture
def runner():
    return pytest.importorskip("m08a_prospective")


def fake_prepare_factory(mp, *, error: str, crash: bool = False, tag="2018_Real_Name_Q"):
    def fake(year, event, session, *, online=False, out_root=None):
        out = Path(out_root) / tag
        out.mkdir(parents=True, exist_ok=True)
        if error:
            mp.FOLD_STATUS.update(error=error)
        (out / "folds_0123456789ab.pkl").write_bytes(b"folds:" + error.encode())
        (out / "cohort.csv").write_text("driver,lap_number\n")
        if crash:
            raise RuntimeError("interrupted after writing folds")
        return dict(tag=tag, out=out)
    return fake


def test_staged_runner_publishes_a_foldfailure_as_diagnostic_only(tmp_path, runner,
                                                                   monkeypatch):
    monkeypatch.setattr(runner, "prepare", fake_prepare_factory(runner.mp, error="FoldError"))
    _, out, pub = runner.staged_prepare(2018, "Cli Name", "Q", online=False,
                                        final_root=tmp_path, run_id="t")
    assert out == tmp_path / "2018_Real_Name_Q"            # named from the preparation's tag
    assert not list(out.glob("folds_*.pkl"))
    assert (out / "diagnostic" / "folds_0123456789ab.unchecked.pkl").exists()
    assert pub["status"] == "diagnostic"
    assert not any((tmp_path / ".staging").iterdir())


def test_staged_runner_leaves_nothing_after_a_crash(tmp_path, runner, monkeypatch):
    monkeypatch.setattr(runner, "prepare",
                        fake_prepare_factory(runner.mp, error="FoldError", crash=True))
    with pytest.raises(RuntimeError):
        runner.staged_prepare(2018, "X", "Q", online=False, final_root=tmp_path, run_id="t")
    assert not list(tmp_path.rglob("folds_*.pkl"))         # staging removed, nothing published


def test_staged_runner_publishes_validated_folds_with_a_record(tmp_path, runner, monkeypatch):
    monkeypatch.setattr(runner, "prepare", fake_prepare_factory(runner.mp, error=""))
    _, out, pub = runner.staged_prepare(2018, "X", "Q", online=False, final_root=tmp_path,
                                        run_id="t")
    f = out / "folds_0123456789ab.pkl"
    assert fc.is_verified(f) and pub["status"] == "validated"
    assert json.loads(fc.record_path(f).read_text())["run_id"] == "t"


def test_staged_runner_resets_the_failure_status_between_runs(tmp_path, runner, monkeypatch):
    """A FoldError recorded by an earlier preparation in the same process must not mark the
    next session's validated folds as diagnostic."""
    monkeypatch.setattr(runner, "prepare", fake_prepare_factory(runner.mp, error="FoldError"))
    runner.staged_prepare(2018, "X", "Q", online=False, final_root=tmp_path, run_id="1")
    monkeypatch.setattr(runner, "prepare",
                        fake_prepare_factory(runner.mp, error="", tag="2019_Other_Q"))
    _, out, pub = runner.staged_prepare(2019, "Y", "Q", online=False, final_root=tmp_path,
                                        run_id="2")
    assert pub["status"] == "validated" and fc.is_verified(out / "folds_0123456789ab.pkl")
