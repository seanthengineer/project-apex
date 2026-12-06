"use client";

/**
 * Loads the transition only in the browser and only on this route, so
 * three.js, React Three Fiber and the car model stay out of every other
 * page's bundle. Before it loads, or without WebGL 2, a poster panel stands in
 * (the production equivalent would be a pre-rendered still of the final frame).
 */
import dynamic from "next/dynamic";
import { useSyncExternalStore } from "react";
import styles from "./transition.module.css";

function Poster({ text }: { text: string }) {
  return (
    <div className={styles.poster} role="img" aria-label={text}>
      <p>{text}</p>
    </div>
  );
}

const TransitionScene = dynamic(() => import("./TransitionScene"), {
  ssr: false,
  loading: () => <Poster text="Loading the WebGL transition." />,
});

function hasWebGL(): boolean {
  try {
    return Boolean(document.createElement("canvas").getContext("webgl2"));
  } catch {
    return false;
  }
}

const noop = () => () => {};

export function TransitionLab() {
  const webgl = useSyncExternalStore(noop, hasWebGL, () => null);
  if (webgl === null) return <Poster text="Loading the WebGL transition." />;
  if (!webgl) {
    return (
      <Poster text="WebGL 2 is unavailable in this browser. A production page would show the pre-rendered final frame instead." />
    );
  }
  return <TransitionScene />;
}
