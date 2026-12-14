import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useRef, useState } from "react";
import type { RefObject } from "react";

gsap.registerPlugin(useGSAP);

type Outline = { d: string; x: number; y: number; width: number; height: number };

function copyOutline(path: SVGPathElement | null): Outline | null {
  const matrix = path?.getScreenCTM();
  if (!path || !matrix) return null;
  const length = path.getTotalLength();
  if (!length) return null;
  const points = Array.from({ length: 32 }, (_, i) => path.getPointAtLength(i * length / 31).matrixTransform(matrix));
  const x = Math.min(...points.map((p) => p.x));
  const y = Math.min(...points.map((p) => p.y));
  const width = Math.max(2, Math.max(...points.map((p) => p.x)) - x);
  const height = Math.max(2, Math.max(...points.map((p) => p.y)) - y);
  const d = points.map((p, i) => `${i === 0 ? "M" : "L"}${(p.x - x).toFixed(2)} ${(p.y - y).toFixed(2)}`).join(" ");
  return { d, x, y, width, height };
}

export function useDetailNavigation(
  scope: RefObject<HTMLDivElement | null>,
  overlay: RefObject<SVGSVGElement | null>,
  flyPath: RefObject<SVGPathElement | null>,
) {
  const [open, setOpen] = useState(false);
  const origin = useRef<Outline | null>(null);
  const originScroll = useRef(0);
  const originFocus = useRef<HTMLElement | null>(null);

  useGSAP(() => {
    const heading = scope.current?.querySelector<HTMLElement>("#trackside-detail");
    if (!open || !heading) return;
    heading.scrollIntoView({ block: "start", behavior: "instant" });
    heading.focus({ preventScroll: true });

    const outline = origin.current;
    const layer = overlay.current;
    const path = flyPath.current;
    if (!outline || !layer || !path || window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

    const target = heading.getBoundingClientRect();
    path.setAttribute("d", outline.d);
    gsap.set(layer, { autoAlpha: 1 });
    gsap.set(path, {
      x: outline.x,
      y: Math.max(8, Math.min(window.innerHeight - outline.height - 8, outline.y)),
      transformOrigin: "0 0",
    });
    const timeline = gsap.timeline({ onComplete: () => { gsap.set(layer, { autoAlpha: 0 }); } });
    timeline
      .to(path, { x: target.left, y: target.bottom + 4, scale: Math.min(0.6, 55 / outline.width), duration: 0.6, ease: "power3.out" }, 0)
      .to(layer, { autoAlpha: 0, duration: 0.17 }, 0.43);
  }, { scope, dependencies: [open], revertOnUpdate: true });

  return {
    open,
    show() {
      if (open) {
        const heading = scope.current?.querySelector<HTMLElement>("#trackside-detail");
        heading?.scrollIntoView({ block: "start", behavior: "instant" });
        heading?.focus({ preventScroll: true });
        return;
      }
      const selected = scope.current?.querySelector<SVGPathElement>('[data-trackside-zone-path="selected"]');
      origin.current = copyOutline(selected ?? null);
      originScroll.current = window.scrollY;
      originFocus.current = document.activeElement instanceof HTMLElement ? document.activeElement : null;
      setOpen(true);
    },
    returnToCircuit() {
      const circuit = scope.current?.querySelector<HTMLElement>('[data-slot="circuit"]');
      const target = circuit?.querySelector<SVGElement>('[data-zone][data-selected="true"]')
        ?? circuit?.querySelector<HTMLElement>("button")
        ?? circuit?.querySelector<HTMLElement>("h2");
      setOpen(false);
      requestAnimationFrame(() => {
        window.scrollTo({ top: originScroll.current, behavior: "instant" });
        (originFocus.current?.isConnected ? originFocus.current : target)?.focus({ preventScroll: true });
      });
    },
  };
}
