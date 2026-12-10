# APEX website (M10)

Next.js, React and TypeScript frontend for Project APEX. Build plan:
[`docs/m10/implementation-roadmap.md`](../docs/m10/implementation-roadmap.md).
Visual identity: [`docs/m10/approved-visual-direction.md`](../docs/m10/approved-visual-direction.md),
with its palette and chrome superseded by the visual refinement
([`docs/m10/visual-refinement.md`](../docs/m10/visual-refinement.md)): Mugello
Burgundy environment, Porcelain White type and paper, Machined Silver metal,
Jet Black type on paper. That work is on `feat/m10-visual-refinement`,
uncommitted, and awaits owner review.

**Status: the Research Lab is complete; Trackside is not built; nothing is
deployed.** The homepage with its 3D car scene, the Research Lab gallery at
`/research` and the nine interactive chapters `/research/m01` to
`/research/m09` are built. M08A is read inside M08 and M10 is this website;
both keep a generic route. `/trackside` is a placeholder and shows no
telemetry. What stands between this code and a public release is listed in
[`docs/m10/release-blockers.md`](../docs/m10/release-blockers.md); the working
checkpoint is [`docs/m10/HANDOVER.md`](../docs/m10/HANDOVER.md).

## Commands

Run from this `web/` folder (Node 20 or later, npm):

| Command | Purpose |
|---|---|
| `npm install` | Install dependencies from `package-lock.json` |
| `npm run dev` | Development server on http://localhost:3000 |
| `npm run build` | Production build (also type-checks) |
| `npm run lint` | ESLint |
| `npm run typecheck` | Generate route types, then `tsc --noEmit` |
| `npm run test:e2e` | Build (lab prototypes included), start on port 3100, run the whole Playwright suite (desktop 1440x900 and mobile 390x844) using the installed Google Chrome |
| `APEX_TEST_SITE_ONLY=1 npm run test:e2e` | Build as deployed (no `/lab`); run only the production specs: `favicon`, `home`, `smoke`, `research-lab`, `research-m01`, `research-m02`, `research-chapters`, `site-integration`. The `lab-*` specs need the lab build. |

## Structure

| Path | Contents |
|---|---|
| `app/` | Routes: `/`, `/trackside`, `/research`, `/research/m01` to `/research/m09` (one folder each, with an allowlisted `figures/[name]` route), `/research/[milestone]` (the generic template for M08A and M10), not-found |
| `app/globals.css` | Design tokens and base styles |
| `app/fonts/` | Temporary OFL substitutes: Barlow for FF DIN, Inter for Suisse Int'l (licences alongside). Not the approved faces. |
| `components/` | Permanent header (`SiteHeader`: logo, silver rods, GitHub, LinkedIn, `SiteMenu` index sheet), footer, chapter rail, icons; `home/` (homepage scene; `Destinations`, `HungaroringObject` with its lazily loaded `hungaroringScene`, `ResearchSheets`), `research-lab/` (gallery), `m01/` to `m09/` (one chapter each; each `facts.ts` reads the committed research tables at build time and fails the build if a recorded value stops reproducing), `lab/` (parts shared by M03 to M09) |
| `lib/site.ts` | Profile links: the GitHub repository; `LINKEDIN_URL` stays `null` until the owner supplies a verified URL |
| `scripts/` | `favicon.mjs` (regenerates the favicon set), `hungaroring_geometry.py` (extracts the OpenStreetMap outline into `components/home/hungaroring.ts`, ODbL) and the chapter data scripts |
| `lib/milestones.ts` | Chapter registry mirrored from `milestones/README.md`; statuses must never be upgraded here |
| `proxy.ts` | Redirects non-lower-case chapter URLs before rendering |
| `tests/` | Playwright: homepage, navigation smoke, the gallery, one spec for M01, one for M02, one table-driven spec for M03 to M09, and `site-integration.spec.ts` (homepage to M01 to M09 in one session) |

The Python research code in `src/apex/` is independent of this folder.
