"""M09 protocol freeze record (protocol section H)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m09_protocol_freeze as fz  # noqa: E402


def test_latest_freeze_record_matches_the_frozen_files():
    assert fz.verify() == []


def test_original_record_is_present_and_covers_every_frozen_file():
    rec = fz.RECORD_DIR / fz.ORIGINAL
    assert rec.exists()
    assert set(fz.parse(rec)) == set(fz.FILES)


def test_panel_record_verifies_and_failures_exit_nonzero(tmp_path, monkeypatch):
    """Codex cycle 1, V1: a panel mismatch or a missing panel record must fail --verify."""
    assert fz.verify_panel() == []
    assert fz.main(["--verify"]) == 0
    assert fz.verify_panel(tmp_path) == ["panel.sha256: missing"]
    bad = tmp_path / "panel.sha256"
    bad.write_text("0" * 64 + "  scripts/m09_panel.py\n", encoding="utf-8")
    out = fz.verify_panel(tmp_path)
    assert "docs/research/m09/dataset-ledger.freeze.md: not in panel.sha256" in out
    assert any("hash differs" in b for b in out)
    monkeypatch.setattr(fz, "verify_panel", lambda: ["x: hash differs"])
    assert fz.main(["--verify"]) == 1


def test_amendment_records_must_cover_the_implementation(tmp_path):
    rec = tmp_path / "protocol-A9.sha256"
    rec.write_text("".join(f"{fz.digest(ROOT / p)}  {p}\n" for p in fz.FILES), encoding="utf-8")
    out = fz.verify(rec)
    assert {f"{p}: not in protocol-A9.sha256" for p in fz.IMPLEMENTATION} == set(out)


def test_hash_is_line_ending_independent(tmp_path):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_bytes(b"x\r\ny\r\n")
    b.write_bytes(b"x\ny\n")
    assert fz.digest(a) == fz.digest(b)


def test_records_are_never_overwritten():
    with pytest.raises(FileExistsError):
        fz.write(fz.ORIGINAL, "attempted overwrite")
    with pytest.raises(ValueError):
        fz.write("other.sha256", "bad name")


def test_protocol_states_its_version_and_r0_status():
    text = (ROOT / "docs/research/m09/protocol.md").read_text(encoding="utf-8")
    assert "**Version:** 1.0" in text
    assert "NOT RESOLVED" in text
    assert "—" not in text                     # house style: no em dashes
