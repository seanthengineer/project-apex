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


def test_figure_d_states_no_direction_for_downstream_contrasts(monkeypatch):
    """Downstream cohort contrasts have no eligibility determination, so a separated station
    is drawn identically whichever driver is higher, and never in a driver colour (F.2)."""
    import matplotlib.pyplot as plt
    seen = {}
    for direction in (1, -1):
        tables = _downstream(direction)
        monkeypatch.setattr(mf, "table", lambda sid, b, name, t=tables: t[name])
        c = _Ctx()
        mf.fig_d(c, "S1", "A", "tag")
        cols = _colours(c.fig)
        assert len(cols) == 3, "one marker per station verdict"
        assert not {h for m in cols for h in m} & set(COL.values()), "a driver colour marks a contrast"
        text = " ".join(t.get_text() for t in c.fig.texts)
        assert "higher driver" not in text and "direction" in text
        assert "one session" in text
        seen[direction] = cols
        plt.close(c.fig)
    assert seen[1] == seen[-1], "the marker depends on the direction"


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


def test_panel_figure_scaffold_states_the_limits(tmp_path, monkeypatch):
    monkeypatch.setattr(mf, "FIG", tmp_path)
    fig, top, bottom = mf.plain(2.0, "t", "s")
    texts = " ".join(t.get_text() for t in fig.texts)
    assert "not independently validated" in texts and "not a geometric apex" in texts
    assert "time differences are not findings" in texts
    assert 0 < bottom < top < 1
    assert mf.save(fig, "scaffold").exists()
