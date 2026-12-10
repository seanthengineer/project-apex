# M10 Research Lab Prototype 02: art direction reset, the light exhibition gallery

Owner direction of 5 December 2026 ("PROJECT APEX | M10 STAGE 3, Research Lab Prototype 02: Art Direction Reset and Production-Quality Gallery").

This record covers the second Research Lab gallery. It replaces Prototype 01's dark drafting dashboard with a light exhibition:
- ten research plates, M01 to M10, suspended on an invisible arc and carried along it by native scroll;
- M08A folded into M08 (its record and route `/research/m08a` are unchanged);
- the APEX wordmark centred at all times, with no header strip;
- a discreet "Index" control that opens a full-height site index.

**Status**
- Built as a lab prototype at `/lab/research-gallery-02`, on `feat/m10-website`. Prototype 01 stays at `/lab/research-gallery` for comparison, and its record ([stage-3-prototype-01-gallery.md](stage-3-prototype-01-gallery.md)) is unchanged.
- Nothing is committed, pushed or deployed.
- The landing page, Trackside, `/research`, the chapter pages, the M08A record and the Python research code are unchanged.

## Stage 3B: promoted to the production Research Lab (6 December 2026)

Owner direction "M10 Stage 3B: Production Research Lab Integration". The approved gallery is now the production page at `/research`. It replaces the Stage 1 development index, and its appearance, copy, motion and interaction are unchanged.

**What changed**
- **Shared module.** The gallery moved from `web/lab/gallery02/` to `web/components/research-lab/`. `Gallery02.tsx` became `ResearchGallery.tsx` and `gallery02.module.css` became `gallery.module.css`. Paths quoted in the sections below are the original lab paths.
- **Routes.**
  - `/research` renders the gallery without any prototype note and does not need `APEX_LAB`.
  - `/lab/research-gallery-02` renders the same component with its "Prototype 02 · lab only" note, for comparison.
  - The two routes keep separate once-per-session entrance keys (`intro.ts`).
- **Chapter URLs.** Every chapter URL is unchanged: `/research/m01` to `/research/m10`, plus `/research/m08a`, which is reached from M08's caption and from the index.
- **Removed.** The old placeholder (`app/research/research.module.css` and its chapter list) is gone.
- **Geometry export.** `web/scripts/gallery_geometry.py` now writes to the module's new `data/` folder.

**Defects found and fixed during integration** (the gallery's look and approved motion are unaffected)
1. **Back left the paper theme behind.**
   - Cause: with `cacheComponents`, Next keeps a visited page in the DOM, hidden, after Back. The gallery's `:has([data-immersive])` page rules therefore kept the paper background and the hidden header on Trackside.
   - Fix: the page theme now keys off `html[data-research-lab]`. The route's inline script sets it before the first paint, and a layout effect holds it and removes it when the page is hidden or left.
   - The lab prototype had the same latent defect.
2. **An immediate scroll could stop between chapters.**
   - Cause: ScrollTrigger schedules no snap for scrolling in its first half second of start-up. A wheel or swipe straight after a direct load could leave the plates between two chapters until the next scroll.
   - Fix: a guarded fallback settles on the chapter in the direction of travel after 0.45 s of stillness. It never acts while a pointer is down, and does nothing after ScrollTrigger's own snap.
   - Measured on the dev server: without the fallback, a slow nine-notch sweep stopped at 5.99 in one of two runs; with it, both runs ended on whole chapters.

**Verification (6 December 2026)**
- TypeScript and ESLint: clean.
- Playwright: 205 passed, 9 skipped (single-device checks), 0 failed. The gallery suite now runs against `/research` (`tests/research-lab.spec.ts`), with new tests for:
  - homepage to Research Lab with Back and Forward;
  - plate links M01 to M09, no M10 plate, and M08A opened from M08;
  - Back from an opened chapter returning to the same plate, and Forward reopening it;
  - one wheel notch straight after load;
  - the lab prototype and its note;
  - the header and dark theme returning after Back (in `smoke.spec.ts`).
- Production build without `APEX_LAB`:
  - `/`, `/research`, `/research/m01`, `/research/m08a`, `/research/m09` and `/research/m10` return 200;
  - `/lab` and `/lab/research-gallery-02` return 404.
- axe: 0 violations at desktop, M09, laptop, tablet, phone, phone landscape and reduced motion, and with the index open on desktop and phone.
- Horizontal overflow: 0 px at all five sizes.
- Frame timing over three wheel sweeps: p99 17.1 to 17.2 ms, no frame over 25 ms, no long task.
- Entrance: settles in 2.2 s with a largest frame gap of 18.5 ms, and is off on the second load.

The M01 chapter direction is proposed separately: [stage-3b-m01-chapter-proposal.md](stage-3b-m01-chapter-proposal.md).

## Final revision: nine research chapters (approved, 5 December 2026)

The owner approved Prototype 02's design, then asked for editorial corrections only ("PROJECT APEX | M10 Stage 3: Final Research Lab Gallery Revision and GitHub Push"). The design, motion, drawings, wordmark and navigation are unchanged. Everything below this section records the ten-plate version as it was reviewed.

**What changed**
- **Nine chapters, M01 to M09.** M10 (this website) is part of the development roadmap, not a research investigation, so it is no longer in the gallery, its counter ("01 / 09" to "09 / 09"), its progress ticks or the index. Its documentation, its code and its drawing (`art/plates.tsx`) are kept. M08A stays inside M08, with its link to `/research/m08a`.
- **Introduction.** Heading: "Nine chapters exploring the science of Formula 1 qualifying performance." Description: "From telemetry measurement and spatial alignment to corner dynamics, repeatability, timing uncertainty and the interpretation of evidence."
- **Descriptions** are the owner's academic objectives, verbatim (table below). They state what each chapter investigates; results, named drivers and statuses are no longer in the gallery copy.
- **Subject labels instead of status.** Each plate's status ("Complete", "Complete, open limits") and its status glyph are replaced by a short subject label.
- **Titles.** The gallery uses the owner's titles. Four differ from the chapter registry, which is unchanged, so `/research` and the chapter pages keep their own titles:
  - M06 "Registration accuracy";
  - M07 "Integrated backend research";
  - M08 "Timing integrity and evidence";
  - M09 "Advanced corner analysis".
- **Layout.** On phones the heading is set at 0.75 rem in a slightly wider column so it fits beside the centred wordmark in four lines; "Formula 1" never breaks across lines. No other layout or trajectory change was needed for nine plates.

| Chapter | Subject label | Description |
| --- | --- | --- |
| M01 First telemetry comparison | Lap telemetry | Investigating what speed, throttle, braking state and gear telemetry reveal about differences between two qualifying laps. |
| M02 Spatial and timing alignment | Spatial registration | Exploring how separate laps can be aligned to a shared circuit reference, and how registration errors influence measurement accuracy. |
| M03 Decisive qualifying battles | Qualifying boundaries | Identifying the laps that determine pole position and qualifying progression through official classification rules and timing evidence. |
| M04 Two-driver corner atlas | Corner atlas | Examining braking, minimum speed, throttle application and corner-exit behavior using spatially aligned telemetry. |
| M05 Corner dynamics and repeatability | Lap repeatability | Testing whether performance differences persist across repeated qualifying laps and how speed differences develop along subsequent straights. |
| M06 Registration accuracy | Timing uncertainty | Quantifying reconstruction errors across circuits and investigating the uncertainty associated with local timing estimates. |
| M07 Integrated backend research | Integrated analysis | Developing a reproducible framework that connects official qualifying results with multi-season telemetry and corner-level comparisons. |
| M08 Timing integrity and evidence | Measurement integrity | Investigating the reliability of position data, official timing labels and the evidence required to support scientific claims. |
| M09 Advanced corner analysis | Corner dynamics | Examining braking, corner speed, throttle and gear patterns across qualifying battles while evaluating repeatability and measurement uncertainty. |

The findings, limitations and statuses are unchanged in the research reports and chapter pages. The approved drawings still carry their measured content and verdicts (for example M07's 36 of 41 against the 90 % target, and M08's unresolved label question).

| | | |
| --- | --- | --- |
| ![Final gallery, desktop 1440 x 900, M01 centred: the new introduction at top left, the plate labelled Lap telemetry, the approved description beneath, counter 01 / 09](stage-3-evidence/gallery02-final-desktop-m01.jpg) | ![Final index, desktop: Home, Trackside and Research Lab, and nine chapters with M08A inside M08](stage-3-evidence/gallery02-final-desktop-index.jpg) | ![Final gallery, phone 390 x 844, M01 centred: the heading in four lines beside the wordmark, counter 01 / 09](stage-3-evidence/gallery02-final-phone-m01.jpg) |
| Desktop, M01 | Index | Phone, M01 |

**Verification of the final revision** (production build, `APEX_LAB=1`):
- TypeScript and ESLint: clean.
- Playwright, full suite: **196 passed, 8 skipped, 0 failed** (6.9 min). The gallery spec now checks nine plates, no M08A or M10 plate, counter 01 / 09, the new introduction, the nine approved descriptions verbatim, the nine subject labels, and that no progress or verdict status remains in the gallery's text (the SVG drawings are excluded: M07's diagram labels its backend's complete, limited and rejected outcomes).
- axe-core: 0 violations at desktop, laptop 1280 x 720, tablet 834 x 1194, phone 390 x 844, phone landscape 844 x 390, desktop under reduced motion, and with the index open on desktop and phone. No horizontal overflow at any of these sizes. The counter reads 09 / 09 on the last chapter.

![Desktop, 1440 x 900, M08 at rest in the centre: an ivory plate with a dependency drawing (position feed and timing labels into the circuit reference, an amber M08A claim-evidence layer beneath, and an R0 marker reading label question unresolved). M07 and M09 hang either side on the arc, turned away and slightly smaller; further plates fade at the edges. The APEX wordmark sits centred at the top, an Index control at top right, the counter 08 / 10 at bottom left](stage-3-evidence/gallery02-desktop-m08.jpg)

## Summary

| Brief | What was built |
| --- | --- |
| Light architectural environment (2.1) | Warm paper ground `#edebe5` with a faint fractal-noise grain (opacity 0.13), graphite ink `#1d1f22`, amber used only for marks and the active tick. The only geometry is four corner registration crosses and a hairline axis, both near the threshold of visibility |
| Suspended research objects (2.2) | Ten plates of one proportion (100 : 132) in three materials: graphite, ivory and stone. Each has a thin edge slab and a separate floor shadow that widens and lightens as the centred plate lifts. No borders, glass or glow |
| Invisible arc, continuous motion (3.1, 3.2) | One continuous position `p` drives every plate's place on a circle, depth, lean, turn, scale and opacity. A critically damped spring follows the scroll target. Depth is real 3D, so the stacking order never jumps. See [Motion model](#motion-model) |
| Native scroll and every input (3.3) | ScrollTrigger reads native scroll and settles on whole chapters (directional). Wheel, trackpad, touch, arrow keys, Tab, direct selection, deep links and the index all move the same scroll position |
| Entrance once per session (3.4) | The collection comes forward out of depth and sweeps along the arc into place over 2.1 s; the chrome resolves as it lands. Returning visitors and reduced motion get the resting state at once |
| Exactly ten chapters (4) | M01 to M10, counter "01 / 10". M08's description includes the M08A registry, its plate draws M08A as an inner evidence layer, and its caption links to `/research/m08a` |
| Ten drafting illustrations (5) | Ten different drawings, from measured telemetry and position data where it exists and labelled schematic everywhere else. See [The ten plates](#the-ten-plates) |
| Editorial descriptions (6) | One or two sentences per chapter, restating its README. One caption at a time beneath the centred plate, cross-fading in sequence so two never overlap |
| Centred wordmark (7) | The approved mark in the light-tab palette, horizontally centred within 1 px at every chapter, with the index open, and at every size tested |
| Navigation (8) | Top-right "Index" with two unequal rules, which become "Close" and an ×. A paper sheet reveals downwards with Home, Trackside and Research Lab, the ten chapters, and the attribution. Escape closes it and focus returns to the trigger |
| Skills (9) | Impeccable (critique and craft floor), UI UX Pro Max, `emil-design-eng`, `choreograph`, and the GSAP React and ScrollTrigger skills. Taste was not used. Nothing was installed |

## The gallery

Desktop, 1440 x 900 (Chrome, production build):

| | |
| --- | --- |
| ![M01 centred: a graphite plate with Verstappen's and Norris's measured speed traces at Suzuka 2025, throttle, brake and gear strips beneath and the circuit outline at top right. M02 hangs to the right, turned away; M03 beyond it](stage-3-evidence/gallery02-desktop-m01.jpg) | ![M04 centred: a graphite plate drawing the anatomy of a corner in plan and two illustrative speed profiles beneath. M03 to the left, M05 to the right](stage-3-evidence/gallery02-desktop-m04.jpg) |
| M01, first arrival | M04 |
| ![180 ms after one wheel notch from M04: the whole collection has begun to travel towards M05; M04 is still near the centre, slightly lifted and turned, with its caption still showing](stage-3-evidence/gallery02-desktop-between-stops.jpg) | ![M10 centred: a stone plate with an exploded isometric drawing of the website, the data-package layer dashed and marked planned. M09 to the left, nothing beyond to the right](stage-3-evidence/gallery02-desktop-m10.jpg) |
| Travel begins, 180 ms after one wheel notch from M04 | M10, the end of the collection |
| ![The entrance 0.45 s after load: the collection still deep and to the right, M01 small and travelling in along the arc](stage-3-evidence/gallery02-desktop-entrance-0.45s.jpg) | ![The entrance 0.8 s after load: M01 nearly in place, M02 and M03 following along the arc, the caption resolving](stage-3-evidence/gallery02-desktop-entrance-0.8s.jpg) |
| Entrance at 0.45 s (first visit per session) | Entrance at 0.8 s |
| ![The index open: a full-height paper sheet with Home, Trackside and Research Lab set large on the left, the ten chapters in two columns on the right with M08's line Includes M08A, and the centred wordmark and Close control above](stage-3-evidence/gallery02-desktop-index.jpg) | ![Keyboard focus: the centred M03 plate carries a dark outline offset from its face, brought to the centre by Tab](stage-3-evidence/gallery02-desktop-keyboard-focus.jpg) |
| Index open | Keyboard focus |
| ![Reduced motion, M03: the same resting composition, reached without any travel](stage-3-evidence/gallery02-desktop-reduced-motion.jpg) | ![Laptop, 1280 x 720: M05 centred, the plates scaled to the shorter window](stage-3-evidence/gallery02-laptop-m05.jpg) |
| Reduced motion | Laptop, 1280 x 720 |

Motion, from the real-time recording. Input was CDP-synthesised wheel gestures; frames come from a 60 fps screencast. The sheet shows the entrance, the rest on M01, travel between chapters and a settle:

![Twelve frames from the desktop recording: the entrance from depth, the rest on M01, plates travelling along the arc, and the arrival on the next chapter](stage-3-evidence/gallery02-desktop-motion-sheet.jpg)

Tablet and phone (phone emulated, driven by CDP touch events):

| | | | |
| --- | --- | --- | --- |
| ![Tablet, 834 x 1194: M05 centred with its caption beneath; neighbours to either side](stage-3-evidence/gallery02-tablet-m05.jpg) | ![Phone, 390 x 844: M01 centred, a narrower arc, neighbours partly in view at both edges](stage-3-evidence/gallery02-phone-m01.jpg) | ![Phone, M05 centred with its caption beneath](stage-3-evidence/gallery02-phone-m05.jpg) | ![Phone, the index open: Home, Trackside and Research Lab stacked, the chapters beneath](stage-3-evidence/gallery02-phone-index.jpg) |
| Tablet, M05 | Phone, M01 | Phone, M05 | Phone, index |

![Phone landscape, 844 x 390: the arc moves to the left half and the caption sits in the right half, so the two never overlap](stage-3-evidence/gallery02-phone-landscape-m05.jpg)

![Eight frames from the phone recording: entrance, rest, swipe, travel and settle](stage-3-evidence/gallery02-phone-motion-sheet.jpg)

## Side-by-side: Prototype 01, Prototype 02 and the references

![Comparison sheet in three rows. Top: Prototype 01 (dark navy drafting dashboard), Prototype 02 at rest on M01, Prototype 02 with the index open. Middle: the A24 concept site (discs in perspective on light grey), Heron AI (hairline isometric drawings on warm paper; archive capture with the donation banner cropped), Forge Automotive with its navigation open (dark red full-screen overlay). Bottom: Arc Marumo (box cases on a concave arc), Delta Cafés (centred logo), Prototype 02 on M08](stage-3-evidence/gallery02-comparison.jpg)

What the comparison shows:
- **Against Prototype 01:** the whole register has changed, from a dark navy dashboard with a visible drafting grid and a header strip to paper, objects and almost no chrome. The arc is no longer drawn; it is read from the plates' movement.
- **Against A24:** the composition principle matches: isolated objects in perspective, generous space, one caption, a small centred brand. A24's objects are photographic and lit; APEX's are drawn plates, so the page is cooler and less tactile.
- **Against Heron:** the drafting language is close: hairline strokes, small annotations, isometric drawing, warm paper. Heron's type (BT Grotesk, Geist Mono) is more distinctive than the stand-in fonts used here.
- **Against Forge:** the behaviour matches: a label with two unequal rules, a full overlay, links resolving from blur, Close ×, an inert page, Escape. The look does not copy it. Forge floods the screen in dark red with giant type; APEX uses a paper sheet so the index stays part of the exhibition.
- **Against Arc Marumo and Delta:** the concave arc with readable neighbours and the permanently centred mark are both carried over.

## Reference audit: observed versus inferred

Every site below was opened in Chrome through Playwright on 5 December 2026. Captures are in `outputs/generated/m10/gallery02/refs/` (git-ignored).

| Reference | Observed (in the browser) | Inferred or not inspected | Taken | Not taken |
| --- | --- | --- | --- | --- |
| A24 concept (`a24.raviklaassens.com`) | Light grey ground rgb(242,242,242) with grain; large discs in 3D perspective on a rising diagonal; neighbours fully opaque and partly off-screen; small centred logo and navigation; a ruled credits table at top left; one wheel step gives continuous travel and a caption swap | Its easing, and whether it snaps, were not measured | Isolated objects, perspective, negative space, one caption, small centred brand | Discs, photography, its typography and table |
| Heron AI (`heronaiapp.com`) | **The live site returned HTTP 403 behind a Cloudflare check, which was not bypassed.** The Wayback capture 20261026173655 was inspected instead: warm paper about #f2f2f1 with grain; ink #282828; hairlines; small orange accent squares; BT Grotesk uppercase headings, Geist Mono labels; a ruler-tick frame with + registration marks; isometric line icons and stippled building drawings | **No live interaction was inspected.** Scroll and animation behaviour on the archive copy cannot be taken as the live site's | Hairline drafting, annotation style, registration crosses, warm paper | Construction grids, its accent colour, its typefaces |
| Arc Marumo (`arcmarumo.com`) | About 0.6 to 0.9 s per arrow-key step; thick box cases on a concave arc facing the viewer; dimmed but readable neighbours; the centre case lifts; the caption swaps almost at once; controls printed as instructions | The exact curve | Concave arc, lift of the centred object, readable neighbours, printed key hint | Dark ground, its cases |
| Delta Cafés (`deltacafes.com/en`) | Logo fixed at the viewport centre (x 713 of 1440) at every scroll depth from 1,125 to 4,500 px | | A permanently centred mark | Everything else |
| Forge Automotive (`forgeautomotive.co.uk`) | Centred logo, no header strip; top-right "NAVIGATE" with two unequal rules; when open, a full-screen dark red overlay with large chevrons, links resolving from blur over about 1 s, the label becoming "CLOSE ×"; `aria-expanded` true, background `inert`, focus stays on the toggle, Escape closes | Mobile behaviour was not inspected | The trigger idea, the reveal, blur-resolve, Close ×, inert background, Escape | The red flood, chevrons, giant type, its focus handling (APEX moves focus into the sheet) |
| Huyml (`huyml.co`) | Light grey ground; perspective planes on a diagonal path; details blur out and in; a large numeral blur-swaps; a right-hand list re-centres; hover on the centre plane | | The large counter numeral that swaps on change | **Hover and expansion on the plates was not implemented** (see self-critique) |

The other references (Prägen Hütlen, Preymaker, ZRK Technology) keep their established M10 roles; this prototype does not change the nine-site mapping.

## Motion model

All motion comes from one number: the rendered position `p`, in chapter units (0 is M01, 9 is M10).

**Scroll to target.**
- The gallery is a tall track, `100svh + 9 × 58svh`, with a sticky stage.
- A ScrollTrigger maps scroll progress to the target `t = progress × 9`.
- When the hand stops, it settles the page on a whole chapter: `snapTo: 1/9`, duration 0.3 to 0.75 s, delay 0.07 s, `power2.inOut`, directional. One wheel notch therefore moves one plate.
- The wheel and touch are never captured. Scrollbars, Page Down, Home and End behave normally.

**Target to position.**
- `p` follows `t` through a critically damped spring (`smoothDamp`, smoothing time 0.3 s, speed limit 16 chapters per second), run in `gsap.ticker`.
- A spring keeps its velocity when the direction reverses, so reversing mid-travel bends the motion instead of restarting it.
- The ticker does no work while everything is at rest.

**Position to pose.** For each plate `i`, with `d = i − p` and plate width W:
- angle `θ = clamp(d, ±4.4) × step`, with step 0.3 rad (0.235 on phones);
- `x = 4.2 W sin θ` and `y = 4.2 W (1 − cos θ) − 0.035 W × lift`, where `lift = 1 − smoothstep(0, 1, |d|)`;
- depth `z = −0.28 W |d|`;
- lean `rz = 0.28 θ` and turn `ry = −0.85 θ − sway`, where sway follows the measured velocity (clamped);
- `scale = 1 − 0.1 min(|d|, 3)`;
- `opacity = 1 − 0.2 smoothstep(1.25, 2.3, |d|) − 0.8 smoothstep(2.35, 3.6, |d|)`, so the immediate neighbours stay at full opacity and the second neighbours at about 0.8.
- Stacking comes from real depth (`preserve-3d`). No z-index is ever changed.
- The floor shadow is a separate element: it stays on the floor, widening and lightening as the plate lifts.

**Captions.** All ten captions share one grid cell, so nothing moves the layout. Each fades with `1 − smoothstep(0.08, 0.45, |d|)`, so the outgoing caption has gone before the incoming one appears.

**Selection.**
- Arrow keys step one chapter (only while the gallery fills the window and the index is closed).
- Tab focus brings the focused plate to the centre.
- Clicking a plate away from the centre brings it there; clicking the centred plate opens `/research/<slug>`.
- The address follows the chapter (`#m03`, written 380 ms after it settles), and a link with a hash opens on that chapter.
- All of these move the page's scroll position, and the spring carries the plates.

**Entrance (first visit per session).**
- An inline script sets `html[data-g2-intro]` from `sessionStorage` before hydration, so returning visitors never see a first frame of the entrance.
- A GSAP tween takes `intro` from 1 to 0 over 2.1 s (`power4.out`). The plates are drawn at `p − 2.4 × intro`, pushed back by `1.5 W × intro` and fading in over the first half. The collection therefore comes forward out of depth and sweeps along the arc into place.
- The chrome resolves once the plates are halfway home.

**Reduced motion.** There is no entrance. `p` is the nearest whole chapter, so plates change place without travelling, with a short opacity dip. Scroll still settles on chapters, and every key works.

**Resizing.** A resize locks the current chapter until ScrollTrigger has re-measured, then restores it. Desktop to phone landscape to tablet and back keeps the same chapter.

## The ten plates

All ten are original SVG drawn in one language: hairline construction, small DIN annotations, one amber accent per plate. Measured data appears only where the project has it; everything else says "schematic" on the plate itself and in its accessible description.

![The ten plates at 2x: M01 measured speed, throttle, brake and gear traces; M02 offset laps registered to a reference with an uncertainty envelope; M03 the knockout ladder with the three cuts; M04 corner anatomy and two profiles; M05 repeated-lap envelopes with a marked counterexample; M06 twelve circuit outlines in one frame; M07 the backend architecture and the 36 of 41 bar against the 90 percent target; M08 the integrity dependency drawing with the M08A layer; M09 six phases, the evidence gate and the hypothesis record; M10 the exploded website](stage-3-evidence/gallery02-plates.jpg)

| Plate | Material | What it draws | Source |
| --- | --- | --- | --- |
| M01 | graphite | VER lap 16 and NOR lap 14 speed traces at Suzuka 2025 Q, with throttle, brake status and gear strips, the circuit outline and a 1.5 km scale bar | **Measured**: FastF1 cache, 323 samples per lap, each lap on its own distance axis (official gap 0.012 s). Outline from position data |
| M02 | ivory | Two deliberately offset copies of a Suzuka section registered to one reference path by correspondence vectors, with an envelope | Outline measured; **offsets schematic** |
| M03 | stone | Q1 (20), Q2 (15) and Q3 (10) ladders with the A pole, B Q3-cut and C Q2-cut boundaries | **Schematic**; no classification shown; the plate says "cut positions follow each season's rules" |
| M04 | graphite | Corner anatomy in plan (entry, braking, minimum speed, exit, following straight) and two illustrative profiles with onset brackets | **Schematic**; "illustrative profiles, not measured" on the plate |
| M05 | ivory | Two families of repeated-lap profiles with envelopes, overlapping through the corner and separating on the straight, and a counterexample at the minimum ("one lap's gap does not repeat") | **Schematic** of the M05 test |
| M06 | stone | The twelve M06 circuits in one frame of registration crosses; "K0 61.5 ms · D 91.1 ms circuit-weighted RMS"; "Development result · independent validation blocked" | Outlines **measured** (fastest Q lap per session); numbers from `research/m06/README.md` |
| M07 | graphite | Inputs (season and GP, FIA classification, FastF1) through discover, clean, register and corners to a status gate (complete, limited, rejected); a bar at 36 of 41 = 87.8 % against a 90 % target tick, "target not met" | Architecture from `research/m07/README.md`; numbers exact |
| M08 | ivory | Position feed through anchor, kinematic and consensus screens to the circuit reference; timing labels through parser counterfactuals; an R0 marker "label question unresolved"; the M08A layer (41 registered claims, four separate records) | `research/m08/README.md`, `research/m08a/README.md` |
| M09 | graphite | A schematic profile divided into six phases with event brackets; the four evidence levels; "H1 pass, H2 pass, H3 not evaluable; associations, development panel; 6 sessions · 18 battles"; the Mugello outline | Profile **schematic**; record from `research/m09/README.md`; outline measured |
| M10 | stone | Exploded isometric layers: research code and outputs, data packages (dashed, "planned"), Trackside and Research Lab, the browser | `lib/milestones.ts` and the M10 roadmap; "product engineering chapter, not an experiment" |

**Data extraction.** `web/scripts/gallery_geometry.py` reads the local FastF1 cache offline and writes `web/lab/gallery02/data/geometry.json` (55 KB). The drawings are rendered on the server, so the JSON is never sent to the browser.

## Descriptions

Each is one or two sentences and restates its README; the source is noted beside every entry in `web/lab/gallery02/content.ts`.

| ID | Description |
| --- | --- |
| M01 | Verstappen and Norris at Suzuka 2025, 12 ms apart, compared through speed, throttle, brake and gear. The chapter shows why public telemetry alone could not place the gap. |
| M02 | How to put two laps on the same metre of circuit. Alignment methods tested on synthetic known answers and real timing lines, where the simpler method won. |
| M03 | Which laps settled pole and the knockout cuts. Battles found from the official classification, segment by segment, with Baku 2026 as the first case. |
| M04 | Russell's pole lap against Leclerc's, 837 ms apart at Baku, mapped corner by corner from braking to the following straight. Most local timing stays unresolved. |
| M05 | Fifteen Baku laps test which differences persist: 11 of 156 contrasts separate on every lap, and every zone time stays unresolved. |
| M06 | Twelve circuits score how well registration rebuilds official sector times. Candidate K0 cuts the error from 91.1 to 61.5 ms; validation remains blocked. |
| M07 | One backend turns a season and a Grand Prix into its three decisive battles, checked against the FIA classification. 36 of 41 eligible battles complete (87.8%), short of the 90% target. |
| M08 | Can the circuit reference and the official timing labels be trusted? A position-feed fault screen, a frozen test on six unopened circuits and the M08A registry of 41 qualified claims; the label question stays open. |
| M09 | A six-phase corner backend with an evidence gate, run on six sessions and 18 battles. Two pre-registered hypotheses hold as associations; the third is not evaluable. |
| M10 | This website: Trackside lap comparison and the Research Lab, a product engineering chapter rather than an experiment, built so the research can be explored without being overstated. |

M08's caption also carries "Includes M08A, Qualifying every claim by the evidence it depends on", linked to `/research/m08a`.

## Wordmark and navigation

**Wordmark.**
- `ApexMarkInk` reuses the approved letterforms, arc blade and terminal from `lab/mark/geometry.ts` unchanged.
- Only the colours change, following the approved light-tab favicon: letters graded #3c4a56 to #1b252d, the arc #56656f to #d9781a, the terminal #dc7612.
- It is a link home, centred by a three-column grid (`1fr auto 1fr`), so its position does not depend on the content either side. The homepage logo animation is not replayed.

**Index control.**
- A fixed top-right button: "Index" with two unequal rules, which become "Close" and an × (`aria-expanded`, `aria-controls`).
- The sheet is a `role="dialog"` `aria-modal` labelled "Site index". It reveals downwards with a clip-path (520 ms to open, 460 ms to close, drawer curve). Its items resolve from a 4 px blur in a 28 ms stagger after 140 ms.
- **Contents:**
  - Home, Trackside and Research Lab (`aria-current="page"`);
  - the ten chapters (choosing one closes the sheet, centres that plate and focuses it);
  - M08's sub-line to `/research/m08a`;
  - the attribution.
- While open, the gallery, footer and skip link are `inert`. Focus moves to the first link, Tab cycles inside the sheet, and Escape closes it and returns focus to the trigger.

**How this could apply site-wide (not implemented).**
- `IndexMenu` takes its destinations and an optional chapter list as props. A shared version would move to `components/`, read `NAV_ITEMS`, and drop the chapter column outside the Research Lab.
- The centred wordmark plus top-right Index would replace `SiteHeader` on every page except the landing page, which keeps its approved composition.
- Trackside would need a dark variant of the sheet, with its own contrast check.
- This needs separate approval: the homepage, `SiteHeader` and every production route are unchanged.

## Acceptance criteria and rejection conditions

This is my assessment; the owner's visual judgement decides.

| Criterion | Evidence | Assessment |
| --- | --- | --- |
| A. Reference fidelity | Comparison sheet | Composition and drafting language are close to A24 and Heron. Typographic finish and object materiality fall short of both (see self-critique) |
| B. Light environment | Every still | Met |
| C. Suspended motion | Recordings, motion sheets, frame timing | Met: travel is continuous; no frame over 25 ms in 2,357 across three sweeps |
| D. Invisible curve | Every still | Met: no arc is drawn; only four corner crosses and a hairline axis |
| E. Ten chapters | Spec test, stills | Met: ten plates, "01 / 10", no M08A plate, M08A route intact |
| F. Unique artwork | Plate sheet | Met for distinctness. **Annotation legibility at real size is not met on laptop and phone** (see self-critique) |
| G. Centred wordmark | Spec test (< 1 px in three states) | Met |
| H. Premium navigation | Spec tests, index stills | Met in behaviour; the look is the owner's call |
| I. Editorial content | Descriptions table | Met; numbers checked against the READMEs |
| J. Real visual proof | This page | Browser captures, two recordings and measured QA |

**Rejection conditions, checked one by one:**
- not dark, and not a grid;
- no visible guide curve;
- no frame over 25 ms in three sweeps;
- neighbours at full or 0.8 opacity;
- ten different drawings;
- no M08A card and no header strip;
- wordmark centred;
- no glass, and no invented figures.

"Placeholder-like execution" is for the owner to judge.

## Verification

All results are from the final production build (after the late label and landscape fixes listed below), with `APEX_LAB=1`.

**Static checks.** TypeScript (`tsc --noEmit`): clean. ESLint: clean.

**Playwright, full suite:** **194 passed, 8 skipped, 0 failed** (6.8 min; desktop 1440 x 900 and phone 390 x 844 projects). The gallery's own file, `web/tests/lab-gallery-02.spec.ts`, has 14 tests; two are desktop-only and skip on phone. They check:
- ten plates M01 to M10, no M08A plate, counter 01 / 10, each plate's accessible name, caption and drawing description, and the M08A link;
- the wordmark centred within 1 px at rest, at M07 and with the index open; no header and no lab banner;
- no horizontal overflow at three chapters;
- neighbours visible (immediate at > 0.99 opacity, second at > 0.7);
- arrow keys, the live announcement, the counter and the address;
- a `#m06` deep link;
- a neighbour click centring and a centred click opening `/research/m02`;
- Tab focus centring;
- the index: inert page, Escape, focus return, and a chapter link focusing its plate;
- the entrance once per session;
- reduced motion: no intermediate positions;
- resizing keeps the chapter.

**Accessibility (axe-core, loaded from `node_modules`):** 0 violations in all nine states:
- desktop, desktop on M10, desktop with the index open, and desktop under reduced motion;
- laptop 1280 x 720 and tablet 834 x 1194;
- phone 390 x 844, phone with the index open, and phone landscape 844 x 390.

**Frame timing.** Three wheel sweeps through all ten chapters and back, desktop, in a fresh browser context each:

| Run | Frames | p50 | p95 | p99 | Max | Over 25 ms | Long tasks |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 785 | 16.7 ms | 17.1 ms | 17.2 ms | 17.5 ms | 0 | none |
| 2 | 786 | 16.7 ms | 17.1 ms | 17.2 ms | 17.7 ms | 0 | none |
| 3 | 786 | 16.7 ms | 17.1 ms | 17.2 ms | 17.4 ms | 0 | none |

Earlier QA runs on intermediate builds of this prototype were similar, except one run that had a single 33.6 ms frame in 2,337 (one dropped frame, cause not investigated).

**Entrance.** It starts 251 ms after navigation and settles at 2,237 ms. The longest frame gap is 18.4 ms, with no frame over 25 ms. A reload in the same session reports `off` and `intro = 0`.

**Recordings** (`outputs/generated/m10/gallery02/video/`, git-ignored): desktop 1440 x 900, 39.0 s; phone 390 x 844, 31.8 s. Both, and the motion sheets cut from them, were recorded before the late fixes (two label moves on M04 and M07, and the phone-landscape plate type, which the recordings do not show); nothing else differs.

## Problems found and fixed during the build

- **Captions at the top of the stage.** The caption anchor variable sat on the wrong element; it was moved to the stage.
- **Grain too heavy, lean too strong.** Grain reduced to 0.13 opacity on its own layer; lean reduced from 0.5 θ to 0.28 θ.
- **Label collisions on M03, M04 and M07.** DIN's Q also read as 0 at plate size, so Q labels now use the text face.
  - Two late fixes after review at 2x: M07's "status gate, coded reasons" was crossed by its connector, and M04's "Speed along the reference" by the profile.
  - Both labels moved, and the suite, the checks and the QA were re-run afterwards.
- **Plate type clipped in phone landscape** (found in the final evidence review). Plates there are about 165 px wide, and the pixel floors on the plate's type made the context ("BAKU 2026") and status ("COMPLETE, OPEN LIMITS") run past the plate edge.
  - Below 200 px of plate width, those words are now visually hidden but stay in the plate's accessible name; the status glyph remains.
  - Phone portrait (250 px plates) is unaffected. The suite, the checks and the QA were re-run afterwards.
- **M01's Verstappen trace hidden under Norris's.** Drawing order and stroke weights changed.
- **Resize changed chapter.** Landscape landed on M10 and tablet on M04; a resize lock now restores the chapter.
- **Landscape caption over neighbours.** The arc moves to the left half and the plate field is masked.
- **Reduced-motion settling disabled.** A zero snap duration turns snapping off; it is set to 0.1 s.
- **Sub-pixel scroll left the target at 5.9993.** Targets within 0.005 of a whole chapter are rounded.
- **A chapter chosen in the index could not be focused.** Faded plates were `visibility: hidden`; they now only ignore the pointer.
- **axe `label-content-name-mismatch` (serious).** Plates now take their name from their visible text, with the drawing description referenced separately.
- **Two captions visible at once mid-travel.** The fade became sequential.

## Self-critique

**What improved over Prototype 01.**
- The page reads as an exhibition, not a dashboard: a light ground, objects, almost no chrome, no header.
- Motion is one continuous system. Plates travel, lean, turn and lift as one object, with no visible stops between chapters, and reversing mid-travel is smooth.
- Each chapter has its own drawing, and the drawings carry real content: measured traces for M01, real circuit outlines, and exact verdicts for M06 to M09.
- M08A is inside M08 in the description, the drawing and the index, without losing its record or route.

**What still falls short.**
1. **Annotation legibility at real size.** Plate annotations are 6.5 to 8 SVG units. Measured on M01 at rest:

   | Viewport | CSS px per unit | Annotation size |
   | --- | --- | --- |
   | Desktop | 1.10 | 7 to 8 px |
   | Laptop, 1280 x 720 | 0.88 | 6 px |
   | Tablet | 1.27 | 8 to 9 px |
   | Phone | 0.79 | 5 to 5.5 px |
   | Phone landscape | 0.55 | under 4 px |

   Titles, captions and headline numbers are legible everywhere, but the small annotations are not, on laptop and phone. The brief asks for legibility at actual card size, and this is not met. The options are in the decisions below.
2. **Typography.** Barlow and Inter stand in for the approved FF DIN and Suisse, which are not installed. Against A24's and Heron's type, the page looks less finished.
3. **Materiality.** The plates are flat faces with a thin edge slab and a floor shadow. A24's objects are lit, photographic and tactile; these are cooler. A light sweep across the faces, or a stronger edge at steep angles, might help but has not been tried.
4. **Huyml tactile behaviour is missing.** Plates have no hover lift, tilt or expansion, only a pointer cursor and a focus outline. Huyml was in the brief as a secondary reference, and this behaviour was not built.
5. **Chrome.** The lede, the lab note and the key hint are small, but A24 shows less. Some of it could move into the index.
6. **Neighbours on phones** are partly off-screen at both edges. The arc still reads, but less of the collection is visible than on desktop.
7. **Brief softness after a settle.** In one capture, a plate that had grown into the centre was momentarily soft: Chrome was showing lower-resolution tiles while it re-rasterised. Repeat captures of that plate after it settled measured sharpness of 1,011 to 1,048, the same as a plate centred from the start. The effect is transient and was not fixed.
8. **M03's ladder uses the 20-car format.** The plate says the cut positions follow each season's rules, but 2026's 22-car format is not drawn.

## Remaining limitations

| # | Severity | Issue |
| --- | --- | --- |
| 1 | High | Plate annotations below legible size on laptop and phone (self-critique 1) |
| 2 | Medium | Stand-in fonts (Barlow, Inter) instead of FF DIN and Suisse |
| 3 | Medium | No hover or expansion behaviour on the plates (Huyml) |
| 4 | Low | One QA run on an intermediate build had a single 33.6 ms frame; not reproduced on the final build, cause not investigated |
| 5 | Low | The recordings and motion sheets predate the late label moves on M04 and M07 |
| 6 | Low | Cold first load was not measured for this prototype |
| 7 | Info | No physical-device test and no NVDA or VoiceOver session; touch was emulated through CDP |
| 8 | Info | Heron was inspected through the Wayback capture only; its live interactions were not seen |
| 9 | Info | The descriptions live in the prototype (`content.ts`), not the chapter registry, so they could drift from it |
| 10 | Info | A `next start -p 3200` process from earlier work ran throughout and was left alone |

## Files

All uncommitted, on `feat/m10-website`.

**New:**
- `web/app/lab/research-gallery-02/page.tsx`: the route, the once-per-session script and the server-rendered drawings;
- `web/lab/gallery02/Gallery02.tsx`: the stage, motion model, input and announcements;
- `web/lab/gallery02/IndexMenu.tsx`: the index control and sheet;
- `web/lab/gallery02/ApexMarkInk.tsx`: the wordmark in the light palette;
- `web/lab/gallery02/content.ts`: the ten entries, with their sources;
- `web/lab/gallery02/art/common.tsx` and `art/plates.tsx`: drafting primitives and the ten drawings;
- `web/lab/gallery02/gallery02.module.css`;
- `web/lab/gallery02/data/geometry.json` and `web/scripts/gallery_geometry.py`: measured outlines and M01 telemetry from the local FastF1 cache;
- `web/tests/lab-gallery-02.spec.ts`;
- this record and 20 JPGs in `docs/m10/stage-3-evidence/` (`gallery02-*.jpg`).

**Changed:** `web/app/lab/page.tsx` (the index entry "Research Lab gallery, prototype 02") and `docs/m10/stage-2-prototypes.md` (pointer line).

**Unchanged:**
- Prototype 01;
- the landing page and Trackside;
- `SiteHeader`, `/research` and every chapter page;
- `lib/milestones.ts`;
- the M08A record and route;
- the Python research code.

**Raw evidence and scratch scripts** (git-ignored):
- `outputs/generated/m10/gallery02/`: references, QA JSON, PNG stills, plate captures and recordings;
- `outputs/generated/m10/scripts/*-gallery02.mjs`.

## Decisions for the owner

1. **Direction.** Accept the light exhibition (paper, three plate materials, invisible arc, centred mark) as the Research Lab direction, or name what still reads wrong against A24 and Heron.
2. **Annotation size.** Choose one:
   - (a) fewer, larger annotations per plate (about 1.4x, so about 7 px on phones);
   - (b) keep the drawings as they are and open a detail view of the centred plate on selection;
   - (c) accept the small annotations as texture, with the caption carrying the content.
3. **Plate hover.** Add a Huyml-style hover (a slight lift and tilt towards the pointer on the centred plate), or keep plates still under the pointer.
4. **Fonts.** Approve licensing FF DIN and Suisse for the site, or keep the stand-ins for now.
5. **Navigation.** Approve the Index control as the site-wide replacement for `SiteHeader` (landing page excluded), to be built as a separate task.
6. **Placement.** Replace the `/research` index with this gallery, place it above the list, or keep it as a lab study.
7. **Prototype 01.** Keep it at `/lab/research-gallery` for reference, or remove it later.
8. **Commit.** Approve committing Prototype 02 and this record to `feat/m10-website`.
