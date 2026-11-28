# System architecture

I organize APEX around five scientific responsibilities: choosing the correct qualifying evidence, validating data, registering observations to a shared circuit, describing corner behavior and reporting uncertainty.

```mermaid
flowchart TD
  A["Official qualifying classification"] --> B["Pole and advancement-boundary selection"]
  B --> C["Deciding-lap identity and validity checks"]
  C --> D["FastF1 car, position and timing channels"]
  D --> E["Sample-quality filtering"]
  E --> F["Shared circuit reference and registration"]
  F --> G["Entry, braking, minimum speed, exit and following straight"]
  G --> H["Observable contrasts and unresolved timing estimates"]
  H --> I["Figures, tables and reproducibility record"]
  J["Vehicle dynamics and measurement theory"] --> F
  J --> H
```

## Components

| Responsibility | Code | Purpose |
|---|---|---|
| Numerical alignment | `src/apex/alignment/` | Shared spatial reference, timing methods, input-quality checks |
| Battle selection | `src/apex/qualifying/` | Session-format rules, official ranks, deciding laps and deletion evidence |
| Corner analysis | `src/apex/corners/` | Reference circuit, sampling masks, phase descriptors, comparison tables |
| Repeated-lap analysis | `src/apex/repeatability/` | Eligible-lap cohorts, stability, downstream speed, uncertainty |
| Cross-circuit validation | `src/apex/validation/` | Sector-time reconstruction error, sensitivity and holdout boundaries |

The integrated M07 API lives on a separate implementation branch during its verification. This description covers the engineering responsibilities independently of a particular deployment or interface.

## Design rules

I keep source-specific FastF1 access in adapters rather than embedding provider calls in numerical functions. I distinguish official lap/sector timing from modeled local passing times. I exclude invalid samples before drawing conclusions, and I record the effect of missing data instead of interpolating across unsupported gaps.

This architecture supports a future interactive application without making a browser interface part of the numerical method.

Related: [methodology](methodology.md), [data dictionary](data-dictionary.md), [tests](testing.md).
