"""FIA classification verification (M07 remediation): parser, classification, field checks.

The sheet below is synthetic (invented names, numbers and times) in the printed layout of the
FIA Final Qualifying Classification as read by ``pdftotext -raw``. No FIA document is used.
"""
from pathlib import Path

import pandas as pd
import pytest

from apex.comparison import engine
from apex.comparison.fia import (
    FIA_LOCAL,
    REGISTRY,
    FiaSource,
    fia_classification,
    load_registry,
    unavailable,
    verify,
)
from apex.qualifying.classification import normalize_classification
from apex.qualifying.fia_document import FiaParseError, parse_classification, parse_header
from apex.qualifying.rules import KnockoutFormat, SegmentRule

SHEET = """2030 TEST GRAND PRIX
From The Stewards
Document 41
Date 01 June 2030
Time 18:35
Title Final Qualifying Classification
Description Timing Sheet
NO DRIVER NAT ENTRANT Q1 LAPS % TIME Q2 LAPS TIME Q3 LAPS TIME
1 11 Ann ALPHA Team One 1:30.500 5 100.000 15:10:00 1:30.000 5 15:30:00 1:29.000 5 15:50:00
2 22 Bob BRAVO Team Two 1:30.600 5 100.110 15:11:00 1:30.100 5 15:31:00 1:29.500 5 15:51:00
3 33 Cy CHARLIE Team Three 1:30.700 5 100.221 15:12:00 1:30.200 5 15:32:00
4 44 Di DE LTA Team Four 1:30.800 5 100.331 15:13:00 1:30.300 5 15:33:00
5 55 Ed ECHO Team Five 1:30.900 5 100.442 15:14:00
6 66 Flo FOXTROT Team Six 1:30.900 5 100.442 15:15:00
NOT CLASSIFIED - 107% TIME 1:36.835
77 Gus GOLF Team Seven 1:40.000 3 110.497 15:16:00
POLE POSITION LAP
11 Ann ALPHA Team One 1:29.000 230.000 KM/H
"""
FMT = KnockoutFormat("test knockout, 7 entrants", 7,
                     (SegmentRule("Q1", 4), SegmentRule("Q2", 2), SegmentRule("Q3", None)))
GMT = pd.Timedelta(9, unit="h")
START = pd.Timestamp("2030-06-01 06:00:00", tz="UTC")           # 15:00 local
NAMES = {"11": ("Ann Alpha", "Alpha"), "22": ("Bob Bravo", "Bravo"),
         "33": ("Cy Charlie", "Charlie"), "44": ("Di De Lta", "De Lta"),
         "55": ("Ed Echo", "Echo"), "66": ("Flo Foxtrot", "Foxtrot"),
         "77": ("Gus Golf", "Golf")}
SRC = FiaSource(2030, "Test Grand Prix", 41, "Final Qualifying Classification", "01 June 2030",
                "18:35", "https://example.invalid/doc.pdf", "0" * 64, "2030-06-02T00:00:00Z",
                "x.parsed.csv", "synthetic")


def _provider(changes=None):
    rows = []
    for k, (num, code) in enumerate([("11", "ALP"), ("22", "BRA"), ("33", "CHA"), ("44", "DEL"),
                                     ("55", "ECH"), ("66", "FOX"), ("77", "GOL")], start=1):
        rows.append(dict(driver=code, driver_number=num, team=f"T{k}", position=k))
    df = pd.DataFrame(rows)
    df["Q1_ms"] = [90500, 90600, 90700, 90800, 90900, 90900, 100000]
    df["Q2_ms"] = [90000, 90100, 90200, 90300, None, None, None]
    df["Q3_ms"] = [89000, 89500, None, None, None, None, None]
    for (num, col), v in (changes or {}).items():
        df.loc[df.driver_number == num, col] = v
    return normalize_classification(df, ("Q1", "Q2", "Q3"))


def _run(sheet=SHEET, provider=None, names=NAMES):
    parsed = parse_classification(sheet)
    p = provider if provider is not None else _provider()
    fia = fia_classification(parsed, p, gmt_offset=GMT, session_start_utc=START)
    return verify(p, parsed, fia, FMT, names, SRC), fia


# ------------------------------------------------------------------------------ parser
def test_parser_reads_header_rows_and_unclassified_section():
    h = parse_header(SHEET)
    assert (h["document"], h["published_date"], h["published_time"]) == (41, "01 June 2030",
                                                                          "18:35")
    assert h["title"] == "Final Qualifying Classification"
    df = parse_classification(SHEET)
    assert len(df) == 7 and df.classified.tolist() == [True] * 6 + [False]
    r = df.set_index("driver_number")
    assert r.loc["11", "q3"] == "1:29.000" and r.loc["11", "q3_set_local"] == "15:50:00"
    assert r.loc["33", "q2_laps"] == 5 and pd.isna(r.loc["33", "q3"])
    assert r.loc["77", "section"].startswith("NOT CLASSIFIED") and pd.isna(r.loc["77", "position"])
    assert r.loc["44", "name_entrant"] == "Di DE LTA Team Four"


def test_parser_accepts_sheets_without_the_percentage_column_and_status_words():
    sheet = SHEET.replace(" 100.000 15:10:00", " 15:10:00").replace(
        "3 33 Cy CHARLIE Team Three 1:30.700 5 100.221 15:12:00 1:30.200 5 15:32:00",
        "3 33 Cy CHARLIE Team Three 1:30.700 5 100.221 15:12:00 DNS 2")
    r = parse_classification(sheet).set_index("driver_number")
    assert r.loc["11", "q1_set_local"] == "15:10:00" and pd.isna(r.loc["11", "q1_pct"])
    assert r.loc["33", "q2_status"] == "DNS" and r.loc["33", "q2_laps"] == 2
    assert pd.isna(r.loc["33", "q2"])


@pytest.mark.parametrize("bad", [
    SHEET.replace("2 22 Bob", "3 22 Bob"),                       # positions not 1..N
    SHEET.replace("6 66 Flo", "6 55 Flo"),                       # duplicate car number
    SHEET.replace("NO DRIVER", "XX DRIVER"),                     # no column header
    SHEET.replace("1:30.900 5 100.442 15:15:00", "1:30.900 5 100.442 15:15:00 ??"),
])
def test_parser_refuses_what_it_cannot_read(bad):
    with pytest.raises(FiaParseError):
        parse_classification(bad)


def test_hand_transcription_without_status_columns_verifies_like_a_parsed_sheet(tmp_path):
    """Image-only sheets (Zandvoort 2023, Hockenheim 2019) are transcribed by hand without the
    percentage and status columns; discovery failed on them with KeyError 'q1_status'."""
    from apex.qualifying.fia_document import COLUMNS, read_transcription

    parsed = parse_classification(SHEET)
    manual = parsed.drop(columns=["driver_number_raw", "q1_pct", "q1_status", "q2_status",
                                  "q3_status"])
    manual["driver_number"] = manual.driver_number.replace({"11": "011", "22": "22.0"})
    path = tmp_path / "x.manual.csv"
    manual.to_csv(path, index=False)
    t = read_transcription(path)
    assert list(t.columns) == COLUMNS
    assert t.driver_number.tolist()[:2] == ["11", "22"]
    assert t.driver_number_raw.tolist()[:2] == ["011", "22.0"]
    assert t.classified.tolist() == [True] * 6 + [False]
    fia = fia_classification(t, _provider(), gmt_offset=GMT, session_start_utc=START)
    res = verify(_provider(), t, fia, FMT, NAMES, SRC)
    assert res.status == "agree"
    # a parsed sheet reads back unchanged
    parsed.to_csv(tmp_path / "y.parsed.csv", index=False)
    back = read_transcription(tmp_path / "y.parsed.csv")
    assert back.driver_number.tolist() == parsed.driver_number.tolist()
    assert back.q2_laps.tolist()[:4] == parsed.q2_laps.tolist()[:4]


# ------------------------------------------------------------------- FIA classification
def test_unclassified_driver_is_placed_last_with_its_fia_status():
    _, fia = _run()
    r = fia.set_index("driver_number")
    assert r.loc["77", "position"] == 7 and r.loc["77", "status"].startswith("not classified")
    assert r.loc["11", "Q3_set_utc"] == pd.Timestamp("2030-06-01 06:50:00", tz="UTC")


def test_time_of_day_after_midnight_moves_to_the_next_day():
    parsed = parse_classification(SHEET.replace("15:50:00", "00:10:00"))
    late = pd.Timestamp("2030-06-01 14:30:00", tz="UTC")         # 23:30 local
    fia = fia_classification(parsed, _provider(), gmt_offset=GMT, session_start_utc=late)
    t = fia.set_index("driver_number").loc["11", "Q3_set_utc"]
    assert t == pd.Timestamp("2030-06-01 15:10:00", tz="UTC")    # 00:10 local on 2 June


# ------------------------------------------------------------------------ verification
def test_full_agreement_is_reported_field_by_field():
    v, _ = _run()
    assert v.status == "agree"
    assert v.summary["fields_compared"] == 7 * 6       # entry, identity, position, Q1-Q3
    assert v.summary["disagreements"] == 0 and v.summary["boundary_disagreements"] == 0
    notes = v.fields[v.fields.outcome == "note"]
    assert set(notes.check) == {"position"} and notes.driver_number.tolist() == ["77"]


def test_a_one_millisecond_time_difference_is_a_disagreement():
    v, _ = _run(provider=_provider({("22", "Q2_ms"): 90101}))
    assert v.status == "differ"
    bad = v.fields[v.fields.outcome == "disagree"]
    assert bad[["driver_number", "field"]].values.tolist() == [["22", "Q2_ms"]]
    reasons = engine.fia_reasons(v)
    assert [r.code for r in reasons] == ["fia_verified", "fia_differs"]
    assert "FastF1 90101, FIA 90100" in reasons[1].message


def test_an_entrant_missing_from_the_fia_sheet_is_a_disagreement():
    extra = pd.concat([_provider(), pd.DataFrame([dict(
        driver="HOT", driver_number="88", team="T8", position=8, status="", Q1_ms=pd.NA,
        Q2_ms=pd.NA, Q3_ms=pd.NA)])], ignore_index=True)
    v, _ = _run(provider=normalize_classification(extra, ("Q1", "Q2", "Q3")))
    row = v.fields[(v.fields.check == "entry") & (v.fields.driver_number == "88")]
    assert row.outcome.tolist() == ["disagree"] and v.status == "differ"


def test_identity_is_checked_against_the_printed_name():
    names = dict(NAMES, **{"55": ("Ed Other", "Other")})
    v, _ = _run(names=names)
    row = v.fields[(v.fields.check == "identity") & (v.fields.driver_number == "55")]
    assert row.outcome.tolist() == ["disagree"] and v.status == "differ"
    multi = v.fields[(v.fields.check == "identity") & (v.fields.driver_number == "44")]
    assert multi.outcome.tolist() == ["agree"]                  # two-word surname


def test_elimination_order_must_follow_the_fia_times():
    # car 33 is printed P3 but its Q2 time is slower than P4's: the order cannot follow
    sheet = SHEET.replace("15:12:00 1:30.200", "15:12:00 1:30.400")
    v, _ = _run(sheet=sheet)
    b = v.fields[(v.fields.check == "boundary") & (v.fields.field == "Q2 eliminated order")]
    assert b.outcome.tolist() == ["disagree"]
    assert [r.code for r in engine.fia_reasons(v)][-1] == "fia_boundary_disagrees"


def test_eliminated_tie_follows_the_earlier_time_of_day():
    v, _ = _run()
    tie = v.fields[v.fields.check == "tie"]
    assert tie.outcome.tolist() == ["agree"] and tie.fastf1.tolist() == ["55, 66"]
    swapped = SHEET.replace("15:14:00", "15:19:00")              # 55 now set its time later
    v2, _ = _run(sheet=swapped)
    assert v2.fields[v2.fields.check == "tie"].outcome.tolist() == ["disagree"]


def test_tie_between_drivers_who_both_advanced_is_not_testable():
    sheet = SHEET.replace("2 22 Bob BRAVO Team Two 1:30.600", "2 22 Bob BRAVO Team Two 1:30.500")
    v, _ = _run(sheet=sheet, provider=_provider({("22", "Q1_ms"): 90500}))
    tie = v.fields[(v.fields.check == "tie") & (v.fields.fastf1 == "11, 22")]
    assert tie.outcome.tolist() == ["note"] and "not observable" in tie.detail.iloc[0]


def test_unverified_session_is_limited():
    reasons = engine.fia_reasons(unavailable("no document registered"))
    assert [(r.code, r.severity) for r in reasons] == [("fia_unverified", "limited")]


# ------------------------------------------------------------------- committed registry
def test_registry_records_every_m07_session_with_a_document_identity():
    reg = load_registry()
    assert len(reg) == 20 and len(set(reg)) == 20       # 13 original + 7 prospective
    for (year, _event), s in reg.items():
        assert len(s.sha256) == 64 and s.url.startswith("https://www.fia.com/")
        assert s.title == "Final Qualifying Classification" and int(s.document) > 0
        assert str(year) in s.url
        # parsed from the text layer, or hand-transcribed where the sheet has none
        assert s.transcription.endswith((".parsed.csv", ".manual.csv"))
        assert ("manual transcription" in s.extraction) == s.transcription.endswith(".manual.csv")
    # the M03 Baku document is the same file M03 fingerprinted on 12 Nov 2026
    assert reg[(2026, "Azerbaijan Grand Prix")].sha256 == (
        "48d1249cf27670429c9d71ff31b31f189f436ed04507dadb9940efbc6496b2a8")
    assert REGISTRY.exists()


BAKU_MANUAL = FIA_LOCAL / "2026_azerbaijan_q_final_classification_doc51.csv"


@pytest.mark.skipif(not BAKU_MANUAL.exists(), reason="local FIA transcriptions not present")
def test_parsed_baku_sheet_equals_the_independent_m03_transcription():
    """Two independent transcriptions of FIA Doc 51: M03's by hand, M07's by parser."""
    src = load_registry()[(2026, "Azerbaijan Grand Prix")]
    parsed_path = Path(FIA_LOCAL) / src.transcription
    if not parsed_path.exists():
        pytest.skip("parsed transcription not present (scripts/m07_fia_fetch.py)")
    m = pd.read_csv(BAKU_MANUAL, dtype=str, keep_default_na=False)
    p = pd.read_csv(parsed_path, dtype=str, keep_default_na=False)
    cols = ["position", "driver_number", "q1", "q1_laps", "q1_set_local", "q2", "q2_laps",
            "q2_set_local", "q3", "q3_laps", "q3_set_local"]
    p = p[cols].apply(lambda c: c.str.replace(r"\.0$", "", regex=True))
    assert (m[cols].reset_index(drop=True) == p.reset_index(drop=True)).all().all()


def test_a_parsed_sheet_reads_back_unchanged_cell_by_cell():
    """Codex closure check: read_transcription turned the parser's empty section ('') into None.
    Every cell must read back as written; missing values (NaN or None) compare as missing."""
    import io

    from apex.qualifying.fia_document import read_transcription

    parsed = parse_classification(SHEET)
    back = read_transcription(io.StringIO(parsed.to_csv(index=False)))
    assert list(back.columns) == list(parsed.columns)
    for c in parsed.columns:
        a = [None if pd.isna(v) else str(v) for v in parsed[c]]
        b = [None if pd.isna(v) else str(v) for v in back[c]]
        assert a == b, c
    assert back.section.tolist()[:6] == [""] * 6
