/**
 * The M08 research chapter (/research/m08), with the M08A supplement folded
 * in as its sixth scene: eight scenes on the M01 chapter system. The three
 * instruments (planted faults, label absorption, the claim registry) and the
 * motion shell are client components; every other figure is drawn on the
 * server.
 *
 * Sources: the committed M08 and M08A result tables, read and checked by
 * facts.ts; values the chapters state that no table carries are in RECORD.
 * Development, planted and prospective evidence, labelled as such; nothing
 * here is independent validation. Every timing figure is sector-level; no
 * corner or zone time is drawn or printed.
 */
import type { ReactNode } from "react";
import Link from "next/link";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { Cols, LabPlate, Ledger, NextScene, Originals, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import l from "@/components/lab/lab.module.css";
import { Absorption } from "./Absorption";
import { Detection } from "./Detection";
import { Registry } from "./Registry";
import { RECORD, type M08Data } from "./facts";

const r1 = (v: number) => Math.round(v * 10) / 10;
const b3 = (v: number) => fmt.signed(v, 3);

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "reference", label: "The reference" },
  { id: "planted", label: "Planted faults" },
  { id: "labels", label: "Timing labels" },
  { id: "prospective", label: "Six new circuits" },
  { id: "m08a", label: "M08A" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M09" },
] as const;

/** Every published M08 figure, in the gallery's order; all are sector-level or schematic. */
export const FIGURES = [
  { file: "m08_01_hockenheim_mechanism.png", w: 2600, h: 1440, title: "M08-01: Hockenheim 2019, time-displaced positions" },
  { file: "m08_02_position_survey.png", w: 2600, h: 1400, title: "M08-02: survey of 2,948 laps" },
  { file: "m08_03_synthetic_detection.png", w: 2800, h: 920, title: "M08-03: planted faults, detection" },
  { file: "m08_04_reference_impact.png", w: 2600, h: 1040, title: "M08-04: what a few faulty laps do" },
  { file: "m08_05_hockenheim_influence.png", w: 2600, h: 1080, title: "M08-05: Hockenheim lap influence" },
  { file: "m08_13_r0_pathway_map.png", w: 2800, h: 1520, title: "M08-13: where a label error can travel" },
  { file: "m08_06_r0_pathways.png", w: 2600, h: 1120, title: "M08-06: a label error inside FastF1" },
  { file: "m08_07_r0_absorption.png", w: 2900, h: 1280, title: "M08-07: does the prediction follow the label?" },
  { file: "m08_08_r0_absorption_forest.png", w: 2600, h: 1240, title: "M08-08: absorption against the limit" },
  { file: "m08_09_prospective_circuits.png", w: 2700, h: 1120, title: "M08-09: six unopened circuits" },
  { file: "m08_10_prospective_distributions.png", w: 2800, h: 1040, title: "M08-10: per-lap errors" },
  { file: "m08_11_band_coverage.png", w: 2200, h: 1000, title: "M08-11: M06's band on new circuits" },
  { file: "m08_12_failures_and_retention.png", w: 2800, h: 1120, title: "M08-12: failures and screen retention" },
] as const;

/* ------------------------------------------------------------ scene 01 */

/** The two foundations and the two audits, as a schematic. */
function Foundations({ narrow }: { narrow?: boolean }) {
  const label =
    "Schematic: position samples from many cars build the circuit reference, on which each lap is registered to predict a sector duration. The official timing labels score that prediction. M08 audits both inputs: a position screen before the reference is built, and label counterfactuals through FastF1 and the pipeline.";
  if (narrow) {
    const W = 360;
    const rows: [string, string, boolean][] = [
      ["Position samples", "many cars, every lap", false],
      ["Screen", "anchor, kinematic, consensus", true],
      ["Circuit reference", "built from the kept laps", false],
      ["Registration", "each lap placed on it", false],
      ["Predicted duration", "S1 to S2, withheld", false],
      ["Official timing labels", "score the prediction", false],
      ["Counterfactual", "errors planted in the labels", true],
    ];
    const rowH = 44;
    const H = rows.length * rowH + 8;
    return (
      <svg className={m.narrow} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
        <path className={l.rule} d={`M12 ${rowH / 2}V${(rows.length - 0.5) * rowH}`} />
        {rows.map(([a, b, audit], i) => {
          const y = i * rowH + rowH / 2;
          return (
            <g key={a}>
              <rect x={6} y={y - 6} width={12} height={12} className={audit ? `${l.slot} ${l.slotOn}` : l.slot} />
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
  const H = 170;
  const node = (x: number, y: number, a: string, b: string, audit = false) => (
    <g key={a}>
      <rect x={x - 7} y={y - 7} width={14} height={14} className={audit ? `${l.slot} ${l.slotOn}` : l.slot} />
      <text className={m.rowName} x={x} y={y + 30} textAnchor="middle">
        {a}
      </text>
      <text className={m.rowSub} x={x} y={y + 47} textAnchor="middle">
        {b}
      </text>
    </g>
  );
  return (
    <svg className={m.wide} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={label}>
      <path className={l.rule} d="M90 40H1010" />
      <path className={l.rule} d="M1017 40H1130V110H867" />
      {node(90, 40, "Position samples", "many cars, every lap")}
      {node(270, 40, "Screen", "M08's position audit", true)}
      {node(450, 40, "Circuit reference", "built from the kept laps")}
      {node(630, 40, "Registration", "each lap placed on it")}
      {node(820, 40, "Predicted duration", "S1 to S2, withheld")}
      {node(1010, 40, "Scored", "error against the label")}
      {node(860, 110, "Official timing labels", "")}
      <text className={m.rowSub} x={860} y={157} textAnchor="middle">
        R0: can a label reach its own prediction?
      </text>
      <rect x={663} y={103} width={14} height={14} className={`${l.slot} ${l.slotOn}`} />
      <text className={m.rowName} x={670} y={140} textAnchor="middle">
        Counterfactual
      </text>
      <text className={m.rowSub} x={670} y={157} textAnchor="middle">
        errors planted in the labels
      </text>
      <path className={l.rule} d="M677 110H853" />
    </svg>
  );
}

function Opening({ data }: { data: M08Data }) {
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m08-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m08-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M08</span> <span className={s.titleText}>Timing integrity and evidence</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the milestone register</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Laps surveyed</dt>
            <dd>
              <span className={s.factValue}>{fmt.n(data.surveyLaps)}</span>
              <span className={s.factSub}>in {data.survey.length} development sessions, each lap screened for a faulty position feed</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Planted faults</dt>
            <dd>
              <span className={s.factValue}>{fmt.n(data.planted)}</span>
              <span className={s.factSub}>in real laps, so the truth is known; every fault of 100&nbsp;m or more was flagged</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>New circuits</dt>
            <dd>
              <span className={s.factValue}>6</span>
              <span className={s.factSub}>opened once, after the protocol was frozen; K0 against D inconclusive</span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Label leak, R0</dt>
            <dd>
              <span className={s.factValue}>Not resolved</span>
              <span className={s.factSub}>the pooled linear pathway is bounded; the question is not closed</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <Foundations />
          <Foundations narrow />
        </div>
        <figcaption className={s.caption}>
          The two measurement foundations every comparison rests on, and the two audits M08 runs on them: a position screen before the
          reference is built, and errors planted in the official timing labels to see whether a prediction follows its own label. A schematic,
          not data.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function Survey({ data, narrow }: { data: M08Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 118 : 220;
  const Rp = narrow ? 70 : 140;
  const rowH = narrow ? 19 : 22;
  const top = 26;
  const H = top + data.survey.length * rowH + 26;
  const max = 0.4;
  const X = (v: number) => r1(L + (v / max) * (W - L - Rp));
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Laps flagged by the combined screen, per development session: ${data.survey.map((x) => `${x.label} ${x.flagged} of ${x.laps}`).join("; ")}.`}
    >
      {[0, 0.1, 0.2, 0.3, 0.4].map((t) => (
        <g key={t}>
          <path className={t === 0 ? m.axis : s.openGrid1} d={`M${X(t)} ${top - 8}V${H - 22}`} />
          <text className={m.axTick} x={X(t)} y={H - 6} textAnchor="middle">
            {Math.round(t * 100)}
            {t === max ? " %" : ""}
          </text>
        </g>
      ))}
      {data.survey.map((x, k) => {
        const y = top + k * rowH;
        const hit = x.flagged > 0;
        return (
          <g key={x.key}>
            <text className={hit ? m.rowName : m.rowSub} x={0} y={y + rowH / 2 + 4} style={narrow ? { fontSize: 10.5 } : undefined}>
              {x.label}
            </text>
            {hit ? <rect x={X(0)} y={y + 4} width={X(x.flagged / x.laps) - X(0)} height={rowH - 8} className={l.bar} /> : null}
            <text className={hit ? m.val : m.rowSub} x={X(x.flagged / x.laps) + 6} y={y + rowH / 2 + 4} style={narrow ? { fontSize: 10.5 } : undefined}>
              {x.flagged} of {x.laps}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function Reference({ data }: { data: M08Data }) {
  const h = data.hock;
  return (
    <section id="reference" className={s.scene} aria-labelledby="reference-h" data-scene="1">
      <SceneHead id="reference" title="A reference that quietly grows">
        In M07 all three Hockenheim 2019 battles were rejected because the circuit reference measured about{" "}
        {fmt.n(RECORD.hockenheim.m07RefM)}&nbsp;m against a published {fmt.n(RECORD.hockenheim.publishedM)}&nbsp;m. M07 blamed position
        spikes off the circuit. A closer look found something else.
      </SceneHead>

      <figure className={m.figure}>
        <Survey data={data} />
        <Survey data={data} narrow />
        <figcaption className={s.caption}>
          Share of laps the combined screen flagged in each of the {data.survey.length} development sessions, from the committed survey: real
          FastF1 position and speed, development evidence. The thresholds were set on these same data, so an unflagged lap is not proven
          clean. No lap anywhere failed the off-circuit test.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The samples lie on the circuit. On many Hockenheim laps the position stream already places the car up to about 500&nbsp;m past the
          timing line at the official lap start, then stalls for several seconds while the car catches up. The reference builder predicts
          each sample&apos;s place from the car&apos;s own speed, starting at the line, so it projects those samples onto the wrong part of the
          track. The geometric test did not flag these laps; the tests that compare position with speed did.
        </p>
        <p className={s.pull} data-reveal>
          A position stream displaced in time looks, after projection, like a car off the circuit.
        </p>
      </div>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap} role="region" aria-label="Hockenheim 2019, the circuit reference" tabIndex={0}>
          <table className={l.table}>
            <caption>Hockenheim 2019, the circuit reference</caption>
            <Cols spans={[6, 3, 3]} />
            <thead>
              <tr>
                <th scope="col">Builder</th>
                <th scope="col" className={l.num}>
                  Laps used
                </th>
                <th scope="col" className={l.num}>
                  Length
                </th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <th scope="row">Original, no screen</th>
                <td className={l.num}>{h.unscreenedLaps}</td>
                <td className={l.num}>{fmt.n(h.unscreened, 1)}&nbsp;m</td>
              </tr>
              <tr>
                <th scope="row">M08 screen</th>
                <td className={l.num}>{h.screenedLaps}</td>
                <td className={l.num}>{fmt.n(h.screened, 1)}&nbsp;m</td>
              </tr>
              <tr>
                <th scope="row">Robust trim</th>
                <td className={l.num}>{h.unscreenedLaps}</td>
                <td className={l.num}>{fmt.n(h.trim, 1)}&nbsp;m</td>
              </tr>
              <tr>
                <th scope="row">Published length</th>
                <td className={l.num}></td>
                <td className={l.num}>{fmt.n(h.published)}&nbsp;m</td>
              </tr>
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed reference table, drawn from the same 80 calibration laps. Hockenheim motivated the screen, so it cannot also be
          evidence that the screen generalises: that evidence is the planted-fault study and the new circuits.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        Re-run without the screen, all {data.m07.battles} M07 battles keep their published status. With it, only Hockenheim&apos;s three change: one
        complete, two limited for unrelated telemetry reasons.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function Planted({ data }: { data: M08Data }) {
  const im = data.impact;
  return (
    <section id="planted" className={s.scene} aria-labelledby="planted-h" data-scene="2">
      <SceneHead id="planted" title="Faults planted where the truth is known">
        Three general screens, none of which knows a circuit, a driver or a length. Real laps have no ground truth, so faults were planted in
        them. Choose a screen and a fault.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Detection cells={data.cells} />
        <figcaption className={s.caption}>
          From the committed planted-fault table: {fmt.n(data.planted)} faults in real calibration laps on six development circuits, planted
          evidence. None of {fmt.n(data.repeated)} repeated screenings of laps the screen had already passed was flagged; that shows stability,
          not a false-flag rate on fresh data.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The screens are complementary: the anchor test does not see faults off the circuit, and the consensus test does not see a stream
          displaced in time. Together they flag every tested fault of 100&nbsp;m or more. With one or three faulty laps in a calibration set, the
          original builder missed the clean reference by {fmt.n(im.noneMin, 1)}&nbsp;m to {fmt.n(im.noneMax / 1000, 1)}&nbsp;km, by more than
          5&nbsp;m in {im.over5} of {im.cases} cases; the screen stayed within 0.3&nbsp;m in all {im.cases}, and a robust trim did as well.
        </p>
        <p className={s.pull} data-reveal>
          The screen is an opt-in, not a silent repair. Where it acts, it changes what is measured.
        </p>
      </div>
      <p className={s.statement} data-reveal>
        On the {data.real.sessions} other development sessions, the screen moved a reference by at most {fmt.n(data.real.maxLengthM, 2)}&nbsp;m in
        length and {fmt.n(data.real.maxStationM, 2)}&nbsp;m at a timing line.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function Labels({ data }: { data: M08Data }) {
  const pd = data.pooled.development;
  return (
    <section id="labels" className={s.scene} aria-labelledby="labels-h" data-scene="3">
      <SceneHead id="labels" title="Can a timing label reach its own prediction?">
        M06 scored each method by withholding the official sector times and predicting them. But FastF1 derives the lap&apos;s start and finish
        partly from the same sector messages. If a provider error can reach both the prediction and the label, held-out errors look better than
        they are. That question is R0.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Absorption slopes={data.slopes} pooled={data.pooled} limit={RECORD.limit} />
        <figcaption className={s.caption}>
          From the committed absorption tables: known errors written into the raw timing messages, FastF1 left to re-derive everything with its
          own code, and the M06 pipeline re-run to the predictions. Twelve development circuits and five prospective ones; the sixth, COTA
          2018, could not be tested.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The mechanism is real: a sector-time error can move the derived lap end with it. Pooled, every tested method stays inside the limit;
          K0 at {b3(pd.K0.beta)} [{b3(pd.K0.lo)}, {b3(pd.K0.hi)}] and frozen D at {b3(pd.D.beta)} [{b3(pd.D.lo)}, {b3(pd.D.hi)}], while the
          leaky control sits at {b3(pd["D-leak"].beta)}. K0 barely responds to its own lap&apos;s label, by at most {fmt.n(data.k0TargetMaxMs, 2)}
          &nbsp;ms. D moves by up to {fmt.n(data.dMaxMs)}&nbsp;ms, and at Portimão and Paul Ricard it absorbs about a sixth of the error with
          opposite signs, which cancel in the pooled slope.
        </p>
        <p className={s.pull} data-reveal>
          The pooled linear pathway is bounded. R0 is not closed.
        </p>
      </div>
      <p className={s.statement} data-reveal>
        R0 stays not resolved for all four methods: the source audit is incomplete, one prospective session could not be tested, and the review
        named routes that remain untested.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

function Dumbbell({ data, narrow }: { data: M08Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 112 : 220;
  const Rp = narrow ? 16 : 160;
  const rowH = narrow ? 34 : 34;
  const top = 28;
  const H = top + data.circuits.length * rowH + 30;
  const max = 100;
  const X = (v: number) => r1(L + (v / max) * (W - L - Rp));
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Withheld S1 to S2 duration error RMS on five prospective circuits, K0 against D: ${data.circuits.map((c) => `${c.label} K0 ${fmt.n(c.k0, 1)} ms, D ${fmt.n(c.d, 1)} ms`).join("; ")}.`}
    >
      {[0, 25, 50, 75, 100].map((t) => (
        <g key={t}>
          <path className={t === 0 ? m.axis : s.openGrid1} d={`M${X(t)} ${top - 8}V${H - 24}`} />
          <text className={m.axTick} x={X(t)} y={H - 8} textAnchor="middle">
            {t}
            {t === max ? " ms" : ""}
          </text>
        </g>
      ))}
      <g>
        <circle cx={X(0) + 6} cy={top - 16} r={4} className={l.mark} />
        <text className={m.lbl} x={X(0) + 14} y={top - 12}>
          K0
        </text>
        <rect x={X(0) + 42} y={top - 20} width={8} height={8} className={l.markHollow} />
        <text className={m.lbl} x={X(0) + 56} y={top - 12}>
          D
        </text>
      </g>
      {data.circuits.map((c, k) => {
        const y = top + k * rowH + rowH / 2;
        return (
          <g key={c.key}>
            <text className={m.rowName} x={0} y={y + 4} style={narrow ? { fontSize: 11 } : undefined}>
              {c.label}
            </text>
            <path className={l.rule} d={`M${X(Math.min(c.k0, c.d))} ${y}H${X(Math.max(c.k0, c.d))}`} />
            <rect x={X(c.d) - 4} y={y - 4} width={8} height={8} className={l.markHollow} />
            <circle cx={X(c.k0)} cy={y} r={4.4} className={l.mark} />
            {!narrow ? (
              <text className={m.rowSub} x={X(100) + 14} y={y + 4}>
                {fmt.n(c.k0, 1)} / {fmt.n(c.d, 1)} ms{c.dFail ? `, D failed ${c.dFail}` : ""}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Prospective({ data }: { data: M08Data }) {
  const rows: [string, string, string][] = [
    ["T1: K0 better than D", `${fmt.signed(data.t1.diff, 1)} ms [${fmt.signed(data.t1.lo, 1)}, ${fmt.signed(data.t1.hi, 1)}], K0 lower on ${data.t1.better} of ${data.t1.of}`, "Inconclusive"],
    ["T1c: the same, laps both complete", `${fmt.signed(data.t1c.diff, 1)} ms [${fmt.signed(data.t1c.lo, 1)}, ${fmt.signed(data.t1c.hi, 1)}], ${data.t1c.better} of ${data.t1.of}`, "Inconclusive"],
    ["T2: boundaries without sector messages", `K0 changes by at most ${fmt.n(data.t2.k0MaxMs, 3)} ms; D worse on ${data.t2.dWorse} of ${data.t1.of}`, "Pass"],
    ["T3: M06's frozen band covers 0.90 to 0.98", `${data.t3.coverage.toFixed(3)} on five circuits; ${data.t3.coverageSix.toFixed(3)} over six if COTA's failures count as uncovered`, "Not evaluable"],
    ["P4: screen excludes 5 % or less", `0 % on ${data.p4.ok} sessions; COTA's worst fold ${fmt.n(data.cota.maxFoldExcluded * 100, 1)} %`, "Pass"],
    ["P5: screened against original, no harm", "identical where nothing was excluded; no original reference at COTA", "Not evaluable"],
    ["P6: fold failures, screened against original", `COTA: ${data.cota.foldsFailOriginal} of ${data.cota.folds} folds fail without the screen, none with it`, "Pass"],
  ];
  return (
    <section id="prospective" className={s.scene} aria-labelledby="prospective-h" data-scene="4">
      <SceneHead id="prospective" title="Six circuits opened once">
        The protocol and its numerical gates were frozen with a hash before any new session was requested. The six circuits were chosen by a
        fixed rule: those most unlike the ones already studied, each in its least-represented season.
      </SceneHead>

      <figure className={m.figure}>
        <Dumbbell data={data} />
        <Dumbbell data={data} narrow />
        <figcaption className={s.caption}>
          Withheld S1 to S2 duration error, RMS per circuit, from the committed prospective table: real FastF1 timing and telemetry,
          prospective development evidence. Sector durations only; an accurate sector says nothing about a corner inside it. COTA 2018 is not
          drawn: its frozen folds failed, and with screened folds K0 errs by {fmt.n(data.cota.k0 / 1000, 3)}&nbsp;s and D by{" "}
          {fmt.n(data.cota.d / 1000, 3)}&nbsp;s.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap} role="region" aria-label="The frozen gates" tabIndex={0}>
          <table className={l.table}>
            <caption>The frozen gates</caption>
            <Cols spans={[4, 6, 2]} />
            <thead>
              <tr>
                <th scope="col">Gate</th>
                <th scope="col">Result</th>
                <th scope="col">Verdict</th>
              </tr>
            </thead>
            <tbody>
              {rows.map(([a, b, c]) => (
                <tr key={a}>
                  <th scope="row">{a}</th>
                  <td>{b}</td>
                  <td>
                    <span className={c === "Pass" ? l.level : `${l.level} ${l.levelSoft}`}>{c}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed gate table, verdicts as the frozen rules give them. The T3 multiplier was corrected to the frozen definition after
          the results were seen (amendment A3); the first analysis gave 0.954.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          K0&apos;s advantage did not replicate cleanly. It was lower on four circuits and on the laps both methods complete, in the direction of
          M06&apos;s development result. At Istanbul a single lap with an {RECORD.istanbulK0Ms}&nbsp;ms K0 error, which is also D&apos;s only failure,
          reversed the comparison. At COTA {data.cota.flagged} of {data.cota.n} laps fail the same tests as Hockenheim; the screen repairs the
          folds, not the scored laps.
        </p>
        <p className={s.pull} data-reveal>
          Under the frozen rule the result is inconclusive, not a pass.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 (M08A) */

function Supplement({ data }: { data: M08Data }) {
  const t = data.target;
  return (
    <section id="m08a" className={s.scene} aria-labelledby="m08a-h" data-scene="5">
      <SceneHead id="m08a" title="M08A: every claim qualified by what it depends on">
        M08 left a mixed record: verified software, failed and inconclusive gates, an unresolved label question. Calling the milestone
        accepted or not would hide what it supports. The supplement registers each finding with four separate records, and an open problem
        restricts only the claims that depend on it.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Registry claims={data.claims} />
        <figcaption className={s.caption}>
          From the committed M08A claim registry, recomputed by the test suite: {data.claims.length} findings from M01 to M08A. Statements are
          the registry&apos;s own; a zone time allocation is identified and not restated. Eligibility governs how a finding may be presented, not
          whether it is true.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          A scored lap&apos;s own position feed matters, not only the reference. At COTA, after the reference was repaired, K0 errs by{" "}
          {fmt.n(t.cotaRmsDisplacedMs / 1000, 1)}&nbsp;s RMS on the {t.cotaDisplaced} laps whose position stream disagrees with the official line and
          by {fmt.n(t.cotaRmsOtherMs)}&nbsp;ms on the other {t.cotaOther}. Across {fmt.n(t.laps)} development laps, new label-free diagnostics catch{" "}
          {t.caught} of {t.displaced} displaced laps with a {fmt.n(t.falseFlag * 100, 1)}&nbsp;% false-flag rate against that proxy. They are
          recorded as metadata, not yet an exclusion rule.
        </p>
        <p className={s.pull} data-reveal>
          Corner speeds, gears and minimum speeds may proceed; corner-level time gains stay prohibited.
        </p>
      </div>
      <p className={s.statement} data-reveal>
        <Link className={s.recordLink} href="/research/m08a">
          M08A, its own record
        </Link>
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 07 */

function ledger(data: M08Data): LedgerColumn[] {
  return [
    {
      head: "Established, within stated limits",
      items: [
        ["Hockenheim's reference fault is a position stream displaced in time at the line, with samples on the circuit.", "M08 development"],
        [`A general screen flags every planted fault of 100 m or more, and left ${data.real.sessions} other references within 0.01 m.`, "M08 planted"],
        [`With line-only boundaries K0 moves by at most ${fmt.n(data.t2.k0MaxMs, 3)} ms; D is worse on all ${data.t2.dWorse} new circuits.`, "M08 T2"],
        ["Every claim from M01 to M08A carries its own eligibility.", "M08A"],
      ],
    },
    {
      head: "Not met, or not resolved",
      items: [
        [`K0 better than D on new circuits: inconclusive, ${fmt.signed(data.t1.diff, 1)} ms [${fmt.signed(data.t1.lo, 1)}, ${fmt.signed(data.t1.hi, 1)}].`, "M08 T1"],
        ["R0, the label question: not resolved for any method.", "M08, M08A"],
        ["M06's band on new circuits: not evaluable on the full panel.", "M08 T3"],
        ["Independent validation: M06's protected sessions were never opened.", "M08"],
      ],
    },
    {
      head: "Open limits",
      items: [
        ["The screen repairs references, not scored laps; target laps need their own frozen screen.", "M08, M08A"],
        ["COTA 2018 stays poor after screening, for reasons not established.", "M08"],
        ["Which record is displaced, position or timing, is not known.", "M08A"],
        ["All timing evidence is sector-level; nothing here bounds a corner.", "M08"],
      ],
    },
  ];
}

function Interpretation({ data }: { data: M08Data }) {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="6">
      <SceneHead id="interpretation" title="A measurement-integrity study, with its negatives kept">
        M08 closes with verified software, gates that failed or could not be judged, and a label question left open. It does not deliver a
        validated method. It does deliver a map of which findings may be presented, and how precisely.
      </SceneHead>
      <Ledger columns={ledger(data)} />
      <Originals
        slug="m08"
        figures={FIGURES}
        note="Original M08 research figures, unaltered, in the gallery's order. Each opens at full resolution. Every timing figure is sector-level or schematic."
      />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M08Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m08"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m08" art={plateArt} />}
    >
      <Opening data={data} />
      <Reference data={data} />
      <Planted data={data} />
      <Labels data={data} />
      <Prospective data={data} />
      <Supplement data={data} />
      <Interpretation data={data} />
      <NextScene
        index={7}
        slug="m08"
        lead="With both foundations audited and every claim qualified, the next chapter returns to the corners. The registry permits speeds, gears, minimum speeds and downstream speed retention; corner-level time gains stay prohibited. Its question:"
        question="What do braking, corner speed, throttle and gear say about decisive battles across sessions?"
        href="/research/m09"
        linkLabel="M09, advanced corner analysis"
        data={
          <>
            Twenty development qualifying sessions, 2019 to 2026, and six prospective ones opened once after the freeze: FastF1 3.9.2 timing
            messages, car and position data. Faults planted in real laps; label errors written into raw messages. The chapter reads the committed
            M08 and M08A result tables unchanged.
          </>
        }
        status={<>Software verified within stated limits; research acceptance not met; R0 not resolved; no independent validation. Zone time allocation Unavailable, not shown.</>}
      />
    </ChapterShell>
  );
}
