# APEX engineering archive

Historical development material: superseded approaches, retired investigations, earlier policies, review records and lessons learned. The current research is in the [research chapters](../../../research/README.md). This archive is kept for traceability and is secondary to them.

**Rules.** Files stay where they were published, so imports, reproduction scripts and links keep working. This index links to them rather than copying them. Git history is never rewritten, and frozen protocols are never edited.

## Retired investigations

| Item | Status | Record |
|---|---|---|
| R0: provider timing labels in held-out scoring | UNRESOLVED, INVESTIGATION RETIRED (3 Dec 2026) | [r0-retired.md](r0-retired.md) |
| The ~40 ms empirical timing error term (M02b) | unexplained, retired with R0 | [r0-retired.md](r0-retired.md), section 2 |
| Independent validation on M06's protected sessions | never opened; needs a new frozen protocol | [M06 report](../m06/report.md), [M08 chapter](../../../research/m08/README.md) |
| 2023 Spanish GP reserve re-evaluation (M08A) | not evaluable, deferred | [M08A chapter](../../../research/m08a/README.md) |

## Superseded approaches and negative findings

| Item | What happened | Record |
|---|---|---|
| Method E (E-path) as the preferred alignment | best on synthetic truth, beaten by the simpler Method D on Suzuka held-out lines; uncertainty understated about 4× | [M02b](../m02b/) |
| Method D's Suzuka advantage | did not replicate at Baku | [M04 report](../m04/report.md) |
| M05 original record (15 Nov 2026) | corrected after an independent audit (frozen car-feed frames, the T11–T12 claim withdrawn) | [archived original](../m05/archive/2026-11-15-original/README.md), [correction](../m05/correction-2026-11-26.md) |
| Early geometry diagnostics, OpenF1 audit, dataset selection | superseded by M02b and later | [M02 history](../m02-history/) |
| M06 F2 validation amendment | frozen, never used | [F2 amendment](../m06/F2-validation-amendment.md) |
| M07 superseded backend planning proposal | historical owner-approved plan from the divergent `docs/m07-backend-plan` branch; current implementation and research take precedence | [archived planning proposal](m07-backend-planning-proposal.md), [current M07 research](../../../research/m07/README.md) |
| Corner-level time allocation | unresolved in every milestone; not published | [M04](../m04/report.md), [M06](../m06/report.md), [R0 record](r0-retired.md) |

## Earlier publication-policy versions

| Version | Scope | Record |
|---|---|---|
| Evidence governance v1.0 (M08A) | claim eligibility R1 to R6 and the callout contract C1 to C8; **still in force** | [evidence-governance.md](../../../engineering/evidence-governance.md) |
| M09 protocol v1.0 with amendments A1 to A4, completion criteria F.1 to F.12 | frozen; F.2, F.3 and F.12 superseded for release by policy v2.0 | [M09 protocol](../m09/protocol.md), section F |
| M09 figure and wording rules of M09.6 and M09.7 | direction only for rows at least conditional; a wording scan as an acceptance gate | [M09 report](../m09/report.md), sections 9.1 to 9.3 |
| Publication policy v2.0 (current) | evidence levels and the release checklist | [publication-policy.md](../../../engineering/publication-policy.md) |

## Review records

| Milestone | Outcome | Record |
|---|---|---|
| M09 | Original reviews: CLOSURE NOT CONFIRMED; bounded v2.0 review: BLOCKED. B1 and B2 corrected afterward, then owner-approved engineering release merged in [PR #9](https://github.com/seanthengineer/project-apex/pull/9), without another independent review | [M09 report](../m09/report.md), sections 9.1 to 9.4 |
| M08A | three review rounds, final closure not confirmed; post-closure corrections not re-reviewed | [M08A chapter](../../../research/m08a/README.md) |
| M08 | three review rounds; R0 not resolved | [M08 chapter](../../../research/m08/README.md) |
| M07 | closure not verified, then confirmed after test-first fixes; benchmark not met (87.8 % against 90 %) | [M07 chapter](../../../research/m07/README.md) |

## Lessons learned

- **Synthetic success does not imply real-data success.** Confirm every method on held-out real data against a simpler baseline (M02b).
- **Sector accuracy does not certify corner accuracy.** Local errors cancel at sector boundaries (M06).
- **Frozen car-feed frames corrupt every channel.** Remove them before registration and never bridge them (M05).
- **Feed faults hide in references.** A position stream can be time-displaced at the line, so compare position with speed, not geometry alone (M08).
- **Agreement between related methods is a sensitivity check,** not evidence of absolute accuracy (M04 to M09).
- **An automated wording scan has diminishing returns.** It protects known patterns; a manual reading of the actual publication decides (M09, policy v2.0).
