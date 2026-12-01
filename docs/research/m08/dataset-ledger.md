# M08 dataset ledger

This ledger lists every session M08 touched, with its role, its purpose, its source and the firewall decision. Every prospective row was written **before** that session was requested.

- **Source:** all session data comes from FastF1 3.9.2 (the F1 live-timing API). It is cached in the git-ignored `data/cache/` and never committed.
- **Firewall:** `apex.validation.catalogue.assert_access` with purpose "development" runs on event metadata before every request. It refuses Monza, Hungaroring, Spa, Monaco and Interlagos in every season.
- **Protected sessions:** no M06 validation or sealed session has ever been requested, opened or inspected, and no release record exists.

## Development sessions (cached before M08; no new download)

| Session | Cached since | M08 use |
|---|---|---|
| 2019 German GP Q (Hockenheim) | M07 | position survey; the Hockenheim diagnosis; M07 battles with and without the screen |
| 2020 Russian GP Q (Sochi) | M06 | survey; synthetic bases; R0 (all modes); prospective-runner dry run |
| 2020 Sakhir GP Q (outer layout) | M06 | survey; R0 consistent |
| 2021 Portuguese GP Q (Portimão) | M06 | survey; synthetic bases; R0 (all modes) |
| 2021 Russian GP Q (Sochi, wet) | M06 (excluded there as wet) | survey only |
| 2022 French GP Q (Paul Ricard) | M06 | survey; R0 consistent |
| 2023 Austrian GP Q (Spielberg) | M07 | survey |
| 2023 Dutch GP Q (Zandvoort) | M07 | survey; synthetic bases |
| 2024 Chinese GP Q (Shanghai) | M07 | survey |
| 2024 Canadian GP Q (Montréal) | M07 | survey |
| 2024 British GP Q (Silverstone) | M07 | survey; synthetic bases |
| 2024 Abu Dhabi GP Q (Yas Marina) | M07 | survey |
| 2025 Japanese GP Q (Suzuka) | M02b | survey; synthetic bases; R0 (all modes); M07 negative control |
| 2025 Saudi Arabian GP Q (Jeddah) | M06 | survey; R0 consistent |
| 2026 Australian GP Q (Albert Park) | M06 | survey; R0 consistent; M07 battles with and without the screen |
| 2026 Canadian GP Q (Montréal) | M06 | survey; R0 consistent; M07 battles with and without the screen |
| 2026 Azerbaijan GP Q (Baku) | M03 | survey; synthetic bases; R0 (all modes); M07 battles with and without the screen |
| 2026 Singapore GP Q (Marina Bay) | M06 | survey; R0 consistent; M07 battles with and without the screen |
| 2026 Mexico City GP Q | M06 | survey; R0 consistent; M07 battles with and without the screen |
| 2026 Las Vegas GP Q | M06 | survey; R0 consistent |

## Prospective sessions (protocol §4.2; rows written 30 November 2026, before download)

The authorisation is the owner's M08 assignment: "Routine downloads of eligible development qualifying sessions are authorized."
- **Purpose:** each session is opened once to evaluate the frozen methods (protocol §7).
- **Data requested:** laps, car and position telemetry, and race-control messages, through FastF1 only. No weather was requested beyond FastF1's defaults, and no FIA document or circuit-marker request was made.
- **Firewall:** every row was checked with `session_role` (development) before it was written.

| # | Session | Firewall role | Purpose | Acquisition | Outcome |
|---|---|---|---|---|---|
| 1 | 2018 United States GP Q (COTA) | development | prospective evaluation | downloaded 30 Nov 2026 23:43 UTC (FastF1, online) | gates passed (97 cohort laps, 10 teams, dry); frozen M06 fold build raised `FoldError` (amendment A1) |
| 2 | 2025 Qatar GP Q (Losail) | development | prospective evaluation | downloaded 30 Nov 2026 23:56 UTC | gates passed (147 laps, 10 teams, dry) |
| 3 | 2022 Miami GP Q | development | prospective evaluation | downloaded 1 Dec 2026 00:19 UTC | gates passed (142 laps, 10 teams, dry) |
| 4 | 2020 Eifel GP Q (Nürburgring) | development | prospective evaluation | downloaded 1 Dec 2026 00:40 UTC | gates passed (128 laps, 10 teams, dry) |
| 5 | 2022 Emilia Romagna GP Q (Imola) | development | prospective evaluation | downloaded 1 Dec 2026 00:57 UTC | gates passed (134 laps, 10 teams); 16.9 % of timed laps on intermediate or wet tyres, below the frozen 20 % replacement threshold, so kept |
| 6 | 2021 Turkish GP Q (Istanbul) | development | prospective evaluation | downloaded 1 Dec 2026 01:09 UTC | gates passed (140 laps, 10 teams, dry) |

Replacements (protocol §4.1, rule 5) are added below, each with its reason, before the replacement is downloaded.

**No replacement was needed.** All six selected sessions were acquired and passed the wet rule and M06's quality gates, so no reserve circuit was opened.

**Prospective counterfactual runs (protocol §7.1 step 4).** The identity and consistent counterfactuals re-derived the five prospective sessions from their cached raw streams, with no new download. COTA 2018 was skipped because its frozen fold build fails (amendment A1), so it has no standard pipeline to counterfactualise.

**Identity re-runs (amendment A3, 1 December 2026).** The identity control alone was re-run on nine development sessions (Sochi 2020, Portimão 2021, Paul Ricard 2022, Suzuka 2025, Jeddah 2025, Albert Park 2026, Baku 2026, Montréal 2026, Las Vegas 2026), from the cache, with no download.
