/**
 * The M09 research chapter (/research/m09): eight scenes on the M01 chapter
 * system. The two instruments (the Mugello corner anatomy and the repeated-lap
 * cohorts of all 18 battles) and the motion shell are client components;
 * every other figure is drawn on the server.
 *
 * Sources: the committed M09 result tables, read and checked by facts.ts.
 * Real FastF1 telemetry, development research on a six-session panel; nothing
 * here is independent validation. No corner or zone time difference and no
 * causal explanation is drawn or printed; evidence levels follow publication
 * policy v2.0 as the published figures apply it.
 */
import type { ReactNode } from "react";
import { ApexMarkInk } from "@/components/research-lab/ApexMarkInk";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { LabPlate, Ledger, NextScene, Originals, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import l from "@/components/lab/lab.module.css";
import { Anatomy } from "./Anatomy";
import { Cohorts } from "./Cohorts";
import { RECORD, type Battle, type M09Data } from "./facts";
import { OUTCOMES, OUTCOME_TEXT, type Outcome } from "./kinds";

const r1 = (v: number) => Math.round(v * 10) / 10;
const b3 = (v: number) => fmt.signed(v, 3);
const pct = (v: number) => `${fmt.n(v * 100, 1)} %`;

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "panel", label: "The panel" },
  { id: "anatomy", label: "One corner" },
  { id: "repeats", label: "Repeated laps" },
  { id: "resolution", label: "Eighteen battles" },
  { id: "hypotheses", label: "Hypotheses" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "The Research Lab" },
] as const;

/** Every published M09 figure, in the gallery's order, under lower-case served names. */
export const FIGURES = [
  { file: "m09_a_full_circuit.png", w: 1950, h: 1261, title: "M09-A: where the deciding laps differ in speed" },
  { file: "m09_b_synchronized_telemetry.png", w: 1950, h: 1398, title: "M09-B: synchronized telemetry" },
  { file: "m09_c_corner_anatomy_z1.png", w: 1950, h: 1504, title: "M09-C: corner-phase anatomy of Z1" },
  { file: "m09_d_exit_to_straight.png", w: 1950, h: 1096, title: "M09-D: from corner exit onto the straight" },
  { file: "m09_e_repeated_laps.png", w: 1950, h: 1213, title: "M09-E: what repeats across laps" },
  { file: "m09_f_measurement_integrity.png", w: 1950, h: 1266, title: "M09-F: measurement integrity" },
  { file: "m09_g_cross_circuit.png", w: 1950, h: 1242, title: "M09-G: what each session supports" },
] as const;

const PHASES: [string, string][] = [
  ["Approach", "speed and gear at the reference entry"],
  ["Braking", "final lift, brake on, deceleration onset"],
  ["Minimum", "lowest sampled speed, its place and gear"],
  ["Pickup", "first throttle after the minimum"],
  ["Full throttle", "recovery to full throttle"],
  ["Exit", "speed at the reference exit"],
  ["Following straight", "speed at the zone end"],
];

/* ------------------------------------------------------------ scene 01 */

/** Greedy word wrap for a centred SVG label. */
function wrap(text: string, max: number): string[] {
  const out: string[] = [];
  for (const word of text.split(" ")) {
    const last = out[out.length - 1];
    if (last !== undefined && (last + " " + word).length <= max) out[out.length - 1] = `${last} ${word}`;
    else out.push(word);
  }
  return out;
}

/** A corner in six phases plus its straight, and one event as four brackets. A schematic. */
function Phases({ narrow }: { narrow?: boolean }) {
  const label =
    "Schematic: a corner's speed trace divided into approach, braking, minimum, pickup, full throttle and exit, then the following straight. Each event is located as a sampling bracket under four registration methods.";
  if (narrow) {
    const W = 360;
    const rowH = 44;
    const H = PHASES.length * rowH + 8;
    return (
      <svg className={m.narrow} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
        <path className={l.rule} d={`M12 ${rowH / 2}V${(PHASES.length - 0.5) * rowH}`} />
        {PHASES.map(([a, b], i) => {
          const y = i * rowH + rowH / 2;
          return (
            <g key={a}>
              <rect x={6} y={y - 6} width={12} height={12} className={i === 6 ? l.barHatch : l.slot} />
              <text className={m.rowName} x={30} y={y - 2}>
                {a}
              </text>
              <text className={m.rowSub} x={30} y={y + 13}>
                {b}
              </text>
            </g>
          );
        })}
      </svg>
    );
  }
  const W = 1200;
  const H = 250;
  // Phase boundaries along the schematic trace.
  const xs = [40, 220, 410, 560, 710, 850, 970, 1160];
  return (
    <svg className={m.wide} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      <path className={l.trace} d="M40 36H220C290 36 360 112 420 130C460 140 520 141 560 137C620 130 670 104 710 86C770 64 810 54 850 50C900 46 940 44 970 43C1050 40 1100 38 1160 38" />
      {xs.slice(1, -1).map((x) => (
        <path key={x} className={x === xs[6] ? l.barHatch : s.openGrid1} d={`M${x} 20V160`} />
      ))}
      {PHASES.map(([a, b], i) => {
        const cx = (xs[i] + xs[i + 1]) / 2;
        return (
          <g key={a}>
            <text className={m.rowName} x={cx} y={186} textAnchor="middle">
              {a}
            </text>
            {wrap(b, 22).map((line, j) => (
              <text key={line} className={m.rowSub} x={cx} y={204 + j * 15} textAnchor="middle" style={{ fontSize: 11 }}>
                {line}
              </text>
            ))}
          </g>
        );
      })}
      {[0, 1, 2, 3].map((k) => (
        <rect key={k} x={262 + [0, 6, 3, -4][k]} y={52 + k * 7} width={30 + [0, -6, 4, 8][k]} height={4} className={l.bar} />
      ))}
      <text className={m.rowSub} x={310} y={62} style={{ fontSize: 11 }}>
        one event, four registrations
      </text>
    </svg>
  );
}

function Opening({ data }: { data: M09Data }) {
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m09-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m09-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M09</span> <span className={s.titleText}>Advanced corner analysis</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the milestone register</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Sessions</dt>
            <dd>
              <span className={s.factValue}>{data.sessions.length}</span>
              <span className={s.factSub}>qualifying sessions in three regulation eras, chosen before any was opened</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Battles</dt>
            <dd>
              <span className={s.factValue}>{data.battles.length}</span>
              <span className={s.factSub}>pole, Q3 cut and Q2 cut in each session; all limited</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Resolved</dt>
            <dd>
              <span className={s.factValue}>{fmt.n(data.totals.robust)}</span>
              <span className={s.factSub}>
                of {fmt.n(data.totals.rows)} deciding-lap comparisons keep one direction under all four registration methods
              </span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Repeated</dt>
            <dd>
              <span className={s.factValue}>{data.cohorts.separating}</span>
              <span className={s.factSub}>of {fmt.n(data.cohorts.judged)} cohort contrasts separate, all speeds and gears; no braking point</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <Phases />
          <Phases narrow />
        </div>
        <figcaption className={s.caption}>
          Every corner zone of every analysed lap, measured in six phases and the straight that follows, each event located under four
          registration methods so the result shows how much the alignment matters. A schematic, not data.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function Panel({ data }: { data: M09Data }) {
  return (
    <section id="panel" className={s.scene} aria-labelledby="panel-h" data-scene="1">
      <SceneHead id="panel" title="Six sessions, chosen before any was opened">
        The protocol and three hypotheses were frozen, with hashes, before the panel was acquired. The sessions were chosen from circuit
        character, era and novelty, not from results, and acquired once in a fixed order. Each gives three battles at the boundaries that decide
        qualifying.
      </SceneHead>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap}>
          <table className={l.table}>
            <caption>The panel, in its frozen order</caption>
            <thead>
              <tr>
                <th scope="col">Session</th>
                <th scope="col">Era</th>
                <th scope="col">New to APEX</th>
                <th scope="col" className={l.num}>
                  Timed laps
                </th>
              </tr>
            </thead>
            <tbody>
              {data.sessions.map((x) => (
                <tr key={x.key}>
                  <th scope="row">
                    {x.slot} {x.label}
                    <span className={s.presetRange} style={{ display: "block" }}>
                      {x.character}
                    </span>
                  </th>
                  <td>{x.era}</td>
                  <td>{x.novelty}</td>
                  <td className={l.num}>{x.timedLaps}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed acquisition record and the frozen panel ledger: real FastF1 qualifying sessions, development evidence. Sakhir is new
          as a configuration, the Grand Prix layout, not as a venue; the panel meets its composition rule only under that definition.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The sixth slot was first {data.fallback.failed}. It failed to prepare because {data.fallback.reason}, so the fallback named in advance,{" "}
          {data.fallback.used}, took its place. Four amendments are disclosed. Three were written after results were seen: one changed
          measurement statuses, two changed provenance columns only, and none changed a hypothesis item or verdict.
        </p>
        <p className={s.pull} data-reveal>
          Every battle is limited: no FIA classification document is registered for these sessions.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function AnatomyScene({ data }: { data: M09Data }) {
  const an = data.anatomy;
  const { a, b } = an.battle;
  return (
    <section id="anatomy" className={s.scene} aria-labelledby="anatomy-h" data-scene="2">
      <SceneHead id="anatomy" title="One corner, every event a bracket">
        The showcase was fixed by rule before any panel data existed: the pole battle of the first session acquired, and its zone with the
        largest reference speed drop. At Mugello 2020, {a.driver} lap {a.lap}, {an.aTime}, against {b.driver} lap {b.lap}, {an.bTime}: an
        official margin of {an.battle.marginMs}&nbsp;ms. Both drivers are Mercedes.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Anatomy zones={an.zones} a={a.driver} b={b.driver} />
        <figcaption className={s.caption}>
          From the committed deciding-lap tables of the Mugello pole battle: real FastF1 telemetry, one lap per driver, development analysis.
          Each level is the one the published anatomy figure gives under publication policy v2.0.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          At Z1, San Donato, three comparisons are measured differences. {a.driver}&apos;s minimum sampled speed is 7.0&nbsp;km/h higher, the
          full-throttle point lies 26.5&nbsp;m further along for {a.driver}, and {b.driver} is 3.9&nbsp;km/h faster at the reference exit. The
          braking, lift and deceleration onsets are not resolved: their brackets overlap within −25.8 to +15.0&nbsp;m, so no braking-point
          difference is stated.
        </p>
        <p className={s.pull} data-reveal>
          A minimum-speed location is the lowest sampled speed, not a geometric apex.
        </p>
      </div>
      <p className={s.statement} data-reveal>
        Brake is an on and off status and throttle is the pedal channel, not torque: the brackets say when, not how hard.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function Repeats({ data }: { data: M09Data }) {
  const c = data.cohorts;
  return (
    <section id="repeats" className={s.scene} aria-labelledby="repeats-h" data-scene="3">
      <SceneHead id="repeats" title="What repeats across a driver's laps">
        One lap pair is not repeatable behaviour. Each pair&apos;s eligible laps in the session, deciding laps included, are compared with the
        M05 rule. Choose a session and a battle.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Cohorts battles={data.battles} grids={data.grids} start={data.anatomy.battle.key} />
        <figcaption className={s.caption}>
          From the committed cohort tables of all {data.battles.length} battles: real FastF1 telemetry, development analysis. {c.complete} cohort
          complete (the Madrid pole battle), {c.limited} limited, {c.unsupported} unsupported.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          Across the panel {c.separating} of {fmt.n(c.judged)} judged contrasts separate, every one a speed or a gear, every one conditional on
          its single session. No braking, lift, pickup or full-throttle location separates in any cohort of any session, and neither does a
          minimum-speed location.
        </p>
        <p className={s.pull} data-reveal>
          What repeats are speeds and gears. No braking point repeats.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

const TONE: Record<Outcome, string> = {
  robust: l.bar,
  alignment_sensitive: l.barSoft,
  within_resolution: l.band,
  reversed: l.barHatch,
  unsupported: l.slot,
};

const battleName = (b: Battle) => `${b.sessionLabel} ${b.name}`;
const cohortText = (b: Battle) => (b.cohort.status === "unsupported" ? "cohort unsupported" : `${b.cohort.separating} of ${b.cohort.judged} repeat`);

function Resolution({ data, narrow }: { data: M09Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 0 : 200;
  const Rp = narrow ? 0 : 170;
  const rowH = narrow ? 36 : 24;
  const top = 30;
  const H = top + data.battles.length * rowH + 26;
  const X = (v: number) => r1(L + v * (W - L - Rp));
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Deciding-lap comparisons by alignment outcome for each of the ${data.battles.length} battles: ${data.battles
        .map((b) => `${battleName(b)}, ${b.outcomes.robust} robust of ${OUTCOMES.reduce((p, o) => p + b.outcomes[o], 0)}, ${cohortText(b)}`)
        .join("; ")}.`}
    >
      <g>
        {OUTCOMES.map((o, k) => {
          const x = narrow ? (k % 3) * 120 : L + k * 150;
          const y = narrow ? (k < 3 ? 6 : 20) : 8;
          return (
            <g key={o}>
              <rect x={x} y={y} width={10} height={10} className={TONE[o]} />
              {o === "within_resolution" || o === "unsupported" ? <rect x={x} y={y} width={10} height={10} className={l.rule} style={{ strokeWidth: 0.6 }} /> : null}
              <text className={m.rowSub} x={x + 15} y={y + 9} style={{ fontSize: 11 }}>
                {OUTCOME_TEXT[o]}
              </text>
            </g>
          );
        })}
      </g>
      {data.battles.map((b, k) => {
        const n = OUTCOMES.reduce((p, o) => p + b.outcomes[o], 0);
        const y = top + (narrow ? 12 : 0) + k * rowH;
        const by = narrow ? y + 14 : y + 5;
        const bh = narrow ? 12 : rowH - 10;
        let acc = 0;
        return (
          <g key={b.key}>
            <text className={b.battle === "A" ? m.rowName : m.rowSub} x={0} y={narrow ? y + 8 : y + rowH / 2 + 4} style={narrow ? { fontSize: 10.5 } : undefined}>
              {battleName(b)}
            </text>
            {OUTCOMES.map((o) => {
              const x0 = X(acc / n);
              acc += b.outcomes[o];
              const x1 = X(acc / n);
              return b.outcomes[o] > 0 ? <rect key={o} x={x0} y={by} width={r1(x1 - x0)} height={bh} className={TONE[o]} /> : null;
            })}
            <rect x={X(0)} y={by} width={X(1) - X(0)} height={bh} className={l.rule} style={{ strokeWidth: 0.6 }} />
            <text className={m.rowSub} x={narrow ? W : X(1) + 12} y={narrow ? y + 8 : y + rowH / 2 + 4} textAnchor={narrow ? "end" : "start"} style={narrow ? { fontSize: 10.5 } : undefined}>
              {cohortText(b)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function ResolutionScene({ data }: { data: M09Data }) {
  const t = data.totals;
  return (
    <section id="resolution" className={s.scene} aria-labelledby="resolution-h" data-scene="4">
      <SceneHead id="resolution" title="About a quarter resolves">
        Across all {data.battles.length} battles, each deciding-lap comparison is classed by what the four registration methods agree on. An
        alignment outcome is not an eligibility: a robust direction is still one lap pair.
      </SceneHead>

      <figure className={m.figure}>
        <Resolution data={data} />
        <Resolution data={data} narrow />
        <figcaption className={s.caption}>
          From the committed deciding-lap tables: real FastF1 telemetry, development analysis. Shares of the {fmt.n(t.compared)} compared
          quantities per battle; {t.derived} model-derived quantities and {t.absent} event locations absent on a lap are not compared and not
          drawn. At the right, each battle&apos;s repeated-lap outcome.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        {fmt.n(t.robust)} of {fmt.n(t.rows)} keep one direction under all four methods: {t.robustSpeeds} speeds, {t.robustLocations} event
        locations and {t.robustGears} gears. Event locations resolve on single laps but never repeat.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

const H_TEXT: Record<string, string> = {
  H1: "Robust deciding-lap differences repeat more often",
  H2: "Methods disagree beyond their brackets more often at low speed",
  H3: "A separated exit speed carries 200 m down the straight",
};

function Hypotheses({ data, narrow }: { data: M09Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 0 : 400;
  const Rp = narrow ? 10 : 250;
  const rowH = narrow ? 66 : 46;
  const top = 26;
  const H = top + data.hyp.length * rowH + 22;
  const lo = -0.1;
  const hi = 0.5;
  const X = (v: number) => r1(L + ((v - lo) / (hi - lo)) * (W - L - Rp));
  const axisY = top + data.hyp.length * rowH;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Pre-registered hypotheses, difference in proportions with 95 % cluster-bootstrap intervals: ${data.hyp
        .map((h) => (h.estimate === null ? `${h.id} ${h.verdict.toLowerCase()}, ${h.n1} against ${h.n0} items` : `${h.id} ${h.verdict}, ${b3(h.estimate)} [${b3(h.lo!)}, ${b3(h.hi!)}]`))
        .join("; ")}.`}
    >
      {[-0.1, 0, 0.1, 0.2, 0.3, 0.4, 0.5].map((t) => (
        <g key={t}>
          <path
            className={t === 0 ? m.axis : s.openGrid1}
            d={
              narrow
                ? // On a phone the label sits above each interval: draw the grid only behind the intervals.
                  data.hyp.map((_, k) => `M${X(t)} ${top + k * rowH + 21}V${top + k * rowH + 39}`).join("") + `M${X(t)} ${axisY - 6}V${axisY}`
                : `M${X(t)} ${top - 8}V${axisY}`
            }
          />
          <text className={m.axTick} x={X(t)} y={axisY + 16} textAnchor="middle">
            {t === 0 ? "0" : fmt.signed(t, 1)}
          </text>
        </g>
      ))}
      {data.hyp.map((h, k) => {
        const y = top + k * rowH;
        const cy = narrow ? y + 30 : y + rowH / 2;
        return (
          <g key={h.id}>
            <text className={m.rowName} x={0} y={narrow ? y + 10 : cy - 3} style={narrow ? { fontSize: 11 } : undefined}>
              {h.id}
              {narrow ? `, ${h.verdict.toLowerCase()}` : ""}
            </text>
            <text className={m.rowSub} x={narrow ? 0 : 34} y={narrow ? y + 52 : cy - 3} style={{ fontSize: narrow ? 10.5 : 12 }}>
              {narrow ? (h.estimate === null ? `${h.n1} against ${h.n0} items; 20 each needed` : `${b3(h.estimate)} [${b3(h.lo!)}, ${b3(h.hi!)}]`) : H_TEXT[h.id]}
            </text>
            {h.estimate !== null ? (
              <>
                <path className={l.ruleStrong} d={`M${X(h.lo!)} ${cy}H${X(h.hi!)}`} />
                <rect x={X(h.estimate) - 5} y={cy - 5} width={10} height={10} transform={`rotate(45 ${X(h.estimate)} ${cy})`} className={l.bar} />
              </>
            ) : (
              <text className={m.rowSub} x={X(0) + 8} y={cy + 4} style={{ fontSize: 11 }}>
                not evaluable
              </text>
            )}
            {!narrow ? (
              <text className={h.estimate !== null ? m.val : m.rowSub} x={W - Rp + 16} y={cy + 4}>
                {h.estimate !== null ? `${b3(h.estimate)} [${b3(h.lo!)}, ${b3(h.hi!)}] ${h.verdict}` : `${h.n1} against ${h.n0} items`}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function HypothesesScene({ data }: { data: M09Data }) {
  const [H1, H2] = data.hyp;
  const h1 = data.h1;
  return (
    <section id="hypotheses" className={s.scene} aria-labelledby="hypotheses-h" data-scene="5">
      <SceneHead id="hypotheses" title="Three hypotheses, frozen in advance">
        Each hypothesis compares two classes of items with a decision rule written before the panel existed. A pass is an association on this
        development panel, not a mechanism.
      </SceneHead>

      <figure className={m.figure}>
        <Hypotheses data={data} />
        <Hypotheses data={data} narrow />
        <figcaption className={s.caption}>
          From the committed hypothesis record: difference in proportions with 95&nbsp;% cluster-bootstrap intervals,{" "}
          {fmt.n(RECORD.bootstrap)} resamples; H1 clustered by {H1.clusters} battles, H2 by {H2.clusters} sessions. Real FastF1 telemetry,
          development evidence.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          H1&apos;s repeats are mostly gears ({h1.gearRepeats} of {h1.robustRepeats}) and station speeds; {h1.locationRepeats} of {h1.locationItems}{" "}
          location items repeat. The classes also differ in difference size: set aside the {h1.withinItems} items within resolution and the gap
          barely changes, {pct(H1.p1)} against {pct(h1.sensitiveRate)}, so the strata neither show nor exclude that agreement between methods
          adds information beyond the size of a difference.
        </p>
        <p data-reveal>
          H2 is partly structural: a sampling bracket is about speed times the sample interval, so it widens with speed. Within the narrowest
          band, up to 10&nbsp;m, {Math.round(data.h2.lowNarrow * 100)}&nbsp;% of low-speed events disagree against{" "}
          {Math.round(data.h2.highNarrow * 100)}&nbsp;% at high speed; above 20&nbsp;m neither class disagrees at all.
        </p>
      </div>
      <p className={s.statement} data-reveal>
        H3 could not be evaluated: {data.hyp[2].n1} separated exits against {data.hyp[2].n0}, where 20 of each were needed.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 07 */

function ledger(data: M09Data): LedgerColumn[] {
  return [
    {
      head: "Established, within stated limits",
      items: [
        [`About a quarter of deciding-lap comparisons keep one direction under all four methods: ${fmt.n(data.totals.robust)} of ${fmt.n(data.totals.rows)}.`, "M09 panel"],
        [`Repeats are speeds and gears: ${data.cohorts.separating} of ${fmt.n(data.cohorts.judged)} cohort contrasts separate.`, "M09 cohorts"],
        ["No braking, lift, pickup or full-throttle location separates in any cohort.", "M09 cohorts"],
        ["H1 and H2 pass as pre-registered associations.", "M09 H1, H2"],
      ],
    },
    {
      head: "Not met, or not evaluable",
      items: [
        ["H3, an exit speed carried down the straight: not evaluable.", "M09 H3"],
        [`All ${data.battles.length} battles limited: no FIA classification document registered.`, "M09"],
        ["The release review blocked the release before two corrections; the corrected release was accepted without a further independent review.", "M09 report"],
        ["Independent validation: none.", "M09"],
      ],
    },
    {
      head: "Open limits",
      items: [
        ["One session per cohort: laps share runs, tyre sets and session time.", "M09"],
        ["H2 is partly structural: brackets widen with speed.", "M09 H2"],
        ["A corner or zone time allocation: Unavailable, not shown.", "Policy v2.0"],
        ["The timing-label question is retired unresolved; it reaches comparisons only through eligibility and the reference.", "M09, M08"],
      ],
    },
  ];
}

const LEVELS: [string, string][] = [
  ["Measured", "deciding-lap speed and gear differences that hold under all four methods; “no resolved difference” for braking points"],
  ["Supported", "separations that repeat across one session's eligible laps; H1 and H2 as associations"],
  ["Exploratory", "differences that hold under some registration methods only; downstream separations"],
  ["Unavailable", "corner and zone time allocations; disqualified measurements; comparisons with no paired value; H3"],
];

function Interpretation({ data }: { data: M09Data }) {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="6">
      <SceneHead id="interpretation" title="Every result at the level its evidence allows">
        M09 ends as an engineering release of development research. It does not deliver a validated method, a corner-time gain or a cause. It
        does show which corner observations hold across registration methods and across laps, and which do not.
      </SceneHead>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap}>
          <table className={l.table}>
            <caption>What may be presented</caption>
            <thead>
              <tr>
                <th scope="col">Level</th>
                <th scope="col">In M09</th>
              </tr>
            </thead>
            <tbody>
              {LEVELS.map(([a, b]) => (
                <tr key={a}>
                  <th scope="row">
                    <span className={a === "Unavailable" ? `${l.level} ${l.levelSoft}` : l.level}>{a}</span>
                  </th>
                  <td>{b}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          Evidence levels under publication policy v2.0, with M09&apos;s examples. {fmt.n(data.claims.n)} traceable claims are registered, none
          above conditional.
        </figcaption>
      </figure>

      <Ledger columns={ledger(data)} />
      <Originals
        slug="m09"
        figures={FIGURES}
        note="Original M09 research figures, unaltered, in the gallery's order. Each opens at full resolution. None draws a corner or zone time."
      />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M09Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m09"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m09" art={plateArt} />}
      mark={<ApexMarkInk id="m09c-mark" className={s.wordmark} />}
    >
      <Opening data={data} />
      <Panel data={data} />
      <AnatomyScene data={data} />
      <Repeats data={data} />
      <ResolutionScene data={data} />
      <HypothesesScene data={data} />
      <Interpretation data={data} />
      <NextScene
        index={7}
        slug="m09"
        lead="M09 is the latest research chapter. Across nine chapters the record answers parts of the project's question and keeps the rest open:"
        question="How do braking, corner speed, throttle and acceleration relate to the margins that decide qualifying?"
        href="/research"
        linkLabel="The Research Lab, all nine chapters"
        data={
          <>
            Six qualifying sessions, 2020 to 2026, acquired once in a frozen order: FastF1 3.9.2 car, position and timing data from the Formula 1
            live-timing archive. The chapter reads the committed M09 result tables unchanged.
          </>
        }
        status={
          <>
            Engineering release of development research; no independent validation. H1 and H2 pass as associations; H3 not evaluable. Corner
            and zone time allocation Unavailable, not shown.
          </>
        }
      />
    </ChapterShell>
  );
}
