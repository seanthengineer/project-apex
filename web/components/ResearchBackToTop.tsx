"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { usePathname } from "next/navigation";
import { isResearchPage } from "@/lib/milestones";
import { useId, useRef } from "react";
import styles from "./ResearchBackToTop.module.css";

gsap.registerPlugin(useGSAP);

const TEETH = 12;
const SHOW_AFTER = 80;
const TURN_PER_PIXEL = 0.32;
const INTERRUPT_KEYS = new Set(["ArrowUp", "ArrowDown", "PageUp", "PageDown", "Home", "End", "Escape", "Tab"]);

// Each tooth has two angled shoulders and a flat tip. The bore cuts through the solid rim.
const toothProfile = [[-0.5, 13.4], [-0.31, 13.4], [-0.21, 16.6], [0.21, 16.6], [0.31, 13.4]];
const outline = Array.from({ length: TEETH }, (_, tooth) => toothProfile.map(([offset, radius]) => {
  const angle = (tooth + offset) * 2 * Math.PI / TEETH - Math.PI / 2;
  return `${(18 + Math.cos(angle) * radius).toFixed(2)},${(18 + Math.sin(angle) * radius).toFixed(2)}`;
})).flat().join("L");
const silhouette = `M${outline}Z M8.8,18a9.2,9.2 0 1 0 18.4,0a9.2,9.2 0 1 0 -18.4,0Z`;

function GearButton() {
  const control = useRef<HTMLButtonElement>(null);
  const rotor = useRef<HTMLSpanElement>(null);
  const finish = useId();

  useGSAP((context) => {
    const button = control.current!;
    const wheel = rotor.current!;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const turnTo = gsap.quickTo(wheel, "rotation", { duration: 0.2, ease: "power2.out" });
    const setTurn = gsap.quickSetter(wheel, "rotation", "deg");
    let position = Math.max(0, window.scrollY);
    let angle = 0;
    let coastFrom: number | undefined;
    let travel: gsap.core.Tween | null = null;

    const focusTop = () => document.getElementById("main")?.focus({ preventScroll: true });
    const reveal = (visible: boolean) => {
      if (button.hasAttribute("data-visible") === visible) return;
      if (!visible && document.activeElement === button) focusTop();
      button.toggleAttribute("data-visible", visible);
      button.tabIndex = visible ? 0 : -1;
      if (visible) button.removeAttribute("aria-hidden");
      else button.setAttribute("aria-hidden", "true");
    };

    const onScroll = () => {
      const next = Math.max(0, window.scrollY);
      if (!travel && !reduced.matches && next !== position) {
        angle += (next - position) * TURN_PER_PIXEL;
        // quickTo retains its previous tween position when click travel writes the angle directly.
        turnTo(angle, coastFrom);
        coastFrom = undefined;
      }
      position = next;
      reveal(travel !== null || next > SHOW_AFTER);
    };

    const interrupt = () => {
      if (!travel) return;
      travel.kill();
      travel = null;
      angle = Number(gsap.getProperty(wheel, "rotation"));
      coastFrom = angle;
      position = Math.max(0, window.scrollY);
      reveal(position > SHOW_AFTER);
    };

    const goToTop = () => {
      window.scrollTo({ top: 0, behavior: "instant" });
      position = 0;
      focusTop();
      reveal(false);
    };

    const activate = () => {
      if (travel) return;
      turnTo.tween.pause();
      if (reduced.matches) {
        goToTop();
        return;
      }
      const start = window.scrollY;
      const startAngle = Number(gsap.getProperty(wheel, "rotation"));
      const step = { progress: 0 };
      context.add(() => {
        travel = gsap.to(step, {
          progress: 1,
          duration: gsap.utils.clamp(0.46, 0.94, 0.44 + Math.sqrt(start) / 180),
          ease: "power2.inOut",
          onUpdate: () => {
            window.scrollTo({ top: start * (1 - step.progress), behavior: "instant" });
            setTurn(startAngle - 240 * step.progress);
          },
          onComplete: () => {
            angle = startAngle - 240;
            coastFrom = angle;
            travel = null;
            goToTop();
          },
        });
      });
    };

    const onKey = (event: KeyboardEvent) => {
      if (INTERRUPT_KEYS.has(event.key) || (event.key === " " && event.target !== button)) interrupt();
    };
    const onReducedChange = () => {
      if (!reduced.matches) return;
      turnTo.tween.pause();
      const wasTravelling = travel !== null;
      interrupt();
      angle = 0;
      coastFrom = 0;
      setTurn(0);
      if (wasTravelling) goToTop();
    };

    onScroll();
    button.addEventListener("click", activate);
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("wheel", interrupt, { passive: true });
    window.addEventListener("pointerdown", interrupt, { passive: true });
    window.addEventListener("keydown", onKey);
    reduced.addEventListener("change", onReducedChange);
    return () => {
      travel?.kill();
      button.removeEventListener("click", activate);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("wheel", interrupt);
      window.removeEventListener("pointerdown", interrupt);
      window.removeEventListener("keydown", onKey);
      reduced.removeEventListener("change", onReducedChange);
    };
  }, { scope: control });

  return (
    <button ref={control} type="button" className={styles.control} aria-label="Back to top" aria-hidden="true"
      tabIndex={-1} data-menu-inert="" data-testid="research-back-to-top">
      <span className={styles.action} aria-hidden="true">
        <span ref={rotor} className={styles.rotor} data-testid="research-back-to-top-gear">
          <svg width="36" height="36" viewBox="0 0 36 36" focusable="false">
            <defs>
              <linearGradient id={finish} x1="7" y1="2" x2="29" y2="34" gradientUnits="userSpaceOnUse">
                <stop stopColor="var(--metal-mid)" />
                <stop offset="0.36" stopColor="var(--metal-hi)" />
                <stop offset="0.59" stopColor="var(--silver)" />
                <stop offset="1" stopColor="var(--metal-lo)" />
              </linearGradient>
            </defs>
            <path className={styles.gear} d={silhouette} fill={`url(#${finish})`} fillRule="evenodd" />
            <circle className={styles.bevel} cx="18" cy="18" r="11.15" fill="none" />
          </svg>
        </span>
      </span>
    </button>
  );
}

export function ResearchBackToTop() {
  const path = usePathname();
  return isResearchPage(path) ? <GearButton key={path} /> : null;
}
