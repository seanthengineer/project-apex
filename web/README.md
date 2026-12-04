# APEX website (M10)

Next.js, React and TypeScript frontend for Project APEX. Build plan:
[`docs/m10/implementation-roadmap.md`](../docs/m10/implementation-roadmap.md).
Visual identity: [`docs/m10/approved-visual-direction.md`](../docs/m10/approved-visual-direction.md).

**Status: Stage 1 (website foundation).** Routes, navigation, design tokens and
the landing shell exist. The 3D car scene (Stage 2), Research Lab chapters
(Stage 3) and telemetry (Stages 4 and 5) are not built yet, and the site shows
no telemetry or sample data.

## Commands

Run from this `web/` folder (Node 20 or later, npm):

| Command | Purpose |
|---|---|
| `npm install` | Install dependencies from `package-lock.json` |
| `npm run dev` | Development server on http://localhost:3000 |
| `npm run build` | Production build (also type-checks) |
| `npm run lint` | ESLint |
| `npm run typecheck` | Generate route types, then `tsc --noEmit` |
| `npm run test:e2e` | Build, start on port 3100, run Playwright smoke tests (desktop 1440x900 and mobile 390x844) using the installed Google Chrome |

## Structure

| Path | Contents |
|---|---|
| `app/` | Routes: `/`, `/trackside`, `/research`, `/research/[milestone]`, not-found |
| `app/globals.css` | Design tokens and base styles |
| `app/fonts/` | Temporary OFL substitutes: Barlow for FF DIN, Inter for Suisse Int'l (licences alongside). Not the approved faces. |
| `components/` | Placeholder wordmark (superseded, replaced in Stage 2), header, chapter rail, provisional car stage, icons |
| `lib/milestones.ts` | Chapter registry mirrored from `milestones/README.md`; statuses must never be upgraded here |
| `proxy.ts` | Redirects non-lower-case chapter URLs before rendering |
| `tests/` | Playwright smoke tests |

The Python research code in `src/apex/` is independent of this folder.
