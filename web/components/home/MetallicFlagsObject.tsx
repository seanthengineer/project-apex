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
    const io = new IntersectionObserver(
      ([entry]) => {
        inViewRef.current = entry.isIntersecting;
        const idleEl = idleVideoRef.current;
        if (!idleEl) return;
        if (entry.isIntersecting && state === "rest") {
          idleEl.play().catch(() => {});
        } else if (!entry.isIntersecting) {
          idleEl.pause();
        }
      },
      { threshold: 0.05 },
    );
    io.observe(el);
    return () => io.disconnect();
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
