import type { Metadata } from "next";
import styles from "../lab.module.css";
import { TransitionLab } from "./TransitionLab";

export const metadata: Metadata = { title: "Engineering-to-carbon transition" };

const BEATS: { time: string; text: string }[] = [
  { time: "0.0 to 2.2 s", text: "Plan view. The blueprint grid and the FIA reference volumes draw nose to tail." },
  { time: "1.9 to 4.4 s", text: "The exploded components draw as sections cut from their own surfaces; the camera tilts down." },
  { time: "4.5 to 7.0 s", text: "Components dock into the volumes, largest structure first, with shrinking gaps. Each check reports as its parts arrive." },
  { time: "6.9 to 9.9 s", text: "Two overlapping sweeps, drawing to primer then primer to carbon, led by a scan plane. The studio light rises with them." },
  { time: "9.6 to 12.0 s", text: "One reflection pass, never repeated, as the camera settles on the approved hero frame." },
];

export default function TransitionPage() {
  return (
    <>
      <header className={styles.header}>
        <h1>Engineering-to-carbon transition</h1>
        <p className={styles.lede}>
          The approved 2026 car, from the regulation volumes and its own section drawing to the
          finished carbon car, in one 12 second sequence. The car&apos;s geometry, materials and
          final frame are the approved ones; the transition only adds layers and removes them.
        </p>
      </header>

      <section className={styles.section} aria-labelledby="seq-h">
        <h2 id="seq-h">Sequence</h2>
        <TransitionLab />
      </section>

      <section className={styles.section} aria-labelledby="beats-h">
        <h2 id="beats-h">Beats</h2>
        <ul className={styles.list}>
          {BEATS.map((b) => (
            <li key={b.time}>
              <strong>{b.time}</strong> {b.text}
            </li>
          ))}
        </ul>
        <p className={styles.note}>
          Under reduced motion the page opens on the finished car and the chapter buttons jump
          between stills. The section lines and checks are computed from the model; the primer
          stage and the reflection pass are presentation, not a manufacturing or test process.
        </p>
      </section>
    </>
  );
}
