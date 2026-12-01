"""M08A G2 verifier (scripts/m08a_g2_verify.py): review cycle 2, finding 2. Equal row counts
must not hide an uneven method roster."""

import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
g2 = pytest.importorskip("m08a_g2_verify")


def table(path, methods_of_lap):
    rows = []
    for lap, methods in methods_of_lap.items():
        for m in methods:
            rows.append(dict(driver="X", lap_number=lap, mask="sf", method=m, e_s1=1.0,
                             e_s2=2.0, e_dur=1.0))
    pd.DataFrame(rows).to_csv(path, index=False)
    return path


def test_full_roster_passes(tmp_path):
    full = {lap: ("K0", "D") for lap in range(80)}
    j = g2.paired(table(tmp_path / "a.csv", full), table(tmp_path / "b.csv", full))
    assert len(j) == 160


def test_equal_row_counts_with_uneven_methods_are_rejected(tmp_path):
    uneven = {lap: ("K0", "D") for lap in range(78)}
    uneven[78] = ("K0", "K0-LO")          # 160 rows, but lap 78 lacks D
    uneven[79] = ("D", "K0", "D-all")
    a = table(tmp_path / "a.csv", uneven)
    with pytest.raises(SystemExit):
        g2.paired(a, a)
