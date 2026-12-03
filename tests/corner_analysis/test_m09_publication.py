"""Protocol F.3: no M09 table, figure or report text presents a corner or zone time difference
as a finding, or uses causal wording.

The scan reads the tracked M09 outputs (claims, result tables and JSON, the research report
and gallery) and the text strings that scripts/m09_figures.py draws. A sentence that matches a
time-finding or causal pattern is allowed only when the same sentence negates or limits it
("not", "no", "never", "unresolved", "prohibited", ...), as in "no time advantage is claimed".
The scanner itself is tested on planted sentences, so a vacuous pass is not possible.
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
M09 = ROOT / "docs" / "research" / "m09"
RES = M09 / "results"

CAUSAL = [
    r"\bcaus(?:e|es|ed|ing|ally)\b",
    r"\bdue to\b",
    r"\bleads? to\b",
    r"\bresult(?:s|ed)? in\b",
    r"\bbecause (?:he|she|they|the driver|of the driver|of (?:his|her|their) driving)\b",
    r"\bdriving style\b",
    r"\b(?:won|wins|decided|decides|lost|loses)\b[^.]{0,40}\b(?:pole|battle|session)\b"
    r"[^.]{0,40}\b(?:at|in|through)\b[^.]{0,12}\b[ZT]\d+\b",
]
TIME_FINDING = [
    r"\btime (?:advantage|gain|loss|deficit)s?\b",
    r"\b(?:gain|gains|gained|gaining|lose|loses|losing)\b[^.]{0,40}"
    r"\b(?:time|ms|milliseconds?|tenths?|hundredths?)\b",
    r"\b(?:faster|quicker|slower) through\b",
]
# a number of milliseconds in the same sentence as a corner, zone or section reference
MS_NEAR_ZONE = (r"\d\s?ms\b", r"\b(?:Z\d+|T\d+|zones?|corners?|sections?)\b")
LIMIT = re.compile(
    r"\b(?:not|no|nothing|never|nor|cannot|without|prohibited|unresolved|withdrawn|neither|"
    r"official|model|unexplained|noise)\b", re.I)


def _sentences(text: str):
    for s in re.split(r"(?<=[.;!?])\s+|\n+", text):
        s = s.strip()
        if s:
            yield s


def violations(text: str) -> list[str]:
    """Sentences that state a time finding or use causal wording without a limitation."""
    bad = []
    for s in _sentences(text):
        hit = any(re.search(p, s, re.I) for p in CAUSAL + TIME_FINDING)
        hit = hit or all(re.search(p, s, re.I) for p in MS_NEAR_ZONE)
        if hit and not LIMIT.search(s):
            bad.append(s)
    return bad


def _figure_strings() -> str:
    """Every string literal (including f-string text parts) in scripts/m09_figures.py."""
    tree = ast.parse((ROOT / "scripts" / "m09_figures.py").read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            out.append("".join(v.value for v in node.values
                               if isinstance(v, ast.Constant) and isinstance(v.value, str)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
    return "\n".join(out)


def _published_files() -> list[Path]:
    files = [M09 / "report.md", M09 / "README.md", RES / "README.md"]
    files += sorted(RES.rglob("*.json")) + sorted(RES.rglob("*.csv"))
    return files


# ------------------------------------------------------------------ the scanner itself
@pytest.mark.parametrize("text", [
    "HAM gains 40 ms in Z3.",
    "The late lift causes the gap at T16.",
    "VER won pole in Z5.",
    "RUS is faster through T15.",
    "The time advantage at Z2 is 30 ms.",
    "The Z4 deficit of 120 ms decides the battle.",
    "His driving style shows at T9.",
])
def test_scanner_flags_time_findings_and_causal_wording(text):
    assert violations(text) == [text]


@pytest.mark.parametrize("text", [
    "No corner time advantage is claimed.",
    "Zone time allocation is unresolved: 120 ms at Z4 is a model output.",
    "The official margin is 59 ms.",
    "Nothing here is causal, and the analysis does not explain why a driver won pole.",
    "HAM's exit speed at Z1 is higher under all four registration methods.",
])
def test_scanner_allows_limited_or_descriptive_text(text):
    assert violations(text) == []


# ------------------------------------------------------------------ the M09 outputs
def test_publication_files_exist():
    for f in (M09 / "report.md", M09 / "README.md", RES / "claims.json"):
        assert f.exists(), f


def test_claim_statements_state_no_time_finding_or_cause():
    claims = json.loads((RES / "claims.json").read_text(encoding="utf-8"))["claims"]
    assert len(claims) > 0
    bad = {c["id"]: violations(c["statement"]) for c in claims}
    assert {k: v for k, v in bad.items() if v} == {}
    # no claim may carry a time unit at all
    assert not [c["id"] for c in claims if re.search(r"\d\s?ms\b", c["statement"])]


@pytest.mark.parametrize("path", _published_files(), ids=lambda p: p.relative_to(M09).as_posix())
def test_published_text_states_no_time_finding_or_cause(path):
    if not path.exists():
        pytest.skip("not present")
    assert violations(path.read_text(encoding="utf-8")) == []


def test_figure_text_states_no_time_finding_or_cause():
    assert violations(_figure_strings()) == []


# ------------------------------------------------------------------ F.1 / G.1, G.2 on the record
G1 = ("session", "driver", "lap", "zone_id", "quantity", "other", "use", "claim_class", "unit",
      "basis", "value", "support_low", "support_high", "support_method", "spatial_step_m",
      "alignment", "comparison", "checks", "measurement_status", "eligibility", "binding",
      "material", "notes", "protocol_version", "analysis_version")
ALWAYS = ("session", "driver", "lap", "quantity", "unit", "claim_class", "basis",
          "measurement_status", "protocol_version", "analysis_version")
WINDOW_MAXIMUM = {"entry_speed_max_kmh"}        # a window maximum has no single bracket


def _tables(name: str) -> list[Path]:
    return sorted((RES / "sessions").glob(f"*/*/{name}.csv"))


@pytest.mark.parametrize("name", ["phase_laps", "downstream_laps"])
def test_published_measurement_rows_carry_g1_provenance(name):
    import pandas as pd
    files = _tables(name)
    assert files
    for f in files:
        d = pd.read_csv(f)
        assert set(G1) <= set(d.columns), f
        for c in ALWAYS:
            assert d[c].notna().all(), (f, c)
        measured = d[pd.to_numeric(d.value, errors="coerce").notna() & d.use.notna()]
        assert measured.checks.notna().all() and measured.eligibility.notna().all(), f
        stepped = measured[~measured.quantity.isin(WINDOW_MAXIMUM)]
        assert stepped.spatial_step_m.notna().all(), f


@pytest.mark.parametrize("name", ["phase_pair", "downstream_pair"])
def test_published_comparison_rows_carry_provenance(name):
    import pandas as pd
    for f in _tables(name):
        d = pd.read_csv(f)
        m = d[d.comparison.notna() & (d.comparison != "")]
        for c in ("session", "use", "claim_class", "basis", "eligibility",
                  "measurement_status", "protocol_version", "analysis_version"):
            assert c in d.columns and m[c].notna().all(), (f, c)


def test_session_manifests_carry_g2_fields():
    sessions = sorted(p for p in (RES / "sessions").iterdir() if p.is_dir())
    assert len(sessions) == 6
    for s in sessions:
        m = json.loads((s / "manifest.json").read_text(encoding="utf-8"))
        assert m["fastf1_version"] and m["cache"]["acquired_utc"]
        assert m["registration_methods"] == ["B", "C", "D", "E-path"]
        assert m["analysis_code_commit"] and m["protocol"].startswith("M09 protocol v1.0")
        assert {"protocol.sha256", "panel.sha256"} <= set(m["freeze_records"])
        for b in m["battles"]:
            assert {"A", "B"} == set(b["deciding_laps"])
            assert all(b["deciding_laps"][r]["official_ms"] for r in "AB")
            assert b["reference"]["length_m"] > 0 and b["calibration"]["geometry_laps"]
