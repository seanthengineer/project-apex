"""M09.5C: the figure showcase follows amendment M09-A1 rule A1.5 (availability, never
results), and the panel-level scaffold renders."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import m09_figures as mf  # noqa: E402
import m09_panel as panel  # noqa: E402


def _state(tmp_path, monkeypatch, tables):
    monkeypatch.setattr(panel, "GEN", tmp_path)
    st = {"slots": {f"P{i}": {"session": f"S{i}"} for i in (1, 2, 3)}}
    (tmp_path / "state.json").write_text(json.dumps(st))
    for (sid, name), df in tables.items():
        d = tmp_path / sid / "tables" / "A"
        d.mkdir(parents=True, exist_ok=True)
        df.to_csv(d / f"{name}.csv", index=False)


def test_showcase_is_the_first_slot_with_battle_a_and_a_cohort(tmp_path, monkeypatch):
    one = pd.DataFrame({"x": [1]})
    _state(tmp_path, monkeypatch, {("S1", "phase_laps"): one, ("S2", "phase_laps"): one,
                                   ("S2", "cohort_verdicts"): one, ("S3", "phase_laps"): one,
                                   ("S3", "cohort_verdicts"): one})
    assert mf.showcase() == ("P2", "S2")


def test_showcase_falls_back_to_the_first_analysed_battle_a(tmp_path, monkeypatch):
    one = pd.DataFrame({"x": [1]})
    _state(tmp_path, monkeypatch, {("S2", "phase_laps"): one, ("S3", "phase_laps"): one})
    assert mf.showcase() == ("P2", "S2")


def test_showcase_none_without_analysed_battles(tmp_path, monkeypatch):
    _state(tmp_path, monkeypatch, {})
    assert mf.showcase() is None


# ------------------------------------------------------------------ F.2: direction only where gated
COL = {"A": "#c0392b", "B": "#1f5fa8"}


class _Ctx:
    """The parts of M09Ctx that figures D and E use, with known driver colours."""

    drv = {"A": "AAA", "B": "BBB"}
    lap = {"A": 1, "B": 2}
    col = COL
    ls = {"A": "-", "B": "--"}

    def pair_line(self):
        return "AAA lap 1 vs BBB lap 2"

    def cohort_scope(self, sid, b):
        return "every eligible lap of both drivers (AAA 4, BBB 3 laps)"

    def cohort_laps(self, sid, b):
        return {"A": 4, "B": 3}

    def figure(self, body_h, title, subtitle, foot="", scope=None):
        return mf.plain(body_h, title, subtitle, foot)

    def driver_handles(self):
        return []

    def driver_keys(self):
        return []

    def save(self, fig, name):
        self.fig = fig
        return name


def _downstream(direction):
    long = pd.DataFrame([dict(zone_id=4, zone="Z4", method="D", driver=d, lap_number=k, d_m=s,
                              speed_kmh=200 + s / 10)
                         for d, k in (("AAA", 1), ("AAA", 3), ("BBB", 2), ("BBB", 4))
                         for s in (0.0, 50.0, 100.0)])
    ver = pd.DataFrame(dict(zone_id=[4, 4, 4], d_m=[0.0, 50.0, 100.0],
                            verdict=["exceeds", "overlapping", "not_judged"],
                            direction=[direction, 0, 0]))
    prof = pd.DataFrame(dict(zone_id=[4], classification=["fades"]))
    return {"downstream_cohort_long": long, "downstream_cohort_verdicts": ver,
            "downstream_cohort_profiles": prof}


def _colours(fig):
    from matplotlib.collections import PathCollection
    from matplotlib.colors import to_hex
    out = []
    for ax in fig.axes:
        for pc in ax.collections:
            if isinstance(pc, PathCollection):
                out.append(tuple(to_hex(x) for x in (*pc.get_facecolors(), *pc.get_edgecolors())))
    return out


def test_figure_d_labels_a_downstream_separation_exploratory_in_the_higher_drivers_style(
        monkeypatch):
    """Publication policy v2.0: a downstream separation under all four methods is an
    Exploratory repeated observation from one session. It takes the higher driver's colour and
    role marker; a station that does not separate never takes a driver colour."""
    import matplotlib.pyplot as plt
    for direction, role in ((1, "A"), (-1, "B")):
        tables = _downstream(direction)
        monkeypatch.setattr(mf, "table", lambda sid, b, name, t=tables: t[name])
        c = _Ctx()
        mf.fig_d(c, "S1", "A", "tag")
        cols = _colours(c.fig)
        assert len(cols) == 3, "one marker per station verdict"
        assert COL[role] in cols[0], "the separation is not in the higher driver's colour"
        assert not {h for m in cols[1:] for h in m} & set(COL.values()), \
            "a station that does not separate takes a driver colour"
        text = " ".join(" ".join(t.get_text().split()) for t in c.fig.texts)
        assert "Exploratory" in text and "one session" in text
        assert "not evidence that the corner exit caused it" in text
        plt.close(c.fig)
    assert mf.downstream_marker("exceeds", 1, COL)["marker"] == "o"
    assert mf.downstream_marker("exceeds", -1, COL)["marker"] == "s"
    assert mf.downstream_marker("overlapping", 1, COL).get("facecolors") == "none"


# ------------------------------------------------------------------ Figure C evidence levels
def _row(comparison, eligibility, status="qualified", lo=-2.9, hi=-1.3, delta=-2.0,
         quantity="end_speed_kmh", unit="km/h"):
    return pd.Series(dict(comparison=comparison, eligibility=eligibility,
                          measurement_status=status, delta_low=lo, delta_high=hi, delta=delta,
                          quantity=quantity, unit=unit))


def test_deciding_lap_levels_follow_the_publication_policy():
    lvl = mf.deciding_lap_level
    assert lvl("robust", "conditional", "qualified_with_flags") == "Measured"
    assert lvl("within_resolution", "prohibited", "qualified") == "Measured"
    assert lvl("robust", "exploratory", "qualified") == "Exploratory"
    for comp in ("alignment_sensitive", "unsupported", "reversed"):
        assert lvl(comp, "exploratory", "not_assessed") == "Exploratory"
    for comp in ("robust", "alignment_sensitive", "unsupported", "within_resolution"):
        assert lvl(comp, "prohibited", "disqualified") == "Unavailable"
    # release review B1: a comparison with no paired value under any method is not a
    # meaningful comparison, so it is Unavailable, never Exploratory
    assert lvl("unsupported", "exploratory", "not_assessed", has_value=False) == "Unavailable"


def test_a_comparison_without_any_paired_value_is_withheld():
    nan = float("nan")
    row = _row("unsupported", "exploratory", "not_assessed", lo=nan, hi=nan, delta=nan)
    level, text = mf.deciding_lap_entry(row)
    assert level == "Unavailable" and "no paired value" in text
    assert not any(ch.isdigit() for ch in text)
    # one method value is enough for an Exploratory comparison
    row["delta_C"] = -1.5
    assert mf.deciding_lap_entry(row)[0] == "Exploratory"


def test_figure_c_entries_never_sign_a_difference_they_do_not_resolve():
    """The closure audit found signed envelopes on rows below conditional eligibility. Under
    policy v2.0: Unavailable rows print no number; a difference within resolution prints no
    one-sided range; an exploratory range is printed only with its level."""
    level, text = mf.deciding_lap_entry(_row("unsupported", "prohibited", "disqualified"))
    assert level == "Unavailable" and not any(ch.isdigit() for ch in text)
    level, text = mf.deciding_lap_entry(_row("within_resolution", "prohibited", lo=-2.0, hi=-1.6,
                                             quantity="approach_ref_speed_kmh"))
    assert level == "Measured" and "-2.0" not in text and "resolution" in text
    level, text = mf.deciding_lap_entry(_row("within_resolution", "prohibited", lo=-25.8, hi=15.0,
                                             quantity="lift", unit="m"))
    assert "no resolved difference" in text and "[-25.8, +15.0]" in text
    level, text = mf.deciding_lap_entry(_row("alignment_sensitive", "exploratory"))
    assert level == "Exploratory" and "[-2.9, -1.3]" in text and "some methods only" in text
    level, text = mf.deciding_lap_entry(_row("robust", "conditional", lo=-3.9, hi=-3.2,
                                             delta=-3.9))
    assert level == "Measured" and text.startswith("-3.9 km/h")


def _cohort(eligibility, n_b=3.0):
    return pd.DataFrame(dict(zone_id=[1], descriptor=["min_speed_kmh"], verdict=["exceeds"],
                             direction=[1.0], delta=[4.5], n_a=[4.0], n_b=[n_b],
                             laps_excluded=[0], eligibility=[eligibility]))


def _cells(fig):
    from matplotlib.colors import to_hex
    from matplotlib.patches import Rectangle
    ax = fig.axes[0]
    return ([to_hex(p.get_facecolor()) for p in ax.patches if isinstance(p, Rectangle)],
            [t.get_text() for t in ax.texts])


def test_figure_e_colours_a_driver_only_for_a_gated_contrast(monkeypatch):
    import matplotlib.pyplot as plt
    for elig, coloured in (("conditional", True), ("exploratory", False), ("prohibited", False)):
        monkeypatch.setattr(mf, "table", lambda sid, b, name, e=elig: _cohort(e))
        c = _Ctx()
        mf.fig_e(c, "S1", "A", "tag")
        faces, texts = _cells(c.fig)
        assert (COL["A"] in faces) is coloured, elig
        assert any("+4.5" in t for t in texts) is coloured, elig
        plt.close(c.fig)


def test_figure_e_marks_cells_that_use_fewer_laps_than_the_cohort(monkeypatch):
    import matplotlib.pyplot as plt
    monkeypatch.setattr(mf, "table", lambda sid, b, name: _cohort("conditional", n_b=2.0))
    c = _Ctx()
    mf.fig_e(c, "S1", "A", "tag")
    assert any("4 v 2" in t for t in _cells(c.fig)[1])
    plt.close(c.fig)
    monkeypatch.setattr(mf, "table", lambda sid, b, name: _cohort("conditional"))
    c = _Ctx()
    mf.fig_e(c, "S1", "A", "tag")
    assert not any(" v " in t for t in _cells(c.fig)[1])
    plt.close(c.fig)


def test_figure_text_records_drawn_tick_labels_and_skips_hidden_ones(tmp_path, monkeypatch):
    """figure_text.json must hold what a reader sees: tick labels are created only when the
    figure is drawn, and hidden labels are not shown (review cycle 3, F.3)."""
    import matplotlib.pyplot as plt
    monkeypatch.setattr(mf, "FIG", tmp_path)
    fig, ax = plt.subplots()
    ax.plot([0, 1, 2], [0, 1, 4])
    ax.set_yticks([0, 2, 4], ["low", "mid", "high"])
    plt.setp(ax.get_xticklabels(), visible=False)
    off = fig.add_axes([0.7, 0.7, 0.1, 0.1])
    off.plot([0, 1], [0, 1])
    off.axis("off")
    mf.save(fig, "ticks")
    got = mf.TEXTS["m09_ticks"]
    assert {"low", "mid", "high"} <= set(got)
    assert not [t for t in got if t.replace(".", "").replace("−", "").isdigit()], got


def test_figure_text_skips_ticks_outside_the_view_and_invisible_axes(tmp_path, monkeypatch):
    """The closure audit found undrawn out-of-range ticks and text of an invisible axes in the
    export. Only ticks inside the view interval are drawn, and hidden axes show nothing."""
    import matplotlib.pyplot as plt
    monkeypatch.setattr(mf, "FIG", tmp_path)
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    ax.set_xticks([0, 1, 5], ["zero", "one", "five"])
    ax.set_xlim(-0.1, 1.1)
    hidden = fig.add_axes([0.6, 0.6, 0.2, 0.2])
    hidden.set_title("hidden title")
    hidden.annotate("hidden note", (0.5, 0.5))
    hidden.set_visible(False)
    mf.save(fig, "range")
    got = mf.TEXTS["m09_range"]
    assert {"zero", "one"} <= set(got)
    assert "five" not in got and "hidden title" not in got and "hidden note" not in got


def test_panel_figure_scaffold_states_the_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(mf, "FIG", tmp_path)
    fig, top, bottom = mf.plain(2.0, "t", "s")
    texts = " ".join(t.get_text() for t in fig.texts)
    assert "not independently validated" in texts and "not a geometric apex" in texts
    assert "time differences are not findings" in texts
    assert 0 < bottom < top < 1
    assert mf.save(fig, "scaffold").exists()
