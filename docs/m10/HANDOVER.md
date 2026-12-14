# M10 website: session handover

Written 9 December 2026. Facts below were read from Git and the repository on that date; nothing was run. Update this file at the end of each M10 session.

## Trackside · local owner review

The 11 December architectural correction is tracked separately. Start with its restriction audit and active checkpoint for exploratory access, spatial fallbacks and private validation. The earlier visual and delivery record below remains relevant to the workstation composition. [Exploratory correction handover](trackside-exploratory-correction.md)

The Trackside comparison workstation and landing transition are implemented on `feat/trackside-frontend`, continuing `9088b19`. The dedicated backend worktree continues `f187dda` and owns the loopback-origin and Windows input-fingerprint fixes incorporated into the frontend branch. Start from the current local frontend tip. The handover includes startup, test evidence, screenshot locations and pending review. [Trackside frontend handover](trackside-frontend.md)

Trackside provider data remains limited to the private loopback integration. Public release still requires the A1 redistribution decision and owner authorisation. [Release blockers](release-blockers.md)

## Visual refinement checkpoint (10 December 2026)

**Read this first.** It supersedes the position below, which is kept as the 9 December record.

**Frontend audit fixes and merge, 10 December 2026 (latest; read with [visual-refinement.md](visual-refinement.md) section 7).**
- Three audit defects were fixed at their causes, each pinned by a regression test that failed before the fix (`home.spec.ts`, "homepage audit fixes"):
  - reduced motion no longer moves the camera with scroll;
  - keyboard focus on the pinned prompt and control is never left under the content scrolled over them (WCAG 2.4.11);
  - a scene that finishes loading after the visitor has left no longer starts the car sequence or drift on the hidden page.
  - found while validating these: a smooth-wheel glide started just after a native scroll was cancelled at once (stale position record in `smoothWheel.ts`).
- The owner authorised committing, pushing and merging into `main` on successful validation. The visual refinement and these fixes were committed on `feat/m10-visual-refinement` and merged into `main`; see `git log`. Not deployed (A1 remains a release blocker).

**Owner's corrections, applied 10 December 2026 (read with [visual-refinement.md](visual-refinement.md) section 6).**
- **Landing:**
  - Only "Watch the full build" remains; the sequence labels are gone.
  - The scroll was fixed at four measured causes: a mid-scroll scene build, a repainting drafting sheet, native wheel steps and the sheets' SVG grain.
- **Header:** GitHub and LinkedIn link to the owner's URLs (C7 closed).
- **Gallery:** it sits on burgundy, with black or porcelain plates and the hint at top right.
- **Chapters:**
  - No Replay entrance.
  - The paper is textured, and the dashed 12-column grid has every block and table column on it.
- **Validation (local; no web CI, B1):**
  - lint and typecheck pass.
  - Full suite with lab, two workers: 412 passed, 1 failed, 9 skipped. The failure is `research-lab.spec.ts:315` (B2), which then passed 3 of 3 alone.
  - Site-only build: 349 passed, 62 failed, 11 skipped. 61 of the failures are `lab-*` specs, which need the lab build. The last is the same B2 test.
  - axe-core 4.14.1: 0 violations on every route, desktop and mobile, and on the settled landing with and without reduced motion. A scroll-through audit catches the destination labels mid-fade (opacity 0.25 to 0.4), which is transitional, not a colour defect.
  - Header and menu links checked on all 15 routes, and a real click opened the GitHub URL.
- **Evidence:** `outputs/generated/m10-visual-refinement/corrections/final/` (47 captures and a phone contact sheet; `wip/` holds superseded intermediate captures).
- **New owner decision:** release-blockers C10 (WCAG 2.2.2: the car's drift has no pause control now that Pause was removed).
- At that point uncommitted and stopped for owner review; since committed and merged (see the block above).

- Branch `feat/m10-visual-refinement`, created from `main` at `901ec03`. (Record of Stages 1 to 10; the work has since been committed and merged into `main`, see the first block. Deployment is not authorised.)
- Plan, decisions (section 3) and stage record: [visual-refinement.md](visual-refinement.md). Stages 1 to 10 are done.
- Validation (local only; no web CI exists, B1):
  - `npm run lint` and `npm run typecheck` pass.
  - The full Playwright suite (production build with lab, two workers): **413 passed, 0 failed, 9 skipped**.
  - Site-only build (as deployed): every production spec passes (154 in the listed four-spec run, 350 tests across all eight production specs). The `lab-*` specs fail there by design because `/lab` is not built.
  - Earlier full runs showed two load-sensitive failures: `research-lab.spec.ts:315` (B2) and `home.spec.ts:24` (a `#m01` hash written under load; passes 4 of 4 alone). Neither recurred in the final run.
- Accessibility: axe-core 4.14.1, WCAG 2.0 and 2.1 A and AA, 0 violations on every route and state, desktop and mobile, after one fix (decision 17). Contrast was computed for the brand pairs (release-blockers B4, C9).
- Evidence (git-ignored, persistent): `outputs/generated/m10-visual-refinement/`
  - `baseline/`: 42 captures of `901ec03`.
  - `after/`: the same 42 captures from the refined production build.
  - `after/compare/`: 42 before and after sheets.
  - `after/interaction/`: landing rest, hover, focus and activation; menu open.
  - `after/axe.json`, `after/perf.json`, `after/perf-home-7.json`.
  - `posters/`: new poster frames, with the originals in `old/`.
- **Owner decisions:** visual-refinement.md section 3, items 1, 8, 9 and 13; the VER and NOR contrast (C9, pre-existing); the drift pause (C10). The LinkedIn URL (C7) was supplied and is closed. A1 (telemetry redistribution) remains a release blocker.
- **Local preview:** from `web/`, run `npm run build`, then `npx next start -p 3000`, and open http://localhost:3000/. Alternatively run `npm run dev` for the development server. Clear the browser's session storage (or use a private window) to see the first-visit intro again.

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
- Accessibility: automated axe checks pass on the gallery and all nine chapters; no screen-reader or manual keyboard audit has been done (see [release-blockers.md](release-blockers.md), B4).
- Load-sensitive tests: `home.spec.ts:115` and `research-lab.spec.ts:315` fail under parallel load and pass alone; the second fails the same way on the committed baseline (see "Whole-site integration" below and release-blockers.md, B2).
- **The full list of what blocks a public release is [release-blockers.md](release-blockers.md).**
- Two M02 figures (`m02a_alignment_diagnostics.png`, `m02b_suzuka_development.png`) stay withheld from the website and retained in the research record, under publication policy v2.0 (corner and zone time allocation: not shown).

## Pending

1. Done: chapters M01 to M09 (M08A is read inside M08). M08A and M10 keep the generic template in `web/app/research/[milestone]/page.tsx`, with wording that says what each is (owner decision C1 in release-blockers.md).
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

## Research Lab completion run (M03 to M09), complete; merged to `main` with the whole-site integration below

Directive "APEX::M10 / RESEARCH_LAB_COMPLETION", 9 December 2026. Implementation authorised; **no commit, push, merge or deployment authorised**. Base `585c52d` (clean). Work is uncommitted in the working tree.

**Baselines before any change:** production build at `585c52d`, deterministic full-page screenshots (reduced motion, entrance spent, fonts loaded) of M01 and M02, desktop 1440×900 and mobile 390×844, in the session scratchpad (`b10/`). Against the committed screenshots: M02 0 px; M01 desktop 7 px inside the numeral antialiasing box, the known noise.

**Shared changes (additive; M01/M02 output unchanged by construction, to be verified by screenshot at closure):**
- `components/m01/intro.ts`: `ChapterSlug` extended to m03 to m09.
- `components/m01/chapter.module.css`: the nine page-level and entrance rules gain `html[data-m03-chapter]` ... `html[data-m09-chapter]` selector alternatives; no declaration changed.
- New `components/lab/`: `data.ts` (quote-aware CSV reader, `check`/`near` drift guards), `Parts.tsx` (gallery plate from `EXHIBITS` with its material, scene head, ledger, published figures, closing scene and provenance, as M02 draws them), `Strips.tsx` (the M02 held-out instrument generalised: one mark per record, keyboard stepping, readout), `figures.ts` (allowlisted figure serving), `lab.module.css` (stone and ivory plates, marks, tables; M01 tokens only). New chapters import the M02 chart sheet for axes and type.
- `app/research/[milestone]/page.tsx`: each full chapter is excluded from `generateStaticParams`.
- Tests: new `tests/research-chapters.spec.ts`, one table-driven contract for M03 to M09 (journey, return link, next handover, values, banned wording, captions, instruments, figures, entrance, reduced motion, phone). Intentional changes: `research-m02.spec.ts` "leaving for M03" now asserts the M03 chapter handover (as `research-m01.spec.ts` did for M02); `smoke.spec.ts` uses a `FULL_CHAPTERS` set for coded headings.

| Chapter | State | Instruments | Sources |
|---|---|---|---|
| M03 | Implemented; targeted run (M02 to M04) 115 passed, 2 skipped, 3 failed, all three since fixed: the values test now scrolls the chapter before reading `innerText` (scroll-revealed sheet notes were hidden), and the M04 phone overflow (below) | Knockout ladder (field size 20/22/24, battles A/B/C; Baku names at 22 only), set-time strip (47 offsets), exploded check sheets | `docs/research/m03/results/*` (7 tables, checked by `components/m03/facts.ts`), report sections 2 to 10, six figures |
| M04 | Implemented; built, phone and desktop overflow clean; spec entry added; next-chapter handover test runs once M05 exists | Corner atlas (Z1 to Z10: observed event brackets of both laps, method D, order marked only where disjoint under all four methods; readout with minimum speeds, gears, resolved orders); exploded method sheets (Baku held-out SD per method) | `docs/research/m04/results/*` (12 tables + provenance, checked by `components/m04/facts.ts`), report sections 2 to 11; figures 01 to 05 and 07. **Figure 06 withheld** (cumulative ΔT and zone allocations, policy v2.0) and served as 404; `zone_deltas.csv` and `zone_delta_summary.csv` never read |
| M05 | Implemented; built, overflow clean at 390 and 1440 | Spread instrument (8 descriptors by 10 zones: each driver's lap range and median, method D, committed verdict and methods count, within-segment deltas); T16 gear and rpm per lap; downstream small multiples (T16, T11–T12, T2); sector strips | `docs/research/m05/results/*` as corrected 26 Nov 2026 (archive never read), checked by `components/m05/facts.ts`; report sections 1 to 7, 13. **Figure 07 withheld** (model zone-time differences); zone-time tables never read; the withdrawn "0.05 expected" never used |
| M06 | Implemented; built; overflow clean at 390 and 1440; `research-chapters` M05 and M06, 42 passed (M06's next-chapter test waits for M07) | Circuit bench (12 circuits: six methods' withheld S1→S2 RMS at the recorded anchors and against an anchor-clock offset of ±65 ms, failures, both-succeed difference, band coverage); K0-against-D dumbbell with the B50 level; failure strip (all laps against both-succeed); per-circuit band coverage; the 1 m ÷ speed scenario as labelled arithmetic | `docs/research/m06/results/cross_circuit/*` (primary, both-succeed, bands, G2, offsets, line-only, LC, Las Vegas manifest; checked by `components/m06/facts.ts`; the superseded run never read), report sections 1, 4, 7, 8, 15, 16. **Figure 11 withheld** (prints a model VER-NOR section-time difference, policy v2.0 section 2) and served as 404; the other 18 shown. Report names Paul Ricard and Albert Park are used for the tables' Le Castellet and Melbourne; the report's +4.9 ms for Marina Bay is the difference of rounded values, the page prints +4.8 from the table |
| M07 | Implemented; built; overflow clean at 390 and 1440; `research-chapters` M06 and M07, 42 passed; with M08, M07's next-chapter test passes | Battle matrix (20 sessions by battles A/B/C, both rule sets: amendment A1 and the original frozen rules; slider with arrow, Home and End keys; readout with laps, margin, status, eligibility, FIA check, set-time offsets, longest gap, context, reasons in words); pipeline schematic; acceptance bars against the 90 % benchmark; Hockenheim reference lengths against the ±2 % tolerance and the published length | `docs/research/m07/results/` (evidence matrices A1 and original, acceptance figures, parity) and `runs/montreal-2024/selected_laps.csv`, checked by `components/m07/facts.ts`; README sections Abstract, Method, Results, Verification. **The three timing figures withheld** (Montréal 2024 A, Shanghai 2024 B, Las Vegas 2026 A: model gap curves between timing lines) and served as 404; 10 shown, served under lower-case run-prefixed names because `proxy.ts` lower-cases every `/research` path. Reason codes are written as words, and an unknown code fails the build. Hockenheim's three battles carry no gap (rejected before measurement); the build allows that only for a reference-length rejection. The README's 22.8-point retrospective difference is 95.5 − 72.7 of rounded rates (22.7 unrounded); the page prints neither |
| M08 (M08A folded in) | Implemented; built; overflow clean at 390 and 1440; `research-chapters` M07 and M08, 42 passed; with M09, M08's next-chapter test passes | Planted-fault grid (4 fault types by 6 sizes, 60 each; four screens as presets; the readout gives all four, so their complementarity shows; arrow, Home and End keys); absorption forest (12 development and 5 prospective sessions, five methods with the leaky control, pooled diamonds, ±0.05 band); M08A claim registry (41 findings by chapter, eligibility filter; the two zone time allocations identified, never restated); schematic of the two foundations and audits; survey strip; Hockenheim reference table; K0-against-D dumbbell; frozen gate table | `docs/research/m08/results/{position,r0,prospective}/*` and `docs/research/m08a/results/{claims,target_laps}/*`, checked by `components/m08/facts.ts` (shared constants in `kinds.ts` so client code never imports node `fs`); README and report sections on Hockenheim, planted faults, R0, the prospective gates. All 13 figures shown. Session keys are given the report's circuit names (an unknown key fails the build). **Two report wordings corrected against the tables:** the report says D's interval clears ±0.05 at Portimão and Paul Ricard; only Portimão's does (Paul Ricard full pipeline [−0.283, −0.038] excludes zero, not the band), and the page says so. The README's Portimão/Paul Ricard +0.18/−0.15 are the target-only condition; the page uses the full pipeline, +0.17/−0.17. The R0 verdict table's `missing_evidence` is empty on development rows; the build checks instead that the prospective conditions are unmet because COTA is absent. **M07 revised by M08:** the M07 chapter now states M08's diagnosis of Hockenheim (position stream displaced in time, not off-circuit spikes), credited to M08, and its ledger names the reference-robustness gap that M08 closes |
| M09 | Implemented; built; overflow clean at 390 and 1440; `research-chapters` M08 and M09, 44 passed (M08's next-chapter test lands on M09; M09's closing link returns to the Research Lab) | Corner anatomy (Mugello 2020 pole, HAM lap 10 against BOT lap 8, zones Z1 to Z6: every event as its sampling bracket under methods B, C, D and E-path, A filled and B hollow; readout of every A-minus-B comparison with its policy v2.0 level, worded as Figure C words it); repeated-lap cohorts (all 18 battles by session and battle; 13 measures by zone; separation in ink with A circle and B square, overlap blank, too few laps dashed; unsupported cohorts stated, not drawn); six-phase schematic; panel table; alignment outcomes for all 18 battles with each cohort outcome; H1 to H3 with 95 % cluster-bootstrap intervals; the levels table | `docs/research/m09/results/` (acquisition, per-session summary, manifest, phase_pair, phase_laps, cohort_verdicts; hypotheses, h1 and h2 strata, claims), checked by `components/m09/facts.ts`. The deciding-lap level and wording are a line-for-line port of `scripts/m09_figures.py` (`deciding_lap_level`, `deciding_lap_entry`); the build checks Z1's three measured differences, nine within resolution and one exploratory against the README. All 7 figures shown (speeds, gears, event brackets, evidence levels; no time trace), under lower-case served names. Drivers in the cohort grid are told apart by role (A circle, B square), not team colour: 36 drivers in three eras, and the M09 figures' own team colours come from each session's TeamColour field, which the chapter does not re-read; the anatomy pair (both Mercedes) uses the same roles. Gears print without decimals (the figure prints +0.0); a readability change only. The cohort readout's difference is the difference of medians (`median_a − median_b`, verified to 5e-13); the method it is read under is not stated, because it is not recorded. The closing scene returns to `/research` and restates the project's central question (D-009) as the open question |

**Decisions in this run:**
- Team identity colours in M04 onward are `TEAM_COLOURS[2026]` through `plot_variant(h, "#edebe5")`: Mercedes #119780, Ferrari #ed1131 (role A circle, role B square). Measurement scales keep ink.
- Published-figure thumbnails of M03 onward carry `lab.module.css` `.originalFit` (columns held to the grid cell). **Latent M01 defect, not changed:** in the shared rules a tall or near-square figure widens its column (M01 mobile, figure 05: about 220 px in a 165 px column). Fixing it in the shared sheet changed approved M01 pixels, so the fix was scoped to the new chapters; M01 is left for the owner to decide.
- M04 supplemental battle C (yellow-flag context) is cited in the ledger and left in the record, not drawn.
- After each build, M01 and M02 screenshots are diffed against `b10/`: 0 px on all four after M05.
- **`/research/m08a` and `/research/m10` stay on the generic template (owner decision to confirm).** M08A is folded into M08 as a scene with a link to its own record, because `content.ts` records the owner's direction that M08A's record and route are unchanged, and approved tests (`research-lab.spec.ts`, `smoke.spec.ts`) assert that template there. M10 is the website, not a research chapter. This departs from the directive's "no generic fallback" and is listed for the owner.
- Figure routes serve lower-case names: `proxy.ts` lower-cases every `/research` path with a 308, so a mixed-case name would never reach its route.
- **Test change (smoke.spec.ts, pager):** M09 is now a full chapter without the generic pager, so the test no longer clicks Previous on `/research/m09`. It still clicks Next on M08A to reach `/research/m09`, then goes back and clicks M08A's Previous to reach `/research/m08`: both directions stay covered. `FULL_CHAPTERS` gains m09 in the test and in `app/research/[milestone]/page.tsx`.
- Lint found one real defect, fixed: M08's link to `/research/m08a` was a plain `<a>`; it is `next/link` now.
- **Chapter titles follow the gallery plate (owner decision to confirm).** From M06 the approved gallery (`components/research-lab/content.ts`) titles are shorter than the milestone register's (`lib/milestones.ts`): Registration accuracy, Integrated backend research, Timing integrity and evidence, Advanced corner analysis. Each chapter's h1 repeats the plate the visitor opened. **Test change (smoke.spec.ts, routes):** full chapters' h1 is now asserted against the gallery title (still an exact match); for M01 to M05 the two sources are identical, so their assertions are unchanged.
- Full production suite, first run on this code: 393 passed, 9 skipped, 10 failed. Eight were the h1 titles above. Two were load-dependent and pass in isolation (4 of 4): `home.spec.ts:24` (the gallery writes `#m01` about 380 ms after a settled plate once the page counts as interacted, and the URL check ran after that; gallery code unchanged on this branch) and `lab-car.spec.ts:54` (connection reset while fetching scripts).

**Integration pass (9 December 2026, final code, site-only production build on port 3200 unless stated):**
- **M01 and M02 preservation, no unexplained difference.** The final full-page captures first showed non-zero differences against `b10/`, which were traced as follows.
  - M01 mobile (39,809 px) was a capture race: gallery thumbnails not yet decoded. On re-capture: 0 px.
  - M01 desktop varies between captures of the same build and server: 60,338 px, then 7 px and 7 px, then 60,336 px. Every difference is at most 18 of 255 levels. Same code, different result, so this is capture nondeterminism.
  - M02 desktop was reproducible at about 15,650 px, at most 50 levels, in the blurred shadows under the method sheets and the antialiased connector dots. To find the cause, the committed baseline (`585c52d`, `git archive` of `web/` and `docs/` into the scratchpad) was built and served beside the current tree:
    - baseline against `b10/`: 0 px;
    - settled DOM: identical (7,606 lines, class hashes normalised);
    - computed styles of every element in the band: identical, as sets;
    - the band captured as a viewport rather than stitched full-page: 0 px with the GPU, 0 px with software rendering;
    - the whole page in 13 viewport tiles: 8 px, all inside the "M02" numeral. The baseline build gives the same 8 px against itself between runs.
  - So the stitched full-page capture rasterises blurred shadows differently once the merged CSS chunk also carries the new chapters' class-scoped rules. Nothing a reader sees changes.
  - The M01 copy of the baseline could not be judged: it renders at 520 px wide, so the copy lacks something from outside `web/` and `docs/`. M01 relies on the repeated-capture evidence above.
- **Accessibility (axe-core 4.14.1, already installed as a transitive dependency, injected; WCAG 2.0 and 2.1 A and AA):** the gallery and all nine chapters, desktop and mobile.
  - One defect found and fixed: M04's zone buttons had `aria-label="Z1, T1"` while the visible text reads "Z1T1" (label-content-name-mismatch, WCAG 2.5.3).
  - The fix follows the approved M01 and M02 presets, which are named by their content: the `aria-label` is removed, and Chrome names the button "Z1 T1" (no visual change; box 44.3 × 47.9 px before and after).
  - A first attempt kept "Z1, T1" with a hidden comma (`srOnly`). Chrome computed "Z1 , T1", because an absolutely positioned child counts as a block, and the M04 instrument test failed to find "Z2, T2". That attempt was replaced.
  - **Test change (`research-chapters.spec.ts`, written in this run):** the M04 instrument selects "Z2 T2" and "Z10 T16"; same buttons, same assertions.
  - M05's zone buttons keep `aria-label="Z1, T1"`: they show only "Z1", which the label contains, so they satisfy 2.5.3.
  - Re-audit: no violations on any route. axe does not cover everything: screen-reader listening and manual keyboard review beyond the specs were not done.
- **Entrance and transitions.** Every chapter M03 to M09 reads `running` at 250 ms, `done` when settled and `off` after reload, on desktop and mobile.
  - Opening a plate from the Research Lab (the deep link centres it; a click opens it) lands on `/research/m05` and `/research/m09` with the right h1.
  - The chapter appears directly, without its entrance, exactly as approved M02 and M03 do from the gallery. The entrance plays on a direct load or through Replay entrance.
  - M08's closing link lands on M09. M09's closing link lands on the Research Lab at its first plate (`#m01`).
- **Page weight (local, uncached).** HTML 35 to 132 kB, JS 207 to 236 kB, CSS 20 to 22 kB. Load in 223 to 378 ms and LCP 208 to 376 ms, both local and unthrottled.
  - Images after a full scroll: M01 1.0 MB, M02 0.7 MB, M03 to M09 1.8 to 4.3 MB. The new chapters serve their published originals the way M01 and M02 do (`next/image`, unoptimised, lazy).
  - The weight follows the number of figures (7 to 13 at 1,950 px). Resized thumbnails would be an owner decision, because they would change the approved M01 and M02 pattern too.
- **Final regression, final code, sequential runs, no overlapping build or server.** CI is **not verified**: nothing was pushed.

| Check | Result |
|---|---|
| `eslint .`, `tsc --noEmit` | exit 0 |
| `npm run test:e2e` (production build, lab included, 412 tests) | **402 passed, 9 skipped, 1 failed** (9.0 min) |
| `APEX_TEST_SITE_ONLY=1`, production specs (`favicon`, `home`, `smoke`, `research-lab`, `research-m01`, `research-m02`, `research-chapters`) | **335 passed, 8 skipped, 1 failed** (7.4 min) |
| axe, final M04 markup | no violations, desktop and mobile |

- **The one failure, in both runs:** `research-lab.spec.ts:315`, "resizing keeps the chapter in view", desktop. After a resize the approved gallery settled on plate 3 instead of 4. Evidence:
  - It passes in isolation, 6 of 6.
  - Under parallel load (the whole `research-lab` spec, `--repeat-each=3`) it fails on this branch.
  - It also fails, the same way and on the same command, on the **committed baseline `585c52d`** built from a clean copy. That run: 104 passed, 1 failed.
  - Reading: load sensitivity in the approved gallery's settle timing, present before this work. The gallery code and this test are unchanged. Not fixed here, because the fix belongs to the gallery or the test, both approved; listed for the owner.
- In the same branch load run, "selecting a neighbour centres it" (`:215`, desktop) also failed once. It did not fail in the baseline's single run, and it passed in both full suites. One run each cannot separate a timing-sensitive test; it is reported, not classified.
- The earlier load-dependent items (`home.spec.ts:24` and `:115`, `lab-car.spec.ts:54`) passed in both final runs.
- **Test changes in this run, all listed above:**
  - `research-m02.spec.ts`: the M03 handover.
  - `smoke.spec.ts`: `FULL_CHAPTERS`, the pager and the routes h1.
  - `research-chapters.spec.ts`: new, including the M04 button names.
  - No test was deleted or weakened.
- Not run: Python `pytest` and `ruff`; no Python file changed.

## Whole-site integration (9 December 2026)

Directive: integrate the completed Research Lab into the whole APEX website, run full-site regression, resolve integration defects without weakening standards, update documentation, then commit, push, open a pull request into `main`, verify CI and merge. **No deployment.**

**Integration defects found and fixed** (all wording or markup; no scientific content and no approved design changed):
1. **Homepage Research Lab card** still said "M01 is open as a full interactive chapter." It now says "All nine chapters are open as full interactive chapters." (`web/app/page.tsx`).
2. **Generic M08A and M10 pages** carried the note "The full interactive chapter ... is in preparation", false for M08A (read inside M08) and for M10 (the website). M08A now says it is presented inside the M08 chapter, with a link; M10 says it is the website and that Trackside is still in development. `BuildNote` gained an optional `tag` (default "In development", so Trackside is unchanged).
3. **Documentation:** `web/README.md` still described Stage 1 with no chapters; it, the root README (one Contents row), `docs/project-state.md`, the roadmap and this file now describe the merged state. [release-blockers.md](release-blockers.md) is new.

**Checked and found consistent, no change needed:** the global header and the Research Lab index (Home, Trackside, Research Lab); the gallery to chapter and chapter to chapter handovers; return links to each chapter's own plate; M08's closing link to M09 and M09's to the Research Lab; Back and Forward across chapter themes; entrances once per session; desktop and phone layouts; no em dashes in public copy.

**New test: `web/tests/site-integration.spec.ts`** (5 tests per viewport, 10 in all). It adds only what the per-chapter specs cannot show:
- the homepage card to the gallery to M01, then each closing link through M09 and back to the Research Lab in one session, then Back twice through history, each page themed for itself;
- the Research Lab index reaches Trackside and Home, and the Trackside header returns to the Lab;
- the homepage card wording; the M08A and M10 notes; the nine plates are M01 to M09.

**Verification on the final code** (sequential runs, no overlapping build or server; local; CI covered below):

| Check | Result |
|---|---|
| `eslint .`, `tsc --noEmit` | exit 0 |
| `ruff check .`, `pytest -q` (the two commands CI runs) | All checks passed; **1102 passed, 3 xfailed**, 136 warnings (12 min 17 s). No Python file changed in this work |
| `npm run test:e2e`, default four workers (lab included, 420 tests) | 408 passed, 9 skipped, **3 failed** (12.0 min): `home.spec.ts:115`, `lab-gallery.spec.ts:120`, `research-chapters.spec.ts:788` (M05 values). Each failure is a timeout. In isolation: `lab-gallery:120` and M03 to M09 `:788` passed 3 of 3 each; `home:115` passed 10 of 10 with one worker and failed 1 of 3 in a three-repeat parallel run |
| `APEX_TEST_SITE_ONLY=1`, production specs, four workers | 343 passed, 8 skipped, **1 failed** (8.5 min): M06 phone width, a `page.goto` timeout; 10 of 10 in isolation |
| `APEX_TEST_SITE_ONLY=1`, the same specs, **two workers** | **344 passed, 8 skipped, 0 failed** (7.2 min) |
| `site-integration.spec.ts` with the index test added | 10 of 10 passed |

**Reading, as a hypothesis not a diagnosis:** a different timing-sensitive test fails in each four-worker run (the earlier final run's one failure was `research-lab.spec.ts:315`), every one passes alone, and the two-worker run is clean. That pattern fits the machine's load, not a defect in the site. `research-lab.spec.ts:315` fails the same way on the committed baseline `585c52d`. Not classified as flaky and not fixed here: those tests and the gallery are approved and unchanged. They are listed in [release-blockers.md](release-blockers.md) (B2).

**State at this checkpoint:** all of M01 to M09 is on `feat/m10-website`, and the same change set is merged to `main` by the pull request that carries this file. Trackside is not built. Nothing is deployed.

**Exact next step:** owner decisions in [release-blockers.md](release-blockers.md), section C, then the sections A and B work before any deployment, starting with A1 (telemetry redistribution and provenance, not verified). No deployment is authorised.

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

## Trackside satellite imagery freeze

See [the satellite checkpoint](trackside-satellite-checkpoint.md) for the frozen implementation, private registry and browser evidence. [Avalon’s Austin geometry handoff](avalon-austin-2018.md) records the remaining upstream defect.

## Trackside weather integration (13 December 2026)

Committed locally on `feat/trackside-backend` (`8b2f459`), cherry-picked onto `feat/trackside-frontend` (`b7a0d77`), and completed with the frontend Conditions tab and checkpoint commit on `feat/trackside-frontend` (preserving all prior committed and uncommitted work; no push, merge, or deployment). See [Weather integration checkpoint](trackside-exploratory-correction.md#weather-integration-checkpoint-13-december-2026).

## Cinematic landing page integration (14 December 2026)

Integrated the approved Blender production assets from `Website Assets` (`manifest.json` v1.0.0, 515 files, 69.05 MB) into `web/public/assets/` on `feat/trackside-frontend`:
- **Cinematic car (`HomeHero.tsx`, `assetManifest.ts`, `frameSequence.ts`, `home.module.css`):** 2.25 s technical blueprint opening `<video>` (desktop 1080p / mobile 720p, WebM + MP4) with zero-flash handoff to the 154-frame scroll-controlled WebP `<canvas>` sequence, progressive priority loader with bounded `ImageBitmap` cache (32 desktop / 22 mobile frames, `ImageBitmap.close()` eviction) and strided keyframe preloading, reversible scroll control, "Watch the full build" retained, `hero-final` reduced-motion fallback, and `mix-blend-mode: lighten` compositing over `#0B0B0B` grain.
- **Metallic flags & Trackside transition (`MetallicFlagsObject.tsx`, `Destinations.tsx`, `TracksideTransition.tsx`, `Entrance.tsx`, `layout.tsx`):** Replaced `HungaroringObject` with metallic chequered flags (3.0 s idle loop, 2.042 s hover, VP9 RGBA WebM + H.264 MP4 Safari fallback), universal 85-frame RGBA WebP `<canvas>` transition with route swap at Local Frame 64 inside the verified coverage window (`Frames 56–71`), and GPU-composited APEX logo flight from central landing slot to left-aligned Trackside header slot. Research Lab paper-stack interaction preserved.
- **Performance optimization:** Eliminated per-frame `getBoundingClientRect()` reflows in `drawFrameIndex`, switched the car 2D context to `{ alpha: false, desynchronized: true }`, capped canvas backing buffers at native asset dimensions (`<= 1.25` DPR), and paused off-screen flag videos via `IntersectionObserver`.

## Portfolio imagery decision (14 December 2026)

The owner requested removal of website concept images and captured website imagery from the current repository tree. The design-reference images and stage 2/3 visual evidence are omitted from this portfolio branch; historical text and commit history remain intact. References to their former filenames in earlier checkpoints are historical. Runtime assets and scientific figures are retained.

## Trackside merge checkpoint (14 December 2026)

PR #14 merged into `main` at `174cacd73faf26a5fc10a1fbe4fe5665c5b9fdcb` after successful Python CI. The owner approved the cinematic integration and authorized consolidation, not deployment. The full final browser suite was not repeated after performance changes; the mobile entrance failure remains undiagnosed.
