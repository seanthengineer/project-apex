"use client";

import gsap from "gsap";
import { usePathname } from "next/navigation";
import { useEffect, type MouseEvent } from "react";
import styles from "./paperHandoff.module.css";

type Handoff = {
  from: string;
  to: string;
  rect: DOMRect;
  copy: HTMLElement;
};

let pending: Handoff | undefined;
let running: { to: string; finish: () => void } | undefined;

export const RESEARCH_DEPARTURE = "apex:research-departure";
const browseKeys = new Set([" ", "PageUp", "PageDown", "Home", "End", "ArrowUp", "ArrowDown", "ArrowLeft", "ArrowRight", "Escape"]);

export function rememberPaper(event: MouseEvent<HTMLAnchorElement>, to: string, source: HTMLElement | null) {
  if (!source || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey
    || event.shiftKey || event.altKey || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const rect = source.getBoundingClientRect();
  if (!rect.width || !rect.height || rect.bottom <= 0 || rect.top >= innerHeight) return;

  running?.finish();
  const copy = source.cloneNode(true) as HTMLElement;
  const computed = getComputedStyle(source);
  for (let index = 0; index < computed.length; index++) {
    const property = computed.item(index);
    if (property.startsWith("--")) copy.style.setProperty(property, computed.getPropertyValue(property));
  }
  copy.classList.add(styles.copy);
  copy.style.fontFamily = computed.fontFamily;
  pending = { from: location.pathname, to, rect, copy };
  return true;
}

export function hasPaperHandoff(to: string) {
  return pending?.to === to;
}

/** Called by the destination after it has laid out the paper or the first gallery plate. */
export function arrivePaper(to: string, target: HTMLElement, chapterContent?: HTMLElement) {
  if (pending?.to !== to) return;
  const { rect, copy } = pending;
  pending = undefined;
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  if (motion.matches) return;

  const targetRect = target.getBoundingClientRect();
  const width = targetRect.width;
  const height = chapterContent ? innerHeight - targetRect.top : targetRect.height;
  if (width <= 0 || height <= 0) return;

  const overlay = document.createElement("div");
  overlay.className = styles.flight;
  overlay.setAttribute("aria-hidden", "true");
  overlay.inert = true;
  if (chapterContent) overlay.classList.add(styles.paper);
  overlay.append(copy);
  document.body.append(overlay);

  const originalVisibility = target.style.visibility;
  if (!chapterContent) target.style.visibility = "hidden";

  const from = `translate3d(${rect.left}px, ${rect.top}px, 0)`;
  const toPose = `translate3d(${targetRect.left}px, ${targetRect.top}px, 0) scale(${width / rect.width}, ${height / rect.height})`;
  overlay.style.width = `${rect.width}px`;
  overlay.style.height = `${rect.height}px`;
  overlay.style.transform = from;
  let timeline: gsap.core.Timeline | undefined;
  let startFrame = 0;
  const finish = (event?: Event) => {
    overlay.dataset.paperHandoffFinish = event?.type ?? "navigation";
    cancelAnimationFrame(startFrame);
    timeline?.kill();
    target.style.visibility = originalVisibility;
    overlay.remove();
    motion.removeEventListener("change", finish);
    if (running?.finish === finish) running = undefined;
  };
  running = { to, finish };
  motion.addEventListener("change", finish);

  // Wait one paint opportunity so the positioned copy and receiving surface are
  // promoted before motion begins, without adding a multi-frame dead pause.
  let lastPaint: number | undefined;
  let stablePaints = 0;
  let seenPaints = 0;
  const prepare = (start: number) => {
    seenPaints += 1;
    stablePaints = lastPaint !== undefined && start - lastPaint < 42 ? stablePaints + 1 : 0;
    lastPaint = start;
    if (stablePaints < 1 && seenPaints < 3) {
      startFrame = requestAnimationFrame(prepare);
      return;
    }
    overlay.dataset.paperHandoff = to;
    // Leave the receiving component's GSAP context before creating the flight.
    const flight = gsap.timeline({ paused: true });
    timeline = flight;
    flight.to(overlay, { transform: toPose, duration: 0.62, ease: "power3.out" }, 0);
    if (chapterContent) {
      flight.to(copy, { opacity: 0, duration: 0.28, ease: "power2.out" }, 0.12);
    } else {
      flight.set(target, { visibility: originalVisibility || "visible" }, 0.52);
    }
    flight.to(overlay, {
      opacity: 0,
      duration: chapterContent ? 0.19 : 0.1,
      ease: "power2.inOut",
    }, chapterContent ? 0.43 : 0.52);

    // A delayed raster frame must not consume the rest of the flight.
    let previous = start;
    let elapsed = 0;
    const duration = flight.duration();
    const paint = (time: number) => {
      elapsed += Math.min(time - previous, 34) / 1000;
      previous = time;
      flight.time(Math.min(elapsed, duration));
      if (elapsed < duration) startFrame = requestAnimationFrame(paint);
      else finish(new Event("finish"));
    };
    startFrame = requestAnimationFrame(paint);
  };
  startFrame = requestAnimationFrame(prepare);
}

export function PaperHandoffLifecycle() {
  const pathname = usePathname();
  useEffect(() => {
    if (pending && pathname !== pending.from && pathname !== pending.to) pending = undefined;
    if (running && pathname !== running.to) running.finish();
  }, [pathname]);
  useEffect(() => {
    const clear = () => {
      pending = undefined;
      running?.finish();
    };
    const browse = (event: KeyboardEvent) => {
      if (browseKeys.has(event.key)) clear();
    };
    window.addEventListener("popstate", clear);
    window.addEventListener("resize", clear);
    window.addEventListener("wheel", clear, { passive: true, capture: true });
    window.addEventListener("touchstart", clear, { passive: true, capture: true });
    window.addEventListener("keydown", browse, true);
    return () => {
      window.removeEventListener("popstate", clear);
      window.removeEventListener("resize", clear);
      window.removeEventListener("wheel", clear, true);
      window.removeEventListener("touchstart", clear, true);
      window.removeEventListener("keydown", browse, true);
      clear();
    };
  }, []);
  return null;
}
