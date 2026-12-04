# M10 | Stage 2 Plan: Cinematic Homepage

Status: **proposal for owner review** (4 December 2026). Nothing in this document is implemented yet.

## Inputs

- **Approved visual references:** `design-references/m10/` 01 (landing), 02 (Trackside) and 03 (Research Lab inner chapter), plus the logo, 04.
- **Approved direction:** `approved-visual-direction.md` §3, §6, §7, §9 and §10.
- **Nine-site audit:** `inspiration-audit.md`.

It answers `approved-visual-direction.md` §8, item 2: "one brief motion storyboard for the carbon-fiber car entrance and formation of two destination cards".

## 1. The idea in one sentence

**A single racing line draws a corner, its apex becomes the APEX mark, and the same drafting-to-material change then reaches the letters, the car and both destination cards.**

Three ideas carry the whole homepage and make it APEX's own rather than a template:
- **The corner line and its apex.** This is the project's subject, qualifying margins decided in corners.
- **The arc.** The logo's signature curve is reused as the Research Lab card track and as the reveal mask in chapters.
- **Drafting to material.** Engineering drawing becomes the real object.

## 2. Non-negotiable rules for the entrance

1. **Usable from the first frame.**
   - The two destination cards and the header are rendered on the server in their final layout and are clickable and focusable from the first frame.
   - The intro changes only how they look: at first paint they are in a "drafted" state with hairline frames and full-contrast labels.
2. **Never in the way.**
   - Any key, pointer, wheel, touch or focus input resolves the intro to its final state within 150 ms.
   - It plays once per browser session (`sessionStorage`); later visits start settled.
3. **Reduced motion is a designed state.** Under `prefers-reduced-motion: reduce` the page opens settled, with at most a 200 ms opacity fade of the car. There is no line drawing and no glint.
4. **No layout shift.** Only `transform`, `opacity`, clip paths, SVG stroke properties and shader uniforms animate, and nothing resizes.
5. **Restraint.**
   - One glint, and it never loops. No bloom, no particle fields, no continuous glow.
   - The idle light drift is slow, pausable, and stops when the page is hidden or the stage is off screen.
6. **Integrity.**
   - No numbers, telemetry or labels that imply measurement.
   - The corner is an illustration, and the car is labelled as illustrative 2026-regulation artwork wherever context could suggest it is a specific team's car or a studied car.

## 3. Storyboard (desktop, first visit in a session)

Times are from first paint. Overlaps are deliberate: each beat starts before the previous one ends.

| Time (s) | Beat | What moves | What stays still | Reference |
|---|---|---|---|---|
| 0.00 | **First paint** | Nothing. Graphite and navy field, faint drafting grid with ruler-tick frame. Cards in drafted state (readable). Car poster at about 8 % exposure. | Everything | Heron AI frame language |
| 0.15–1.05 | **The corner** | One fine silver line draws a corner from the left: approach straight, turn-in, **apex**, exit. The geometry is a late-apex line, illustrative only. At about 0.65 s, as the line passes the apex, a small amber point appears there. | Cards, car | Owner concept §9 |
| 0.95–1.65 | **Corner becomes arc** | The view pulls back and rotates so the segment through the apex lies where the logo's arc sits. Both straights retract, so only the arc remains. The stroke takes on the logo's silver-to-amber gradient, and **the amber apex point travels along the arc to become the mark's amber terminal.** | Cards, car | Owner concept §9; Delta centring |
| 1.20–2.40 | **Construction** | Faint construction lines from reference 04 appear at about 12 % opacity behind the mark, then fade out. | – | Reference 04 |
| 1.35–2.05 | **Letters resolve** | A, P, E and X draw as outlines from the A outwards (70 ms stagger), then fill with the metal material (about 250 ms each). No typewriter effect and no letter-by-letter typing. | Cards, car | Prägen Hätlen drafting to material |
| 2.05–2.55 | **Glint** | One soft specular band crosses the letters in the arc's direction, once (500 ms, ease in-out). | Everything else | Approved §9 |
| 2.00–2.90 | **Car** | A key light sweeps from the rear of the car to the front. Behind the sweep the car is a hairline edge drawing; in front of it, carbon. One clipping plane moves along the car's length. | Mark | Prägen Hätlen; Forge cars from dark |
| 2.30–2.80 | **Cards materialise** | Both cards at once, mirrored from the centre: frames tighten, surfaces fill, the accent corner ticks draw in, and imagery fades up (kerb texture for Trackside; the car's edge drawing for Research Lab). | Mark, car | Prägen Hätlen; Huyml card states |
| 2.90 onwards | **Idle** | The key light drifts very slowly across the carbon weave (one 24 s cycle, seamless). A pause control sits in the stage corner. | Grid, mark, cards | Preymaker |

**Total time to settled: about 2.9 s.** The cards can be clicked from 0 s.

### Where the wordmark rests (decision D4; recommendation A)

- **A. Hero heading (recommended).** The mark shrinks into its resting place above the car and stays as the page's `h1` (an SVG titled "APEX"). The header mark is hidden on the landing page until the hero mark scrolls out of view, then takes over. This is a scroll-linked handoff in Delta's spirit, and the page never shows two marks at once.
- **B. Delta handoff.** The centred mark moves into the header with GSAP Flip, and the hero then leads with the car and a tagline. This is closer to Delta, but the landing page loses its strongest identity element.

### Hover and focus preview

The preview is identical for hover and `:focus-visible`, lasts about 300 ms and can be interrupted. Touch devices get no hover state.

- **Trackside:** a cyan racing line draws across the card's circuit fragment, and the car's key light cools slightly.
- **Research Lab:** amber drafting lines draw across the card's drawing, and the key light warms slightly.
- **Both cards:** they rise 2 px and their hairline frames tighten. They never scale, so the two cards stay equal.

### Destination transition (Forge Automotive influence)

1. **Click.** On click, the card's frame becomes an inset frame filling the viewport less about 6 % margins (350 ms). It then expands to full bleed (300 ms) while the route changes. The route is prefetched, so navigation is not delayed by the animation.
2. **Trackside arrival.** Its three panels arrive from their own edges: drivers from the left, the inspector from the right, the circuit and traces from the centre.
3. **Research Lab arrival.** The card arc forms (Stage 3).
4. **Back and forward.** These cut instantly or reverse in 250 ms or less; they never replay the intro.

**Mechanism.** The browser View Transitions API is now usable: the bundled Next.js 16.5 docs (`app/guides/view-transitions.md`) say view transitions work in the App Router without configuration. GSAP Flip is the fallback. The choice is made after a one-day spike, measured on Chrome and Safari.

## 4. Technology roles

| Tool | Role in Stage 2 | Why |
|---|---|---|
| **GSAP 3** with `@gsap/react` (`useGSAP`) | One master timeline for the intro. DrawSVG for the corner and letter strokes; Flip for the card expansion (and option B handoff); `gsap.matchMedia()` for reduced motion; `timeline.progress(1)` for skipping. ScrollTrigger is reserved for Stage 3 and the optional corner-anatomy section. | Timeline control, interruption and cleanup. GSAP's docs list DrawSVG, MorphSVG and SplitText as included in GSAP's core, and Webflow's announcements say all plugins are free for commercial use under GSAP's standard "no charge" licence. **Read the licence text before adding the dependency.** |
| **Three.js** | Rendering engine: physically based carbon material (clearcoat over a twill-weave normal map), GLTF loading with Draco or Meshopt compression, KTX2 textures, one environment map, clipping-plane reveal. | Mature, documented, and used by three of the audited sites. |
| **React Three Fiber v9** | Declarative scene inside a client component, loaded with `next/dynamic` after first paint. `frameloop="demand"`, so frames render only during the intro sweep and the idle drift. | R3F v9 pairs with React 19 (confirmed in the R3F docs); this project runs React 19.3. Render-on-demand keeps idle cost low. |
| **SVG** (hand-built) | Wordmark, arc, corner line, construction lines, card frames and favicon. | Crisp at any size, accessible, a few kilobytes, and animatable stroke by stroke. |
| **Skills** (invoked during implementation) | GSAP official skills (react, timeline, plugins, performance); Emil Kowalski skills (choreograph, animate, review and performance) for overlap, easing and interruption; Impeccable craft floor and critique, plus its motion reviewer; UI UX Pro Max as an accessibility cross-check. | **Precedence:** the APEX references and this plan override generic skill suggestions. |

**GSAP drives R3F without React re-renders.** Timelines tween refs and shader uniforms directly, and R3F's `invalidate()` requests a frame.

**Dependencies need owner approval (decision D2):**
- `gsap`, `@gsap/react`, `three`, `@types/three`, `@react-three/fiber@9`.
- `@react-three/drei` is **not** proposed at first; three's own loaders are enough.

## 5. The car (decision D3)

The car is the largest dependency and the largest risk. §7 requires 2026-regulation geometry, verified against FIA sources, with original or licensed artwork. The audit shows the best object-led sites use **pre-rendered** sequences for photoreal objects (Prägen Hätlen, ZRK), and real-time WebGL only for simple textured objects.

| Route | Quality | Interactivity (hover light, sweep) | Licensing risk | Effort |
|---|---|---|---|---|
| **1. Original model** (owner or commissioned modeller, Blender) built from FIA 2026 references | Highest authenticity | Full | None (APEX owns it) | High; external time or cost |
| **2. Licensed marketplace model** (generic, no team livery or trademarks) | Varies; 2026-accurate generic models are scarce | Full | The licence must explicitly allow inclusion in a publicly served real-time web app, where the file is technically downloadable | Medium |
| **3. Pre-rendered sequence** from route 1 or 2 | Highest image quality | None beyond scrubbing | As the source model | Medium; heavy assets |

**Recommendation.**
- Secure geometry by route 1, or route 2 if a suitable licence is found.
- Render real-time on capable desktops, with a matching pre-rendered poster on mobile, on low-power devices and when WebGL is unavailable.
- I can build all the scene infrastructure (lighting, carbon material, clipping reveal, poster fallback) against labelled stand-in geometry that never ships. **I cannot produce a convincing 2026 car model myself.**

**Before shipping, the geometry is checked against:**
- https://www.fia.com/news/f1s-new-era-everything-you-need-know-about-how-fia-making-formula-1-more-competitive-more
- https://www.formula1.com/en/page/2026-f1-regulations

The check covers overall proportions, the movable front and rear wing elements, and wheel and tyre proportions. No dimension is assumed from memory.

**Supporting assets that cost nothing:**
- The carbon twill normal and roughness maps are authored procedurally in the repository.
- The studio environment map comes from a CC0 source such as Poly Haven; its licence is recorded beside the file.

## 6. Fallback ladder

| Condition | Experience |
|---|---|
| WebGL 2 available, no reduced motion, no Save-Data, at least 4 GB device memory where reported | Full real-time scene and intro |
| WebGL unavailable or failed, Save-Data, low memory, or the narrow-viewport default | SVG intro (or the settled state) plus a pre-rendered car poster from the same camera |
| `prefers-reduced-motion: reduce` | Settled composition; poster or a static real-time frame; no drift |
| JavaScript unavailable | The server-rendered settled page, fully navigable |

## 7. Performance budgets (acceptance targets)

These are the measurements Stage 2 will be accepted against. They are targets, not yet measured results.

| Metric | Target |
|---|---|
| LCP (a server-rendered element: the wordmark or the car poster) | ≤ 2.5 s, simulated mid-tier mobile on a throttled connection |
| CLS during and after the intro | ≤ 0.01 |
| Interaction latency on cards during the intro | Navigation starts on the first click; INP ≤ 200 ms |
| Intro JavaScript (GSAP and plugins) | Loaded with the landing client component; measured and reported |
| 3D chunk | Loaded after first paint and never blocks LCP; GLB ≤ 4 MB compressed; triangle and texture budgets set once the model is known |
| Frame rate | 60 fps target during the intro on a desktop with integrated graphics; drift capped at 30 fps; device pixel ratio clamped to 1.75 |
| Idle | No rendering while hidden or off screen; verified with a Playwright trace |

## 8. Wordmark and favicon

### Wordmark

- **Not traced.** Reference 04 is an 8 KB WebP, too small to trace, and tracing would only copy raster artefacts.
- **Built.** Each letter is constructed as SVG geometry on a recorded construction grid:
  - the open Λ-shaped A without a crossbar;
  - the angular P;
  - the E as offset bars;
  - the slashing X;
  - the long arc with its amber terminal.
- **Measured.** Slant angle, bar offsets, arc radius and extent are taken from the reference and recorded in comments, as in the Stage 1 file.
- **Approved.** A Playwright screenshot overlays the new mark on reference 04 at 50 % opacity, and the owner approves the static mark before any animation uses it.
- **Metal.** A multi-stop vertical gradient with faint brushed bands. The glint is a separate masked layer, so the static mark needs no animation.

### Favicon (Concept 02, owner approved)

- **Source.** The A and the arc with its amber terminal, from the same vector source.
- **Small sizes.** At 16 px the arc gradient becomes solid silver with a solid amber terminal, and the legibility is checked.
- **Files**, using the App Router conventions confirmed in the bundled docs:
  - `app/icon.svg`, with a `prefers-color-scheme` rule inside the SVG for light and dark browser chrome;
  - `app/favicon.ico` at 16, 32 and 48 px, generated locally with Pillow from the project `.venv`, so no new npm dependency;
  - `app/apple-icon.png` at 180 px.
- **Review.** Renders at 16 and 32 px on dark and light tab backgrounds, shown side by side for owner approval. The Stage 1 `app/icon.svg` is replaced.

## 9. Higgsfield evaluation (no media generated)

**What it is.** A paid, credit-based platform that generates images and video using several models.

**Plans and terms.**
- Higgsfield's own pricing post lists Starter at $15/month (200 credits), Plus at $49/month (1,000) and Ultra at $129/month (3,000), each with commercial use.
- Third-party summaries quote different figures and say prices vary by region, so **check the live pricing page before any decision.**
- The terms reportedly grant Higgsfield a licence to use inputs and outputs for training. Do not upload unpublished APEX artwork, such as the logo before launch, without accepting that.

| Candidate asset | Verdict | Reason |
|---|---|---|
| The car (hero) | **No** | Generated vehicles do not reliably follow 2026-regulation geometry and can reproduce team liveries or trademarks. They cannot be lit interactively or kept consistent between shots, which conflicts with §7 asset integrity. |
| Logo animation | **No** | It must be a crisp, small, accessible vector. |
| Card imagery (kerb close-up, carbon macro) | **Not needed** | A photograph the owner holds rights to, or a render from APEX's own scene, is more defensible and stays consistent with the car. |
| Atmospheric plates (haze, light through fog) for the Research Lab entrance or chapter backgrounds | **Possible, low value** | Real-time light drift already covers the atmosphere. |

**Recommendation: no Higgsfield spend in Stage 2.**
- Reconsider in Stage 6 for at most one or two atmospheric plates, and only if a review finds a gap that real-time rendering cannot fill.
- That needs budget approval, and the imagery must be labelled as generated, never as data or a real car.

## 10. Implementation sequence and review gates

1. **Static identity.** Vector wordmark and favicon set. **Owner gate:** the static mark beside reference 04.
2. **Intro without 3D.** Corner, arc, letters, glint and card materialisation in SVG and DOM, with skip, once per session, reduced motion and the poster placeholder.
   - New Playwright tests:
     - a card click at 100 ms navigates;
     - a keypress settles the intro;
     - under emulated reduced motion no tweens run and the settled state shows;
     - `sessionStorage` suppresses a replay;
     - CLS measured with `PerformanceObserver` stays ≤ 0.01.
3. **Scene.** After the car decision: scene scaffold, carbon material, clipping-plane reveal, idle drift with pause, and fallback tests (WebGL disabled).
4. **Hover previews and destination transitions,** after the View Transitions spike.
5. **Corner-anatomy section,** only if decision D6 approves it.
6. **Review.**
   - Impeccable critique and polish; motion review by the Emil Kowalski and Impeccable motion reviewers; budget checks with Playwright traces.
   - Optional Codex review of performance and accessibility.
   - **Owner gate:** visual review in a real browser against reference 01.

Stage 2 does not touch Research Lab cards (Stage 3) or telemetry (Stages 4 and 5).

## 11. Missing assets, licensing and owner decisions

**Missing assets**
1. A 2026-regulation car model (decision D3).
2. Licensed FF DIN and Suisse Int'l web fonts (D7).
3. The kerb image for the Trackside card: a photograph the owner holds rights to, a licensed photograph, or a render (D11).
4. A CC0 environment map, which I can source and record myself.

**Licensing notes**
1. **GSAP:** read the standard "no charge" licence text before installation.
2. **Fonts:** web licences are usually priced by pageviews. The licence holder and tier must be recorded before the substitutes are replaced.
3. **Higgsfield:** paid plans only for commercial rights, and its terms reportedly allow training on outputs.
4. **Car model:** the licence must permit publicly served real-time web use.

**Decisions for the owner**

| ID | Decision | Recommendation |
|---|---|---|
| D1 | Approve the Stage 1 commit (`stage-1-completion.md`), including `design-references/m10/` (about 5.9 MB) | Approve. §8 item 1 asks for the references to be in project design assets. |
| D2 | Approve the Stage 2 dependencies (§4) | Approve gsap, @gsap/react, three, @types/three, @react-three/fiber@9 |
| D3 | Car source: original or commissioned, licensed, or pre-rendered | Original or commissioned if feasible; real-time on desktop plus a poster elsewhere |
| D4 | Wordmark resting place | A: hero heading |
| D5 | Higgsfield budget | None in Stage 2 |
| D6 | Homepage corner-anatomy section (ZRK influence) | Yes, but as a separate later step after the intro is approved |
| D7 | When to buy the FF DIN and Suisse Int'l web licences | Before public deployment; substitutes until then |
| D8 | Add a GitHub Actions job for `web/` (lint, typecheck, build, Playwright) | Yes, at the start of Stage 2 |
| D9 | Unknown chapter routes return 200 with `noindex` (streamed not-found) | Accept for now; revisit before deployment |
| D10 | Confirm the origin of reference 04 and the owner's rights to the approved logo concept | Needed before the vector mark is published |
| D11 | Trackside card imagery source | A render from the APEX scene, or a photograph the owner holds rights to |

## Sources consulted for library and pricing facts

- React Three Fiber installation docs (v9 pairs with React 19): https://github.com/pmndrs/react-three-fiber/blob/master/docs/getting-started/installation.mdx
- GSAP docs, plugins included in core: https://gsap.com/docs/v3
- Webflow, "GSAP becomes free": https://webflow.com/blog/gsap-becomes-free
- GSAP standard licence: https://gsap.com/community/standard-license/
- Higgsfield pricing explained: https://higgsfield.ai/blog/higgsfield-pricing-explained
- Higgsfield pricing page: https://higgsfield.ai/pricing.md
- Next.js 16.5 bundled docs: `web/node_modules/next/dist/docs/app/guides/view-transitions.md` and `app/api-reference/file-conventions/metadata/app-icons.md`
