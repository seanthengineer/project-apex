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


# ---- review cycle 1, findings 5 and 6 (written before the fixes) ----

def test_interleaved_publishers_leave_a_consistent_verified_pair(tmp_path):
    final = tmp_path / "root" / "T"
    errors = []

    def worker(k):
        try:
            for i in range(15):
                st = fc.staging_dir(tmp_path / "root")
                write_fold(st / "T", payload=f"generation {k}-{i}".encode() * 1000)
                fc.publish(st / "T", final, "validated", run_id=f"{k}-{i}")
                fc.discard(st)
        except Exception as ex:  # noqa: BLE001
            errors.append(ex)

    ts = [threading.Thread(target=worker, args=(k,)) for k in range(4)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    assert not errors
    assert fc.is_verified(final / "folds_abc123.pkl")
    assert not list(final.glob(".*.tmp"))


@pytest.mark.parametrize("record", ['["not", "a", "dict"]', '{"status": "validated"}', "{"])
def test_is_verified_never_raises_on_malformed_records(tmp_path, record):
    f = write_fold(tmp_path, payload=b"x")
    fc.record_path(f).write_text(record)
    assert fc.is_verified(f) is False
    f.unlink()
    assert fc.is_verified(f) is False


def test_a_failed_replace_leaves_no_temporary_file_and_keeps_the_old_pair(tmp_path,
                                                                           monkeypatch):
    final = tmp_path / "root" / "T"
    st = fc.staging_dir(tmp_path / "root")
    write_fold(st / "T", payload=b"old")
    fc.publish(st / "T", final, "validated")
    st2 = fc.staging_dir(tmp_path / "root")
    write_fold(st2 / "T", payload=b"new")
    real = fc.os.replace

    def failing(src, dst):
        if str(dst).endswith(".pkl"):
            raise PermissionError("destination held open without delete sharing")
        return real(src, dst)

    monkeypatch.setattr(fc.os, "replace", failing)
    with pytest.raises(PermissionError):
        fc.publish(st2 / "T", final, "validated")
    monkeypatch.setattr(fc.os, "replace", real)
    assert not list(final.glob(".*.tmp"))
    assert fc.is_verified(final / "folds_abc123.pkl")
    assert (final / "folds_abc123.pkl").read_bytes() == b"old"


def test_staged_runner_restores_the_builder_and_failure_state(tmp_path, runner, monkeypatch):
    import m06_session
    original = m06_session.build_folds
    monkeypatch.setattr(runner, "prepare", fake_prepare_factory(runner.mp, error="FoldError"))
    _, _, pub = runner.staged_prepare(2018, "X", "Q", online=False, final_root=tmp_path,
                                      run_id="t")
    assert pub["status"] == "diagnostic" and pub["error"] == "FoldError"
    assert m06_session.build_folds is original
    assert runner.mp.FOLD_STATUS == {}


def _fold_pickle(path, lengths):
    import pickle
    from types import SimpleNamespace
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(pickle.dumps({f"T{i}": (SimpleNamespace(length=L), None)
                                   for i, L in enumerate(lengths)}))
    return path


def test_r0_wrappers_seed_only_checked_folds(tmp_path):
    common = pytest.importorskip("m08a_r0_common")
    src = tmp_path / "m06" / "S_Q"
    _fold_pickle(src / "folds_good.pkl", [5000.0, 5001.0, 5002.0])
    _fold_pickle(src / "folds_bad.pkl", [5000.0, 6000.0, 5001.0])      # FoldError rule fails
    (src / "folds_junk.pkl").write_bytes(b"not a pickle")
    stage = common.prepare_std_root(tmp_path / "gen", "S_Q", [src])
    assert sorted(p.name for p in (stage / "S_Q").glob("folds_*.pkl")) == ["folds_good.pkl"]


def test_r0_wrappers_refuse_a_caller_supplied_std_root(tmp_path):
    common = pytest.importorskip("m08a_r0_common")
    with pytest.raises(SystemExit):
        common.check_argv(["2020", "Russian Grand Prix", "--std-root", str(tmp_path)])
