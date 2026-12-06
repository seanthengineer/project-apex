# M10 Research Lab Prototype 01: milestone gallery on the corner arc

Owner direction of 5 December 2026 ("PROJECT APEX | Research Lab Prototype 01").

This record covers the first full-screen gallery of the eleven research chapters.
- The chapters run M01 to M10, with M08A attached to M08.
- They sit on one large curve in the middle of the screen, and the whole sequence travels along it as the visitor scrolls.
- The chapter at the crest of the curve is the current one. Its short description sits beneath it.

**Status**
- Built as a lab prototype at `/lab/research-gallery`, on `feat/m10-website`.
- Nothing is committed, pushed or deployed.
- `/research`, the chapter pages, M01's content and Trackside are unchanged.

![Desktop, 1440 x 900: M08 at the crest of the arc, upright, with its description beneath it. M07 leans down the arc to the left; M08A, smaller and joined to M08 by an amber bracket, leans to the right, then M09. The counter at top right reads 08 / 11. A chapter ruler runs along the foot of the page](stage-3-evidence/gallery01-desktop-m08.jpg)

## Summary

| Request | What was built |
| --- | --- |
| Full-screen, centred, cinematic | A sticky stage fills the window below the site header. The curve is a circle of radius 1500 px (760 px on phones); its crest sits on the vertical centre line of the page |
| Curve in the middle; cards flow along it and visibly follow it | Each card is pinned to the circle and turned to its own station on it. The whole sequence rotates about the circle's centre, so cards travel along the arc, lean as they leave the crest, and stand upright only at the crest |
| One continuous sequence | Eleven cards on one arc, at equal spacing (M08A at 0.8 of a step). A blade drawn along the arc thickens from M01 to M10 and turns amber over its last fifth, ending in the APEX terminal. A ruler at the foot lists every chapter |
| Arc Marumo reference (curved progression) | Taken: the central path, cards riding it, and a single current card at the crest. Not taken: wheel capture or scroll hijacking, horizontal drag, image cards. See [References](#references) |
| A24 reference (curated sequence, short description beneath) | Taken: restraint, one item in focus at a time, one short description beneath that item, no other copy on the cards. Not taken: its grid, typography or imagery |
| Milestones M01 to M10, M08A visibly tied to M08 | M08A sits on a shorter step after M08, slightly inside the arc and at 0.9 scale. An amber bracket on the arc joins it to M08. Its card is labelled "Supplement to M08" |
| ID, title, 1 to 2 sentence description | Code and title come from the chapter registry (`lib/milestones.ts`). The descriptions are new, one per chapter, each restating its chapter record (see [Descriptions](#descriptions)) |
| Graphite and navy, Research Lab amber, blueprint influence | Navy drafting paper with a fine grid. Each card is a drawing sheet with an inner border. The card face is the APEX corner arc as a construction drawing. Amber marks the current card, the crest pointer, the counter and the blade's end |
| Avoid SaaS layouts, rectangles, glass, clutter, heavy copy | No panels, shadows-as-depth, blur or icons. Text is limited to the code, the title, the status label and one description at a time |
| Scroll or controlled progression | Native page scroll, with settling on a card. Arrow keys, Tab and clicking are also supported. See [Interaction model](#interaction-model) |
| Prototype route only | `/lab/research-gallery`, served only when `APEX_LAB=1`, `noindex`, under the lab's prototype banner. Linked from the lab index |

## The sequence

Desktop, 1440 x 900 (Chrome, production build):

| | |
| --- | --- |
| ![M01 at the crest: the hairline start of the blade on its card; M02 leaning down the arc to the right; M03 barely visible further down](stage-3-evidence/gallery01-desktop-m01.jpg) | ![M04 at the crest; M03 and M05 leaning either side](stage-3-evidence/gallery01-desktop-m04.jpg) |
| M01, first arrival | M04 |
| ![Between two stops: the cards mid-travel along the arc, neither upright, the outgoing description fading](stage-3-evidence/gallery01-desktop-between-stops.jpg) | ![M08A at the crest, labelled Supplement to M08, with the amber bracket on the arc behind it linking back to M08 on the left](stage-3-evidence/gallery01-desktop-m08a.jpg) |
| Between stops, mid-travel | M08A, the supplement |
| ![M10 at the crest: the blade complete with the amber APEX terminal; M09 leaning to the left; nothing beyond it to the right](stage-3-evidence/gallery01-desktop-m10.jpg) | ![The entrance 0.4 s after first paint: the cards still arriving from down the right-hand side of the arc](stage-3-evidence/gallery01-desktop-entrance-0.4s.jpg) |
| M10, the end of the sequence | Entrance at 0.4 s (first visit per session) |

Motion, captured from the real-time recording. Input came from CDP synthesised scroll gestures; frames were taken from a 60 fps screencast. The frames show the entrance as the cards arrive along the arc, the rest on M01, the sequence mid-rotation, and the arrival on M02. The last two frames repeat the rest on M01 (their order on the sheet comes from sorting by file name):

![Twelve frames from the desktop recording: the entrance, the rest on M01, travel, and the arrival on M02](stage-3-evidence/gallery01-desktop-motion-sheet.jpg)

Phone, 390 x 844 (emulated, driven by CDP touch events):

| | | | |
| --- | --- | --- | --- |
| ![Phone, M01 at the crest with its description beneath, neighbours cut off at both edges](stage-3-evidence/gallery01-mobile-m01.jpg) | ![Phone, mid-travel between two cards](stage-3-evidence/gallery01-mobile-between-stops.jpg) | ![Phone, M08A at the crest, labelled Supplement to M08, with the amber bracket beneath](stage-3-evidence/gallery01-mobile-m08a.jpg) | ![Phone, M10 at the crest with the completed blade and terminal](stage-3-evidence/gallery01-mobile-m10.jpg) |
| M01 | Mid-travel | M08A | M10 |

![Eight frames from the phone recording: entrance, rest, swipe, mid-travel, settle](stage-3-evidence/gallery01-mobile-motion-sheet.jpg)

Other sizes and states:

| | |
| --- | --- |
| ![Tablet, 768 x 1024: M05 at the crest](stage-3-evidence/gallery01-tablet-m05.jpg) | ![Phone landscape, 844 x 390: the compact layout with smaller cards and no lede or footer; the description crosses the arc line behind a soft dark scrim](stage-3-evidence/gallery01-phone-landscape-m05.jpg) |
| Tablet, M05 | Phone landscape, compact layout |
| ![Keyboard focus: an amber focus ring on the card at the crest, which Tab has brought there](stage-3-evidence/gallery01-desktop-keyboard-focus.jpg) | ![Reduced motion, captured mid-scroll: the cards sit exactly on a stop, upright at the crest, with no travel](stage-3-evidence/gallery01-desktop-reduced-motion.jpg) |
| Keyboard focus | Reduced motion, mid-scroll |

## Interaction model

**Scroll is the primary control and stays native.**
- The gallery is a tall track with a sticky stage: one stop per 60 svh of scroll, eleven stops.
- Scroll position gives a fractional stop index. The drawn position follows it with exponential damping (time constant 0.11 s), so wheel steps and trackpad flicks both read as continuous travel along the arc.
- The wheel is never captured or prevented. Momentum, scrollbars, Page Down, Home and End, and touch all behave as usual.

**Settling, so that the gallery comes to rest on a card.**
- After 140 ms with no scroll, the page settles with a smooth scroll to a whole stop.
- The direction of the last movement decides which stop. Past 12 % of a step in the direction of travel, the page moves on to the next card; otherwise it returns.
- A small deliberate scroll therefore always advances, and a stray nudge does not.

**Keyboard (desktop).**
- Left and Right step one card. Two quick presses step two cards, because each step counts from the pending target rather than the current position.
- Enter opens the chapter at the crest.
- Tab moves focus card by card, and the focused card is brought to the crest.

**Pointer and touch.**
- Clicking a card away from the crest brings it to the crest. Clicking the card at the crest opens its chapter.
- The ruler at the foot jumps to any chapter.
- Touch uses vertical swipes, which are ordinary page scrolling. There is no horizontal swipe; see the decisions.

**Reduced motion.**
- No entrance.
- The cards jump between whole stops with a 220 ms opacity cross-fade instead of travelling.
- Scrolling, settling and every key work as before.

**Entrance.**
- On the first visit in a browser session, the cards arrive along the arc from the right over 1.5 s (ease-out, CSS only, from first paint), and the header, description and footer fade in.
- Returning to the page in the same session, including with the Back button, opens on the resting arc.

**Without JavaScript.**
- The page renders the resting arc with M01 at the crest.
- All eleven cards are ordinary links, in order, but scrolling does not advance the arc.

**Semantics.**
- The cards are an ordered list labelled "Research chapters, M01 to M10".
- Each card is a link to `/research/<id>`, described by its summary. The card at the crest carries `aria-current="step"`.
- The counter and ruler are hidden from assistive technology, because the list already gives position and order.

## Geometry and the card face

- **The arc is the APEX mark's corner arc, scaled up into one circle.**
  - Wide preset: R 1500 px, 0.24 rad (13.75°) between cards.
  - Narrow preset (width up to 719 px, or height up to 600 px): R 760 px, 0.342 rad (19.6°).
  - Shorter screens scale the whole rig down (factors 0.9 and 0.78 below 860 and 780 px of height). The description is counter-scaled so its text size does not shrink.
- **Layering.** The drawn arc is its own composited layer, rotated as a whole. Only per-card rotation variables are written each frame (see the performance fix below).
- **The card face is a drafting construction of the mark's corner:**
  - the full arc as a dashed guide;
  - three radii running towards its centre;
  - a station tick for every chapter;
  - the blade, drawn as far as this chapter has taken the research.
- **How the face changes by chapter.**
  - M01 draws the hairline start.
  - Each later chapter draws further, with an amber node where it ends.
  - M10 completes the blade and its amber terminal.
- **Status of the drawing.** The drawing is decorative geometry from the logo. No line on it carries a measurement or a result.
- **Status label and colour.** Each card's status is the registry's own label (`STATE_LABEL`), unchanged; the amber dot repeats it.

## Descriptions

Each description is one or two sentences. Each restates its chapter's published README (`research/<id>/README.md`); nothing in it goes further than that record. The source sits beside every line in `web/lab/gallery/summaries.ts`.

| ID | Description |
| --- | --- |
| M01 | Verstappen and Norris at Suzuka 2025, 12 ms apart, compared through speed, throttle, brake and gear, and why public telemetry alone could not place the gap. |
| M02 | How to put two laps on the same metre of circuit. Alignment methods tested on synthetic known answers and real timing lines, where the simpler method won. |
| M03 | Which laps settled pole and the knockout cuts. Battles found from the official classification, segment by segment, with Baku 2026 as the first case. |
| M04 | Russell's pole lap against Leclerc's, 837 ms apart at Baku, mapped corner by corner from braking to the following straight. Most local timing stays unresolved. |
| M05 | Fifteen Baku laps test which differences persist: 11 of 156 contrasts separate on every lap, and every zone time stays unresolved. |
| M06 | Twelve circuits score how well registration rebuilds official sector times. Candidate K0 cuts the error from 91.1 to 61.5 ms; validation remains blocked. |
| M07 | One backend turns a season and a Grand Prix into its three decisive battles, checked against the FIA classification. 36 of 41 eligible battles complete, short of the 90% target. |
| M08 | Can the circuit reference and the official timing labels be trusted? A position-feed fault screen and a frozen test on six unopened circuits; the label question stays open. |
| M08A | Every finding qualified by the evidence it depends on: a registry of 41 claims, each with its own eligibility. M08's verdicts are unchanged. |
| M09 | A six-phase corner backend with an evidence gate, run on six sessions and 18 battles. Two pre-registered hypotheses hold as associations; the third is not evaluable. |
| M10 | This website: Trackside lap comparison and the Research Lab, built so the research can be explored without being overstated. |

How the descriptions were checked:
- **By test:** every description is one or two sentences, and none contains an em dash.
- **By hand:** every number was checked against its README: 12 ms, 837 ms, 11 of 156, 91.1 and 61.5 ms, 36 of 41 and 90 %, six circuits, 41 claims, six sessions and 18 battles.

## References

**Arc Marumo**
- **Mapped:**
  - the idea of a progression drawn as one visible curve, with the cards on that curve rather than in a row;
  - one current item at the crest;
  - neighbours that recede by turning away down the curve.
- **Not adopted:**
  - capturing the wheel;
  - horizontal drag as the primary control;
  - photographic cards;
  - any of its layout or type.
- **Why the curve is APEX's own:** it is the APEX logo's corner arc, so the gallery's central path is the brand's own mark rather than a generic ellipse.

**A24**
- **Mapped:**
  - a curated, ordered sequence;
  - a single short description beneath the item in focus;
  - quiet chrome that lets the item carry the page.
- **Not adopted:** its grid, film imagery, typefaces or colour.

## Verification

All checks ran on the final production build.

**Static checks**
- TypeScript: clean.
- ESLint: clean.

**Playwright**
- Full suite: **170 passed, 6 skipped, 0 failed** (4 workers; desktop 1440 x 900 and phone 390 x 844 projects).
- The gallery's own file is `web/tests/lab-gallery.spec.ts`, with 11 tests. Three of them are desktop-only (keyboard), so they skip in the phone project. They check:
  - every chapter, in order, with its link and description: one or two sentences, no em dash, M08A labelled as the supplement;
  - the crest card upright and centred, with its neighbours leaning down the arc;
  - partial scrolls settling in the direction of travel, both ways;
  - arrow keys and Enter;
  - two quick presses moving two cards;
  - a step that stalls the main thread for 400 ms still landing on its card;
  - Tab focus centring the focused card;
  - a click away from the crest centring that card, and a click on the crest opening it;
  - reduced motion;
  - the stage filling the window with no sideways overflow;
  - the entrance playing once per session;
  - rendering without JavaScript.

**Automated audit at five sizes**
- Sizes: desktop 1440 x 900, laptop 1366 x 768, tablet 768 x 1024, phone landscape 844 x 390, phone 390 x 844.
- axe found 0 violations at 4 stops on each size.
- The console was clean at every size.
- Horizontal overflow was 0 everywhere.
- Back navigation from a chapter returns instantly to the same card.

**Frame timing**

Measured during a scripted sweep through the cards:

| Size | Frames | p50 | p95 | Max | Frames over 25 ms |
| --- | --- | --- | --- | --- | --- |
| Desktop | 200 | 16.7 ms | 17.0 ms | 33.6 ms | 2 |
| Laptop | 207 | 16.7 ms | 17.1 ms | 17.4 ms | 0 |
| Tablet | 148 | 16.7 ms | 17.2 ms | 33.4 ms | 4 |
| Phone landscape | 150 | 16.7 ms | 17.0 ms | 33.4 ms | 1 |
| Phone | 150 | 16.7 ms | 17.0 ms | 17.3 ms | 0 |

**Load**

Chrome, local production server, measured from paint marks:

| | First contentful paint | Long frames |
| --- | --- | --- |
| Phone, cold | 1.12 s | up to 667 ms |
| Phone, warm | 0.24 s | up to 100 ms |
| Desktop, cold | 1.54 s | up to 800 ms |
| Desktop, warm | 0.40 s | none |

## Problems found and fixed during the build

- **Dropped frames during travel.**
  - Before the fix, p95 was 33 ms.
  - Two suspects were ruled out by injecting styles: the description scrim and the entrance.
  - Fix: the drawn arc is now rotated directly as its own composited layer, and the progress variable is written only on the arc drawings, not on the whole stage. p95 returned to 17.0 to 17.2 ms, the same as a static page (17.0 ms).
- **Arrow-key step reversed under load (a real bug, found as an intermittent test failure).**
  - The idle settle could fire during the gallery's own smooth scroll and send it back to the card it had just left.
  - Fix: a pending-step guard, so steps count from the pending target. Wheel, touch and other keys release the guard.
  - Result: 108 of 108 repeated runs passed afterwards.
  - The regression test was written afterwards and **was not shown to fail against the earlier code**.
- **Entrance replayed on Back, and a blank stage until JavaScript loaded.**
  - The entrance moved to CSS, so it plays from first paint.
  - It now plays once per session.
- **Layout on short and narrow screens.**
  - The lede overlapped the card on phones, 1440 x 900 was caught by a height rule meant for shorter screens, and the description reached the screen edge in phone landscape.
  - Fixed through the presets and height rules described under Geometry.

## Remaining defects and limitations

| # | Severity | Issue | Where |
| --- | --- | --- | --- |
| 1 | Medium | **Cold first load stalls.** FCP is 1.1 to 1.5 s, with long frames up to 0.8 s, against 0.24 to 0.40 s warm. This resembles the first-launch pattern recorded in Stage 2F for other pages. It was not investigated further here and is not attributed to a cause | whole page |
| 2 | Low | Phone landscape: the description crosses the arc line. It stays legible behind its scrim, but it is not clean | `gallery.module.css`, compact rules |
| 3 | Low | Phone: when scrolled, the translucent site header shows the lab's prototype banner beneath it. Lab only; the banner does not exist in production | lab layout |
| 4 | Low | Cards two or more steps from the crest are almost invisible, and on phones only part of each neighbour shows. The ruler and counter give the overview instead | design |
| 5 | Low | Desktop, tablet and phone landscape each had 1 to 4 frames over 25 ms during the sweep (max 33.6 ms) | measurement |
| 6 | Info | Without JavaScript the arc does not advance with scroll. The links still work and Tab reaches every card, but cards far down the arc are focusable while hard to see | progressive enhancement |
| 7 | Info | The descriptions live in the prototype (`summaries.ts`), not the chapter registry, so they could drift from it | data |
| 8 | Info | There was no physical-device test and no NVDA or VoiceOver session. Touch was emulated through CDP touch events | verification |

## Files

All uncommitted, on `feat/m10-website`.

- **New:**
  - `web/lab/gallery/geometry.ts`: presets, stations, blade and tick paths;
  - `web/lab/gallery/CardArc.tsx`: the card face;
  - `web/lab/gallery/summaries.ts`: descriptions with their sources;
  - `web/lab/gallery/ResearchGallery.tsx`: the stage, scroll model and keyboard;
  - `web/lab/gallery/gallery.module.css`;
  - `web/app/lab/research-gallery/page.tsx`: the route, and the once-per-session entrance script;
  - `web/tests/lab-gallery.spec.ts`;
  - this record and `docs/m10/stage-3-evidence/` (17 JPGs, 1.7 MB).
- **Changed:**
  - `web/app/lab/lab.module.css`: a full-bleed variant of the lab frame;
  - `web/app/lab/page.tsx`: the index link "Research Lab gallery, prototype 01".
- **Unchanged:**
  - `/research` and every chapter page;
  - `lib/milestones.ts`;
  - the landing page, Trackside and the Python research code;
  - all research findings.
- **Raw evidence and scratch scripts:** in `outputs/generated/m10/` (git-ignored). This covers the PNG captures, axe and QA JSON, the two WebM recordings (desktop 28.9 s, phone 30.1 s) and the capture scripts.

## Decisions for the owner

1. **Arc and motion.** Approve the arc direction: cards rotating along the APEX corner arc, with the current card upright at the crest. Approve the scroll model too: native scroll with directional settling, rather than capturing the wheel and stepping one card per gesture.
2. **Card face.** Approve the corner-arc construction drawing, with the blade growing chapter by chapter, or ask for a different face (for example, one representative figure per chapter).
3. **M08A.** Approve its treatment: a shorter step, slightly inside the arc, at 0.9 scale, with an amber bracket and the "Supplement to M08" label.
4. **Descriptions.** Approve the eleven descriptions. If they are approved, move them into the chapter registry (`lib/milestones.ts`) so the gallery and `/research` share one source.
5. **Touch.** Keep vertical swipes only, or add horizontal swipe on phones. Horizontal swipe would add a gesture that competes with the browser's back swipe.
6. **Entrance.** Keep it to once per browser session, or play it on every visit.
7. **Placement.** Decide whether this gallery should replace the `/research` index, sit above it, or stay a lab study.
8. **Commit.** Approve committing the prototype and this record to `feat/m10-website`.
