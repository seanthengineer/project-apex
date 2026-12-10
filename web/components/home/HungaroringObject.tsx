"use client";

/**
 * The landing page's Trackside object (M10 visual refinement, Stage 5): the
 * Hungaroring as a precision-machined satin silver object.
 *
 * Geometry: the real circuit, from OpenStreetMap (hungaroring.ts, ODbL,
 * "© OpenStreetMap contributors"), north up, which stands taller than wide. The
 * centreline is offset to a ribbon and extruded with bevels on every edge. The
 * ribbon's half-width plus its bevel (22 m at circuit scale) stays inside the
 * tightest turn radius of the line (26.8 m), so the inner edge never folds.
 *
 * Rendering: three.js (hungaroringScene.ts, its own chunk), loaded when the
 * browser is next idle after the page has loaded, or earlier if the object
 * comes near the viewport first (so the build does not land in the middle of a
 * scroll towards it), drawn on demand (only while it moves) in
 * Machined Silver lit by a burgundy studio. Until the first frame, and for good if WebGL is unavailable or the
 * context is lost, a layered SVG of the same outline stands in, so the box is
 * never blank. The SVG answers hover and activation with the same turn in CSS.
 *
 * Pose: at rest it is angled in towards the page's centre. Hover or focus turns
 * it smoothly through its face to the other side and leave returns it;
 * activation turns it face on and expands it towards the visitor.
 */
import { useEffect, useRef } from "react";
import { HUNGARORING } from "./hungaroring";
import type { HungaroringScene, ObjectState } from "./hungaroringScene";
import s from "./destinations.module.css";

export type { ObjectState };

const SVG_VIEW = 1.12;
const svgPath = (() => {
  const k = 1000 / SVG_VIEW;
  const p = HUNGARORING.points.map(([x, y]) => `${(x * k + 500).toFixed(1)} ${(-y * k + 500).toFixed(1)}`);
  return `M${p.join("L")}Z`;
})();

type Props = { state: ObjectState };

export function HungaroringObject({ state }: Props) {
  const box = useRef<HTMLSpanElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const api = useRef<HungaroringScene | null>(null);
  const stateRef = useRef(state);

  useEffect(() => {
    stateRef.current = state;
    api.current?.pose(state);
  }, [state]);

  useEffect(() => {
    const el = box.current;
    const cv = canvas.current;
    if (!el || !cv) return;
    let disposed = false;
    let started = false;
    let idle = 0;
    let timer = 0;

    const start = () => {
      if (started) return;
      started = true;
      io.disconnect();
      cancelIdle();
      (async () => {
        const { mountHungaroring } = await import("./hungaroringScene");
        if (disposed) return;
        const scene = await mountHungaroring(el, cv, () => stateRef.current, () => disposed);
        if (disposed) scene?.dispose();
        else api.current = scene; // null without WebGL: the SVG stays
      })().catch(() => {
        /* the SVG stays */
      });
    };

    // Built at the next idle moment after load, or as the object comes near the viewport if
    // that is sooner; the SVG carries it until the first frame.
    const io = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting) start();
      },
      { rootMargin: "40% 0px" },
    );
    io.observe(el);
    const ric = typeof window.requestIdleCallback === "function";
    // Never during the first-visit intro, which runs with no scene work beside it (HomeHero).
    const onIdle = () => {
      idle = 0;
      timer = 0;
      if (document.documentElement.dataset.intro === "play") timer = window.setTimeout(whenIdle, 1000);
      else start();
    };
    const whenIdle = () => {
      timer = 0;
      if (ric) idle = window.requestIdleCallback(onIdle, { timeout: 4000 });
      else timer = window.setTimeout(onIdle, 1500);
    };
    const cancelIdle = () => {
      if (idle) window.cancelIdleCallback(idle);
      if (timer) window.clearTimeout(timer);
      idle = 0;
      timer = 0;
    };
    if (document.readyState === "complete") whenIdle();
    else window.addEventListener("load", whenIdle, { once: true });

    return () => {
      disposed = true;
      window.removeEventListener("load", whenIdle);
      cancelIdle();
      io.disconnect();
      api.current?.dispose();
      api.current = null;
      delete el.dataset.ready;
    };
  }, []);

  return (
    <span ref={box} className={s.circuit} data-state={state} aria-hidden="true">
      <svg className={s.circuitSvg} viewBox="0 0 1000 1000" focusable="false">
        <defs>
          <linearGradient id="apex-hr-face" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0" stopColor="#f1f3f6" />
            <stop offset="0.42" stopColor="#c6c9cf" />
            <stop offset="0.7" stopColor="#a7acb4" />
            <stop offset="1" stopColor="#d8dbe0" />
          </linearGradient>
        </defs>
        {/* Thickness, then the bevel's dark edge, then the satin face. */}
        <path d={svgPath} className={s.svgSide} transform="translate(10 14)" />
        <path d={svgPath} className={s.svgEdge} />
        <path d={svgPath} className={s.svgFace} stroke="url(#apex-hr-face)" />
      </svg>
      <canvas ref={canvas} className={s.circuitCanvas} />
    </span>
  );
}
