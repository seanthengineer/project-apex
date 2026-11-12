"""Qualifying formats and sporting rules used for battle discovery.

Only the three-part knockout format (Q1/Q2/Q3, and the same structure for sprint
qualifying SQ1/SQ2/SQ3) is supported. Field sizes are mapped to advancement counts
explicitly; anything else raises UnsupportedFormatError rather than guessing.

Advancement counts (drivers who proceed from each segment), knockout era since 2006:

| Entrants | Q1 -> Q2 | Q2 -> Q3 | Seasons (examples)                 |
|----------|----------|----------|------------------------------------|
| 20       | 15       | 10       | e.g. 2009, 2015, 2017-2025         |
| 22       | 16       | 10       | e.g. 2006-2007, 2013, 2016, 2026   |
| 24       | 17       | 10       | e.g. 2010-2012                     |

The season column is illustrative only: the mapping is keyed on the classified field
size, and a field that shrank mid-season (e.g. 18 cars) is rejected, not extrapolated.
The Baku 2026 data confirm 16 advancing from Q1 with 22 entrants.

Regulatory source for the 2026 season (in force at Baku, 25 Sep 2026): FIA 2026 Formula 1
Regulations, Section B (Sporting), Issue 08, published 05 Aug 2026, Article B2.4.3:
  (a)(i)-(iii)  positions 1-10 from Q3, the next six from Q2, the next six from Q1 (22 cars);
  (a)(iv)       identical times: chronological order in which the times were set;
  (a)(v)        several drivers without a Q2/Q3 time: categories A/B/C, then previous period;
  (b)           unclassified drivers (Q1 > 107%, no Q1 time, disqualified): ordered from an
                earlier lap-time classification session, not derivable from qualifying alone.
Earlier seasons' regulations have not been checked article by article.
"""

from __future__ import annotations

from dataclasses import dataclass

TIE_RULE_FIRST_SET = ("identical times: the driver who set the time first ranks ahead "
                      "(2026 F1 Sporting Regulations, Section B Iss. 08, Art. B2.4.3(a)(iv))")

_ADVANCE_BY_FIELD = {20: (15, 10), 22: (16, 10), 24: (17, 10)}


class UnsupportedFormatError(ValueError):
    """The qualifying format or field size is not supported by this module."""


@dataclass(frozen=True)
class SegmentRule:
    name: str
    advance: int | None  # drivers proceeding to the next segment; None for the final segment


@dataclass(frozen=True)
class KnockoutFormat:
    name: str
    entrants: int
    segments: tuple[SegmentRule, ...]
    tie_rule: str = TIE_RULE_FIRST_SET

    def __post_init__(self):
        names = [s.name for s in self.segments]
        if len(set(names)) != len(names):
            raise ValueError(f"duplicate segment names: {names}")
        if self.segments[-1].advance is not None:
            raise ValueError("the final segment cannot advance drivers")
        prev = self.entrants
        for s in self.segments[:-1]:
            if s.advance is None or not 1 <= s.advance < prev:
                raise ValueError(f"{s.name}: advance must be in [1, {prev - 1}]")
            prev = s.advance

    @property
    def segment_names(self) -> tuple[str, ...]:
        return tuple(s.name for s in self.segments)

    def rule(self, segment: str) -> SegmentRule:
        for s in self.segments:
            if s.name == segment:
                return s
        raise KeyError(segment)

    def previous(self, segment: str) -> str | None:
        names = self.segment_names
        i = names.index(segment)
        return names[i - 1] if i else None


def knockout_format(entrants: int, *, season: int | None = None, round_number: int | None = None,
                    sprint: bool = False) -> KnockoutFormat:
    """Return the knockout format for a field of `entrants` (classified entries).

    Raises UnsupportedFormatError for pre-2006 single-lap formats, the 2016 elimination
    format (rounds 1-2) and field sizes without a documented mapping.
    """
    if season is not None and season < 2006:
        raise UnsupportedFormatError(f"{season}: pre-knockout qualifying formats are not supported")
    if season == 2016 and round_number in (1, 2):
        raise UnsupportedFormatError("2016 rounds 1-2 used the elimination format: not supported")
    if entrants not in _ADVANCE_BY_FIELD:
        raise UnsupportedFormatError(
            f"no documented knockout mapping for {entrants} entrants; pass a KnockoutFormat "
            "explicitly after checking that season's sporting regulations")
    q1, q2 = _ADVANCE_BY_FIELD[entrants]
    names = ("SQ1", "SQ2", "SQ3") if sprint else ("Q1", "Q2", "Q3")
    return KnockoutFormat(
        name=f"{'sprint ' if sprint else ''}knockout, {entrants} entrants",
        entrants=entrants,
        segments=(SegmentRule(names[0], q1), SegmentRule(names[1], q2), SegmentRule(names[2], None)))
