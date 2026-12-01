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
    from apex.validation.harness import build_folds as original   # the frozen builder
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
    _valid_fold_pickle(src / "folds_good.pkl", [5000.0, 5001.0, 5002.0])
    _valid_fold_pickle(src / "folds_bad.pkl", [5000.0, 6000.0, 5001.0])  # FoldError rule fails
    (src / "folds_junk.pkl").write_bytes(b"not a pickle")
    stage = common.prepare_std_root(tmp_path / "gen", "S_Q", [src])
    assert sorted(p.name for p in (stage / "S_Q").glob("folds_*.pkl")) == ["folds_good.pkl"]


def _valid_fold_pickle(path, lengths, stations=True):
    import pickle
    from types import SimpleNamespace
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = SimpleNamespace(s1=1000.0, s2=2000.0) if stations else None
    path.write_bytes(pickle.dumps({f"T{i}": (SimpleNamespace(length=L), lines)
                                   for i, L in enumerate(lengths)}))
    return path


# ---- review cycle 2, findings 5, 18, 19, 20 (written before the fixes) ----

def test_seed_checked_requires_records_when_no_legacy_check_is_given(tmp_path):
    src = tmp_path / "pros" / "T"
    write_fold(src, "folds_norec.pkl", b"unrecorded M08A-namespace file")
    stage = fc.staging_dir(tmp_path / "pros")
    assert fc.seed_checked([src], stage / "T", None) == []


def test_seed_checked_judges_the_staged_bytes_not_the_source_path(tmp_path, monkeypatch):
    """The bytes the frozen loader consumes are the bytes that were checked: a source
    replaced between check and copy cannot slip through."""
    src = tmp_path / "m06" / "T"
    good = _valid_fold_pickle(src / "folds_x.pkl", [5000.0, 5001.0, 5002.0])
    seen = []

    def check(p):
        seen.append(p)
        return True
    stage = fc.staging_dir(tmp_path / "gen")
    fc.seed_checked([src], stage / "T", check)
    assert seen and all(stage in Path(p).parents for p in seen)
    assert good.exists()


def test_legacy_fold_check_rejects_incomplete_payloads(tmp_path):
    common = pytest.importorskip("m08a_r0_common")
    ok = _valid_fold_pickle(tmp_path / "a.pkl", [5000.0, 5001.0, 5002.0])
    no_lines = _valid_fold_pickle(tmp_path / "b.pkl", [5000.0, 5001.0, 5002.0], False)
    nonpos = _valid_fold_pickle(tmp_path / "c.pkl", [0.0, 0.0, 0.0])
    single = _valid_fold_pickle(tmp_path / "d.pkl", [5000.0])
    assert common.frozen_fold_check(ok)
    assert not common.frozen_fold_check(no_lines)
    assert not common.frozen_fold_check(nonpos)
    assert not common.frozen_fold_check(single)


def test_r0_wrapper_copy_source_is_a_fresh_empty_folder_inside_the_stage(tmp_path,
                                                                         monkeypatch):
    common = pytest.importorskip("m08a_r0_common")
    seen = {}

    def fake_main():
        seen["m06"] = common.tc.M06_SESS
        seen["argv"] = list(common.sys.argv)
        assert not any(Path(common.tc.M06_SESS).rglob("*"))
    monkeypatch.setattr(common.tc, "main", fake_main)
    common.run(["2020", "Russian Grand Prix", "--modes", "identity"], tmp_path / "gen",
               lambda tag: [])
    stage = Path(seen["argv"][seen["argv"].index("--std-root") + 1])
    assert stage in Path(seen["m06"]).parents


def test_a_killed_lock_holder_does_not_wedge_the_folder(tmp_path):
    """The lock is released by the operating system when its holder dies."""
    import subprocess
    final = tmp_path / "root" / "T"
    final.mkdir(parents=True)
    code = ("import sys, time; sys.path.insert(0, r'%s'); "
            "from apex.integrity import foldcache as fc; "
            "cm = fc._locked(__import__('pathlib').Path(r'%s')); cm.__enter__(); "
            "print('held', flush=True); time.sleep(60)") % (str(ROOT / "src"), str(final))
    p = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
    assert p.stdout.readline().strip() == "held"
    p.kill()
    p.wait()
    t0 = time.monotonic()
    with fc._locked(final, timeout_s=10):
        pass
    assert time.monotonic() - t0 < 5


def test_a_lock_held_by_a_live_process_times_out(tmp_path):
    final = tmp_path / "root" / "T"
    final.mkdir(parents=True)
    with fc._locked(final):
        t = threading.Thread(target=lambda: None)
        t.start()
        t.join()
        with pytest.raises(TimeoutError):
            import concurrent.futures as cf
            with cf.ThreadPoolExecutor(1) as ex:
                ex.submit(lambda: fc._locked(final, timeout_s=0.3).__enter__()).result()


def test_a_failure_between_payload_and_record_fails_closed(tmp_path, monkeypatch):
    final = tmp_path / "root" / "T"
    st = fc.staging_dir(tmp_path / "root")
    write_fold(st / "T", payload=b"old")
    fc.publish(st / "T", final, "validated")
    st2 = fc.staging_dir(tmp_path / "root")
    write_fold(st2 / "T", payload=b"new")
    real = fc.os.replace

    def failing(src, dst):
        if str(dst).endswith(".verified.json"):
            raise PermissionError("record replace failed")
        return real(src, dst)
    monkeypatch.setattr(fc.os, "replace", failing)
    with pytest.raises(PermissionError):
        fc.publish(st2 / "T", final, "validated")
    monkeypatch.setattr(fc.os, "replace", real)
    assert not fc.is_verified(final / "folds_abc123.pkl")       # new payload, old record
    assert not list(final.glob(".*.tmp"))


def test_overlapping_preparations_cannot_mix_their_failure_status(tmp_path, runner,
                                                                  monkeypatch):
    """Two staged preparations in one process: the first's FoldError must not be lost to the
    second, and each publishes under its own status."""
    import concurrent.futures as cf

    def slow_fake(error, tag):
        inner = fake_prepare_factory(runner.mp, error=error, tag=tag)

        def f(*a, **k):
            r = inner(*a, **k)
            time.sleep(0.3)
            return r
        return f
    calls = {"A": slow_fake("FoldError", "2018_A_Q"), "B": slow_fake("", "2019_B_Q")}
    monkeypatch.setattr(runner, "prepare",
                        lambda y, e, s, **k: calls[e](y, e, s, **k))
    with cf.ThreadPoolExecutor(2) as ex:
        fa = ex.submit(runner.staged_prepare, 2018, "A", "Q", online=False,
                       final_root=tmp_path, run_id="a")
        time.sleep(0.05)
        fb = ex.submit(runner.staged_prepare, 2019, "B", "Q", online=False,
                       final_root=tmp_path, run_id="b")
        pa, pb = fa.result()[2], fb.result()[2]
    assert pa["status"] == "diagnostic" and pb["status"] == "validated"


def test_staging_creation_failure_leaves_no_patch_installed(tmp_path, runner, monkeypatch):
    import m06_session
    from apex.validation.harness import build_folds as original   # the frozen builder

    def boom(_root):
        raise OSError("cannot create staging")
    monkeypatch.setattr(runner.foldcache, "staging_dir", boom)
    with pytest.raises(OSError):
        runner.staged_prepare(2018, "X", "Q", online=False, final_root=tmp_path, run_id="t")
    assert m06_session.build_folds is original


def test_r0_wrappers_refuse_a_caller_supplied_std_root(tmp_path):
    common = pytest.importorskip("m08a_r0_common")
    with pytest.raises(SystemExit):
        common.check_argv(["2020", "Russian Grand Prix", "--std-root", str(tmp_path)])
