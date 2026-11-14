# Architecture | Project APEX

**Status:** Proposed data pipeline; not yet delivered end-to-end.

```mermaid
flowchart LR
    Q[Official qualifying classification] --> S[Battle identification: pole, Q3 cut, Q2 cut]
    S --> A
    A[FastF1 ingest] --> B[Data checks]
    B --> C[Track alignment]
    C --> D[Corner segmentation]
    D --> E[Observable cornering behaviours]
    D --> T[Elapsed-time performance]
    E --> F[Multi-lap comparison]
    T --> F
    F --> G[Validation, uncertainty and report]
    H[Theory and evidence rules] --> D
    H --> F
```

## Separation of responsibilities

1. **Acquisition:** identify event, session, driver, lap, FastF1 version and returned channels. Store cached data locally.
2. **Quality:** reject missing/non-monotonic timestamps, impossible values and inappropriate comparison laps; disclose exclusions.
3. **Alignment:** map each lap onto a defensible shared track coordinate. Driven distance and circuit reference station are not always interchangeable.
4. **Analysis:** separate behavioural descriptors (brake, speed, throttle, gear) from primary elapsed-time performance outcomes. Estimate relationships across multiple laps; no unsupported forces, physical racing lines or proprietary states.
5. **Sensitivity:** rerun analysis over alternative segmentation and preprocessing choices.
6. **Reporting:** generate a reproducible analysis with provenance, baseline and uncertainty.

## Implementation boundary

`src/apex/` houses tested reusable numerical and reporting functions. `notebooks/` holds exploration. `docs/` states design and evidence criteria. The theory Word file remains the controlled source in `research/theoretical-framework/`. Notion logs execution milestones, not duplicate technical masters.

The current work covers tested numerical components and the research record. The qualifying-battle selection layer shown above is implemented as `src/apex/qualifying/` ([M03](research/m03/README.md)). A first, single-pair version of corner segmentation, observable behaviour descriptors and model-dependent elapsed-time comparison is implemented as `src/apex/corners/` ([M04](research/m04/README.md), completed development milestone). Multi-lap comparison and validation layers are planned.

## Research-design boundary

The initial 2025 Suzuka VER/NOR visualization is an exploratory input, **not a hard-coded analysis case**. Select clean repeated laps and meaningful comparison groups, then extend to other circuits after method validation. Report correlations rather than claims of inherent driver style or uniquely attributable technique effects.

Spatial and timing alignment (M02) is an unvalidated development gate. Method E is approved for prototype testing only; calibrated sector matches, provider-snapped-looking X/Y and local timestamp errors must be considered before using time deltas in corner-performance analysis.

## Implemented components (as of M04, local development)

| Component | Location | Status |
|---|---|---|
| Feed inspection | `src/apex/data_quality.py`, `scripts/inspect_session.py` | Implemented, tested |
| Timing baselines on a common grid | `src/apex/time_delta.py` | Implemented, tested (synthetic) |
| Alignment library: Method E, baselines A–D, reference construction, quality rules, synthetic generator | `src/apex/alignment/` | **Implemented and tested as software; not validated as a measurement method** ([M02b](research/m02b/README.md)) |
| FastF1 isolation | `src/apex/alignment/fastf1_adapter.py` | The only alignment module that imports FastF1 |
| Qualifying battle discovery: formats, exact-ms classification, independent segment ranking, lap-validity audit, counted-lap selection, battles A/B/C | `src/apex/qualifying/` | Implemented, tested (synthetic edge cases + Baku 2026 benchmark) ([M03](research/m03/README.md)); FastF1 only in `qualifying/fastf1_adapter.py` |
| Two-driver corner analysis: measured-channel container, shared circuit model and markers, data-defined corner zones, registration with methods B/C/D/E-path, bracketed corner descriptors, official vs model time deltas, local flag exposure, consistency checks, driver identity colours (official team colours with contrast and colour-vision checks, `style.py`) | `src/apex/corners/` | Implemented, tested (synthetic known-truth laps + Baku 2026 session) ([M04](research/m04/README.md)); FastF1 only in `corners/fastf1_adapter.py`. **Registration between timing lines is not validated** |

**Not implemented** (planned under [D-009](decision-log.md#d-009-decisive-qualifying-margins-11-november-2026)):
- ranking battles across many sessions;
- validated corner-level time allocation (M04 shows it is unresolved at current sampling and registration accuracy);
- multi-battle association analysis;
- the Corner Influence Model.

The diagram above shows the planned flow, with battle identification added in front of ingestion.
