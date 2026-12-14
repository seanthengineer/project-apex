# M10 Stage 2: logo reveal prototype and car rendering feasibility

> Follow-up of 4 December 2026 (logo material, favicon assets, 2026 car feasibility): [stage-2b-refinements.md](stage-2b-refinements.md). The favicon plate concept in section 1 is superseded there.
> Engineering-to-carbon car transition (car design approved 4 December 2026): [stage-2c-transition.md](stage-2c-transition.md).
> Integrated cinematic homepage (logo, condensed build, sidepod close-up, destinations): [stage-2d-homepage.md](stage-2d-homepage.md).
> Homepage revision (full screen, no navigation bar, carbon finish, side close-up rest, destinations on scroll): [stage-2e-revision.md](stage-2e-revision.md).
> Landing page completion (full-screen research statement over the living car, drafting sheet, one-line attribution footer, QA and performance report): [stage-2f-landing.md](stage-2f-landing.md).
> Research Lab Prototype 01 (milestone gallery on the corner arc, `/lab/research-gallery`): [stage-3-prototype-01-gallery.md](stage-3-prototype-01-gallery.md).
> Research Lab Prototype 02 (art direction reset: approved light exhibition gallery of nine research chapters on an invisible arc, centred wordmark, index overlay, `/lab/research-gallery-02`): [stage-3-prototype-02-gallery.md](stage-3-prototype-02-gallery.md).

Status: **prototypes for owner review** (4 December 2026). Nothing here is on the production site. Both prototypes live under `/lab`, which is not linked, is `noindex`, and returns 404 in production builds unless `APEX_LAB=1` is set at build time (the test suite sets it). Uncommitted on `feat/m10-website`.

## Recommendation in one paragraph

Ship the **corner-to-APEX logo reveal** as the first homepage motion once you approve its look. It is pure SVG plus GSAP, costs 32 KB, and holds 60 fps. For the car, use the **hybrid** route: a pre-rendered poster and short video for first paint, with real-time 3D only where interaction earns it, loaded afterwards. Build the car itself as an **original, livery-free 2026-rules model**, checked article by article against FIA Section C. No marketplace model I could verify is both 2026-correct and licensed for this use, and the one free 2026 model found carries real team and sponsor branding.

---

## 1. Logo reveal (`/lab/logo`)

*Historical visual evidence (image removed): Twelve frames of the reveal from 0.10 s to 2.55 s: track edges draw, the racing line runs outside, inside at a late apex and outside again, the line morphs into the arc and the apex marker becomes the amber terminal, letter outlines draw and fill with metal, one glint crosses.*

*Real render of the prototype (production build, Chrome, 1440 px viewport), frames captured by seeking the GSAP timeline. Illustrative artwork; carries no data.*

**Sequence (2.55 s, one GSAP timeline, scrub-safe):**

| Time | Beat |
|---|---|
| 0.00 to 0.40 s | Track edges of one right-hand corner draw in; kerbs appear |
| 0.15 to 1.05 s | Racing line draws: outside, late apex (amber marker), outside |
| 0.95 to 1.65 s | Track fades; the line morphs point by point into the logo arc; the marker becomes the terminal |
| 1.20 to 2.40 s | The mark's own construction lines (cap line, baseline, slant guides, arc circle) show briefly |
| 1.35 to 2.15 s | Letter outlines draw from the A outwards; a slanted wipe fills them with metal |
| 2.05 to 2.55 s | One glint along the 27.5° slant; never repeats |

**Fidelity to the approved logo.** The lettering, arc and terminal are SVG geometry measured from `design-references/m10/04_APEX_Logo_User_Approved.webp`; no raster is embedded.
- The arc is a constant-radius curve (R = 613.6 px), fitted with an RMS error of 0.56 px.
- An ink-mask overlay against the reference gives IoU **0.89** on the letters and **0.66** in the arc band. The arc-band shortfall comes from two features of the reference image that were deliberately not copied: its background construction artwork, and the soft orange bloom at the arc's end.
- Mean letter colour is within about 8 levels per channel of the reference, after one correction. The X had read too warm (R − B was +19 against the reference's +5); it is now +7.

*Historical visual evidence (image removed): Reference logo above, SVG reconstruction below.*
*Historical visual evidence (image removed): Mask overlay at 2x: white is shared ink, red is reference only, cyan is SVG only.*

**Reduced motion.** The prototype honours the system setting, and has a preview checkbox. The finished mark appears with a 0.2 s fade and nothing draws. Escape on the focusable stage skips to the end. If JavaScript fails, a CSS failsafe shows the mark after 2.5 s.

*Historical visual evidence (image removed): Reduced-motion state: the finished mark only.*

**Working sizes and favicon (Concept 02, the A with its arc).** The mark holds up at 48 px. At 28 px (header) the arc thins to a hairline. The favicon needs its plate: without it, the light metal disappears on a light tab. A hand-hinted 16 px variant with a heavier arc is advised when the production icon files are made.

*Historical visual evidence (image removed): Mark at 120, 48 and 28 px.*
*Historical visual evidence (image removed): Favicon at 16, 32, 48 and 64 px on dark and light tabs, with and without the plate.*

**Performance.** Production build, local server, Chrome, desktop 1440 × 900. Each condition was measured in three runs; two runs were excluded because Chrome throttled the unfocused test window to 1 Hz rAF.

| Measure | CPU 1x | CPU 4x throttled |
|---|---|---|
| Frame interval, median | 16.7 ms | 16.7 ms |
| Frame interval, 95th percentile | 17.0 to 17.1 ms | 16.9 to 17.0 ms |
| Worst frame | 33 ms (one frame) | 67 to 83 ms (during page load) |
| Long tasks | none | one of 55 ms, in one of two runs (page load) |
| CLS | 0.0002 | 0.0002 |

JS weight: the `/lab/logo` route adds **one 32.1 KB chunk** (transferred, compressed), which contains GSAP, `@gsap/react` and the prototype. The production landing page still transfers 139.1 KB of JS with no GSAP.

**Defects found and fixed during the build.** Each one is now guarded by a regression test.
1. `pathLength` dashes combined with `vector-effect: non-scaling-stroke` leaked partial strokes in the hidden state. Draw-on paths now use user-space strokes and a `1 3` dash pattern.
2. GSAP's CSS plugin rounds `px` values, so the dash offset snapped from 1 to 0 in one step. Offsets are now tweened as SVG attributes.
3. `seek()` suppresses callbacks, so a morph driven by `onUpdate` went stale when scrubbing. The morph is now a property setter.
4. The lab grid track was stretched by min-content on mobile, causing horizontal overflow. Fixed with `minmax(0, 1fr)`.

## 2. Car rendering feasibility (`/lab/car`)

The subject is a **test article, not a car**: a generic carbon wing element with endplates, built in code from a NACA 6412 section. It answers the delivery question before any car asset exists.

*Historical visual evidence (image removed): Eight frames: drafting lines draw across the span, a cut plane reveals carbon behind them, one light sweep crosses the clear coat.*
*Historical visual evidence (image removed): Final frame of the test article in procedural carbon twill.*

*Real-time WebGL render (three.js r187, React Three Fiber 9.8). The carbon is procedural: 2×2 twill normal and anisotropy maps generated in the browser. Lighting is three.js's procedural RoomEnvironment. No model, texture or HDR file was downloaded or licensed.*

**Measured** on the production build with a local server, at a 1262 × 709 px canvas and DPR 1. The GPU is `ANGLE (AMD Radeon 610M, Direct3D11)`, an entry-level integrated GPU, which makes it a useful low-end reference.

| Mesh density | Triangles | Mesh build | Render, median | Render, 95th percentile | Worst |
|---|---|---|---|---|---|
| Low | 2,232 | 1.4 ms | 4.2 ms | 4.9 ms | 7.6 ms |
| Medium | 30,360 | 13.4 ms | 5.5 ms | 8.7 ms | 14.9 ms |
| High | 305,944 | 125.9 ms | 7.7 ms | 9.1 ms | 11.5 ms |
| Extreme | 1,996,024 | 763 ms | 14.3 ms | 15.8 ms | 16.2 ms |

Render times are GPU-synchronised: `readPixels` after each `render()`, over 90 frames per density.

| Delivery of the same 2.8 s reveal at 1262 × 709 | Size |
|---|---|
| WebP image sequence, 84 frames at 30 fps, q 0.8 | 1,624 KB |
| WebM VP9 from the browser's MediaRecorder | 172 KB |
| Poster frame, WebP q 0.8 | 27 KB |
| Poster frame, JPEG q 0.82 | 39 KB |

| Real-time cost | Value |
|---|---|
| JS on `/lab/car` (transferred) | 385.9 KB, against 139.1 KB on the landing page; three.js plus R3F is one 241.7 KB chunk |
| Navigation to first rendered frame | 1.35 s (local server, cache disabled, no network throttling) |
| Frames drawn during the reveal, then in the next 2 s | 222, then **0** (on-demand loop idles, verified by test) |
| three.js on production pages | none (tested: no script on `/`, `/trackside` or `/research` contains `WebGLRenderer`) |

**Limits of these numbers:**
- The test article is far simpler than a car: one material family, no transparency, no shadows.
- A car-grade glTF adds its own download, which can only be measured with the real asset.
- DPR 1 understates high-density screens, which fill about four times the pixels.
- MediaRecorder's default bitrate is not a production encode; an offline encode would be tuned for size and quality.
- Throttled-network and mobile-GPU timings were not measured.
- One upstream console warning appears (`THREE.Clock` is deprecated, triggered inside R3F with three r187). It is harmless.

## 3. The three delivery approaches compared

| Criterion | 1. Real-time 3D | 2. Pre-rendered sequence or video | 3. Hybrid |
|---|---|---|---|
| Visual quality | Good, capped by the visitor's GPU; no ray-traced shadows or global illumination | Best: offline path tracing, motion blur, identical everywhere | Best for first paint; real-time only where needed |
| Asset requirements | Clean, game-ready model with real UVs, LODs and a WebGL fallback | Any model a renderer can use; render pipeline and storage | Both pipelines |
| Interaction | Free orbit, scroll-linked camera, hover reveals, live lighting | Scrubbing pre-made frames only; every change is a re-render | Scripted hero, plus an interactive inspect view |
| Loading size (measured) | +247 KB JS before any model, plus the model | WebM 172 KB, poster 27 KB; a scrubbable WebP sequence 1.6 MB | Poster or WebM first; 3D chunk deferred |
| Rendering performance (measured) | 2M triangles in 14 ms median on an entry iGPU; idles at 0 fps | Video decode only | As 2 on load; as 1 when opened |
| Accessibility | Needs a text alternative, keyboard control and a reduced-motion final frame (all prototyped) | A still or a paused video is simple | Poster is the accessible default |

## 4. Car asset investigation

**Official 2026 references.**
- [FIA, *A New Era of Competition* (6 June 2024)](https://fia.com/node/51855). It is a pre-ratification announcement, with these figures:
  - maximum wheelbase 3,400 mm (from 3,600), maximum width 1,900 mm (from 2,000);
  - maximum floor width reduced by 150 mm;
  - minimum weight 768 kg (722 kg for car and driver, plus 46 kg estimated tyres);
  - 18-inch wheels retained, front tyres 25 mm narrower and rears 30 mm narrower;
  - front wing 100 mm narrower, with a two-element active flap;
  - three-element active rear wing; lower beam wing removed; simplified endplates;
  - partially flat floor and a lower-powered diffuser;
  - front wheel arches removed, with part of the wheel bodywork mandated;
  - in-washing wheel wake control boards at the front of the sidepods;
  - downforce down 30 %, drag down 55 %;
  - active aero modes named Z-Mode (cornering) and X-Mode (low drag).
- [formula1.com (6 June 2024)](https://www.formula1.com/en/latest/article/fia-unveils-formula-1-regulations-for-2026-and-beyond-featuring-more-agile.75qJiYOHXgeJqsVQtDr2UB) repeats the headline figures. It is the commercial rights holder's text, not the FIA's.
- The binding text is [FIA 2026 F1 Regulations, Section C (Technical), Issue 17, 28 April 2026](https://api.fia.com/system/files/documents/fia_2026_f1_regulations_-_section_c_technical_-_iss_17_-_2026-04-28.pdf), the issue already cited in M05. **Its geometry articles have not yet been read for this work.** Every dimension above must be checked against it before modelling, because the 2024 announcement predates ratification and later amendments.

**Licensed models: what was verified.**
- **Sketchfab, "2026 Audi R26"** (CC Attribution, downloadable, by Dave Love). This was the only free 2026 model found.
  - Its description says it carries the BP and Castrol logos, and it depicts a specific team's car.
  - CC BY 4.0 §2(b)(2), quoted from the legal code: "Patent and trademark rights are not licensed under this Public License."
  - Conclusion: it is unsuitable under the brief, which rules out team liveries, and its geometric accuracy is unverified.
- **Sketchfab Standard and Editorial licences** ([sketchfab.com/licenses](https://sketchfab.com/licenses)).
  - §2.2(h) bars making the material available "in a manner intended to allow or invite a third party to download, extract". A glTF sent to a browser can be downloaded, so real-time web use is doubtful, though offline renders are not affected.
  - Section 4 grants no rights to trademarks or logos.
  - Editorial assets cannot be used for promotion, or to suggest an association with a brand.
- **CGTrader** ([terms](https://www.cgtrader.com/pages/terms-and-conditions)).
  - Its "Incorporated Product" definition requires that the model "cannot be extracted".
  - Only the first half of the terms was read verbatim. The clauses on web and real-time use, redistribution, editorial items and trademarks come from a summary, so they are **unverified**.
  - It lists paid "2026 regulations base car" and "F1 2026" models; neither their accuracy nor their licences were checked.
- **TurboSquid** ([licensing](https://www.turbosquid.com/licensing)): the page refused automated access (HTTP 403), so its terms are **unverified**. Its listings include team-branded 2026 cars and a "livery template".

No asset was downloaded or purchased, and none is claimed to be properly licensed.

**Practical options:**

| Option | Rights | 2026 correctness | Cost and time | Fit |
|---|---|---|---|---|
| A. Original model built from Section C (owner or Claude-assisted Blender work) | Full ownership | Checkable article by article | Free in money; the most time | Best. Livery-free, in APEX's own graphite, navy and amber |
| B. Commissioned original model | Full, by contract | As specified | Paid: needs approval | Best quality if budget allows |
| C. Marketplace "2026 base car" template | Per licence; real-time web use doubtful | Unverified | Paid: needs approval to evaluate | Possible for pre-rendered stills only, after licence review |
| D. Free fan model (e.g. the CC BY R26) | Copyright only; no trademark rights | Unverified; team-specific | Free | Rejected: team livery and team-specific design |

**Recommended route.** Option A or B, delivered as the hybrid:
1. Model and verify against Section C.
2. Render offline to a poster (about 30 KB) and a short hero WebM (hundreds of KB).
3. Optionally add a deferred real-time inspect view later.

Pre-rendering also keeps the source model off visitors' machines, which avoids the extraction problem in marketplace licences. Until a verified car exists, the homepage should lead with the logo reveal and the corner motif rather than a placeholder car.

## 5. Nine-site interactions

Unchanged: all nine remain mandatory, and `docs/m10/inspiration-audit.md` is the implementation reference. This stage implemented none of them on production pages and substituted nothing for them. The two prototypes are building blocks: the timeline-scrubbed SVG reveal, and the on-demand WebGL stage with clipping-plane reveals.

## 6. Verification

- `npm run lint`: clean. `npm run typecheck`: clean.
- `npm run test:e2e`: **82 passed, 2 skipped**. The two skips are the pre-existing desktop-only and keyboard tests on the mobile project. The 26 new tests (13 × 2 viewports), in `web/tests/lab-logo.spec.ts` and `web/tests/lab-car.spec.ts`, cover:
  - the timeline's start and end states;
  - progressive draw-on and morph after seeking (the regressions above);
  - Escape to skip;
  - reduced motion, and the preview toggle;
  - on-demand idling and seeking in 3D;
  - three.js isolation from the production pages, with a positive control;
  - noindex, no em dashes, and no horizontal overflow on `/lab`, `/lab/logo` and `/lab/car`.
- Evidence images: `docs/m10/stage-2-evidence/`. Raw captures and scripts: `outputs/generated/m10/` (git-ignored).

## 7. Files

- **New, logo:** `web/lab/mark/geometry.ts`, `corner.ts`, `ApexMarkStatic.tsx`; `web/app/lab/logo/{page.tsx, LogoReveal.tsx, logo.module.css}`.
- **New, car:** `web/lab/car/{aerofoil.ts, carbon.ts, rig.ts}`; `web/app/lab/car/{page.tsx, CarLab.tsx, CarScene.tsx, car.module.css}`.
- **New, lab shell:** `web/app/lab/{layout.tsx, page.tsx, lab.module.css}`.
- **Tests:** `web/tests/lab-logo.spec.ts`, `web/tests/lab-car.spec.ts`.
- **Changed:**
  - `web/playwright.config.ts`: `APEX_LAB=1` for the test server only;
  - `web/package.json` and `package-lock.json`: gsap, @gsap/react, three, @react-three/fiber, @types/three (approved).
- **Unchanged:** every production page and component, the Python research code, and all research findings.

## 8. Decisions for the owner

1. Approve, or request changes to, the logo reveal's look and timing, and to favicon Concept 02 (and whether to hint a 16 px variant).
2. Approve the hybrid delivery route for the car.
3. Choose the car asset route: A (original, built here), B (commissioned, paid) or C (evaluate paid templates, which needs purchase approval).
4. Approve committing these prototypes to `feat/m10-website` (not yet committed).
