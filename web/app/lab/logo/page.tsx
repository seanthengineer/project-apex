import type { Metadata } from "next";
import { ApexMarkStatic } from "@/lab/mark/ApexMarkStatic";
import styles from "../lab.module.css";
import { LogoReveal } from "./LogoReveal";

export const metadata: Metadata = { title: "Logo reveal" };

const BEATS: { time: string; text: string }[] = [
  { time: "0.00 to 0.40 s", text: "Track edges of one right-hand corner draw in; kerbs appear." },
  { time: "0.15 to 1.05 s", text: "A racing line runs outside, inside at a late apex, then outside. An amber marker appears as it passes the apex." },
  { time: "0.95 to 1.65 s", text: "The track fades and the line resolves into the logo arc. The apex marker travels along it and becomes the amber terminal." },
  { time: "1.20 to 2.40 s", text: "Construction lines of the mark itself (cap line, baseline, slant guides, the arc's full circle) show briefly." },
  { time: "1.35 to 2.15 s", text: "Letters draw as outlines from the A outwards, then a slanted wipe fills them with metal." },
  { time: "2.05 to 2.55 s", text: "One glint crosses the letters along the slant. It never repeats." },
];

export default function LogoLabPage() {
  return (
    <>
      <header className={styles.header}>
        <h1>Corner-to-APEX reveal</h1>
        <p className={styles.lede}>
          Prototype for owner review, built from the approved logo with measured SVG geometry. It
          is not used on the production landing page.
        </p>
      </header>

      <section className={styles.section} aria-labelledby="stage-h">
        <h2 id="stage-h">Sequence</h2>
        <LogoReveal />
        <p className={styles.note}>
          Press Escape on the stage or use Skip to end to jump to the finished mark. Under the
          system reduced-motion setting, or with the preview box ticked, the finished mark appears
          with a 0.2 s fade and nothing draws.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="beats-h">
        <h2 id="beats-h">Beats</h2>
        <ol className={styles.list}>
          {BEATS.map((b) => (
            <li key={b.time}>
              <strong>{b.time}</strong> {b.text}
            </li>
          ))}
        </ol>
        <p className={styles.note}>
          The corner is illustrative artwork: one constant-radius right-hander with a late apex,
          drawn in plan view. It is not a real circuit and carries no data. The logo arc itself is
          a constant-radius curve, fitted to the approved logo with an RMS error of 0.56 px.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="static-h">
        <h2 id="static-h">Finished mark at working sizes</h2>
        <div className={styles.samples}>
          <div className={styles.sample}>
            <ApexMarkStatic id="s1" className={styles.mark120} title="APEX, 120 px tall" />
            <span>120 px (scales down to fit narrow screens)</span>
          </div>
          <div className={styles.sample}>
            <ApexMarkStatic id="s2" className={styles.mark48} title="APEX, 48 px tall" />
            <span>48 px</span>
          </div>
          <div className={styles.sample}>
            <ApexMarkStatic id="s3" className={styles.mark28} title="APEX, 28 px tall" />
            <span>28 px (header)</span>
          </div>
        </div>
      </section>

      <section className={styles.section} aria-labelledby="fav-h">
        <h2 id="fav-h">Favicon: the A with its arc, transparent</h2>
        <div className={styles.tabs} data-testid="favicon-tabs">
          {(
            [
              ["Dark browser tab", styles.tabDark, "dark-tab"],
              ["Light browser tab", styles.tabLight, "light-tab"],
            ] as const
          ).map(([label, cls, variant]) => (
            <div key={label} className={`${styles.tab} ${cls}`}>
              <span className={styles.tabLabel}>{label}: /icon.svg colours</span>
              <div className={styles.tabRow}>
                {[16, 32, 48, 64].map((size) => (
                  // eslint-disable-next-line @next/next/no-img-element -- the shipped file itself, unprocessed
                  <img
                    key={size}
                    src={`/brand/apex-a-arc-${variant}.svg`}
                    alt=""
                    width={size}
                    height={size}
                    className={styles[`fav${size}`]}
                  />
                ))}
              </div>
              <span className={styles.tabLabel}>{label}: /favicon.ico fallback</span>
              <div className={styles.tabRow}>
                {[16, 32, 48].map((size) => (
                  // eslint-disable-next-line @next/next/no-img-element -- the shipped file itself, unprocessed
                  <img
                    key={size}
                    src="/brand/apex-a-arc-neutral.svg"
                    alt=""
                    width={size}
                    height={size}
                    className={styles[`fav${size}`]}
                  />
                ))}
              </div>
            </div>
          ))}
        </div>
        <p className={styles.note}>
          Sizes left to right: 16, 32, 48 and 64 px. The site favicon /icon.svg is one file that
          switches between the two colour sets with the browser&apos;s light or dark scheme. The
          ICO fallback uses a single mid steel balanced at about 3.5:1 against both tab colours.
          Generated by <code>npm run favicon</code>.
        </p>
      </section>

      <section className={styles.section} aria-labelledby="ref-h">
        <h2 id="ref-h">Reference frame</h2>
        <p className={styles.note}>
          The finished mark drawn in the approved logo&apos;s own 557 by 165 pixel frame, for
          overlay comparison with the reference image.
        </p>
        <div data-testid="reference-frame" className={styles.refFrame}>
          <ApexMarkStatic id="ref" viewBox="0 0 557 165" title="APEX, reference frame" />
        </div>
      </section>
    </>
  );
}
