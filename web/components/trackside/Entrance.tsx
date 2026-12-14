import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useRef } from "react";
import styles from "./Entrance.module.css";

gsap.registerPlugin(useGSAP);

const FLAG_SLOT = "apex:trackside-flag-transition";
const LEGACY_SLOT = "apex:trackside-entrance";

function arrivedViaFlagTransition(): boolean {
  try {
    const raw = window.sessionStorage.getItem(FLAG_SLOT);
    if (raw === null) return false;
    window.sessionStorage.removeItem(FLAG_SLOT);
    const age = Date.now() - Number(raw);
    return Number.isFinite(age) && age >= 0 && age < 10_000;
  } catch {
    return false;
  }
}

export function Entrance() {
  const overlay = useRef<HTMLDivElement>(null);

  useGSAP(() => {
    const stage = overlay.current;
    const regions = stage?.parentElement?.querySelectorAll("[data-trackside-enter]");
    try {
      window.sessionStorage.removeItem(LEGACY_SLOT);
    } catch {
      /* ignore */
    }
    if (!stage || !regions) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || arrivedViaFlagTransition()) {
      gsap.set(regions, { clearProps: "opacity,transform" });
      return;
    }

    gsap.fromTo(
      regions,
      { opacity: 0, y: 8 },
      {
        opacity: 1,
        y: 0,
        duration: 0.26,
        stagger: 0.045,
        ease: "power2.out",
        clearProps: "opacity,transform",
      },
    );
  }, { scope: overlay });

  return <div ref={overlay} className={styles.overlay} aria-hidden="true" data-testid="trackside-entrance" />;
}
