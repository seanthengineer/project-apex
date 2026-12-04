# M10 | Stage 1 Completion Record

Status: **complete, accepted by the owner after visual review; committed locally** (4 December 2026; not pushed).
Branch: `feat/m10-website`, in sync with `origin/feat/m10-website` at `0d39632`.

## What Stage 1 delivers

A working Next.js 16.5 / React 19.3 / TypeScript frontend in `web/`:

| Area | Result |
|---|---|
| Routes | `/` landing, `/trackside`, `/research`, `/research/[milestone]` for M01 to M10 plus M08A (12 prerendered chapter routes). Unknown chapters return the not-found page. Uppercase chapter slugs (`/research/M04`) redirect with a 308 to the lowercase route. |
| Navigation | Sticky header with Trackside (cyan) and Research Lab (amber); `aria-current` on the active destination; skip link to `#main`; chapter rail; previous/next chapter pager. M08A appears nested under M08 and has its own route. |
| Design system | CSS custom-property tokens: graphite/navy surfaces, cyan and amber accents, evidence-level colours, a type scale, 4 px spacing, 2 and 4 px radii and one easing curve. Focus ring, selection colours and a reduced-motion rule are defined globally. |
| Landing | Wordmark, tagline, a provisional car stage (labelled "Car scene in development") and two equal destination cards. Both cards are visible on first paint at 1440×900 and 390×844. |
| Trackside | Workstation shell with selectors that are disabled and labelled "Not connected". Driver A/B panels, circuit and channel placeholders, and a corner inspector stating that corner time allocation is **Unavailable**. Channel definitions state their limits: brake is binary status, throttle is pedal position. **No sample or invented data.** |
| Research Lab | Chapter index from `web/lib/milestones.ts`, with titles, questions and status text taken from the repository's research READMEs. Chapter pages show Status, Contribution and Full record. |

## Typography (owner approval of 4 December 2026)

- FF DIN (engineering interface type) and Suisse Int'l (reading type) are approved, but **no licensed webfont files exist in the repository**.
- **Temporary substitutes:** Barlow (`--font-din`) and Inter (`--font-text`), self-hosted latin subsets under the SIL OFL, with the licence texts beside the font files. Both are identified as substitutes in `app/layout.tsx` and `web/README.md`.
- Code text uses the system monospace stack, so no third family is bundled.
- Archivo and IBM Plex Mono were removed.
- Replacing the substitutes later means changing two `localFont` declarations only; components use the role variables.

## Checks (latest run, after the typography change)

| Check | Result |
|---|---|
| `npm run lint` (ESLint flat config) | clean |
| `npm run typecheck` (`next typegen && tsc --noEmit`) | clean |
| `npm run build` | succeeds; all routes prerendered |
| `npm run test:e2e` (Playwright, installed Chrome, desktop 1440×900 and mobile 390×844) | **56 passed, 2 skipped** (desktop-only assertions skipped on mobile) |
| `npm audit` | 0 vulnerabilities |

Python research code was not changed. No CI job exists for `web/` yet; it is a proposed follow-up.

## Git hygiene

Confirmed to be ignored, not merely absent:
- Local agent skill folders, agent definitions and settings;
- `skills-lock.json`, `.impeccable/config.local.json`, the local project instructions;
- `web/.next`, `web/node_modules`, `web/test-results`;
- `web/tsconfig.tsbuildinfo`, `web/next-env.d.ts`, `web/.env*`.

`web/.gitignore` re-includes `web/lib/` because the root rule `lib/` would otherwise ignore it.

No secrets, credentials or telemetry caches are in the candidate set.

## Known limitations carried into Stage 2

1. **Placeholder wordmark and favicon.** The wordmark and `app/icon.svg` are Stage 1 placeholders, superseded by the approved logo (reference 04) and favicon Concept 02. Both are marked in code.
2. **Streamed not-found status.** Under Cache Components, an unknown chapter streams its not-found page with HTTP 200 and `noindex`. The 404 status applies to unknown top-level paths.
3. **Fonts and car.** The fonts are substitutes, and the car stage is a drafting-frame placeholder.

## Stage 1 commits

The owner approved local commits on 4 December 2026. They were split into two logical commits on `feat/m10-website`, neither pushed:

1. **`feat(m10)`:** the frontend foundation, 45 files under `web/`.
2. **`docs(m10)`:** the five approved visual references in `design-references/m10/` (about 5.9 MB), this record, `inspiration-audit.md` and `stage-2-homepage-plan.md`.

Both are committed with the owner's GitHub noreply address, using `git commit -F`. The hashes are in `git log`.
