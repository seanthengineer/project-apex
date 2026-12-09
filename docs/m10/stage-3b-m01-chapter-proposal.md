# M10 Stage 3B: M01 immersive chapter, design proposal

Status (reconciled 9 December 2026): **built and published at `/research/m01` in commit `f07875a`**, whose message records it as the owner-approved chapter. The text below is the original proposal and is kept unchanged as the design record. The built chapter may differ from it in detail (for example, reading text is set in Times New Roman, per `f07875a`).

Section 7's decisions 1 to 5 are treated as resolved by that approval, but the individual rulings are **not recorded in the repository**. **Decision 6 (committing the two-lap telemetry extract) has no recorded ruling.** The extract was committed in `5fe96fa` and is part of `f07875a`. Confirm or reverse it explicitly; see [HANDOVER.md](HANDOVER.md).

## 1. What M01 actually contains

Sources read for this proposal:
- `research/m01/README.md`, the chapter;
- `assets/figures/README.md`, provenance, units and per-figure interpretation;
- the five published figures, `assets/figures/01` to `05`;
- the generator, `notebooks/03_figure_gallery.py`;
- the website's existing extract, `web/components/research-lab/data/geometry.json`.

| Item | Recorded value (source: `assets/figures/README.md`) |
| --- | --- |
| Session | 2025 Japanese Grand Prix qualifying, Suzuka |
| Laps | VER lap 16, 1:26.983; NOR lap 14, 1:26.995 (both SOFT) |
| Official gap | NOR minus VER = +0.012 s |
| Car samples | 323 per lap; median interval 0.24 s (about 16.6 m at the median) |
| Channels | `Speed` km/h, `Throttle` %, `Brake` boolean, `nGear` integer, `RPM`, position `X`/`Y` |
| Processing | No smoothing or filtering; figure 03 interpolates speed in time onto position timestamps |
| Distance | Per-lap integrated speed: 5,781.9 m (VER) and 5,775.6 m (NOR) against a published 5.807 km |
| Brake flag | On for 36 samples (VER) and 34 (NOR) |
| Speed range | 74 to 325 km/h across both laps |

**Research question (verbatim):** "Which differences in speed, throttle, brake state and gear selection can I describe from public telemetry, before attempting shared-location timing analysis?"

**What M01 concludes, and what it does not.** It established the source channels and visual conventions. It did **not** establish where or why the 0.012 s gap arose. The two distance axes are independent, so equal distance is not the same place. The 12 ms gap is one twentieth of a single median sample interval. That limitation is the reason M02 exists.

**Data available to the website.** The gallery extract already holds every car sample of both laps (speed, throttle, brake, gear, distance), unsmoothed, plus the circuit outline. A speed-coloured path (figure 03) would need the full position samples, exported by the same offline script with the same method. Nothing new needs downloading: the Suzuka session is in the local FastF1 cache.

## 2. The idea: the gap is smaller than the measurement

M01's most honest result is also its most cinematic one. Two laps 12 thousandths of a second apart are recorded by sensors that report about four times a second. The chapter tells that story in order. First the lap, made of measured samples. Then what each channel is, and is not. Then what the two laps share and where they differ. Finally, a drawing to scale of why no telemetry trace can say where 12 ms was gained. It ends by handing the unanswered question to M02.

Nothing in the chapter claims more than the README does. Every number on screen is one already recorded in the two README files.

## 3. Visual direction

**Ground: the gallery's paper, continued (recommended).** The chapter opens out of the M01 plate. It keeps the Research Lab's warm paper (`#edebe5`), graphite ink and hairline drafting. From the approved chapter mood (`design-references/m10/03_Research_Lab_Approved.png`) it takes the layered drawings, annotation and blueprint-to-reality idea, but not its navy ground.

The alternative is the concept image's dark navy and amber chapter room, entered from the light gallery. That gives more atmosphere but less continuity, and it means redrawing every figure for a dark ground. **Decision 1.**

**Inspiration, translated rather than copied:**

| Source | What it lends M01 |
| --- | --- |
| Prägen Hätlen | The exploded view: one lap separates into its five measured channels as layered sheets, then reassembles into the overview figure |
| Heron AI | Hairline annotation: leader lines and small labels name each channel's unit, type and cadence; limitation notes sit on the figure they concern |
| A24 | Cinematic progression: one idea per screen, pinned scenes, and a clear hand-off from scene to scene |

**Colour.**
- VER dark blue `#184f95` and NOR orange `#eb6834`, as in every M01 figure.
- Speed uses its own non-team scale.
- The gallery's amber is too close to NOR's orange to sit beside it on a data figure. In this chapter amber is kept to the page chrome (progress marker, links); annotations are graphite. **Decision 2** if you prefer another accent.

**Type.** DIN (Barlow stand-in) for numbers, units and labels, with tabular figures. Suisse (Inter stand-in) for reading text at 17 to 18 px with a 60 to 70 character measure.

## 4. Storyboard

Each scene is one screen on desktop, pinned while its drawing completes, then released. On a phone the scenes become a normal scrolling article with the same figures, complete and unpinned.

```
 1  ARRIVAL                         2  THE QUESTION
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ M01 · Lap telemetry     APEX │   │ Which differences in speed,  │
│                              │   │ throttle, brake state and    │
│   [the M01 plate drawing     │   │ gear can I describe from     │
│    grows to fill the page]   │   │ public telemetry ...?        │
│                              │   │                              │
│ First telemetry comparison   │   │ Suzuka 2025 · Q              │
│ Suzuka 2025                  │   │ VER L16 1:26.983             │
└──────────────────────────────┘   │ NOR L14 1:26.995   +0.012 s  │
                                   └──────────────────────────────┘
 3  WHAT A LAP IS MADE OF           4  ONE DISTANCE, TWO RULERS
┌──────────────────────────────┐   ┌──────────────────────────────┐
│   speed      ▁▂▇▇▅▂▁▃▇  km/h │   │ VER 0 ─────────── 5,781.9 m  │
│  throttle   ████▁▁████  %    │   │ NOR 0 ─────────── 5,775.6 m  │
│ brake      ▌    ▌  ▌   on/off│   │ circuit        5,807 m       │
│ gear      ▔▔▁▁▔▔▔  integer   │   │ each ruler is the lap's own  │
│ position  ○ x,y   units      │   │ speed × time: same number,   │
│ 323 samples · ~0.24 s        │   │ not the same place           │
└──────────────────────────────┘   └──────────────────────────────┘
 5  THE TELEMETRY (genuine)         6  THE GAP, TO SCALE
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ speed    ─VER ─NOR           │   │ one median sample interval   │
│ throttle                     │   │ |────────── 240 ms ─────────|│
│ brake                        │   │ the official gap             │
│ gear        ┊ sample cursor  │   │ |─| 12 ms                    │
│  [Suzuka path, speed shaded] │   │ No trace can place a gap     │
└──────────────────────────────┘   │ smaller than its sampling.   │
                                   └──────────────────────────────┘
 7  LIMITS, ON THE FIGURES          8  CONCLUSION AND HAND-OFF
┌──────────────────────────────┐   ┌──────────────────────────────┐
│ brake = status, not pressure │   │ What M01 established ...     │
│ throttle ≠ wheel torque      │   │ What it could not ...        │
│ distance drift late in lap   │   │ The two rulers that would    │
│ minimum speed between samples│   │ not line up become M02  →    │
│ position units unverified    │   │ Provenance · Reproduce       │
└──────────────────────────────┘   └──────────────────────────────┘
```

**Scene notes.**
1. **Arrival.** The M01 plate's drawing, already made from these laps' samples, scales up into the chapter's opening drawing. If the transition is declined, the page opens on the same drawing at rest. **Decision 3.**
2. **Question.** The README's question, verbatim, and the session card from the provenance table.
3. **Exploded channels.** One speed trace separates into five sheets, each labelled with its unit, data type (float, percentage, boolean, integer) and cadence. At this zoom every sample is a dot: the reader sees that a lap is 323 measurements, not a line.
4. **Distance.** Two rulers grow as each lap's speed is integrated. They end 6.3 m apart and both short of the published length. "Same number, not the same place" is drawn, not just stated.
5. **The figures.** Native vector redraws of speed, throttle, brake status and gear from the exact samples behind figures 01 to 05, sharing one x-axis per driver as the originals do.
   - A sample cursor (pointer, touch or arrow keys) reads both drivers' **nearest measured sample** and its timestamp. It never interpolates, and it says so.
   - The Suzuka path is shaded by speed with figure 03's method, interpolation labelled.
   - Each original PNG stays one click away as the archival figure, at full resolution.
6. **Scale.** A 240 ms bar and a 12 ms bar drawn to the same scale. This is arithmetic on recorded values, labelled as such.
7. **Limitations.** Each caveat from the figure README is a leader-line note attached to the part of the figure it limits, and the full list follows in text.
8. **Conclusion.** What was established and what was not, in the README's terms; the link to M02; provenance, generator and reproduction steps.

**Captions.** Every figure caption states: real FastF1 telemetry; development/exploratory evidence, not independent; units; and the distance-axis caveat where it applies.

## 5. Motion and accessibility

- **Motion.** GSAP ScrollTrigger pins scenes 1 to 6 on desktop and laptop and scrubs each drawing to scroll, so the reader controls its pace. There is no autoplay and no looping motion.
- **Reduced motion.** No pinning, scrubbing or travel: each figure appears complete, and scene changes fade.
- **Phone.** One column; figures switch from wide to tall layouts (stacked channels rather than a wide strip). No 3D is required anywhere.
- **Keyboard and screen readers.**
  - The sample cursor is focusable and steps with the arrow keys; Home and End jump to the lap ends.
  - Each figure has a text description, and a short table summarises the values the chapter quotes.
  - The page is a normal article: headings in order and a skip link.

## 6. Implementation plan (after approval)

1. **Concept frames first.** Static key frames of scenes 1, 3, 5 and 6 at desktop and phone, at a lab route, for a visual sign-off. Small, and cheap to change.
2. **Data.** Extend the website's offline extract script (`web/scripts/`, not the research code) with M01's full position samples and RPM, using figure 03's interpolation method. Add a check that the export reproduces the README's recorded values: 323 samples, 36 and 34 brake samples, 5,781.9 and 5,775.6 m, 74 to 325 km/h.
3. **Chapter shell.** `/research/m01` renders a bespoke chapter component; the other chapters keep the current template, and every URL is unchanged. The shell reuses the gallery's paper, wordmark and Index control.
4. **Figures.** Server-rendered SVG components (`TelemetryStrip`, `ChannelStack`, `DistanceRulers`, `GapToScale`, `CircuitSpeedPath`, `LimitNote`). The client receives only what the sample cursor needs.
5. **Motion.** One ScrollTrigger per scene inside `useGSAP`; reduced-motion and phone variants built from the start, not added afterwards.
6. **Verification.** Playwright: copy matches the README values, captions carry status, sample cursor by keyboard, reduced motion, no overflow at five sizes, axe at every scene. Evidence images, and a record in `docs/m10/`.

## 7. Decisions for the owner

1. **Ground:** continue the gallery's light paper (recommended), or the dark navy and amber chapter room of the approved concept image.
2. **Accent:** amber on chrome only, with graphite annotations (recommended, because amber collides with NOR's orange), or another accent.
3. **Arrival:** the M01 plate grows into the chapter (recommended), or a plain page load.
4. **Figures:** native vector redraws from the same samples, with the PNGs kept as archival figures (recommended), or the PNGs alone.
5. **Copy:** facts and caveats taken verbatim from the two READMEs; the connecting sentences (scene titles, "The gap is smaller than the measurement") are new and need your approval.
6. **Telemetry in the website (needs a ruling either way).**
   - Project rule: "Never commit raw provider telemetry, FastF1 caches, credentials, virtual environments or regenerable intermediates".
   - The gallery already commits a 55 KB extract with every car sample of the two M01 laps (`web/components/research-lab/data/geometry.json`, committed in `5fe96fa`). It is rendered on the server, so the file itself does not ship to the browser.
   - A sample cursor would send those values to the browser.
   - Please confirm whether a two-lap extract for a published figure is acceptable. If it is not, the extract can be removed from Git and generated at build time, and the cursor dropped.
