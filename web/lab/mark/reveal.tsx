/**
 * Corner-to-APEX reveal: the APPROVED logo animation (4 December 2026),
 * shared by the logo lab (/lab/logo) and the homepage.
 *
 * Moved unchanged out of app/lab/logo/LogoReveal.tsx so both places play the
 * same artwork and the same tweens: RevealArt renders the SVG, addReveal adds
 * the full sequence to a GSAP timeline at a given position, and setRevealFinal
 * shows the finished mark (the designed reduced-motion state).
 *
 * Beats (seconds from the start): track 0.00-0.40, racing line 0.15-1.05
 * (apex marker as it passes), corner resolves into the logo arc 0.95-1.65 with
 * the apex marker travelling to become the amber terminal, construction lines
 * 1.20-2.40, letters draw 1.35-1.90 and fill 1.55-2.15, one glint 2.05-2.55.
 */
import gsap from "gsap";
import { ARC_BLADE_PATH, MarkDefs, MarkLetters, MarkTerminal } from "./ApexMarkStatic";
import { buildCorner, lerpPolyline, logoArcLine, pointAlong, pointsPath } from "./corner";
import { CONSTRUCTION, LETTERS, MARK_COLOURS, TERMINAL_CENTRE, arcCentreline } from "./geometry";
import styles from "./reveal.module.css";

export const REVEAL_VIEWBOX = "10 30 540 210";
/** Length of the full sequence, seconds. */
export const REVEAL_DURATION = 2.55;

const corner = buildCorner();
const arcLine = logoArcLine();
const extendedArc = pointsPath(arcCentreline(90, CONSTRUCTION.arcExtended.x0, CONSTRUCTION.arcExtended.x1));
const finalArc = pointsPath(arcLine);

type Props = {
  id: string;
  className?: string;
  /** Accessible name; null when the mark is named elsewhere. */
  title?: string | null;
};

export function RevealArt({ id, className, title = "APEX" }: Props) {
  return (
    <svg
      className={className}
      viewBox={REVEAL_VIEWBOX}
      role={title ? "img" : undefined}
      aria-labelledby={title ? `${id}-title` : undefined}
      aria-hidden={title ? undefined : true}
      focusable="false"
    >
      {title ? <title id={`${id}-title`}>{title}</title> : null}
      <defs>
        <MarkDefs id={id} />
        <linearGradient id={`${id}-glint`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#ffffff" stopOpacity="0" />
          <stop offset="0.5" stopColor="#ffffff" stopOpacity="0.75" />
          <stop offset="1" stopColor="#ffffff" stopOpacity="0" />
        </linearGradient>
        <clipPath id={`${id}-wipe`}>
          <rect data-l="wipe" x="-100" y="60" width="700" height="130" transform="skewX(-27.5)" />
        </clipPath>
      </defs>

      {/* Construction: the mark's own cap line, baseline, slant guides and arc circle. */}
      <g data-l="construct" className={styles.construct} aria-hidden="true">
        <line x1={CONSTRUCTION.capLine.x1} x2={CONSTRUCTION.capLine.x2} y1={CONSTRUCTION.capLine.y} y2={CONSTRUCTION.capLine.y} />
        <line x1={CONSTRUCTION.baseLine.x1} x2={CONSTRUCTION.baseLine.x2} y1={CONSTRUCTION.baseLine.y} y2={CONSTRUCTION.baseLine.y} />
        {CONSTRUCTION.slantGuides.map((g, i) => (
          <line key={i} x1={g.x1} y1={g.y1} x2={g.x2} y2={g.y2} />
        ))}
        <path d={extendedArc} fill="none" />
      </g>

      {/* The corner: track edges and kerbs (illustrative plan view). */}
      <g data-l="corner" className={styles.corner} aria-hidden="true">
        <path data-l="edge" d={pointsPath(corner.outerEdge)} pathLength={1} />
        <path data-l="edge" d={pointsPath(corner.innerEdge)} pathLength={1} />
        <path data-l="kerb" className={styles.kerb} d={pointsPath(corner.kerbApex)} />
        <path data-l="kerb" className={styles.kerb} d={pointsPath(corner.kerbExit)} />
      </g>

      <g data-l="mark" aria-hidden="true">
        {/* Racing line, then its warm twin as it becomes the arc. */}
        <path data-l="line" className={styles.line} d={finalArc} pathLength={1} opacity={0} />
        <path data-l="warm-line" className={styles.warmLine} d={finalArc} stroke={`url(#${id}-arc)`} opacity={0} />
        <circle
          data-l="dot"
          r="2.6"
          cx="0"
          cy="0"
          fill={MARK_COLOURS.terminal}
          stroke={`url(#${id}-tip)`}
          strokeWidth={1}
          vectorEffect="non-scaling-stroke"
          opacity={0}
        />

        <path data-l="blade" d={ARC_BLADE_PATH} fill={`url(#${id}-arc)`} />
        <MarkTerminal id={id} data-l="terminal" />

        {/* Letters: drafting outlines, then metal revealed by a slanted wipe. */}
        <g data-l="outline" className={styles.outline} opacity={0}>
          {LETTERS.map((l) => (
            <path key={l.id} data-l="outline-path" d={l.d} pathLength={1} />
          ))}
        </g>
        <g clipPath={`url(#${id}-wipe)`}>
          <MarkLetters id={id} />
        </g>
        <g clipPath={`url(#${id}-letters)`}>
          <rect
            data-l="glint"
            x="590"
            y="60"
            width="46"
            height="130"
            transform="skewX(-27.5)"
            fill={`url(#${id}-glint)`}
          />
        </g>
      </g>
    </svg>
  );
}

/**
 * The racing line's shape is tweened through a plain state object whose
 * setter rewrites the path. It is a setter, not an onUpdate callback: seek()
 * and progress() suppress callbacks, but GSAP always assigns the property, so
 * the path stays correct when scrubbed or reversed.
 */
function morphState(scope: Element) {
  const q = gsap.utils.selector(scope);
  const line = q("[data-l=line]");
  const warmLine = q("[data-l=warm-line]");
  const dot = q("[data-l=dot]");
  const render = (m: number) => {
    const pts = lerpPolyline(corner.racingLine, arcLine, m);
    const d = pointsPath(pts);
    line.forEach((el) => el.setAttribute("d", d));
    warmLine.forEach((el) => el.setAttribute("d", d));
    const [x, y] = pointAlong(pts, corner.apexU + (1 - corner.apexU) * m);
    dot.forEach((el) => {
      el.setAttribute("cx", x.toFixed(2));
      el.setAttribute("cy", y.toFixed(2));
    });
  };
  let morph = 0;
  return {
    get morph() {
      return morph;
    },
    set morph(v: number) {
      morph = v;
      render(v);
    },
  };
}

/** Designed reduced-motion state: the finished mark, nothing drawing. */
export function setRevealFinal(scope: Element) {
  const q = gsap.utils.selector(scope);
  morphState(scope).morph = 1;
  gsap.set(q("[data-l=corner]"), { opacity: 0 });
  gsap.set(q("[data-l=construct]"), { opacity: 0 });
  gsap.set(q("[data-l=outline]"), { opacity: 0 });
  gsap.set(q("[data-l=line], [data-l=warm-line], [data-l=dot]"), { opacity: 0 });
  gsap.set(q("[data-l=wipe]"), { attr: { x: -100 } });
  gsap.set(q("[data-l=glint]"), { opacity: 0 });
}

/** Set the start state and add the full sequence to `tl`, starting at `at` seconds. */
export function addReveal(scope: Element, tl: gsap.core.Timeline, at = 0) {
  const q = gsap.utils.selector(scope);
  const state = morphState(scope);
  state.morph = 0;
  const line = q("[data-l=line]");
  const warmLine = q("[data-l=warm-line]");
  const dot = q("[data-l=dot]");
  const edges = q("[data-l=edge]");
  const kerbs = q("[data-l=kerb]");
  const outlines = q("[data-l=outline-path]");

  gsap.set(q("[data-l=mark]"), { opacity: 1 });
  gsap.set(q("[data-l=corner]"), { opacity: 1 });
  // pathLength=1 dashes, tweened as attributes (the CSS plugin rounds px
  // values, which would snap 1 to 0). "1 3" so the hidden state (offset 1) has no
  // zero-length dash whose round cap would leak a dot at the path end.
  gsap.set(edges, { attr: { "stroke-dasharray": "1 3", "stroke-dashoffset": 1 } });
  gsap.set(kerbs, { opacity: 0 });
  gsap.set(line, { opacity: 1, attr: { "stroke-dasharray": "1 3", "stroke-dashoffset": 1 } });
  gsap.set(warmLine, { opacity: 0 });
  gsap.set(dot, { opacity: 0, scale: 0.4, transformOrigin: "50% 50%" });
  gsap.set(q("[data-l=blade]"), { opacity: 0 });
  gsap.set(q("[data-l=terminal]"), {
    opacity: 0,
    scale: 0.5,
    svgOrigin: `${TERMINAL_CENTRE[0]} ${TERMINAL_CENTRE[1]}`,
  });
  gsap.set(q("[data-l=construct]"), { opacity: 0 });
  gsap.set(q("[data-l=outline]"), { opacity: 1 });
  gsap.set(outlines, { attr: { "stroke-dasharray": "1 3", "stroke-dashoffset": 1 } });
  gsap.set(q("[data-l=wipe]"), { attr: { x: -840 } });
  gsap.set(q("[data-l=glint]"), { opacity: 1, attr: { x: -120 } });

  const p = (s: number) => at + s;
  // 1. The corner: track edges, kerbs, then the racing line.
  tl.to(edges, { attr: { "stroke-dashoffset": 0 }, duration: 0.4, ease: "power2.out" }, p(0))
    .to(kerbs, { opacity: 1, duration: 0.3, ease: "power1.out" }, p(0.25))
    .to(line, { attr: { "stroke-dashoffset": 0 }, duration: 0.9, ease: "power1.inOut" }, p(0.15))
    // apex marker as the line passes the apex (power1.inOut ~ linear mid-curve)
    .to(dot, { opacity: 1, scale: 1, duration: 0.18, ease: "power2.out" }, p(0.15 + 0.9 * corner.apexU))

    // 2. The corner resolves into the logo arc.
    .to(q("[data-l=corner]"), { opacity: 0, duration: 0.3, ease: "power1.in" }, p(0.95))
    .to(state, { morph: 1, duration: 0.7, ease: "power3.inOut" }, p(0.95))
    .to(warmLine, { opacity: 1, duration: 0.45, ease: "none" }, p(1.1))
    .to(q("[data-l=blade]"), { opacity: 1, duration: 0.25, ease: "none" }, p(1.55))
    .to(q("[data-l=line], [data-l=warm-line]"), { opacity: 0, duration: 0.25, ease: "none" }, p(1.6))
    .to(dot, { opacity: 0, duration: 0.15, ease: "none" }, p(1.62))
    .to(q("[data-l=terminal]"), { opacity: 1, scale: 1, duration: 0.25, ease: "power2.out" }, p(1.58))

    // 3. Construction lines of the mark's own geometry, briefly.
    .to(q("[data-l=construct]"), { opacity: 1, duration: 0.3, ease: "none" }, p(1.2))
    .to(q("[data-l=construct]"), { opacity: 0, duration: 0.3, ease: "none" }, p(2.1))

    // 4. Letters draw from the A outwards, then fill with metal.
    .to(outlines, { attr: { "stroke-dashoffset": 0 }, duration: 0.35, ease: "power1.inOut", stagger: 0.07 }, p(1.35))
    .to(q("[data-l=wipe]"), { attr: { x: -100 }, duration: 0.6, ease: "power2.inOut" }, p(1.55))
    .to(q("[data-l=outline]"), { opacity: 0, duration: 0.3, ease: "none" }, p(2.0))

    // 5. One glint, never repeated.
    .to(q("[data-l=glint]"), { attr: { x: 590 }, duration: 0.5, ease: "power2.inOut" }, p(2.05));
}
