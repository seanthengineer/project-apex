import type { Metadata } from "next";
import styles from "../lab.module.css";
import { CarLab } from "./CarLab";

export const metadata: Metadata = { title: "Car rendering feasibility" };

const OPTIONS: { name: string; points: string[] }[] = [
  {
    name: "1. Real-time 3D (three.js with React Three Fiber)",
    points: [
      "Lighting, reflections and carbon respond to the visitor: turning, scroll-linked camera moves and hover reveals are possible.",
      "Needs a clean, game-ready model with real UVs, plus a WebGL fallback. Quality is capped by the visitor's GPU.",
      "Ships the three.js runtime (measured below) and the model itself; nothing renders until both load.",
    ],
  },
  {
    name: "2. Pre-rendered image sequence or video",
    points: [
      "Offline rendering gives the best possible materials, shadows and motion blur, identical on every device.",
      "Interaction is limited to scrubbing the frames that exist. Every change means a re-render.",
      "Weight scales with resolution and frame count; a short video is light, a scrubbable sequence is heavy.",
    ],
  },
  {
    name: "3. Hybrid",
    points: [
      "Pre-rendered hero sequence or poster for first paint, real-time scene loaded afterwards only where it earns its place (for example an inspectable part).",
      "Best first impression and accessible by default; most production work, because both pipelines exist.",
    ],
  },
];

export default function CarLabPage() {
  return (
    <>
      <header className={styles.header}>
        <h1>Car rendering feasibility</h1>
        <p className={styles.lede}>
          The subject here is a test article, not a car: a generic carbon wing element with
          endplates, built from a NACA 6412 section in code. It exists to measure how a carbon
          reveal performs in the browser before any car asset is chosen.
        </p>
      </header>

      <section className={styles.section} aria-labelledby="scene-h">
        <h2 id="scene-h">Test article</h2>
        <CarLab />
        <p className={styles.note}>
          Drafting lines draw across the span, a cut plane reveals the carbon behind them, and one
          light sweep crosses the clear coat. The weave is generated procedurally (2 by 2 twill
          normal and anisotropy maps), and the lighting is a procedural studio environment, so no
          texture, model or HDR file is downloaded. Rendering is on demand: once the reveal ends,
          no frames are drawn until the article is turned.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="options-h">
        <h2 id="options-h">Delivery options</h2>
        {OPTIONS.map((o) => (
          <div key={o.name} className={styles.section}>
            <h3>{o.name}</h3>
            <ul className={styles.list}>
              {o.points.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          </div>
        ))}
        <p className={styles.note}>
          Measurements on this page come from the browser that opens it. The recorded results and
          the recommendation are in docs/m10/stage-2-prototypes.md.
        </p>
      </section>
    </>
  );
}
