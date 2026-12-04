# M10 | Approved Visual Direction

**Status: VISUAL DIRECTION APPROVED, 4 December 2026**

I have approved the three generated APEX concept screens as the authoritative visual targets for the M10 website. I want to reproduce their actual appearance and composition as faithfully as possible, then make the experiences interactive. They are no longer brainstorming references or requests to explore alternative designs.

This document is a design-fidelity contract, not an instruction to treat fabricated text in the images as research data.

## Canonical visual references

The approved full-resolution PNGs are preserved in the companion ChatGPT package `APEX_M10_Approved_Visual_References.zip`. These files must be copied into a suitable project design-reference folder before frontend implementation. This documentation alone does not mean that the PNGs are already present in Git.

1. `01_Landing_Approved.png`: APEX cinematic landing experience.
2. `02_Trackside_Approved.png`: dark, professional telemetry workstation.
3. `03_Research_Lab_Approved.png`: blueprint-driven engineering research environment.

Do not replace these screenshots with generic UI templates, alternate visual explorations or unrelated moodboards. Use them as the primary target in every desktop visual review.

## Global visual language

- Near-black graphite and deep navy backgrounds, with subtle engineering grids and layered technical texture.
- Metallic silver and warm-white text, fine instrument-like outlines, restrained depth and high-precision spacing.
- Electric cyan and warm amber as the two dominant accents, matching the reference images. Derive initial production tokens from the reference PNG pixels, then refine by visual comparison rather than inventing a new palette.
- Carbon-fiber finishes, blueprint drafting lines, aerodynamic contours, measured glows and realistic technical object materials.
- APEX wordmark styled like the approved metallic angular mark. Recreate it as an original reusable vector identity. Golden-ratio construction may guide proportions, but must not change the approved feel.
- Crisp, restrained typography for data displays; editorial technical typography for Research Lab. Match the reference hierarchy.
- Interfaces should be clean and useful despite their visual richness. Animations settle when readers start analyzing or reading.
- Responsive layouts and accessible text contrast. Motion respects reduced-motion preferences.

## Landing page: faithful composition

The landing reference establishes the hierarchy:
- APEX metallic wordmark and precision drafting geometry in the upper visual area.
- An atmospheric 2026-generation F1 engineering vehicle form, rendered in a realistic premium material treatment.
- Two clearly presented, equally important destinations, Trackside in cyan and Research Lab in amber.
- A direct route into either experience without a forced long animation.
- Cinematic wireframe-to-object or sketch-to-material transitions during entry and navigation, with a functional static fallback.

Do not replace this with a generic centered hero card, a racing-news template or a conventional marketing landing page.

## Trackside: faithful composition

The approved reference is a three-region desktop workstation:
- Left: driver cards, identifying lap/session information, compact official timing and comparison context.
- Center: selectable circuit visual, synchronized telemetry charts and a playback timeline.
- Right: focused corner inspector with measurement rows, differences, units and measurement context.
- Top: efficient selectors and controls for supported year, Grand Prix, qualifying battle and replay.
- Speed, throttle, binary brake status and gear are the essential aligned views.
- Clicking a corner focuses the plots, updates the inspector, and highlights the corresponding circuit region.
- Scrubbing a common reference station updates the map cursor and synchronized plots.
- Derived ranges, missing values and method sensitivity must be presented legibly without visually overwhelming the user.

Use verified outputs of the existing APEX engine. The illustration includes placeholder or scientifically unsupported values that must **not** become product claims:
- Do not display a precise corner-time delta, such as the concept's `-0.012 s`, when corner-time allocation is unavailable.
- Brake is binary on/off in the available public car feed, not a measured brake-pressure percentage.
- Do not present illustrative corner radii, track geometry or other fictitious geometry as measured facts.
- Never show a direction or value for an Unavailable comparison. A comparison within resolution should say no resolved difference.
- Historic driver/session metadata must remain accurate. The interface theme colors do not establish actual driver or team colors.

Sources of truth: `engineering/measurement-uncertainty.md`, `engineering/publication-policy.md`, the current research tables, and APEX's recorded provenance.

## Research Lab: faithful composition

- Match the approved dark technical editorial atmosphere, with warm amber highlights and select parchment-like drafting inserts.
- An atmospheric explorable engineering image spans a substantial part of the reading view.
- Blueprint overlays, exploded component diagrams and blueprint-to-real transitions give chapters their visual identity.
- Provide navigation to individual M01 through M09 chapters, with M08A accessible, and keep the current chapter clearly selected.
- Preserve legible scientific figures, methods, results and limitations. The interactive chapter sequence should not obstruct normal reading.
- Engineering Archive exists as a distinct secondary section, not the center of the current Research Lab presentation.
- Historical or schematic vehicle depictions must comply with the separate 2026 vehicle-art rule below.

## 2026 F1 car art rule

**Every newly created depiction of a Formula 1 car in this website uses the current 2026 regulation generation**, regardless of whether the surrounding chapter studies earlier seasons.

Verify silhouette and key technical proportions against contemporary FIA/F1 references, especially the smaller/nimbler body concept and the movable front and rear wing elements used for active aerodynamics. Do not depict the obsolete 2022 to 2025 car configuration as if current.

Official references:
- https://www.fia.com/news/f1s-new-era-everything-you-need-know-about-how-fia-making-formula-1-more-competitive-more
- https://www.formula1.com/en/page/2026-f1-regulations

If a 2026-style graphic illustrates a historical session, label it as illustrative and never imply it represents the historical car's exact specification. Vehicle illustrations and 3D assets need original or properly licensed source material. Check appropriate image, trademark and data permissions before public launch.

## Motion reference mapping

These websites are references for behavior, not sources to clone:
- `pragenhatlen.com`: exploded mechanical views and drafting-to-real transitions.
- `arcmarumo.com`: chapter scroll progression, especially Research Lab milestone navigation.
- `deltacafes.com/en`: logo-led introduction and reveal.
- `preymaker.com`: controlled atmospheric motion on landing.
- `zrk.technology`: synchronized 3D engineering object and changing information.
- `a24.raviklaassens.com`: cinematic scroll storytelling.
- `forgeautomotive.co.uk`: sophisticated page and scene transitions.
- `huyml.co`: refined cards and transitions, **not** its landing push effect.
- `heronaiapp.com`: technical blueprints and annotations.

**Cinematic during navigation, calm and precise during interaction.** Never add motion that compromises frame rate, accessibility, or telemetry readability.

## Implementation method and acceptance

1. Add all three approved reference images to versioned design assets before writing the final UI. Their pixel content is a visual target, not a shortcut to a fake static screenshot app.
2. Create a real HTML/CSS/SVG/Canvas interface matching the screens closely. Do not embed the screenshots as backgrounds to simulate functionality.
3. Start with the global design tokens and three static-but-functional page shells, then introduce genuine responsive behavior and interactions.
4. Compare desktop screenshots at matched viewports against the approved references. Review spacing, panel geometry, typography, luminosity, color, detail and visual density.
5. Wire Trackside to measured data and test displayed values against the APEX source records. No mock metrics in the released application.
6. Add cinematic transitions from the approved inspiration references while keeping reading and analysis stable.
7. Validate layout on mobile, keyboard accessibility, reduced-motion behavior and representative browsers.
8. Preserve these references and this approval as source of truth throughout M10. Any major visual redesign requires owner approval.

The design direction is approved. Implementation remains subject to regular engineering and scientific correctness checks.
