# Engineering documentation

[Project APEX](../README.md) · [Research index](../research/README.md) · [Source map](../src/README.md)

The engineering reference covers the implementation, mathematical methods, data conventions and verification.

| Document | Question answered |
|---|---|
| [Data acquisition](acquisition.md) | How I identify sources, preserve provenance and treat missing data |
| [Architecture](architecture.md) | How the code connects classification, telemetry, alignment, corners and reports |
| [Methodology](methodology.md) | How I define and compute each measurement |
| [Testing](testing.md) | Which behavior the automated tests establish |
| [Reproducibility](reproducibility.md) | How another researcher can repeat the work |
| [Data dictionary](data-dictionary.md) | What the columns, units and labels mean |
| [Limitations](limitations.md) | Where evidence supports, limits or rules out an interpretation |
| [Evidence governance](evidence-governance.md) | How each claim is qualified (software, measurement, inference, application) and what a downstream interface may present |
| [Publication policy](publication-policy.md) | How results are presented (evidence levels Measured, Exploratory, Supported, Unavailable) and what a release must satisfy |
| [Measurement uncertainty](measurement-uncertainty.md) | What each measurement's uncertainty is, where it comes from, and how an interface should display it |
| [Website production-readiness audit, 17 December 2026](audits/2026-12-17-web-production-readiness.md) | Which website performance changes reproduced, and which browser tests failed intermittently |

I distinguish a test passing from scientific validation. Synthetic tests establish numerical correctness for known inputs. Real-session comparisons establish performance on those observations. Independent timing accuracy requires separate evidence.
