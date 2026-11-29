# M07 dataset ledger

Every session M07 touched. M07 downloaded **no session data**: every run used the local FastF1 cache in offline mode (`data/cache/`, git-ignored, never committed). The backend refuses, before any data request, every session the M06 firewall marks as anything other than development (`apex.validation.catalogue.session_role`), so the M06 validation panel (2025 Monza, Hungaroring and Spa) and the sealed sessions (Monaco, Interlagos) were never opened. A reserved circuit is refused in every season.

| Session | Field | Cached since | M07 role | Result |
|---|---|---|---|---|
| 2026 Azerbaijan GP Q (Baku) | 22 | M03 (Nov 2026) | Regression baseline (legacy and default modes) | see [report](report.md) |
| 2025 Japanese GP Q (Suzuka) | 20, Q2 red flag | M02b | Cross-season verification | see report |
| 2024 Canadian GP Q (Montréal) | n/a | **not cached** at this stage | Proposed panel case | Not used here; acquired later as a prospective session (below) |
| Other cached development sessions (2020–2026) | 20 or 22 | M06 development tier | Generalisation sweep | see report |

The proposed Canada 2024 case was not replaced silently. Its circuit (Montréal) is also cached for 2026 as an M06 development session, which the sweep uses as an ordinary generalisation case, not as a stand-in for 2024.

## Remediation acquisitions (28 November 2026)

Two kinds of metadata were acquired during the remediation, both under the owner's remediation assignment of 28 November 2026. No car, position, lap, weather or message data was requested, and no reserved or sealed M06 session was touched.

| What | Source | Scope | Stored | Committed record |
|---|---|---|---|---|
| FIA *Final Qualifying Classification* (timing sheet) for each of the 13 sessions | fia.com document listings, one PDF per session | 13 documents | PDF, extracted text and parsed transcription in `data/reference/fia/local/` (git-ignored: reuse rights of the full sheet are not established) | [`data/reference/fia/sources.csv`](../../../data/reference/fia/sources.csv): document number, title, publication date and local time, URL, SHA-256, size, retrieval time (UTC), extraction tool (`pdftotext 4.06 -raw` and `apex.qualifying.fia_document`), and any other qualifying-classification documents in the listing |
| Circuit corner and marshal-sector markers | MultiViewer circuit API, `/api/v1/circuits/{circuit_key}/{year}`, the endpoint FastF1's `Session.get_circuit_info()` uses; one request per session, any other URL refused by the script | 13 requests, all HTTP 200 | FastF1's own HTTP cache in `data/cache/` (git-ignored) | [`results/circuit_marker_acquisition.csv`](results/circuit_marker_acquisition.csv): circuit key, URL, HTTP status, size, SHA-256 of the response, retrieval time (UTC), FastF1 version and marker counts |

- **Scripts:** `scripts/m07_fia_fetch.py` (with `--check`, which re-hashes and re-parses the local files) and `scripts/m07_markers_fetch.py`.
- **Sakhir 2020 (outer layout, circuit key 148):** the provider returns no corner and no marshal-sector markers. The battles keep data-defined zone labels and no turn numbers are invented.
- **Baku 2026:** the FIA PDF has the same SHA-256 as M03 recorded on 12 November 2026, and the parsed sheet equals M03's hand transcription in all 242 compared cells.

## Prospective sessions for the final verification (recorded 28 November 2026, before download)

Owner authorisation: the M07 final-corrections assignment of 28 November 2026 gives standing authorisation to download Grand Prix qualifying development sessions needed to complete and verify M07, through FastF1 only, excluding M06 reserved and sealed sessions. Each session below was checked against the M06 firewall (`apex.validation.catalogue.session_role`: development) before this entry was written, and none had been opened by M07 before.

| Session | Purpose |
|---|---|
| 2024 Canadian GP Q (Montréal) | The original third panel case; the Russell and Verstappen Q3 tie on identical times (set-time tie-break); damp conditions |
| 2023 Dutch GP Q (Zandvoort) | Wet and drying conditions, red flags, a banked short circuit |
| 2024 British GP Q (Silverstone) | Changing weather during qualifying; a fast permanent circuit |
| 2023 Austrian GP Q (Spielberg) | Many track-limit deletions: stresses the deciding-lap evidence rules |
| 2024 Abu Dhabi GP Q (Yas Marina) | Night session on a permanent circuit; a 20-car field |
| 2019 German GP Q (Hockenheim) | An earlier season (2019) and a circuit not otherwise covered |
| 2024 Chinese GP Q (Shanghai) | A sprint weekend (Grand Prix qualifying only) on a circuit not otherwise covered |

For each: FastF1 session data (laps, car and position telemetry, weather, race-control messages) into the git-ignored `data/cache/`; the FIA *Final Qualifying Classification* through `scripts/m07_fia_fetch.py`; the circuit markers through `scripts/m07_markers_fetch.py`. Nothing from these downloads is committed except the registry rows (links and hashes) and the marker acquisition record.
