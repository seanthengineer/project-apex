# Official FIA classifications: policy and local use

**No official FIA timing sheet or full transcription is committed to this repository.**

FIA classifications carry this notice:

> No part of these results/data may be reproduced … without prior permission of the copyright holder

The only exception is for press and similar publications. Reuse rights for this project have not been established, so APEX:
- **links** to the official documents;
- records a **SHA-256 fingerprint** of the retrieved PDF, so the exact source can be identified;
- commits only **minimal battle-level benchmark values**: [`tests/qualifying/data/baku2026_benchmark.json`](../../../tests/qualifying/data/baku2026_benchmark.json);
- keeps any full transcription in the **git-ignored** folder `data/reference/fia/local/`.

| Session | Official source | Published | SHA-256 of retrieved PDF (12 Nov 2026) |
|---|---|---|---|
| 2026 Azerbaijan GP qualifying | FIA Document 51, *Final Qualifying Classification* (Timing Sheet), the Stewards. [PDF](https://www.fia.com/system/files/decision-document/2026_azerbaijan_grand_prix_-_final_qualifying_classification.pdf) | 25 Sep 2026, 19:55 local | `48d1249cf27670429c9d71ff31b31f189f436ed04507dadb9940efbc6496b2a8` |

## All M07 sessions (registry, 28 November 2026)

[`sources.csv`](sources.csv) registers the FIA *Final Qualifying Classification* of each of the 13 M07 development sessions: document number, publication date and local time, URL, SHA-256 of the retrieved PDF, retrieval time and the extraction method. It holds links and fingerprints only.

`python scripts/m07_fia_fetch.py` rebuilds the local files: it finds each document in the FIA listing for the event, downloads the PDF to `local/pdf/`, extracts its text with `pdftotext -raw` and parses it with `apex.qualifying.fia_document` into `local/<year>_<event>_final_qualifying_classification_doc<N>.parsed.csv`. `--check` re-hashes the PDFs and re-parses them against the saved transcriptions. Everything under `local/` stays git-ignored. The M07 backend (`apex.comparison.fia`) compares every entry with FastF1 and publishes only counts and disagreeing fields.

The parser was checked against the only independent transcription available: M03's hand transcription of Baku Doc 51 below. The two agree in all 242 compared cells.

## Optional local transcription (full verification)

`scripts/m03_battle_discovery.py` uses a local transcription when one is present. It then cross-checks every FastF1 classification field and confirms each counted lap against the FIA time of day.

Without a local transcription, both checks are skipped and reported as unavailable. Battle identification still runs from FastF1.

**To reproduce the full check:**
1. Download the PDF from the link above.
2. Check the SHA-256.
3. Transcribe it to `data/reference/fia/local/2026_azerbaijan_q_final_classification_doc51.csv` with these columns:

```
position,driver_number,driver,driver_name,entrant,
q1,q1_laps,q1_set_local,q2,q2_laps,q2_set_local,q3,q3_laps,q3_set_local
```

Times are `m:ss.mmm`. `qN_set_local` is the printed circuit local time of day (`hh:mm:ss`). Blank cells mean no time. `driver` is the three-letter code; all other values are as printed.
