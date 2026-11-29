"""Locate, fingerprint and transcribe the FIA Final Qualifying Classification of each M07 session.

For every session in SESSIONS this script:
  1. reads the FIA document listing for the event and finds the *Final Qualifying
     Classification* PDF (every other qualifying-classification document, e.g. a correction, is
     recorded so a superseding version cannot pass unnoticed);
  2. downloads it to data/reference/fia/local/pdf/ (git-ignored) and records its SHA-256;
  3. extracts the text with pdftotext -raw (xpdf / poppler, shipped with Git for Windows) and
     parses it with apex.qualifying.fia_document;
  4. writes the transcription to data/reference/fia/local/ (git-ignored) and one metadata row to
     data/reference/fia/sources.csv (committed: links, document identity and hashes only).

No official sheet, extracted text or full transcription is committed (data/reference/fia/
README.md: reuse rights are not established). Usage:

    python scripts/m07_fia_fetch.py            # all sessions
    python scripts/m07_fia_fetch.py --check    # re-verify local files against sources.csv
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shutil
import subprocess
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from apex.qualifying.fia_document import (  # noqa: E402
    FiaParseError,
    parse_classification,
    parse_header,
    read_transcription,
)

FIA = "https://www.fia.com"
LISTING = FIA + "/documents/championships/fia-formula-one-world-championship-14/season/{sid}/event/{event}"
SEASON_IDS = {2019: "season-2019-971", 2020: "season-2020-1059", 2021: "season-2021-1108", 2022: "season-2022-2005",
              2023: "season-2023-2042", 2024: "season-2024-2043", 2025: "season-2025-2071",
              2026: "season-2026-2072"}
# the 13 cached M07 development sessions (docs/research/m07/dataset-ledger.md)
SESSIONS = [(2020, "Russian Grand Prix"), (2020, "Sakhir Grand Prix"),
            (2021, "Portuguese Grand Prix"), (2021, "Russian Grand Prix"),
            (2022, "French Grand Prix"), (2025, "Japanese Grand Prix"),
            (2025, "Saudi Arabian Grand Prix"), (2026, "Australian Grand Prix"),
            (2026, "Azerbaijan Grand Prix"), (2026, "Canadian Grand Prix"),
            (2026, "Las Vegas Grand Prix"), (2026, "Mexico City Grand Prix"),
            (2026, "Singapore Grand Prix"),
            # prospective sessions for the final verification (dataset ledger, 28 Nov 2026)
            (2024, "Canadian Grand Prix"), (2023, "Dutch Grand Prix"),
            (2024, "British Grand Prix"), (2023, "Austrian Grand Prix"),
            (2024, "Abu Dhabi Grand Prix"), (2019, "German Grand Prix"),
            (2024, "Chinese Grand Prix")]
LOCAL = ROOT / "data" / "reference" / "fia" / "local"
REGISTRY = ROOT / "data" / "reference" / "fia" / "sources.csv"
UA = {"User-Agent": "Mozilla/5.0 (compatible; research script)"}


def pdftotext() -> str:
    exe = shutil.which("pdftotext")
    if exe is None:
        for c in (r"C:\Program Files\Git\ucrt64\bin\pdftotext.exe",
                  r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"):
            if Path(c).exists():
                return c
        raise SystemExit("pdftotext not found (xpdf or poppler); install it or add it to PATH")
    return exe


def get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def slug(event: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", event.lower()).strip("_")


def pdf_path(year: int, event: str) -> Path:
    return LOCAL / "pdf" / f"{year}_{slug(event)}_final_qualifying_classification.pdf"


def find_documents(year: int, event: str) -> tuple[str, str, list[str]]:
    listing = LISTING.format(sid=SEASON_IDS[year], event=urllib.parse.quote(event))
    html = get(listing).decode("utf-8", "replace")
    hrefs = sorted(set(re.findall(r'href="([^"]+\.pdf)"', html)))
    names = {h: urllib.parse.unquote(h).lower().replace("_", " ") for h in hrefs}
    names = {h: n for h, n in names.items() if "sprint" not in n}   # sprint qualifying is another session
    final = [h for h, n in names.items() if "final qualifying classification" in n]
    other = [h for h, n in names.items() if "qualifying classification" in n and h not in final
             and "provisional" not in n]
    if len(final) != 1:
        raise SystemExit(f"{year} {event}: {len(final)} final qualifying classification "
                         f"documents in {listing}: {final}")
    def url(h):
        return urllib.parse.urljoin(FIA, urllib.parse.quote(urllib.parse.unquote(h)))
    return url(final[0]), listing, [url(h) for h in other]


def extract(exe: str, pdf: Path) -> str:
    return subprocess.run([exe, "-raw", "-enc", "UTF-8", str(pdf), "-"], check=True,
                          capture_output=True).stdout.decode("utf-8")


def fetch(year: int, event: str, exe: str, version: str) -> dict:
    url, listing, other = find_documents(year, event)
    pdf = pdf_path(year, event)
    pdf.parent.mkdir(parents=True, exist_ok=True)
    data = get(url)
    pdf.write_bytes(data)
    sha = hashlib.sha256(data).hexdigest()
    text = extract(exe, pdf)
    head = parse_header(text)
    stem = f"{year}_{slug(event)}_final_qualifying_classification_doc{head['document']}"
    method = f"pdftotext {version} -raw; apex.qualifying.fia_document"
    try:
        table = parse_classification(text)
        name = f"{stem}.parsed.csv"
        table.to_csv(LOCAL / name, index=False)
    except FiaParseError as e:
        # some sheets carry the table as an image (no text layer): only a local manual
        # transcription from the PDF can be used, and it is labelled as such
        manual = LOCAL / f"{stem}.manual.csv"
        if not manual.exists():
            print(f"{year} {event}: Doc {head['document']}: {e}; no text layer and no local "
                  f"manual transcription ({manual.name}): FIA verification unavailable")
            return {"year": year, "event": event, "document": head["document"],
                    "title": head["title"], "published_date": head["published_date"],
                    "published_time_local": head["published_time"],
                    "event_line": head["event_line"], "url": url, "sha256": sha,
                    "bytes": len(data), "retrieved_utc": datetime.now(timezone.utc)
                    .strftime("%Y-%m-%dT%H:%M:%SZ"), "transcription": "",
                    "extraction": f"none: {e}", "drivers": 0, "not_classified": 0,
                    "other_classification_documents": " ".join(other),
                    "listing_url": listing}
        table = read_transcription(manual)
        name = manual.name
        method = "manual transcription of the PDF image (local, git-ignored); no text layer"
    nc = int((~table.classified.astype(bool)).sum())
    print(f"{year} {event}: Doc {head['document']} {head['published_date']} "
          f"{head['published_time']}, {len(table)} drivers ({nc} not classified), "
          f"sha {sha[:12]}" + (f", OTHER VERSIONS: {other}" if other else ""))
    return {"year": year, "event": event, "document": head["document"],
            "title": head["title"], "published_date": head["published_date"],
            "published_time_local": head["published_time"], "event_line": head["event_line"],
            "url": url, "sha256": sha, "bytes": len(data),
            "retrieved_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "transcription": name,
            "extraction": method,
            "drivers": len(table), "not_classified": nc,
            "other_classification_documents": " ".join(other), "listing_url": listing}


def check() -> int:
    """Re-hash the local PDFs and re-parse them; non-zero exit on any difference."""
    reg, exe, bad = pd.read_csv(REGISTRY), pdftotext(), 0
    for r in reg.itertuples():
        pdf = pdf_path(r.year, r.event)
        if not pdf.exists():
            print(f"{r.year} {r.event}: local PDF missing (run without --check)")
            bad += 1
            continue
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != r.sha256:
            print(f"{r.year} {r.event}: SHA-256 differs from sources.csv")
            bad += 1
        if not isinstance(r.transcription, str) or not r.transcription.endswith(".parsed.csv"):
            print(f"{r.year} {r.event}: no text layer; transcription {r.transcription or 'none'}"
                  " is not re-parsed")
            continue
        fresh = parse_classification(extract(exe, pdf))
        saved = pd.read_csv(LOCAL / r.transcription, dtype=str, keep_default_na=False)
        if not fresh.astype(str).replace({"nan": "", "None": ""}).reset_index(drop=True).equals(
                saved.reindex(columns=fresh.columns).astype(str)
                .replace({"nan": "", "None": ""})):
            print(f"{r.year} {r.event}: saved transcription differs from a fresh parse")
            bad += 1
    print("all local FIA sources match sources.csv" if not bad else f"{bad} problem(s)")
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check:
        return check()
    exe = pdftotext()
    v = subprocess.run([exe, "-v"], capture_output=True, text=True)
    m = re.search(r"version ([\d.]+)", v.stderr + v.stdout)
    rows = [fetch(y, e, exe, m.group(1) if m else "unknown") for y, e in SESSIONS]
    pd.DataFrame(rows).to_csv(REGISTRY, index=False)
    print(f"wrote {REGISTRY.relative_to(ROOT)} ({len(rows)} sessions)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
