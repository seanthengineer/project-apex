# M08A dataset ledger

This ledger lists every session M08A touched, with its role and purpose. The reserve row was written **before** that session was requested.

- **Source:** all session data comes from FastF1 3.9.2 (the F1 live-timing API). It is cached in the git-ignored `data/cache/` and never committed.
- **Firewall:** `apex.validation.catalogue.assert_access`, with purpose "development", runs before every request. It is unchanged.
  - It still refuses Monza, Hungaroring, Spa, Monaco and Interlagos in every season.
  - Checked on 1 December 2026: `session_role(2025, "Italian Grand Prix", "Monza", "Q")` returns "validation".
- **Protected sessions:** no M06 validation or sealed session has ever been requested, opened or inspected, and no release record exists.

## Sessions reused from the cache (no download)

| Sessions | Role | M08A use |
|---|---|---|
| The 20 M08 development sessions | development | target-lap integrity study; G4 re-runs (Hockenheim 2019, Suzuka 2025); G2 dry run (Sochi 2020) |
| M06's 12-circuit panel | development | R0 consistent-mode re-runs with the A2 runner (calibration-only condition) |
| The six M08 prospective sessions (COTA 2018, Losail 2025, Miami 2022, Nürburgring 2020, Imola 2022, Istanbul 2021) | **previously exposed** development data | target-lap integrity study, the COTA investigation, failure-semantics tables. Never treated as unseen |

## Reserve session (M08 protocol §10; M08A protocol v2 §2)

**Authorisation:** the owner's M08A assignment: "Authorize no more than one justified new reserve-session acquisition under this assignment."
- **Purpose:** re-evaluate the post-evaluation correction of M08 amendment A3 (the T3 band) on an untouched reserve.
- **Data requested:** laps, car and position telemetry, and race-control messages, through FastF1 only. No FIA document or circuit-marker request.
- **Unopened status:** verified before this row was written.
  - The FastF1 cache has no folder for the event.
  - None of the 298 cached HTTP responses refers to it.
  - No repository record names it.
- **Firewall:** `session_role(2023, "Spanish Grand Prix", "Barcelona", "Q")` returns "development", and `reserved_circuit` returns none.

| # | Session | Rule | Firewall role | Purpose | Acquisition | Outcome |
|---|---|---|---|---|---|---|
| R1 | 2023 Spanish GP Q (Barcelona, 2023 layout) | M08 §4.1: first reserve circuit; season by rule 4 (2023 had 2 sessions, the fewest among 2023–2026) | development | §10 reserve re-evaluation (protocol v2 §4) | **failed** 1 Dec 2026 17:22 UTC: the F1 live-timing service answered every request with HTTP 401 (authorisation required) | **NOT EVALUABLE** (acquisition failure); no replacement acquired |

### Outcome of the acquisition attempt (recorded after it, 1 December 2026)

- **What failed.** FastF1 3.9.2 requested session info, driver list, session status, track status, timing data, car data, position data and race-control messages. Each request failed, and FastF1 reported that it could not sign in to an F1 account.
- **Cause.** A direct request for a static file of a session that M08 downloaded on 30 November (2020 Russian GP Q, `SessionInfo.jsonStream`) now also returns **HTTP 401**. The provider began requiring authorisation for its live-timing archive after the M08 downloads, whose logs carry no authentication warning.
- **No credentials.** Obtaining or supplying credentials is outside this assignment ("Do not ... retrieve credentials"), so none was entered.
- **What the attempt retrieved.** Only the jolpica (Ergast-compatible) qualifying classification of 2023 round 7, which FastF1 fetches as its results fallback: driver list, classified positions and Q1–Q3 times.
  - No timing message, lap, car or position sample, or race-control message was obtained.
  - The session's cache folder holds no file.
  - I did not examine the classification.
- **Status of the reserve.** Its timing and telemetry remain **unopened**, but its official classification is now cached. A future use must disclose that exposure.
- **No replacement.** Under protocol v2 §2, no replacement session was attempted; every live-timing request would meet the same refusal.

**No replacement.** If this session fails the wet rule or a quality gate, or cannot be acquired, no other session is acquired (protocol v2 §2). The reserve results are then NOT EVALUABLE.
