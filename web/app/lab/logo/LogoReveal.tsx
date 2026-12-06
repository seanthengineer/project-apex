"use client";

/**
 * Corner-to-APEX reveal: LAB PROTOTYPE (M10 Stage 2), not used in production.
 *
 * The approved artwork and tweens live in lab/mark/reveal.tsx (shared with the
 * homepage); this page adds the review controls. One GSAP timeline, scrubbable
 * in either direction.
 */
import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { useCallback, useEffect, useRef, useState } from "react";
import { RevealArt, addReveal, setRevealFinal } from "@/lab/mark/reveal";
import styles from "./logo.module.css";

gsap.registerPlugin(useGSAP);

const ID = "reveal";

declare global {
  interface Window {
    __apexLogo?: { timeline: gsap.core.Timeline; mode: "full" | "reduced" };
  }
}

export function LogoReveal() {
  const root = useRef<HTMLDivElement>(null);
  const range = useRef<HTMLInputElement>(null);
  const clock = useRef<HTMLOutputElement>(null);
  const tlRef = useRef<gsap.core.Timeline | null>(null);
  const [forceReduced, setForceReduced] = useState(false);
  const [speed, setSpeed] = useState(1);
  const [playing, setPlaying] = useState(true);
  const [mode, setMode] = useState<"full" | "reduced">("full");

  const syncControls = useCallback(() => {
    const tl = tlRef.current;
    if (!tl) return;
    if (range.current) range.current.value = String(tl.progress());
    if (clock.current) clock.current.textContent = `${tl.time().toFixed(2)} s`;
  }, []);

  useGSAP(
    () => {
      const scope = root.current!;
      const q = gsap.utils.selector(scope);
      const mm = gsap.matchMedia();
      mm.add(
        { reduce: "(prefers-reduced-motion: reduce)", full: "(prefers-reduced-motion: no-preference)" },
        (ctx) => {
          const reduced = forceReduced || Boolean(ctx.conditions?.reduce);
          setMode(reduced ? "reduced" : "full");
          const tl = gsap.timeline({ onUpdate: syncControls, onComplete: () => setPlaying(false) });
          tlRef.current = tl;
          window.__apexLogo = { timeline: tl, mode: reduced ? "reduced" : "full" };

          if (reduced) {
            // Designed reduced-motion state: the finished mark, a short fade only.
            setRevealFinal(scope);
            tl.fromTo(q("[data-l=mark]"), { opacity: 0 }, { opacity: 1, duration: 0.2, ease: "none" });
          } else {
            addReveal(scope, tl, 0);
          }
          tl.timeScale(speed);
          setPlaying(true);
          root.current?.removeAttribute("data-pending");
          return () => {
            tl.kill();
            tlRef.current = null;
          };
        },
      );
      return () => mm.revert();
    },
    { scope: root, dependencies: [forceReduced], revertOnUpdate: true },
  );

  useEffect(() => {
    tlRef.current?.timeScale(speed);
  }, [speed]);

  const replay = () => {
    tlRef.current?.restart();
    setPlaying(true);
  };
  const togglePlay = () => {
    const tl = tlRef.current;
    if (!tl) return;
    if (tl.progress() >= 1) {
      replay();
    } else if (tl.paused()) {
      tl.play();
      setPlaying(true);
    } else {
      tl.pause();
      setPlaying(false);
    }
  };
  const skip = () => {
    tlRef.current?.progress(1);
    setPlaying(false);
  };
  const scrub = (value: number) => {
    const tl = tlRef.current;
    if (!tl) return;
    tl.pause();
    tl.progress(value);
    setPlaying(false);
    syncControls();
  };

  return (
    <div className={styles.reveal}>
      <div
        ref={root}
        className={styles.stage}
        data-pending=""
        role="group"
        aria-label="Logo reveal stage. Press Escape to skip to the finished mark."
        tabIndex={0}
        onKeyDown={(e) => {
          if (e.key === "Escape") skip();
        }}
      >
        <RevealArt id={ID} className={styles.stageSvg} />
      </div>

      <div className={styles.controls} aria-label="Prototype controls" role="group">
        <button type="button" onClick={togglePlay}>
          {playing ? "Pause" : "Play"}
        </button>
        <button type="button" onClick={replay}>
          Replay
        </button>
        <button type="button" onClick={skip}>
          Skip to end
        </button>
        <label className={styles.scrub}>
          <span>Timeline</span>
          <input
            ref={range}
            type="range"
            min={0}
            max={1}
            step={0.001}
            defaultValue={0}
            onInput={(e) => scrub(Number((e.target as HTMLInputElement).value))}
          />
        </label>
        <output ref={clock} className={styles.clock} aria-live="off">
          0.00 s
        </output>
        <label className={styles.select}>
          <span>Speed</span>
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
            <option value={1}>1×</option>
            <option value={0.5}>0.5×</option>
            <option value={0.25}>0.25×</option>
          </select>
        </label>
        <label className={styles.check}>
          <input
            type="checkbox"
            checked={forceReduced}
            onChange={(e) => setForceReduced(e.target.checked)}
          />
          <span>Preview reduced motion</span>
        </label>
        <p className={styles.mode} data-testid="reveal-mode">
          Mode: {mode === "reduced" ? "reduced motion (final mark, 0.2 s fade)" : "full sequence"}
        </p>
      </div>
    </div>
  );
}
