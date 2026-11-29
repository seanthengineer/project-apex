"""M07 acceptance figure: every battle's status under the original frozen rules and under
amendment A1, with eligibility marked.

Inputs (both written by scripts/m07_verification.py matrix):
    docs/research/m07/results/evidence_matrix_original.csv   the original assessment (13 sessions)
    docs/research/m07/results/evidence_matrix.csv            the amended assessment (20 sessions)
Output:
    docs/research/m07/figures/m07_acceptance_matrix.png

Run from the repository root:  python scripts/m07_acceptance_figure.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "docs" / "research" / "m07" / "results"
OUT = ROOT / "docs" / "research" / "m07" / "figures" / "m07_acceptance_matrix.png"

SURFACE, INK, INK2, MUTED, GRID = "#fcfcfb", "#1d1d1f", "#46464b", "#77777c", "#e4e4e0"
STATUS = {"complete": ("#2e7d5b", "#ffffff", "C"), "limited": ("#d9a21b", INK, "L"),
          "rejected": ("#b3261e", "#ffffff", "R")}


def rate(d: pd.DataFrame) -> str:
    """'c of e = r %' for complete among eligible battles."""
    el = d[d.eligible.astype(bool)]
    c, e = int((el.status == "complete").sum()), int(len(el))
    return f"{c} of {e} = {100 * c / e:.1f} %" if e else "no eligible battles"


def main():
    orig = pd.read_csv(RES / "evidence_matrix_original.csv")
    new = pd.read_csv(RES / "evidence_matrix.csv")
    sessions = new[["year", "event", "location", "role"]].drop_duplicates().reset_index(drop=True)
    n = len(sessions)
    prospective = sessions.role.str.startswith("prospective").to_numpy()
    n_orig = int((~prospective).sum())

    fig = plt.figure(figsize=(10.5, 0.34 * n + 3.3), facecolor=SURFACE)
    ax = fig.add_axes((0.25, 0.17, 0.72, 0.68))
    ax.set_facecolor(SURFACE)
    gap = 0.9                                   # space between the two rule sets
    cols = [(0, "A"), (1, "B"), (2, "C")]
    x_new = 3 + gap

    def cell(x, y, rec):
        if rec is None:                 # a prospective session: no original assessment
            return
        fill, txt, letter = STATUS[rec.status]
        ok = bool(rec.eligible)
        ax.add_patch(FancyBboxPatch((x + 0.08, y + 0.1), 0.84, 0.8,
                                    boxstyle="round,pad=0,rounding_size=0.12",
                                    facecolor=fill if ok else SURFACE, edgecolor=fill, lw=1.4,
                                    hatch=None if ok else "////"))
        ax.text(x + 0.5, y + 0.5, letter, ha="center", va="center", fontsize=8.6,
                fontweight="bold", color=txt if ok else fill,
                bbox=None if ok else dict(boxstyle="round,pad=0.18", fc=SURFACE, ec="none"))

    for i, s in sessions.iterrows():
        y = n - 1 - i + (0 if prospective[i] else 0.45)
        ax.text(-0.15, y + 0.5, f"{s.year} {s.location}", ha="right", va="center", fontsize=8.4,
                color=INK2 if prospective[i] else INK)
        o = orig[(orig.year == s.year) & (orig.event == s.event)].set_index("battle")
        m = new[(new.year == s.year) & (new.event == s.event)].set_index("battle")
        for j, b in cols:
            cell(j, y, o.loc[b] if b in o.index else None)
            cell(x_new + j, y, m.loc[b] if b in m.index else None)
    top = n + 0.45
    for x0, title in ((0, "Original frozen rules"), (x_new, "Amendment A1")):
        ax.text(x0 + 1.5, top + 0.95, title, ha="center", va="bottom", fontsize=10,
                fontweight="bold", color=INK)
        for j, b in cols:
            ax.text(x0 + j + 0.5, top + 0.25, b, ha="center", va="bottom", fontsize=8.6,
                    color=INK2)
    n_pro = n - n_orig
    ax.axhline(n_pro + 0.22, color=GRID, lw=1.0)
    # one caption in the empty original-rules area of the prospective block
    ax.text(1.5, n_pro / 2, "Prospective sessions,\nfirst opened after amendment A1\nwas "
            "frozen: not in the original\nassessment", ha="center", va="center", fontsize=8,
            color=MUTED, style="italic", linespacing=1.4)
    ax.set_xlim(-0.1, x_new + 3.1)
    ax.set_ylim(-0.1, top + 1.5)
    ax.axis("off")

    pro = new.role.str.startswith("prospective")
    r0, r1, r2, r3 = rate(orig), rate(new[~pro]), rate(new[pro]), rate(new)
    fig.text(0.012, 0.985, "M07 acceptance: status of every battle", fontsize=14,
             fontweight="bold", color=INK, va="top")
    fig.text(0.012, 0.95, "A: pole battle (Q3).  B: last through Q2 against first eliminated.  "
             "C: last through Q1 against first eliminated.\nFilled: eligible under E1 to E4 "
             "(FIA-verified result, valid deciding laps, adequate telemetry, markers and race "
             "control).\nHatched: ineligible, reported but outside the primary figure.",
             fontsize=8.2, color=INK2, va="top", linespacing=1.35)
    fig.legend(handles=[Patch(facecolor=STATUS[k][0], edgecolor=STATUS[k][0],
                              label=f"{STATUS[k][2]} = {k}") for k in STATUS]
               + [Patch(facecolor=SURFACE, edgecolor=MUTED, hatch="////", label="ineligible")],
               loc="lower left", bbox_to_anchor=(0.012, 0.085), ncol=4, frameon=False,
               fontsize=8.2)
    fig.text(0.012, 0.012,
             f"Primary figure, complete among eligible battles. Original rules (13 sessions): "
             f"{r0}, preserved as recorded.\nAmendment A1: original 13 sessions {r1}; "
             f"prospective 7 sessions {r2}; all 20 sessions {r3} (target 90 %).\n"
             "Source: FastF1 qualifying sessions "
             "2019 to 2026 and FIA Final Qualifying Classifications. Development data, one lap "
             "per driver per battle. Project APEX M07.",
             fontsize=7.6, color=MUTED, va="bottom", linespacing=1.35)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=160, facecolor=SURFACE)
    print(OUT)


if __name__ == "__main__":
    main()
