"use client";

import { useEffect, useRef, useSyncExternalStore } from "react";
import {
  FLAGS_ASSETS,
  supportsVp9AlphaVideo,
  useAssetVariant,
  useMediaQuery,
} from "./assetManifest";
import { warmTracksideTransitionFrames } from "@/components/trackside/TracksideTransition";
import s from "./destinations.module.css";

export type FlagObjectState = "rest" | "hover" | "go";

const subscribeNoop = () => () => {};

export function MetallicFlagsObject({ state }: { state: FlagObjectState }) {
  const rootRef = useRef<HTMLSpanElement>(null);
  const idleVideoRef = useRef<HTMLVideoElement>(null);
  const hoverVideoRef = useRef<HTMLVideoElement>(null);
  const inViewRef = useRef(false);
  const variant = useAssetVariant();
  const reduced = useMediaQuery("(prefers-reduced-motion: reduce)");
  const useAlphaWebm = useSyncExternalStore(subscribeNoop, supportsVp9AlphaVideo, () => true);

  useEffect(() => {
    if (reduced) return;
    const el = rootRef.current;
    if (!el) return;
    let playTimer = 0;

    const clearPlayTimer = () => {
      if (playTimer) {
        window.clearTimeout(playTimer);
        playTimer = 0;
      }
    };

    const scheduleIdlePlay = () => {
      clearPlayTimer();
      playTimer = window.setTimeout(() => {
        playTimer = 0;
        const idleEl = idleVideoRef.current;
        if (idleEl && inViewRef.current && state === "rest" && idleEl.paused) {
          idleEl.play().catch(() => {});
        }
      }, 140);
    };

    const onScroll = () => {
      if (!inViewRef.current || state !== "rest") return;
      const idleEl = idleVideoRef.current;
      // Delay spinning up the VP9-alpha decoder until rapid scroll velocity settles
      if (idleEl && idleEl.paused) {
        scheduleIdlePlay();
      }
    };

    const io = new IntersectionObserver(
      ([entry]) => {
        inViewRef.current = entry.isIntersecting;
        const idleEl = idleVideoRef.current;
        if (!idleEl) return;
        if (entry.isIntersecting && state === "rest") {
          scheduleIdlePlay();
        } else if (!entry.isIntersecting) {
          clearPlayTimer();
          if (!idleEl.paused) idleEl.pause();
        }
      },
      { threshold: 0.05 },
    );
    io.observe(el);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      clearPlayTimer();
      io.disconnect();
      window.removeEventListener("scroll", onScroll);
    };
  }, [reduced, state]);

  useEffect(() => {
    if (reduced) return;
    const idleEl = idleVideoRef.current;
    const hoverEl = hoverVideoRef.current;

    if (state === "hover") {
      warmTracksideTransitionFrames(variant);
      if (idleEl && !idleEl.paused) idleEl.pause();
      if (hoverEl) {
        hoverEl.currentTime = 0;
        hoverEl.play().catch(() => {});
      }
    } else if (state === "go") {
      if (idleEl && !idleEl.paused) idleEl.pause();
      if (hoverEl && !hoverEl.paused) hoverEl.pause();
    } else if (state === "rest") {
      if (hoverEl && !hoverEl.paused) {
        hoverEl.pause();
      }
      if (idleEl && idleEl.paused && inViewRef.current) {
        idleEl.play().catch(() => {});
      }
    }
  }, [state, reduced, variant]);

  const idleAssets = FLAGS_ASSETS.idle[variant];
  const hoverAssets = FLAGS_ASSETS.hover[variant];
  const blendClass = useAlphaWebm ? s.flagsAlpha : s.flagsLighten;

  if (reduced) {
    return (
      <span ref={rootRef} className={s.flags} data-state={state}>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={idleAssets.posterAlpha}
          alt=""
          className={s.flagsPoster}
          decoding="async"
        />
      </span>
    );
  }

  return (
    <span ref={rootRef} className={s.flags} data-state={state}>
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src={useAlphaWebm ? idleAssets.posterAlpha : idleAssets.posterBlack}
        alt=""
        className={`${s.flagsPoster} ${blendClass}`}
        decoding="async"
      />
      <video
        ref={idleVideoRef}
        className={`${s.flagsVideo} ${blendClass}`}
        data-role="idle"
        src={useAlphaWebm ? idleAssets.alphaWebm : idleAssets.blackMp4}
        poster={useAlphaWebm ? idleAssets.posterAlpha : idleAssets.posterBlack}
        loop
        muted
        playsInline
        preload="metadata"
        aria-hidden="true"
      />
      <video
        ref={hoverVideoRef}
        className={`${s.flagsVideo} ${blendClass}`}
        data-role="hover"
        src={useAlphaWebm ? hoverAssets.alphaWebm : hoverAssets.blackMp4}
        muted
        playsInline
        preload="metadata"
        aria-hidden="true"
      />
    </span>
  );
}
