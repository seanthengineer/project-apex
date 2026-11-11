# Architecture | Project APEX

**Status:** Proposed data pipeline; not yet delivered end-to-end.

```mermaid
flowchart LR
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

No web UI, database, deployment infrastructure or external service is required at this stage.

## Research-design boundary

The initial 2025 Suzuka VER/NOR visualization is an exploratory input, **not a hard-coded analysis case**. Select clean repeated laps and meaningful comparison groups, then extend to other circuits after method validation. Report correlations rather than claims of inherent driver style or uniquely attributable technique effects.

Spatial and timing alignment (M02) is an unvalidated development gate. Method E is approved for prototype testing only; calibrated sector matches, provider-snapped-looking X/Y and local timestamp errors must be considered before using time deltas in corner-performance analysis.
