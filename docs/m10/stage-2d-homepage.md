# M10 Stage 2d: integrated cinematic homepage

Owner direction of 4 December 2026 ("PROJECT APEX | M10: Integrated Cinematic Homepage").
Continues [stage-2c-transition.md](stage-2c-transition.md). The approved logo reveal, the approved
car and the engineering-to-carbon transition now run as one homepage sequence at `/`, ending on
the two destinations. Implemented locally on `feat/m10-website`. Nothing is committed, pushed or
deployed.

*Historical visual evidence (image removed): The sidepod close-up as it plays in real time: the approved APEX lettering on the near sidepod, highlights crossing the carbon, the two destination cards below*

## Summary

| Item | Result |
| --- | --- |
| Sequence | Logo reveal (2.55 s, unchanged), a still hold while the 3D scene prepares, then an 8.8 s car sequence: drawing, assembly, carbon, sidepod close-up, pull back to the destinations |
| Destinations | Server-rendered links, clickable and focusable from the first frame; the intro never blocks them |
| Interaction | Any key, click on the stage, wheel or touch scroll resolves the intro at once; scrolling is never captured; plays once per browser session; Skip, Replay, Pause motion and Watch the full build (the 12 s lab sequence) |
| Reduced motion, no WebGL | Opens settled; without WebGL a poster rendered from the scene's own final frame carries the stage |
| Playback, warm browser | Reveal: 153 frames, none over 17.3 ms. Car: median 16.7 ms, p95 17.1 to 17.5 ms (desktop, DPR 2) |
| Layout shift | 0 in every measured run |
| Tests | 11 homepage tests (22 runs, desktop and mobile; the wheel test is desktop-only); full suite 129 passed, 3 skipped, 0 failed |

## The sequence

Times are seconds from the start of the intro. H is the end of the hold; c is the car clock.

| Time | Beat | What moves | Lead | Relationship |
| --- | --- | --- | --- | --- |
| 0 to 2.55 | A. Logo | The approved corner-to-APEX reveal, large and centred | Mark | Unchanged motion and timing, now shared with `/lab/logo` from one module |
| 2.55 to H | Hold | Nothing: the finished mark stays centred while the scene mounts and compiles | (still) | Measured 0.8 to 1.0 s desktop, 1.4 s phone emulation, warm browser; after 3.5 s the poster takes over |
| H, c 0 to 0.95 | B. Handoff | The mark settles into the title slot; the tagline follows at c 0.6 | Mark | Starts with the car clock, one gesture |
| c 0 to 1.3 | B. Section drawing | Blueprint grid, reference volumes and the exploded section drawing in plan view | Drawing | Inside an inset drawing-sheet frame |
| c 1.0 to 2.3 | B. Assembly | Components dock, largest structure first; the camera descends | Docking | Overlapping wave, gaps shrinking |
| c 1.9 to 3.7 | B. Carbon | Drawing to primer to carbon, nose to tail, led by the scan plane; studio light rises; the frame opens to full bleed (c 2.4 to 3.7) | Sweep | The frame opens as the carbon arrives |
| c 3.0 to 6.9 | C. Approach | Slow push-in along the near sidepod, no cut, no zoom jump; the title steps back (c 3.3) | Camera | One continuous orbit-space path, zero velocity at both ends |
| c 3.8 to 7.4 | D. Wordmark | One reflection pass crosses the sidepod and its APEX wordmark | Glint | Never repeated |
| c 6.9 to 8.8 | E. Studio | Pull back to a low front three-quarter frame; the title returns (c 7.0); the destination cards turn from drafted frames to glass (c 7.2) | Camera | Cards arrive as the pull back begins |
| settled | Idle | Slow light drift (24 s cycle, 30 fps cap); hovering or focusing a card tints the car light cyan (Trackside) or amber (Research Lab) | Light | Pauses when hidden, off screen, paused or reduced motion |

<img src="stage-2-evidence/home-contact-sheet.jpg" alt="Eleven frames of the homepage sequence at 1440 by 900: the corner reveal, the finished mark, section drawing, docking, the primer car, the push-in, the sidepod close-up with the APEX wordmark, the pull back and the settled front three-quarter frame with both destination cards">

<img src="stage-2-evidence/home-logo-hold.jpg" width="49%" alt="The finished APEX mark, large and centred, holding while the scene prepares"> <img src="stage-2-evidence/home-carbon-sweep.jpg" width="49%" alt="The assembled car in primer as the carbon sweep begins, inside the inset drawing-sheet frame">

*Historical visual evidence (image removed): The settled homepage: APEX mark and tagline, the carbon car in a low front three-quarter view, Trackside and Research Lab cards below*

<img src="stage-2-evidence/home-mobile-contact-sheet.jpg" alt="The same eleven moments on a 390 px phone">

<img src="stage-2-evidence/home-mobile-closeup.jpg" width="260" alt="Phone: the sidepod close-up with the APEX wordmark"> <img src="stage-2-evidence/home-mobile-settled.jpg" width="260" alt="Phone: the settled homepage">

**Videos (local, git-ignored).** Real-time recordings of the actual page, frames taken from the
browser compositor and encoded in the browser (no ffmpeg):
`outputs/generated/m10/home/home-desktop.webm` (1440 x 900, 15.1 s, 11.9 MB) and
`home-mobile.webm` (390 x 844, 16.1 s, 7.0 MB). They include the hold, as it really happens.

## How the approved work is preserved

- **Logo.** The reveal was moved, not rewritten, into `web/lab/mark/reveal.tsx` (tweens and CSS
  copied verbatim) so the homepage and `/lab/logo` share one source. The lab page renders
  pixel-identically before and after (recapture).
- **Car.** The homepage uses the same rig as `/lab/car-transition`: `buildCar`,
  `createMaterials` and the shared studio. Car geometry, materials and spec files are untouched.
  The lab transition frames are identical after the rig changes.
- **Wordmark.** The sidepod decal is the approved static mark (`ApexMarkStatic`), rasterised from
  its SVG, not set in a font. It is a separate decal mesh projected onto the near sidepod surface
  (a raycast finds the surface and its normal), so it follows the sidepod's curvature and can be
  hidden without touching the car. It appears with the carbon, uses a metallic ink finish lit by
  the studio, and is clipped by the same sweep plane as the carbon.
- **Integrity note.** The page states that the car is illustrative 2026-regulation artwork,
  original to APEX, not a team car and not the car in any study. The chapter read-out shows
  names only; nothing on the stage is a measurement.

## Nine-site mapping

| Site | Homepage role |
| --- | --- |
| Preymaker | Premium automotive camera language for the push-in and close-up; the slow idle light drift |
| Prägen Hätlen | Drawing to primer to carbon, exploded assembly; the mark becoming material on the sidepod |
| ZRK | The object answers information: the chapter read-out runs on the car clock; the car's light answers the focused destination |
| Delta Cafés | Logo-centred intro handing off to the title, then to the header once the hero scrolls away |
| Forge | The inset drawing-sheet frame opening to full bleed as the carbon arrives |
| Huyml | Refined destination cards: drafted hairline frames that become glass, tactile hover and focus; not the push effect |
| Arc Marumo, A24, Heron AI | Kept for their roles elsewhere (Research Lab card arc, chapter openings, figures). The blueprint grid here is carried over from the approved 2c transition |

## Performance

Production build, Chrome on this Windows machine (discrete GPU). Desktop is 1440 x 900 at
DPR 2. Mobile is emulated: 390 x 844 at DPR 3 with 4x CPU throttling. "Cold" is a fresh
browser profile; "warm" is the same profile on a later visit (HTTP and GPU caches populated).

| | Desktop cold | Desktop warm | Mobile 4x cold | Mobile 4x warm |
| --- | --- | --- | --- | --- |
| Largest contentful paint | 1.47 s | 0.17 to 0.23 s | 0.97 to 1.06 s | 0.30 s |
| Reveal frames over 50 ms | 4 (worst 833 ms) | 0 (worst 17.2 to 50 ms) | 4 (worst 367 to 417 ms) | 1 (83 ms, first frame) |
| Hold (still mark) | 1.8 s | 0.8 to 1.0 s | 2.0 to 2.1 s | 1.4 s |
| Car, 8.8 s | p95 33 ms, worst 167 ms | p95 17.1 to 17.5 ms, worst 50 to 100 ms | p95 17 ms, worst 267 ms | p95 17 ms, worst 217 ms |
| Layout shift | 0 | 0 | 0 | 0 |

Scene start-up, all off the reveal: rig data in a Web Worker 0.75 to 1.15 s; scene assembly
75 to 100 ms desktop (330 to 385 ms mobile); environment 0.09 to 0.7 s; shader compilation
0.25 to 0.45 s, in parallel (`KHR_parallel_shader_compile`); warm-up frame 0.08 to 0.25 s, with one
program (the shadow depth pass) compiled in place. The worst car frame falls on its first frame,
while the canvas is still fading in from opacity 0.

**Skip latency.** A key press resolves the intro and paints in 56 to 104 ms on desktop and 80 to
112 ms in mobile emulation (Event Timing API, sampled at nine moments across the reveal and the
hold). That is inside the plan's 150 ms rule at every sample.

**What measurement changed.** The first integrated build blocked the main thread for 2.0 to
2.5 s when the scene started, and stalled the reveal itself. Five causes were found and fixed:

| Cause (evidence) | Fix |
| --- | --- |
| A frame drawn before compilation finished forced a synchronous compile (2.0 to 2.5 s) | Nothing is drawn until `compileAsync` and the warm-up frame finish |
| 13 programs compiled again in the warm-up frame (1.4 to 1.8 s): `compile()` keyed shaders with PCFSoft shadows, which three r187 renders as PCF (program keys diffed) | Declare PCF shadows, the same image; warm-up frame now 0.08 to 0.25 s |
| The WebGL capability probe created a context inside hydration, as the reveal started: 0.65 s waiting on the GPU process (Chrome trace) | A cheap capability check; the real context is created during the hold, and a failure falls back to the poster |
| The scene mounted during the reveal: context and environment in one 0.97 s task | The scene mounts only once the reveal has played; the heavy steps yield between them |
| three.js and the car geometry were in the homepage's initial bundle, through one value import for "Watch the full build" (caught by the existing three.js test) | That sequence now arrives with the lazily loaded scene chunk |

## Verification

| Check | Result |
| --- | --- |
| `tsc --noEmit` | clean |
| `eslint .` | clean (one warning in a scratch script, since removed) |
| Full Playwright suite, production build, desktop and mobile | Final run: 129 passed, 3 skipped, 0 failed. Earlier runs during this work found five failures, all fixed or explained below |
| Homepage and smoke specs, desktop, four repeats | 160 of 160 passed |
| `/lab/logo` before and after the reveal extraction | pixel-identical |
| Posters | Re-rendered from the current final frame (1800 x 1024, 780 x 1048); a repeat render matches exactly |

The homepage tests cover: destinations clickable during the intro, any key, the skip control,
once per session, reduced motion (settled, no drift, no construction lines), wheel scrolling
never blocked, no layout shift, the no-WebGL poster path (the context failure is simulated), the
close-up (decal present, car assembled, camera outside the 950 mm half-width), the settled end
state (approved light and environment, every added layer hidden), the optional full build, and
the header mark hand-off.

Two existing tests were adjusted, and why:
- `lab-car.spec.ts`, "three.js is not shipped to the production pages". The homepage now has an
  approved car scene, so for `/` the test checks the server HTML's scripts, the bundle evaluated
  at hydration, instead of everything loaded later. `/trackside` and `/research` are unchanged.
- `home.spec.ts`, first visit. Under the full parallel suite the production server took 4.8 to
  7.2 s to answer the `/research` payload (trace), past the 5 s default; the URL check now allows
  15 s. The click itself is what the test claims.

## Limitations

- **Cold-browser stalls in the reveal.** On a fresh browser profile, Chrome's GPU process
  compiles raster pipelines (Skia Graphite on Dawn) the first time each paint effect appears;
  the trace shows 175 to 412 ms raster tasks with no page script involved. They delay frames of
  the reveal on that first visit (4 frames over 50 ms, worst 833 ms desktop). A warm browser shows
  none. A real visitor's Chrome usually has many pipelines cached, but not necessarily these. A
  possible mitigation is to paint the reveal's effects once, invisibly, before it starts. That
  touches the reveal's presentation, so I have not tried it without your approval.
- **The hold is new.** The finished mark now holds for 0.8 to 2.1 s before the car appears. That
  is the price of keeping all scene work out of the reveal; it needs your visual judgement.
- **Mobile is emulated.** CPU throttling does not slow the GPU, and real phone GPUs are slower;
  no physical phone was measured. All timings come from one machine.
- **Videos.** The screencast delivers about 35 frames per second, so the videos look slightly
  less smooth than the page; the mobile video is at CSS pixel size. WebM from `MediaRecorder` has
  no duration header, so some players show no scrub bar. Both are local only.
- **Console warnings.** `BufferGeometry.toNonIndexed(): already non-indexed` comes from the
  approved car's `build.ts`; it appears on the lab car pages too and is left alone because that
  file is locked.
- **Intermittent logo test (from 2c).** It did not recur in the runs of this stage; it is still
  undiagnosed.
- **Tooling slip.** I ran `npx prettier` once on a new file. The project has no Prettier; it was
  already in the npx cache from earlier that day, so nothing was downloaded, and the file was
  restored to the project's style by hand.

## Files

New:
- `web/components/home/HomeHero.tsx` (sequence, interaction, fallbacks), `HomeScene.tsx` (WebGL
  scene, start-up order), `home.module.css`, `session.ts`.
- `web/lab/mark/reveal.tsx`, `reveal.module.css`: the approved reveal, shared.
- `web/lab/transition/homeScript.ts` (the 8.8 s sequence and camera), `rig.worker.ts`.
- `web/public/home/poster-wide.webp`, `poster-tall.webp`.
- `web/tests/home.spec.ts`.
- `docs/m10/stage-2-evidence/home-*.jpg` (8 images) and this record.

Changed:
- `web/lab/transition/rig.ts`: data and assembly split (worker), sidepod decal, light mood,
  composition shift, script parameter. Lab behaviour unchanged.
- `web/app/lab/logo/LogoReveal.tsx`, `logo.module.css`: use the shared reveal.
- `web/app/page.tsx`, `landing.module.css`, `layout.tsx`, `web/components/SiteHeader.tsx`,
  `SiteHeader.module.css`: the integrated hero, cards and header hand-off.
- `web/tests/lab-car.spec.ts`: see Verification.
- `docs/m10/stage-2-prototypes.md`: pointer to this record.

## Decisions for the owner

1. **Visual review** of `/`: pacing, the close-up framing, the wordmark finish and the final
   frame. Run `npm run build` and `npx next start` in `web/`; a new browser tab or private window
   replays the intro (once per session), and so does Replay intro.
2. **The hold.** Keep the still beat, or start the car sooner at the cost of dropped frames
   during the reveal?
3. **Cold-browser stalls.** May I try pre-painting the reveal's effects invisibly? It would not
   change the reveal's motion or timing.
4. **Commit.** Approve local commits of Stages 2b, 2c and 2d (separately or together).
5. **Logo test.** The 2c request to diagnose the intermittent reduced-motion test still stands.
