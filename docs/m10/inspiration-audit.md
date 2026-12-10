# M10 | Inspiration Audit of the Nine Mandatory Reference Sites

Audit date: 4 December 2026. Method: live inspection in Chrome through Playwright at 1440×900, plus a narrow-viewport (390×844) load check.

This document expands the table in `approved-visual-direction.md` §6. For every site it records:
- what happens and when;
- how it is probably built;
- where the idea belongs in APEX;
- an original APEX implementation.

Nothing here is copied: APEX takes behaviours, not layouts, assets, copy or code.

## How to read the evidence

- **Confirmed** means observed directly: a runtime global, a DOM structure, a measured media state, or a screenshot taken during the interaction.
- **Inferred** means an educated guess from that evidence. It is labelled as such and may be wrong.
- **Not inspected** means the behaviour could not be reached. Nothing was invented to fill the gap.

### Limits that apply to the whole audit

1. **Reduced motion.** I counted `prefers-reduced-motion` rules in same-origin stylesheets. I did not test behaviour under emulated reduced motion, and a site can also honour the preference in JavaScript, so a count of 0 means only "no CSS rule found".
2. **Mobile.** "Mobile" means a narrow desktop window that loaded the page and was captured after about 4.5 s. It is not touch emulation, and no gestures were tested.
3. **Transfer sizes.** Figures come from the Resource Timing API on a first, uncached visit. They undercount streamed video, and the API buffer can overflow on image-heavy pages; where that happened the figure is reported as unmeasured.
4. **Interaction.** Wheel input was real mouse-wheel input through Playwright. Synthetic `WheelEvent`s did not drive these sites.

## Summary

| # | Site | Owner-selected effect | Inspected | Stack (confirmed) | Where it belongs in APEX |
|---|---|---|---|---|---|
| 1 | Prägen Hätlen | Exploded view, drawing to material | Live | Vite, Lenis, 2D canvas image sequence, MP4 | Homepage wordmark, cards and car reveal; chapter pipeline diagrams |
| 2 | Arc Marumo | Scroll-driven project progression | Live | Next.js, Three.js r185 | Research Lab M01–M10 card arc |
| 3 | Delta Cafés | Logo-centred intro becoming the homepage | Live, intermediate frames missed | Nuxt, Lenis, Rive | Homepage corner-to-APEX intro handing off to the header |
| 4 | Preymaker | Subtle continuous atmosphere | Live | Next.js, looping MP4 | Idle light drift on the carbon car |
| 5 | ZRK | 3D object synchronised with information | Live | Webflow, GSAP 3.15.1, ScrollTrigger, Lenis | Homepage "corner anatomy" section (optional); Trackside replay |
| 6 | A24 (R. Klaassens) | Cinematic scroll chapters | Live | Astro, GSAP 3.15.0, ScrollTrigger, Three.js r178, Lenis, Barba | Research chapter opening, progression and next-chapter handoff |
| 7 | Forge Automotive | Page and scene transitions | Live | Next.js (Turbopack), Sanity, styled-components, Lenis | Landing to destination transitions; card to chapter |
| 8 | Huyml | Card interactions (**not** the landing push) | Live | Framer, Three.js r179 | M01–M10 card states; destination-card tactility |
| 9 | Heron AI | Blueprints, annotation, scientific illustration | **Archived capture only** (live site is behind a Cloudflare human check) | Webflow, GSAP 3.12.5, ScrollTrigger (from the 26 Oct 2026 capture) | Chapter figures and method diagrams |

### Cross-cutting findings

1. **Most hero "3D" is pre-rendered.**
   - Prägen Hätlen scrubs about 236 WebP frames on canvas, and ZRK scrubs a video's `currentTime`.
   - Real-time WebGL appears where objects are simple and textured: Arc's cases, A24's discs and Huyml's image planes.
   - **Implication for APEX:** a photoreal carbon car is a real-time-versus-pre-rendered decision. It is decision D3 in `stage-2-homepage-plan.md`.
2. **Five of nine sites capture the wheel inside a 900 px document.** These are Arc, A24, Forge, Huyml and Preymaker's home.
   - This makes the sites feel cinematic, but it breaks native scrolling, scroll position, find-in-page and some assistive technology.
   - **APEX rule:** reading surfaces use native scroll. Scroll-linked motion uses ScrollTrigger on real document height, and any stepped carousel also has explicit keyboard control, as Arc provides.
3. **Five of nine sites have no reduced-motion CSS rule.** These are Prägen, Delta, Preymaker, ZRK and Huyml.
   - APEX ships a designed reduced-motion state for every motion feature, not a disabled one.
4. **Intros are short and skippable in practice.**
   - Delta's intro plays once per session (`sessionStorage`, key `menu-intro-played`), and Forge's sequence ends about 4 s after entry.
   - APEX adopts once per session but goes further: destination cards are never hidden behind the intro.

---

## 1. Prägen Hätlen (pragenhatlen.com)

**Selected effect:** exploded views, scroll transforms, drawing to material.

**What happens (confirmed by screenshots):**
1. **Load, 0.8 to 2.6 s.** A technical line drawing of the watch, in thin white strokes, sits centred on a pale-to-navy gradient with a faint grid. The brand name and small "loading" labels arrive at the left and right.
2. **About 3.6 s.** The hero video (hands holding and finishing a dial) dissolves in through the drawing, and the drawing fades out.
3. **By 4.8 s.** The material scene is fully established, and the headline and navigation are in place. **This dissolve is the drawing-to-material moment.**
4. **Sticky sprite section, document y ≈ 900 to 4,622.** The watch rotates, then separates into its components (an exploded view), with leader lines and bracketed labels such as "[+] NFC CHIP".
5. **Layer-reveal section, y ≈ 4,622 to 11,822.** One component per step between a left headline and a right detail column, while the background tone moves from near-black to slate.

**Techniques:**
- *Confirmed:*
  - Vite build with legacy bundles; Lenis smooth scroll (`html.lenis`).
  - CSS-module components named ImageSequence, BlockStickySprite, BlockLayerReveal, ScrambleText, Loader, HeroVideo and ScrollProgression.
  - About 236 frames at `/images/scroll-sequence/frame-NNN.webp` drawn to 2D canvases; the hero is an MP4.
- *Inferred:*
  - Scroll progress maps to a frame index.
  - The loader's drawing is an SVG or image layer crossfaded over the first video frames.

**Performance, mobile and accessibility:**
- About 12 MB transferred by mid-page, dominated by frames and video.
- The narrow viewport shows the same line-drawing loader; there is no horizontal overflow.
- 0 reduced-motion rules.

**APEX use (original):**
- **Homepage, the drafting-to-material principle as a system.** The APEX letters, the destination cards and the car all start as hairline drafting and become material:
  - metal fills the letters;
  - cyan and amber surfaces fill the cards;
  - carbon covers the car's edge-line render.
  - One principle, three scales. See the storyboard in the Stage 2 plan.
- **Research chapters, an exploded method diagram instead of an exploded product.** Each layer is a real processing stage, separated on scroll with leader-line annotations: raw car and position samples, frozen-frame removal, registration to reference metres, timing anchors, evidence level.
  - This puts the effect to work on a true engineering explanation and avoids inventing car internals.
  - Annotations name only documented methods.

**Do not adopt:** 12 MB frame sequences on the landing page, or a loader that hides the destination cards.

## 2. Arc Marumo (arcmarumo.com)

**Selected effect:** scroll-driven project progression (for the M01–M10 cards).

**What happens (confirmed):**
- VHS cases stand on a curved arc. The centre case is upright, lit and in focus; the cases either side are tilted away and dimmed.
- The wheel or the arrow keys move the arc by one project, the caption cross-fades, and Enter opens the centre project.
- The page states the controls visibly: "Use the left and right arrow keys to move between projects, and Enter to open the one in the centre."
- A black-and-white toggle and a CRT scan-line overlay (a second canvas, `vhs-crt-lines`) complete the look.

**Techniques:**
- *Confirmed:* Next.js, a Three.js r185 WebGL canvas, a 900 px document (wheel and keys drive the carousel, not page scroll).
- *Inferred:* the cases are textured box meshes positioned along an arc and interpolated with damping.

**Performance, mobile and accessibility:**
- About 915 KB transferred.
- On a narrow viewport a single case is shown centred, with its caption below.
- 7 reduced-motion rules, the visible keyboard instruction and the Enter-to-open model are the best accessibility practice in this set.

**APEX use (original):** the Research Lab milestone cards sit on the **APEX corner arc**, the same curve as the logo's signature arc.
- The card at the apex is upright and lit; cards before and after lean away along the corner.
- Native page scroll drives progress (ScrollTrigger scrub with snapping to each card). Left/Right and Enter work as at Arc, and the instruction is printed.
- **M08A** sits slightly inside the arc, joined to M08 by a hairline, so it is visibly a supplement and still individually focusable.
- Cards are **DOM elements with CSS 3D transforms** driven by GSAP, not WebGL meshes, so text stays crisp, selectable and accessible.
- Reduced motion and narrow screens get a flat vertical list in the same order.

**Do not adopt:** VHS or CRT nostalgia, wheel capture, black-and-white mode.

## 3. Delta Cafés (deltacafes.com)

**Selected effect:** logo-centred intro transforming into the homepage.

**What happens (confirmed in part):**
- On first visit in a session, a solid brown field shows the outline triangle logo at the centre, flanked by "The house" and "of coffee".
- The sequence hands off to the hero video, with the header's red triangle at the same horizontal centre (x ≈ 713 px at 1440 wide). The flanking words end at opacity 0, offset by −5 px.
- The whole sequence lasts under about 4 s. The intermediate morph frames were **not captured**, so the exact transform path is not documented.
- It plays once per session (`sessionStorage` key `menu-intro-played`).
- Cookiebot covers the page on a narrow viewport before the intro is seen.

**Techniques:**
- *Confirmed:* Nuxt (`/_nuxt/`), Lenis, Rive (`.riv`) icons, Cookiebot.
- *Inferred:* the centred mark is moved to the header position by a FLIP-style transform; possibly the same Rive asset.

**Performance and accessibility:**
- About 4 MB transferred.
- 0 reduced-motion rules.

**APEX use (original):**
- The corner-to-APEX reveal happens at the centre of the stage; the finished wordmark then hands off to the header mark with GSAP Flip.
- Once per session, as at Delta. Skippable by any key, click or focus.
- Unlike Delta, **the destination cards are present from first paint** in their drafted state.

**Do not adopt:** a full-screen solid field that hides navigation.

## 4. Preymaker (preymaker.com)

**Selected effect:** atmospheric landing with subtle continuous movement.

**What happens (confirmed):**
- A full-viewport hero video (`wings-v8_1080p.mp4`, 1920×1080, 23.9 s) plays muted, inline and on loop, without a poster.
- It shows a slow drift over lit monochrome feathers. The headline is static.
- Further down, work previews are 18 more videos.

**Techniques (confirmed):** Next.js (`next/font` classes), no canvas or WebGL, 900 px document; a skip-to-content link is present.

**Performance, mobile and accessibility:**
- About 541 KB transferred initially (the video streams).
- 0 reduced-motion rules; the hero video has no pause control.

**APEX use (original):** **light drift, not video.**
- In the idle state the car's key light moves very slowly across the carbon weave, on a 20 to 30 s cycle with no visible loop seam.
- The faint drafting grid stays still.
- The renderer redraws only while the drift runs, and stops when the tab is hidden, the stage is off screen, or reduced motion is requested.
- A pause control lives in the stage corner (WCAG 2.2.2 applies to motion longer than 5 s).

**Do not adopt:** an autoplaying full-screen video without poster or pause.

## 5. ZRK Technology (zrk.technology)

**Selected effect:** a 3D object synchronised with changing information. The site markets a defence product; APEX studies the technique only and uses **no military or targeting motifs** (no reticles, no threat language).

**What happens (confirmed):**
- **Specification section.** A dark close-up of the object (`SCROLL-1_mp4`, a 20 s loop playing continuously) sits behind a centred numeric readout inside a fine circular dial: "14 mins, Flight time, 002", then "30 km, Radius, 003".
  - The value, label and index change with scroll position, while the video keeps playing independently.
  - An orange header bar fills with scroll progress.
- **Feature section.** A sticky video (`SCROLL_2_mp4`, 8 s) is **scrubbed by scroll**: it stays paused while `currentTime` follows scroll.
  - Measured: 0 s at y = 13,800, 1.48 s at 14,500, 3.88 s at 15,300, 6.24 s at 16,100, and held at 6.24 s to 16,900.
  - As it scrubs, the camera pulls back from a blurred close-up to the full upright object.
  - Lettered feature cards (A. Automatic target detection, through E. Additional positioning system) replace each other in the lower left.

**Techniques:**
- *Confirmed:*
  - Webflow, GSAP 3.15.1 with ScrollTrigger (45 triggers), Lenis, jQuery.
  - Document height 35,640 px; two full-viewport 2D canvases (they returned no WebGL context).
  - Video scrubbing by `currentTime`.
- *Inferred:* the 2D canvases draw grain or HUD overlays, or copy video frames. This was not verified.

**Performance, mobile and accessibility:**
- Transfer size **unmeasured**: the resource-timing buffer overflowed with 234 images.
- The narrow viewport loads a split orange and hero-video intro.
- 0 reduced-motion rules; no skip link.

**APEX use (original):**
1. **Homepage "corner anatomy" (optional; decision D6).** Below the destination cards, a sticky plan-view corner shows a car marker progressing through entry, cornering, exit, downstream straight and lap consequence, the five stages of APEX's long-term mission.
   - Each stage card states only what APEX can say today and its evidence level from `engineering/publication-policy.md`. For example, corner time allocation is labelled **Unavailable**.
   - No numbers appear unless they come from a published APEX result with provenance.
2. **Trackside (Stage 5).** The same synchronisation, made functional: the car marker on the circuit, the cursor on every trace and the corner inspector move together on scrub or replay.

**Do not adopt:** reticle dials, threat or targeting language, the "spec readout" aesthetic for values APEX has not measured.

## 6. A24 by Ravi Klaassens (a24.raviklaassens.com)

**Selected effect:** cinematic scroll chapters.

**What happens (confirmed by screenshots):**
1. **Index.** Disc artwork sits on a diagonal track in WebGL. Wheel input moves the track; the centre disc settles, and the credits panel (title, director, year, cast in a ruled table) and two press quotes change with it. Mid-move, neighbouring discs overlap and scale.
2. **Opening a disc.** Neighbours shrink and fall away while the chosen disc holds centre, and the credits rules redraw for the new title.
3. **Chapter page** (`/production/ex-machina`, swapped by Barba without a full reload):
   - a large serif title, a ruled facts table (year, genre, languages, runtime) and an image revealed through an organic mask;
   - on scroll, a full-bleed still with an oversized tagline split across hairline rules, then synopsis and awards;
   - the page ends with **the next film's title and disc rising from below**, so the next chapter is already arriving.

**Techniques:**
- *Confirmed:* Astro (`_astro` bundles), GSAP 3.15.0 with ScrollTrigger, Three.js r178 (one WebGL canvas), Lenis, Barba, Umami analytics. The index document is 900 px tall; the chapter page is 3,428 px, with scrubbed and toggle ScrollTriggers.
- *Inferred:* the disc that persists across the route change is the same WebGL object, kept alive by Barba.

**Performance and accessibility:**
- About 749 KB on the index.
- 4 reduced-motion rules.
- The index title is visually hidden; the wheel-only index has no visible keyboard affordance.

**APEX use (original):** research chapters as chapters.
- **Opening.** The milestone code and title in large DIN, a ruled facts table (status, evidence level, data scope, dates) and a lead figure revealed through the **APEX arc mask** instead of an organic one.
- **Body.** Native scroll and calm reading. One cinematic moment per chapter at most, such as the key finding's figure going full bleed with its caption kept readable.
- **End.** The next milestone's card rises into view, the A24 handoff, so the Research Lab reads as one continuous sequence. It is a real link with its own focus state.

**Do not adopt:** wheel capture on index pages, serif-film styling, press-quote treatment.

## 7. Forge Automotive (forgeautomotive.co.uk)

**Selected effect:** page and scene transitions.

**What happens (confirmed by screenshots):**
1. **Entry gate.** A black screen with the chevron logo, a spaced-caps tagline and "Accept & Enter" or "Reject & Enter" (cookie consent combined with entry).
2. **Entering, 0.5 to 4 s.** The tagline blurs away word by word. The logo gains its wordmark. Three cars rise out of the dark with a slow camera push-in, and the serif headline resolves from blur word by word.
3. **Wheel step.** The camera pushes into the centre car while the headline scales and blurs out; the next statement scene cuts in, and a hairline progress bar along the bottom grows.
4. **Menu.** A full-screen red overlay with giant brand-chevron shapes and large serif links.
   - Background page links become `inert` while the menu is open, which is good practice.
   - A decorative layer inside the menu intercepted pointer clicks on the links during automation.
5. **Route change to /builds.**
   - Within about 400 ms the new page's hero image appears as an **inset frame** (about 110 px from each edge) over the menu colour.
   - By about 1.4 s it has expanded to full bleed, the title "Builds" has risen in and the menu icon has re-formed.

**Techniques:**
- *Confirmed:* Next.js with Turbopack chunks, Sanity CMS, styled-components, Lenis, a custom `ActiveFrame.js`, `data-cinematic-words` attributes, 2D canvases, 7 reduced-motion rules, no GSAP or Three.js globals.
- *Inferred:* a custom route-transition layer in the Next.js app; canvas-based particle or grain layers.

**Performance and accessibility:**
- About 938 KB on the gate.
- Inert background during the menu is good; combining consent with entry is not neutral consent design.

**APEX use (original):**
- **Landing to destination.** The chosen card's frame becomes the inset frame and expands to the full viewport. The destination then resolves:
  - **Trackside:** the three workstation panels slide in from their edges.
  - **Research Lab:** the card arc forms.
- **Research Lab card to chapter.** The card expands into the chapter opening.
- **Reading progress.** The hairline progress bar becomes the chapter reading-progress line.
- **Implementation.** GSAP Flip, or the browser View Transitions API if a spike shows Next.js 16 handles it cleanly. Back and forward navigation must reverse cleanly or cut instantly; it must never replay a long sequence.

**Do not adopt:** an entry gate, consent coupled to entry, word-blur on body text.

## 8. Huyml (huyml.co)

**Selected effect:** card interactions. The landing "push" intro (an illustrated character pushing the name) is **excluded at the owner's request**; it was seen only incidentally on the narrow-viewport load.

**What happens (confirmed by screenshots):**
- **Image planes.** Project images are WebGL planes with skewed, slightly folded edges, travelling a continuous path.
  - They come in from a fanned, tilted stack at the lower left, pass through a flat, focused card at the centre, and leave tilted into a stack at the upper right.
  - Wheel input moves the track continuously; a 250-pixel wheel step moved three projects.
- **Synchronised details.**
  - The left facts (team, role, launch, recognition) blur out and in.
  - A large index numeral ("01 /20") blur-swaps, with the project image clipped inside the glyphs.
  - The right-hand project list re-centres on the active item and fades its neighbours.
  - A three-swatch colour chip at the right edge changes per project.
- **Hover.** The cursor becomes a pointer; there was no other visible change in the captures.

**Techniques:**
- *Confirmed:* Framer (generator meta), Three.js r179 full-viewport WebGL canvas, a 900 px document.
- *Inferred:* a Framer code component handles the plane path and shader deformation.

**Accessibility (confirmed):**
- Project links exist in the DOM and are reachable by Tab, but focus starts in the project list rather than the navigation.
- Arrow keys did not advance the track. Whether focus moves the WebGL card was not verified.
- No `h1`; 0 reduced-motion rules; about 3.4 MB transferred.

**APEX use (original):**
- **M01–M10 card states.**
  - The active card's milestone code is set very large, with the milestone's **real, published figure** clipped into the glyphs, only where a figure exists.
  - Its status, evidence level and contribution change with a short opacity and position swap, not a heavy blur.
  - The chapter index list beside the arc re-centres on the active card.
- **Status chips instead of colour palettes.** Evidence-level colours already exist in the token set.
- **Destination cards.** Tactility comes from a small lift, the hairline frame tightening, and the car's light responding to the hovered card. There is no plane folding on primary navigation.

**Do not adopt:** the landing push effect, plane folding on text-bearing cards, image-filled numerals without a real figure.

## 9. Heron AI (heronaiapp.com)

**Selected effect:** blueprints, annotations and scientific illustration.

**Access limitation:**
- The live site returned HTTP 403 with a Cloudflare "Verify you are human" check. I did not attempt to pass or bypass it.
- I inspected the Internet Archive capture of **26 October 2026** instead.
- Archived pages can lose scripts and timing; there, the wheel advanced sections out of order. **The order of the steps below is not reliable, and none of the timings are.**
- To inspect the live behaviour, the owner can open the site and record the screen, or pass the human check in a normal browser session for me to observe.

**What the capture shows (confirmed from screenshots):**
- Warm off-white "paper" inside a ruler-tick frame with crosshair registration marks at the corners.
- A stippled ink drawing of a building with two small orange square markers.
- **A floor plan that builds in steps:**
  - ghost outlines of the walls first;
  - then solid filled walls;
  - then door swings, windows, stairs and fixtures in fine lines.
- An "INTRODUCTION" annotation card in the lower left, whose text changes per step and ends with "[SCROLL TO CONTINUE]".
- A line drawing that becomes a rendered photograph through an **arched mask**.
- Problem cards with isometric line icons; large statement type.

**Techniques:**
- *Confirmed in the capture:* Webflow, GSAP 3.12.5 with ScrollTrigger, one canvas, 144 inline SVGs, 2 reduced-motion rules.
- *Inferred:* the plan is layered SVG revealed per ScrollTrigger step.

**APEX use (original):** the explanatory language of Research Lab figures.
- **Method diagrams that build in steps.** For example, M04 registration:
  1. reference line;
  2. station ticks in reference metres;
  3. lap A and lap B samples;
  4. removed frozen frames shown hollow, as in the published figures;
  5. the bracket of uncertainty.
- **Synchronised annotation.** A card states what each layer means and what it does not prove.
- **Chapter frames.** Ruler-tick frames and registration crosses, already present in the Stage 1 car stage.
- **Reveals through the APEX arc mask** for drawing-to-figure transitions.
- **Colour.** The palette stays graphite and navy with cyan and amber; Heron's warm paper is not adopted.

**Do not adopt:** stipple building renders, warm paper palette, "[SCROLL TO CONTINUE]" as a substitute for real navigation.

---

## Effect-to-APEX map

| Effect | Source | APEX location | Technique | Stage |
|---|---|---|---|---|
| Drafting becomes material (letters, cards, car) | Prägen Hätlen | Homepage intro | SVG stroke then fill; card frame then surface; edge-line to carbon material blend in a shader | 2 |
| Centred mark hands off to the header | Delta Cafés | Homepage intro | GSAP timeline plus Flip; `sessionStorage` once-per-session | 2 |
| Corner line through an apex becomes the logo arc | Owner concept (§9) | Homepage intro | SVG path; DrawSVG trims plus group transform | 2 |
| Slow light drift | Preymaker | Homepage idle | R3F light uniform, render-on-demand, paused off screen | 2 |
| Object staged with information | ZRK | Homepage corner anatomy (optional); Trackside replay | ScrollTrigger scrub; shared cursor state | 2 (optional), 5 |
| Inset frame expands to the destination | Forge Automotive | Landing to Trackside and Research Lab; card to chapter | GSAP Flip or View Transitions | 2, 3 |
| Cards on the corner arc | Arc Marumo | Research Lab index | DOM cards, CSS 3D, ScrollTrigger snap, arrow keys | 3 |
| Active card state, index re-centring | Huyml | Research Lab index; destination cards | GSAP timeline per card; clip-path numerals with real figures | 2, 3 |
| Chapter opening, next-chapter rise | A24 | Research chapter pages | ScrollTrigger, arc mask reveal, end-of-page teaser link | 3 |
| Exploded pipeline with leader lines | Prägen Hätlen | Chapter method sections | Layered SVG, ScrollTrigger | 3 |
| Step-built diagrams, annotation card | Heron AI | Chapter figures | Layered SVG, synchronised caption | 3 |

## Accessibility and performance commitments drawn from the audit

1. **Navigation never waits for motion.**
   - The destination cards and header are interactive at first paint.
   - Any key, click or focus completes the intro instantly.
2. **No wheel capture.** Scroll-linked motion runs on native document scroll.
3. **Keyboard parity for carousels.** Arrow keys and Enter, with the instruction printed, plus a plain list fallback.
4. **Designed reduced motion.**
   - Under `prefers-reduced-motion: reduce`, every sequence resolves to its final composed state, with at most a short opacity fade.
   - Ambient drift stops, and scroll scrubs become static figures.
5. **Pause for continuous motion.** Anything moving for more than 5 s has a pause control.
6. **Budgets.** Set per page in `stage-2-homepage-plan.md` and checked with Playwright traces before acceptance.
