"""M09.5A: hypothesis evaluation (H1-H3 decision rule, M09-A1 details) and target_for
(target-lap integrity of a lap outside the eligible panel). Synthetic known answers."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
from test_m09_cohort import desc
from test_m09_phases import make_lap

from apex.corner_analysis.cohort import CohortResult
from apex.corner_analysis.hypotheses import (
    cluster_bootstrap,
    evaluate,
    h1_items,
    h2_items,
    h3_items,
)
from apex.corner_analysis.session import PreparedSession
from apex.integrity.target import target_lap_integrity


def items(n_clusters, per, p1, p0, cluster="session"):
    rows = []
    for c in range(n_clusters):
        for i in range(per):
            rows.append({cluster: f"c{c}", "cls": 1, "outcome": int(i < round(p1 * per))})
            rows.append({cluster: f"c{c}", "cls": 0, "outcome": int(i < round(p0 * per))})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ decision rule
def test_pass_fail_inconclusive_known_answers():
    r = evaluate("H2", items(6, 4, 1.0, 0.0))
    assert r.verdict == "PASS" and r.estimate == 1.0 and (r.low, r.high) == (1.0, 1.0)
    r = evaluate("H2", items(6, 4, 0.0, 1.0))
    assert r.verdict == "FAIL" and r.estimate == -1.0
    r = evaluate("H2", items(6, 4, 0.5, 0.5))
    assert r.verdict == "INCONCLUSIVE" and r.estimate == 0.0 and r.low <= 0 <= r.high
    assert r.n_clusters == 6 and r.n_class1 == r.n_class0 == 24


def test_not_evaluable_thresholds():
    assert evaluate("H2", items(3, 10, 1.0, 0.0)).verdict == "NOT EVALUABLE"   # 3 sessions
    assert evaluate("H2", items(5, 3, 1.0, 0.0)).verdict == "NOT EVALUABLE"    # 15 per class
    assert evaluate("H2", items(5, 4, 1.0, 0.0)).verdict == "PASS"             # 20 per class
    h1 = items(7, 4, 1.0, 0.0, cluster="battle")
    assert evaluate("H1", h1).verdict == "NOT EVALUABLE"                       # 7 battles
    assert evaluate("H1", items(8, 3, 1.0, 0.0, cluster="battle")).verdict == "PASS"
    assert evaluate("H3", pd.DataFrame(columns=["session", "cls", "outcome"])).verdict \
        == "NOT EVALUABLE"


def test_resamples_without_both_classes_make_it_not_evaluable():
    # class 1 lives in a single session out of 10: about 35 % of resamples lack it
    rows = [dict(session="c0", cls=1, outcome=1) for _ in range(20)]
    rows += [dict(session=f"c{c}", cls=0, outcome=0) for c in range(10) for _ in range(3)]
    r = evaluate("H2", pd.DataFrame(rows))
    assert r.verdict == "NOT EVALUABLE" and r.defined_fraction < 0.95


def test_bootstrap_is_deterministic_and_clustered():
    it = items(6, 5, 0.6, 0.4)
    assert cluster_bootstrap(it, "session") == cluster_bootstrap(it, "session")
    # duplicating every item inside its cluster leaves the clustered interval unchanged
    dup = pd.concat([it, it], ignore_index=True)
    a, b = cluster_bootstrap(it, "session"), cluster_bootstrap(dup, "session")
    assert a[0] == pytest.approx(b[0]) and a[1] == pytest.approx(b[1])


# ------------------------------------------------------------------ item tables
def _cohort(d):
    rec = []
    for (drv, lap), _ in d.groupby(["driver", "lap_number"]):
        rec.append(dict(driver=drv, lap=lap, zone_id=1, quantity="brake_on",
                        measurement_status="qualified"))
    return CohortResult("A", ("AAA", "BBB"), "complete", descriptors=d,
                        lap_records=pd.DataFrame(rec))


def _pair(comparison):
    return pd.DataFrame([dict(zone_id=1, quantity="brake_on", comparison=comparison)])


def _laps(va, vb, status="qualified_with_flags"):
    return pd.DataFrame([dict(role="A", zone_id=1, quantity="brake_on",
                              measurement_status=status, value_D=va),
                         dict(role="B", zone_id=1, quantity="brake_on",
                              measurement_status=status, value_D=vb)])


def test_h1_items_use_only_the_other_laps_and_the_primary_sign():
    # laps 1-4 separate (A earlier); lap 5 of each driver is the deciding lap
    d = desc([1000, 1002, 1001, 1003, 1100], [1020, 1022, 1021, 1019, 900])
    deciding = {"A": ("AAA", 5), "B": ("BBB", 5)}
    it = h1_items("S", "A", _pair("robust"), _laps(1000.0, 1020.0), _cohort(d), deciding)
    assert len(it) == 1 and it.iloc[0].cls == 1 and it.iloc[0].outcome == 1
    # the deciding-lap direction disagrees with the cohort: not repeated
    it = h1_items("S", "A", _pair("robust"), _laps(1030.0, 1020.0), _cohort(d), deciding)
    assert it.iloc[0].outcome == 0
    # a not-robust comparison is class 0; an unfit measurement is excluded
    it = h1_items("S", "A", _pair("within_resolution"), _laps(1000.0, 1020.0), _cohort(d),
                  deciding)
    assert it.iloc[0].cls == 0
    assert not len(h1_items("S", "A", _pair("robust"), _laps(1000.0, 1020.0, "not_assessed"),
                            _cohort(d), deciding))
    assert not len(h1_items("S", "A", _pair("reversed"), _laps(1000.0, 1020.0), _cohort(d),
                            deciding))


def test_h2_items_split_at_the_session_median():
    rec = pd.DataFrame([dict(session="S", driver="A", lap=i, zone_id=1, quantity="brake_on",
                             use="event_location",
                             alignment="spread_disclosed" if i < 2 else "agree",
                             event_speed_kmh=float(100 + 50 * i)) for i in range(4)]
                       + [dict(session="S", driver="A", lap=9, zone_id=1, quantity="lift",
                               use="event_location", alignment="insufficient_support",
                               event_speed_kmh=80.0)])
    it = h2_items(rec)
    assert len(it) == 4                                   # insufficient support excluded
    assert it.session_median_kmh.iloc[0] == 175.0
    assert list(it.cls) == [1, 1, 0, 0] and list(it.outcome) == [1, 1, 0, 0]


def test_h3_items_known_answers():
    v = pd.DataFrame([dict(zone_id=1, d_m=0.0, verdict="exceeds", direction=1),
                      dict(zone_id=1, d_m=200.0, verdict="exceeds", direction=1),
                      dict(zone_id=2, d_m=0.0, verdict="overlapping", direction=0),
                      dict(zone_id=2, d_m=200.0, verdict="exceeds", direction=-1),
                      dict(zone_id=3, d_m=0.0, verdict="exceeds", direction=1),
                      dict(zone_id=3, d_m=200.0, verdict="unsupported", direction=0)])
    it = h3_items("S", "A", v).set_index("zone_id")
    assert it.loc[1].cls == 1 and it.loc[1].outcome == 1
    assert it.loc[2].cls == 0 and it.loc[2].outcome == 1
    assert 3 not in it.index


# ------------------------------------------------------------------ target_for (M09-A1)
def _session(n_panel):
    laps, rows = {}, []
    for i in range(n_panel + 1):
        tel, _ = make_lap(10.0 + 0.05 * i, driver="AAA" if i % 2 else "BBB", lap=i + 1)
        key = (tel.meta["driver"], i + 1)
        laps[key] = tel
        rows.append(dict(driver=key[0], lap_number=key[1], eligible=i < n_panel))
    store = SimpleNamespace(laps=laps, eligibility=pd.DataFrame(rows))
    return PreparedSession(SimpleNamespace(context={"store": store})), list(laps)


def test_target_for_judges_an_outside_lap_against_the_unchanged_panel():
    ps, keys = _session(7)
    panel, outside = keys[:7], keys[7]
    before = dict(ps.target())
    got = ps.target_for(outside)
    direct = target_lap_integrity([ps.store.laps[k].raw for k in panel]
                                  + [ps.store.laps[outside].raw])[-1]
    assert got == direct
    assert ps.target() == before and outside not in ps.target()     # panel unchanged
    assert ps.target_for(panel[0]) is before[panel[0]]               # panel lap: as before
    assert got.assessed


def test_target_for_with_a_thin_panel_is_never_a_pass():
    ps, keys = _session(3)                    # 3 panel laps + 1 < M08 min_laps (5)
    t = ps.target_for(keys[3])
    assert t is not None and not t.assessed
    assert ps.target_for(("ZZZ", 99)) is None
    assert np.isnan(t.min_support)
