"use client";

/**
 * The landing page's two destinations (M10 visual refinement, Stages 5 and 6):
 * object-led links in place of the two cards. Each is one accessible target,
 * a link named by its label alone ("Trackside", "Research Lab"), with no
 * subtitle, container, pedestal or border. The objects are equal in size and
 * weight.
 *
 * Hover and keyboard focus wake the object (the circuit turns; the sheets
 * separate and turn towards the visitor) and leave returns it. Activation plays
 * a short hand-over (the circuit turns face on and expands; the sheets separate
 * and turn forward) and then navigates. It is interruption-safe: one activation
 * at a time, a modified click (new tab or window) is left to the browser,
 * reduced motion navigates at once, and the state resets whenever the page is
 * shown again (Back, or a hidden page Next restores).
 *
 * HomeHero reads [data-panel] (entrance as they come into view) and [data-tone]
 * (the car's light answering the hovered destination).
 */
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type MouseEvent } from "react";
import { HungaroringObject, type ObjectState } from "./HungaroringObject";
import { ResearchSheets } from "./ResearchSheets";
import s from "./destinations.module.css";

type Dest = "trackside" | "research";

const HREF: Record<Dest, string> = { trackside: "/trackside", research: "/research" };

/** The hand-over before navigation, ms (matches the longest object move in CSS and HungaroringObject). */
const GO_MS = 640;

export function Destinations() {
  const router = useRouter();
  const [wake, setWake] = useState<Dest | null>(null);
  const [going, setGoing] = useState<Dest | null>(null);
  const timer = useRef<number | null>(null);

  // Shown again (Back, or a cached page restored): every object at rest, nothing pending.
  useEffect(() => {
    const reset = () => {
      if (timer.current !== null) window.clearTimeout(timer.current);
      timer.current = null;
      setGoing(null);
      setWake(null);
    };
    window.addEventListener("pageshow", reset);
    return () => {
      window.removeEventListener("pageshow", reset);
      reset();
    };
  }, []);

  const activate = (e: MouseEvent<HTMLAnchorElement>) => {
    const d = e.currentTarget.dataset.dest as Dest;
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return; // the link navigates now
    e.preventDefault();
    if (going) return;
    const circuit = d === "trackside" ? e.currentTarget.querySelector("svg") : null;
    setGoing(d);
    timer.current = window.setTimeout(() => {
      timer.current = null;
      if (circuit?.isConnected) {
        const { x, y, width, height } = circuit.getBoundingClientRect();
        if (width && height) {
          try {
            window.sessionStorage.setItem("apex:trackside-entrance", JSON.stringify({ t: Date.now(), rect: { x, y, width, height } }));
          } catch {
            // The destination still opens when the browser has disabled session storage.
          }
        }
      }
      router.push(HREF[d]);
    }, GO_MS);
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

  const stateOf = (d: Dest): ObjectState => (going === d ? "go" : wake === d ? "hover" : "rest");

  return (
    <nav id="destinations" className={s.destinations} aria-label="Destinations" data-going={going ?? undefined}>
      <Link
        href={HREF.trackside}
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
          <HungaroringObject state={stateOf("trackside")} />
        </span>
        <span className={s.label}>Trackside</span>
      </Link>
      <Link
        href={HREF.research}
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
