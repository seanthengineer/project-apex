/**
 * The landing page's Research Lab object (M10 visual refinement, Stage 5):
 * three upright technical-paper sheets in Porcelain White with a subtle grain,
 * angled in towards the page's centre and layered one behind another, in the
 * spirit of the owner's Heron AI reference.
 *
 * Content is the project's own published text only, set as a working paper:
 * the research question (research/questions-and-hypotheses.md, verbatim), the
 * three competitive boundaries as M03 names them, and the nine chapter titles.
 * No figure, no telemetry, no result and nothing withheld is drawn. The object
 * is decorative inside its link (aria-hidden): the link's name is its label.
 *
 * Motion is CSS only (destinations.module.css): hover or focus separates the
 * sheets and turns them towards the visitor, revealing the back sheets;
 * activation separates them further and turns them forward.
 */
import { ApexMarkInk } from "@/components/research-lab/ApexMarkInk";
import { EXHIBITS } from "@/components/research-lab/content";
import s from "./destinations.module.css";

const QUESTION =
  "How do observable differences in braking, corner speed, throttle application and acceleration relate to performance differences between Formula One qualifying laps at critical competitive boundaries?";

const BOUNDARIES = [
  { id: "A", name: "Pole position battle", text: "P1 against P2, on the Q3 laps that set them." },
  { id: "B", name: "Q3 advancement boundary", text: "The last driver through from Q2 against the first eliminated." },
  { id: "C", name: "Q2 advancement boundary", text: "The last driver through from Q1 against the first eliminated." },
] as const;

export function ResearchSheets() {
  return (
    <span className={s.sheets} aria-hidden="true">
      <span className={s.sheet} data-n="3">
        <span className={s.sheetHead}>
          <span>Research Lab</span>
          <span>Chapters</span>
        </span>
        <span className={s.sheetTitle}>Nine chapters</span>
        <span className={s.sheetList}>
          {EXHIBITS.map((e) => (
            <span key={e.slug} className={s.sheetRow}>
              <b>{e.code}</b>
              {e.title}
            </span>
          ))}
        </span>
      </span>

      <span className={s.sheet} data-n="2">
        <span className={s.sheetHead}>
          <span>Research Lab</span>
          <span>Battles</span>
        </span>
        <span className={s.sheetTitle}>Three boundaries</span>
        <span className={s.sheetList}>
          {BOUNDARIES.map((b) => (
            <span key={b.id} className={s.sheetBlock}>
              <b>
                {b.id}. {b.name}
              </b>
              {b.text}
            </span>
          ))}
        </span>
      </span>

      <span className={s.sheet} data-n="1">
        <span className={s.sheetMast}>
          <ApexMarkInk id="landing-sheet-mark" className={s.sheetMark} />
          <span>Research Lab</span>
        </span>
        <span className={s.sheetRule} />
        <span className={s.sheetKicker}>Research question</span>
        <span className={s.sheetTitle}>Decisive qualifying margins</span>
        <span className={s.sheetText}>{QUESTION}</span>
        <span className={s.sheetFoot}>Measured · Supported · Exploratory · Unavailable</span>
      </span>
    </span>
  );
}
