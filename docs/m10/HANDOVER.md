# M10 website: session handover

Written 9 December 2026. Facts below were read from Git and the repository on that date; nothing was run. Update this file at the end of each M10 session.

## Position

- Branch `feat/m10-website`, HEAD `a4d25b0` (6 Dec 2026). `origin/feat/m10-website` is at the same commit.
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

## Pending

1. Chapters for M02 to M10 and M08A. They use the generic template in `web/app/research/[milestone]/page.tsx`.
2. Stage 4: versioned, bounded telemetry datasets from the M07 to M09 outputs.
3. Stage 5: Trackside comparison (`/trackside` is a placeholder).
4. Stage 6: polish, accessibility and performance review, deployment, merge.

## Checkpoint

The M01 chapter is published and no later commit exists. **The next authorised development target is M02** (owner direction, 9 December 2026), pending a separate implementation directive that defines its scope. The roadmap implies this means the next Research Lab chapter, preceded by a design proposal as `stage-3b-m01-chapter-proposal.md` was for M01; that reading is not confirmed. Do not start implementation until that directive is given. Stage 4 is not authorised.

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
