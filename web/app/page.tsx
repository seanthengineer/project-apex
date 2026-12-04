import Link from "next/link";
import { Wordmark } from "@/components/Wordmark";
import { ArrowRight, CompareIcon, SheetsIcon } from "@/components/Icons";
import { CarStage } from "@/components/CarStage";
import styles from "./landing.module.css";

const DESTINATIONS = [
  {
    href: "/trackside",
    tone: "cyan",
    title: "Trackside",
    Icon: CompareIcon,
    summary:
      "Compare two qualifying laps on one shared circuit reference: speed, throttle, brake status and gear, corner by corner.",
    points: [
      "Pole and knockout battles from the official classification",
      "An evidence level on every measurement",
    ],
    status: "Workstation layout in place. Telemetry connects in Stage 5.",
    action: "Open Trackside",
  },
  {
    href: "/research",
    tone: "amber",
    title: "Research Lab",
    Icon: SheetsIcon,
    summary:
      "The research chapters M01 to M10, from the first telemetry comparison to evidence-governed corner analysis, including what did not work.",
    points: [
      "Methods, figures and limitations for each chapter",
      "Negative and unresolved results kept on record",
    ],
    status: "Chapter index in place. Full chapters arrive in Stage 3.",
    action: "Open Research Lab",
  },
] as const;

export default function Home() {
  return (
    <div className={styles.landing}>
      <section className={styles.hero} aria-labelledby="landing-title">
        <h1 id="landing-title" className={styles.title}>
          <Wordmark id="landing-mark" className={styles.mark} title="APEX" />
        </h1>
        <p className={styles.tagline}>
          Where Formula 1 qualifying is decided, measured with its uncertainty.
        </p>
        <p className={styles.lede}>
          APEX studies the laps that settle pole position and the knockout cuts:
          how braking, corner speed, throttle and acceleration differ, and how
          much of that the public telemetry can actually support.
        </p>
      </section>

      <CarStage />

      <nav className={styles.destinations} aria-label="Destinations">
        {DESTINATIONS.map(({ Icon, ...d }) => (
          <article key={d.href} className={styles.card} data-tone={d.tone}>
            <span className={styles.ticks} aria-hidden="true" />
            <Icon className={styles.icon} />
            <h2 className={styles.cardTitle}>
              <Link href={d.href} className={styles.cardLink}>
                {d.title}
              </Link>
            </h2>
            <p className={styles.summary}>{d.summary}</p>
            <ul className={styles.points}>
              {d.points.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
            <div className={styles.cardFoot}>
              <p className={styles.status}>{d.status}</p>
              <span className={styles.action} aria-hidden="true">
                {d.action}
                <ArrowRight className={styles.arrow} />
              </span>
            </div>
          </article>
        ))}
      </nav>
    </div>
  );
}
