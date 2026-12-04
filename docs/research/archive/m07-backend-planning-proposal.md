> **Historical archive.** This is the final planning proposal preserved from the old `docs/m07-backend-plan` branch (head `b442318c594fd8f028a085b5d11a125377dc7b46`). It is a development-era proposal, **not** the current M07 specification or evidence of completed implementation. The current research is in [M07's published chapter](../../../research/m07/README.md). The original planning text below is preserved for engineering traceability.

---

# M07 planning proposal: Multi-Season Qualifying Comparison Backend

**Status:** comprehensive M07 implementation direction approved, planning revision dated 27 November 2026. Owner approved the backend-first direction under [D-010](../decision-log.md#d-010-backend-first-qualifying-roadmap-27-november-2026) and subsequently requested a single coordinated, comprehensive implementation rather than a succession of narrow prototypes. This document specifies the full M07 deliverable. The plan does not certify completed work, authorize access to protected sessions, or change M01–M06 research.

## 1. Purpose and boundaries

Deliver one **comprehensive, reusable, non-interactive qualifying comparison engine**. Given a supported year and Grand Prix qualifying session, one coordinated backend run discovers the consequential battles, verifies their deciding laps, processes real telemetry, builds session-specific circuit references and corner zones, produces rigorous corner-by-corner and downstream-straight comparisons, and generates detailed figures, numerical data and a readable scientific report. No dashboard, website, user accounts, general full-grid comparisons, sprint or race analyses, machine learning, or new timing model is required.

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

## 3. Proposed coherent Python backend contract

The completed M07 engine should offer one clear orchestrator that a Python script or CLI can call without changing source code. The example below shows its proposed interface, not implemented code. An all-primary-battles run should be supported, while the caller may select A, B or C for an individual comparison:

```python
request = QualifyingComparisonRequest(
    year=2026,
    event="Azerbaijan Grand Prix",
    battle="all",   # all primary A/B/C battles, or one of A, B, C
    offline=True,
)
result = run_qualifying_comparison(request)
```

**Inputs:** year (integer), event (round number or canonical event name), battle (`all`, A, B, C or a separately approved supplemental request), cache policy, output directory. Grand Prix qualifying is always `Q`. Default to cache-only during development; online acquisition needs explicit project authorization and a recorded data ledger.

**Outputs:** an inspectable structured result with (1) event/session and sporting-format provenance, (2) battle category, ranked drivers, official segment times and exact deciding lap evidence, (3) eligibility and calibration diagnostics, (4) labeled corner-zone/phase descriptors and official sector gaps, (5) uncertainty/status labels and unresolved local-time estimates, (6) a complete useful evidence set of full-circuit maps, synchronized speed/throttle/brake/gear traces, individual corner entry/minimum/exit profiles, downstream straight comparisons, data-quality and measurement diagnostics, plus concise comparison summaries, and (7) a reproducible manifest and run status. Write CSV/JSON and PNG outputs to `outputs/generated/m07/<year>/<event>/<battle>/` or an equally clear git-ignored equivalent. Avoid opaque pickled objects as the only reproducible output.

**Status taxonomy:** `complete` (supported session, valid matched laps, usable observations); `limited` (correct battle, but a quality/interpretation limitation is explicit); `rejected` (unsupported session/format, missing/ambiguous official data, invalid deciding lap, insufficient calibration or missing telemetry). An application-facing structured reason and human-readable explanation are mandatory. Do not silently replace deciding laps with fastest overall laps or Q3 averages.

**Scientific rules:** observed speed/throttle/brake-on-off/gear are separate from registration-dependent positions, derived acceleration and modeled timing. Exact official sector differences may be shown. Local sector-internal time differences stay unresolved unless an already approved method legitimately resolves them. M06 remains closed and K0 is **not** assumed adopted. Never present a derived speed-profile minimum as a surveyed geometric apex.

## 4. One comprehensive implementation, with modular internals

Deliver the full M07 engine as **one coordinated engineering milestone**, not as a series of independently approved small prototypes. The team can implement and test modules in sequence, but each step contributes to the same final integrated backend. Baku is the regression baseline, **not** the final deliverable.

1. **Orchestration and dependable contracts.** Create lean typed request/result structures and a callable engine plus CLI. A run may cover all three primary cutoff battles or one selected battle. Avoid unnecessary framework layers.
2. **Multi-season classification and deciding-lap verification.** Reuse M03's rule-aware qualifying selection, including exact counted laps, deletions, ties, interruptions, unavailable data and status evidence. Use authoritative FIA checks where legitimately available and label incomplete corroboration. Support a documented range of years and formats, not every F1 season by assumption.
3. **Complete telemetry pipeline.** Reuse M04's session acquisition, independently built calibration reference, source-matched corner markers, shared station, frozen-sample exclusions and zone definitions. Each battle's compared teams must be excluded from its reference. Reuse existing math rather than creating parallel estimators.
4. **Full corner-by-corner analytical outputs.** For every supported battle, calculate observable entry approach and braking behavior; minimum speed and its derived location; throttle pickup and gearing; corner exit and the following straight. Include +50 m, +100 m and +200 m downstream summaries only when the following straight and sample coverage actually allow them. Mark missing or ambiguous events rather than interpolate unsupported facts. Preserve official sector gaps and scientifically unresolved local time allocations.
5. **Research-quality figure and report generation.** Produce a useful consistent set of circuit-speed maps, a full-lap synchronized driver overlay, per-corner annotated panels, downstream speed traces, an overall comparison table, data quality/uncertainty diagnostics, and a plain-English scientific report. Figures need titles, labels, units, provenance, measured-versus-derived distinctions and limitations. Provide sufficiently many figures to cover every meaningful corner, without generating redundant graphs merely to reach a figure count. Export CSV, JSON and PNG, with a manifest and reproducibility metadata.
6. **Cross-season generalization and failures.** Run the **whole** discovery-to-figures pipeline against deliberately different years, circuits, grids and drivers. Verify all three boundaries where data support them. Include synthetic failure cases for missing laps, missing telemetry, no valid calibration, unusual knockout formats, time ties, deleted laps and track-status concerns. Never silently downgrade to other laps.
7. **Independent review and scientific closure package.** Apply the established implementer/reviewer bounded review process to architecture, implementation, numerical claims and presentation. Run Ruff and full pytest; inspect every new public-facing research figure; check generated links and provenance; document differences from existing Baku outputs and reasons. Finish with a complete technical report, supported-domain statement and reproducibility instructions.

**Implementation principle:** substantial, comprehensive code is welcome when each component serves the complete analysis. Keep packages cohesive and small enough to test. No monolithic script, speculative classes, duplicate mathematical algorithms, server infrastructure or frontend framework.

Implement in a separate M07 feature branch only after reviewing the scoped plan and preserving the completed research history. The owner has approved comprehensive M07 direction, not uncontrolled changes to prior milestones. No changes to historical research files, saved figures or frozen protocols.

## 5. Proposed verification panel, not yet executed

| Case | Purpose | Status |
| --- | --- | --- |
| **Azerbaijan 2026 qualifying, Baku** | Existing known-good M03/M04 integration case; 22 entrants, Q1 last-through rank 16; exercise pole and both cutoffs | Existing cached development session. The previous FIA cross-check applies only here. |
| **Japan 2025 qualifying, Suzuka** | Different year/circuit, 20-car cutoff and existing telemetry development history | Candidate for cross-session integration. Confirm full battle metadata, time evidence and calibration before accepting. |
| **Canada 2024 qualifying, Montréal** | Earlier season, 20-car cutoff and a close pole contest that stresses tied/close margins and supplemental selection | Proposed candidate. Check sporting classification, availability and qualifying integrity before use. No new data asserted. |
| **Synthetic unsupported and malformed sessions** | Unsupported entrant count, 2016 elimination rounds, deleted/missing deciding lap, zero calibration laps, flags and missing telemetry | Required tests; no downloads. |

**Protected-data firewall:** do not download or access M06's reserved validation circuits **Monza 2025, Hungaroring 2025, Spa 2025**, or sealed-test circuits **Monaco and Interlagos** in any year without a separate approved release. These are not M07 development shortcuts. Additional candidate sessions must be checked against M06's provenance and holdout ledger before use.

Use the existing cache first. The proposed panel is not a claim that all sessions are already locally cached, fully supported, or scientifically comparable. The availability of season-specific regulations and FIA independent classifications must be reported rather than fabricated.

## 6. M07 completion and acceptance conditions

M07 closes only when the integrated backend, not merely its component functions, meets these conditions:

- **Full primary-battle execution:** for each accepted supported session, one call can discover and analyze pole, Q3-cut and Q2-cut battles from the correct independent Q3/Q2/Q1 segment ranks, with exact counted-lap evidence. Per-battle execution also works. No Baku-specific saved CSV input is needed.
- **Full corner coverage:** for each supported battle with adequate telemetry and calibration, produce an evidence-labelled circuit atlas and corner-by-corner entry, speed minimum, exit and following-straight comparisons. Automatically report excluded/ambiguous zones. Do not imply precise sector-internal time gain from merely plotting curves.
- **Comprehensive visual deliverable:** produce readable full-lap overlays, actual circuit-based maps, corner-level views and downstream traces, quality diagnostics, structured summary tables and a human-readable report. Each figure has source, units, explanation and caveats. All data originate from the specified qualifying session, except clearly identified synthetic diagnostic tests.
- **Cross-season reproducibility:** verify the full program on at least two seasons and different circuits, including 20- and 22-entrant formats, with Baku 2026 as the fixed regression baseline and other sessions as genuine generalization tests. Additional cases may be used when safely available. Record actual support rather than promising arbitrary historical coverage.
- **Explicit unsupported-data outcomes:** return machine-readable `complete`, `limited`, or `rejected` statuses with precise reasons. Unit and integration tests cover format variants, missing/deleted deciding laps, red flags and segment interruptions, missing feeds, ties, calibration failures, and invalid selections.
- **No historical regression:** reproduce Baku's previously accepted results or give a reviewed, test-supported reason for any difference. Preserve M03–M06 published results, methods and corrected records. Full pytest and Ruff pass.
- **Documented engineering standard:** a coherent reusable codebase, CLI/API usage instructions, saved analysis tables, figure gallery, manifests, reproducibility notes and scientific limitations, independently reviewed and ready for future M08/M09 use.
- **No premature UI or claims:** the engine runs without Streamlit or a website. M06's R0 remains unresolved, reserved validation remains sealed, and no exact corner-time or causal skill claims appear without defensible evidence.

A single Baku demonstration, a working CLI alone, or a handful of example plots **does not count as M07 completion**. The multi-season integrated analysis and its verification package are the deliverable.

## 7. Explicit non-goals

No web dashboard or public deployment (M10), no newly adopted timing model or release of protected validation (M08), no promise of exact corner-time allocation or causal driver skill (M09), no automatic P3 threshold without a separate decision, no unrestricted user-selected driver pairs, no general race/sprint sessions, and no unnecessary extra frameworks.

**Implementation checkpoint:** this revised scope is the owner's approved comprehensive engineering direction. Before coding, confirm the exact session/cache permissions and reviewed acceptance panel. Then implement the entire M07 backend as one coordinated milestone, with internal tests and independent review. Keep the architecture simple, the output comprehensive, and the science honest.

## 8. Owner-directed acceptance correction (28 November 2026)

**Corrective requirements, not completed implementation.** The local M07 report claims 13 cached qualifying sessions, 39 battles, 1 complete / 35 limited / 3 rejected, 474 passing tests, and a remaining Codex blocker. Later fixes remain unreviewed. The feature code is not on GitHub yet, so these findings are not independently checked. Do not merge or close M07 on these claims.

### FIA verification is required across the supported sessions

Build a reusable year/event official-source verification adapter. Every session presented as verified must cross-check its result against an identifiable FIA **final qualifying classification**: car numbers, drivers, classified positions, Q1/Q2/Q3 times, advancement boundaries, applicable tie order, and deciding-lap matches where official time-of-day evidence exists. Save source URL, document title/date/version, fingerprint if available, field-level match counts, exact discrepancies, and a structured verified/mismatched/unavailable verdict. Do not reproduce full FIA documents without reuse rights. A missing final source means **not FIA-verified**, never implicit approval. FIA and FastF1 share the underlying official timing system, so this is an authoritative classification audit, not independent physical timing validation.

Reference examples: [FIA Japan 2025 classification](https://www.fia.com/events/fia-formula-one-world-championship/season-2025/japanese-grand-prix/qualifying-classification) and [FIA final qualifying document](https://www.fia.com/system/files/decision-document/2025_japanese_grand_prix_-_final_qualifying_classification.pdf).

### Baku and Suzuka are regression baselines, not global constants

Audit the engine and adapters for hard-coded circuit geometry, reference distances, markers, year-specific cutoff positions, driver/lap numbers, calibration subsets, registration assumptions and timing errors. Build every supported analysis from its own season/event qualifying classification, session markers, geometry and independent calibration laps. Prove that a different circuit cannot accidentally inherit Baku or Suzuka markers through a cross-event mismatch test. Cover genuinely different circuits and qualifying formats, and list all 13 cached sessions to verify no M06 reserved/sealed data were opened.

### Improve successful coverage without relaxing scientific truth

Audit all 39 outcomes, documenting separately whether the **pipeline ran**, FIA classification **verified**, deciding laps **matched**, corner data and metadata **covered the needed sections**, and the scientific comparison was **defensible**. Keep full totals and overlapping reasons visible. Do not relabel a limited battle as complete simply to improve the headline number.

- The owner approved **metadata-only** marker requests for permitted cached development sessions, with provenance and no telemetry downloads. The report says 33 limitations involve absent markers, with 17 having no other limitation. Re-run affected battles. Do not invent corner names or treat unknown local flag exposure as no flags.
- Investigate the three short reconstruction failures, Montréal C, Melbourne C and Las Vegas A, where reported end coverage is 3 to 42 m short. Fix verified code defects test-first. If the original observations truly stop early, mark the missing section and preserve partial results only where defensible; never extrapolate to the finish.
- Preserve wet, red/yellow flag and missing-feed warnings. Do not erase genuine non-equivalence to create successes.

Before closure, pre-register a representative non-cherry-picked assessment across different years, tracks and formats. **Proposed engineering target:** at least 90% complete among objectively eligible, FIA-verified battles with adequate telemetry, and zero unexplained rejects. Report all attempted battles and exclusions, and keep eligibility frozen before inspecting the final counts. If the target is not met honestly, M07 remains open. This target is a proposed quality gate, not a present result.

### Resolve independent blocker

Read the local docs/research/m07/review.md and quote the exact remaining Codex blocker. Reproduce it, add a failing-before/passing-after regression test, and trace fixes made after cycle three. The existing protocol permits **one narrowly targeted read-only Codex closure review** for a specific unresolved blocker. No unrestricted fourth cycle. Keep M07 open if verification fails.

### Final owner review evidence

Publish on the approved review branch a 13-session, 39-battle evidence matrix with official-source provenance, deciding-lap evidence, circuit/layout/marker version, telemetry coverage, warnings, status and reason. Show before-and-after counts, a broad circuit sample, Baku regression parity, full Ruff and pytest, visual review of figure families, and a targeted independent closure verdict. Keep M01–M06 frozen, respect all protected datasets and obtain owner approval before merging. No M10 frontend work in M07.

## 9. Owner-approved final closure interpretation and standing acquisition permission (28 November 2026)

**This section supersedes earlier M07 recommendations to request per-development-session download approval. It is a dated prospective revision, not a claim of already finished software or a retroactive alteration of the 13-session acceptance result.**

### Environmental evidence is contextual unless material to a specific conclusion

The owner clarified that flag interruptions, wet tyres and other on-track conditions **must be reported**, but must not automatically make a valid qualifying comparison limited. The official cutoff result remains authoritative. Compare the *actual deciding laps* and available attempts, with evidence of timing and exposure. A red flag can materially affect cutoff opportunity when it ends qualifying or leaves too little time for another attempt; record the sequence without claiming to know the hypothetical time of an uncompleted lap. When a red flag is elsewhere in the segment and no impact is demonstrated, annotate it only.

Likewise, wet compounds do not make telemetry unusable. Record conditions and tyre selection; qualify only affected comparisons or interpretations when evidence warrants. A local yellow on a compared lap can affect speed and braking in the exposed section; mark the exact section, flag state and evidence rather than pretending all full-lap observations are invalid or every corner is condition-equivalent.

Implement separate evidence dimensions for (a) executed analysis, (b) official result and deciding-lap validity, (c) sample and registration coverage, (d) local comparison/interpretation limits, (e) observed qualifying context. Never suppress true warnings, guess causal effects, or promote unresolved corner-time estimates. Retain the frozen original protocol and result **16/22 = 72.7%**. Record an explicit, dated protocol amendment before a new prospective rerun; label new success numbers as a distinct protocol version.

### Standing authority for new development data

The owner authorizes the coding assistant to acquire **any further qualifying development sessions reasonably necessary** for a representative, multi-season, multi-circuit M07 completion test, without repeatedly asking for individual download permission. This includes FIA final classification documents, circuit metadata and FastF1 qualifying telemetry. Make ledger entries **before** each acquisition, use the existing permitted FastF1 source and owner-controlled authentication, and keep raw caches, credentials and nonredistributable files out of Git. Prefer diverse circuits and years to repeated Baku/Suzuka-only cases.

**Do not use M06 reserved validation or sealed sessions as development data:** Monza 2025, Hungaroring 2025, Spa 2025, or any Monaco/Interlagos circuit sessions. Their independent-test role remains protected. Their release is not necessary for M07 when other valid development sessions are available.

### Exact official car numbers

Canonicalize parsed race-control and provider car identifiers as the same numeric race number: `CAR 04` and car `4` identify **car 4**. Preserve raw inputs for provenance when necessary, but every finished user-facing table, figure, manifest, report and exported API field must show the **official car number without leading zeros** (`4`, not `04`). Do not alter lap numbers or driver codes. The branch already has initial normalization in M03 parsing and M07 evidence gating; verify that all inputs and outputs are consistent. Add targeted regression tests for leading-zero deletion evidence, reinstatement, tie candidates and serialized outputs.

### Owner-requested closure path

Complete fixes and tests in the M07 implementation branch, perform a **narrow independent review** of the last car-number correction and material changes to the scientific status logic, verify cross-circuit FIA-sourced results, full tests, Ruff, published figures and successful CI. The owner has requested closure after the actual gates pass and does not want further routine download authorization prompts. A verified blocker still prevents claiming closure. Preserve M01–M06 and the published frozen-protocol historical figures, and document the new protocol revision and prospective results before merging.
