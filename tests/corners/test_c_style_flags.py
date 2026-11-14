"""Identity colours (apex.corners.style), flag-exposure summary, and the separation of the
primary and supplemental M04 publication folders."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from apex.corners import style as S
from apex.corners.flags import exposure_summary

ROOT = Path(__file__).resolve().parents[2]
CHAP = ROOT / "docs/research/m04"
SUPP = CHAP / "supplemental/c-law-bor"


# ------------------------------------------------------------------ colour maths
def test_contrast_and_delta_e_basics():
    assert S.contrast_ratio("#000000", "#ffffff") == pytest.approx(21.0, rel=1e-3)
    assert S.delta_e("#ed1131", "#ed1131") == pytest.approx(0.0, abs=1e-9)
    assert S.delta_e("#13a58b", "#ed1131") == pytest.approx(S.delta_e("#ed1131", "#13a58b"))
    # deuteranopia collapses red-green separation, so the simulated distance is smaller
    assert S.delta_e("#d62728", "#2ca02c", "deutan") < S.delta_e("#d62728", "#2ca02c")


def test_registry_rejects_unknown_team_or_season():
    assert S.team_colour("Ferrari", 2026) == "#ED1131"
    with pytest.raises(KeyError, match="no registered identity colour"):
        S.team_colour("Brabham", 2026)
    with pytest.raises(KeyError):
        S.team_colour("Ferrari", 1999)


@pytest.mark.parametrize("team", sorted(S.TEAM_COLOURS[2026]))
def test_plot_variants_reach_contrast_and_keep_hue(team):
    off = S.team_colour(team, 2026)
    p = S.plot_variant(off)
    assert S.contrast_ratio(p) >= 3.0
    if S.contrast_ratio(off) >= 3.0:
        assert p.lower() == off.lower()            # never altered without need
    else:
        a, b = S.oklab(off), S.oklab(p)
        if np.hypot(a[1], a[2]) > 0.02:            # chromatic: hue angle preserved
            ha, hb = np.arctan2(a[2], a[1]), np.arctan2(b[2], b[1])
            assert abs(np.angle(np.exp(1j * (ha - hb)))) < np.deg2rad(4)
        assert b[0] < a[0]                          # only darkened


def test_pair_style_for_the_m04_pairs_and_team_mates():
    ps = S.pair_style("Mercedes", "Ferrari", 2026)
    assert not ps.fallback and ps.de_normal >= S.MIN_DE_NORMAL
    assert ps.de_cvd_min >= S.MIN_DE_CVD
    assert ps.colour["B"] == "#ed1131" and ps.colour["A"] != "#00d7b6"
    assert ps.marker["A"] != ps.marker["B"]
    ps = S.pair_style("Racing Bulls", "Audi", 2026)
    assert not ps.fallback and ps.de_cvd_min >= S.MIN_DE_CVD
    mates = S.pair_style("Mercedes", "Mercedes", 2026)   # team-mates: same official colour
    assert mates.fallback and mates.linestyle["B"] != "-"
    assert mates.de_normal >= S.MIN_DE_NORMAL
    assert S.contrast_ratio(mates.colour["B"]) >= 3.0


# ------------------------------------------------------------------ flag summary
def _exposure_rows():
    return pd.DataFrame([
        dict(driver="X lap 3", sector=5, flag="DOUBLE YELLOW", span_start_m=870.0,
             span_end_m=1610.0, clearance_s=0.0, exposed=True),
        dict(driver="X lap 3", sector=4, flag="YELLOW", span_start_m=530.0,
             span_end_m=1335.0, clearance_s=0.0, exposed=True),
        dict(driver="X lap 3", sector=9, flag="YELLOW", span_start_m=3000.0,
             span_end_m=3100.0, clearance_s=12.5, exposed=False),
        dict(driver="Y lap 7", sector=5, flag="YELLOW", span_start_m=870.0,
             span_end_m=1610.0, clearance_s=6.0, exposed=False),
        dict(driver="Y lap 7", sector=2, status="sector not mapped"),
    ])


def test_exposure_summary_merges_spans_and_reports_clearance():
    s = exposure_summary(_exposure_rows())
    assert list(s["exposed"]) == ["X lap 3"]
    x = s["exposed"]["X lap 3"]
    assert x["sectors"] == [(4, "YELLOW"), (5, "DOUBLE YELLOW")]
    assert x["spans_m"] == [(530.0, 1610.0)]                 # overlapping spans merged
    assert s["clearance_s"] == {"X lap 3": 12.5, "Y lap 7": 6.0}
    assert s["n_intervals"] == 4                              # unmapped row ignored


def test_exposure_summary_keeps_disjoint_spans_and_handles_empty():
    rows = _exposure_rows()
    rows.loc[0, ["span_start_m", "span_end_m"]] = [2000.0, 2100.0]
    assert exposure_summary(rows)["exposed"]["X lap 3"]["spans_m"] == [(530.0, 1335.0),
                                                                        (2000.0, 2100.0)]
    for empty in (None, pd.DataFrame()):
        assert exposure_summary(empty) == {"exposed": {}, "clearance_s": {}, "n_intervals": 0}


# ------------------------------------------------------------------ publication folders
def _figures_module():
    spec = importlib.util.spec_from_file_location("m04_figures", ROOT / "scripts/m04_figures.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_each_battle_publishes_to_its_own_folder():
    mod = _figures_module()
    assert mod.chapter_dir("A", {"A": "RUS", "B": "LEC"}) == CHAP
    c = mod.chapter_dir("C", {"A": "LAW", "B": "BOR"})
    assert c == SUPP and c != CHAP
    assert mod.chapter_dir("B", {"A": "COL", "B": "BEA"}) != c


@pytest.mark.skipif(not SUPP.exists(), reason="supplemental M04 comparison not published")
def test_published_pairs_are_distinct_and_complete():
    figs = sorted(p.name for p in (CHAP / "figures").glob("m04_*.png"))
    assert len(figs) == 7
    assert sorted(p.name for p in (SUPP / "figures").glob("m04_*.png")) == figs
    prim = pd.read_csv(CHAP / "results/selected_laps.csv").set_index("role")
    supp = pd.read_csv(SUPP / "results/selected_laps.csv").set_index("role")
    assert prim.battle_id.str.endswith(":A").all() and supp.battle_id.str.endswith(":C").all()
    assert set(prim.driver) == {"RUS", "LEC"} and set(supp.driver) == {"LAW", "BOR"}
    # the yellow-flag context that the supplemental figures must carry
    s = exposure_summary(pd.read_csv(SUPP / "results/flag_exposure.csv"))
    assert list(s["exposed"]) == ["LAW lap 9"]
    assert exposure_summary(pd.read_csv(CHAP / "results/flag_exposure.csv"))["exposed"] == {}
    assert not (SUPP / "results/baku_heldout_summary.csv").exists()   # session-level, once


@pytest.mark.skipif(not (CHAP / "results/reference_length_check.csv").exists(),
                    reason="reference-length check not published")
def test_reference_length_check_matches_the_published_reference():
    t = pd.read_csv(CHAP / "results/reference_length_check.csv")
    b = t[t.circuit == "Baku"].set_index("quantity").value
    cal = pd.read_csv(CHAP / "results/calibration_summary.csv").iloc[0]
    assert b["reference_length"] == pytest.approx(cal.reference_length_m, abs=0.01)
    assert b["shortfall"] == pytest.approx(b["published_centreline_length"]
                                           - b["reference_length"], abs=1e-6)
    # independent distances agree with the reference far better than with the published value
    for q in ("speed_integrated_median", "position_xy_chord_median"):
        assert abs(b[q] - b["reference_length"]) < 10.0
    assert b["reference_length_fit_max"] - b["reference_length_fit_min"] < 2.0
