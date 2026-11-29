"""Parse the text of an FIA *Final Qualifying Classification* timing sheet.

Input is the reading-order text of the PDF (xpdf/poppler ``pdftotext -raw``), which prints one
line per classified driver:

    POS NO First LASTNAME Entrant  Q1 LAPS [%] TIME_OF_DAY  Q2 LAPS TIME_OF_DAY  Q3 LAPS TIME_OF_DAY

The 107 % column (``%``) appears in Q1 in most, not all, sheets. Drivers outside the 107 % time
are printed after a ``NOT CLASSIFIED`` heading without a position. The output uses the
transcription columns of ``data/reference/fia/README.md`` and four more: ``classified`` (False
under a NOT CLASSIFIED / DISQUALIFIED / EXCLUDED heading), ``section`` (that heading),
``q1_pct`` and ``name_entrant``. The driver's name and entrant are kept as one printed string:
splitting them needs the driver list, which belongs to the comparison, not to the parser.

The parser is pure (no network, no FastF1). It never infers a missing value: a time of day or
lap count that is not printed is left blank. Parsing problems raise ``FiaParseError``.
"""
from __future__ import annotations

import re

import pandas as pd
from apex.qualifying.numbers import car_number

TIME = re.compile(r"^\d{1,2}:\d{2}\.\d{3}$")
TOD = re.compile(r"^\d{2}:\d{2}:\d{2}$")
PCT = re.compile(r"^\d{2,3}\.\d{3}$")
INT = re.compile(r"^\d{1,3}$")
CARNO = re.compile(r"^\d{1,3}(?:\.0+)?$")   # car number, printed forms
STATUS = re.compile(r"^(DNS|DNF|DSQ|DNQ|NT|NC|EXC|DQ)$")
SEGMENTS = ("q1", "q2", "q3")
UNCLASSIFIED_HEADINGS = ("NOT CLASSIFIED", "DISQUALIFIED", "EXCLUDED", "NOT QUALIFIED")
COLUMNS = ["position", "driver_number", "driver_number_raw", "name_entrant", "classified", "section",
           "q1", "q1_laps", "q1_pct", "q1_set_local", "q1_status",
           "q2", "q2_laps", "q2_set_local", "q2_status",
           "q3", "q3_laps", "q3_set_local", "q3_status"]


class FiaParseError(ValueError):
    """The text is not a final qualifying classification this parser understands."""


def parse_header(text: str) -> dict:
    """Document number, publication date and time, title and event line of the sheet."""
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]

    def field(name):
        for ln in lines:
            m = re.match(rf"^{name}\s+(.+)$", ln)
            if m:
                return m.group(1).strip()
        return None

    title = next((v for v in (field("Title"), field("Description"))
                  if v and "classification" in v.lower()), None)
    event = next((ln for ln in lines if re.match(r"^\d{4} .*GRAND PRIX$", ln)), None)
    doc = field("Document")
    return {"document": int(doc) if doc and doc.isdigit() else None,
            "published_date": field("Date"), "published_time": field("Time"),
            "title": title, "event_line": event}


def _times(tokens: list[str], where: str) -> list[dict]:
    """Segment groups from the tokens after the name: TIME [LAPS] [PCT] [TOD], repeated. A
    segment without a time prints a status word instead (DNS, DNF, ...) and its lap count."""
    out, i = [], 0
    while i < len(tokens):
        seg = {"time": None, "status": None, "laps": None, "pct": None, "tod": None}
        if TIME.match(tokens[i]):
            seg["time"] = tokens[i]
        elif STATUS.match(tokens[i]):
            seg["status"] = tokens[i]
        else:
            raise FiaParseError(f"{where}: unexpected token {tokens[i]!r}")
        i += 1
        if i < len(tokens) and INT.match(tokens[i]):
            seg["laps"] = int(tokens[i])
            i += 1
        if i < len(tokens) and PCT.match(tokens[i]):
            seg["pct"] = tokens[i]
            i += 1
        if i < len(tokens) and TOD.match(tokens[i]):
            seg["tod"] = tokens[i]
            i += 1
        out.append(seg)
    if len(out) > 3:
        raise FiaParseError(f"{where}: {len(out)} segment times")
    return out


def parse_classification(text: str) -> pd.DataFrame:
    """One row per driver line between the column header and the pole-position block."""
    lines = [ln.strip() for ln in text.splitlines()]
    try:
        start = next(i for i, ln in enumerate(lines) if ln.startswith("NO DRIVER"))
    except StopIteration:
        raise FiaParseError("no 'NO DRIVER' column header") from None
    rows, section, classified = [], "", True
    for ln in lines[start + 1:]:
        if not ln:
            continue
        if ln.startswith(("POLE POSITION", "FASTEST LAP", "Timekeeper")):
            break
        heading = next((h for h in UNCLASSIFIED_HEADINGS if ln.upper().startswith(h)), None)
        if heading:
            section, classified = ln, False
            continue
        tok = ln.split()
        first_time = next((i for i, t in enumerate(tok) if i >= 2 and (TIME.match(t) or STATUS.match(t))),
                          len(tok))
        head, tail = tok[:first_time], tok[first_time:]
        if classified:
            if len(head) < 3 or not (INT.match(head[0]) and CARNO.match(head[1])):
                raise FiaParseError(f"unrecognised classified line: {ln!r}")
            pos, num, name = int(head[0]), head[1], " ".join(head[2:])
        else:
            if len(head) < 2 or not CARNO.match(head[0]):
                raise FiaParseError(f"unrecognised unclassified line: {ln!r}")
            pos, num, name = None, head[0], " ".join(head[1:])
        row = {"position": pos, "driver_number": car_number(num), "driver_number_raw": num,
               "name_entrant": name,
               "classified": classified, "section": section}
        for seg, t in zip(SEGMENTS, _times(tail, f"car {num}")):
            row.update({seg: t["time"], f"{seg}_laps": t["laps"], f"{seg}_set_local": t["tod"],
                        f"{seg}_status": t["status"]})
            if seg == "q1":
                row["q1_pct"] = t["pct"]
        rows.append(row)
    df = pd.DataFrame(rows).reindex(columns=COLUMNS)
    if not len(df):
        raise FiaParseError("no driver lines")
    pos = df.loc[df.classified.astype(bool), "position"].astype(int).tolist()
    if pos != list(range(1, len(pos) + 1)):
        raise FiaParseError(f"classified positions are not 1..{len(pos)}: {pos}")
    dup = df.driver_number[df.driver_number.duplicated()].tolist()
    if dup:
        raise FiaParseError(f"duplicate car numbers: {dup}")
    return df


def read_transcription(path) -> pd.DataFrame:
    """A saved transcription (parser output or hand transcription) in the parser's columns.

    Hand transcriptions of image-only sheets carry no percentage or status columns; those come
    back blank, never inferred. Car numbers are canonical (car_number) with the printed form kept
    in driver_number_raw. Times and times of day stay text, as the parser writes them."""
    t = pd.read_csv(path, dtype=str, keep_default_na=False)
    raw = t["driver_number_raw"] if "driver_number_raw" in t else t["driver_number"]
    t["driver_number_raw"] = raw.where(raw != "", t["driver_number"])
    t["driver_number"] = t["driver_number"].map(car_number)
    t["classified"] = (t["classified"].str.strip().str.lower().isin(["true", "1"])
                       if "classified" in t else True)
    t = t.replace({"": None})
    t["position"] = pd.to_numeric(t["position"], errors="coerce")
    for c in ("q1_laps", "q2_laps", "q3_laps"):
        if c in t:
            t[c] = pd.to_numeric(t[c], errors="coerce")
    t = t.reindex(columns=COLUMNS)
    # the parser writes '' for a classified driver (no section heading above the row); an
    # unclassified row keeps its printed heading or stays missing, never invented
    t["section"] = t["section"].where(t["section"].notna() | ~t["classified"], "")
    return t
