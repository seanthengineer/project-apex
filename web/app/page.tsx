import { Destinations } from "@/components/home/Destinations";
import { HomeHero } from "@/components/home/HomeHero";
import { INTRO_SESSION_KEY } from "@/components/home/session";
import styles from "./landing.module.css";

/*
 * Runs before the hero is parsed, so the first paint is already in the right
 * state: "play" on a first visit in this browser session, "settled" on later
 * visits and under reduced motion. Without JavaScript nothing is set and the
 * page renders settled.
 */
const PRE_PAINT = `(function(){var d=document.documentElement;d.dataset.homePage="";try{var r=window.matchMedia("(prefers-reduced-motion: reduce)").matches;d.dataset.intro=(r||sessionStorage.getItem("${INTRO_SESSION_KEY}"))?"settled":"play"}catch(e){d.dataset.intro="settled"}})();`;

export default function Home() {
  return (
    <>
      <script dangerouslySetInnerHTML={{ __html: PRE_PAINT }} />
      <HomeHero>
        <div className={styles.landing}>
          <Destinations />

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
                The Hungaroring outline is drawn from{" "}
                <a className={styles.noteLink} href="https://www.openstreetmap.org/copyright">
                  © OpenStreetMap contributors
                </a>
                , available under the Open Database Licence.
              </p>
            </div>
          </section>
        </div>
      </HomeHero>
    </>
  );
}
