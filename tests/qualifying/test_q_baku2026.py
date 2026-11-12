"""Baku 2026 benchmark (M03 development session).

Expected values come from the minimal benchmark file data/baku2026_benchmark.json (battle-level
values only; the full official classification is not redistributed).
- The session tests need the local FastF1 cache (git-ignored); they are skipped without it,
  so CI exercises the synthetic tests only.
- The 88-field FIA cross-check additionally needs a local, git-ignored transcription of FIA
  Doc 51 (data/reference/fia/local/); it is skipped without it.
"""

import json
from pathlib import Path

import pandas as pd
import pytest

from apex.qualifying import (
    ComparisonRequest,
    analyse_qualifying,
    assign_segments,
    compare_classifications,
    knockout_format,
    match_deletions,
    normalize_classification,
    parse_deletion_messages,
    validity_audit,
)
from apex.qualifying.classification import classification_from_fia_transcription

ROOT = Path(__file__).resolve().parents[2]
BENCH = json.loads((Path(__file__).parent / "data/baku2026_benchmark.json").read_text("utf-8"))
CACHE = ROOT / "data/cache/2026/2026-09-26_Azerbaijan_Grand_Prix/2026-09-25_Qualifying"
FIA_LOCAL = ROOT / "data/reference/fia/local/2026_azerbaijan_q_final_classification_doc51.csv"
SEGS = ("Q1", "Q2", "Q3")
SUPP = [ComparisonRequest("Q3", "LEC", "PIA", "P2 vs P3", "1 ms official margin", "owner")]
GMT = pd.Timedelta(4, unit="h")
needs_cache = pytest.mark.skipif(not CACHE.exists(),
                                 reason="local FastF1 cache for Baku 2026 Q not present")


def _key(b):
    return b.category if b.primary else b.battle_id.split(":")[-1]


def test_benchmark_file_is_internally_consistent():
    for k, b in BENCH["battles"].items():
        ta, tb = b["official_ms"]
        assert tb - ta == b["margin_ms"] >= 0, k
        assert b["ranks"][1] == b["ranks"][0] + 1


@pytest.fixture(scope="module")
def baku():
    from apex.qualifying import fastf1_adapter as fa

    s = fa.load_session(2026, "Azerbaijan Grand Prix", "Q", cache_dir=ROOT / "data/cache",
                        offline=True)
    cls = normalize_classification(fa.classification_from_session(s), SEGS)
    laps = fa.laps_from_session(s)
    laps["segment"] = assign_segments(laps, fa.segment_starts(s, SEGS))
    dele = match_deletions(parse_deletion_messages(fa.race_control_frame(s), fa.gmt_offset(s)),
                           laps)
    return dict(session=s, cls=cls, laps=laps, dele=dele, audit=validity_audit(laps, dele))


def _with_benchmark_set_times(cls):
    """Attach the FIA set times recorded for the battle laps only (others stay unknown)."""
    out = cls.copy()
    for seg in SEGS:
        out[f"{seg}_set_utc"] = pd.Series(pd.NaT, index=out.index, dtype="datetime64[ns, UTC]")
    for b in BENCH["battles"].values():
        for num, hhmmss in zip(b["car_numbers"], b["fia_set_local"]):
            t = (pd.Timestamp(f"2026-09-25 {hhmmss}") - GMT).tz_localize("UTC")
            out.loc[out.driver_number == num, f"{b['segment']}_set_utc"] = t
    return out


@needs_cache
def test_baku_battles_and_segment_independence(baku):
    a = analyse_qualifying(baku["cls"], knockout_format(22, season=2026), session_label="baku",
                           supplemental=SUPP)
    for b in a.battles:
        exp = BENCH["battles"][_key(b)]
        assert [b.driver_a, b.driver_b] == exp["drivers"]
        assert [b.rank_a, b.rank_b] == exp["ranks"] and b.margin_ms == exp["margin_ms"]
        assert [b.time_a_ms, b.time_b_ms] == exp["official_ms"]
    assert a.issues == []
    q1 = a.segment_ranks["Q1"].set_index("driver")
    for drv, exp in BENCH["segment_independence"].items():
        assert q1.loc[drv, "segment_rank"] == exp["q1_rank"]
        assert q1.loc[drv, "official_position"] == exp["final_position"]
    q2 = a.segment_ranks["Q2"].set_index("driver")
    assert not q2.loc["ANT", "timed"]


@needs_cache
def test_baku_lap_evidence(baku):
    laps, dele = baku["laps"], baku["dele"]
    counts = BENCH["session_counts"]
    assert (laps.segment == laps.provider_segment).all()
    assert len(dele) == counts["rc_deletion_messages"] and dele.lap_number.notna().all()
    assert set(dele.rc_lap_offset) == {counts["rc_lap_minus_fastf1_lap"]}
    a = analyse_qualifying(_with_benchmark_set_times(baku["cls"]),
                           knockout_format(22, season=2026), session_label="baku",
                           audit=baku["audit"], supplemental=SUPP)
    assert len(a.selections) == counts["official_segment_times"]
    assert {x.status for x in a.selections.values()} == {"matched"}
    for b in a.battles:
        exp = BENCH["battles"][_key(b)]
        assert [b.lap_a.lap_number, b.lap_b.lap_number] == exp["fastf1_laps"]
        assert b.lap_a.set_time_check == b.lap_b.set_time_check == "confirmed"
        assert b.status == "confirmed"
        assert b.lap_evidence == "exact lap time + official set time"


@needs_cache
@pytest.mark.skipif(not FIA_LOCAL.exists(), reason="local FIA Doc 51 transcription not present")
def test_baku_full_fia_crosscheck(baku):
    fia = classification_from_fia_transcription(
        pd.read_csv(FIA_LOCAL, dtype={"driver_number": str}), local_date="2026-09-25",
        gmt_offset=GMT, segments=SEGS)
    c = compare_classifications(baku["cls"], fia, SEGS)
    assert len(c) == 88 and c.agree.all()
