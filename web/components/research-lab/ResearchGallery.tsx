"use client";

/**
 * The Research Lab (/research): nine suspended plates on an invisible arc.
 * Approved by the owner as Research Lab Prototype 02 (M10 Stage 3) and
 * promoted unchanged to production in Stage 3B; the lab route
 * /lab/research-gallery-02 renders the same component for comparison.
 *
 * Motion model (one continuous parameter):
 *   - The page scrolls natively. A tall track holds a sticky stage; a
 *     ScrollTrigger maps scroll progress to a target position t in chapter
 *     units (0 = the first chapter) and snaps the page to whole chapters when the
 *     hand stops (directional, so one wheel notch moves one plate).
 *   - The rendered position p follows t through a critically damped spring
 *     (smoothDamp), so motion keeps its velocity when the direction reverses
 *     and never snaps.
 *   - Every plate's pose is a pure function of d = i - p: position on a circle
 *     of radius R (x = R sin(d*step), y = R(1 - cos(d*step))), depth, lean,
 *     turn toward the viewer, scale and opacity. Depth is real 3D translateZ
 *     inside one preserve-3d context, so the stacking order follows depth and
 *     no z-index ever changes. The measured velocity adds a slight sway.
 *   - Keyboard and direct selection move the page to the chosen chapter
 *     instantly; the spring carries the plates there.
 *   - Entrance (once per session, not under reduced motion): the plates come
 *     forward out of depth and settle along the arc while the chrome resolves.
 *   - Reduced motion: p is the nearest whole chapter, the plates do not
 *     travel, and each change is a short opacity fade.
 */
import Link from "next/link";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import { useGSAP } from "@gsap/react";
import {
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type CSSProperties,
  type FocusEvent,
  type MouseEvent,
  type ReactNode,
} from "react";
import { CHAPTER_EVENT } from "@/components/SiteMenu";
import { arrivePaper, hasPaperHandoff, rememberPaper } from "./PaperHandoff";
import { INTRO_KEY } from "./intro";
import type { ExhibitEntry } from "./content";
import s from "./gallery.module.css";

gsap.registerPlugin(ScrollTrigger, useGSAP);

declare global {
  interface Window {
    /** Test and evidence hook: live motion state and direct selection (read-only state). */
    __apexGallery02?: {
      readonly target: number;
      readonly p: number;
      readonly intro: number;
      goTo: (i: number) => void;
    };
  }
}

/* ------------------------------------------------------------------ pose */

/** Radius of the invisible arc, in plate widths. */
const R_W = 4.2;
/** Depth per chapter of distance, in plate widths. */
const DZ_W = 0.28;
/** Lift of the centred plate, in plate widths. */
const LIFT_W = 0.035;
const SMOOTH_TIME = 0.23; // s, spring settle scale
const MAX_SPEED = 18; // chapters per second

const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const smoothstep = (a: number, b: number, u: number) => {
  const t = clamp((u - a) / (b - a), 0, 1);
  return t * t * (3 - 2 * t);
};
const pad = (v: number) => String(v).padStart(2, "0");
/** Scroll positions are rounded to device pixels: within 0.005 of a chapter is that chapter. */
const quantise = (t: number) => (Math.abs(t - Math.round(t)) < 0.005 ? Math.round(t) : t);

type Pose = {
  x: number; // plate widths
  y: number;
  z: number;
  rz: number; // rad
  ry: number;
  scale: number;
  opacity: number;
  lift: number; // 0..1
};

/** The pose of a plate at distance d (chapters) from the centre. */
function pose(d: number, step: number, sway: number, intro: number): Pose {
  const ad = Math.abs(d);
  const th = clamp(d, -4.4, 4.4) * step;
  const lift = 1 - smoothstep(0, 1, ad);
  // Opaque while on the stage, fading only as it leaves (from 2.6 chapters out). Over the burgundy
  // room a part-faded board is neither dark nor light (owner's corrections, 10 December 2026).
  const fade = 1 - smoothstep(2.6, 3.6, ad);
  return {
    x: R_W * Math.sin(th),
    y: R_W * (1 - Math.cos(th)) - LIFT_W * lift + 0.18 * intro,
    z: -DZ_W * ad - 1.5 * intro,
    rz: th * 0.28,
    ry: -th * 0.85 - sway,
    scale: 1 - 0.1 * Math.min(ad, 3),
    opacity: fade * (1 - smoothstep(0.45, 1, intro)),
    lift,
  };
}

/** Server and pre-hydration rest pose: the same function, in CSS units. */
function restStyle(i: number): CSSProperties {
  const p = pose(i, 0.3, 0, 0);
  // x and y use the breakpoint's --step so phones start where the client will.
  return {
    "--i": i,
    transform:
      `translate3d(calc(var(--card-w) * ${R_W} * sin(${i} * var(--step) * 1rad)),` +
      ` calc(var(--card-w) * (${R_W} * (1 - cos(${i} * var(--step) * 1rad)) - ${(LIFT_W * p.lift).toFixed(4)})),` +
      ` calc(var(--card-w) * ${p.z.toFixed(4)}))` +
      ` rotateZ(calc(${i} * var(--step) * 0.28rad)) rotateY(calc(${i} * var(--step) * -0.85rad))` +
      ` scale(${p.scale.toFixed(4)})`,
    opacity: Number(p.opacity.toFixed(3)),
  } as CSSProperties;
}

/** Critically damped spring toward a target (after Game Programming Gems 4, 1.10). */
function smoothDamp(cur: number, target: number, vel: number, dt: number) {
  const omega = 2 / SMOOTH_TIME;
  const x = omega * dt;
  const exp = 1 / (1 + x + 0.48 * x * x + 0.235 * x * x * x);
  const maxChange = MAX_SPEED * SMOOTH_TIME;
  const change = clamp(cur - target, -maxChange, maxChange);
  const goal = cur - change;
  const temp = (vel + omega * change) * dt;
  let v = (vel - omega * temp) * exp;
  let out = goal + (change + temp) * exp;
  if (target - cur > 0 === out > target) {
    out = target;
    v = 0;
  }
  return [out, v] as const;
}

/* ------------------------------------------------------------------ gallery */

type Props = {
  exhibits: readonly ExhibitEntry[];
  /** One server-rendered drawing per exhibit, in the same order. */
  plates: readonly ReactNode[];
  /** Lab only: the prototype note under the introduction and in the index sheet. */
  labNote?: string;
};

type Sim = {
  target: number;
  p: number;
  v: number;
  shown: number;
  sway: number;
  intro: number;
  step: number;
  w: number;
  tickW: number;
  dirty: boolean;
  interacted: boolean;
  rm: boolean;
  /** Last chapter the plates came to rest on, and the resize lock. */
  settled: number;
  resizing: boolean;
  /** A chapter link was followed: no more #slug writes, which would cancel the navigation. */
  leaving: boolean;
  goTo: (i: number) => void;
};

export function ResearchGallery({ exhibits, plates, labNote }: Props) {
  const n = exhibits.length;
  const uid = useId();
  const root = useRef<HTMLDivElement>(null);
  const track = useRef<HTMLDivElement>(null);
  const stage = useRef<HTMLDivElement>(null);
  const carousel = useRef<HTMLDivElement>(null);
  const marker = useRef<HTMLSpanElement>(null);
  const cards = useRef<(HTMLAnchorElement | null)[]>([]);
  const shadows = useRef<(HTMLSpanElement | null)[]>([]);
  const captions = useRef<(HTMLDivElement | null)[]>([]);
  const sim = useRef<Sim>({
    target: 0,
    p: 0,
    v: 0,
    shown: 0,
    sway: 0,
    intro: 0,
    step: 0.3,
    w: 340,
    tickW: 24,
    dirty: true,
    interacted: false,
    rm: false,
    settled: 0,
    resizing: false,
    leaving: false,
    goTo: () => {},
  });

  const [active, setActive] = useState(0);
  const [swapped, setSwapped] = useState(false);
  const [announce, setAnnounce] = useState("");

  // The page theme (gallery.module.css) follows this mark, set before paint on every visit,
  // client navigations included, and removed when Next hides the page after Back.
  useLayoutEffect(() => {
    const d = document.documentElement;
    d.setAttribute("data-research-lab", "");
    return () => d.removeAttribute("data-research-lab");
  }, []);

  useGSAP(
    () => {
      const S = sim.current;
      // Shown again (first visit, or Back after Next kept the page hidden): links may write #slug.
      S.leaving = false;
      const trackEl = track.current!;
      const stageEl = stage.current!;
      const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
      S.rm = mq.matches;
      const incomingPaper = location.pathname === "/research" && hasPaperHandoff("/research");
      if (incomingPaper) window.scrollTo({ top: 0, behavior: "instant" });

      const measure = () => {
        const first = cards.current[0];
        if (first) S.w = first.offsetWidth || S.w;
        const step = parseFloat(getComputedStyle(first ?? stageEl).getPropertyValue("--step"));
        if (Number.isFinite(step) && step > 0) S.step = step;
        const tick = stageEl.querySelector<HTMLElement>(`.${s.tick}`);
        if (tick) S.tickW = tick.offsetWidth;
        S.dirty = true;
      };

      const hiddenCards = new Array<boolean>(n).fill(false);
      const hiddenCaps = new Array<boolean>(n).fill(false);

      const render = (shown: number, sway: number) => {
        const W = S.w;
        for (let i = 0; i < n; i++) {
          const el = cards.current[i];
          if (!el) continue;
          const q = pose(i - shown, S.step, sway, S.intro);
          const cardOff = q.opacity < 0.001;
          if (cardOff && hiddenCards[i]) {
            const cap = captions.current[i];
            if (cap && !hiddenCaps[i]) {
              hiddenCaps[i] = true;
              cap.style.opacity = "0";
              cap.style.visibility = "hidden";
            }
            continue;
          }
          hiddenCards[i] = cardOff;
          el.style.transform =
            `translate3d(${(q.x * W).toFixed(2)}px, ${(q.y * W).toFixed(2)}px, ${(q.z * W).toFixed(2)}px)` +
            ` rotateZ(${q.rz.toFixed(4)}rad) rotateY(${q.ry.toFixed(4)}rad) scale(${q.scale.toFixed(4)})`;
          el.style.opacity = cardOff ? "0" : q.opacity.toFixed(3);
          // Faded plates stay focusable (keyboard users can reach every chapter); only the pointer skips them.
          el.style.pointerEvents = q.opacity < 0.01 ? "none" : "";
          const sh = shadows.current[i];
          if (sh) {
            // The plate lifts; its shadow stays on the floor, wider and lighter.
            sh.style.transform = `translateY(${(LIFT_W * q.lift * W).toFixed(2)}px) scale(${(1 + 0.08 * q.lift).toFixed(3)})`;
            sh.style.opacity = (0.95 - 0.3 * q.lift).toFixed(3);
          }
          const cap = captions.current[i];
          if (cap) {
            const d = i - shown;
            // Sequential crossfade: the outgoing caption is gone before the next arrives (no overlapping text).
            const o = (1 - smoothstep(0.08, 0.45, Math.abs(d))) * (1 - smoothstep(0, 0.6, S.intro));
            const capOff = o < 0.01;
            if (capOff && hiddenCaps[i]) continue;
            hiddenCaps[i] = capOff;
            cap.style.opacity = capOff ? "0" : o.toFixed(3);
            cap.style.transform = `translateY(${(clamp(d, -1, 1) * 10).toFixed(2)}px)`;
            cap.style.visibility = capOff ? "hidden" : "";
          }
        }
        if (marker.current) {
          marker.current.style.transform = `translateX(${(clamp(shown, 0, n - 1) * S.tickW).toFixed(2)}px)`;
        }
      };

      let last = -1;
      let lastRm = -1;
      let settleTimer = 0;
      const onActive = (i: number) => {
        if (i === last) return;
        last = i;
        setActive(i);
        if (!S.interacted) return;
        setSwapped(true);
        window.clearTimeout(settleTimer);
        settleTimer = window.setTimeout(() => {
          // A history write during a pending client navigation cancels it (plates do not
          // prefetch, so under load the chapter request can outlast this delay).
          if (S.leaving) return;
          const e = exhibits[i];
          setAnnounce(`${e.code}, ${e.title}. Chapter ${i + 1} of ${n}.`);
          history.replaceState(history.state, "", `#${e.slug}`);
        }, 380);
      };

      const tick = (_time: number, deltaMs: number) => {
        const dt = clamp(deltaMs / 1000, 1 / 240, 1 / 20);
        if (S.rm) {
          const q = clamp(Math.round(S.target), 0, n - 1);
          if (q !== lastRm || S.dirty) {
            if (lastRm !== -1 && q !== lastRm && carousel.current) {
              carousel.current.animate([{ opacity: 0.2 }, { opacity: 1 }], {
                duration: 260,
                easing: "ease-out",
              });
            }
            lastRm = q;
            if (!S.resizing) S.settled = q;
            S.p = S.shown = q;
            S.v = 0;
            S.dirty = false;
            render(q, 0);
            onActive(q);
          }
          return;
        }
        const wasResting =
          Math.abs(S.p - S.target) < 5e-4 && Math.abs(S.v) < 5e-3 && S.intro === 0 && Math.abs(S.sway) < 5e-4;
        if (wasResting && !S.dirty) return;
        [S.p, S.v] = smoothDamp(S.p, S.target, S.v, dt);
        const nowResting =
          Math.abs(S.p - S.target) < 5e-4 && Math.abs(S.v) < 5e-3 && S.intro === 0;
        let shown: number;
        if (nowResting && Math.abs(S.sway) < 5e-4) {
          S.p = S.target;
          S.v = 0;
          S.sway = 0;
          shown = S.p;
          S.shown = shown;
          if (!S.resizing) S.settled = clamp(Math.round(S.target), 0, n - 1);
        } else {
          shown = S.p - 2.4 * S.intro;
          const vel = (shown - S.shown) / dt;
          S.shown = shown;
          // Sway follows the measured velocity, low-passed so it reads as inertia.
          S.sway += (clamp(vel, -5, 5) * 0.03 - S.sway) * Math.min(1, dt * 10);
        }
        S.dirty = false;
        render(shown, S.sway);
        onActive(clamp(Math.round(shown), 0, n - 1));
      };

      measure();
      let ready = false;

      // Resize events run before the scroll events a resize causes, and the
      // ScrollTrigger refresh is debounced: hold the chapter in between.
      let resizeTimer = 0;
      const onResize = () => {
        if (!S.resizing) {
          S.resizing = true;
          S.settled = clamp(Math.round(S.target), 0, n - 1);
        }
        window.clearTimeout(resizeTimer);
        // Fallback when no refresh follows (ScrollTrigger ignores some mobile resizes).
        resizeTimer = window.setTimeout(() => {
          if (!S.resizing) return;
          S.resizing = false;
          S.target = quantise(st.progress * (n - 1));
        }, 700);
      };
      window.addEventListener("resize", onResize);

      // Snap fallback. ScrollTrigger schedules no snap for scrolling in its first half second
      // (its start-up guard), so an immediate wheel or swipe on a direct load could leave the
      // plates resting between chapters. When the page has been still for a moment, off a
      // whole chapter and with no pointer down, settle in the direction of travel. After
      // ScrollTrigger's own snap this finds a whole chapter and does nothing.
      let pressed = false;
      const settleCheck = gsap
        .delayedCall(0.45, () => {
          if (pressed || S.resizing) return;
          const t = S.target;
          if (Math.abs(t - Math.round(t)) < 0.005) return;
          S.goTo(st.direction < 0 ? Math.floor(t) : Math.ceil(t));
        })
        .pause();
      const onDown = () => {
        pressed = true;
      };
      const onUp = () => {
        pressed = false;
        settleCheck.restart(true);
      };
      window.addEventListener("pointerdown", onDown, { passive: true });
      window.addEventListener("pointerup", onUp, { passive: true });
      window.addEventListener("pointercancel", onUp, { passive: true });

      const st = ScrollTrigger.create({
        trigger: trackEl,
        start: "top top",
        end: "bottom bottom",
        snap: {
          snapTo: 1 / (n - 1),
          // Reduced motion: the page still settles (a zero duration disables snapping); the plates never travel.
          duration: S.rm ? 0.1 : { min: 0.22, max: 0.48 },
          delay: 0.06,
          ease: "power2.inOut",
          directional: true,
        },
        onUpdate: (self) => {
          if (S.resizing) return; // the track is changing length: hold the chapter
          S.target = quantise(self.progress * (n - 1));
          S.interacted = true;
          settleCheck.restart(true);
        },
        onRefresh: (self) => {
          measure();
          if (!ready) {
            S.target = quantise(self.progress * (n - 1));
            return;
          }
          // A resize changes the track length: stay on the chapter in view.
          const k = S.resizing ? S.settled : clamp(Math.round(S.target), 0, n - 1);
          S.resizing = false;
          window.clearTimeout(resizeTimer);
          S.target = k;
          window.scrollTo({ top: self.start + ((self.end - self.start) * k) / (n - 1), behavior: "instant" });
        },
      });

      const yOf = (i: number) => st.start + ((st.end - st.start) * i) / (n - 1);
      S.goTo = (i: number) => {
        const k = clamp(Math.round(i), 0, n - 1);
        S.interacted = true;
        S.target = k;
        window.scrollTo({ top: yOf(k), behavior: "instant" });
      };

      // Start where the page is (restored scroll) or where the link points.
      const fromHash = exhibits.findIndex((e) => `#${e.slug}` === window.location.hash);
      if (incomingPaper) {
        S.target = 0;
      } else if (fromHash >= 0) {
        window.scrollTo({ top: yOf(fromHash), behavior: "instant" });
        S.target = fromHash;
      } else {
        S.target = quantise(st.progress * (n - 1));
      }
      S.p = S.shown = S.target;

      const play = document.documentElement.dataset.g2Intro === "play" && !S.rm && !incomingPaper;
      if (play) {
        S.intro = 1;
        stageEl.dataset.intro = "on";
        gsap.to(S, {
          intro: 0,
          duration: 2.1,
          ease: "power4.out",
          onUpdate: () => {
            S.dirty = true;
            if (S.intro < 0.5 && stageEl.dataset.intro === "on") stageEl.dataset.intro = "off";
          },
          onComplete: () => {
            S.intro = 0;
            S.dirty = true;
            document.documentElement.dataset.g2Intro = "done";
          },
        });
      } else {
        S.intro = 0;
        stageEl.dataset.intro = "off";
      }
      render(S.shown - 2.4 * S.intro, 0);
      stageEl.dataset.ready = "true";
      if (incomingPaper) {
        const face = cards.current[Math.round(S.shown)]?.querySelector<HTMLElement>(`.${s.face}`);
        if (face) arrivePaper("/research", face);
        document.documentElement.dataset.g2Intro = "done";
        try { sessionStorage.setItem(INTRO_KEY.research, "1"); } catch { /* Storage is optional. */ }
      }
      ready = true;
      gsap.ticker.add(tick);

      const onMotion = () => {
        S.rm = mq.matches;
        S.dirty = true;
      };
      mq.addEventListener("change", onMotion);

      const onKey = (e: KeyboardEvent) => {
        if (e.defaultPrevented || e.altKey || e.ctrlKey || e.metaKey) return;
        if (document.documentElement.dataset.siteMenu === "open") return;
        const t = e.target as HTMLElement | null;
        if (t?.closest("input, textarea, select, [contenteditable='true']")) return;
        const dir =
          e.key === "ArrowDown" || e.key === "ArrowRight" ? 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? -1 : 0;
        if (!dir) return;
        const rect = trackEl.getBoundingClientRect();
        // The non-sticky header can still be above the visible first plate at page top.
        const atEntrance = location.pathname === "/research" && window.scrollY <= 1 && rect.top < window.innerHeight / 3
          && (e.key === "ArrowLeft" || e.key === "ArrowRight");
        if ((!atEntrance && rect.top > 1) || rect.bottom < window.innerHeight - 1) return;
        e.preventDefault();
        S.goTo(Math.round(S.target) + dir);
      };
      window.addEventListener("keydown", onKey);

      const onHash = () => {
        const i = exhibits.findIndex((e) => `#${e.slug}` === window.location.hash);
        if (i >= 0) S.goTo(i);
      };
      window.addEventListener("hashchange", onHash);

      window.__apexGallery02 = {
        get target() {
          return S.target;
        },
        get p() {
          return S.shown;
        },
        get intro() {
          return S.intro;
        },
        goTo: (i: number) => S.goTo(i),
      };

      return () => {
        gsap.ticker.remove(tick);
        mq.removeEventListener("change", onMotion);
        window.removeEventListener("keydown", onKey);
        window.removeEventListener("hashchange", onHash);
        window.removeEventListener("resize", onResize);
        window.removeEventListener("pointerdown", onDown);
        window.removeEventListener("pointerup", onUp);
        window.removeEventListener("pointercancel", onUp);
        settleCheck.kill();
        window.clearTimeout(settleTimer);
        window.clearTimeout(resizeTimer);
        delete window.__apexGallery02;
      };
    },
    { scope: root },
  );

  const select = (i: number) => (e: MouseEvent<HTMLAnchorElement>) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    // A plate away from the centre comes to the centre; the centred plate opens its chapter.
    if (i !== Math.round(sim.current.target)) {
      e.preventDefault();
      sim.current.goTo(i);
    } else {
      sim.current.leaving = true;
      const href = `/research/${exhibits[i].slug}`;
      rememberPaper(e, href, e.currentTarget.querySelector<HTMLElement>(`.${s.face}`));
    }
  };

  const focusPlate = (i: number) => (e: FocusEvent<HTMLAnchorElement>) => {
    if (!e.currentTarget.matches(":focus-visible")) return;
    if (i !== Math.round(sim.current.target)) sim.current.goTo(i);
  };

  // Chosen from the site menu (components/SiteMenu.tsx): the plate comes to the centre and
  // takes focus. The menu sends the event once its sheet has closed and the page is no longer inert.
  useEffect(() => {
    const onChapter = (e: Event) => {
      const i = (e as CustomEvent<number>).detail;
      if (!Number.isInteger(i) || i < 0 || i >= n) return;
      sim.current.goTo(i);
      cards.current[i]?.focus({ preventScroll: true });
    };
    window.addEventListener(CHAPTER_EVENT, onChapter);
    return () => window.removeEventListener(CHAPTER_EVENT, onChapter);
  }, [n]);

  return (
    <div ref={root} className={s.root} data-immersive="">
      <div ref={track} className={s.track} style={{ "--n": n } as CSSProperties}>
        <div ref={stage} className={s.stage}>
          <div className={s.geometry} aria-hidden="true">
            <span className={s.axisLine} />
            <span className={s.cross} data-at="tl" />
            <span className={s.cross} data-at="tr" />
            <span className={s.cross} data-at="bl" />
            <span className={s.cross} data-at="br" />
          </div>

          <div className={`${s.top} ${s.chrome}`}>
            <div className={s.heading}>
              <h1>Nine chapters exploring the science of Formula 1 qualifying performance.</h1>
              <p className={s.lede}>
                From telemetry measurement and spatial alignment to corner dynamics, repeatability,
                timing uncertainty and the interpretation of evidence.
              </p>
              {labNote ? <p className={s.labNote}>{labNote}</p> : null}
            </div>
            <p className={s.hint}>Scroll, swipe or use the arrow keys. Select the centred plate to open its chapter.</p>
          </div>

          <div className={s.field}>
          <div className={s.space}>
            <div ref={carousel} className={s.carousel}>
              {exhibits.map((e, i) => (
                <Link
                  key={e.slug}
                  href={`/research/${e.slug}`}
                  prefetch={i === active}
                  ref={(el) => {
                    cards.current[i] = el;
                  }}
                  className={s.plate}
                  data-material={e.material}
                  data-active={i === active}
                  data-slug={e.slug}
                  style={restStyle(i)}
                  aria-describedby={`${uid}-cap-${i} ${uid}-art-${i}`}
                  onClick={select(i)}
                  onFocus={focusPlate(i)}
                >
                  <span
                    className={s.shadow}
                    ref={(el) => {
                      shadows.current[i] = el;
                    }}
                    aria-hidden="true"
                  />
                  <span className={s.face}>
                    <span className={s.plateTop}>
                      <span className={s.plateCode}>{e.code}</span>
                      <span className={s.plateContext}>{e.context}</span>
                    </span>
                    <span className={s.art}>{plates[i]}</span>
                    <span className={s.plateFoot}>
                      <span className={s.plateTitle}>{e.title}</span>
                      <span className={s.plateState}>
                        <span className={s.stateText}>{e.subject}</span>
                      </span>
                    </span>
                  </span>
                </Link>
              ))}
            </div>
          </div>
          </div>

          <div className={`${s.captions} ${s.chrome}`}>
            {exhibits.map((e, i) => (
              <div
                key={e.slug}
                id={`${uid}-cap-${i}`}
                ref={(el) => {
                  captions.current[i] = el;
                }}
                className={s.caption}
                inert={i !== active}
                style={{ opacity: i === 0 ? 1 : 0, visibility: i === 0 ? undefined : "hidden" }}
              >
                <p className={s.captionTitle}>
                  {e.code} · {e.title}
                </p>
                <p className={s.captionText}>{e.description}</p>
                {e.includes ? (
                  <p className={s.captionMore}>
                    Includes{" "}
                    <Link href={`/research/${e.includes.slug}`} prefetch={false}>
                      {e.includes.code}, {e.includes.title}
                    </Link>
                  </p>
                ) : null}
              </div>
            ))}
          </div>

          <div className={`${s.bottom} ${s.chrome}`}>
            <p className={s.counter} aria-hidden="true" data-counter="">
              <span key={active} className={`${s.counterNow} ${swapped ? s.counterNowSwap : ""}`}>
                {pad(active + 1)}
              </span>
              <span className={s.counterOf}>/ {pad(n)}</span>
            </p>
            <div className={s.ticks} aria-hidden="true">
              <span className={s.tickRail} />
              {exhibits.map((e, i) => (
                <button
                  key={e.slug}
                  type="button"
                  tabIndex={-1}
                  className={s.tick}
                  title={`${e.code}, ${e.title}`}
                  onClick={() => sim.current.goTo(i)}
                />
              ))}
              <span ref={marker} className={s.tickMarker} />
            </div>
          </div>

          {/* Drawing descriptions, referenced by each plate (aria-describedby); not read twice in sequence. */}
          <div hidden>
            {exhibits.map((e, i) => (
              <p key={e.slug} id={`${uid}-art-${i}`}>
                {e.artLabel}
              </p>
            ))}
          </div>

          <p className={s.sr} aria-live="polite" aria-atomic="true">
            {announce}
          </p>
        </div>
      </div>
    </div>
  );
}
