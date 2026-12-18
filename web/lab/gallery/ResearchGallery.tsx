"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState, type CSSProperties, type MouseEvent } from "react";
import { ArrowLeft, ArrowRight } from "@/components/Icons";
import { CardArc } from "./CardArc";
import {
  NARROW,
  WIDE,
  arcPath,
  bladeColour,
  bladePieces,
  stationAt,
  stationsOf,
  terminalPath,
  tickPath,
  type ArcPreset,
} from "./geometry";
import styles from "./gallery.module.css";

export type GalleryItem = {
  slug: string;
  code: string;
  title: string;
  state: string;
  stateLabel: string;
  summary: string;
  supplements?: string;
};

/**
 * LAB PROTOTYPE (M10 Research Lab Prototype 01): the milestone cards on the
 * APEX corner arc.
 *
 * Interaction model:
 * - The page scrolls natively. A tall track pins a full-height stage; scroll
 *   progress through the track is a fractional stop index k (0 for M01).
 * - The rendered position follows k with a short exponential damping
 *   (TAU), so the sequence carries a little weight without lagging the hand.
 * - When scrolling stops between two cards, the page settles on the next card
 *   in the direction of travel (or back, for a small nudge). The wheel is never
 *   captured, and nothing settles while the stage is not pinned.
 * - Left and Right step one card, Enter opens the card at the apex, Tab moves
 *   along the cards (each is a real link) and centres the focused one. A click
 *   or tap on a card away from the apex brings it to the apex; on the apex card
 *   it opens the chapter.
 * - Entrance (CSS, once per session): the sequence turns into place along the
 *   arc from the right while the stage fades up.
 * - Reduced motion: the cards step between stops with a short cross-fade and
 *   never travel; there is no entrance and the page settles instantly.
 */

const TAU = 0.11; // s, damping time constant of the rendered position
const SETTLE_IDLE_MS = 140;
const NUDGE = 0.12; // fraction of a stop that commits to the next card

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const pad = (v: number) => String(v).padStart(2, "0");

declare global {
  interface Window {
    __apexGallery?: {
      state: () => { target: number; shown: number; active: number; step: number; pinStart: number };
      go: (i: number) => void;
    };
  }
}

/** The arc drawing for one preset: construction circle, tapered blade, stations, supplement bracket and terminal. */
function ArcDrawing({ preset, stations, className }: { preset: ArcPreset; stations: number[]; className: string }) {
  const last = stations[stations.length - 1];
  const pieces = useMemo(() => bladePieces(preset, -0.6, last + 0.35, 56), [preset, last]);
  const supplementBrackets = stations
    .map((s, i) => ({ s, prev: stations[i - 1], i }))
    .filter(({ i, s, prev }) => i > 0 && s - prev < 1);
  return (
    <svg className={`${styles.arcSvg} ${className}`} width="1" height="1" aria-hidden="true" focusable="false">
      <circle className={styles.arcCircle} cx="0" cy="0" r={preset.R} />
      <circle className={styles.arcInner} cx="0" cy="0" r={preset.R - 30} />
      <g>
        {pieces.map((p) => (
          <path key={p.u} d={p.d} fill={bladeColour(p.u)} />
        ))}
        <path className={styles.terminal} d={terminalPath(preset, last + 0.35)} />
        {stations.map((s) => (
          <path key={s} className={styles.tick} d={tickPath(preset, s, 14)} />
        ))}
        {supplementBrackets.map(({ s, prev }) => (
          <g key={s} className={styles.bracket}>
            <path d={arcPath(preset, preset.R - 30, prev, s)} />
            <path d={tickPath(preset, prev, 30, 15)} />
            <path d={tickPath(preset, s, 30, 15)} />
          </g>
        ))}
      </g>
    </svg>
  );
}

export function ResearchGallery({ items }: { items: GalleryItem[] }) {
  const n = items.length;
  const stations = useMemo(() => stationsOf(items), [items]);
  const last = stations[n - 1];
  const fractions = useMemo(() => stations.map((s) => (s + 1) / (last + 1)), [stations, last]);
  const [active, setActive] = useState(0);
  const router = useRouter();

  const trackRef = useRef<HTMLDivElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const slotRefs = useRef<(HTMLLIElement | null)[]>([]);
  const linkRefs = useRef<(HTMLAnchorElement | null)[]>([]);
  const activeRef = useRef(0);
  const goRef = useRef<(i: number, focus?: boolean) => void>(() => {});

  useEffect(() => {
    const track = trackRef.current;
    const stage = stageRef.current;
    if (!track || !stage) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

    const arcs = [...stage.querySelectorAll<SVGSVGElement>(`.${styles.arcSvg}`)];
    let pinStart = 0;
    let step = 1;
    let target = 0;
    let shown = 0;
    let raf = 0;
    let lastT = 0;
    let lastY = window.scrollY;
    let dir = 0;
    let settleTimer = 0;
    // A step the gallery itself started (arrow key, focus, click): settling must finish it, not
    // judge it mid-flight. Any input from the visitor hands control back.
    let pending: number | null = null;

    const measure = () => {
      const top = track.getBoundingClientRect().top + window.scrollY;
      const pinTop = parseFloat(getComputedStyle(stage).top) || 0;
      pinStart = top - pinTop;
      step = Math.max(1, (track.offsetHeight - stage.offsetHeight) / Math.max(1, n - 1));
    };
    const pinned = () => window.scrollY >= pinStart - 2 && window.scrollY <= pinStart + step * (n - 1) + 2;
    const read = () => clamp((window.scrollY - pinStart) / step, 0, n - 1);

    const apply = (k: number) => {
      const s = stationAt(stations, k);
      // Only the arc drawings read --p; writing it there (not on the stage) keeps the cards' styles untouched.
      arcs.forEach((arc) => arc.style.setProperty("--p", s.toFixed(4)));
      slotRefs.current.forEach((slot, i) => {
        if (!slot) return;
        const d = stations[i] - s;
        slot.style.setProperty("--d", d.toFixed(4));
        slot.style.setProperty("--ad", Math.abs(d).toFixed(4));
      });
      const a = clamp(Math.round(k), 0, n - 1);
      if (a !== activeRef.current) {
        activeRef.current = a;
        setActive(a);
        if (reduce.matches) stage.querySelector(`.${styles.rig}`)?.animate([{ opacity: 0.35 }, { opacity: 1 }], { duration: 220, easing: "ease-out" });
      }
    };

    const frame = (now: number) => {
      const dt = lastT ? Math.min(0.05, (now - lastT) / 1000) : 1 / 60;
      lastT = now;
      if (reduce.matches) {
        shown = Math.round(target);
      } else {
        shown += (target - shown) * (1 - Math.exp(-dt / TAU));
        if (Math.abs(target - shown) < 0.0004) shown = target;
      }
      apply(shown);
      if (shown !== target) raf = requestAnimationFrame(frame);
      else {
        raf = 0;
        lastT = 0;
      }
    };
    const kick = () => {
      if (!raf) raf = requestAnimationFrame(frame);
    };

    const settle = () => {
      if (!pinned()) return;
      const k = read();
      if (pending !== null) {
        if (Math.abs(k - pending) < 0.002) pending = null;
        else goRef.current(pending); // a hitch paused the smooth scroll: carry on to the same card
        return;
      }
      const lo = Math.floor(k);
      const frac = k - lo;
      if (frac < 0.002 || frac > 0.998) return;
      let to: number;
      if (dir > 0) to = frac > NUDGE ? lo + 1 : lo;
      else if (dir < 0) to = frac < 1 - NUDGE ? lo : lo + 1;
      else to = Math.round(k);
      goRef.current(clamp(to, 0, n - 1));
    };

    const onScroll = () => {
      const y = window.scrollY;
      if (y !== lastY) dir = Math.sign(y - lastY);
      lastY = y;
      target = read();
      kick();
      window.clearTimeout(settleTimer);
      settleTimer = window.setTimeout(settle, SETTLE_IDLE_MS);
    };

    const go = (i: number, focus = false) => {
      const to = clamp(i, 0, n - 1);
      pending = to;
      window.scrollTo({ top: pinStart + to * step, behavior: reduce.matches ? "auto" : "smooth" });
      if (focus) linkRefs.current[to]?.focus({ preventScroll: true });
    };
    goRef.current = go;

    const onKey = (e: KeyboardEvent) => {
      if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
      const el = e.target as HTMLElement | null;
      if (el?.closest("input, textarea, select, [contenteditable='true']")) return;
      if (!pinned()) return;
      if (e.key !== "ArrowRight" && e.key !== "ArrowLeft" && e.key !== "Enter") pending = null;
      const inGallery = Boolean(el && track.contains(el));
      if (e.key === "ArrowRight" || e.key === "ArrowLeft") {
        e.preventDefault();
        // Step from where the gallery is going, so quick presses count every card.
        go((pending ?? activeRef.current) + (e.key === "ArrowRight" ? 1 : -1), inGallery);
      } else if (e.key === "Enter" && (el === document.body || el === document.documentElement || el?.id === "main")) {
        e.preventDefault();
        router.push(`/research/${items[activeRef.current].slug}`);
      }
    };

    measure();
    target = read();
    shown = reduce.matches ? Math.round(target) : target;
    apply(shown);
    // The entrance is CSS (gallery.module.css, turn-in), from the first paint. It plays once
    // per session: the inline script in page.tsx turns it off for a later full load, and
    // leaving the page turns it off for a client-side return (Back, or Activity re-showing it).
    const root = document.documentElement;
    stage.dataset.ready = reduce.matches || root.dataset.galleryIntro === "off" ? "instant" : "intro";

    const ro = new ResizeObserver(() => {
      measure();
      target = read();
      kick();
    });
    ro.observe(document.body);
    const release = () => {
      pending = null;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("wheel", release, { passive: true });
    window.addEventListener("touchstart", release, { passive: true });
    window.addEventListener("keydown", onKey);
    window.__apexGallery = {
      state: () => ({ target, shown, active: activeRef.current, step, pinStart }),
      go: (i) => go(i),
    };
    return () => {
      cancelAnimationFrame(raf);
      window.clearTimeout(settleTimer);
      ro.disconnect();
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("wheel", release);
      window.removeEventListener("touchstart", release);
      window.removeEventListener("keydown", onKey);
      delete window.__apexGallery;
      root.dataset.galleryIntro = "off";
    };
  }, [items, n, router, stations]);

  const onCardClick = (i: number) => (e: MouseEvent<HTMLAnchorElement>) => {
    // A pointer click away from the apex brings that card to the apex; a
    // keyboard activation (detail 0) always opens, since focus centred it.
    if (e.detail !== 0 && i !== activeRef.current) {
      e.preventDefault();
      goRef.current(i);
    }
  };

  return (
    <section className={styles.gallery} aria-labelledby="lab-gallery-title" data-gallery data-fullbleed>
      <div ref={trackRef} className={styles.track} style={{ "--stops": n } as CSSProperties}>
        <div ref={stageRef} className={styles.stage} style={{ "--p": 0 } as CSSProperties}>
          <div className={styles.paper} aria-hidden="true" />

          <header className={styles.top}>
            <h1 id="lab-gallery-title" className={styles.title}>
              Research Lab
            </h1>
            <p className={styles.lede}>
              Eleven chapters in the order the research was done. Each status repeats the recorded
              verdict.
            </p>
          </header>

          <p className={styles.counter} aria-hidden="true">
            <span className={styles.counterNow}>{pad(active + 1)}</span>
            <span className={styles.counterOf}>/ {pad(n)}</span>
          </p>

          <div className={styles.rig}>
            <ArcDrawing preset={WIDE} stations={stations} className={styles.arcWide} />
            <ArcDrawing preset={NARROW} stations={stations} className={styles.arcNarrow} />
            <span className={styles.apexMark} aria-hidden="true" />

            <ol className={styles.cards} aria-label="Research chapters, M01 to M09">
              {items.map((item, i) => {
                const isActive = i === active;
                const f = fractions[i];
                return (
                  <li
                    key={item.slug}
                    ref={(el) => {
                      slotRefs.current[i] = el;
                    }}
                    className={styles.slot}
                    data-active={isActive || undefined}
                    data-supplement={item.supplements ? "" : undefined}
                    style={{ "--d": stations[i], "--ad": stations[i], "--i": stations[i] } as CSSProperties}
                  >
                    <Link
                      ref={(el) => {
                        linkRefs.current[i] = el;
                      }}
                      href={`/research/${item.slug}`}
                      className={styles.card}
                      aria-current={isActive ? "step" : undefined}
                      aria-describedby={`lab-gallery-summary-${item.slug}`}
                      onFocus={() => {
                        if (i !== activeRef.current) goRef.current(i);
                      }}
                      onClick={onCardClick(i)}
                    >
                      <span className={styles.sheetHead}>
                        <span className={styles.code}>{item.code}</span>
                        {item.supplements ? (
                          <span className={styles.supplementOf}>Supplement to {item.supplements}</span>
                        ) : null}
                      </span>
                      <span className={styles.field}>
                        <CardArc f={f} stations={fractions} terminal={i === n - 1} />
                      </span>
                      <span className={styles.titleBlock}>
                        <span className={styles.cardTitle}>{item.title}</span>
                        <span className={styles.state} data-state={item.state}>
                          {item.stateLabel}
                        </span>
                      </span>
                    </Link>
                    <p id={`lab-gallery-summary-${item.slug}`} className={styles.summary}>
                      {item.summary}
                    </p>
                  </li>
                );
              })}
            </ol>
          </div>

          <footer className={styles.bottom}>
            <p className={styles.howto}>
              <span className={styles.howtoKeys}>
                Scroll, or press{" "}
                <kbd className={styles.kbd}>
                  <ArrowLeft />
                  <span className="visually-hidden">Left arrow</span>
                </kbd>{" "}
                <kbd className={styles.kbd}>
                  <ArrowRight />
                  <span className="visually-hidden">Right arrow</span>
                </kbd>
                , to move along the arc. Enter opens the chapter at the apex.
              </span>
              <span className={styles.howtoTouch}>
                Scroll to move along the arc. Tap the centre card to open it.
              </span>
            </p>
            <div className={styles.ruler} aria-hidden="true">
              {items.map((item, i) => (
                <button
                  key={item.slug}
                  type="button"
                  tabIndex={-1}
                  className={styles.rulerStop}
                  data-active={i === active || undefined}
                  data-supplement={item.supplements ? "" : undefined}
                  onClick={() => goRef.current(i)}
                >
                  <span className={styles.rulerTick} />
                  <span className={styles.rulerCode}>{item.code}</span>
                </button>
              ))}
            </div>
          </footer>
        </div>
      </div>
    </section>
  );
}
