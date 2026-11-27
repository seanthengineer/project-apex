# M07 planning proposal: Multi-Season Qualifying Comparison Backend

**Status:** planning draft, 27 November 2026. Owner approved the M07 direction under [D-010](../decision-log.md#d-010-backend-first-qualifying-roadmap-27-november-2026). This document does not authorize new data downloads, experiments, implementation, publication, or changes to the completed M01–M06 research.

## 1. Purpose and boundaries

Deliver one repeatable **non-interactive** path from a year and Grand Prix qualifying session to the consequential qualifying battles and defensible corner-by-corner descriptive comparisons. No dashboard, website, user accounts, general full-grid comparisons, sprint or race analyses, machine learning, or new timing model is required.

The three **primary** comparisons remain those established in D-009:
- **A, pole:** Q3 first versus second, using their official **Q3 deciding laps**.
- **B, Q3 advancement:** the last driver through Q2 versus the first eliminated, using the **Q2 deciding laps**.
- **C, Q2 advancement:** the last driver through Q1 versus the first eliminated, using the **Q1 deciding laps**.

Compute segment rankings separately, using the actual season/field knockout format. Do not assume a fixed P15/P16 boundary. Supplementary comparisons, including an unusually close P2/P3 pole case, require a documented rule and explicit approval or configuration. No automatic threshold should be introduced without a separate decision.

## 2. Verified reuse opportunities and current gaps

| Existing source | Reusable component | M07 integration gap |
| --- | --- | --- |
| `src/apex/qualifying/battles.py` | `analyse_qualifying`, `QualifyingAnalysis`, `Battle`, `ComparisonRequest`; lap evidence and status | Expose a checked battle selection to a general run request |
| `src/apex/qualifying/rules.py` | `knockout_format`, explicit supported field sizes 20/22/24 and exclusions | Test real historical-format and interruption cases, report unsupported formats |
| `src/apex/qualifying/fastf1_adapter.py` | Metadata loader accepts `year`, `event`, `session`; FIA metadata adapter hooks | Remove per-event FIA reference assumptions from orchestration, preserve source-of-truth and evidence grades |
| `src/apex/corners/fastf1_adapter.py` | Full qualifying telemetry loading, exact lap lookup and channel extraction | Use battle-selected lap numbers instead of tracked Baku-specific CSV |
| `src/apex/corners/atlas.py` | `select_calibration`, `build_circuit`, `analyse_pair` | Coordinate same-session calibration for each battle, including missing/insufficient samples |
| `scripts/m03_battle_discovery.py` | One-session metadata runner, already supports `--year`/`--event` | Pull generic logic into a testable callable path; do not make the script the API |
| `scripts/m04_corner_atlas.py` | Full report-generation precedent | Hard-coded `YEAR, EVENT, SESSION = 2026, Azerbaijan, Q`; reads M03 Baku CSV; must stop relying on those fixed artifacts |
| M05 and M06 | Repeatability rules and timing error evidence | Reuse cautiously; neither licenses unresolved corner-time claims or automatic adoption of K0 |

A reusable function is not proof of general behavior. No end-to-end cross-season qualifying-to-corner run has yet been verified.

## 3. Proposed minimal public Python contract

A single orchestrator should be callable from a Python script or CLI without editing the source. The example below is a **proposal**, not implemented code:

```python
request = QualifyingComparisonRequest(
    year=2026,
    event="Azerbaijan Grand Prix",
    battle="A",     # A pole, B Q3 cut, C Q2 cut
    offline=True,
)
result = run_qualifying_comparison(request)
```

**Inputs:** year (integer), event (round number or canonical event name), battle (A/B/C or a separately approved supplemental request), cache policy, output directory. Grand Prix qualifying is always `Q`. Default to cache-only during development; online acquisition needs explicit project authorization and a recorded data ledger.

**Outputs:** an inspectable structured result with (1) event/session and sporting-format provenance, (2) battle category, ranked drivers, official segment times and exact deciding lap evidence, (3) eligibility and calibration diagnostics, (4) labeled corner-zone/phase descriptors and official sector gaps, (5) uncertainty/status labels and unresolved local-time estimates, (6) a small set of figures and tables, and (7) manifest and run status. Write CSV/JSON and PNG outputs to `outputs/generated/m07/<year>/<event>/<battle>/` or an equally clear git-ignored equivalent. Avoid opaque pickled objects as the only reproducible output.

**Status taxonomy:** `complete` (supported session, valid matched laps, usable observations); `limited` (correct battle, but a quality/interpretation limitation is explicit); `rejected` (unsupported session/format, missing/ambiguous official data, invalid deciding lap, insufficient calibration or missing telemetry). An application-facing structured reason and human-readable explanation are mandatory. Do not silently replace deciding laps with fastest overall laps or Q3 averages.

**Scientific rules:** observed speed/throttle/brake-on-off/gear are separate from registration-dependent positions, derived acceleration and modeled timing. Exact official sector differences may be shown. Local sector-internal time differences stay unresolved unless an already approved method legitimately resolves them. M06 remains closed and K0 is **not** assumed adopted. Never present a derived speed-profile minimum as a surveyed geometric apex.

## 4. Work packages in order

1. **Contract and pure tests.** Specify request/result and failure types. Create unit tests with synthetic provider metadata and telemetry objects before integration work.
2. **M03 adapter.** Select A/B/C from the actual classified Q segment and map exact deciding-lap IDs and evidence into the request. Preserve ties, deletions, no-time and FIA-reference availability handling.
3. **M04 adapter.** Load only the chosen pair and the independent calibration laps from the selected session. Preserve team exclusion, frozen sample treatment and source-matched corner markers. Reuse `analyse_pair` rather than duplicating the math.
4. **Results and figures.** Export a reproducible manifest, a descriptive whole-lap overlay and readable corner/exit comparisons, using the existing plotting style. Every figure identifies its event, laps, units, data origin and limitations. Do not force 19 M06-style figures on every run; prioritize a few distinct useful graphs.
5. **Cross-season tests.** Exercise representative qualifying sessions, formats and expected failure cases. Test reproducible results, missing channels, cache-only behavior, invalid selections, lack of calibration teams, segment interruptions, and no-time/tie situations.
6. **Independent review and report.** Check original M03–M06 outputs and full regression suite; audit the numerical and scientific claims; document the supported domain, performance, limitations and reproducibility.

Keep M07 implementation in a separate feature branch after the owner approves this plan. No changes to historical research files, saved figures or frozen protocols.

## 5. Proposed verification panel, not yet executed

| Case | Purpose | Status |
| --- | --- | --- |
| **Azerbaijan 2026 qualifying, Baku** | Existing known-good M03/M04 integration case; 22 entrants, Q1 last-through rank 16; exercise pole and both cutoffs | Existing cached development session. The previous FIA cross-check applies only here. |
| **Japan 2025 qualifying, Suzuka** | Different year/circuit, 20-car cutoff and existing telemetry development history | Candidate for cross-session integration. Confirm full battle metadata, time evidence and calibration before accepting. |
| **Canada 2024 qualifying, Montréal** | Earlier season, 20-car cutoff and a close pole contest that stresses tied/close margins and supplemental selection | Proposed candidate. Check sporting classification, availability and qualifying integrity before use. No new data asserted. |
| **Synthetic unsupported and malformed sessions** | Unsupported entrant count, 2016 elimination rounds, deleted/missing deciding lap, zero calibration laps, flags and missing telemetry | Required tests; no downloads. |

**Protected-data firewall:** do not download or access M06's reserved validation circuits **Monza 2025, Hungaroring 2025, Spa 2025**, or sealed-test circuits **Monaco and Interlagos** in any year without a separate approved release. These are not M07 development shortcuts. Additional candidate sessions must be checked against M06's provenance and holdout ledger before use.

Use the existing cache first. The proposed panel is not a claim that all sessions are already locally cached, fully supported, or scientifically comparable. The availability of season-specific regulations and FIA independent classifications must be reported rather than fabricated.

## 6. M07 acceptance conditions

- For each accepted verification case, the same program entry point identifies the three real qualifying battles from the correct Q1/Q2/Q3 ranks and verifies both counted lap identities. It does not use Baku-specific saved CSVs as inputs.
- For supported comparable battles with usable telemetry and calibration, it runs the existing corner descriptor pipeline and exports readable, correctly labeled figures/tables and run provenance without per-event code edits.
- For unsupported or questionable battles it rejects the request or marks the limitation explicitly, with a test of that behavior.
- Checks hold for the 20- and 22-car verification cases and at least two seasons. Keep 24-car support only where the sporting rule and actual session have been verified; do not promise all F1 history.
- Both runner and analysis modules stay independently testable. Keep file outputs git-ignored, publish only reviewed derived artifacts if subsequently approved.
- Existing M03, M04, M05 and M06 research outputs remain unchanged; full pytest and Ruff pass. Reproduce the known Baku case before and after integration and compare any numerical changes.
- The final report defines what is genuinely supported, what was excluded, and what remains for M08/M09. A successful software run is not independent validation of precise local corner times.

## 7. Explicit non-goals

No web dashboard or public deployment (M10), no newly adopted timing model or release of protected validation (M08), no promise of exact corner-time allocation or causal driver skill (M09), no automatic P3 threshold without a separate decision, no unrestricted user-selected driver pairs, no general race/sprint sessions, and no unnecessary extra frameworks.

**Planning checkpoint:** review this contract and panel, then authorize implementation as a separately scoped task. Keep the project small, readable and scientific.
