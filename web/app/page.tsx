import Link from "next/link";
import type { CSSProperties } from "react";
import { ArrowRight } from "@/components/Icons";
import { HomeHero } from "@/components/home/HomeHero";
import { INTRO_SESSION_KEY } from "@/components/home/session";
import styles from "./landing.module.css";

const DESTINATIONS = [
  {
    href: "/trackside",
    tone: "cyan",
    title: "Trackside",
    Art: TracksideArt,
    summary:
      "Compare two qualifying laps on one shared circuit reference: speed, throttle, brake status and gear, corner by corner.",
    status: "Workstation layout in place. Telemetry connects in Stage 5.",
    action: "Open Trackside",
  },
  {
    href: "/research",
    tone: "amber",
    title: "Research Lab",
    Art: ResearchArt,
    summary:
      "Nine research chapters, M01 to M09, from the first telemetry comparison to evidence-governed corner analysis, including what did not work.",
    status: "Chapter index in place. Full chapters arrive in Stage 3.",
    action: "Open Research Lab",
  },
] as const;

/*
 * Panel line art. Schematic only: no measured lap, circuit or result is drawn.
 * Trackside: two lines through one corner over its kerb, with station ticks.
 * Research Lab: the nine chapters M01 to M09 set along the APEX arc.
 */
function TracksideArt({ className }: { className?: string }) {
  return (
    <svg className={className} viewBox="0 0 320 112" aria-hidden="true" focusable="false">
      <path data-a="edge" pathLength={1} d="M8 20 C 120 20, 176 34, 214 64 S 266 104, 312 104" />
      <path data-a="edge" pathLength={1} d="M8 52 C 104 52, 150 62, 182 84 S 222 112, 250 112" />
      <path data-a="kerb" d="M150 28 C 172 33, 192 43, 208 56" />
      <path data-a="line" pathLength={1} d="M8 30 C 112 30, 168 40, 196 66 S 250 100, 312 100" />
      <path data-a="line-b" pathLength={1} d="M8 40 C 110 38, 172 50, 192 74 S 246 104, 300 108" />
      <g data-a="ticks">
        <path d="M60 8v6M120 8v6M180 8v6M240 8v6M300 8v6" />
      </g>
    </svg>
  );
}

function ResearchArt({ className }: { className?: string }) {
  const n = 9;
  const ticks = Array.from({ length: n }, (_, i) => {
    const u = i / (n - 1);
    const a = Math.PI * (0.94 - 0.88 * u);
    return { x: 160 + 146 * Math.cos(a), y: 100 - 78 * Math.sin(a), label: `M${String(i + 1).padStart(2, "0")}` };
  });
  return (
    <svg className={className} viewBox="0 0 320 112" aria-hidden="true" focusable="false">
      <path data-a="line" pathLength={1} d={`M${ticks[0].x.toFixed(1)} ${ticks[0].y.toFixed(1)} ${ticks
        .slice(1)
        .map((t) => `L${t.x.toFixed(1)} ${t.y.toFixed(1)}`)
        .join(" ")}`} />
      {ticks.map((t, i) => (
        <g key={t.label} data-a={i === n - 1 ? "now" : "tick"}>
          <circle cx={t.x} cy={t.y} r={i === n - 1 ? 3.2 : 2} />
          {i === 0 || i === 4 || i === n - 1 ? (
            <text x={t.x} y={i === 4 ? t.y - 9 : t.y + 17} textAnchor="middle">
              {t.label}
            </text>
          ) : null}
        </g>
      ))}
    </svg>
  );
}

/*
 * Runs before the hero is parsed, so the first paint is already in the right
 * state: "play" on a first visit in this browser session, "settled" on later
 * visits and under reduced motion. Without JavaScript nothing is set and the
 * page renders settled.
 */
const PRE_PAINT = `(function(){var d=document.documentElement;try{var r=window.matchMedia("(prefers-reduced-motion: reduce)").matches;d.dataset.intro=(r||sessionStorage.getItem("${INTRO_SESSION_KEY}"))?"settled":"play"}catch(e){d.dataset.intro="settled"}})();`;

export default function Home() {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: PRE_PAINT }} />
      <HomeHero>
        <div className={styles.landing}>
          <nav id="destinations" className={styles.destinations} aria-label="Destinations">
            {DESTINATIONS.map(({ Art, ...d }, i) => (
              <article
                key={d.href}
                className={styles.panel}
                data-tone={d.tone}
                data-panel=""
                data-rm-fade=""
                style={{ "--i": i } as CSSProperties}
              >
                <span className={styles.edge} aria-hidden="true" />
                <span className={styles.plate} aria-hidden="true" />
                <svg className={styles.bracket} data-c="tl" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
                  <path d="M1 44V17L17 1H44" />
                </svg>
                <svg className={styles.bracket} data-c="br" viewBox="0 0 48 48" aria-hidden="true" focusable="false">
                  <path d="M47 4V31L31 47H4" />
                </svg>
                <h2 className={styles.panelTitle}>
                  <Link href={d.href} className={styles.panelLink}>
                    {d.title}
                  </Link>
                </h2>
                <Art className={styles.art} />
                <p className={styles.summary}>{d.summary}</p>
                <div className={styles.foot}>
                  <p className={styles.status}>{d.status}</p>
                  <span className={styles.action} aria-hidden="true">
                    {d.action}
                    <ArrowRight className={styles.arrow} />
                  </span>
                </div>
              </article>
            ))}
          </nav>

          {/* The research statement: a full screen of its own over the same pinned car (Stage 2f). */}
          <section className={styles.statement} aria-label="About APEX" data-statement="">
            <div className={styles.statementBody}>
              <span className={styles.rule} aria-hidden="true" />
              <p className={styles.lede}>
                <span className={styles.ledeLead}>
                  APEX studies the laps that settle pole position and the
                  knockout cuts:
                </span>{" "}
                how braking, corner speed, throttle and acceleration differ, and
                how much of that the public telemetry can actually support.
              </p>
              <p className={styles.note}>
                The car is illustrative 2026-regulation artwork, original to
                APEX. It is not a team car and it is not the car in any study.
              </p>
            </div>
          </section>
        </div>
      </HomeHero>
    </>
  );
}
