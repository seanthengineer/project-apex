# M10 | Comprehensive website visual refinement

Directive: *PROJECT APEX | Comprehensive Website Visual Refinement* (owner specification with two composition sketches, 10 December 2026). Implementation, local testing, a dedicated branch and documentation are authorised. **Commit, push, merge, deployment, paid purchases and unapproved asset replacement are not.** The work stops for owner review.

Branch `feat/m10-visual-refinement`, created from `main` at `901ec03` (local `main` fast-forwarded to `origin/main` first).

This file is the assignment's plan, decision record and checkpoint. HANDOVER.md points here.

## 1. What the specification supersedes

The frozen palette replaces the Stage 1 to 3 identity in [approved-visual-direction.md](approved-visual-direction.md) sections 2 and 9 (graphite, navy, cyan, amber; silver-to-amber arc; amber terminal):

| Token | Value | Role |
|---|---|---|
| Mugello burgundy | `#490A16` | the continuous environment of every route |
| Machined silver | `#C6C9CF` | physical metal only: logo, header rods, Hungaroring object, selected car parts |
| Porcelain white | `#F5F1EB` | type on burgundy; Research Lab paper |
| Jet black | `#000000` | Research Lab typography |

Everything else stays: typography roles and sizes (Barlow and Inter remain temporary stand-ins for FF DIN and Suisse Int'l), the logo geometry, the car geometry, the gallery and chapter architecture, every scientific value, figure, colour and limitation.

## 2. Inventory before change (baseline `901ec03`)

Baseline screenshots (reduced motion, entrances spent): `outputs/generated/m10-visual-refinement/baseline/` (git-ignored, persistent on disk): every route at desktop 1440×900 and mobile 390×844; landing, gallery, M01 and Trackside also at 1180×720, 820×1180 and 320×640.

| Surface | Before | Owner | Change |
|---|---|---|---|
| Site header | `SiteHeader`: sticky dark bar, mark left, text links Trackside / Research Lab; hidden on `/` (`NotOnHome`), on the gallery and on chapters | `components/SiteHeader*` | Permanent fixed header on every route (section 4) |
| Landing | Pinned car scene on navy, mark settles top centre, two chamfered destination cards, research statement, attribution line | `components/home/*`, `app/page.tsx`, `app/landing.module.css` | Burgundy environment; cards replaced by objects; car refined |
| Car | Procedural 2026 car (`lab/car2026`), carbon finish on the homepage, **visible helmet and visor** | `lab/car2026/build.ts`, `materials.ts`, `lab/transition/rig.ts` | Helmet and visor omitted on the homepage; satin silver halo and rims; lighting |
| Gallery | Light stone (`#edebe5`) full-viewport pinned stage, own mark and "Index" control | `components/research-lab/*` | Inset porcelain plane in a burgundy frame; mark and menu move to the header |
| Chapters M01 to M09 | Stone paper, own top bar (back link, centred mark), amber chrome | `components/m01/chapter.module.css` and chapter components | Inset porcelain plane; header mark replaces the chapter mark; burgundy chrome; jet-black type |
| M08A, M10, 404 | Dark site theme | `app/research/[milestone]`, `app/not-found*` | Research routes on the porcelain plane; 404 on burgundy |
| Trackside | Dark navy workstation, cyan title | `app/trackside/*` | Burgundy environment, porcelain type, functional colours kept |

**Existing defects recorded before change** (not introduced by this work): the load-sensitive tests `research-lab.spec.ts:315` and `:215` and `home.spec.ts:115` (release-blockers B2); the latent M01 thumbnail width on phones (C3).

## 3. Decisions taken within the specification

1. **Logo arc colour (owner to confirm).** The specification authorises exactly two logo changes (terminal to burgundy; a fine silver edge round it) and separately orders the removal of orange decorative treatments; the header sketch shows an all-silver arc. The arc's gradient warmed from silver to amber towards the terminal. Its amber stops are replaced by the arc's own silver stops, and the faint warm reflection of the terminal on the E and X is removed, because a burgundy terminal no longer casts amber light. Geometry, curve and proportions are untouched. Reverting is one constant (`MARK_COLOURS.arc`).
2. **Menu.** The header's menu is the approved Research Lab index (Prototype 02): the same sheet, content and opening and closing behaviour, adopted site-wide as that component's own documentation anticipated. Its written "Index / Close" label is replaced by the staggered three-line icon that turns into a cross. The sheet opens as a porcelain plane below the header, inside the burgundy frame. The visible text links of the old header (Trackside, Research Lab) live in that sheet.
3. **LinkedIn.** *Superseded by section 6: the owner supplied the URL on 10 December 2026 and the icon is now a link.* No verified LinkedIn URL exists in the repository or project records. None is invented: the URL is one constant (`lib/site.ts`, `LINKEDIN_URL = null`). Until the owner supplies it, the icon keeps its place in the composition but is not a link, and says so to assistive technology. **Blocked on the owner.**
4. **Hungaroring geometry.** No Hungarian Grand Prix session is in the FastF1 cache and no provider data was downloaded. The outline is OpenStreetMap way 231328650 joined with way 1333262244 (tagged `name=Hungaroring`, `highway=raceway`), fetched once through the Overpass API on 10 December 2026, © OpenStreetMap contributors, ODbL 1.0. Closed loop, 429 nodes, centreline length 4,366.6 m (published lap length 4,381 m; 0.3 %, expected for a mapped centreline). North-up it is already taller than wide (1,072 m by 1,208 m), so it stands vertically without rotation. The f1-circuits GeoJSON repository was rejected: its data was traced from an unattributed Google My Map. Extraction script and attribution: `web/scripts/hungaroring_geometry.py`, `web/components/home/hungaroring.ts`.
5. **Landing sheets carry no telemetry.** The Research Lab object prints only material that is not provider telemetry: chapter identifiers and titles, the battle definitions (A, B, C), the evidence levels of the publication policy and the D-009 question. The gallery plates' traces and circuit outlines (derived from FastF1 samples, redistribution unresolved, release-blockers A1) are not reused.
6. **Scientific colours.** Team colours, driver colours, measurement scales, evidence-level colours and published figures are untouched. Chapter body text moves to jet black through new type tokens; SVG chart ink keeps its existing value, so no chart is recoloured.
7. **Gallery plate materials.** *Superseded by section 6: the stone (silver) material is gone; plates are black or porcelain only.* The plates keep their three materials and every drawn trace. Their non-scientific chrome is remapped: ivory plates have silver edges and burgundy accents, stone plates become machined silver with near-black ink, graphite plates draw in silver with porcelain accents, and warm shadows become burgundy-black. `--amber-text` and `--amber-mark` became `--accent-text` and `--accent-mark` (burgundy).
8. **Two M04 captions changed with their colour.** The official timing lines and the reference minimum-speed station were described as "amber" and are now drawn in the burgundy accent, so the captions say "burgundy" (`components/m04/Chapter.tsx`, `Atlas.tsx`). The data and line positions are unchanged. **Owner to confirm the wording.**
9. **Homepage mark size.** The hero mark now lands in the header's logo slot, so at 1440 px its settled width follows the header token (`--hdr-logo-w`): about 144 px instead of the approved 161 px. The intro's opening size is unchanged.
10. **The car (homepage only).** The helmet and visor are left out (`assembleRig(..., { driver: false })`); the cockpit opening, halo and geometry stay. The halo and wheel rims are machined satin silver. A fully metallic silver read as dark carbon in the burgundy studio (captures `wip2`), so the car uses `CAR_SILVER` (metalness 0.8, roughness 0.34, reflections ×1.8). A rim light was added and the studio room is burgundy. The rims of the lab's carbon-finish pages share the material. `/lab` keeps the helmet.
11. **Posters regenerated, not replaced.** The fallback posters showed the old navy room and the helmet. They were re-rendered from the settled scene at their existing sizes (`public/home/poster-wide.webp` 1800×1125, `poster-tall.webp` 780×1688). They are derived renders of the authorised scene, not new artwork. The originals are kept in `outputs/generated/m10-visual-refinement/posters/old/` and in Git.
12. **Favicon.** The favicon is the mark, so it takes the same two changes: a burgundy terminal with a silver edge, and an arc ending in graphite on light tabs and silver on dark ones (`scripts/favicon.mjs`, regenerated outputs).
13. **Evidence-level colours on Trackside.** These are the only cyan and amber left outside `/lab`. They are recorded in `globals.css` as functional classification colours, outside the brand palette, so under decision 6 they are kept. Trackside adds shape coding, so no level relies on colour: filled, filled, ring and dashed ring, in order of strength. **Owner to confirm.**
14. **Hungaroring attribution.** The landing statement's note credits "© OpenStreetMap contributors", linked to the OSM copyright page, with the Open Database Licence named. This is the ODbL condition for showing the outline.
15. **Destination behaviour.** Each destination is one link named only by its label. Pointer hover and keyboard focus wake the object, and leaving returns it. Activation plays a 640 ms hand-over (the circuit turns face on and grows; the sheets part and the front sheet comes forward) and then navigates. A modified click is left to the browser, reduced motion navigates at once, only one activation can run, and the state resets when the page is shown again. The Hungaroring has a layered SVG stand-in until its first WebGL frame and keeps it if WebGL is unavailable or lost, so the box is never blank. The scene module is its own lazily loaded chunk, so the landing page's initial JavaScript contains no three.js (`lab-car.spec.ts`).
16. **Research Lab object content.** The sheets carry the D-009 research question verbatim (`research/questions-and-hypotheses.md`), the three boundaries A, B and C, the nine chapter codes and titles, and the four evidence levels. There are no figures, values or telemetry. The sheets are hidden from assistive technology inside their link.
17. **Accessibility fix found by the audit.** The inset frame narrows the reading plane. On a 390 px phone the M03 table now scrolls sideways, and axe reported `scrollable-region-focusable`. Every scrollable chapter table (ten tables, M03 to M08) is now a keyboard-focusable region named by its existing caption, with a burgundy focus ring.

## 4. Stages and checkpoints

| Stage | Content | Status |
|---|---|---|
| 1 | Sync, branch, baselines, inventory, plan | done |
| 2 | Tokens: burgundy, porcelain, silver material, jet black; theme colours | done |
| 3 | Permanent header: logo (burgundy terminal, silver edge), rods, GitHub, LinkedIn, menu icon, global index sheet | done (LinkedIn URL awaits the owner) |
| 4 | Landing environment and car: burgundy stage, helmet removed, silver halo and rims, lighting, posters | done |
| 5 | Destination objects: Hungaroring (WebGL with SVG fallback), technical sheets (CSS 3D) | done |
| 6 | Cinematic integration: object-led hand-off into each destination | done |
| 7 | Research Lab framing: gallery, chapters, research routes | done |
| 8 | Trackside foundation | done |
| 9 | Regression, accessibility, performance, evidence | done (section 5) |
| 10 | Documentation, owner review | done; **stopped for owner review** |
| 11 | Owner's mandatory corrections (section 6) | done; **stopped for owner review** |

## 5. Validation (10 December 2026, local; no web CI)

| Check | Result |
|---|---|
| ESLint, typecheck | pass |
| Playwright, full suite with lab build, two workers | 413 passed, 0 failed, 9 skipped (final run). Earlier runs on the way had 39 failures, all from tests asserting the old structure, plus one real regression (below), then 2 failures under load (B2 and one first-line timeout while other audits ran) |
| Playwright, site-only build | every production spec passes; `lab-*` specs need the lab build |
| axe-core 4.14.1 (WCAG 2.0/2.1 A, AA), every route, desktop and mobile, landing with a woken destination, menu open | 0 violations after decision 17 |
| Contrast, by formula | brand pairs: lowest text 5.95:1 (porcelain 62% on burgundy); silver controls 9.46:1. VER and NOR on paper below 3:1, pre-existing (release-blockers C9) |
| Performance, local unthrottled, median of 7 cold loads of `/` | initial JS 443 → 456 KB (+12.5 KB); load 340 → 391 ms; LCP 500 → 564 ms; CLS 0.002 both; DOMContentLoaded 100 → 107 ms. Idle main thread at the destinations 150 → 164 ms per second: the frame rate (about 119 rAF/s) and WebGL draw calls (2,552 → 2,464 per second) are unchanged, so the Hungaroring adds no render loop. The extra cost is per-frame work in the existing car drift, cause not isolated. `/research`, `/trackside` and `/research/m03` are within ±70 ms on load (3 runs) |
| Visual evidence | `outputs/generated/m10-visual-refinement/after/` (see HANDOVER) |

**Test changes (no test deleted, no assertion weakened).** Tests that asserted the replaced structure now assert its equivalent:
- The article cards became links, and each is checked for an accessible name equal to its label alone.
- The "no header" assertions now require the permanent header and no second logo link on home.
- The "Primary" header links are now reached through the site index menu, which uses the same dialog name, "Site index".
- The cyan focus edge became a 2 px porcelain ring plus the woken object state.
- The status-line texts became the nine chapters listed on the sheets.
- The gallery wordmark centring became header-logo centring.
- The chapter wordmark link "APEX, home" became the header's "APEX home".
- The lab note count went from 2 to 1, because its second copy lived in the replaced gallery index sheet; a visibility check on desktop was added.

**A regression found by the suite and fixed.** The header's `data-home` attribute shadowed the landing root's `[data-home]`, which the statement tests read `--q` from. The attribute was renamed `data-on-home`. Separately, the landing chunk named `WebGLRenderer`; the scene moved to its own lazy chunk (decision 15).

## 6. Owner's mandatory corrections (10 December 2026)

The owner reviewed stages 1 to 10 and issued corrections to apply exactly. Each is listed with what changed. Commit, push, merge and deployment remain unauthorised.

| # | Correction | What changed |
|---|---|---|
| 1 | Landing controls: keep "Watch the full build" only | Pause motion, Play motion and Replay intro are removed (`HomeHero.tsx`, `home.module.css`). "Skip intro" and "Skip build" still show while a sequence plays: they end a sequence rather than duplicate the settled control. |
| 2 | No labels during the launch and car sequence | The bottom-left readout (chapter numbers, phase names, "Carbon", "Detail") is removed. The animation is unchanged. |
| 3 | Scroll must feel smooth and controlled; find the cause | Four measured causes, four fixes (below). No duration was lengthened. |
| 4 | Header links | GitHub `https://github.com/seanthengineer/project-apex` (unchanged); LinkedIn `https://www.linkedin.com/in/seanthengineer` (`lib/site.ts`), now a link in the header and in the menu. Release-blockers C7 is closed. |
| 5 | Gallery on burgundy | The framed porcelain stage is removed; the gallery sits in the burgundy environment (a soft radial burgundy, grain at 10 %, porcelain chrome). Content, copy, counter (bottom left), paragraph (top left) and chapter selection are unchanged. The instruction text moved to the top right, where no plate can cover it. Porcelain paper remains on the chapter pages only. |
| 6 | Chapter pages: no Replay entrance; real paper texture; faint integrated grid | See "Paper and grid" below. The entrance still plays once per session and any key ends it. |
| 7 | Plates black or light only | Graphite plates are jet black (`#000`) with porcelain ink; stone plates (M03, M06) became ivory. On-stage plates no longer fade part-way, because a half-transparent plate over burgundy read as a muddy grey. |

**Scroll: causes and fixes.** Measured with Chrome traces and frame timing (Playwright, 1440×900, 14 wheel notches):

| Cause (measured) | Fix |
|---|---|
| The Hungaroring scene was built mid-scroll: one 546 ms main-thread task, 237 ms of it a synchronous shader-link wait | The scene builds at idle after load, in stages, and compiles its shaders asynchronously (`compileAsync`, `KHR_parallel_shader_compile`), never while the intro plays (`HungaroringObject.tsx`, `hungaroringScene.ts`) |
| The statement's drafting sheet repainted every scrolled frame (5 to 12 of 225 frames dropped) | Its scroll-driven layers are promoted (`will-change`), so scrolling composites instead of repainting |
| The native wheel moves in 100 px jumps, which reads as stop-start | A damped wheel glide (`smoothWheel.ts`): exponential approach, time-based, about 5.4 per second; touch, keyboard, scrollbar and pointer input stay native and interrupt it; inner scrollers and the open menu are left alone; reduced motion keeps the browser's own scrolling |
| The landing sheets' SVG grain cost about 0.3 s of GPU raster the first time they scrolled into view | A pre-rendered 8 KB grain tile at the same strength (`scripts/sheet_grain.py`, `public/home/sheet-grain.png`) |

Results:
- No main-thread long task during the landing scroll (was 546 ms).
- The wheel now moves 4 to 13 px per frame instead of 100 px jumps.
- Peak first-exposure GPU raster 73 to 88 ms (was 250 to 300 ms).
- Sustained scroll, warm, 60 fps with no frame over 17 ms; cold first pass 1 to 2 dropped frames of 225.

Limit: the landing's car is GPU-bound at its 30 fps drift cadence. With other GPU work on the machine (for example other browser windows), frames drop during the car's redraws: 4 to 64 slow frames in 7 runs. This depends on the GPU and is not fixed by this work. Redrawing the car on every scrolled frame was tried and halved the frame rate, so the shared 30 fps cadence is kept.

**Paper and grid (chapters).** The live Heron AI site returns HTTP 403 behind a Cloudflare check, which was not bypassed. Its Wayback capture (20261026173655) shows the method: one tiled paper texture shared by every surface, and 1 px dashed construction lines at section and column boundaries. The APEX chapters now follow it:
- **Paper:** a 512 px tile from three noise layers (warm mottle, long fibres, fine speck) over the porcelain plane, visible at 1:1.
- **Grid:** 12 columns (4 at 760 px or below), whose hairlines stand at gutter centres and outer edges, dashed, at 6.5 % black.
- **Layout on the grid:** registered `--col` and `--g` lengths give every layout whole columns:
  - the opening, facts, sheets, rulers, insets, ledgers and originals;
  - the ten text tables (`Cols` in `lab/Parts.tsx`; phones keep automatic table layout and scroll);
  - M02's error control;
  - the question quote, whose rule now stands on the grid hairline.
- **Alignment check:** at 1440 px, after every reveal, every heading, paragraph, figure, caption and table column on M01 to M09 starts on a grid column. The only exception is the originals thumbnails, which sit 9 px inside mats that are on the grid.

**Test changes (none deleted, none weakened).**
- The Pause and Replay tests now assert that the settled control set is exactly "Watch the full build", and that no pause, play or replay control exists.
- The replay path is still exercised through its test hook.
- The M01 test that clicked "Replay entrance" now asserts that a second view opens on the chapter with no replay control.
- The keyboard-order test now requires the LinkedIn link and checks both header URLs.

**Validation.** See HANDOVER, "Current checkpoint".

Evidence (git-ignored): `outputs/generated/m10-visual-refinement/corrections/final/`:
- landing (rest, statement, destinations);
- gallery (M01 and M03 centred);
- M01 to M09, top and a scene;
- desktop and phone;
- a 1:1 paper and grid crop.

## 7. Frontend audit fixes (10 December 2026)

Three defects from a frontend audit, each fixed at its cause, and one found while validating them. No visual, animation or normal scrolling behaviour changed; each fix has a regression test in `web/tests/home.spec.ts` ("homepage audit fixes") that failed before the fix and passes after it.

| Defect | Cause | Fix |
|---|---|---|
| The camera moved with scroll under reduced motion (`HomeHero.tsx`, scroll handler) | Scroll and statement progress fed the resting camera (`restOrbit`) whatever the motion preference. | `Composition.still` (`lab/transition/homeScript.ts`), set from the reduced-motion preference: the camera holds its resting frame. The statement still fades the blueprint floor in, which is an opacity change, not movement. |
| Keyboard focus hidden under scrolled panels (WCAG 2.4.11) | "Scroll to continue" and "Watch the full build" are pinned with the scene, under the content that scrolls over it. To the browser a pinned element is always on screen, so Shift+Tab back to them never scrolled them into view (measured: on a phone the Research Lab sheet covered the focused prompt). | On keyboard focus (`:focus-visible`) of a pinned control that the content covers, the page scrolls back just far enough for the content to clear the control and its focus ring. Pointer focus is unaffected. |
| The scene could finish loading after navigation away and start an animation that was never stopped (`HomeScene.tsx`, `onCreated`) | The asynchronous start-up (environment, `compileAsync`, warm-up frame) handed the ready scene to the page however long it took. With the route hidden in its `<Activity>`, the page's cleanup had already run, so the car sequence or light drift it started was never stopped (measured: 60 extra animation frames a second on the hidden page, indefinitely). | The scene is handed over only while the page is shown; one that becomes ready while the page is hidden is held and handed over on return. A scene removed for good stops after its current step and reports nothing. |
| Found while validating the focus fix: a glide could be cancelled the moment it started (`smoothWheel.ts`) | A glide started from rest reset its target but not its record of the last position it wrote, so a scroll event still queued from a native scroll just before (focus, a key, `scrollTo`) was taken for another input and cancelled it (reproduced in 2 of 3 runs with "Scroll to continue" right after a scroll). | A glide records the current position as its own before it starts; another input during a glide still takes over at once. |

**Validation.** See HANDOVER, "Current checkpoint".

