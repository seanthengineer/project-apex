# M10 Stage 2c: engineering-to-carbon car transition

Owner direction of 4 December 2026 ("APEX M10 | Car Design Approved"). Continues
[stage-2b-refinements.md](stage-2b-refinements.md). The car's visual design is approved and locked;
this stage builds the transition from technical drawing to finished carbon car as a separate
prototype at `/lab/car-transition`. It is not on the homepage. Nothing is committed, pushed or
deployed.

![Contact sheet: fifteen frames of the 12 second transition, from plan-view reference volumes to the finished carbon car](stage-2-evidence/transition-contact-sheet.jpg)

## Summary

| Item | Result |
| --- | --- |
| Sequence | 12 s, five chapters: reference volumes, section drawing, assembly, material, finish |
| Car | The approved model, materials and studio, unchanged. The final frame is pixel-identical to `/lab/car-2026` (mean and max channel difference 0 at 2060 x 1158) |
| Playback | 60 fps on this machine through the whole sequence: production build, 1440 x 900 at DPR 2, median frame 16.7 ms, p95 17.1 ms |
| Control | Play, pause, replay, scrub, 1x / 0.5x / 0.25x, chapter rail, Escape to skip, Space to play or pause |
| Reduced motion | Opens on the finished car; chapter buttons jump between designed stills |
| Tests | 7 new Playwright tests (14 runs, desktop and mobile); 60 of 60 passed over three repeats |

## How it preserves the approved car

- **Same geometry and materials.** The rig calls `buildCar("corner")` and `createMaterials()`,
  the functions the approved page uses. `build.ts`, `materials.ts` and `spec.ts` are untouched.
- **Shared studio, not a copy.** The approved views, lights, shadow opacity and exposure moved
  from `Car2026Scene.tsx` into `web/lab/car2026/stage.ts`, which both pages import. The approved
  page renders pixel-identically before and after that refactor (difference 0).
- **Split, not rebuilt.** Five parts merge their left and right sides into one mesh (tyres,
  rims, wheel interiors, wake boards, mirrors). For the exploded view they are partitioned into two
  index subsets that share the original vertex buffers, so every triangle is still drawn exactly
  once (29 parts become 34 pieces).
- **Proven at the end.** A test seeks to 12 s and checks the hero camera to 9 decimal places,
  that every added layer is hidden, and that lights, environment and shadow are at their approved
  values. It also checks that the triangle count (169,264), dimensions and envelope checks match
  the approved page.

## The sequence

| Beat (s) | Chapter | What moves | Lead | Relationship |
| --- | --- | --- | --- | --- |
| 0.0 to 0.6 | 01 Reference volumes | Blueprint grid and reference lines fade in | Grid (decoration, fade only) | Together with the opening |
| 0.25 to 2.1 | 01 | FIA reference volumes draw nose to tail (457 edges) | Volumes | Starts as the grid settles |
| 1.0 to 1.6, out 2.7 to 3.3 | 01 | Labels for XF, XR, the 3,400 mm wheelbase and the 950 mm half-width | Support | Arrive once their lines are drawn; leave as the drawing takes over |
| 1.9 to 4.4 | 02 Section drawing | Exploded components draw nose to tail: 94,292 segments, sections every 60 mm plus creases over 40 degrees | Drawing front | Overlaps the end of the volumes |
| 0 to 12 | All | Camera: plan view through a 16 degree lens, descending and widening to the 28 degree hero lens | Carry | One continuous monotone Hermite path, zero velocity at both ends |
| 4.5 to 6.95 | 03 Assembly | Eight groups dock (floor, sidepods, engine cover and tail, front wing, rear wing, wake boards, wheels, halo and details) | Largest structure first | Overlapping wave; the gaps between starts shrink (starts at 0, 0.28, 0.54 ... 1.3 s) |
| as each group docks | 03 | Each envelope check row in the caption changes from "docking" to "0.0 mm over" | Support | Synced to the docking it reports |
| 6.4 to 8.2 | 04 Material | Studio light and environment rise from 0 to the approved values | Support | Rises with the material it lights |
| 6.9 to 8.9 | 04 | Drawing to primer sweep, nose to tail, led by a scan plane | Sweep | Starts as the last group lands |
| 7.7 to 9.9 | 04 | Primer to carbon sweep | Sweep | Overlaps the first, 0.8 s behind |
| 8.2 to 9.4 | 04 | Reference volumes and grid fade; ground shadow fades in | Decoration | Leave once the material has replaced them |
| 9.6 to 11.8 | 05 Finish | One reflection pass: environment rotates from -0.9 rad to 0, never repeated | Glint | While the camera settles |
| 11.2 to 11.9 | 05 | Chapter title card leaves | Decoration | The sequence ends on the bare hero frame |

It follows the approved logo's grammar: lines draw, material wipes in behind them, one glint.
Every channel is a pure function of one clock (`web/lab/transition/timeline.ts`) tweened by a
single GSAP timeline, so scrubbing in either direction lands on the same frame; a test checks
this at three times.

**What doesn't move.** The page header, the caption panel (its text changes per chapter
without animating) and the controls stay still. The chapter rail's progress hairlines are
driven by the clock rather than animated, and the dimension labels only fade, they never slide.

**Feel check (for your review).** Three moments decide whether this reads as one gesture or
a queue. Scrub them at 0.25x:
- 4.4 to 5.0 s, where the drawing finishes and docking begins;
- 6.8 to 7.2 s, where the last group lands as the scan plane appears;
- 9.6 to 10.4 s, where the reflection pass starts.

![Chapter 01: plan view of the FIA reference volumes, wheelbase and half-width dimensions](stage-2-evidence/transition-01-reference.jpg)
![Chapter 02: exploded components drawn as sections and crease lines](stage-2-evidence/transition-02-section-drawing.jpg)
![Chapter 03: components docking into the volumes](stage-2-evidence/transition-03-assembly.jpg)
![Chapter 04: the scan plane leads the drawing-to-primer sweep](stage-2-evidence/transition-04-primer-sweep.jpg)
![Chapter 04: carbon replacing primer, nose to tail](stage-2-evidence/transition-04-carbon-sweep.jpg)
![Chapter 05: final frame, identical to the approved hero view](stage-2-evidence/transition-05-final.jpg)

<img src="stage-2-evidence/transition-mobile.jpg" width="320" alt="The transition page on a 390 px phone: stage, caption and chapter rail stacked">

## Nine-site mapping

This prototype carries the three roles the direction named, plus two that fit naturally. The
other four remain reserved for the homepage build.

| Site | Role | Here |
| --- | --- | --- |
| Prägen Hätlen | Exploded views, drawing-to-material | Exploded components, then drawing to primer to carbon |
| ZRK | Technical moving object synced with information | Envelope checks report in the caption as their components dock |
| Heron AI | Blueprint language | Grid, reference planes, dimension lines, cyan volume outlines |
| A24 | Cinematic chapters | Five numbered chapters, title cards in the frame, chapter rail |
| Delta Cafés | Logo entrance | The car reuses the logo reveal's grammar and easing family |
| Arc Marumo, Preymaker, Forge, Huyml | M01 to M10 progression, ambient hero, transitions, refined cards | Not used here; homepage stage |

## Verification

| Check | Result |
| --- | --- |
| `tsc --noEmit` | clean |
| `eslint .` | clean |
| Full Playwright suite, production build, desktop and mobile | 107 passed, 2 skipped, 1 failed (see Limitations: an intermittent logo test, unrelated) |
| Transition and car specs, three repeats | 60 of 60 passed |
| Approved page before and after the `stage.ts` refactor | pixel difference 0 |
| Transition at 12 s against the approved page | pixel difference 0 (chapter card excluded; it has faded by 11.9 s) |
| Real-time playback, production, DPR 2 | Two runs: 752 and 756 frames, median 16.7 ms, p95 17.1 ms; the first run had one 67 ms frame at 0.13 s, the second none over 21 ms |
| Phone width 390 px | no horizontal overflow |

Two fixes came out of measurement, not guesswork:
- **Shader compilation.** The first run stalled for 833 ms at 7.8 s, where the primer and carbon
  programs first compiled. One hidden warm-up frame with every layer visible now compiles them
  at load.
- **Label paint.** A systematic 70 to 80 ms frame at 1.1 s disappeared when the labels were
  hidden. Each label is now kept painted at 0.001 opacity so its first paint happens early.

## Limitations

- **Load cost.** The page is ready about 3.4 to 3.8 s after navigation in the production build
  on this machine. That covers the car build, the drawing (about 570 ms for 94,292 segments) and
  the shader warm-up. It is fine for a lab page. For the homepage, the drawing should move to a
  Web Worker or be precomputed at build time, behind a pre-rendered poster.
- **Video evidence.** The recording at `outputs/generated/m10/transition/transition.webm`
  (local, git-ignored, 10 MB) is of the canvas only, so it has no labels or title cards. It has no
  duration header, so players will not show a scrub bar; the page's own scrubber is the better
  review tool. Playwright's video recorder needs an ffmpeg download, which I did not install.
- **Primer and glint are presentation.** The section lines and checks are computed from the
  model. The primer stage and the reflection pass are presentation, not a manufacturing or test
  process; the page says so.
- **Intermittent logo test.** `lab-logo.spec.ts`, "reduced motion: finished mark with a fade,
  nothing draws", failed once in the full suite and once in ten isolated repeats; it read the
  corner group's opacity as 1. The logo code is unchanged in this stage and the traces show no
  console or hydration error. Because the logo is locked I have not touched it; diagnosing it
  needs your go-ahead.
- **Measured on one machine.** The timings come from one Windows machine with a discrete GPU.
  Lower-end devices were not measured.

## Files

New:
- `web/lab/car2026/stage.ts`: approved views, lights, shadow, exposure (shared).
- `web/lab/transition/timeline.ts`: the clock, chapters, easing, camera path, docking schedule.
- `web/lab/transition/drawing.ts`: side split, section lines, crease edges, exploded-view rules.
- `web/lab/transition/rig.ts`: three.js rig and `apply(t)`.
- `web/app/lab/car-transition/`: `page.tsx`, `TransitionLab.tsx`, `TransitionScene.tsx`,
  `transition.module.css`.
- `web/tests/lab-car-transition.spec.ts`.
- `docs/m10/stage-2-evidence/transition-*.jpg` (8 images).

Changed:
- `web/app/lab/car-2026/Car2026Scene.tsx`: imports `stage.ts` instead of inline constants
  (pixel-identical).
- `web/app/lab/page.tsx`: index link.
- `docs/m10/stage-2-prototypes.md`: pointer to this record.

## Decisions for the owner

1. **Visual review** of `/lab/car-transition`: pacing (12 s), the primer stage, the scan
   plane, and the reflection pass.
2. **Homepage integration** once approved: autoplay once, or scroll-scrubbed? The timeline is
   ready for either, because it is a pure function of one clock.
3. **Logo test.** May I diagnose the intermittent reduced-motion test? Any fix would touch only
   the test or the timeline's start-up, never the approved animation.
4. **Commit.** Approve a local commit of Stages 2b and 2c together, or separately.
