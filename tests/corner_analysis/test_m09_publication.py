"""Protocol F.3: no M09 table, figure or report text presents a corner or zone time difference
as a finding, or uses causal wording; and the F.2 figure safeguard.

The scanner and the published inventory live in scripts/m09_wording.py (its docstring states
how a limitation is bound to the assertion it qualifies). These tests
  - plant every bypass the independent reviewer demonstrated (cycles 2 and 3) and further
    variants as failures, and limited or descriptive sentences as passes, so a vacuous or
    keyword-only scan fails here;
  - scan every text file of the chapter, the figure script's strings and the rendered text of
    every figure (figures/figure_text.json, captured after drawing);
  - derive the expected inventory from the hypothesis record and the session summaries, so a
    missing or unscanned file fails.
The scan is a safeguard; report sections 9.3 and 9.4 record the complementary manual reading.
Under publication policy v2.0 (engineering/publication-policy.md) F.3 is superseded for release
by policy sections 2 and 5: these tests stay as regression protection, and constructions the
scanner cannot parse are recorded as strict expected failures (KNOWN_MISSES).
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import m09_wording as w  # noqa: E402

M09 = w.M09
RES = M09 / "results"
FIG = M09 / "figures"
violations = w.violations


# ------------------------------------------------------------------ the scanner itself
BYPASSES = [
    # planted in cycle 2
    "HAM gains 40 ms in Z3.",
    "The late lift causes the gap at T16.",
    "VER won pole in Z5.",
    "RUS is faster through T15.",
    "The time advantage at Z2 is 30 ms.",
    "The Z4 deficit of 120 ms decides the battle.",
    "His driving style shows at T9.",
    "HAM gains 40 ms in Z3 because of the official line.",
    "The late lift causes the gap at T16 without any help.",
    "HAM is 0.040 s quicker in Z3.",
    "Not surprisingly, HAM gains 40 ms in Z3.",
    "LEC is 30 ms ahead after T1, which is no surprise.",
    # demonstrated by the reviewer in cycle 3
    "With no debate HAM gains 40 ms in Z3.",
    "HAM gains 40 ms in Z3 where the camera is unsupported.",
    "HAM gained 0.04 seconds at Z3.",
    "At Z3, HAM is ahead by 0.04 seconds.",
    "The earlier lift explains the speed gap at T16.",
    "HAM is quicker by 40 ms. This happens at Z3.",
    "The difference is 40 ms. It arises at Z3.",
    # demonstrated by the reviewer in the exceptional closure audit, fixed under policy v2.0
    "HAM gains 40 ms in the official Z3 replay.",
    "HAM gains forty milliseconds in Z3.",
]
# Policy v2.0 (engineering/publication-policy.md, section 5): the scanner is a safeguard for
# known patterns, not a parser of all English. These closure-audit constructions are recorded
# as known limitations, not release blockers, because the publication contains no such
# statement and the manual reading covers it. strict=True: a fix makes the test fail, so the
# list is updated deliberately.
KNOWN_MISSES = [
    "HAM was quicker. 40 ms. At Z3.",                                   # split over 3 sentences
    "Without the earlier lift the speed gap at T16 would disappear.",   # counterfactual cause
]
KNOWN_FALSE_REJECTIONS = [
    "No analyst claims a time advantage at Z3.",                        # subject negation
]
VARIANTS = [
    "HAM was two tenths up in Z3.",
    "VER lost 0.05 s through T16.",
    "LEC's advantage at Z3 was 40 ms.",
    "In Z3: HAM +40 ms.",
    "Z3 sees HAM 40ms quicker.",
    "HAM picks up 0.04 s at Z3.",
    "Thanks to the later braking, HAM was quicker at T1.",
    "The gap at T16 comes from the earlier lift.",
    "The lift is responsible for the deficit at Z3.",
    "The gap grows by 40 ms after Z3.",
    "Without doubt the lift causes the gap.",
    "There is no doubt that HAM gains 40 ms in Z3.",
    "Z5 decided the pole.",
    "The braking point cost HAM the pole.",
    "That is why HAM was faster.",
    "HAM's later braking led to a faster exit at Z4.",
    "The gap at Z3 is explained by the lift.",
    "No question: HAM gains time at Z3.",
    "HAM is not slow; he gains 40 ms in Z3.",
    "HAM gains 40 ms in Z3, not 30 ms.",
    "The Z3 gain is 0.04 s.",
    "Most of the 59 ms margin is found in Z3.",
    "BOT loses a tenth at T1.",
    "HAM's exit at Z4 gives him 0.03 s on the straight.",
    "HAM makes up half a second in the final sector at Z9.",
    "HAM gains 0.5 s for Z3.",
    "The official gap: HAM gains 40 ms in Z3.",
    "The link between the lift and the gap at T16 is causal.",
    "There is a causal link between braking and the Z3 result.",
]
LIMITED = [
    "No corner time advantage is claimed.",
    "Zone time allocation is unresolved: 120 ms at Z4 is a model output.",
    "The official margin is 59 ms.",
    "Nothing here is causal, and the analysis does not explain why a driver won pole.",
    "HAM's exit speed at Z1 is higher under all four registration methods.",
    "A time advantage at Z3 is not claimed.",
    "The analysis cannot say which corner decided the battle.",
    "A higher downstream speed is an observation, not evidence that the corner exit caused it.",
    "Corner and zone time differences are not findings and are not shown.",
    "The deciding laps are HAM lap 10 and BOT lap 8, an official margin of 59 ms.",
    "A station read needs two retained samples at most 0.6 s apart.",
    "The car feed samples at roughly 4 Hz, so a bracket at 300 km/h spans about 20 m.",
    "M09 does not establish where any lap gained or lost time.",
    "- not where any lap gained or lost time;",
    "- nothing about driving style;",
    "The M06/M08 timing error term of about 40 ms remains unexplained.",
    "First sample at or after the minimum with throttle at or above 98 % held for 0.5 s.",
    "6 of 6 zone time differences unresolved",
    "F.3 no time finding or causal wording",
    "Causal wording is prohibited in every M09 output.",
    "HAM held full throttle for two seconds after T3.",
]


@pytest.mark.parametrize("text", BYPASSES + VARIANTS)
def test_scanner_flags_time_findings_and_causal_wording(text):
    assert violations(text), text


@pytest.mark.parametrize("text", LIMITED)
def test_scanner_allows_limited_or_descriptive_text(text):
    assert violations(text) == []


@pytest.mark.xfail(strict=True, reason="known scanner limitation (policy v2.0, section 5)")
@pytest.mark.parametrize("text", KNOWN_MISSES)
def test_known_scanner_misses(text):
    assert violations(text), text


@pytest.mark.xfail(strict=True, reason="known scanner limitation (policy v2.0, section 5)")
@pytest.mark.parametrize("text", KNOWN_FALSE_REJECTIONS)
def test_known_scanner_false_rejections(text):
    assert violations(text) == []


def test_a_limitation_must_bind_to_the_assertion():
    """The same assertion passes only with the limitation attached to it."""
    assert violations("A time advantage at Z3 is not claimed.") == []
    assert violations("A time advantage at Z3 is large where the camera is not claimed.")
    assert violations("No corner time advantage is claimed.") == []
    assert violations("With no camera the analysis shows that the time advantage at Z3 is 40 ms.")
    assert violations("The analysis does not show that the time advantage at Z3 is 40 ms.") == []


# ------------------------------------------------------------------ the M09 outputs
def test_claim_statements_state_no_time_finding_or_cause():
    claims = json.loads((RES / "claims.json").read_text(encoding="utf-8"))["claims"]
    assert len(claims) > 0
    bad = {c["id"]: violations(c["statement"]) for c in claims}
    assert {k: v for k, v in bad.items() if v} == {}
    # no claim may carry a time unit at all
    assert not [c["id"] for c in claims if re.search(r"\d\s?ms\b", c["statement"])]


@pytest.mark.parametrize("path", w.scanned(), ids=lambda p: p.relative_to(M09).as_posix())
def test_published_text_states_no_time_finding_or_cause(path):
    name = path.relative_to(M09).as_posix()
    assert w.publication_violations(name, path.read_text(encoding="utf-8")) == []


def test_figure_script_strings_state_no_time_finding_or_cause():
    assert violations(w.figure_script_strings()) == []


def test_rendered_figure_text_states_no_time_finding_or_cause():
    """What a reader sees: titles, captions, footers, axes, ticks, legends and annotations."""
    bad = {k: violations(v) for k, v in w.rendered_text().items()}
    assert {k: v for k, v in bad.items() if v} == {}


def _lf_sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def test_frozen_exceptions_are_pinned_to_the_frozen_file():
    """The documented exceptions apply only to the frozen protocol as hashed in its latest
    freeze record, and must equal what the scan flags there: no stale or extra exception."""
    for name, allowed in w.FROZEN_EXCEPTIONS.items():
        p = M09 / name
        record = (M09 / "protocol-A4.sha256").read_text(encoding="utf-8")
        assert f"{_lf_sha256(p)}  docs/research/m09/{name}" in record, name
        assert set(violations(p.read_text(encoding="utf-8"))) == set(allowed), name


# ------------------------------------------------------------------ the scanned inventory
def test_published_inventory_is_complete_and_scanned():
    """Every file the publication must contain exists; every chapter file is scanned text, a
    figure (scanned as rendered text) or a freeze record; every tracked file is on disk."""
    assert sorted(w.expected() - w.present()) == []
    assert w.unscannable() == []
    files = {p.relative_to(M09).as_posix() for p in w.scanned()}
    assert {f for f in w.expected() if f != "figures/figure_text.json"} <= files
    tracked = w.tracked()
    if tracked is not None:                 # every published (tracked) file is on disk
        assert tracked <= w.present()
        assert w.expected() <= tracked, "an expected file is not under version control"
    hyp = json.loads((RES / "hypotheses.json").read_text(encoding="utf-8"))
    assert len(hyp["sessions"]) == 6


def test_figure_text_covers_exactly_the_published_figures():
    rendered = w.rendered_text()
    pngs = w.figures()                      # every image in figures/, whatever its name
    assert set(rendered) == pngs, "figure_text.json must cover exactly the published figures"
    for f in w.FIGURES:
        assert len([k for k in rendered if f in k and rendered[k]]) == 1, f
    gallery = (M09 / "README.md").read_text(encoding="utf-8")
    for p in pngs:
        assert f"](figures/{p}.png)" in gallery, f"{p} is not embedded in the gallery"


def test_rendered_text_includes_tick_labels():
    """Ticks are captured after drawing: Figure G names every battle, Figure D its distance
    stations and Figure E its zones (review cycle 3, F.3)."""
    raw = json.loads((FIG / "figure_text.json").read_text(encoding="utf-8"))
    g = next(v for k, v in raw.items() if k.endswith("_G_cross_circuit"))
    hyp = json.loads((RES / "hypotheses.json").read_text(encoding="utf-8"))
    for sid in hyp["sessions"]:
        name = sid.split("_", 1)[1].replace("_Grand_Prix", "").replace("_", " ")
        assert sum(t.endswith(f"{name} {b}") for t in g for b in "ABC") == 3, sid
    d = next(v for k, v in raw.items() if k.endswith("_D_exit_to_straight"))
    assert {"0", "100", "200"} <= set(d) or {"0", "200", "400"} <= set(d)
    e = next(v for k, v in raw.items() if k.endswith("_E_repeated_laps"))
    assert {"Z1", "Z2"} <= set(e)


@pytest.mark.parametrize("remove", [
    "results/evidence_counts.csv",
    "results/sessions/2020_Tuscan_Grand_Prix/A/downstream_cohort_verdicts.csv",
    "results/sessions/2024_Bahrain_Grand_Prix/B",
    "figures/figure_text.json",
    "progress.md",
])
def test_inventory_check_detects_a_missing_file(tmp_path, remove):
    """The cycle-3 reviewer removed files and the old inventory still passed."""
    copy = tmp_path / "m09"
    shutil.copytree(M09, copy, ignore=shutil.ignore_patterns("*.png", "h2_items.csv",
                                                             "claims.json"))
    assert sorted(w.expected(copy) - w.present(copy)) == ["results/claims.json",
                                                          "results/h2_items.csv"]
    target = copy / remove
    shutil.rmtree(target) if target.is_dir() else target.unlink()
    missing = w.expected(copy) - w.present(copy)
    assert any(m == remove or m.startswith(remove + "/") for m in missing), remove


def test_inventory_check_detects_an_unscannable_file(tmp_path):
    copy = tmp_path / "m09"
    (copy / "results").mkdir(parents=True)
    (copy / "results" / "notes.txt").write_text("HAM gains 40 ms in Z3.", encoding="utf-8")
    assert w.unscannable(copy) == ["results/notes.txt"]


def test_an_extra_figure_is_seen_by_the_inventory(tmp_path):
    """Closure audit: an image not named m09_* escaped rendered-text coverage."""
    copy = tmp_path / "m09"
    (copy / "figures").mkdir(parents=True)
    (copy / "figures" / "appendix.png").write_bytes(b"\x89PNG")
    assert "appendix" in w.figures(copy)


def test_only_the_canonical_figure_text_file_is_exempt_from_the_scan(tmp_path):
    """Closure audit: a figure_text.json elsewhere in the chapter escaped the scan."""
    copy = tmp_path / "m09"
    for rel in ("figures/figure_text.json", "results/figure_text.json"):
        (copy / rel).parent.mkdir(parents=True, exist_ok=True)
        (copy / rel).write_text("{}", encoding="utf-8")
    assert [p.relative_to(copy).as_posix() for p in w.scanned(copy)] == [
        "results/figure_text.json"]


# ------------------------------------------------------------------ policy v2.0 on the figures
def _figure_lines(suffix):
    raw = json.loads((FIG / "figure_text.json").read_text(encoding="utf-8"))
    return next(v for k, v in raw.items() if k.endswith(suffix))


def test_figure_c_states_a_level_for_every_comparison_and_signs_only_resolved_ones():
    """Closure audit (F.2): Figure C printed signed envelopes for rows below conditional
    eligibility. Every comparison now carries its policy v2.0 level; a difference within
    resolution never shows a one-sided range; an Unavailable row shows no number."""
    rows = [s for s in _figure_lines("_C_corner_anatomy_Z1") if "\n   " in s and ": " in s
            and not s.startswith("quantity")]
    import pandas as pd
    pair = pd.read_csv(RES / "sessions" / "2020_Tuscan_Grand_Prix" / "A" / "phase_pair.csv")
    assert len(rows) == int(((pair.zone_id == 1) & (pair.observation == "measured")).sum())
    for s in rows:
        value, level = s.split("\n   ")
        assert level.split(" / ")[0] in ("Measured", "Exploratory", "Unavailable"), s
        if level.endswith("within resolution"):
            for lo, hi in re.findall(r"\[([+−-]?\d+\.\d), ([+−-]?\d+\.\d)\]", value):
                assert float(lo) <= 0 <= float(hi), s
        if level.startswith("Unavailable"):
            assert not re.search(r"\d", value.split(": ", 1)[1]), s


def test_the_published_panel_level_split_follows_the_level_rule():
    """Report section 9.4 and the policy state the panel split by evidence level. It is
    recomputed here from every phase_pair record with the figure code's own level rule
    (release review B1: 29 comparisons with no paired value are Unavailable)."""
    import pandas as pd
    from collections import Counter
    from m09_figures import deciding_lap_level, has_paired_value
    pair = pd.concat([pd.read_csv(f) for f in sorted((RES / "sessions").glob("*/*/phase_pair.csv"))])
    pair = pair.rename(columns=lambda c: c.replace("-", "_"))
    split = Counter()
    for r in pair.itertuples():
        if r.observation != "measured":
            split["not compared"] += 1
            continue
        level = deciding_lap_level(r.comparison, r.eligibility, r.measurement_status,
                                   has_value=has_paired_value(r))
        if level == "Measured":
            level += " (within resolution)" if r.comparison == "within_resolution" else ""
        split[level] += 1
    assert split == {"Measured": 558, "Measured (within resolution)": 943, "Exploratory": 324,
                     "Unavailable": 58, "not compared": 367}
    report = (M09 / "report.md").read_text(encoding="utf-8")
    assert "558 / 943 / 324 / 58 / 367" in report


def test_figure_d_labels_downstream_separations_exploratory_and_one_session():
    d = " ".join(" ".join(s.split()) for s in _figure_lines("_D_exit_to_straight"))
    assert "Exploratory" in d and "one session" in d
    assert "not evidence that the corner exit caused it" in d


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
