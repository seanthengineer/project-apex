# M10 | Website Implementation Roadmap

**Status: ACTIVE BUILD PLAN, started 4 December 2026. Progress reconciled 9 December 2026 against branch `feat/m10-website` at `a4d25b0`; M02 row added at the M02 release checkpoint the same day; M03 to M09 row added at the Research Lab completion run, also 9 December 2026, from the working tree; whole-site integration row and merge to `main` the same day.** The owner approved M10 implementation on `feat/m10-website`. The stage descriptions below are the original plan; the table here records what the commit history shows. For the continuation checkpoint see [HANDOVER.md](HANDOVER.md).

| Stage | Status (verified from commits, not from test runs) | Evidence |
|---|---|---|
| 1 Foundation | Built | `9f5e7ca`, [stage-1-completion.md](stage-1-completion.md) |
| 2 Homepage and car scene | Built, owner-approved prototypes | `94f4405`, `stage-2*.md` |
| 3 Research Lab gallery | Built: nine chapter plates at `/research` | `5fe96fa`, `77da6f5`, `stage-3-prototype-0*.md` |
| 3B M01 immersive chapter | Built and published at `/research/m01` | `f07875a`, [proposal](stage-3b-m01-chapter-proposal.md) |
| 3C M02 research chapter | Built at `/research/m02` on the M01 chapter system; owner visual and functional approval 9 December 2026 | commit `feat(m10): implement and validate M02 research chapter`, [HANDOVER.md](HANDOVER.md) |
| 3D M03 to M09 research chapters | Built on the M01 chapter system: `/research/m03` to `/research/m09`, M08A folded into M08 as a scene. Integration pass and final regression complete; merged to `main` with the integrated website (9 Dec 2026) | [HANDOVER.md](HANDOVER.md), "Research Lab completion run" |
| 3E Whole-site integration | Homepage entry, Research Lab gallery, nine chapters, return and onward navigation walked in one session by `site-integration.spec.ts`; stale homepage and generic-page wording corrected | [HANDOVER.md](HANDOVER.md), "Whole-site integration" |
| 3 generic routes (M08A, M10) | Kept on the generic chapter summary template, pending the owner's decision (M08A keeps its own record and route; M10 is the website, not a research chapter) | `web/app/research/[milestone]/page.tsx` |
| Visual refinement | Owner specification of 10 December 2026: burgundy, porcelain and machined-silver identity; permanent header; object-led landing destinations; framed Research Lab; Trackside restyled. Implemented and locally validated on `feat/m10-visual-refinement`, **uncommitted, awaiting owner review** | [visual-refinement.md](visual-refinement.md) |
| 4 Telemetry contracts | Not started | none |
| 5 Trackside comparison | Not started; `/trackside` is a placeholder ("In development") | `web/app/trackside/` |
| 6 Polish and release | Not started; no deployment. The website's code is on `main`; what blocks a release is in [release-blockers.md](release-blockers.md) | none |

Local lint, typecheck, build and Playwright results are recorded in HANDOVER.md, "Validation status" (baseline and M02 runs). CI results are recorded there only where `gh` confirmed them.

## Source of truth

1. [Approved visual identity and nine inspiration-site behavior requirements](approved-visual-direction.md).
2. [Frozen toolkit and anti-vibe-coded design standards (Notion)](https://app.notion.com/p/42c3bf956132816c918cf6199020af80).
3. Existing scientific source-of-truth: `engineering/publication-policy.md`, `engineering/measurement-uncertainty.md`, `src/apex/`, and published milestone reports.

The approved full-resolution references were originally committed in `63cc4ee`; the owner subsequently removed these images from the current portfolio tree (see `design-references/m10/README.txt`). They are development-only. Do not deploy the screenshots as fake UI backgrounds.

## Fixed product contract

- **Landing:** metallic original APEX identity, credible 2026-generation carbon-fiber F1 car, cinematic reveal, and two equal, immediately usable entry cards, Trackside and Research Lab.
- **Trackside:** desktop workstation with driver panels left, circuit/telemetry center, corner inspector right. Real synchronized speed/throttle/binary-brake/gear plots, evidence-qualified measurements and downstream speed. Retain advanced user-facing features from the design brief.
- **Research Lab:** cinematic progressive **M01–M10 milestone cards** (M08A also accessible); selected card opens an immersive, readable research chapter. Historical engineering archive remains separate.
- **Motion:** all nine specified inspiration websites contribute their mapped interaction ideas. Cinematic while navigating, calm while analyzing or reading.
- **Design integrity:** no generic marketing template; consistent spacing, sufficient contrast, meaningful copy, careful iconography, authentic diagrams, no mock telemetry presented as real, no em dashes in public UI copy.

## Build stages and review gates

### Stage 1: A working website foundation (start here)

1. Confirm clean Git state and checkout `feat/m10-website`; never overwrite local changes. Inspect the Python repository and its development instructions.
2. Add a **Next.js + React + TypeScript** frontend under `web/` within the existing repository. Choose a standard supported package manager and check in its lockfile. Leave the Python packages and research outputs untouched.
3. Provide functional routes for `/`, `/trackside`, `/research`, and a suitable `/research/[milestone]` structure. Show a genuine navigation link or usable state for each route, including direct navigation, back navigation, keyboard access, and a mobile layout.
4. Establish the distinctive APEX design tokens and component foundation: graphite/navy base, precise typography, controlled cyan/amber accents and consistent spacing. Avoid default template fonts, decorative random glows, auto-generated nonsense and invented values.
5. Create a first landing layout with a **clearly provisional car-asset stage** and functional Trackside/Research cards. The exact 3D car entrance is Stage 2, not a rushed placeholder animation.
6. Show an actual running local browser result. Check build, lint, and at least smoke-level route/navigation behavior; include a matched screenshot or clear browser preview.
7. Report created files, commands, tests, decisions, missing assets, and anything blocked. No auto-merge to `main`, no deployment and no paid services without owner approval.

**Stage 1 acceptance:** the website runs locally, routes work, and the shell demonstrates the approved APEX visual identity without pretending that the finished cinematic scene or telemetry integrations exist.

### Stage 2: Homepage motion and 2026 car scene

- Prototype a technically credible, preferably authentic **Three.js / React Three Fiber** carbon-fiber 2026 car environment.
- Use **GSAP** to choreograph APEX mark, lighting/camera and the two destination-card reveals. Keep cards available without mandatory cinematic waiting and support reduced-motion behavior.
- Evaluate Higgsfield for **selected** cinematic imagery or transitions only where it improves the result; require budget and generation approval before paid use.
- Visual review of an actual browser scene against the approved landing reference.

**Stage 2 acceptance:** convincing car and entrance, useful transitions into both routes, no severe performance or accessibility degradation.

### Stage 3: Research Lab experience

- Build the progressive milestone cards M01–M10, with M08A available and statuses scientifically accurate.
- Open individual chapters in the atmospheric editorial/technical visual style of the approved Research Lab concept.
- Integrate authentic research text, figures, methodologies, limitations and Engineering Archive access.
- Apply Arc Marumo, Huyml, A24, Pragenhatlen and Heron AI ideas as documented, without literal cloning.

### Stage 4: Browser-ready telemetry contracts

- Inspect M07/M09 result and tabular contracts; create auditable serialization and versioned, bounded datasets for selected qualifying sessions.
- Add **FastAPI** when truly required, but prefer prepared session packages where practical.
- Distinguish raw observations, registered positions, statistical results, supported/exploratory measures and unavailable estimates.
- Never fabricate lap time at a corner, brake pressure or misleading precision.

### Stage 5: Working Trackside comparison

- Implement **Apache ECharts** for speed/throttle/brake/gear plots, with synchronized cursor, zoom, selection and replay.
- Use **D3/custom SVG** for genuinely custom circuit geography and overlays.
- Keep driver panels, map, plots and corner inspector visually consistent with the approved Trackside reference.
- Validate displayed data against Python source outputs and provenance; make unavailable data explicit.
- Progressively extend supported sessions and pair selection only after validation.

### Stage 6: Integration polish and release

- Refine all nine influence mappings, scene transitions, responsive behavior and purposeful motion.
- Review visual screenshots, Playwright browser checks, frontend tests, Python Ruff/pytest, CI, accessibility and performance.
- Confirm rights for public data/media use and deploy using a justified hosting plan.
- Keep historic research commits and publications intact. Never merge or deploy without approval.

## Tool roles

**Required stack:** VS Code, an AI coding assistant, GitHub, Next.js, React, TypeScript, Python, FastAPI where justified, GSAP/ScrollTrigger, Three.js/React Three Fiber, Apache ECharts, Playwright, Ruff, pytest, GitHub Actions, Codex.

**Approved selectively:** Higgsfield, D3, Figma, React Bits, Kokonut UI. Cocodly is not the primary builder.

**Approved skills to inspect and install:** Impeccable, Emil Kowalski skills, Taste Skill, UI UX Pro Max and official GSAP skills. Their generic suggestions must not override APEX's project-specific design brief.

**Division of labor:** The AI coding assistant implements/tests; ChatGPT maintains GitHub docs, architecture review and launch guidance; the owner approves major creative decisions, purchases, deployment and merges.

## First implementation task

Work on `feat/m10-website`. Read this roadmap and `docs/m10/approved-visual-direction.md`. Inspect the repo and preserve a clean working tree. Implement **Stage 1 only**, as a working `web/` Next.js/React/TypeScript frontend. Do not start the 3D/Higgsfield scene, fake telemetry results, change scientific code or merge. Make the two destinations navigable and keep the Research Lab chapter routes structurally ready. Run the basic checks and report what works and what remains. Ask approval for destructive commands, cloud deployments or paid actions.
