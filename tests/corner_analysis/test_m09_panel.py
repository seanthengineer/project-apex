"""M09.5B: the panel runner implements exactly the frozen dataset ledger; firewall roles."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m09_panel as panel  # noqa: E402
import m09_protocol_freeze as fz  # noqa: E402

from apex.validation.catalogue import reserved_circuit, session_role  # noqa: E402

LEDGER = ROOT / "docs" / "research" / "m09" / "dataset-ledger.freeze.md"
RECORD = ROOT / "docs" / "research" / "m09" / "panel.sha256"


def label(year, event, location):
    return f"{year} {event.replace('Grand Prix', 'GP')} ({location})"


def test_panel_matches_the_frozen_ledger():
    text = LEDGER.read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| (P\d) \| (\d{4} [^|(]+\([^)]+\)) \|", text, re.M))
    assert [s for s, *_ in panel.PANEL] == ["P1", "P2", "P3", "P4", "P5", "P6"]
    for slot, primary, _ in panel.PANEL:
        assert rows[slot].strip() == label(*primary)
    fb = dict(re.findall(r"^\s*\| (P\d) \| (none[^|]*|\d{4} [^|(]+GP) \|", text, re.M))
    for slot, _, fallback in panel.PANEL:
        if fallback is None:
            assert fb[slot].startswith("none")
        else:
            assert fb[slot].strip() == f"{fallback[0]} {fallback[1].replace('Grand Prix', 'GP')}"


def test_every_panel_session_is_development_and_unreserved():
    for _, primary, fallback in panel.PANEL:
        for year, event, location in [primary] + ([fallback] if fallback else []):
            assert session_role(year, event, location, "Q") == "development"
            assert reserved_circuit(event, location) is None
            assert "barcelona" not in f"{event} {location}".lower()


@pytest.mark.skipif(not RECORD.exists(), reason="panel not yet frozen")
def test_panel_freeze_record_matches():
    assert fz.check(RECORD) == []
    assert set(fz.parse(RECORD)) == {"docs/research/m09/dataset-ledger.freeze.md",
                                     "scripts/m09_panel.py"}
