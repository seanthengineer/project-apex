# M07 implementation design

**Dated 27 November 2026; revised the same day after an independent review of the plan.** This note records how I built the M07 backend and every design decision a reviewer should challenge. It implements the approved plan ([`plan.md` on branch `docs/m07-backend-plan`, draft PR #5](https://github.com/seanthengineer/project-apex/pull/5)). It does not change any M01 to M06 result.

## 1. Package and entry points

New package `src/apex/comparison/`. It holds orchestration only and reuses existing methods.

| Module | Responsibility | Reuses |
|---|---|---|
| `contracts.py` | `QualifyingComparisonRequest`, `BattleResult`, `ComparisonResult`, status and reason codes | M03 `ComparisonRequest` |
| `fastf1_adapter.py` | The only module of the package that imports FastF1: firewall, one session load (laps, car, position, weather, messages), event metadata, team colours, classification provenance, clock evidence | `apex.validation.catalogue.session_role` |
| `discovery.py` | Session metadata to the M03 `QualifyingAnalysis` (classification, optional FIA transcription, segment windows, deletions, validity audit, battles) | `apex.qualifying` |
| `laps.py` | Cleaning before registration (M05 amendment D1), eligibility | `apex.corners.telemetry`, `apex.corners.atlas` |
| `calibration.py` | Calibration per battle, M06 seed rule, reference-length check, opt-in timing-line diagnostic | `apex.corners.atlas`, `apex.validation.harness` |
| `analysis.py` | M04 pair analysis with M05 gap-aware rules, corner-phase and downstream tables, single-lap verdicts, lap quality, flag exposure | `apex.corners`, `apex.repeatability.downstream` |
| `engine.py`, `__main__.py` | `run_qualifying_comparison(...)` and `python -m apex.comparison` | all of the above |
| `outputs.py`, `report.py`, `figures.py` | CSV / JSON, manifest, Markdown reports, eight figure types per battle | `apex.corners.style` |

Backward-compatible additions to earlier packages, all opt-in with unchanged defaults: `segment_windows` and `segment_windows_utc` (qualifying), `gaps=` in `build_circuit` and `analyse_pair`, `removed_list=` in `reference_profile`, `removed_after=` in `resample_on_stations`, `official=` in `pair_style`.

## 2. Data flow for one request

1. **Firewall.** Before any session data loads, the requested event name, then the event's name and location, go through `session_role`. Anything other than `development` (the M06 validation panel, sealed sessions, or a reserved circuit in any season) is refused (`protected_session`). The default is cache-only.
2. **Classification provenance.** FastF1 derives qualifying results from lap times when it has no official classification, which would make lap matching circular; such a session is rejected (`classification_unavailable`).
3. **Discovery (M03).** The steps of `scripts/m03_battle_discovery.py` as a callable, rules unchanged. A local FIA transcription is used only where one exists (Baku 2026).
4. **Segment windows and interruptions (new, documented rule).** A segment begins at its first `Started` and ends at its `Finished`; an `Aborted` (red flag) suspends it and the next `Started` resumes the same segment. Any other pattern is rejected (`segment_sequence`). Membership stays M03's start-based assignment, cross-checked per deciding lap against FastF1's own split.
5. **Deciding-lap evidence.** The lap M03 matched to the official time, never another lap. Rejected if unmatched or ambiguous, flagged deleted, its set time disagrees, its segment disagrees with FastF1's split, it overlaps a red-flag suspension, its FastF1 `LapTime` differs from the official time, its sector times are missing or do not sum to the lap, or a timing event is missing.
6. **Cleaning before registration.** `unreliable_samples` removed from every lap, M04 stale rules re-run to a fixed point (the M05 rule, equivalence-tested against the M05 script).
7. **Calibration per battle.** Alignment-eligible laps from teams other than the compared two (M04 rule), the M06 seed rule, and a reference length within 2 % of the median calibration path (gross divergence is rejected, `reference_divergent`).
8. **Pair analysis.** Registration B, C, D and E-path on cleaned laps; method D primary; gap-aware descriptors (`GapPolicy(max_dt_s=0.6)`); reference profile and phases never bridge removed samples. K0 from M06 is not adopted.
9. **Timing.** Official sector and lap differences are exact. Zone time differences are model estimates and are **always reported as unresolved**, with their range across methods. The leave-one-team-out timing-line check is an opt-in diagnostic (`timing_check=True`); it never promotes a result.
10. **Station-read speeds** (reference entry, exit, zone end, following straight) need two time-adjacent retained samples with nothing removed between them and at most 0.6 s apart.
11. **Outputs.** Tables, figures, a manifest and Markdown reports under `outputs/generated/m07/<year>/<event>/`.

## 3. Status rules

| Status | Triggered by |
|---|---|
| `rejected` | Protected session; session not loadable offline; no official classification; unsupported format; malformed segment sequence; clock evidence inconsistent; battle `not_comparable`; any deciding-lap evidence failure in §2.5; missing telemetry; unusable after cleaning; fewer than 2 calibration laps or 3 calibration teams; divergent reference; a blocking consistency failure (sector sum, zone partition, zone sum, method D reproduction of the official gaps, monotone registration); an analysis error |
| `limited` | M03 marked the battle for review (for example an official-order tie); a faster undeleted lap; contradictory deletion evidence; interrupted segment; a deciding lap failing a non-timing alignment rule; local yellow-flag exposure; wet or intermediate tyres; more than 10 % of in-lap samples removed or an in-lap gap above 1.5 s; descriptors missing in a zone; fewer than 20 geometry laps or 5 calibration teams; circuit markers or race control unavailable; figures not drawn |
| `complete` | None of the above |

Notes (no status change): track status not green somewhere on the circuit during a lap, classification not cross-checked against an FIA document, clock anchor counts differing, parts of the reference profile interpolated, and zone times unresolved.

## 4. Regression design

- **Legacy mode** (`legacy_m04=True`) runs the published M04 path: raw laps, raw eligibility, no seed reordering, no gap policy, σε = 0.05688286971497657 s, the M04 zone heuristic. It reproduces the published M04 battle A and C tables to 1e-6, and the integrated discovery reproduces M03's three primary battles exactly (`tests/comparison/test_cmp_baku2026.py`).
- **Default mode** differs from M04 for reasons M05 documented (cleaning before registration, gap-aware rules) and for the M07 timing rule. The differences are tabulated in the report.

## 5. Verification panel

| Case | Cached | Role |
|---|---|---|
| Baku 2026 Q (22 cars) | Yes | Regression baseline |
| Suzuka 2025 Q (20 cars, Q2 red flag) | Yes | Different season, circuit, field size and the interruption rule |
| Canada 2024 Q | No, at design time | Acquired later as a prospective session (see the [dataset ledger](dataset-ledger.md)) |
| Eleven further cached development sessions, 2020 to 2026 | Yes | Generalisation sweep; no reserved or sealed session |

## 6. Known risks

- The interruption rule is new sporting logic, bounded to well-formed sequences.
- The three battle references of one session differ (different excluded teams), so zone ids are not comparable across battles.
- The 2 % reference-length tolerance, the 10 % removal threshold and the calibration-size preferences are engineering choices; every run reports the values behind them.
- The classification-provenance check is a heuristic (Jolpica-Ergast identifiers present).
