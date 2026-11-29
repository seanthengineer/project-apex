"""FIA classification verification for any registered session (M07 remediation, Nov 2026).

The FIA *Final Qualifying Classification* is the official record from which the battles are
selected. For every session registered in ``data/reference/fia/sources.csv`` (document number,
publication date and time, URL, SHA-256; written by ``scripts/m07_fia_fetch.py``) and whose
transcription is present locally (git-ignored), this module:

  * builds the FIA classification in the normalised M03 form (car number as the key; driver
    codes and teams come from FastF1 for display only);
  * compares every entry field by field with the FastF1 classification: entry present in both,
    driver identity (the FastF1 surname printed in the FIA name), position, and Q1, Q2 and Q3
    times to the millisecond;
  * checks the advancement boundaries of the knockout format (apex.qualifying.rules) against
    the FIA positions, ranking each segment with M03's ``rank_segment`` (identical times by the
    earlier FIA time of day, Art. B2.4.3(a)(iv));
  * reports each identical-time group and whether the FIA order follows the earlier set time.

Outcomes are ``agree``, ``disagree``, ``note`` (a representational difference, for example a
driver the FIA lists as not classified under the 107 % rule) or ``unavailable``. The session
status is ``agree`` only when no entry, identity, position or time field disagrees; ``differ``
when the FastF1 classification disagrees with the document (the FIA document is then used, the
M03 rule); ``unavailable`` without a registered and present transcription. Boundary and tie
results are reported separately. Agreement with FIA timing documents is agreement between two
records of the same official timing, not an independent physical validation of the timing.
"""
from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from apex.qualifying.classification import normalize_classification, rank_segment
from apex.qualifying.numbers import car_number

REPO = Path(__file__).resolve().parents[3]
REGISTRY = REPO / "data" / "reference" / "fia" / "sources.csv"
FIA_LOCAL = REPO / "data" / "reference" / "fia" / "local"
SEGMENTS = ("Q1", "Q2", "Q3")
FIELD_COLUMNS = ["check", "driver_number", "driver", "field", "fastf1", "fia", "outcome",
                 "detail"]


@dataclass(frozen=True)
class FiaSource:
    year: int
    event: str
    document: int
    title: str
    published_date: str
    published_time_local: str
    url: str
    sha256: str
    retrieved_utc: str
    transcription: str
    extraction: str

    @property
    def label(self) -> str:
        return (f"FIA Doc {self.document}, {self.title}, published {self.published_date} "
                f"{self.published_time_local} (local); SHA-256 {self.sha256[:12]}")


@dataclass
class FiaVerification:
    status: str                                  # agree | differ | unavailable
    source: FiaSource | None
    fields: pd.DataFrame
    summary: dict = field(default_factory=dict)
    classification: pd.DataFrame | None = None   # the FIA classification, normalised

    def driver_rows(self, numbers) -> pd.DataFrame:
        numbers = {str(n) for n in numbers}
        return self.fields[self.fields.driver_number.astype(str).isin(numbers)]


def load_registry(path: Path = REGISTRY) -> dict[tuple[int, str], FiaSource]:
    if not Path(path).exists():
        return {}
    reg = pd.read_csv(path, dtype={"sha256": str})
    names = FiaSource.__dataclass_fields__
    return {(int(r["year"]), str(r["event"])): FiaSource(**{k: r[k] for k in names})
            for _, r in reg.iterrows()}


def unavailable(note: str) -> FiaVerification:
    return FiaVerification("unavailable", None, pd.DataFrame(columns=FIELD_COLUMNS),
                           {"note": note})


def _norm(s) -> str:
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if not unicodedata.combining(c))
    return " ".join(s.upper().replace("-", " ").split())


def _ms(v) -> int | None:
    if v is None or (isinstance(v, float) and np.isnan(v)) or not str(v).strip():
        return None
    m, s = str(v).split(":")
    return int(m) * 60_000 + int(round(float(s) * 1000))


def fia_classification(parsed: pd.DataFrame, provider: pd.DataFrame, *,
                       gmt_offset: pd.Timedelta, session_start_utc: pd.Timestamp
                       ) -> pd.DataFrame:
    """The FIA sheet as a normalised M03 classification.

    Unclassified drivers (107 % rule) are placed after the classified ones in printed order and
    keep their FIA status. Printed times of day are circuit local time; they are placed on the
    local date of the session start and moved to the next day if they fall more than an hour
    before it (a session running past midnight)."""
    p = provider.set_index("driver_number")
    n_cls = int(parsed.classified.astype(bool).sum())
    rows, extra = [], 0
    local_start = session_start_utc.tz_convert(None) + gmt_offset
    day = local_start.normalize()
    for r in parsed.itertuples():
        num = car_number(r.driver_number)
        if bool(r.classified):
            pos, status = int(r.position), ""
        else:
            extra += 1
            pos, status = n_cls + extra, f"not classified ({r.section})"
        row = {"driver": p.loc[num, "driver"] if num in p.index else f"#{num}",
               "driver_number": num, "team": p.loc[num, "team"] if num in p.index else "",
               "position": pos, "status": status}
        for seg in SEGMENTS:
            low = seg.lower()
            row[f"{seg}_ms"] = _ms(getattr(r, low))
            tod = getattr(r, f"{low}_set_local")
            if tod is None or pd.isna(tod) or not str(tod).strip():
                row[f"{seg}_set_utc"] = pd.NaT
                continue
            h, m, s = (int(x) for x in str(tod).split(":"))
            local = day + pd.Timedelta(h * 3600 + m * 60 + s, unit="s")
            if local < local_start - pd.Timedelta(1, unit="h"):
                local += pd.Timedelta(1, unit="D")
            row[f"{seg}_set_utc"] = (local - gmt_offset).tz_localize("UTC")
        rows.append(row)
    return normalize_classification(pd.DataFrame(rows), SEGMENTS)


def _row(check, num, drv, fld, a, b, outcome, detail=""):
    def txt(v):
        return None if v is None or (not isinstance(v, str) and pd.isna(v)) else str(v)
    return dict(check=check, driver_number=str(num), driver=drv, field=fld, fastf1=txt(a),
                fia=txt(b), outcome=outcome, detail=detail)


def _entry_checks(provider, parsed, fia, names) -> list[dict]:
    rows = []
    p, f = provider.set_index("driver_number"), fia.set_index("driver_number")
    printed = parsed.set_index(parsed.driver_number.map(car_number))
    for num in sorted(set(p.index) | set(f.index), key=lambda x: (len(x), x)):
        drv = p.loc[num, "driver"] if num in p.index else f.loc[num, "driver"]
        if num not in f.index:
            timed = [s for s in SEGMENTS if pd.notna(p.loc[num, f"{s}_ms"])]
            rows.append(_row("entry", num, drv, "listed", "yes", "no", "disagree",
                             f"on the FastF1 classification (position {p.loc[num, 'position']},"
                             f" times in {', '.join(timed) or 'no segment'}) but not on the "
                             "FIA classification"))
            continue
        if num not in p.index:
            rows.append(_row("entry", num, drv, "listed", "no", "yes", "disagree",
                             "on the FIA classification only"))
            continue
        rows.append(_row("entry", num, drv, "listed", "yes", "yes", "agree"))
        full, last = names.get(num, ("", ""))
        text = _norm(printed.loc[num, "name_entrant"])
        ok = bool(last) and f" {_norm(last)} " in f" {' '.join(text.split()[:5])} "
        rows.append(_row("identity", num, drv, "driver", full, printed.loc[num, "name_entrant"],
                         "agree" if ok else "disagree",
                         "" if ok else "FastF1 surname not found in the FIA name"))
        if not bool(printed.loc[num, "classified"]):
            rows.append(_row("position", num, drv, "position", p.loc[num, "position"],
                             f.loc[num, "position"], "note",
                             f"FIA: {printed.loc[num, 'section']}; placed after the classified "
                             "drivers in printed order"))
        else:
            a, b = p.loc[num, "position"], f.loc[num, "position"]
            rows.append(_row("position", num, drv, "position", a, b,
                             "agree" if pd.notna(a) and int(a) == int(b) else "disagree"))
        for seg in SEGMENTS:
            a, b = p.loc[num, f"{seg}_ms"], f.loc[num, f"{seg}_ms"]
            same = (pd.isna(a) and pd.isna(b)) or (pd.notna(a) and pd.notna(b)
                                                  and int(a) == int(b))
            st = printed.loc[num, f"{seg.lower()}_status"]
            rows.append(_row("time", num, drv, f"{seg}_ms", a, b, "agree" if same else
                             "disagree", "" if pd.isna(st) else f"FIA status {st}"))
    return rows


def _boundary_checks(fia: pd.DataFrame, fmt) -> list[dict]:
    """FIA positions against the knockout format: who advanced from each segment and the order
    of the drivers eliminated in it, re-derived from the FIA times and times of day alone."""
    rows = []
    cls = fia[fia.status == ""]                            # classified drivers only
    participants = list(cls.driver_number)
    for i, rule in enumerate(fmt.segments):
        seg = rule.name
        if not participants:
            break
        rk = rank_segment(cls, seg, participants)
        n = rule.advance or 0
        timed = rk[rk.timed]
        for _, grp in timed[timed.tie_group_size > 1].groupby("time_ms"):
            how = grp.tie_resolution.iloc[0]
            detail = (f"{len(grp)} drivers on {int(grp.time_ms.iloc[0])} ms; the earlier time "
                      f"of day ranks first (resolution {how})")
            ranks = list(grp.segment_rank)
            if n and max(ranks) <= n:
                # all advanced: their final positions come from a later segment, so the FIA
                # positions cannot show this segment's tie order
                rows.append(_row("tie", grp.driver_number.iloc[0], grp.driver.iloc[0], seg,
                                 ", ".join(grp.driver_number), "-", "note",
                                 detail + "; all advanced, so the order is not observable in "
                                          "the final positions"))
                continue
            if n and min(ranks) <= n:
                # straddles the cut: the driver ranked first by set time must have advanced
                got = list(grp.driver_number[grp.segment_rank <= n])
                ran = [k for k in grp.driver_number if pd.notna(
                    cls.set_index("driver_number").loc[k, f"{fmt.segments[i + 1].name}_ms"])]
                ok = how == "set_time" and set(ran) <= set(got)
                fia_side = ", ".join(ran) or "-"
            else:
                # eliminated together: FIA positions must follow the set-time order
                order = list(grp.sort_values("official_position").driver_number)
                ok = how == "set_time" and order == list(grp.driver_number)
                fia_side = ", ".join(order)
            rows.append(_row("tie", grp.driver_number.iloc[0], grp.driver.iloc[0], seg,
                             ", ".join(grp.driver_number), fia_side,
                             "agree" if ok else ("disagree" if how == "set_time"
                                                 else "unavailable"), detail))
        advanced = list(rk.driver_number[:n])
        out = rk.iloc[n:]
        expect = list(range(n + 1, n + 1 + len(out)))
        got = [int(x) for x in out.official_position]
        rows.append(_row("boundary", "", "", f"{seg} eliminated order",
                         " ".join(out.driver_number), " ".join(map(str, got)),
                         "agree" if got == expect else "disagree",
                         f"{seg} ranks {n + 1} to {n + len(out)}, re-derived from FIA times, "
                         f"should hold FIA positions {n + 1} to {n + len(out)}"))
        if n:
            nxt = fmt.segments[i + 1].name
            ran = set(cls.driver_number[cls[f"{nxt}_ms"].notna()])
            stray = sorted(ran - set(advanced))
            rows.append(_row("boundary", "", "", f"{seg} advancement", " ".join(advanced),
                             " ".join(stray) or "-", "agree" if not stray else "disagree",
                             f"top {n} of {seg} advance; drivers with a {nxt} time who did "
                             "not advance: " + (", ".join(stray) or "none")))
        participants = advanced
    return rows


def verify(provider: pd.DataFrame, parsed: pd.DataFrame, fia: pd.DataFrame, fmt,
           names: dict, source: FiaSource) -> FiaVerification:
    """Field-level verification of the FastF1 classification against the FIA document."""
    rows = _entry_checks(provider, parsed, fia, names) + _boundary_checks(fia, fmt)
    fields = pd.DataFrame(rows, columns=FIELD_COLUMNS)
    core = fields[fields.check.isin(["entry", "identity", "position", "time"])]
    struct = fields[fields.check.isin(["boundary", "tie"])]
    status = "agree" if (core.outcome != "disagree").all() else "differ"
    summary = {"document": source.label, "url": source.url,
               "outcomes": {k: int(v) for k, v in fields.groupby("outcome").size().items()},
               "fields_compared": int(len(core)),
               "disagreements": int((core.outcome == "disagree").sum()),
               "boundary_checks": int(len(struct)),
               "boundary_disagreements": int((struct.outcome == "disagree").sum()),
               "ties": int((fields.check == "tie").sum()),
               "fia_drivers": int(len(parsed)),
               "fia_not_classified": int((~parsed.classified.astype(bool)).sum()),
               "fastf1_drivers": int(len(provider))}
    return FiaVerification(status, source, fields, summary, fia)
