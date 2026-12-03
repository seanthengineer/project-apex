"""M09 publication language scan (protocol F.3) and the published inventory it covers.

    python scripts/m09_wording.py      # violations, then every excused match (manual worksheet)

The scan is a safeguard, not a validator. Under publication policy v2.0
(engineering/publication-policy.md, section 5) it detects known prohibited patterns; it is not a
parser of all English, and constructions it cannot parse are recorded as known limitations in
the tests. A manual reading of the actual publication (report sections 9.3 and 9.4) decides.

What it detects
  Time findings: a corner, zone or section time difference stated as a result, for example
  "HAM gains 40 ms in Z3", "ahead by 0.04 seconds", "the time advantage at Z2", including a
  time quantity and a location in different clauses of one sentence or in adjacent sentences.
  Causal wording: cause, due to, explains the gap, thanks to, responsible for, comes from,
  driving style, decided the battle at Z5, and similar.

How a limitation is bound to the assertion it qualifies (review cycle 3, F.3)
  A match is excused only when
  - a negation governs it directly: the negation is followed only by modifiers before the
    match ("no corner time advantage", "does not gain time");
  - or the match lies inside a negated complement ("not evidence that ...", "does not explain
    why ...");
  - or a negative predicate follows it with nothing but a prepositional phrase between
    ("a time advantage at Z3 is not claimed", "120 ms at Z4 is a model output").
  A negation elsewhere in the clause ("with no debate HAM gains 40 ms in Z3") or a predicate
  about another subject ("... in Z3 where the camera is unsupported") excuses nothing.
  A time quantity is also excused when a qualifier is bound to it, within three words in its
  own clause, that marks it as something other than a local time difference: an official
  margin, a model or error quantity, a sampling interval ("the official margin of 59 ms",
  "about 40 ms of unexplained error", "0.6 s apart").
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
M09 = ROOT / "docs" / "research" / "m09"

# ------------------------------------------------------------------ vocabulary
LOC = r"\b(?:[ZT]\d+|zones?|corners?|sections?|turns?|chicanes?|hairpins?|apex(?:es)?)\b"
# number words for durations written out ("forty milliseconds", "two seconds"); "a second" is
# deliberately not a quantity (it is usually an ordinal: "a second lap")
NUM_WORD = (r"(?:(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|"
            r"four|five|six|seven|eight|nine))?|one|two|three|four|five|six|seven|eight|nine|ten|"
            r"eleven|twelve|fifteen|a hundred|one hundred|\w+ hundred)")
TQ = (r"(?:(?<![\w.])[+−-]?(?:\d+(?:\.\d+)?|\.\d+)\s?(?:ms|msec|milliseconds?|s|secs?|seconds?)\b"
      r"|\b(?:a|one|two|three|four|five|six|seven|eight|nine|half a|\d+)\s+"
      r"(?:tenths?|hundredths?|thousandths?)\b|\bhalf a second\b"
      rf"|\b{NUM_WORD}\s+(?:milliseconds?|seconds)\b)")
DIFF_VERB = (r"(?:gain|gains|gained|gaining|lose|loses|losing|lost|finds?|found|make|makes|made|"
             r"picks? up|picked up|claws? back|clawed back|pulls? out|pulled out|extends?|extended|"
             r"recovers?|recovered|builds?|built|grows?|grew|grown|widens?|widened|opens? up|"
             r"opened up|closes?|closed|takes?|took|gives?|gave|drops?|dropped|costs?|costing|"
             r"saves?|saved|sheds?|wins?|won|leaks?|leaked|bleeds?|bled|concedes?|conceded)")
COMPARATIVE = r"(?:faster|quicker|slower|ahead|behind|better|worse|clear)"
DIFF_NOUN = r"(?:gap|difference|advantage|deficit|margin|loss|gain|delta|lead|benefit)"

TIME_FINDING = [
    # an official lap-time difference is a lap-level measurement, not a local time difference
    r"(?<!lap-)(?<!lap )\btime (?:advantage|gain|loss|deficit|difference|delta|benefit|"
    r"penalty|swing)s?\b",
    rf"\b{DIFF_VERB}\b[^.;]{{0,40}}?(?:{TQ}|\btime\b)",
    rf"{TQ}[^.;]{{0,25}}?\b{DIFF_VERB}\b",
    rf"\b(?:{COMPARATIVE}|up|down)\s+by\s+(?:about |around |roughly |nearly |almost |some |"
    rf"just |only |~|≈)?{TQ}",
    rf"{TQ}\s+(?:{COMPARATIVE}|up|down|improvement)\b",
    rf"\b(?:advantage|deficit|lead|gain|loss)\s+(?:of|was|is|=)\s*(?:about |around |~)?{TQ}",
    r"\b(?:faster|quicker|slower) through\b",
    rf"\b(?:faster|quicker|slower)\b[^.;]{{0,20}}\b(?:in|at|through|into|out of|on|from|onto|"
    rf"after|before|around)\b[^.;]{{0,15}}{LOC}",
    rf"\b(?:ahead|behind)\b[^.;]{{0,15}}\b(?:at|in|through|into|out of|after|by|from)\b"
    rf"[^.;]{{0,15}}{LOC}",
    r"\b(?:lap[- ]?time|time)\b[^.;]{0,20}\b(?:gained|lost|won|found|conceded)\b",
]
CAUSAL = [
    r"\bcaus(?:e|es|ed|ing|ally|ation)\b",
    # "causal" as a claim ("the link is causal", "a causal link"); not as a word about claims
    # or wording ("no causal interpretation", "causal wording is prohibited")
    r"\bcausal\b(?!\s+(?:wording|claims?|interpretations?|explanations?|language|statements?|"
    r"attributions?|inferences?|conclusions?|constructions?|forms?|reading))",
    r"\bdue to\b",
    r"\b(?:leads?|led) to\b",
    r"\bresult(?:s|ed)? in\b",
    r"\bbecause (?:he|she|they|the driver|of the driver|of (?:his|her|their) driving|"
    r"(?-i:[A-Z]{3})\b)",
    r"\b(?:because|since) (?:of )?(?:the|his|her|their|an?) (?:earlier|later|late|early|harder|"
    r"softer|smoother|lift|braking|throttle|gear|line)\b",
    r"\bdriving style\b",
    rf"\bexplain(?:s|ed|ing)?\b[^.;]{{0,40}}\b(?:{DIFF_NOUN}|pole|result|outcome|speed|"
    r"faster|quicker|slower|performance)\b",
    rf"\b{DIFF_NOUN}s?\b[^.;]{{0,40}}\b(?:explained|caused|driven|produced|created|generated|"
    r"determined|decided|enabled) by\b",
    rf"\b{DIFF_NOUN}s?\b[^.;]{{0,40}}\b(?:comes?|came|stems?|stemmed|arises?|arose|"
    r"originates?|originated|derives?) from\b",
    rf"\baccount(?:s|ed|ing)? for\b[^.;]{{0,30}}\b{DIFF_NOUN}\b",
    r"\b(?:thanks to|owing to|attributable to|responsible for|(?:is|was) down to)\b",
    r"\bcost(?:s|ing)?\s+(?:him|her|them|(?-i:[A-Z]{3})|the driver)\b",
    r"\b(?:that|this|which) is why\b|\bthe reason (?:for|why)\b",
    r"\bwhy\b[^.;]{0,30}\b(?:was|were|is|are)\s+(?:faster|quicker|slower)\b",
    r"\b(?:won|wins|decided|decides|lost|loses|settled)\b[^.]{0,40}\b(?:pole|battle|session)\b"
    r"[^.]{0,40}\b(?:at|in|through)\b[^.]{0,12}\b[ZT]\d+\b",
    r"\b[ZT]\d+\b[^.;]{0,30}\b(?:decided|decides|won|settled|determined)\b[^.;]{0,20}"
    r"\b(?:pole|battle|session|result|qualifying)\b",
    r"\benabl(?:es|ed|ing)\b[^.;]{0,30}\b(?:faster|quicker|higher speed|gain|advantage)\b",
]
PATTERNS = [("time", re.compile(p, re.I)) for p in TIME_FINDING] + \
           [("causal", re.compile(p, re.I)) for p in CAUSAL]
TQ_RE = re.compile(TQ, re.I)
LOC_RE = re.compile(LOC, re.I)
DIFF_RE = re.compile(rf"\b(?:{DIFF_VERB}|{COMPARATIVE}|{DIFF_NOUN}s?|up|down)\b", re.I)

# ------------------------------------------------------------------ limitation binding
NEG = {"not", "no", "never", "nor", "cannot", "without", "none", "nothing", "neither"}
# words that may stand between a governing negation and the match ("no corner time advantage",
# "does not claim a time advantage", "nothing here is causal")
MOD = {"a", "an", "the", "any", "such", "single", "local", "corner", "zone", "section", "lap",
       "reliable", "measurable", "meaningful", "significant", "real", "resolved", "claimed",
       "robust", "separate", "further", "additional", "specific", "individual", "corner-level",
       "zone-level", "section-level", "sub-lap", "direct", "explicit", "clear", "really",
       "actually", "necessarily", "also", "yet", "even", "be", "been", "being", "is", "are",
       "was", "were", "have", "has", "had", "do", "does", "did", "to", "claim", "claims",
       "about", "of", "on", "for", "regarding", "here", "there", "it", "this", "that", "where",
       "or", "and", "whether",
       # coordinated nouns of a negated phrase ("no time finding or causal wording")
       "time", "corner-time", "zone-time", "finding", "findings", "wording", "statement",
       "statements", "interpretation",
       "interpretations", "explanation", "explanations", "attribution", "inference"}
# words that may stand between the match and a negative predicate about it
FILL = {"at", "in", "through", "into", "on", "of", "for", "between", "from", "out", "by", "to",
        "after", "before", "with", "within", "across", "along", "near", "per", "over", "under",
        "around", "about", "the", "a", "an", "any", "each", "every", "this", "that", "these",
        "those", "its", "their", "one", "two", "both", "either", "single", "local", "corner",
        "corners", "zone", "zones", "section", "sections", "turn", "turns", "lap", "laps",
        "deciding", "exit", "entry", "level", "time", "times", "alone", "here", "there",
        "itself", "ms", "s", "m", "km/h", "panel", "session", "sessions", "battle", "battles",
        "pair", "pairs", "or", "and", "allocation", "allocations", "estimate", "estimates",
        "difference", "differences", "claim", "claims"}
NEG_PRED = re.compile(
    r"^(?:is|are|was|were|be|been|being|remains?|remained|stays?|stayed|would be|will be|"
    r"can be|is still|are still)\s+(?:not|never|unresolved|withheld|prohibited|withdrawn|"
    r"unsupported|unknown|undetermined|model[- ]dependent|model[- ]derived|"
    r"an? (?:model )?(?:output|estimate|quantity)|an? (?:hypothesis|assumption)|"
    r"outside the scope)\b|^(?:cannot|can't|could not|does not|do not|did not|is not|"
    r"are not)\b"
    # a reduced predicate directly after the phrase ("6 of 6 zone time differences unresolved")
    r"|^(?:unresolved|withheld|prohibited|unsupported|not (?:claimed|shown|resolved|"
    r"established|reported))\b", re.I)
GOV_VERB = (r"(?:evidence|proof|show|shows|shown|establish|establishes|established|mean|means|"
            r"imply|implies|demonstrate|demonstrates|say|says|tell|tells|explain|explains|"
            r"explained|claim|claims|claimed|known|clear|determine|determines|determined|decide|"
            r"identify|identifies|attribute|attributes|infer|infers|inferred|address|addresses|"
            r"test|tests|tested|measure|measures|measured|resolve|resolves|resolved|evaluate|"
            r"evaluates|assess|assesses|suggest|suggests|support|supports|indicate|indicates)")
NEG_GOVERN = re.compile(
    rf"\b(?:not|no|never|nor|cannot|\w+n't|\w+n’t)\s+(?:\w+\s+){{0,2}}?{GOV_VERB}\s+"
    rf"(?:\w+\s+){{0,2}}?(?:that|whether|which|why|how|where|what|who|if)\b|"
    rf"\b(?:not|no|nor|never)\s+(?:that|whether|which|why|how|where|what|who)\b", re.I)
# Qualifiers that mark a time quantity as not a local time difference. Strong ones excuse any
# match; sampling qualifiers and durations excuse only a quantity's proximity to a location,
# never a gain or comparative ("gains 0.5 s for Z3" stays a violation).
STRONG = re.compile(
    r"^(?:model|modelled|modeled|estimated?|unresolved|unexplained|"
    r"errors?|noise|uncertainty|withheld|prohibited)$", re.I)
# "official" qualifies only the quantity it precedes ("the official margin of 59 ms"); after the
# quantity it qualifies something else ("gains 40 ms in the official Z3 replay"). Closure audit.
OFFICIAL = re.compile(r"^(?:official|officially)$", re.I)
SAMPLING = re.compile(
    r"^(?:floor|resolution|rms|sd|sigma|σε|term|offset|lag|clock|apart|intervals?|samples?|"
    r"sampled|sampling|cadence|brackets?|feed|runtime|tolerance|threshold|longest)$", re.I)
TEMPORAL = re.compile(r"^(?:after|before|within|window|for|every|per|of|long|apart|held|"
                      r"sustain|sustained|lasting)$", re.I)
_SECONDS = re.compile(rf"^(?:[+−-]?(?:\d+(?:\.\d+)?|\.\d+)\s?(?:s|secs?|seconds?)|"
                      rf"{NUM_WORD}\s+seconds)$", re.I)
TOKEN = re.compile(r"[\w'’+−\-./%≈~]+")


def _tokens(s: str) -> list[str]:
    return [t.lower().strip(".") for t in TOKEN.findall(s)]


def _is_neg(t: str) -> bool:
    return t in NEG or t.endswith("n't") or t.endswith("n’t")


def _neg_before(before: str) -> bool:
    """A negation followed by at most four modifier words, then the match."""
    toks = _tokens(before)
    for k in range(1, 6):
        if len(toks) < k:
            return False
        if _is_neg(toks[-k]):
            return True
        if toks[-k] not in MOD:
            return False
    return False


def _fill(t: str) -> bool:
    return t in FILL or bool(re.fullmatch(r"[zt]\d+|[+−-]?\d+(?:\.\d+)?|\w+['’]s", t))


def _neg_after(after: str) -> bool:
    """A negative predicate about the match, with only a prepositional phrase between."""
    rest = after.strip()
    for _ in range(9):
        if NEG_PRED.match(rest):
            return True
        m = TOKEN.match(rest)
        if not m or not _fill(m.group(0).lower()):
            return False
        rest = rest[m.end():].strip()
    return False


def limited(clause: str, start: int, end: int) -> str | None:
    """The reason a match in this clause is excused, or None."""
    before, after = clause[:start], clause[end:]
    if _neg_before(before):
        return "negation governs the match"
    if NEG_GOVERN.search(before):
        return "inside a negated complement"
    if _neg_after(after):
        return "negative predicate about the match"
    return None


def qualified(clause: str, start: int, end: int, proximity: bool) -> str | None:
    """A qualifier bound to a time quantity (within three words in its clause). Only strong
    qualifiers excuse a gain or comparative; sampling words and durations excuse proximity."""
    lead = _tokens(clause[:start])[-3:]
    near = lead + _tokens(clause[end:])[:3]
    q = next((t for t in near if STRONG.match(t)), None) or next(
        (t for t in lead if OFFICIAL.match(t)), None)
    if q:
        return f"qualified as {q}"
    if not proximity:
        return None
    q = next((t for t in near if SAMPLING.match(t)), None)
    if q:
        return f"qualified as {q}"
    if _SECONDS.match(clause[start:end].strip()):
        t = next((t for t in near if TEMPORAL.match(t)), None)
        if t:
            return f"a duration ({t})"
    return None


# ------------------------------------------------------------------ splitting
SPLIT_CLAUSE = re.compile(r"[,;:()\[\]|]\s*|\s+[-–—]\s+|\s+(?=\b(?:and|but|while|whereas|"
                          r"although|though|whilst)\b)", re.I)


def sentences(text: str) -> list[str]:
    out = []
    for s in re.split(r"(?<=[.!?;])\s+|\n+", text):
        s = s.strip().lstrip("-*>#").strip()
        if s:
            out.append(s)
    return out


def clauses(sentence: str) -> list[str]:
    return [c.strip() for c in SPLIT_CLAUSE.split(sentence) if c and c.strip()]


# ------------------------------------------------------------------ the scan
@dataclass(frozen=True)
class Match:
    rule: str            # time, causal, quantity-location, quantity-adjacent
    sentence: str
    clause: str
    matched: str
    excused: str | None  # the reason, or None for a violation


def _quantities(sentence: str):
    """Each time quantity in the sentence with its clause and its excuse, if any."""
    for c in clauses(sentence):
        for m in TQ_RE.finditer(c):
            why = limited(c, m.start(), m.end()) or qualified(c, m.start(), m.end(), True)
            yield c, m, why


def scan(text: str) -> list[Match]:
    """Every pattern match, excused or not."""
    out = []
    sents = sentences(text)
    for i, s in enumerate(sents):
        for c in clauses(s):
            for rule, p in PATTERNS:
                for m in p.finditer(c):
                    why = limited(c, m.start(), m.end())
                    if why is None and rule == "time":
                        tq = TQ_RE.search(m.group(0))
                        if tq:
                            why = qualified(c, m.start() + tq.start(), m.start() + tq.end(),
                                            False)
                    out.append(Match(rule, s, c, m.group(0), why))
        here = LOC_RE.search(s)
        near = any(LOC_RE.search(sents[j]) for j in (i - 1, i + 1) if 0 <= j < len(sents))
        for c, m, why in _quantities(s):
            if here:
                out.append(Match("quantity-location", s, c, m.group(0), why))
            elif near and DIFF_RE.search(s):
                out.append(Match("quantity-adjacent", s, c, m.group(0), why))
    return out


def violations(text: str) -> list[str]:
    """Clauses that state a time finding or use causal wording without a limitation bound to
    the assertion (or, for a time quantity, a bound qualifier)."""
    return list(dict.fromkeys(m.clause for m in scan(text) if m.excused is None))


# Frozen pre-registration text that the scan flags but that cannot be edited without breaking
# its freeze record. Each clause was read by hand and is listed with the reason it states no
# time finding and no causal claim about performance. The exceptions are pinned to the frozen
# file: the test requires its hash to match the latest freeze record and the flagged set to
# equal this list exactly, so an edit to the file or a new flagged clause fails.
FROZEN_EXCEPTIONS = {
    "protocol.md": {
        "Between-driver differences are not pooled into statements about driving style.":
            "a prohibition; the negation governs 'pooled into statements about'",
        "Circuits are never chosen because they produced successful results earlier.":
            "a negated panel-selection rule; not about driving or lap time",
        "figure or report text presents a corner or zone time difference as a finding":
            "criterion F.3 itself ('No M09 table, figure or report text presents ...')",
        "**The cause** is genuine spatial uncertainty":
            "the cause of a registration disagreement (method), not of a performance difference",
        "which is why the guard never fires on the panel.":
            "why a software guard never triggers (method), not a performance explanation",
    },
}


def publication_violations(name: str, text: str) -> list[str]:
    """violations() less the documented exceptions of a frozen file."""
    allowed = FROZEN_EXCEPTIONS.get(name, {})
    return [c for c in violations(text) if c not in allowed]


# ------------------------------------------------------------------ the published inventory
DOCS = ("README.md", "report.md", "progress.md", "protocol.md", "dataset-ledger.md",
        "dataset-ledger.freeze.md", "results/README.md")
RESULTS = ("acquisition.csv", "claims.json", "evidence_counts.csv", "evidence_summary.csv",
           "h1_items.csv", "h1_strata.csv", "h2_items.csv", "h2_strata.csv", "h3_items.csv",
           "hypotheses.json", "target_grid_audit.csv")
BATTLE = ("phase_laps", "phase_pair", "downstream_laps", "downstream_pair")
COHORT = ("cohort_verdicts", "cohort_variability", "downstream_cohort_verdicts",
          "downstream_cohort_profiles", "downstream_cohort_coverage")
OPTIONAL = ("cohort_exclusions",)       # written only when the gate excluded a lap
FIGURES = ("_A_full_circuit", "_B_synchronized_telemetry", "_C_corner_anatomy_Z",
           "_D_exit_to_straight", "_E_repeated_laps", "_F_measurement_integrity",
           "_G_cross_circuit")
TEXT_SUFFIX = {".md", ".csv", ".json"}
NOT_TEXT = {".png", ".sha256"}          # figures (scanned as rendered text) and freeze records


def expected(m09: Path = M09) -> set[str]:
    """Files the publication must contain. Derived from the hypothesis record's session list
    and each session's summary, never from a directory listing, so a missing file fails."""
    exp = set(DOCS) | {f"results/{f}" for f in RESULTS} | {"figures/figure_text.json"}
    hyp = json.loads((m09 / "results" / "hypotheses.json").read_text(encoding="utf-8"))
    for sid in hyp["sessions"]:
        base = f"results/sessions/{sid}"
        exp |= {f"{base}/summary.json", f"{base}/manifest.json"}
        sp = m09 / base / "summary.json"
        if not sp.exists():
            continue
        s = json.loads(sp.read_text(encoding="utf-8"))
        for b, v in s["battles"].items():
            exp |= {f"{base}/{b}/{t}.csv" for t in BATTLE}
            if (v.get("cohort") or {}).get("status") not in (None, "unsupported"):
                exp |= {f"{base}/{b}/{t}.csv" for t in COHORT}
    return exp


def present(m09: Path = M09) -> set[str]:
    return {p.relative_to(m09).as_posix() for p in m09.rglob("*") if p.is_file()}


def tracked(m09: Path = M09) -> set[str] | None:
    """Files git tracks under the chapter (None outside a git checkout)."""
    try:
        out = subprocess.run(["git", "ls-files", "--", m09.as_posix()], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        return None
    pre = m09.relative_to(ROOT).as_posix() + "/"
    return {line[len(pre):] for line in out.splitlines() if line.startswith(pre)}


FIGURE_TEXT = "figures/figure_text.json"


def scanned(m09: Path = M09) -> list[Path]:
    """Every text file of the chapter. Only the canonical figures/figure_text.json is excluded
    (it is scanned as rendered figure text); a file of that name elsewhere is scanned."""
    return sorted(p for p in m09.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIX
                  and p.relative_to(m09).as_posix() != FIGURE_TEXT)


def figures(m09: Path = M09) -> set[str]:
    """Every image in the chapter's figures folder, whatever its name."""
    return {p.stem for p in (m09 / "figures").glob("*.png")}


def unscannable(m09: Path = M09) -> list[str]:
    """Chapter files that are neither scanned text, figure_text.json, figures nor freeze
    records: a new kind of published file must be added to the scan deliberately."""
    return sorted(f for f in present(m09) if Path(f).suffix not in TEXT_SUFFIX | NOT_TEXT)


def rendered_text(m09: Path = M09) -> dict[str, str]:
    """figures/figure_text.json, one string per figure. Lines wrapped inside one text object
    are joined, so a wrapped sentence is read as a sentence."""
    raw = json.loads((m09 / "figures" / "figure_text.json").read_text(encoding="utf-8"))
    return {k: "\n".join(" ".join(s.split()) for s in v) for k, v in raw.items()}


def figure_script_strings() -> str:
    """Every string literal, including f-string text parts, in scripts/m09_figures.py."""
    import ast
    tree = ast.parse((ROOT / "scripts" / "m09_figures.py").read_text(encoding="utf-8"))
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            out.append("".join(v.value for v in node.values
                               if isinstance(v, ast.Constant) and isinstance(v.value, str)))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            out.append(node.value)
    return "\n".join(out)


def surfaces(m09: Path = M09):
    """(name, text) for every scanned surface."""
    for p in scanned(m09):
        yield p.relative_to(m09).as_posix(), p.read_text(encoding="utf-8")
    for k, v in rendered_text(m09).items():
        yield f"figures/{k}.png (rendered)", v
    yield "scripts/m09_figures.py (strings)", figure_script_strings()


def main() -> int:
    missing = sorted(expected() - present())
    no_text = sorted(figures() ^ set(rendered_text()))
    print(f"inventory: {len(expected())} expected, {len(scanned())} text files scanned, "
          f"{len(rendered_text())} figures; missing: {missing or 'none'}; "
          f"unscannable: {unscannable() or 'none'}; "
          f"figures without rendered text (or text without figure): {no_text or 'none'}")
    bad, excused = [], []
    for name, text in surfaces():
        frozen = FROZEN_EXCEPTIONS.get(name, {})
        for m in scan(text):
            if m.excused is None and m.clause in frozen:
                m = Match(m.rule, m.sentence, m.clause, m.matched, f"frozen: {frozen[m.clause]}")
            (excused if m.excused else bad).append((name, m))
    print(f"\nviolations: {len(bad)}")
    for name, m in bad:
        print(f"  [{name}] {m.rule}: «{m.matched}» in: {m.clause}")
    # the manual worksheet: each distinct excused clause once, with where it occurs
    groups: dict[tuple, list[str]] = {}
    for name, m in excused:
        groups.setdefault((m.rule, m.excused, m.matched, m.clause), []).append(name)
    print(f"\nexcused matches for manual inspection: {len(excused)} "
          f"({len(groups)} distinct clauses)")
    for (rule, why, matched, clause), names in sorted(groups.items(), key=lambda g: g[1][0]):
        where = names[0] + (f" and {len(names) - 1} more" if len(names) > 1 else "")
        print(f"  [{where}] {rule}, {why}: «{matched}» in: {clause[:200]}")
    return 1 if bad or missing or no_text else 0


if __name__ == "__main__":
    sys.exit(main())
