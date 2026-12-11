import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useRef } from "react";
import { HungaroringSilhouette } from "./HungaroringSilhouette";
import styles from "./Entrance.module.css";

gsap.registerPlugin(useGSAP);

type Handoff = { t: number; rect: { x: number; y: number; width: number; height: number } };
const SLOT = "apex:trackside-entrance";

function readHandoff(): Handoff["rect"] | null {
  try {
    const raw = window.sessionStorage.getItem(SLOT);
    if (raw === null) return null;
    window.sessionStorage.removeItem(SLOT);
    const value: Handoff | null = JSON.parse(raw);
    const age = Date.now() - (value?.t ?? NaN);
    const rect = value?.rect;
    if (!Number.isFinite(age) || age < 0 || age > 4000 || !rect
      || ![rect.x, rect.y, rect.width, rect.height].every(Number.isFinite) || rect.width <= 0 || rect.height <= 0) return null;
    return rect;
  } catch {
    return null;
  }
}

export function Entrance() {
  const overlay = useRef<HTMLDivElement>(null);
  const handoff = useRef<Handoff["rect"] | null>(null);

  useGSAP(() => {
    const stage = overlay.current;
    const regions = stage?.parentElement?.querySelectorAll("[data-trackside-enter]");
    const incoming = readHandoff();
    if (incoming) handoff.current = incoming;
    if (!stage || !regions) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      handoff.current = null;
      return;
    }

    const rect = handoff.current;
    const timeline = gsap.timeline({
      defaults: { ease: "power2.out" },
      onStart: () => { handoff.current = null; },
    });
    if (rect) {
      const width = Math.min(rect.width, window.innerWidth * 1.5);
      const height = Math.min(rect.height, window.innerHeight * 1.5);
      gsap.set(stage, { x: rect.x, y: rect.y, width, height, autoAlpha: 1, transformPerspective: 850 });
      timeline.to(stage, {
        x: (window.innerWidth - width) / 2,
        y: (window.innerHeight - height) / 2,
        scale: Math.max(2.5, 1.15 * window.innerWidth / width, 1.15 * window.innerHeight / height),
        rotationX: -27,
        rotationY: 12,
        autoAlpha: 0,
        duration: 0.7,
        ease: "power2.in",
      }, 0);
    }
    timeline.fromTo(regions, { opacity: 0, y: 8 }, {
      opacity: 1, y: 0, duration: 0.26, stagger: 0.045, clearProps: "opacity,transform",
    }, rect ? 0.23 : 0);
  }, { scope: overlay });

  return (
    <div ref={overlay} className={styles.overlay} aria-hidden="true" data-testid="trackside-entrance">
      <HungaroringSilhouette />
    </div>
  );
}
