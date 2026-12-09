"use client";

/**
 * The M01 chapter's client shell: page theme, chrome, scene rail,
 * entrance and scroll reveals. All content is rendered complete on the
 * server; motion only ever starts from that complete state (gsap.from), so
 * with JavaScript or motion off the chapter reads exactly the same.
 *
 * Entrance (first visit per session, motion allowed, or "Replay entrance"):
 * the M01 plate appears as the gallery shows it, its frame opens out to the
 * page, and the opening composes itself: title, question, facts, then the
 * two real speed traces drawn left to right. About two seconds; any wheel,
 * touch, key or click finishes it at once.
 */
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { ScrollTrigger } from "gsap/ScrollTrigger";
import Link from "next/link";
import { useLayoutEffect, useRef, useState, type ReactNode } from "react";
import type { ChapterSlug } from "./intro";
import s from "./chapter.module.css";

gsap.registerPlugin(useGSAP, ScrollTrigger);

type Props = {
  scenes: { id: string; label: string }[];
  plate: ReactNode;
  mark: ReactNode;
  children: ReactNode;
  /**
   * Which chapter this shell serves (default M01, the original). It names the
   * page-theme attribute html[data-<chapter>-chapter], the entrance state
   * html[data-<chapter>-intro], the root marker and the Research Lab return link.
   */
  chapter?: ChapterSlug;
};

export function ChapterShell({ scenes, plate, mark, children, chapter = "m01" }: Props) {
  const themeAttr = `data-${chapter}-chapter`;
  const introData = `${chapter}Intro` as const;
  const root = useRef<HTMLDivElement>(null);
  const overlay = useRef<HTMLDivElement>(null);
  const frame = useRef<SVGRectElement>(null);
  const progress = useRef<HTMLSpanElement>(null);
  const play = useRef<(() => void) | null>(null);
  const [active, setActive] = useState(0);
  const [reduced, setReduced] = useState(false);

  // Hold the page theme while mounted (Next keeps hidden pages in the DOM after Back).
  useLayoutEffect(() => {
    const html = document.documentElement;
    html.setAttribute(themeAttr, "");
    const mq = matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setReduced(mq.matches);
    sync();
    mq.addEventListener("change", sync);
    return () => {
      html.removeAttribute(themeAttr);
      // The intro state is left alone: React re-runs effects in development, and a
      // reverted GSAP context must be able to start the pending entrance again.
      mq.removeEventListener("change", sync);
    };
  }, [themeAttr]);

  useGSAP(
    (_ctx, contextSafe) => {
      const el = root.current!;
      const html = document.documentElement;
      const q = gsap.utils.selector(el);

      // Rail and progress hairline: plain state, no motion.
      q("[data-scene]").forEach((sec, i) => {
        ScrollTrigger.create({
          trigger: sec as Element,
          start: "top 45%",
          end: "bottom 45%",
          onToggle: (st) => st.isActive && setActive(i),
        });
      });
      ScrollTrigger.create({
        trigger: el,
        start: "top top",
        end: "bottom bottom",
        onUpdate: (st) => gsap.set(progress.current, { scaleX: st.progress }),
      });

      const mm = gsap.matchMedia();
      mm.add("(prefers-reduced-motion: no-preference)", () => {
        /* ---------------------------------------------------- entrance */
        const build = () => {
          const ov = overlay.current!;
          const plateEl = ov.querySelector<HTMLElement>("[data-plate]")!;
          const vw = innerWidth;
          const vh = innerHeight;
          gsap.set(ov, { autoAlpha: 1, display: "block" });
          gsap.set(plateEl, { autoAlpha: 1, scale: 1, filter: "blur(0px)" });
          const r = plateEl.getBoundingClientRect();
          const inset = Math.min(18, vw * 0.02);
          const intro = q("[data-intro]");
          const traces = q(`.${s.openTraces} svg`);
          const tl = gsap.timeline({
            defaults: { ease: "power3.out" },
            onComplete: () => {
              gsap.set(ov, { autoAlpha: 0, display: "none" });
              html.dataset[introData] = "done";
              cleanup();
            },
          });
          tl.set(intro, { autoAlpha: 0, y: 16 })
            .set(traces, { clipPath: "inset(0% 100% 0% 0%)" })
            .set(frame.current, { attr: { x: r.left, y: r.top, width: r.width, height: r.height }, autoAlpha: 1 })
            // The plate gives way to its own frame...
            .to(plateEl, { autoAlpha: 0, scale: 1.035, filter: "blur(3px)", duration: 0.4, ease: "power2.out" }, 0.45)
            // ...which opens out to the page's ruled edge.
            .to(
              frame.current,
              { attr: { x: inset, y: inset, width: vw - 2 * inset, height: vh - 2 * inset }, duration: 0.8, ease: "power3.inOut" },
              0.45,
            )
            .to(ov, { backgroundColor: "rgba(237,235,229,0)", duration: 0.55, ease: "power1.out" }, 0.8)
            .to(frame.current, { autoAlpha: 0, duration: 0.4 }, 1.2)
            // The opening composes: title leads, question and facts overlap it.
            .to(intro[0], { autoAlpha: 1, y: 0, duration: 0.75 }, 0.95)
            .to(intro[1], { autoAlpha: 1, y: 0, duration: 0.65 }, 1.03)
            .to(intro[2], { autoAlpha: 1, y: 0, duration: 0.65 }, 1.1)
            .to(intro[3], { autoAlpha: 1, y: 0, duration: 0.5 }, 1.17)
            // The real traces draw across the lap, left to right.
            .to(traces, { clipPath: "inset(0% 0% 0% 0%)", duration: 1.0, ease: "power2.inOut" }, 1.2);

          const finish = () => tl.progress(1);
          const opts = { passive: true } as const;
          const cleanup = () => {
            removeEventListener("wheel", finish);
            removeEventListener("touchstart", finish);
            removeEventListener("keydown", finish);
            removeEventListener("pointerdown", finish);
          };
          addEventListener("wheel", finish, opts);
          addEventListener("touchstart", finish, opts);
          addEventListener("keydown", finish);
          addEventListener("pointerdown", finish, opts);
          html.dataset[introData] = "running";
          return { tl, cleanup };
        };

        let current: ReturnType<typeof build> | null = null;
        const pending = html.dataset[introData];
        if (pending === "play" || pending === "running") current = build();
        play.current = contextSafe!(() => {
          current?.tl.progress(1);
          scrollTo({ top: 0, behavior: "instant" as ScrollBehavior });
          gsap.set(overlay.current, { backgroundColor: "rgba(237,235,229,1)" });
          current = build();
        });

        /* ---------------------------------------------------- scroll reveals */
        ScrollTrigger.batch(q("[data-reveal]"), {
          start: "top 88%",
          once: true,
          onEnter: (batch) =>
            gsap.from(batch, { autoAlpha: 0, y: 14, duration: 0.7, ease: "power3.out", stagger: 0.07, overwrite: true }),
        });

        // Distance rulers grow from the start line, at one rate.
        if (q("[data-ruler-bar]").length)
          gsap.from(q("[data-ruler-bar]"), {
            scaleX: 0,
            transformOrigin: "0% 50%",
            duration: 1.1,
            ease: "power2.inOut",
            stagger: 0.06,
            scrollTrigger: { trigger: q(`.${s.rulers}`)[0], start: "top 80%", once: true },
          });

        // The two durations: the median interval first, then the gap beside it.
        const bars = q("[data-bar]") as unknown as SVGRectElement[];
        if (bars.length) {
          gsap
            .timeline({ scrollTrigger: { trigger: q(`.${s.resFigure}`)[0], start: "top 75%", once: true } })
            .from(bars[0], { scaleX: 0, svgOrigin: `${bars[0].x.baseVal.value} 0`, duration: 0.7, ease: "power2.out" })
            .from(bars[1], { scaleX: 0, svgOrigin: `${bars[1].x.baseVal.value} 0`, duration: 0.25, ease: "power2.out" }, "-=0.1");
        }

        // Reverted mid-entrance (unmount, a development re-run, or motion switched off): drop the
        // input listeners and return to "play", whose CSS fallback always clears the overlay.
        return () => {
          current?.cleanup();
          if (html.dataset[introData] === "running") html.dataset[introData] = "play";
        };
      });

      // The exploded sheets: only where they are drawn as a stack (wide screens).
      mm.add("(prefers-reduced-motion: no-preference) and (min-width: 860px)", () => {
        const list = q("[data-explode]")[0] as HTMLElement | undefined;
        if (!list) return;
        const rows = gsap.utils.toArray<HTMLElement>(list.querySelectorAll("[data-sheet]"));
        const sheets = rows.map((r) => r.querySelector("svg")!);
        const notes = rows.map((r) => r.querySelector("[data-note]")!);
        const leaders = rows.map((r) => r.querySelector("[data-leader]")!);
        const mid = list.offsetHeight / 2;
        gsap
          .timeline({ scrollTrigger: { trigger: list, start: "top 70%", once: true } })
          // Lead: the sheets lift apart from one stack, the outer ones travel furthest.
          .from(sheets, {
            y: (i) => (mid - (rows[i].offsetTop + rows[i].offsetHeight / 2)) * 0.88,
            duration: 1.05,
            ease: "power3.inOut",
            stagger: { each: 0.035, from: "center" },
          })
          // Support: leaders reach out, then the notes arrive at their sheets.
          .from(leaders, { scaleX: 0, transformOrigin: "0% 50%", duration: 0.45, ease: "power2.out", stagger: 0.04 }, 0.8)
          .from(notes, { autoAlpha: 0, x: -8, duration: 0.55, ease: "power3.out", stagger: 0.05 }, 0.92);
      });

      return () => mm.revert();
    },
    { scope: root },
  );

  return (
    <div ref={root} className={s.root} {...{ [`data-${chapter}-root`]: "" }}>
      <span className={s.progress} aria-hidden="true">
        <span ref={progress} />
      </span>

      <header className={s.top}>
        <Link href={`/research#${chapter}`} className={s.back}>
          <svg width="16" height="10" viewBox="0 0 16 10" aria-hidden="true">
            <path d="M16 5H2M6 1L2 5l4 4" fill="none" stroke="currentColor" strokeWidth="1.2" />
          </svg>
          Research Lab
        </Link>
        <Link href="/" className={s.wordmarkLink} aria-label="APEX, home">
          {mark}
        </Link>
        <div className={s.topRight}>
          {reduced ? null : (
            <button type="button" className={s.replay} aria-label="Replay entrance" onClick={() => play.current?.()}>
              <span className={s.replayLong}>Replay entrance</span>
              <span className={s.replayShort}>Replay</span>
            </button>
          )}
        </div>
      </header>

      <nav className={s.rail} aria-label="Chapter scenes">
        <ol>
          {scenes.map((sc, i) => (
            <li key={sc.id}>
              <a href={`#${sc.id}`} aria-current={i === active ? "location" : undefined}>
                <span className={s.railNo}>{String(i + 1).padStart(2, "0")}</span>
                <span className={s.railLabel}>{sc.label}</span>
              </a>
            </li>
          ))}
        </ol>
      </nav>

      <div className={s.main}>{children}</div>

      <div ref={overlay} className={s.entrance} aria-hidden="true">
        <svg className={s.entranceFrame} width="100%" height="100%">
          <rect ref={frame} x="0" y="0" width="0" height="0" />
        </svg>
        <div className={s.entrancePlate}>{plate}</div>
      </div>
    </div>
  );
}
