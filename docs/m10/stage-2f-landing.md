# M10 Stage 2f: landing page completion

Owner direction of 5 December 2026 ("PROJECT APEX | M10 Stage 2F: Landing Page Completion").
This stage completes the landing page begun in [stage-2e-revision.md](stage-2e-revision.md), which
remains the record of the earlier version. After the destination panels, a full-screen research
statement takes over the page while the carbon car stays alive behind it. A drafting sheet
gradually draws itself over the car, and the page ends with a single centred attribution line.

The work is implemented locally on `feat/m10-website`. Nothing is committed, pushed or deployed.
Research Lab and Trackside were not changed beyond the shared footer label rule described below.

![The end of the landing page on desktop: the small APEX mark at the top centre; a drafting sheet with zone numbers 1 to 8 and letters A to E framing the screen; the research statement in large type on the left; the carbon car at rest on the right, overlaid with a thin construction arc, its centre mark and a detail balloon "A"; and the one-line attribution centred at the foot](stage-2-evidence/home2f-statement.jpg)

## Summary

| Request | What changed |
| --- | --- |
| §1 Full-screen research statement | A new full-viewport section follows the panels, with the existing sentence unchanged. It is set in large type (Inter, 26 to 46 px) with the opening clause in warm white and the rest in silver. The car-artwork note sits beneath it |
| §1 Car visible, subdued | The car keeps rendering and drifting behind the statement. A directional veil darkens the reading side. On portrait screens the car lowers beneath the text instead (`STATEMENT_LOWER`) |
| §1 Blueprint paper, drafting geometry | A new `Blueprint` layer contains grid paper, a sheet border with zone references (1 to 8, A to E), centre lines, the APEX corner arc set out from its centre, and a detail balloon. Inside the scene, the floor grid the car was drawn on returns beneath it. Every part of this layer is decorative: no line carries a value or a measurement |
| §1 Scroll-responsive, not abrupt | The camera eases a little further back and above as the statement arrives. The panels hand over, fading to 25 % unless they have focus. The veil and the sheet fade in, the construction lines draw with scroll, the rule extends, and the text rises 3 rem into place. Everything follows scroll position directly: there are no timers, snapping or scroll capture |
| §1 Normal scrolling, keyboard, reduced motion | Native scrolling is unchanged. The statement is a labelled region ("About APEX"). Under reduced motion it resolves by opacity alone, with the sheet already drawn |
| §2 Footer | On `/` the footer is now the single centred line, with no container, border or decoration. It wraps (balanced) on narrow screens. The "Development build, M10 Stage 1" label is gone from `/` and kept on every other route |
| §3 Preserve | The wordmark, reveal, favicon, car geometry, carbon finish, close-up rest, unbranded sidepod, absence of navigation bar and tagline, equal destinations, pacing, and the mark's centre-to-top move are all unchanged. The panel index and kicker labels were removed as part of the clean-up (see Decisions) |
| §5 Reduced-motion logo flake | Root cause found and fixed at the source (see below). The fix does not change any timeouts |
| §5 First-visit LCP | Investigated with genuine paint marks. The metric is not manipulated (see below) |

## The sequence

The sequence runs: opening, logo reveal, engineering to carbon, logo to the top, side close-up,
"Scroll to continue", panels on scroll with the car alive behind them, statement, attribution.
Scroll drives every beat from "Scroll to continue" onwards, so it can be reversed at any point.

![Desktop intro frames from the real-time recording: the APEX mark alone in the centre; the exploded section drawing; the assembly; the carbon car with the mark settled at the top; the side close-up; the resting frame with "Scroll to continue"](stage-2-evidence/home2f-intro-contact-sheet.jpg)

![Desktop states after the intro: rest, half scroll, panels, hand-over, statement entering, end](stage-2-evidence/home2f-desktop-contact-sheet.jpg)

![The hand-over on desktop, captured from the recording: the panels fade under the settled mark while the car turns slightly towards the viewer and the statement rises from below](stage-2-evidence/home2f-handover.jpg)

Phone (390 x 844, emulated):

![Phone states: rest with "Scroll to continue" and the three controls; half scroll; the Trackside panel; the Research Lab panel passing under the mark; the statement entering over the lowered car; the end with the attribution line](stage-2-evidence/home2f-mobile-contact-sheet.jpg)

Tablet portrait (834 x 1194) and small landscape (1024 x 768):

![Tablet portrait states](stage-2-evidence/home2f-tablet-contact-sheet.jpg)

![Landscape tablet states](stage-2-evidence/home2f-landscape-contact-sheet.jpg)

Single frames: [rest](stage-2-evidence/home2f-rest.jpg),
[destinations](stage-2-evidence/home2f-destinations.jpg),
[statement entering](stage-2-evidence/home2f-statement-entering.jpg),
[phone hand-over](stage-2-evidence/home2f-mobile-handover.jpg),
[phone end](stage-2-evidence/home2f-mobile-statement.jpg),
[tablet end](stage-2-evidence/home2f-tablet-statement.jpg),
[phone intro](stage-2-evidence/home2f-mobile-intro-contact-sheet.jpg).

**Recordings.** Two real-time screen recordings cover the whole page, from a cold load through
the intro and a visitor-paced scroll to the end. Both were made on the final production build,
from the compositor's own frames, so any stall appears as it happened:
- `outputs/generated/m10/home2f/video/home2f-desktop.webm` (1440 x 900, 40.5 s);
- `outputs/generated/m10/home2f/video/home2f-mobile.webm` (390 x 844, 38.7 s).

They are 41 MB and 21 MB, so they stay in the git-ignored scratch area and are not committed.
Recording adds load: the mark held for 4.0 to 4.1 s in these runs, against 0.9 to 2.4 s without
recording (see Performance).

### Mark and panels on narrow screens

The pinned hero is a stacking context because it is `position: sticky`. On a phone, the panels
scrolling over it therefore covered the settled mark. The mark now lives in its own zero-height
sticky layer above the hero (`.markLayer`, z-index 2). A soft graphite band beneath it fades in
with scroll, so text passing under the mark is dimmed rather than colliding with it. The intro
still centres the mark, and the 2e mark, focus and failsafe tests pass unchanged.

## Root causes found

1. **The intermittent reduced-motion logo test.** The old global reduced-motion rule set
   every transition to 1 ms rather than off. `transition-property` defaults to `all`, so each
   inline style change the reveal wrote became a 1 ms transition, which could still show the old
   opacity for one frame. Under load, the test sampled that frame. Transitions are now off
   (0 s) under reduced motion. The one designed reduced-motion fade (the panels) opts in with
   `data-rm-fade` and animates opacity only. The test passed 80 of 80 repeats, and no timeout
   was changed.
2. **Back navigation replayed the intro.** Next's client navigation keeps routes hidden in
   React `<Activity>`: effects are torn down and re-run, but refs and the DOM persist. As a
   result, the homepage came back still in "play" mode. The homepage now notes that it
   returned, reads the session flag again, and resets its intro attribute in cleanup, so Back
   and Forward always land settled. The scene disposed the car on every hide. Disposal now runs
   only on real removal (`useInsertionEffect` cleanup), so a return is instant.
3. **Input-to-paint latency on Skip.** Skipping mounted the scene in the same update, which made
   the browser present the frame late. The scene gate now opens one frame after the skip paints,
   and the poster is decoded up front. Warm skip latency fell from 300 to 390 ms to 80 to 120 ms.
4. **WebGL context loss after the car settled** left a blank stage. The poster now takes
   over at any point (a new test forces a real `WEBGL_lose_context`).
5. **The resting rims** logged a `mergeGeometries` warning on every load because they mixed
   indexed and non-indexed geometry. The rims are now converted to non-indexed geometry first,
   which produces byte-identical output. The console warning is gone.

## Performance

All runs used a production build in Chrome (Windows, D3D11 ANGLE) on this machine. Desktop was
1440 x 900 at DPR 2. Mobile was emulated at 390 x 844, DPR 3, with 4x CPU throttling. Three
conditions were measured:
- **Cold:** a new profile in a running browser.
- **Warm:** the same profile on a later visit.
- **Launch:** a fresh browser process.

| | Desktop launch | Desktop cold | Desktop warm | Mobile 4x cold | Mobile 4x warm |
| --- | --- | --- | --- | --- | --- |
| First contentful paint | 1.0 s | 0.44 to 0.56 s | 0.15 s | | |
| Hold (still mark before the car) | 1.3 to 2.4 s | 1.6 to 2.0 s | 0.85 to 0.91 s | 2.25 s | 1.4 to 1.7 s |
| Reveal frames over 50 ms | 4 to 6 | 8 of about 90 (worst about 400 ms) | 0 to 1 | 6 to 7 | 1 |
| Car, 8.4 s: frame p95 | 17 ms | 17 ms | 17 ms | 17 ms | 17 ms |
| Layout shift (CLS) | 0 | 0 | 0 | 0 | 0 |

The final-build spot check (desktop launch, desktop warm, mobile warm) reproduced these figures.
The raw results are in `outputs/generated/m10/home2f/perf/final-*.jsonl`.

**Cold stalls, cause.** On cold and launch runs, the long reveal frames come from the GPU process
creating Skia Graphite render pipelines on first use (`addRenderPass`). The main thread is idle
during them. The same stalls occur on `/lab/logo`, which has no car. They disappear on warm
profiles. Removing the drop-shadow, the blueprint, the panel art or `will-change` made no
difference in A/B runs. This behaviour belongs to the browser and environment. Page code does
not trigger it.

**Scrolling.**
- **Statement half:** p95 17 ms.
- **First half (car to panels to hand-over):** p95 17 to 33 ms, with 1 to 4 frames over 50 ms
  between 1,125 and 1,425 px of scroll. No script runs in those frames, and A/B tests of the
  candidate layers showed no effect. This remains an open, low-severity item.

**Interaction (Event Timing, the longest event per interaction).**

| | Skip intro | Key press | Destination click |
| --- | --- | --- | --- |
| Desktop cold | 416 ms | 344 ms | 288 ms |
| Desktop warm | 88 ms | 80 ms | 56 ms |
| Mobile 4x cold | not captured | 312 ms | 64 ms |
| Mobile 4x warm | 112 ms | 112 ms | 56 ms |

Input delay stays at or below 30 ms and processing at or below 77 ms. The rest is presentation,
which cold runs extend with the same GPU first-use stalls.

**First-visit LCP.** LCP cannot see the opening:
- the mark is SVG and the car is a WebGL canvas, and neither is LCP-eligible;
- LCP stops at the first input, and programmatic scrolling is not input.

The metric therefore reports small labels:
- **desktop:** "Skip intro" (0.2 to 1.2 s), then the chapter read-out (4 to 6 s), then
  "Watch the full build" (12 to 14 s);
- **phone:** "Skip intro", then "Watch the full build", then the statement.

The genuine paint marks the page records are:
- mark complete at 3.2 to 3.4 s;
- first car frame at 4.0 s (warm) or 4.9 to 5.5 s (cold);
- car at rest at 12.3 to 13.8 s.

I have not added invisible or artificial content to move the number. A repeat visit, which opens
settled, reports about 0.5 s.

## Accessibility and interaction

| Check | Result |
| --- | --- |
| axe-core, desktop, tablet and phone, at rest, at the destinations and at the end | 0 violations. Colour contrast is "incomplete" over WebGL, which axe cannot read, so it was measured from pixels instead |
| Contrast measured from rendered pixels against the 98th-percentile darkest-to-brightest background behind each text | Statement lead: 8.7 or better. Statement rest: 5.3 or better. Car note: 5.4 or better. Attribution: 4.8 or better. Worst cases are on desktop, tablet and phone respectively. All are AA |
| Target size (WCAG 2.5.8) | Smallest landing target 29 px tall (phone panel links, whole card clickable). Controls 36 px (desktop) and 44 px (phone) |
| Keyboard | Skip link first, then the prompt, the panels (each brings itself in at once with its accent edge) and the controls. Focus is never hidden under the mark |
| Screen reader structure | One `h1` (the mark, named APEX). The destinations are a labelled navigation. The statement is a labelled region. Decorative art, the blueprint, the poster and the canvas are hidden. **I did not test with NVDA or VoiceOver; the structure was checked through axe and the accessibility tree** |
| Reduced motion | The page opens settled with no drift and no intro. The statement fades without moving and the sheet is pre-drawn |
| Skip, replay, pause | Tested. Pause stops the light drift, Play resumes it, and Replay restarts the intro |
| Back and forward | The page returns settled with a working scene. Trackside does not keep the homepage hook |
| No WebGL, or context lost | The poster carries the stage before, during and after the intro |
| No JavaScript | The statement, both destinations and the attribution are readable. The statement has its own background |
| Cleanup after leaving `/` | No homepage window listeners remain. The hidden DOM and canvas are kept by Activity, by design, for an instant return |
| Console | Two known warnings remain: three.js's `THREE.Clock` deprecation (from R3F internals) and Next's CSS preload warnings |
| Horizontal overflow, em dashes | None on `/`, `/trackside`, `/research` or `/research/m05` (smoke spec) |

**Devices.** Desktop ran in real Chrome. Tablet and phone sizes are **emulated** viewports in the
same browser. No physical phone or tablet was tested, and all timings come from one machine.

## Verification

| Check | Result |
| --- | --- |
| `tsc --noEmit` | clean |
| `eslint .` | clean |
| Full Playwright suite, production build, desktop and mobile projects, 4 workers | **151 passed, 3 skipped, 0 failed** (final build). The skips are the desktop-only tests on the mobile project |
| Stage 2f homepage tests, repeated | 84 of 84 passed under `--repeat-each` |
| Reduced-motion logo test, repeated | 80 of 80 passed |

New tests (10, so 20 runs across the two projects, in `web/tests/home.spec.ts`):
- the statement fills the screen over the still-living car, and the floor grid returns;
- the attribution is centred, on one line at 1,200 px and wider, at the foot, with no build
  label and no overflow;
- other routes keep their own footer;
- under reduced motion the statement does not move and the sheet is drawn;
- without JavaScript the statement, both destinations and the attribution are readable;
- WebGL context loss after the car settles hands the stage to the poster;
- pause, play, replay and skip;
- back and forward return to a settled homepage and a working destination;
- the server-rendered settled controls never show while the intro plays.

One timeout was investigated and not masked: the context-loss test failed at 6 workers because
the scene took 17 s to become ready under that load. It passed 84 of 84 at the configured 4
workers.

## Design review (§6)

The skills used were Impeccable (design direction and the craft floor), choreograph and Emil
Kowalski's design-engineering review (motion), UI UX Pro Max (pre-delivery checklist) and GSAP
ScrollTrigger (scroll architecture).

| Before | After | Why |
| --- | --- | --- |
| Statement as an ordinary opaque block (2e "about" section) | Full-screen region over the living car; the veil, sheet, rule and text follow scroll | §1; a single connected gesture instead of a cut |
| A global 1 ms reduced-motion transition | 0 s, with an explicit opacity-only opt-in | Reduced motion keeps opacity and removes movement; it also fixes the flake |
| The mark inside the pinned hero (covered by panels on phones) | The mark in its own sticky layer, with a scroll-linked fade band | The brand anchor stays legible without a header bar |
| Panel index and kicker labels | Removed | Fewer competing labels; the panels already name themselves |
| The note in `--text-3` (2.5:1 at worst over the car) | `--text-2`, with a deeper portrait veil | Measured contrast now 5.4:1 or better |

**Scroll architecture.** The page keeps native scroll, a CSS-sticky pin and one passive listener
that writes `--scroll` and `--q`, rather than GSAP ScrollTrigger:
- the pin stays on the compositor, with no spacer or fixed-position swap;
- the mapping is a pure function that is already unit-tested through the camera script;
- there is nothing to `refresh()` when Activity hides and shows the route.

ScrollTrigger would add value for timeline scrubbing with labels. This page does not need that.

**Press feedback.** The panels and controls have hover and focus states (hover is gated behind
`(hover: hover)`) but no separate pressed state. Navigation is immediate, so this is a nit, not a
defect.

### The nine inspiration mappings

| Site | Mapping (inspiration audit) | Status on the landing page |
| --- | --- | --- |
| Prägen Hätlen | Drafting becomes material | In place: the section drawing to carbon, and the drafting sheet returning over the finished car |
| Delta Cafés | Centred mark hands off to the top | In place: the mark reveals in the centre and settles at the top, with no header bar |
| Preymaker | Slow continuous atmosphere | In place: the light drift continues behind the panels and the statement |
| ZRK | Object staged with information | In place in a restrained form: the camera breathes with scroll as the panels and the statement arrive over the car |
| Huyml | Card states (not the landing push) | Panel hover and focus states with accent edges; the rejected landing push is not used |
| Forge Automotive | Landing-to-destination transitions | Not on this page. Destination transitions belong to Stage 3 |
| Arc Marumo | Cards on the corner arc | Previewed only: the Research Lab panel's M01 to M10 arc. The index itself is Stage 3 |
| A24 | Cinematic chapter openings | Stage 3 (research chapters) |
| Heron AI | Blueprints and annotation | Its drafting language informs the statement's sheet. Annotated figures belong to Stage 3 |

## Remaining defects

| Defect | Severity | Notes |
| --- | --- | --- |
| Cold-profile GPU pipeline stalls in the reveal (up to about 400 to 550 ms frames) and slower cold Skip and key responses (310 to 420 ms) | Medium on first visits; environmental | Skia Graphite first-use pipeline creation; absent when warm; not caused by page code in A/B tests |
| First-visit LCP reports late small labels | Low; metric artefact | Explained above; not gamed |
| 1 to 4 frames over 50 ms in the first half of the scroll | Low | No script involved; cause not isolated |
| its-fine's Activity bridge polls `requestAnimationFrame` at 60 per second while the homepage is hidden | Low; third party | Costs a few microseconds per frame on other routes |
| `THREE.Clock` deprecation warning | Low; third party | From R3F internals |
| Next CSS preload warnings | Low; framework | Preloaded CSS for routes not yet visited |
| Physical devices untested | Process | Emulation only |

## Files

New:
- `web/components/home/Blueprint.tsx`: the drafting sheet.
- `web/components/NotOnHome.tsx`: replaces 2e's `HeaderGate.tsx` and now also hides the footer's
  build label on `/`. The 2e record still names `HeaderGate`.
- `docs/m10/stage-2-evidence/home2f-*.jpg` (14 images) and this record.

Changed:
- `web/app/page.tsx`, `web/app/landing.module.css`: the statement section; the panels'
  hand-over; the index and kicker removed; a container query for narrow panels.
- `web/components/home/HomeHero.tsx`, `home.module.css`: statement progress, the mark layer and
  fade band, the veil, the blueprint, back-navigation and context-loss handling, the deferred
  scene gate.
- `web/components/home/HomeScene.tsx`: disposal on real removal only; the context-loss handler.
- `web/lab/transition/homeScript.ts`: the `statement` composition, the camera at the statement,
  the floor grid, the portrait lowering.
- `web/lab/car2026/build.ts`: the rim merge.
- `web/app/globals.css`: reduced motion.
- `web/app/layout.tsx`, `web/components/SiteFooter.tsx`, `SiteFooter.module.css`: the header and
  footer label hidden on `/`; the one-line attribution footer.
- `web/tests/home.spec.ts`: see Verification.
- `docs/m10/stage-2-prototypes.md`: pointer to this record.

Scratch measurement scripts are archived in `outputs/generated/m10/scripts/*-2f.mjs` (git-ignored).
No dependencies were added. The Python research code is untouched.

## Decisions for the owner

1. **Visual approval** of the finished landing page, which is required before Stage 3. In `web/`,
   run `npm run build`, then `npx next start`, and open `/` in a private window to replay the
   intro.
2. **Panel labels.** Confirm that the index and kicker can stay removed. (Stage 2e had added
   them.)
3. **First-visit LCP.** Accept it as the cost of a text-free opening, as recommended, or choose a
   visible mitigation.
4. **Commit.** Stages 2b to 2f are all uncommitted. Approve local commits when ready.
