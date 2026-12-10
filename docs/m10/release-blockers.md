# M10 | Release blockers

**Recorded 9 December 2026, at the merge of the completed Research Lab (M01 to M09) into `main`.** Nothing is deployed and nothing here is authorised for deployment. This list says what stands between the merged website and a public release. Every item is stated from evidence in the repository or from a run recorded in [HANDOVER.md](HANDOVER.md); where something was not checked, it says so.

## A. Must be resolved before any deployment

| # | Blocker | Evidence and state |
|---|---|---|
| A1 | **Telemetry redistribution and provenance are not verified.** | The site serves derived tables, the published research figures (unaltered, under `/research/<chapter>/figures/`) and, for M01 and M02, a two-lap telemetry extract sent to the browser (`web/components/m01/`). No redistribution permission has been requested, read in full or recorded. The only terms reading on file covers the first half of the terms verbatim; the clauses on web use, redistribution, editorial items and trademarks come from a summary ([stage-2-prototypes.md](stage-2-prototypes.md)). **No permission may be inferred.** Project rule: never commit raw provider telemetry; whether the two-lap extract meets it has no recorded ruling. |
| A2 | **Trackside is not built.** | `/trackside` is a placeholder and shows no telemetry. Stages 4 (browser-ready telemetry contracts) and 5 (Trackside comparison) have not started. The homepage card says "In development". |
| A3 | **The approved typefaces are not in the repository.** | Public pages use the temporary OFL substitutes Barlow (for FF DIN) and Inter (for Suisse Int'l); the licensed font files are absent (`web/app/fonts/`, `web/app/layout.tsx`). They must not be presented as the final faces. |
| A4 | **No hosting plan, and no deployment has been made.** | Stage 6 is not started. The hosting choice needs justification and owner approval. |
| A5 | **New public copy is not owner-approved.** | Scene titles, captions and bridging sentences in M03 to M09 (and M02's, per its checkpoint) were written for this build from the published reports. The scientific wording follows the reports and is checked against the committed tables at build time; the copy itself has had no owner review. |

## B. Quality gates not yet in place

| # | Gap | Evidence and state |
|---|---|---|
| B1 | **No web CI.** | `.github/workflows/ci.yml` runs only Python (`ruff`, `pytest`). The website's lint, typecheck, build and Playwright suite run locally only. A CI run on the pull request verifies the Python project, not the website. |
| B2 | **One load-sensitive test.** | `research-lab.spec.ts:315` ("resizing keeps the chapter in view", desktop) fails when the suite runs in parallel and passes alone (6 of 6). It fails the same way on the committed baseline `585c52d`, so it predates the Research Lab completion. `research-lab.spec.ts:215` also failed once under repeated load on this branch. The gallery code and these tests are unchanged and approved; the cause is not diagnosed. |
| B3 | **One browser, emulated devices only.** | The suite uses the installed Google Chrome at 1440 x 900 and an emulated 390 x 844 phone. Safari, Firefox and real devices are untested. |
| B4 | **Accessibility is partly verified.** | axe-core 4.14.1 (WCAG 2.0 and 2.1, A and AA) reports no violations on the gallery and all nine chapters, desktop and mobile. Not done: screen-reader listening, a manual keyboard audit beyond the specs, and a contrast review beyond axe. |
| B5 | **Performance is measured locally only.** | Unthrottled local load is 223 to 378 ms. After a full scroll, M03 to M09 load 1.8 to 4.3 MB of images (M01 and M02: 0.7 to 1.0 MB) because they publish 7 to 13 full-size figures each. No Lighthouse run, no throttled or field measurement. |
| B6 | **Dependency audit not run.** | `npm audit` was not run. |

## C. Owner decisions pending

| # | Decision | State |
|---|---|---|
| C1 | **M08A and M10 routes.** | They stay on the generic chapter template: M08A is read inside the M08 chapter and says so, M10 is the website and says so. This departs from "no generic fallback" and is recorded as an owner decision. |
| C2 | **Chapter titles.** | Full chapters use the gallery plate's title; the generic pages' chapter rail uses the milestone register's (shorter in the gallery from M06: Registration accuracy, Integrated backend research, Timing integrity and evidence, Advanced corner analysis). The register is not edited from the website. |
| C3 | **Latent M01 thumbnail defect.** | In the shared M01 rules a tall or near-square published figure widens its column on mobile (figure 05: about 220 px in a 165 px column). M03 to M09 are protected; fixing M01 changes approved pixels. |
| C4 | **Smaller figure thumbnails.** | Would cut page weight (B5) and also change the approved M01 and M02 pattern. |
| C5 | **Evidence images on `main`.** | The branch delta carries 104 images (about 17.7 MB), mostly in `docs/m10/stage-2-evidence` (57) and `stage-3-evidence` (40). Merging puts them on `main` permanently. |
| C6 | **Two referenced documents are missing.** | `docs/decision-log.md` and `docs/m02-validation-protocol.md` are cited by the local project instructions but are not in the repository (deleted in `4ffc3ff` and `a33588b`; retrievable from history). The references are unresolved. |

## Not a blocker, for the record

- The M01 and M02 screenshot baselines show no unexplained difference; the residual differences were traced to the capture tool (HANDOVER, "Integration pass").
- Publication policy v2.0 holds: no chapter shows a corner or zone time allocation, and every figure that does is withheld and returns 404.
