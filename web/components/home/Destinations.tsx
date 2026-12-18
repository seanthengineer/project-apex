"use client";

/**
 * The landing page's two destinations: object-led links ("Trackside",
 * "Research Lab") with no card, container, pedestal or border.
 *
 * Trackside uses the approved metallic chequered flags (resting/idle loop,
 * interactive hover response, and full-screen metallic flag transition with
 * synchronised APEX logo movement).
 * Research Lab preserves the paper-stack interaction and PaperHandoff.
 */
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type MouseEvent } from "react";
import { RESEARCH_DEPARTURE, rememberPaper } from "@/components/research-lab/PaperHandoff";
import {
  prefetchTracksideTransitionBlobs,
  startTracksideTransition,
} from "@/components/trackside/TracksideTransition";
import { MetallicFlagsObject, type FlagObjectState } from "./MetallicFlagsObject";
import { ResearchSheets } from "./ResearchSheets";
import s from "./destinations.module.css";

type Dest = "trackside" | "research";

const HREF: Record<Dest, string> = { trackside: "/trackside", research: "/research" };

export function Destinations() {
  const router = useRouter();
  const [wake, setWake] = useState<Dest | null>(null);
  const [going, setGoing] = useState<Dest | null>(null);

  useEffect(() => {
    router.prefetch(HREF.trackside);
    router.prefetch(HREF.research);
    if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      prefetchTracksideTransitionBlobs();
    }
    const reset = () => {
      setGoing(null);
      setWake(null);
    };
    window.addEventListener("pageshow", reset);
    return () => {
      window.removeEventListener("pageshow", reset);
      reset();
    };
  }, [router]);

  const activate = (e: MouseEvent<HTMLAnchorElement>) => {
    const d = e.currentTarget.dataset.dest as Dest;
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (d === "research") {
      if (rememberPaper(e, HREF.research, e.currentTarget.querySelector<HTMLElement>('[data-n="1"]'))) {
        window.dispatchEvent(new Event(RESEARCH_DEPARTURE));
      }
      return;
    }
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    if (going) {
      e.preventDefault();
      return;
    }
    e.preventDefault();
    setGoing("trackside");
    const started = startTracksideTransition(() => {
      router.push(HREF.trackside);
    });
    if (!started) {
      router.push(HREF.trackside);
    }
  };

  const wakeProps = (d: Dest) => ({
    onPointerEnter: (e: { pointerType: string }) => {
      if (e.pointerType === "mouse") setWake(d);
    },
    onPointerLeave: () => setWake((w) => (w === d ? null : w)),
    onFocus: (e: { currentTarget: HTMLElement }) => {
      if (e.currentTarget.matches(":focus-visible")) setWake(d);
    },
    onBlur: () => setWake((w) => (w === d ? null : w)),
  });

  const stateOf = (d: Dest): FlagObjectState => (going === d ? "go" : wake === d ? "hover" : "rest");

  return (
    <nav id="destinations" className={s.destinations} aria-label="Destinations" data-going={going ?? undefined}>
      <Link
        href={HREF.trackside}
        prefetch
        className={s.dest}
        data-dest="trackside"
        data-tone="trackside"
        data-panel=""
        data-rm-fade=""
        data-state={stateOf("trackside")}
        onClick={activate}
        {...wakeProps("trackside")}
      >
        <span className={s.object}>
          <MetallicFlagsObject state={stateOf("trackside")} />
        </span>
        <span className={s.label}>Trackside</span>
      </Link>
      <Link
        href={HREF.research}
        prefetch
        className={s.dest}
        data-dest="research"
        data-tone="research"
        data-panel=""
        data-rm-fade=""
        data-state={stateOf("research")}
        onClick={activate}
        {...wakeProps("research")}
      >
        <span className={s.object}>
          <ResearchSheets />
        </span>
        <span className={s.label}>Research Lab</span>
      </Link>
    </nav>
  );
}
