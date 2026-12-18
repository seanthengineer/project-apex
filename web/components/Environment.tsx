"use client";

import { usePathname } from "next/navigation";
import { useEffect, useRef, useSyncExternalStore } from "react";
import styles from "./Environment.module.css";

const PREF = "apex:background-paused";
const CHANGE = "apex:background-motion";
const REDUCED = "(prefers-reduced-motion: reduce)";
const FORCED = "(forced-colors: active)";
let sessionPause: boolean | undefined;

function isPaused() {
  if (sessionPause !== undefined) return sessionPause;
  try { return localStorage.getItem(PREF) === "true"; }
  catch { return false; }
}

function subscribe(listener: () => void) {
  window.addEventListener(CHANGE, listener);
  window.addEventListener("storage", listener);
  return () => {
    window.removeEventListener(CHANGE, listener);
    window.removeEventListener("storage", listener);
  };
}

export function BackgroundLayer() {
  const layer = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = layer.current!;
    const reduced = matchMedia(REDUCED);
    const forced = matchMedia(FORCED);
    const update = () => {
      const active = !document.hidden && !reduced.matches && !forced.matches && !isPaused();
      el.toggleAttribute("data-animated", active);
    };
    const unsubscribe = subscribe(update);
    document.addEventListener("visibilitychange", update);
    reduced.addEventListener("change", update);
    forced.addEventListener("change", update);
    update();
    return () => {
      unsubscribe();
      document.removeEventListener("visibilitychange", update);
      reduced.removeEventListener("change", update);
      forced.removeEventListener("change", update);
    };
  }, []);

  return <div className={styles.ground} aria-hidden="true"><div ref={layer} className={styles.grain} data-testid="site-grain" /></div>;
}

export function BackgroundMotion() {
  const paused = useSyncExternalStore(subscribe, isPaused, () => false);
  return <button className={styles.pause} type="button" aria-pressed={paused} onClick={() => {
    const next = !isPaused();
    try {
      localStorage.setItem(PREF, String(next));
      sessionPause = undefined;
    } catch { sessionPause = next; }
    window.dispatchEvent(new Event(CHANGE));
  }}>Pause background motion</button>;
}

export function ScrollProgress() {
  const pathname = usePathname();
  const track = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = track.current!;
    let frame = 0;
    let max = 0;
    let prevHidden: boolean | null = null;
    let prevStr = "";

    const updateBounds = () => {
      const root = document.scrollingElement;
      if (!root) return;
      max = root.scrollHeight - root.clientHeight;
      const shouldHide = max <= 1;
      if (shouldHide !== prevHidden) {
        prevHidden = shouldHide;
        el.hidden = shouldHide;
      }
    };

    const paint = () => {
      frame = 0;
      if (max <= 1) return;
      const ratio = Math.max(0, Math.min(1, window.scrollY / max));
      const str = ratio.toFixed(4);
      if (str !== prevStr) {
        prevStr = str;
        el.style.setProperty("--scroll-progress", str);
      }
    };

    const nativeTimeline = CSS.supports("animation-timeline", "scroll(root block)");
    const scheduleScroll = () => {
      if (max <= 1) return;
      if (!frame) frame = requestAnimationFrame(paint);
    };

    const scheduleLayout = () => {
      updateBounds();
      if (nativeTimeline) return;
      if (!frame) frame = requestAnimationFrame(paint);
    };

    const resize = new ResizeObserver(scheduleLayout);
    resize.observe(document.documentElement);
    resize.observe(document.body);
    if (!nativeTimeline) window.addEventListener("scroll", scheduleScroll, { passive: true });
    window.addEventListener("resize", scheduleLayout, { passive: true });
    window.addEventListener("pageshow", scheduleLayout);
    scheduleLayout();
    return () => {
      resize.disconnect();
      window.removeEventListener("scroll", scheduleScroll);
      window.removeEventListener("resize", scheduleLayout);
      window.removeEventListener("pageshow", scheduleLayout);
      cancelAnimationFrame(frame);
    };
  }, [pathname]);
  return <div ref={track} className={styles.progress} aria-hidden="true" data-testid="site-scroll-progress" hidden><span /></div>;
}
