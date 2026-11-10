# Architecture | Project APEX

**Status:** Proposed data pipeline; not yet delivered end-to-end.

```mermaid
flowchart LR
    A[FastF1 ingest] --> B[Data checks]
    B --> C[Track alignment]
    C --> D[Corner segmentation]
    D --> E[Kinematic time delta]
    E --> F[Sensitivity and checks]
    F --> G[Comparison report]
    H[Theory and evidence rules] --> D
    H --> F
```

## Separation of responsibilities

1. **Acquisition:** identify event, session, driver, lap, FastF1 version and returned channels. Store cached data locally.
2. **Quality:** reject missing/non-monotonic timestamps, impossible values and inappropriate comparison laps; disclose exclusions.
3. **Alignment:** map each lap onto a defensible shared track coordinate. Driven distance and circuit reference station are not always interchangeable.
4. **Analysis:** compute cumulative travel-time difference, not unsupported forces or proprietary states.
5. **Sensitivity:** rerun analysis over alternative segmentation and preprocessing choices.
6. **Reporting:** generate a reproducible analysis with provenance, baseline and uncertainty.

## Implementation boundary

`src/apex/` houses tested reusable numerical and reporting functions. `notebooks/` holds exploration. `docs/` states design and evidence criteria. The theory Word file remains the controlled source in `research/theoretical-framework/`. Notion logs execution milestones, not duplicate technical masters.

No web UI, database, deployment infrastructure or external service is required at this stage.
