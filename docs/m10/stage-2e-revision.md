# M10 Stage 2e: homepage revision

Owner direction of 5 December 2026 ("PROJECT APEX | M10 Homepage Revision"). Revises
[stage-2d-homepage.md](stage-2d-homepage.md), which stays as the record of the earlier version.
The landing page is now full screen and clean: the approved reveal plays in the centre, the car
builds, the mark rises to the top, and the camera comes to rest on a side close-up of the carbon
car, after the approved reference
([01_Landing_Approved.png](../../design-references/m10/01_Landing_Approved.png)). The two
destinations arrive on scroll over the living car. Implemented locally on `feat/m10-website`.
Nothing is committed, pushed or deployed.

![The resting homepage: the APEX mark small at the top centre, a low side close-up of the carbon car (halo, cockpit, sidepod, engine cover) filling the lower two thirds, "Scroll to continue" at the foot and three quiet text controls at the bottom right](stage-2-evidence/home2e-rest.jpg)

## Summary

| Request | What changed |
| --- | --- |
| Remove the sentence under the logo | Removed |
| Remove the navigation bar from the landing page | The site header is not rendered on `/` (`HeaderGate`); every other page keeps it. The skip link stays |
| Remove the logo from the sidepod | The homepage car is built without the decal (`branding: false`); the rasterised decal step is gone |
| Slow the logo and the car slightly | Reveal at 1/1.18 of its lab speed (2.55 s becomes 3.01 s); car clock at 1/1.2. The choreography inside each is unchanged. The lab pages keep their speeds |
| Carbon fibre across the main shell | New opt-in `carbon` finish for the homepage car: the shell (front wing, nose and monocoque, sidepods, engine cover, airbox) is lacquered twill carbon, not paint. The lab pages keep the approved reference paint |
| Logo settles at the top | After the reveal and hold, the mark rises from the centre to a small slot at the top centre and stays there as the brand anchor (Delta Cafés) |
| Rest on a side close-up, no pull back | The push-in now ends on the close-up; the front three-quarter pull back is removed |
| "Scroll to continue" | Appears once the car is at rest, fades as the visitor scrolls; it is a link to the destinations |
| Cards enter on scroll; car stays alive | The scene is pinned; the panels rise over it as they come into view. The light drift continues and the camera eases slightly back and round with scroll (ZRK) |
| Redesign the cards | Chamfered technical plates with accent brackets and schematic line art; solid, no backdrop blur |
| Accessibility | Reduced motion, no WebGL, skip, interruption and keyboard access preserved and tested |

## The sequence

Wall-clock seconds from the start of the intro, warm browser. H is the end of the hold; c is
the car clock (each car second now takes 1.2 s).

| Time | Beat | What moves |
| --- | --- | --- |
| 0 to 3.01 | Reveal | The approved corner-to-APEX reveal, large and centred, unchanged inside, at 1/1.18 speed |
| 3.01 to H | Hold | The finished mark holds, centred and still, while the scene prepares (0.9 to 1.0 s desktop, 1.5 to 1.7 s phone emulation) |
| H to H+1.25 | Rise | The mark rises to its slot at the top centre as the section drawing opens beneath it |
| H to H+4.4 (c 0 to 3.7) | Build | Blueprint grid, exploded section drawing, docking, drawing to primer to carbon, inside the inset drawing sheet, as in 2d |
| H+3.6 to H+8.4 (c 3.0 to 7.0) | Push-in | One continuous approach along the near flank that comes to rest on the side close-up; one reflection pass crosses the carbon and lands on the approved light |
| rest | Rest | "Scroll to continue" fades up; slow light drift (24 s cycle, pausable) |
| scroll | Destinations | Panels rise over the pinned car, 120 ms apart, their schematics drawing in; the car dims behind a veil and its camera eases 22 % back and slightly round |

From the start of the intro to the resting frame takes 12.1 to 12.3 s on a warm desktop, about
the same as 2d (12.2 s): the slower tempo is paid for by removing the pull back.

![Twelve frames from a real-time recording at 1440 by 900: the corner reveal, the mark forming, the finished mark held in the centre, the mark rising as the section drawing opens, docking, the wireframe car, the primer car with the scan plane, the push-in along the carbon flank and the resting side close-up](stage-2-evidence/home2e-contact-sheet.jpg)

<img src="stage-2-evidence/home2e-scroll-half.jpg" width="49%" alt="Half a screen of scroll: the camera has eased back and round a little and the two panels are rising into the lower edge"> <img src="stage-2-evidence/home2e-destinations.jpg" width="49%" alt="One screen of scroll: the Trackside and Research Lab panels over the dimmed car, the mark still at the top">

<img src="stage-2-evidence/home2e-mobile-rest.jpg" width="260" alt="Phone: the mark at the top, the cockpit, halo and sidepod close-up, the scroll prompt and the controls in a centred row"> <img src="stage-2-evidence/home2e-mobile-destinations.jpg" width="260" alt="Phone: the Trackside panel over the dimmed car">

**Video (local, git-ignored):** `outputs/generated/m10/home2e/home-desktop.webm` (1440 x 900,
real time, compositor frames encoded in the browser).

## The carbon finish

![Detail of the resting frame: the twill weave across the engine cover and sidepod, under a clear lacquer with long highlight lines](stage-2-evidence/home2e-carbon-detail.jpg)

- **Where.** `createMaterials({ finish: "carbon" })` in `web/lab/car2026/materials.ts`. The
  geometry, proportions and material keys are untouched; only the materials behind the keys
  change. The approved paint finish remains the default, so `/lab/car-2026` and
  `/lab/car-transition` render exactly as approved.
- **What.** The `paint` key (the main shell) becomes lacquered carbon: clearcoat 1 over a twill
  weave. The `carbon` and `matte` keys use the same weave with less lacquer. Each carries the
  existing procedural normal and anisotropy maps plus a new weave tone map
  (`twillTone`, `web/lab/car/carbon.ts`): warp tows lighter than weft, darker where each tow
  dives under its neighbour. Under diffuse light the tone map is what lets the weave read at a
  distance, where the normal relief falls below a pixel.
- **Scale.** The shell's UVs are loft arc lengths in metres, so the weave keeps a physical size:
  an 83 mm tile, a 10.4 mm tow. That is a visual choice, coarser than real 3K tow (about 2 mm),
  so the weave resolves at the homepage's distance. A first attempt at 15.6 mm read as a
  pattern rather than a material.
- **Procedural.** Generated in the browser; no downloaded or licensed texture.

## The destination panels

- **Form.** Each panel is a solid dark plate (90 % opaque, no blur) cut at the top left and the
  bottom right, with a hairline edge and accent brackets along the two cuts (reference 01).
  Typography: index and kicker in DIN caps, the title in wide-tracked caps, then a schematic, the
  existing summary and status, and the action.
- **Schematics.** Trackside: two lines through one corner over its kerb, with station ticks.
  Research Lab: the ten chapters M01 to M10 set along the APEX arc. Both are illustrative line
  art. No measured lap, circuit or result is drawn, and they say nothing quantitative.
- **Entrance (Forge).** One entrance per panel: it rises 40 px and resolves as one object while
  its schematic draws; the second panel follows by 120 ms. Panels enter once, as they come into
  view. Without JavaScript they are simply there. Under reduced motion they fade only.
- **Interaction.** The whole plate is the link. On hover the edge takes the accent and the arrow
  leads; the car's light answers in the panel's colour (from 2d). On keyboard focus the plate
  comes in at once and shows a 2 px accent edge.

![Keyboard focus on the Trackside panel: a two-pixel cyan edge around the cut plate, the car behind it lit cyan](stage-2-evidence/home2e-focus.jpg)

**Copy.** I trimmed, not rewrote: each panel keeps its summary, status line and action word for
word. The two bullet points per card and the line icons are gone, and each panel gained an index
and a two-word kicker ("Lap comparison", "Research chapters"). Please confirm the trim.

## Interaction and accessibility

- **No navigation bar on `/`.** The two panels are the navigation; the skip link remains. The
  page has one `h1` (the mark, named APEX).
- **Pinned scene.** The scene is `position: sticky` for the length of the landing content, so
  the panels and the opaque about section scroll over it. Once the about section covers the
  scene, rendering stops.
- **Scroll prompt.** It is a link to `#destinations`, scrolling smoothly unless motion is
  reduced, and it moves focus to the first panel. The prompt and the controls fade as the page
  scrolls. While faded they take no stray clicks, and they come back to full strength if keyboard
  focus reaches them.
- **Controls.** Skip intro during the intro. Afterwards Pause motion, Replay intro and Watch the
  full build, as quiet text buttons at the bottom right (a centred row on phones).
- **Unchanged from 2d.** Once per session; any key, click, wheel or touch resolves the intro;
  scrolling is never captured; reduced motion opens settled with no drift; without WebGL the
  poster carries the stage. The posters were re-rendered from the new resting frame.

## Performance

Production build, Chrome on this Windows machine, with the same conditions as 2d: desktop
1440 x 900 at DPR 2; mobile emulated at 390 x 844, DPR 3, 4x CPU throttling. Cold is a fresh
profile; warm is the same profile on later visits (two runs).

| | Desktop cold | Desktop warm | Mobile 4x cold | Mobile 4x warm |
| --- | --- | --- | --- | --- |
| Reveal frames over 50 ms | 3 (worst 617 ms) | 0 (worst 17.2 ms) | 4 (worst 367 ms) | 1 (67 to 133 ms) |
| Hold (still mark) | 1.4 s | 0.9 to 1.0 s | 2.2 s | 1.5 to 1.7 s |
| Car, 8.4 s | p95 17 ms, 1 frame over 50 ms | p95 17 ms, 0 to 1 over 50 ms | p95 16.9 ms, 2 over 50 ms | p95 16.9 ms, 1 over 50 ms (first frame) |
| Scroll over the pinned scene | | p95 17.0 ms, worst 17.4 ms | | p95 17.1 ms, worst 17.3 ms (DPR 2, no throttle) |
| Layout shift | 0 | 0 | 0 | 0 |
| Largest contentful paint (first visit) | 14.1 s | 12.4 to 12.5 s | 14.4 s | 13.1 to 13.7 s |

The carbon finish adds no measurable frame cost, and the shader programs are the same 13 plus
the one compiled in place.

**Largest contentful paint regressed on first visits, and why.** In 2d it was 0.17 to 0.30 s
(warm), set by the tagline and the cards. Both are now gone from the first screen, as asked.
Nothing else there is eligible: the mark is vector SVG and the car is a WebGL canvas, and LCP
counts neither. The metric therefore reports small UI labels: "Skip intro" (1.0 s), then the
chapter read-out (4.9 s), then a control button when the car comes to rest (about 13 s). A
repeat visit, which opens settled, reports 0.5 s. I have not tried to move the number with
invisible or near-invisible text: that would game the metric rather than change what the
visitor sees. See the decisions below.

## Verification

| Check | Result |
| --- | --- |
| `tsc --noEmit` | clean |
| `eslint .` | clean |
| Full Playwright suite, production build, desktop and mobile | 133 passed, 3 skipped, 0 failed (final run) |
| Homepage and smoke specs, three repeats in parallel | 243 passed, 9 skipped (the desktop-only and wheel tests on mobile), 0 failed |

New and changed tests:
- `home.spec.ts`. The close-up test now checks the resting frame: no decal, the car assembled
  and lit, and the camera on the near flank, within 4.5 m (scaled for portrait) and within
  0.6 rad of side-on. The pull back ended 5.5 m out. New tests:
  - no navigation bar or tagline, and the mark settled at the top centre;
  - the prompt appears only after the intro, scrolls to the destinations, and both panels
    enter, with scroll progress reaching the camera;
  - keyboard focus brings a panel in at once with its accent edge.
- `smoke.spec.ts`. Three landing tests asserted the 2d layout:
  - the panels are now checked one scroll below the car, inside the second viewport;
  - the header test starts on `/research` and confirms `/` has no Primary navigation.
- One failure in the first full run: the prompt test under full-suite load. A click landing
  during the prompt's entrance animation was retried by Playwright with forced scroll
  alignments, which, for an element in a sticky container, scroll the page towards its static
  position. The test now waits for the entrance to finish. It passed 12 of 12 in isolation
  before the change and in every run since.

## Limitations

- **First-visit LCP**, above.
- **The hold remains.** The mark holds 0.9 to 1.7 s (warm) before rising. It is the same
  trade-off as 2d.
- **Cold-browser stalls in the reveal** remain as described in 2d (GPU-process raster
  compiles); unchanged by this revision.
- **The resting frame on wide and tall screens** is authored for 16:10 and adapted:
  - narrower frames back off less at rest than during the build, so the close-up keeps its
    scale;
  - portrait frames centre the cockpit and look slightly more from above;
  - checked at 1440 x 900 and 390 x 844 only.
- **Shadows on the nose.** The soft dark shapes on the nose flank, ahead of the sidepod inlet,
  are shadows of the mirrors and halo from the high key light, not a texture fault (checked at
  three times magnification).
- **Mobile is emulated**; all timings come from one machine.

## Files

New:
- `web/components/HeaderGate.tsx`: no site header on `/`.
- `docs/m10/stage-2-evidence/home2e-*.jpg` (8 images) and this record.

Changed:
- `web/lab/car/carbon.ts`: `twillTone`, the weave tone map.
- `web/lab/car2026/materials.ts`: the opt-in `carbon` finish (the default is unchanged).
- `web/lab/transition/rig.ts`: `assembleRig(data, { finish })`.
- `web/lab/transition/homeScript.ts`: the 7.0 s car clock, `HOME_REST`, scroll breathing,
  portrait rest fit.
- `web/components/home/HomeHero.tsx`, `HomeScene.tsx`, `home.module.css`: pacing, the top
  anchor, the pinned scene, the prompt, panel entrances, no decal.
- `web/app/page.tsx`, `landing.module.css`: the panels and their schematics.
- `web/app/layout.tsx`, `web/components/SiteHeader.module.css`: the header gate; the 2d header
  hand-off rule removed.
- `web/public/home/poster-wide.webp` (1800 x 1125), `poster-tall.webp` (780 x 1688): re-rendered
  from the resting frame.
- `web/tests/home.spec.ts`, `smoke.spec.ts`: see Verification.
- `docs/m10/stage-2-prototypes.md`: pointer to this record.

## Decisions for the owner

1. **Visual review** of `/`. In `web/`, run `npm run build`, then `npx next start`. A private
   window replays the intro, and so does Replay intro. Please look at:
   - the pacing;
   - the resting close-up;
   - the carbon weave's scale and contrast;
   - the panels.
2. **Carbon on the lab pages.** Keep the approved paint finish there as the reference, or
   promote the carbon finish to `/lab/car-2026` and `/lab/car-transition` too?
3. **Panel copy.** Confirm the trim (the bullet points and icons removed, the index and kicker
   added).
4. **First-visit LCP.** Accept it as the cost of a text-free cinematic opening, or choose a
   mitigation that changes what is seen? For example, the scroll prompt or a small line of real
   text could be visible from the first frame.
5. **Commit.** Stages 2b to 2e are all uncommitted; approve local commits when ready.
