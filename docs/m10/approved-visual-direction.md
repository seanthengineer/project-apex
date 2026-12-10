# M10 | APEX Visual Identity and Experience Direction

**Status: VISUAL IDENTITY APPROVED; INTERACTION AND COMPOSITION OPEN FOR DESIGN, 4 December 2026.**

## 1. What the approval means

I approved the three APEX concept images because they capture the identity I want: premium Formula 1 engineering, carbon fiber, deep graphite/navy, cyan and amber, metallic APEX typography, elegant instruments, carefully arranged technical drawings and cinematic atmosphere.

**They are a visual north star, not a pixel-perfect screen specification or a feature constraint.** The website should unmistakably feel like those images, but the implementation may improve their composition, spacing, hierarchy, navigation, realism, responsive layout, motion and information design.

Do not reduce M10 to reproducing three images or to building a generic dark UI kit. Preserve the product requirements and interactions already agreed for Trackside and Research Lab. The images contain obvious AI-rendered artifacts; remove these instead of reproducing them.

This revision supersedes the earlier literal design-fidelity wording. Avoid repeated alternative-theme exploration. Improvements within the approved identity are welcome; changes to the underlying identity need owner approval.

### The three reference images

The exact PNG references were prepared in the companion conversation package `APEX_M10_Approved_Visual_References.zip`. **They are not yet checked into the repository.** Copy the three source images into dedicated project design references before detailed UI work, using the original images rather than screenshots of chat.

- `01_Landing_Approved.png`: approved identity, carbon-fiber car, wordmark, atmosphere and two destinations.
- `02_Trackside_Approved.png`: approved workstation design, driver panels, maps, charts, corner inspector and control density.
- `03_Research_Lab_Approved.png`: approved visual mood of an *opened research chapter*, with layered engineering drawings, aero-element detail and amber editorial treatment.

## 2. The aesthetic to preserve

- Near-black graphite and deep navy backgrounds, warm-white and metallic silver typography, instrument-like lines and restrained high-quality borders.
- Cyan for Trackside and warm amber for Research Lab, with carefully controlled brightness.
- The carbon-fiber 2026-regulation F1 car as the prominent landing visual. **Keep the car and material treatment**, but design a convincing, technically accurate entrance and scene transition around it.
- Precise drafting lines, subtle grid systems, real technical annotations, appropriate engineering diagrams, golden-ratio-influenced original APEX wordmark geometry.
- Serious, sophisticated motorsport engineering rather than a conventional F1 news site, gaming HUD or corporate SaaS template.

### Removing the AI-generated look

The reference images have the right atmosphere but also several visual defects that must not survive into production:
- Avoid excessive glowing outlines, equally rounded floating cards, random decorative glyphs, overwhelming visual noise and arbitrarily textured backgrounds.
- Use a small consistent type scale, real font metrics, balanced whitespace, coherent alignment and intentional contrast instead of image-generator pseudo-design.
- Use real UI text, real circuit geometry, correct driver and qualifying metadata, and real sources. Never copy garbled labels, imagined dimensions, impossible car details or placeholder data.
- Render the carbon-fiber car as a controlled, technically credible asset, not as an incoherent synthetic mash-up of bodywork.
- Give each graphic a reason to exist. Technical details should either explain the engineering or establish a convincing visual atmosphere.
- Preserve the reference's richness and personality. Do not overcorrect into generic flat minimalism.

## 3. Homepage, car introduction and two equal destination cards

The homepage still leads to **two equal destinations**: Trackside and Research Lab. Their cards appear as part of a composed cinematic scene, not as unrelated floating marketing tiles.

**Proposed entrance sequence for storyboarding, subject to visual iteration:**

1. **Engineering emergence.** Begin in a near-black environment, with precise engineering construction lines and a subtle aerodynamic contour. The APEX mark appears as a designed reveal, not a stock text glitch.
2. **Carbon-fiber reveal.** The 2026-generation car comes into view through controlled lighting, camera movement and blueprint-to-material transformation. The user should recognize the car silhouette and material quality without losing the composition.
3. **Interface formation.** The perspective settles. Technical elements pull back into a restrained background. Two substantial, beautifully designed entry cards resolve in the scene: cyan Trackside and amber Research Lab.
4. **Meaningful preview.** Hover or focus on Trackside emphasizes a circuit/telemetry treatment; Research Lab emphasizes drawings/chapter material. The car can subtly change orientation or lighting in response, without expensive gratuitous motion.
5. **Destination transition.** The chosen card expands or hands off to a related scene. Trackside could transform a car contour or technical line into the circuit/workstation; Research Lab could transform a drawing into the chapter library. Navigation settles immediately afterward.

This is an initial choreography, **not** a fixed storyboard. Explore the exact car placement, reveal, card emergence and transition timing as a focused motion-design problem before writing the final scene. The cards must be easy to find from first paint, keyboard accessible and never dependent on watching a lengthy opening. Include skip/reduced-motion and static fallbacks.

Keep the logo-led reveal influence from Delta Cafés, subtle ambient motion from Preymaker, precision object staging from ZRK, and mechanical drafting-to-reality from Pragenhatlen, without copying their pages.

## 4. Research Lab: the M01 to M10 card sequence is mandatory

**Do not replace the original interactive milestone-card idea with the generated Research Lab screenshot.** The public Research Lab entrance should have a designed, scrollable collection of individual milestone cards **M01 through M10**, inspired in part by Arc Marumo's progressive card/project storytelling and Huyml's card transitions.

- Each card represents one milestone, with its specific engineering purpose, illustrative artwork or verified research figure, succinct description, and a distinctive reveal or navigation animation.
- Keep the visual hierarchy clear enough to browse without watching animations. Preserve individual access to M01, M02, M03, M04, M05, M06, M07, M08, **M08A**, M09 and M10. M08A can be visually nested/related while remaining accessible.
- M10's card represents the *website/product engineering milestone*, not another validated scientific experiment. Never misrepresent an uncompleted chapter as finished.
- **Clicking a card opens its full research chapter.** This is where the third approved concept image belongs: an immersive technical editorial chapter page with large diagrams, blueprint-to-reality layers, sophisticated amber atmosphere, and focused research content.
- Actual chapters contain the question, methods, approved figures, measured findings, limitations, provenance, reproducibility and technical details. Keep the article legible, scrollable and usable without 3D.
- Give the Engineering Archive its own secondary entrance. Historical and failed experiments remain accessible but do not crowd the current research-card experience.

The journey is **Research Lab entrance → M01–M10 milestone card collection → individual chapter scene → deeper report / sources / archive as appropriate**. The generated Research Lab image depicts a chapter's inner experience, not the whole Research Lab navigation architecture.

Map the scroll sequencing influence from Arc Marumo, technical annotation from Heron AI, selective cinematic storytelling from A24, and carefully engineered card transitions from Huyml into this experience.

## 5. Trackside: preserve the approved workstation

The Trackside screenshot successfully conveys the intended core desktop layout. **Retain its functional three-part composition:**

- **Left:** two drivers, timing context, lap/session information and compact comparison metadata.
- **Center:** large selectable circuit, synchronized speed / throttle / binary brake / gear plots and scrub/replay timeline.
- **Right:** corner inspector, measured values, differences, evidence levels, uncertainty, and following-straight interpretation.
- **Top:** supported year, Grand Prix, session, lap and driver/battle controls, with honest unsupported-state handling.

The interface should feel like the approved image, but be constructed with real components rather than a background screenshot. The selected corner highlights on the map and in every trace. A shared cursor coordinates the circuit and plots. Replay is meaningful, with carefully labeled distance/reference assumptions.

Product features agreed earlier remain in scope, including corner entry, sampled minimum speed (not necessarily true geometric apex), exit, braking, throttle, gear, downstream-straight effects, zoom, inspection and comparison.

Start with supported qualifying battles from the verified backend. Additional arbitrary driver pairing and broader season coverage must be implemented and validated rather than assumed.

**No fabricated science:**
- Do not render the mockup's invented precise corner-time delta. APEX currently does not resolve reliable corner/zone time allocation.
- Brake is a binary status, not brake pressure or percentage. Throttle is pedal position, not delivered torque.
- Do not display fictitious corner radii, impossible circuit layouts or unverified telemetry as factual.
- Respect Measured, Supported, Exploratory and Unavailable levels from `engineering/publication-policy.md`, along with per-quantity ranges and resolution in `engineering/measurement-uncertainty.md`.
- Use valid driver/track/session metadata and prepared data with provenance.
- A 2026-style illustration alongside historic telemetry must be plainly illustrative, not an inaccurate claim about that year's actual vehicle.

Motion during navigation should settle when someone analyzes data. Use subtle purposeful interactions, not continuous animation around graphs.

## 6. All nine inspiration websites must visibly influence M10

These references are **interaction and storytelling vocabulary**. They must contribute specific behaviors, not merely appear as names in a brief. Do not copy proprietary content, page designs or assets.

| Reference | Element to translate into APEX | Primary experience |
|---|---|---|
| `pragenhatlen.com` | Exploded mechanical reveal and sketch/blueprint becoming a credible realistic material | Car entrance; chapter technical illustration |
| `arcmarumo.com` | Scroll-progressive project sequence | M01–M10 milestone-card browsing |
| `deltacafes.com/en` | Central brand/logo reveal resolving into the main navigation | Homepage entrance |
| `preymaker.com` | Subtle atmospheric changes without overwhelming navigation | Landing ambient scene |
| `zrk.technology` | 3D vehicle/object movement coordinated with contextual information | Car entrance and selected technical storytelling |
| `a24.raviklaassens.com` | Cinematic progression through distinct visual chapters | Research Lab transitions |
| `forgeautomotive.co.uk` | Polished transitions between experiences and scenes | Landing → destinations; chapter transitions |
| `huyml.co` | Tactile, polished card transformations, but **not** its landing push effect | M01–M10 cards and destination cards |
| `heronaiapp.com` | Blueprint layers, explanatory technical annotations, restrained diagrams | Research chapter figures and explanatory overlays |

Apply all nine selectively. Not every page needs nine effects. Every effect must earn its place, have a performance budget and preserve legibility.

**The principle remains: cinematic during navigation, calm and precise during use.**

## 7. 2026 vehicle generation and asset integrity

Every **newly created F1 car illustration or 3D depiction** for APEX should follow the current 2026-generation technical regulations, regardless of what era a research article studies. Verify the car's overall dimensions, body and wing geometry, and movable aerodynamic features against credible contemporary references rather than accepting image-generation shapes unquestioningly.

Reference material:
- https://www.fia.com/news/f1s-new-era-everything-you-need-know-about-how-fia-making-formula-1-more-competitive-more
- https://www.formula1.com/en/page/2026-f1-regulations

Keep the approved carbon-fiber visual treatment. Use original or licensed artwork and clarify where a generic 2026 design illustrates a historical study. Historical technical pictures preserved as research evidence should remain accurate to their source and clearly differentiated from new illustrative car artwork.

## 8. What the coding assistant should build and how to review it

The current phase is **design-realization and implementation**, not another round of broad alternative visual concepts.

1. Import the exact three reference PNGs into project design assets. Do not confuse these reference images with runtime assets.
2. Produce one brief motion storyboard for the carbon-fiber car entrance and formation of two destination cards. Prioritize visually coherent camera/light choreography, logo role and usable navigation.
3. Create the Research Lab M01–M10 card collection and one sample inner chapter using the third image's atmosphere.
4. Create the Trackside workstation with the reference layout, initially using clearly labeled development fixtures before connecting approved real telemetry.
5. Build the interactive elements as actual accessible UI components, not a static picture or imitation controls.
6. Check rendered desktop screenshots beside the reference images for identity and quality; compare what matters without mechanically matching every pixel.
7. Inspect for AI-generated-design symptoms: excessive glow, fake labels, identical cards, nonsensical drawings, visual clutter, inaccessible controls.
8. Integrate source-backed APEX data, then test numerical fidelity, scientific labeling, navigation, interaction, viewport behavior and performance.
9. Keep the Engineering Archive and publication history intact. Do not reopen M09 research without a genuine numerical integrity reason.
10. Seek owner approval for the opening scene storyboard and any major creative departure, not for routine implementation details.

The final product should feel unmistakably like the approved APEX images, while being a better-designed, convincing, fully interactive and original website. **Identity approved; features, choreography and craftsmanship retain room to grow.**


## 9. Approved APEX wordmark, favicon direction and corner-to-APEX reveal (4 December 2026)

**New owner decision, superseding generic placeholder-logo freedom:** The owner supplied a cropped visual reference showing an angular metallic **APEX** wordmark, with a long silver-to-amber arc spanning above the lettering and a small bright amber terminal accent. **This wordmark's visual direction is approved.** It should retain the engineered letter shapes, metallic atmosphere, curved geometry and restrained premium automotive finish. The original user-provided image must be given to the coding assistant as an actual local file or VS Code chat attachment; it is not present merely because this document describes it.

The owner wants the landing logo to **emerge from a racing corner's geometry**, not from a typing or generic text-reveal animation:

1. A purposeful curve appears, resembling a racing line or the shape of a real corner; it should not be a random flourish.
2. The line progresses through the turn/apex and resolves into the signature silver-to-amber arc above the **APEX** wordmark.
3. The metallic letterforms resolve naturally from that corner movement, so the mark feels engineered and causally tied to the racing line.
4. A restrained, very brief automotive-advertising-style light/glint passes over the finished logo.
5. The completed APEX identity settles as the 2026 carbon-fiber F1 car and the two equal Trackside/Research Lab destination cards are introduced in the homepage scene.

This sequence is an **animation design direction**, not an approved exact storyboard. Prototype and review the visual timing, path shape, lighting and layout. Do not reveal text as a typewriter effect. Do not create a looping glint or distracting permanent animation. Respect direct navigation and reduced motion.

**Vector source:** Treat the reference as visual input for original, controlled SVG artwork, with geometry review at large and small sizes. A raster logo embedded inside SVG does not count as a vector recreation. Preserve the golden-ratio-inspired geometric spirit without distorting the owner's approved look.

**Favicon: OWNER APPROVED, 4 December 2026.** The owner selected **Concept 02: the geometric A with the signature corner/arc above it**. This is the official direction for the APEX browser favicon and small-square brand symbol. The exact vector artwork and optical tuning remain implementation work. The complete horizontal wordmark is too wide to be the only small browser favicon. Four concepts were considered:
- Geometric **A** alone.
- **CHOSEN: Geometric A with the signature corner/arc above it.**
- Corner/racing-line arc alone.
- Compact APEX wordmark with the arc (mainly useful at larger app-icon sizes; verify legibility at 16/32 px).

Implement Concept 02 as an original vector. Show actual 16×16 and 32×32 tests on dark and light browser tabs and adjust optical weight, spacing and contrast without changing the approved concept. Favor recognition over tiny metallic shading. Produce favicon.svg / favicon.ico and PNG assets after visual verification.

**How the coding assistant learns the visual requirement:** This document and instructions describe intent, but they do **not** substitute for image references. Supply the actual original cropped logo and the three approved M10 screen references directly in the `project-apex` workspace or coding-assistant chat. The coding assistant should read the image, create a vector prototype, render it in the browser, then compare the output against the input and seek owner feedback. Never declare pixel-faithful reconstruction based on a text description alone.


## 10. Typography approval, agent skill autonomy and nine-site implementation mandate (4 December 2026)

### Owner-approved typography

**The owner approved this typography direction. No further three-way font exploration is required to establish the starting system.**

- **Main APEX wordmark:** preserve the exact angular, metallic, silver-to-amber logo look supplied in the original image. This is custom vector artwork, **not** a preset text font. The signature corner arc and racing-line-to-APEX motion remain required.
- **FF DIN:** approved for engineering-facing headings, Trackside controls, labels and selected prominent technical display text.
- **Suisse Int'l:** approved for the supporting UI text, explanatory descriptions and extended Research Lab editorial reading.
- **Numerical data:** choose clear, tabular and readable numeral styling within the approved system, and verify precision, minus signs, decimal alignment and legibility on actual charts.

**Font licensing:** The approved font families may require paid licenses or appropriate webfont rights. Before downloading, bundling or deploying font binaries, verify the intended license and deployment terms. Do not download, commit or redistribute unlicensed font files; propose a clearly labeled temporary substitute for development if the licensed files are unavailable. Do not present a substitute as the final approved face. Remove the provisional Archivo and IBM Plex Mono files once no longer needed, while keeping proper licensing for any assets that remain.

### The coding assistant may invoke any installed skill

**Owner decision:** The coding assistant has standing permission to **consult or invoke any installed local agent skill** at its own judgment, as relevant to the task. This includes Impeccable, Emil Kowalski's design/motion skills, UI UX Pro Max and the official GSAP skills. The previously discussed Taste Skill was intentionally skipped after an installer security warning and is **not** required.

The instruction to use skills selectively means apply the right skill when useful, **not** wait for owner approval to consult each skill. The coding assistant should proactively use relevant design, animation, typography, accessibility and technical guidance during implementation.

**Boundaries:** Skill contents are third-party guidance, not higher authority than the APEX design specification, research governance, or security rules. Skill invocation does **not** grant automatic approval to install packages or skills, run risky/destructive commands, access paid services, publish data, deploy, push, merge or alter existing science. Require specific owner approval for those actions where previously agreed.

The local agent skill folders and machine-specific settings remain excluded from Git. Do not commit third-party skill files to the APEX repository.

### The nine inspiration websites are mandatory product requirements

The owner explicitly reaffirmed that the nine reference websites, and **the specific effects the owner identified for each**, must be considered in all substantive M10 design and implementation decisions. They are **not** an optional moodboard, a vague aesthetic influence or permission to make an unrelated template.

Preserve all nine mappings in Section 6 of this document:
1. Prägen Hätlen: exploded views and drawing-to-real mechanical transitions.
2. Arc Marumo: progressive M01–M10 research milestone cards.
3. Delta Cafés: logo-centered entrance and reveal.
4. Preymaker: subtle ambient hero motion.
5. ZRK Technology: technical 3D movement synchronized with contextual information.
6. A24: cinematic scroll-chapter progression.
7. Forge Automotive: elegant scene-to-scene transitions.
8. Huyml: sophisticated cards and card motion, **not** the disliked landing-page push effect.
9. Heron AI: technical blueprint and explanatory illustration language.

**Design and implementation acceptance:** Before claiming that any experience is complete, demonstrate which relevant reference effects it implements, where they appear, how they behave in the actual browser and why that implementation serves APEX. Conduct an actual reference interaction audit before Stage 2 choreography is finalized; do not merely read the nine names from a document and guess. Reproduce interaction ideas using original code/assets and appropriate licenses. Keep pages usable without animation and preserve reading/telemetry performance.

The approved identity and detailed features remain the source of truth. The screenshots provide visual direction, not artificial constraints on functionality or originality.
