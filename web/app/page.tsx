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
                  APEX is an independent Formula 1 engineering project exploring
                  driver performance, one corner at a time.
                </span>{" "}
                From braking and corner entry to throttle application and
                acceleration onto the next straight, APEX examines the finer
                details that separate one driver from another.
              </p>
              <p className={styles.note}>
                Original APEX concept artwork inspired by the 2026 Formula 1
                regulations. Illustrative only.
              </p>
            </div>
          </section>
        </div>
      </HomeHero>
    </>
  );
}
