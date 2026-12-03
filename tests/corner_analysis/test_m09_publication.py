"""Protocol F.3: no M09 table, figure or report text presents a corner or zone time difference
as a finding, or uses causal wording.

The scan reads the tracked M09 outputs (claims, result tables and JSON, the research report
and gallery), the text strings in scripts/m09_figures.py and the rendered text of every
figure (figures/figure_text.json, written when the figures are drawn).

Text is split into clauses. A clause that matches a time-finding or causal pattern is allowed
only when the limitation applies to the matched assertion itself (Codex cycle 2, F.3):
  - a negation precedes the match in the same clause ("no time advantage is claimed"), or
  - a negative predicate follows it in the same clause ("... at Z4 is unresolved").
A limitation word elsewhere in the sentence does not excuse a match. The qualifiers official,
model, unresolved, noise and error excuse only the milliseconds-near-a-zone rule (a number of
milliseconds in a clause naming a corner, zone or section), because they mark the number as an
official margin or a model or error quantity, not as a local time difference. The scanner is
tested on planted sentences, including adversarial ones, so a vacuous pass is not possible.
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
FIG = M09 / "figures"

ZONE = r"(?:[ZT]\d+|zones?|corners?|sections?)"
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
    # "0.040 s quicker in Z3", "quicker at T16", "slower into the corner"
    r"\b(?:faster|quicker|slower)\b[^.]{0,15}\b(?:in|at|through|into|out of|on|from)\b"
    r"[^.]{0,15}\b(?:the )?" + ZONE + r"\b",
    r"\d\s?(?:ms|milliseconds?|s|seconds?)\s+(?:faster|quicker|slower|ahead|behind)\b",
]
# a number of milliseconds in the same clause as a corner, zone or section (seconds are caught
# with a comparative by TIME_FINDING; a bare duration such as "1 s after the minimum" is a
# descriptor definition, not a time difference)
MS_NEAR_ZONE = (r"\d\s?(?:ms|milliseconds?)\b", r"\b" + ZONE + r"\b")
NEG_BEFORE = re.compile(
    r"\b(?:not|no|nothing|never|nor|cannot|can't|without|neither|none|n't)\b|n't\b", re.I)
NEG_AFTER = re.compile(
    r"^[^,;:]{0,60}?\b(?:is|are|was|were|be|been|remains?|stays?)\s+(?:not|never|unresolved|"
    r"withheld|prohibited|withdrawn|unsupported|model[- ]dependent|a model (?:output|estimate)|"
    r"outside the scope)\b|^[^,;:]{0,60}?\b(?:cannot|can't)\b|^[^,;:]{0,60}?\bnot (?:claimed|"
    r"shown|established|presented|attributed|inferred)\b", re.I)
MS_QUALIFIER = re.compile(
    r"\b(?:official|model|unresolved|noise|unexplained|error|uncertainty|resolution|"
    r"withheld|prohibited|floor)\b", re.I)


def _clauses(text: str):
    """Clauses: sentences (and CSV cells) split at , ; : and before and/but/while/whereas/which."""
    for s in re.split(r"(?<=[.;!?])\s+|\n+", text):
        for c in re.split(r"[,;:]\s*|\s+(?=\b(?:and|but|while|whereas|which)\b)", s):
            c = c.strip()
            if c:
                yield c


def _limited(clause: str, m: re.Match) -> bool:
    return bool(NEG_BEFORE.search(clause[:m.start()]) or NEG_AFTER.search(clause[m.end():]))


def violations(text: str) -> list[str]:
    """Clauses that state a time finding or use causal wording without a limitation that
    applies to the matched assertion."""
    bad = []
    for c in _clauses(text):
        hit = False
        for p in CAUSAL + TIME_FINDING:
            for m in re.finditer(p, c, re.I):
                if not _limited(c, m):
                    hit = True
        ms = re.search(MS_NEAR_ZONE[0], c, re.I)
        if ms and re.search(MS_NEAR_ZONE[1], c, re.I) and not MS_QUALIFIER.search(c) \
                and not _limited(c, ms):
            hit = True
        if hit:
            bad.append(c)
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


def _rendered_figure_text() -> dict[str, list[str]]:
    return json.loads((FIG / "figure_text.json").read_text(encoding="utf-8"))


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
    # adversarial (Codex cycle 2): a limitation word that does not apply to the assertion
    "HAM gains 40 ms in Z3 because of the official line.",
    "The late lift causes the gap at T16 without any help.",
    "HAM is 0.040 s quicker in Z3.",
    "Not surprisingly, HAM gains 40 ms in Z3.",
    "LEC is 30 ms ahead after T1, which is no surprise.",
])
def test_scanner_flags_time_findings_and_causal_wording(text):
    assert violations(text), text


@pytest.mark.parametrize("text", [
    "No corner time advantage is claimed.",
    "Zone time allocation is unresolved: 120 ms at Z4 is a model output.",
    "The official margin is 59 ms.",
    "Nothing here is causal, and the analysis does not explain why a driver won pole.",
    "HAM's exit speed at Z1 is higher under all four registration methods.",
    "A time advantage at Z3 is not claimed.",
    "The analysis cannot say which corner decided the battle.",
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


def test_rendered_figure_text_states_no_time_finding_or_cause():
    """What a reader sees: titles, captions, legends, tick and panel labels of every figure."""
    bad = {k: violations("\n".join(v)) for k, v in _rendered_figure_text().items()}
    assert {k: v for k, v in bad.items() if v} == {}


# ------------------------------------------------------------------ the scanned inventory
FIGURES = ("_A_full_circuit", "_B_synchronized_telemetry", "_C_corner_anatomy_Z",
           "_D_exit_to_straight", "_E_repeated_laps", "_F_measurement_integrity", "_G_cross_circuit")


def test_scanned_inventory_is_complete():
    """The scan covers every published text surface: a missing or renamed file fails here
    instead of silently leaving the scan."""
    files = {p.relative_to(M09).as_posix() for p in _published_files() if p.exists()}
    assert {"report.md", "README.md", "results/README.md", "results/claims.json",
            "results/hypotheses.json"} <= files
    sessions = sorted(p for p in (RES / "sessions").iterdir() if p.is_dir())
    assert len(sessions) == 6
    for s in sessions:
        rel = s.relative_to(M09).as_posix()
        assert {f"{rel}/summary.json", f"{rel}/manifest.json"} <= files
        for b in "ABC":
            if (s / b).is_dir():
                assert f"{rel}/{b}/phase_pair.csv" in files and f"{rel}/{b}/phase_laps.csv" in files
    assert sum(f.endswith(".csv") for f in files) >= 6 * 3 * 2
    rendered = _rendered_figure_text()
    pngs = {p.stem for p in FIG.glob("m09_*.png")}
    assert set(rendered) == pngs, "figure_text.json must cover exactly the published figures"
    for f in FIGURES:
        assert [k for k in rendered if f in k and rendered[k]], f


# ------------------------------------------------------------------ F.2 / F.11 on the record
RANK = {"prohibited": 0, "exploratory": 1, "conditional": 2, "supported": 3}


def test_claims_never_exceed_their_source_row_eligibility():
    """Each deciding or cohort claim names its source row; its eligibility may not exceed the
    eligibility the gate recorded on that row. Hypothesis claims are re-derived by authorize."""
    import pandas as pd
    claims = json.loads((RES / "claims.json").read_text(encoding="utf-8"))["claims"]
    cache: dict[str, pd.DataFrame] = {}
    kinds = set()
    for c in claims:
        kinds.add(c["kind"])
        assert c["eligibility"] in RANK and c["validation"] == "development", c["id"]
        if c["kind"] == "hypothesis":
            assert c["eligibility"] != "supported", c["id"]
            continue
        sr = c["source_row"]
        d = cache.setdefault(sr["file"], pd.read_csv(ROOT / sr["file"]))
        key = "quantity" if c["kind"] == "deciding" else "descriptor"
        row = d[(d.zone_id == sr["zone_id"]) & (d[key] == sr[key])]
        assert len(row) == 1, c["id"]
        assert RANK[c["eligibility"]] <= RANK[row.eligibility.iloc[0]], c["id"]
        if c["kind"] == "deciding":
            assert row.comparison.iloc[0] == "robust", c["id"]
        else:
            assert row.verdict.iloc[0] == "exceeds", c["id"]
    assert kinds == {"deciding", "cohort", "hypothesis"}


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
        # every row, compared or withheld, identifies itself (M09-A4)
        for c in ("session", "driver_a", "lap_a", "driver_b", "lap_b", "zone_id",
                  "claim_class", "unit", "basis", "measurement_status", "protocol_version",
                  "analysis_version"):
            assert c in d.columns and d[c].notna().all(), (f, c)
        # an evidence use on every row except model-derived descriptors, which have none
        if "quantity" in d:
            from apex.corner_analysis.phases import QUANTITY
            has_use = d.quantity.map(lambda q: bool(QUANTITY[q].use))
            assert d.use[has_use].notna().all() and d.use[~has_use].isna().all(), f
        else:
            assert d.use.notna().all(), f
        m = d[d.comparison.notna() & (d.comparison != "")]
        assert m.eligibility.notna().all(), f


def test_session_manifests_carry_g2_fields():
    sessions = sorted(p for p in (RES / "sessions").iterdir() if p.is_dir())
    assert len(sessions) == 6
    for s in sessions:
        m = json.loads((s / "manifest.json").read_text(encoding="utf-8"))
        assert m["fastf1_version"] and m["cache"]["acquired_utc"]
        assert m["registration_methods"] == ["B", "C", "D", "E-path"]
        assert m["analysis_head_commit"] and m["protocol"].startswith("M09 protocol v1.0")
        assert m["implementation"]["matches_freeze_record"], "tables trace to a freeze record"
        assert {"protocol.sha256", "panel.sha256"} <= set(m["freeze_records"])
        for b in m["battles"]:
            assert {"A", "B"} == set(b["deciding_laps"])
            assert all(b["deciding_laps"][r]["official_ms"] for r in "AB")
            assert b["reference"]["length_m"] > 0 and b["calibration"]["geometry_laps"]
