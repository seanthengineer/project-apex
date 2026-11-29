# FIA classification registry for the M07 sessions

[`sources.csv`](sources.csv) registers the FIA *Final Qualifying Classification* of each of the 20 M07 development sessions. For every session it records:

- the document number, title, publication date and local time;
- the URL and the SHA-256 of the PDF I retrieved, with its size and retrieval time;
- the name of the local transcription and how it was made.

The registry holds links and fingerprints only. The PDFs, their text and the transcriptions stay in the git-ignored `local/` folder under the licensing rules in [README.md](README.md).

## How the local files are rebuilt

```bash
python scripts/m07_fia_fetch.py          # locate, download, fingerprint and transcribe
python scripts/m07_fia_fetch.py --check  # re-hash every PDF and re-parse every text-layer sheet
```

The script finds each document in the FIA listing for its event and saves the PDF to `local/pdf/`. It extracts the text with `pdftotext -raw` and parses it with `apex.qualifying.fia_document` into `local/<year>_<event>_final_qualifying_classification_doc<N>.parsed.csv`.

Two sheets carry the table as an image with no text layer:

- 2023 Dutch Grand Prix, Doc 48;
- 2019 German Grand Prix, Doc 40.

For those I rendered the PDF pages and transcribed them by hand into `<stem>.manual.csv`. The registry labels both as manual transcriptions. A hand transcription has no 107 % percentage or status columns. `apex.qualifying.fia_document.read_transcription` returns those columns blank and never infers them. Without a transcription, the session is reported as unverified rather than guessed.

## How the registry is used

`apex.comparison.fia` compares every FIA entry with the FastF1 classification:

- whether each driver is listed on both records;
- driver identity;
- position;
- Q1, Q2 and Q3 times to the millisecond.

It also re-derives each knockout boundary and each identical-time order from the FIA times and times of day. Published outputs carry counts and the disagreeing fields only.

Car numbers are compared in their official form: the sheet's `04` or `4.0` is car `4`, and the printed form is kept in `driver_number_raw`.

I checked the parser against the one independent transcription available, M03's hand transcription of Baku 2026 Doc 51. They agree in all 242 compared cells.

FIA agreement is agreement between two records of the same official timing. It does not physically validate the timing itself.
