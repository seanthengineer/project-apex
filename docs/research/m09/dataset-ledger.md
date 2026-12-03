# M09 dataset ledger (prospective panel, protocol section E)

**Purpose.** This ledger fixes the M09.5 research panel, its order and its fallbacks before any panel session is requested.

**Freeze.**
- The selection is frozen as [`dataset-ledger.freeze.md`](dataset-ledger.freeze.md), an exact copy of this file taken at the freeze.
- [`panel.sha256`](panel.sha256) hashes that copy together with `scripts/m09_panel.py`, the runner that implements it.
- This live ledger only receives the acquisition outcomes at the end. Any other change to the selection needs a dated amendment.

**How the panel was selected.**
- **Inputs.** Circuit and season metadata only:
  - the FastF1 event schedule (`fastf1.get_event_schedule`, fetched 3 December 2026): event names, locations, dates, formats;
  - the validation firewall's role for each session (`apex.validation.catalogue.session_role`);
  - general published descriptions of each circuit (approximate figures, listed below).
- **What was not examined.** No telemetry, lap time, classification or APEX analysis of any panel session (or of any fallback) was examined. None of these sessions was in the FastF1 cache at the freeze.
- **General knowledge.** The author has general public knowledge of some historical qualifying results. It was not used: the selection rule is circuit character, era and novelty.

## Selection rules (protocol E.1 to E.4, F.8)

- **Size.** At least six qualifying sessions. At least three at circuits not previously analysed in APEX research, at least two regulation eras, and low-speed-dominant, high-speed-dominant and street layouts.
- **Circuit.** A circuit is a venue with its configuration, as in the M06 ledger ("Circuit / configuration").
- **Previously analysed.** These venues were analysed in M02 to M08A and do not count as new:
  - Suzuka, Baku, Marina Bay, Sakhir Outer, Jeddah, Montréal, Sochi, Paul Ricard, Mexico City;
  - Las Vegas, Portimão, Albert Park, Zandvoort, Silverstone, Spielberg, Yas Marina;
  - Hockenheim, Shanghai, COTA, Losail, Miami, Nürburgring, Imola, Istanbul.
- **Excluded:**
  - **Reserved circuits.** Monza, Hungaroring, Spa, Monaco and Interlagos are excluded in every season by M06 decision D1. The firewall is unchanged.
  - **Barcelona.** Excluded in every season. The deferred M08A reserve (2023 Spanish GP) must remain an unseen circuit, and that session's classification is already exposed.
  - **2026 Bahrain GP.** The schedule lists it at the location "Kuala Lumpur", an unresolved metadata inconsistency.
- **Already-cached sessions.** None is used: they are development or regression data (E.3).

## Panel

All six slots are qualifying (Q) sessions with the development firewall role. Eras: 2018–2021, 2022–2025 and 2026.

| Slot | Season and Grand Prix | Circuit and layout | Era | New to APEX? | Research strata |
|---|---|---|---|---|---|
| P1 | 2020 Tuscan GP (Mugello) | Autodromo del Mugello | 2018–2021 | **yes** (new venue) | high-speed-dominant, permanent, elevation |
| P2 | 2024 Bahrain GP (Sakhir) | Bahrain International Circuit, Grand Prix layout | 2022–2025 | **yes, as a configuration**: only the venue's Outer layout (2020 Sakhir GP) was analysed (M06) | heavy-braking stop-go, long straights, permanent |
| P3 | 2026 Spanish GP (Madrid) | Madring (street and venue hybrid) | 2026 | **yes** (new venue) | street, low to medium speed |
| P4 | 2024 Singapore GP (Marina Bay) | Marina Bay, 2023 layout | 2022–2025 | no (2026 session analysed in M06 to M08) | low-speed-dominant, street |
| P5 | 2021 Saudi Arabian GP (Jeddah) | Jeddah Corniche | 2018–2021 | no (2025 session analysed in M06 to M08) | high-speed-dominant, street |
| P6 | 2019 Mexican GP (Mexico City) | Hermanos Rodríguez | 2018–2021 | no (2026 session analysed in M06 to M08) | low-speed stadium section, long straight, altitude |

**Coverage.**
- **New circuits:** P1, P2 and P3. P2 is new as a configuration of a previously analysed venue; this is disclosed, and reported with F.8.
- **Strata.**
  - Low-speed-dominant: P4, P6.
  - High-speed-dominant: P1, P5.
  - Street: P3, P4, P5.
  - Heavy braking and long straights: P2, P6.

## Circuit characteristics (approximate published figures; not session data)

| Slot | Length, turns | Character relevant to M09 |
|---|---|---|
| P1 | about 5.25 km, 15 | Fast sweeping corners (Arrabbiata), about 1.1 km main straight into a heavy stop at San Donato, about 40 m elevation range |
| P2 | about 5.41 km, 15 | Three long straights into hard braking zones (T1, T4, T10/T11), slow and medium corners, flat |
| P3 | about 5.5 km, about 22 | New 2026 layout around the IFEMA site with street sections and a banked corner. Publicly announced details are approximate |
| P4 | about 4.94 km, 19 | Many slow 90-degree street corners, short straights, high braking count |
| P5 | about 6.17 km, 27 | Fast street layout with long flat-out sections and few slow corners |
| P6 | about 4.30 km, 17 | About 1.2 km main straight into a heavy T1 stop. Slow stadium section. About 2,240 m altitude (low air density) |

## Intended scientific comparisons

- **Per session:** the M03 battles A, B and C (official classification) and the M07 deciding laps. Per-lap measurements, deciding-lap A against B (protocol D.2), and cohorts where the M05 gate allows (D.3).
- **Across the panel:**
  - descriptive Q5: evidence availability and support by stratum;
  - H1 to H3 under protocol section A and amendment M09-A1.
- **Reporting.** Previously analysed circuits (P4 to P6) are reported beside the new ones, never merged into a "new circuit" claim.

## Acquisition order and handling of unavailable or unsuitable sessions (fixed now)

1. **Order:** P1, P2, P3, P4, P5, P6. A slot's fallback is tried immediately after its primary fails.
2. **Single path.** Acquisition uses one call per session, `apex.corner_analysis.session.prepare_session(offline=False)`, which goes through the M07 adapter with the firewall first. FastF1's own authentication is used, and credentials are never handled.
3. **What triggers a fallback.** Only a session-level failure:
   - no data after the FastF1 load;
   - a firewall refusal;
   - an M07 session-level rejection;
   - a location different from the one recorded here;
   - wet conditions: more than 50 % of timed laps on INTERMEDIATE or WET (the M06 rule).

   Battle-level limitations, rejected battles, unsupported cohorts and unfavourable results never trigger one.
4. **Fallbacks:** each is tried once and is fixed now.

   | Slot | Fallback |
   |---|---|
   | P1 | none: Mugello has one Formula 1 season |
   | P2 | 2023 Bahrain GP |
   | P3 | none: one season |
   | P4 | 2023 Singapore GP |
   | P5 | 2022 Saudi Arabian GP |
   | P6 | 2021 Mexico City GP |

   If both sessions of a slot fail, the slot is recorded as failed. Unmet criteria are then reported as unmet. No other session is substituted.
5. **Authentication.** An expired or refused F1 TV token pauses acquisition. That is not a session failure; the owner renews the token and acquisition resumes.
6. **No re-acquisition.** No session is acquired twice. A cached session is reused.

## Acquisition outcomes

(Appended after acquisition; machine-readable record in `results/acquisition.csv`.)

Acquired 3 December 2026 through `prepare_session(offline=False)`, in the frozen order. Every session had the development firewall role, with FastF1's own authentication.

| Slot | Session | Outcome | Laps (timed) | INTER/WET share | M07 battles |
|---|---|---|---|---|---|
| P1 | 2020 Tuscan GP (Mugello) | acquired | 239 (157) | 0 % | A, B, C limited |
| P2 | 2024 Bahrain GP (Sakhir) | acquired | 267 (169) | 0 % | A, B, C limited |
| P3 | 2026 Spanish GP (Madrid) | acquired | 312 (219) | 0 % | A, B, C limited |
| P4 | 2024 Singapore GP (Marina Bay) | acquired | 276 (165) | 0 % | A, B, C limited |
| P5 | 2021 Saudi Arabian GP (Jeddah) | acquired | 359 (284) | 0 % | A, B, C limited |
| P6 | 2019 Mexican GP (primary) | **failed: M07 session-level rejection** | n/a | n/a | n/a |
| P6 | 2021 Mexico City GP (pre-specified fallback) | acquired | 311 (191) | 0 % | A, B, C limited |

**Why every battle is "limited".** No FIA classification document is registered for these sessions (M07 rule). The other battle-level limitations are recorded per battle in the results.

**The P6 primary.** M07 rejected it because its session clock anchors disagree by 8.1 s (3 starts and 3 chequered flags, from 21 race-control messages), so the UTC clock cannot be established.
- This is a session-level failure under rule 3, so the pre-specified fallback was used.
- The 2019 session's data was loaded into the FastF1 cache before the rejection. It is not analysed.
