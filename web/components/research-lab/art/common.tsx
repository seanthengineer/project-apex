/**
 * The Research Lab's drafting primitives (approved in Prototype 02) for the
 * exhibition plates. Every plate is drawn in one 300 x 300 frame with the
 * same stroke system (ink, secondary ink, construction hairline, accent: burgundy or porcelain since the M10 visual refinement)
 * so the collection reads as one set of drawings. Colours come from the
 * plate's material through CSS custom properties (gallery.module.css).
 */
import type { ReactNode } from "react";
import s from "../gallery.module.css";

export type Pt = readonly [number, number];

export const r1 = (v: number) => Math.round(v * 10) / 10;

/** "M x y L x y ..." through the points. */
export function pathOf(points: readonly Pt[], close = false): string {
  if (points.length === 0) return "";
  const [h, ...t] = points;
  return `M${r1(h[0])} ${r1(h[1])}${t.map((p) => `L${r1(p[0])} ${r1(p[1])}`).join("")}${close ? "Z" : ""}`;
}

/** Scale points into a box, keeping their aspect, centred. */
export function fitInto(
  points: readonly Pt[],
  x: number,
  y: number,
  w: number,
  h: number,
): Pt[] {
  const xs = points.map((p) => p[0]);
  const ys = points.map((p) => p[1]);
  const x0 = Math.min(...xs);
  const y0 = Math.min(...ys);
  const sw = Math.max(...xs) - x0 || 1;
  const sh = Math.max(...ys) - y0 || 1;
  const k = Math.min(w / sw, h / sh);
  const ox = x + (w - sw * k) / 2;
  const oy = y + (h - sh * k) / 2;
  return points.map((p) => [ox + (p[0] - x0) * k, oy + (p[1] - y0) * k] as const);
}

/** Deterministic pseudo-random sequence for schematic variation (not data). */
export function seeded(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Sample a function y(u), u in [0, 1], into a polyline across [x0, x1]. */
export function curve(fn: (u: number) => number, x0: number, x1: number, n = 90): Pt[] {
  return Array.from({ length: n + 1 }, (_, i) => {
    const u = i / n;
    return [x0 + (x1 - x0) * u, fn(u)] as const;
  });
}

export const smooth = (a: number, b: number, u: number) => {
  const t = Math.min(1, Math.max(0, (u - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** The plate frame: an SVG that is decorative to assistive technology (the card carries its description). */
export function Plate({ children }: { children: ReactNode }) {
  return (
    <svg className={s.artSvg} viewBox="0 0 300 300" aria-hidden="true" focusable="false">
      {children}
    </svg>
  );
}

export function Label({
  x,
  y,
  children,
  anchor = "start",
  tone = "ink2",
  size,
  face = "din",
}: {
  x: number;
  y: number;
  children: ReactNode;
  anchor?: "start" | "middle" | "end";
  tone?: "ink" | "ink2" | "acc";
  size?: number;
  /** "text" sets the label in the text face (DIN's Q reads as a zero at plate sizes). */
  face?: "din" | "text";
}) {
  const tc = tone === "ink" ? s.lblInk : tone === "acc" ? s.lblAcc : s.lbl;
  const cls = face === "text" ? `${tc} ${s.lblText}` : tc;
  return (
    <text x={x} y={y} textAnchor={anchor} className={cls} style={size ? { fontSize: size } : undefined}>
      {children}
    </text>
  );
}

/** Registration cross, as on a drafting sheet. */
export function Cross({ x, y, r = 4 }: { x: number; y: number; r?: number }) {
  return <path className={s.hair} d={`M${x - r} ${y}H${x + r}M${x} ${y - r}V${y + r}`} />;
}

/** A sampling bracket (I-beam): an event happened somewhere between two retained samples. */
export function Bracket({ x0, x1, y, h = 5 }: { x0: number; x1: number; y: number; h?: number }) {
  return (
    <path
      className={s.accLine}
      d={`M${r1(x0)} ${r1(y - h)}V${r1(y + h)}M${r1(x1)} ${r1(y - h)}V${r1(y + h)}M${r1(x0)} ${r1(y)}H${r1(x1)}`}
    />
  );
}

/** Arrowhead at the end of a direction. */
export function Arrow({ x, y, angle, size = 5 }: { x: number; y: number; angle: number; size?: number }) {
  const a1 = angle + Math.PI * 0.85;
  const a2 = angle - Math.PI * 0.85;
  return (
    <path
      className={s.ln2}
      d={`M${r1(x + size * Math.cos(a1))} ${r1(y + size * Math.sin(a1))}L${r1(x)} ${r1(y)}L${r1(x + size * Math.cos(a2))} ${r1(y + size * Math.sin(a2))}`}
    />
  );
}
