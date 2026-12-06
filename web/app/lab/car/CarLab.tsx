"use client";

/**
 * Loads the WebGL scene only in the browser and only on this route, so
 * three.js and React Three Fiber stay out of every other page's bundle.
 * Before it loads, or where WebGL is unavailable, a static poster panel
 * stands in (the production equivalent would be a pre-rendered still).
 */
import dynamic from "next/dynamic";
import { useSyncExternalStore } from "react";
import styles from "./car.module.css";

function Poster({ text }: { text: string }) {
  return (
    <div className={styles.poster} role="img" aria-label={text}>
      <p>{text}</p>
    </div>
  );
}

const CarScene = dynamic(() => import("./CarScene"), {
  ssr: false,
  loading: () => <Poster text="Loading the WebGL test article." />,
});

function hasWebGL(): boolean {
  try {
    return Boolean(document.createElement("canvas").getContext("webgl2"));
  } catch {
    return false;
  }
}

const noop = () => () => {};

export function CarLab() {
  // null on the server; the browser answers once, on hydration.
  const webgl = useSyncExternalStore(noop, hasWebGL, () => null);
  if (webgl === null) return <Poster text="Loading the WebGL test article." />;
  if (!webgl) {
    return (
      <Poster text="WebGL 2 is unavailable in this browser. A production page would show the pre-rendered poster and sequence instead." />
    );
  }
  return <CarScene />;
}
