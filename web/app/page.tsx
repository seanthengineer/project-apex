import { Destinations } from "@/components/home/Destinations";
import { HomeHero } from "@/components/home/HomeHero";
import styles from "./landing.module.css";

export default function Home() {
  return (
    <>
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
