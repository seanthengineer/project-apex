# M10 website: session handover

Written 9 December 2026. Facts below were read from Git and the repository on that date; nothing was run. Update this file at the end of each M10 session.

## Position

- Branch `feat/m10-website`, HEAD `73f17f8` (9 Dec 2026, this handover's checkpoint commit). `origin/feat/m10-website` is at the same commit. The M02 chapter work is uncommitted in the working tree (see Checkpoint).
- `origin/main` is `b5c2bd8` and is the merge base. The branch is 15 commits ahead and 0 behind. Its delta is M10 only: 244 added files (`docs/m10` 111, `web/` about 120, `design-references/m10` 5). M06 to M09 are already on `main` (M09 via PR #9, merge `76aa1e4`; both ancestors of this branch).
- Local `main` is stale (`2464abc`, the M05 publication). Compare against `origin/main`, never local `main`.
- Working tree: uncommitted documentation only (this file, `docs/project-state.md`, and two edits in `docs/m10/`). `.impeccable/` (tool state, review screenshots, one concept note) is retained and excluded locally via `.git/info/exclude`.
- Not merged, not deployed. Neither is authorised.

## Completed

| Item | Commit |
|---|---|
| Stage 1: Next.js 16 / React 19 / TypeScript app in `web/` | `9f5e7ca` |
| Stage 2: homepage, wordmark, favicon, car scene | `94f4405` |
| Stage 3: nine-chapter Research Lab gallery at `/research` | `5fe96fa`, `77da6f5` |
| Stage 3B: M01 immersive chapter at `/research/m01` | `f07875a` |
| Public-copy cleanup; chapter-link navigation fix | `be35dc4`, `a4d25b0` |

## Pre-deployment requirements (recorded, not met)

- **Telemetry redistribution and provenance** of every committed telemetry extract (for example the two-lap M01 extract) must be verified before any deployment. No redistribution approval is claimed or recorded.
- Accessibility checking is not configured (see Validation status).
- The non-reproduced homepage timeout (`home.spec.ts:115`, see Validation status) must be cleared in the final full regression run.
- Two M02 figures (`m02a_alignment_diagnostics.png`, `m02b_suzuka_development.png`) stay withheld from the website and retained in the research record, under publication policy v2.0 (corner and zone time allocation: not shown).

## Pending

1. Chapters for M03 to M10 and M08A. They use the generic template in `web/app/research/[milestone]/page.tsx`. (M02 is implemented and awaiting review; see Checkpoint.)
2. Stage 4: versioned, bounded telemetry datasets from the M07 to M09 outputs.
3. Stage 5: Trackside comparison (`/trackside` is a placeholder).
4. Stage 6: polish, accessibility and performance review, deployment, merge.

## Checkpoint

**M02 chapter implemented, owner-approved and committed** (9 December 2026). Built under directive "APEX::M10 / RESEARCH_LAB / M02_IMPLEMENTATION" on base `73f17f8`. **Owner visual and functional approval granted** (directive "APEX::M10 / M02_RELEASE_CHECKPOINT"). The owner authorised the commit `feat(m10): implement and validate M02 research chapter` and its push to `origin/feat/m10-website`. Not merged, not deployed; neither is authorised. **M03 awaits its implementation directive.**

What the commit contains:
- `web/app/research/m02/page.tsx`: the chapter route; static route over `[milestone]`, which now skips m01 and m02 in `generateStaticParams`.
- `web/app/research/m02/figures/[name]/route.ts`: read-only allowlist serving three published M02 figures unchanged.
- `web/components/m02/`: `Chapter.tsx` (eight server-rendered scenes), `ErrorScale.tsx` and `HeldOut.tsx` (client instruments), `model.ts` (types, methods, recorded values), `facts.ts` (build-time loader: reads the committed `docs/research/m02b/results/` tables and fails the build if any recorded value stops reproducing), `m02.module.css` (additions only, M01 tokens).
- Shared M01 infrastructure, parametrised without visual change: `ChapterShell.tsx` takes `chapter` (default m01), `intro.ts` gains `chapterIntroScript`, `chapter.module.css` page rules gain `html[data-m02-chapter]` selector alternatives. M01 screenshots before and after: mobile 0 px different; desktop 8 px inside the "M01" numeral, the same box and count as baseline-to-baseline antialiasing noise.
- Tests: new `web/tests/research-m02.spec.ts` (11 tests per viewport). Two existing assertions changed intentionally, because `/research/m02` is no longer the generic page: `research-m01.spec.ts` "leaving for M02" now asserts the M02 chapter theme (the site-theme return is asserted when leaving M02 for M03), and `smoke.spec.ts` expects the coded heading for m02 as it already did for m01.

Owner decisions raised by M02. The owner's visual and functional approval covers the chapter as built; items 1 and 4 are retained as recorded, and item 3 stays open:
1. **Two published figures withheld from the page**: `m02a_alignment_diagnostics.png` and `m02b_suzuka_development.png` draw a VER-NOR cumulative time difference along the lap, a corner and zone time allocation (publication policy v2.0: Unavailable, not shown). They stay in the research record; the chapter says so.
2. **New public copy**: scene titles and bridging sentences are new and need owner approval.
3. **Telemetry extract**: M02 scenes 01 and 03 reuse the M01 two-lap extract in the browser; the same unresolved redistribution ruling applies.
4. **Reference inheritance (G10)**: pragenhatlen, heronaiapp and zrk are implemented in the chapter (exploded method sheets, annotated drafting, instruments whose subject moves with its readout; 2D, no 3D); arcmarumo, a24, forgeautomotive and huyml are inherited from the gallery and chapter shell; deltacafes and preymaker belong to the homepage and landing stages.

## Outstanding owner decisions

1. **Next task:** M02 is the authorised target; its scope awaits the implementation directive.
   - Two documents cited by the local project instructions are **not in the repository**: `docs/decision-log.md` (deleted in `4ffc3ff`) and `docs/m02-validation-protocol.md` (deleted in `a33588b`). No equivalent authoritative document was found on `origin/main` or this branch. They remain retrievable from history, for example `git show 4ffc3ff^:docs/decision-log.md`. The references are preserved and **unresolved**.
2. **Telemetry extract:** is it acceptable to commit the two-lap M01 extract (`web/components/m01/`, earlier `web/components/research-lab/data/geometry.json`) and send it to the browser for the sample cursor? Project rule: never commit raw provider telemetry. No ruling is recorded.
3. **Stage 3B decisions 1 to 5** (ground, accent, arrival, figures, copy): implied by the approval in `f07875a`; individual rulings not recorded.
4. **`.impeccable/`:** retained on disk and excluded locally through `.git/info/exclude` (owner-directed, 9 Dec). Nothing was deleted.
5. **Evidence images:** 104 images (about 17.7 MB) are in the branch delta, mostly `docs/m10/stage-2-evidence` (57) and `stage-3-evidence` (40). Decide whether they merge to `main`, since history is permanent.

## Validation status

**Baseline run, 9 December 2026, local, `a4d25b0` plus uncommitted documentation only (no application changes).** CI status is **not verified** (`gh` not checked).

| Check | Result |
|---|---|
| `npm run lint` | exit 0 |
| `npm run typecheck` | exit 0 |
| `npm run test:e2e` (production build, lab included; 236 tests, desktop and mobile) | **227 passed, 9 skipped, 0 failed** (5.4 min). This run includes the production build. |
| `APEX_TEST_SITE_ONLY=1 npm run test:e2e`, whole suite | 164 passed, 11 skipped, **61 failed**, all in `lab-*.spec.ts` (`lab-car-2026` 6, `lab-car-transition` 14, `lab-car` 10, `lab-gallery` 19, `lab-logo` 12). Cause: these specs request `/lab/*`, which a site-only build does not serve (first failure: expected 200, received 404). The config states this mode is for the production specs only. **Not a product defect; this was the wrong scope for that mode.** |
| `APEX_TEST_SITE_ONLY=1`, production specs only (`home`, `smoke`, `research-lab`, `research-m01`) | **154 passed, 8 skipped, 0 failed** (3.6 min) |

Notes:
- Skips are the specs' own `test.skip` conditions (desktop-only or mobile-only cases, and lab-only cases in site-only mode). I did not audit each one.
- My first launch started two overlapping runs that collided on the build directory. Those aborted results were discarded; the figures above come from complete, non-overlapping runs.
- No accessibility tooling (axe) is configured in `web/package.json`, so no accessibility check was run. The roadmap's accessibility review is still to do.
- No intermittent failure was observed in these runs, so nothing is classified as flaky.
- Not run: Python `pytest` and `ruff` (outside this website baseline).

**M02 implementation run, 9 December 2026, local, `73f17f8` plus the uncommitted M02 work.** CI not verified.

| Check | Result |
|---|---|
| `npm run lint`, `npm run typecheck`, `npm run build` | exit 0; `/research/m02` prerendered static |
| `npm run test:e2e` (lab included) | **249 passed, 9 skipped, 0 failed** (5.2 min) |
| `APEX_TEST_SITE_ONLY=1`, production specs (`home`, `smoke`, `research-lab`, `research-m01`, `research-m02`) | **176 passed, 8 skipped, 0 failed** (3.8 min) |
| After a final narrow-layout fix: lint, typecheck, site-only `research-m02`, `research-m01`, `smoke` | exit 0; 100 passed, 2 skipped, 0 failed |

Notes: the first full run had three failures: the two smoke assertions described above (fixed) and one `lab-car` `ECONNRESET` while fetching a script chunk, which did not recur on the complete re-run (not reproduced; not classified as flaky). Runs were sequential; no build overlapped another build or server.

**M02 release regression, 9 December 2026, on the final implementation (including the phone-layout correction), one sequential run.**

| Check | Result |
|---|---|
| `npm run lint`, `npm run typecheck` | exit 0 |
| `npm run test:e2e` (lab included) | **248 passed, 9 skipped, 1 failed** (7.4 min) |
| `APEX_TEST_SITE_ONLY=1`, production specs (`home`, `smoke`, `research-lab`, `research-m01`, `research-m02`) | **176 passed, 8 skipped, 0 failed** (3.8 min) |

**Open item, retained for final regression validation: non-reproduced homepage timeout.**
- **The failure:** `home.spec.ts:115`, "without WebGL the poster carries the stage", desktop project, full-suite run only. The 15 s poll for `use3D` to become `false` timed out (received `true`).
- **Code and test unchanged:** the M02 work does not touch the homepage. `web/app/page.tsx`, `web/components/home/` and `home.spec.ts` have no changes in this commit.
- **Earlier results:**
  - It passed in both earlier full runs today, on desktop and mobile.
  - It passed in the same release run's site-only pass.
  - Re-run in isolation, five times (`--repeat-each=5`, desktop), it passed 5 of 5.
- **Reading:** the release run was slower than usual (7.4 min against 5.2 min), which suggests timing sensitivity under load. This is a hypothesis, not a diagnosis.
- **Status:** not reproduced and not classified as flaky. On the owner's direction (9 December 2026), the full suite was not re-run before committing. The item is retained for the final regression validation before release.

## Commands

From `web/` (Node project; `package-lock.json` is committed):

```
npm run lint
npm run typecheck
npm run build
npm run test:e2e                         # builds and serves on its own; lab included
APEX_TEST_SITE_ONLY=1 npm run test:e2e   # builds without the lab, as deployed
npm run dev
```

From the repository root, for the Python side: `python -m pytest -q` and `python -m ruff check .`. CI status needs `gh auth status` first (see section 11 of the local project instructions).

## References

- Instructions: the local project instructions (sections 7, 8a, 9, 10 apply to M10), `web/AGENTS.md` (this Next.js version has breaking changes; read `node_modules/next/dist/docs/` before writing code).
- Plan and design: [implementation-roadmap.md](implementation-roadmap.md), [approved-visual-direction.md](approved-visual-direction.md), [inspiration-audit.md](inspiration-audit.md), `design-references/m10/README.txt`.
- Chapter designs: [stage-3b-m01-chapter-proposal.md](stage-3b-m01-chapter-proposal.md), `stage-3-prototype-0*.md`.
- Science sources: `engineering/publication-policy.md`, `engineering/measurement-uncertainty.md`, `research/m0*/README.md`.
