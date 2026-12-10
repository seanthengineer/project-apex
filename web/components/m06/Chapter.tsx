/**
 * The M06 research chapter (/research/m06): eight scenes on the M01 chapter
 * system. The circuit bench (scene 03) and the motion shell are client
 * components; every other figure is drawn on the server.
 *
 * Sources: the committed twelve-circuit M06 result tables, read and checked by
 * facts.ts, and values stated in the M06 report (RECORD). Real FastF1
 * telemetry, one qualifying session per circuit; development evidence only.
 * Validation was never run (R0 not resolved). No corner or zone time is drawn
 * or printed (publication policy v2.0): figure M06-11, which prints a model
 * VER-NOR section-time difference, stays in the research record.
 */
import type { ReactNode } from "react";
import { ApexMarkInk } from "@/components/research-lab/ApexMarkInk";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { Kind, LabPlate, Ledger, NextScene, Originals, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import l from "@/components/lab/lab.module.css";
import { Bench } from "./Bench";
import { METHODS, RECORD, type M06Data } from "./facts";

const r1 = (v: number) => Math.round(v * 10) / 10;
const sgn = (v: number, dp = 1) => fmt.signed(v, dp);

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "test", label: "The test" },
  { id: "bench", label: "Twelve circuits" },
  { id: "failures", label: "Failures" },
  { id: "bands", label: "Uncertainty" },
  { id: "limits", label: "Limits" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M07" },
] as const;

/** Figure M06-11 (a VER-NOR model section-time difference) is withheld; its route answers 404. */
export const FIGURES = [
  { file: "m06_08_cross_circuit.png", w: 1140, h: 861, title: "M06-08: twelve circuits, K0 against frozen D" },
  { file: "m06_19_b50_context.png", w: 1600, h: 920, title: "M06-19: the 50 ms benchmark in context" },
  { file: "m06_12_method_ranking.png", w: 1600, h: 1280, title: "M06-12: method ranking by circuit" },
  { file: "m06_13_error_distributions.png", w: 1680, h: 1440, title: "M06-13: per-lap errors where every method succeeds" },
  { file: "m06_10_failure_anatomy.png", w: 1720, h: 1680, title: "M06-10: anatomy of a D failure, Las Vegas" },
  { file: "m06_07_offset_sensitivity.png", w: 1110, h: 1132, title: "M06-07: anchor-clock offset sensitivity" },
  { file: "m06_15_sensitivity.png", w: 1800, h: 760, title: "M06-15: station shifts, missing samples, lap boundaries" },
  { file: "m06_14_uncertainty_calibration.png", w: 1680, h: 800, title: "M06-14: observed error against predicted uncertainty" },
  { file: "m06_16_falsification.png", w: 1920, h: 1000, title: "M06-16: the canary and the leakage evidence" },
  { file: "m06_17_plausible_but_wrong.png", w: 1800, h: 840, title: "M06-17: plausible but wrong" },
  { file: "m06_18_sector_vs_corner.png", w: 1600, h: 1320, title: "M06-18: synthetic, a correct sector over wrong corners" },
  { file: "m06_05_adversarial_scenario.png", w: 1080, h: 510, title: "M06-05: line-invisible corner errors, a scenario" },
  { file: "m06_09_circuit_atlas.png", w: 1640, h: 1600, title: "M06-09: where the timing lines sit" },
  { file: "m06_01_primary_duration_rms.png", w: 1080, h: 570, title: "M06-01: the first two circuits" },
  { file: "m06_02_paired_k0_vs_d.png", w: 1080, h: 540, title: "M06-02: K0 against D on the same laps" },
  { file: "m06_03_mechanism_h1.png", w: 1080, h: 540, title: "M06-03: the per-lap time-shift test, not supported" },
  { file: "m06_04_relative_lag.png", w: 1080, h: 480, title: "M06-04: car and position lag, unresolved" },
  { file: "m06_06_e2_mechanism_gate.png", w: 1140, h: 600, title: "M06-06: the mechanism gate, failed" },
] as const;

/* ------------------------------------------------------------ scene 01 */

/** K0 (filled circle) against frozen D (hollow square) per circuit, log scale, with the B50 level. */
function Dumbbell({ data, narrow }: { data: M06Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 92 : 170;
  const Rp = narrow ? 14 : 140;
  const top = 26;
  const rowH = narrow ? 24 : 26;
  const rows = [...data.circuits].sort((a, b) => a.rms.D - b.rms.D);
  const H = top + rows.length * rowH + 34;
  const lo = Math.log10(12.5);
  const hi = Math.log10(250);
  const X = (ms: number) => r1(L + ((Math.log10(ms) - lo) / (hi - lo)) * (W - L - Rp));
  const yb = top + rows.length * rowH - 6;
  const ticks = [25, 50, 100, 200];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Withheld S1 to S2 duration RMS per circuit, K0 against frozen D: ${rows
        .map((c) => `${c.name} K0 ${c.rms.K0.toFixed(1)}, D ${c.rms.D.toFixed(1)} ms`)
        .join("; ")}. B50 level ${RECORD.b50} ms.`}
    >
      <rect className={l.band} x={L} y={top - 8} width={X(RECORD.b50) - L} height={yb - top + 8} />
      <path className={m.refLine} d={`M${X(RECORD.b50)} ${top - 8}V${yb}`} />
      <text className={m.bandLbl} x={X(RECORD.b50) - 4} y={top - 12} textAnchor="end">
        B50 {RECORD.b50} ms
      </text>
      {ticks.map((t, i) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 8}V${yb}`} />
          <text className={m.axTick} x={X(t)} y={H - 10} textAnchor="middle">
            {t}
            {i === ticks.length - 1 ? " ms" : ""}
          </text>
        </g>
      ))}
      {rows.map((c, k) => {
        const y = top + k * rowH + rowH / 2 - 4;
        const a = X(Math.min(c.rms.K0, c.rms.D));
        const b = X(Math.max(c.rms.K0, c.rms.D));
        return (
          <g key={c.key}>
            <text className={m.rowName} x={0} y={y + 4} style={narrow ? { fontSize: 11.5 } : undefined}>
              {c.name}
            </text>
            {!narrow ? (
              <text className={m.rowSub} x={L - 14} y={y + 4} textAnchor="end">
                {c.year}
              </text>
            ) : null}
            <path className={l.rule} d={`M${a} ${y}H${b}`} opacity={0.35} />
            <rect x={X(c.rms.D) - 4} y={y - 4} width={8} height={8} className={l.markHollow} />
            <circle cx={X(c.rms.K0)} cy={y} r={4} className={l.mark} />
            {!narrow && c.fail.D ? (
              <text className={m.rowSub} x={W - Rp + 14} y={y + 4}>
                {c.fail.D} D {c.fail.D === 1 ? "lap" : "laps"} failed
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Opening({ data }: { data: M06Data }) {
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m06-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m06-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M06</span> <span className={s.titleText}>Registration accuracy</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the M06 chapter</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Circuits</dt>
            <dd>
              <span className={s.factValue}>{data.circuits.length}</span>
              <span className={s.factSub}>
                one qualifying session each, 2020 to 2026: {fmt.n(RECORD.laps)} laps scored <Kind>Development</Kind>
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Withheld</dt>
            <dd>
              <span className={s.factValue}>S1 to S2</span>
              <span className={s.factSub}>the official sector duration; each fit sees only the lap&apos;s start and finish</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Error</dt>
            <dd>
              <span className={s.factValue}>
                {data.weighted.K0.toFixed(1)} / {data.weighted.D.toFixed(1)} ms
              </span>
              <span className={s.factSub}>K0 against frozen D, root mean square, circuits weighted equally</span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Validation</dt>
            <dd>
              <span className={s.factValue}>Blocked</span>
              <span className={s.factSub}>a label pathway is untested; the reserved circuits were never opened</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <Dumbbell data={data} />
          <Dumbbell data={data} narrow />
        </div>
        <figcaption className={s.caption}>
          Error in the withheld S1→S2 duration, every scored lap of each session, root mean square, log scale: K0 circles, frozen D squares,
          ordered by D. Failed laps are scored at twice D&apos;s largest error. The shaded band is the B50 level, the per-circuit error at
          which a two-lap difference of 50&nbsp;ms would be resolved; no method reaches it on any circuit.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function Schematic({ narrow }: { narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 14 : 40;
  const Rp = narrow ? 14 : 40;
  const H = narrow ? 200 : 170;
  const y = narrow ? 92 : 84;
  const X = (f: number) => r1(L + f * (W - L - Rp));
  const lines: [number, string][] = [
    // The phone drawing keeps S2 clear of the finish-anchor label.
    [narrow ? 0.32 : 0.36, "S1"],
    [narrow ? 0.62 : 0.78, "S2"],
  ];
  const [s1, s2] = [lines[0][0], lines[1][0]];
  const fs = narrow ? { fontSize: 11 } : undefined;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label="Schematic of one lap: the fit uses the lap's start and finish anchors only; the official S1 and S2 timing messages are masked; the duration from S1 to S2 is withheld and scored."
    >
      <text className={m.colHead} x={L} y={14}>
        Schematic, not to scale
      </text>
      <path className={l.ruleStrong} d={`M${X(0)} ${y}H${X(1)}`} />
      {[0, 1].map((f) => (
        <g key={f}>
          <path className={l.ruleStrong} d={`M${X(f)} ${y - 16}V${y + 16}`} />
          <circle cx={X(f)} cy={y} r={5} className={l.mark} />
          <text className={m.rowName} x={X(f)} y={y + 36} textAnchor={f ? "end" : "start"} style={fs}>
            {f ? "Finish anchor" : "Start anchor"}
          </text>
          <text className={m.rowSub} x={X(f)} y={y + 52} textAnchor={f ? "end" : "start"} style={fs}>
            used by the fit
          </text>
        </g>
      ))}
      {lines.map(([f, name]) => (
        <g key={name}>
          <path className={m.refLine} d={`M${X(f)} ${y - 22}V${y + 22}`} />
          <text className={m.rowName} x={X(f)} y={y + 38} textAnchor="middle" style={fs}>
            {name}
          </text>
          <text className={m.rowSub} x={X(f)} y={y + 54} textAnchor="middle" style={fs}>
            masked
          </text>
        </g>
      ))}
      <path className={l.rule} d={`M${X(s1)} ${y - 34}V${y - 40}H${X(s2)}V${y - 34}`} />
      <text className={m.val} x={X((s1 + s2) / 2)} y={y - 48} textAnchor="middle" style={fs}>
        {narrow ? "withheld, scored" : "S1 to S2 duration: withheld, then scored"}
      </text>
    </svg>
  );
}

const METHOD_ROWS: { m: string; what: string; role: string }[] = [
  { m: "D", what: "Method C, then a correction of the mismatch at each anchor, straight in time between them. The published configuration, frozen.", role: "Baseline" },
  { m: "K0", what: "Method C unchanged: positions projected onto the circuit reference. It uses no target-lap anchor except to seed the projection.", role: "Control and candidate" },
  { m: "K1b", what: "Method C shifted along the reference by a fitted number of metres.", role: "Candidate" },
  { m: "K1c", what: "Method C shifted in time, then D's straight-line correction.", role: "Candidate" },
  { m: "E-path, E-dist", what: "Method E with and without its path term; anchors set to 1 ms, which proved effectively soft.", role: "Comparators" },
];

function Test() {
  return (
    <section id="test" className={s.scene} aria-labelledby="test-h" data-scene="1">
      <SceneHead id="test" title="One interval the fit never sees">
        Every corner claim in this project rests on elapsed time between two points of one lap. M06 scores exactly that, against the one interval
        inside a lap that official timing measures: the S1 to S2 sector. The methods see only where the lap starts and ends.
      </SceneHead>

      <figure className={m.figure}>
        <Schematic />
        <Schematic narrow />
        <figcaption className={s.caption}>
          Schematic of the protocol, not to scale and not data. Each lap is fitted with its start and finish anchors only; every interior timing
          field is masked before the telemetry is sliced, and the official S1→S2 duration is the target. Sessions are averaged within a
          circuit, then circuits are weighted equally. A lap a method cannot fit is scored at twice D&apos;s largest error on that circuit.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap}>
          <table className={l.table}>
            <caption>The six methods scored</caption>
            <thead>
              <tr>
                <th scope="col">Method</th>
                <th scope="col">What it does</th>
                <th scope="col">Role</th>
              </tr>
            </thead>
            <tbody>
              {METHOD_ROWS.map((r) => (
                <tr key={r.m}>
                  <th scope="row">{r.m}</th>
                  <td>{r.what}</td>
                  <td>
                    <span className={l.cellNote}>{r.role}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the M06 protocol, frozen before the twelve-circuit result. A seventh variant, C translated in time, ties K0 on durations and
          serves only to test a mechanism. The sealed test lies outside M06, so no method can be adopted here.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function BenchScene({ data }: { data: M06Data }) {
  return (
    <section id="bench" className={s.scene} aria-labelledby="bench-h" data-scene="2">
      <SceneHead id="bench" title="Twelve circuits, six methods">
        The same test, run on twelve qualifying sessions from five seasons, from Baku&apos;s slow timing lines to Jeddah&apos;s fast ones. Choose
        a circuit. The drawing also shifts the start and finish anchors by a clock offset no one has measured, to show which methods depend
        on it.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Bench circuits={data.circuits} methods={METHODS} start="Suzuka" />
        <figcaption className={s.caption}>
          Calculated from the committed twelve-circuit result and offset tables: real FastF1 telemetry, one qualifying session per circuit,
          scored on the withheld official sector. Development evidence; the same sessions chose the methods compared here.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        Circuit-weighted, K0 errs by {data.weighted.K0.toFixed(1)}&nbsp;ms and frozen D by {data.weighted.D.toFixed(1)}. K0 is closer on{" "}
        {data.g2.better} of {data.circuits.length} circuits.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function FailStrip({ data, narrow }: { data: M06Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 92 : 170;
  const Rp = narrow ? 14 : 150;
  const top = 24;
  const rowH = narrow ? 24 : 26;
  const rows = [...data.circuits].sort((a, b) => a.rms.K0 - a.rms.D - (b.rms.K0 - b.rms.D));
  const H = top + rows.length * rowH + 34;
  const lo = -120;
  const hi = 20;
  const X = (ms: number) => r1(L + ((ms - lo) / (hi - lo)) * (W - L - Rp));
  const yb = top + rows.length * rowH - 6;
  const ticks = narrow ? [-100, -50, 0] : [-120, -100, -80, -60, -40, -20, 0, 20];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`K0 minus D per circuit, all laps against laps where both succeed: ${rows
        .map((c) => `${c.name} ${sgn(c.rms.K0 - c.rms.D)} and ${sgn(c.both.K0 - c.both.D)} ms, ${c.fail.D} D failures`)
        .join("; ")}.`}
    >
      {ticks.map((t, i) => (
        <g key={t}>
          <path className={t === 0 ? m.axis : s.openGrid1} d={`M${X(t)} ${top - 8}V${yb}`} />
          <text className={m.axTick} x={X(t)} y={H - 10} textAnchor="middle">
            {t > 0 ? "+" : t < 0 ? "−" : ""}
            {Math.abs(t)}
            {i === ticks.length - 1 ? " ms" : ""}
          </text>
        </g>
      ))}
      <text className={m.bandLbl} x={X(0) + 5} y={top - 12}>
        K0 worse
      </text>
      <text className={m.bandLbl} x={X(0) - 5} y={top - 12} textAnchor="end">
        K0 closer
      </text>
      {rows.map((c, k) => {
        const y = top + k * rowH + rowH / 2 - 4;
        const all = c.rms.K0 - c.rms.D;
        const both = c.both.K0 - c.both.D;
        return (
          <g key={c.key}>
            <text className={m.rowName} x={0} y={y + 4} style={narrow ? { fontSize: 11.5 } : undefined}>
              {c.name}
            </text>
            <path className={l.rule} d={`M${X(Math.min(all, both))} ${y}H${X(Math.max(all, both))}`} opacity={0.35} />
            <circle cx={X(both)} cy={y} r={4} className={l.markHollow} />
            <circle cx={X(all)} cy={y} r={4} className={l.mark} />
            {!narrow ? (
              <text className={c.fail.D ? m.rowName : m.rowSub} x={W - Rp + 14} y={y + 4} style={{ fontSize: 12 }}>
                {c.fail.D ? `${c.fail.D} D ${c.fail.D === 1 ? "failure" : "failures"}` : "none failed"}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Failures({ data }: { data: M06Data }) {
  const totalFail = data.circuits.reduce((p, c) => p + c.fail.D, 0);
  const failedCircuits = data.circuits.filter((c) => c.fail.D > 0).length;
  const lv = data.circuits.find((c) => c.key === "Las Vegas")!;
  const pt = data.circuits.find((c) => c.key === "Portimão")!;
  const baku = data.circuits.find((c) => c.key === "Baku")!;
  const bo = baku.offsets.find((o) => o.delta === RECORD.bakuOffset)!;
  return (
    <section id="failures" className={s.scene} aria-labelledby="failures-h" data-scene="3">
      <SceneHead id="failures" title="Where the better score comes from">
        D corrects the clock at each anchor, so it needs telemetry around the lap&apos;s start and finish. Where frozen car-feed frames are
        removed there, D cannot fit the lap at all, and the penalty rule scores it heavily.
      </SceneHead>

      <figure className={m.figure}>
        <FailStrip data={data} />
        <FailStrip data={data} narrow />
        <figcaption className={s.caption}>
          K0 minus D per circuit, ms: filled marks on every scored lap with failures penalised, hollow marks on the laps where both methods
          succeed, unpenalised. Negative means K0 is closer to the official duration. From the committed result tables; development
          evidence, one session per circuit.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          D failed on {totalFail} laps across {failedCircuits} circuits, {lv.fail.D} of them at Las Vegas, where {fmt.n(RECORD.lasVegasRemoved)}{" "}
          car samples were removed as frozen frames. On all laps K0 is {fmt.n(Math.abs(data.g2.diff), 1)}&nbsp;ms closer, circuit-weighted,
          with an interval of {sgn(data.g2.lo)} to {sgn(data.g2.hi)}&nbsp;ms. Where both methods succeed the difference shrinks to{" "}
          {sgn(data.both.diff)}&nbsp;ms [{sgn(RECORD.bothSucceed.lo)}, {sgn(RECORD.bothSucceed.hi)}], still in K0&apos;s favour on{" "}
          {data.both.better} of {data.circuits.length} circuits. D also depends on how the lap boundary is derived: without FastF1&apos;s
          interior sector messages, its error at {pt.name} rises by {fmt.n(pt.lineOnlyD, 0)}&nbsp;ms, while K0&apos;s own errors do not move.
          At Baku, an anchor-clock offset of {fmt.n(RECORD.bakuOffset)}&nbsp;ms brings K0&apos;s margin over D down to{" "}
          {fmt.n(bo.rms.D! - bo.rms.K0!, 1)}&nbsp;ms, under the {RECORD.adoptMarginMs}&nbsp;ms adoption margin.
        </p>
        <p className={s.pull} data-reveal>
          Most of the margin is D failing, not K0 being closer.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

function Coverage({ data, narrow }: { data: M06Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 92 : 170;
  const Rp = narrow ? 14 : 150;
  const top = 26;
  const rowH = narrow ? 24 : 26;
  const rows = [...data.circuits].sort((a, b) => a.band.cov - b.band.cov);
  const H = top + rows.length * rowH + 34;
  const lo = 0.85;
  const hi = 1.0;
  const X = (v: number) => r1(L + ((v - lo) / (hi - lo)) * (W - L - Rp));
  const yb = top + rows.length * rowH - 6;
  const [t0, t1] = RECORD.band.target;
  const ticks = narrow ? [0.85, 0.9, 0.95, 1.0] : [0.85, 0.875, 0.9, 0.925, 0.95, 0.975, 1.0];
  const out = (v: number) => v < t0 || v > t1 + 1e-9;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Share of laps inside K0's band per circuit, speed-only and constant bands: ${rows
        .map((c) => `${c.name} ${c.band.cov.toFixed(3)} and ${c.band.covConst.toFixed(3)}`)
        .join("; ")}. Target 0.90 to 0.98.`}
    >
      <rect className={l.band} x={X(t0)} y={top - 8} width={X(t1) - X(t0)} height={yb - top + 8} />
      <text className={m.bandLbl} x={X(t0) + 4} y={top - 12}>
        target 0.90 to 0.98
      </text>
      {ticks.map((t) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 8}V${yb}`} />
          <text className={m.axTick} x={X(t)} y={H - 10} textAnchor="middle">
            {t.toFixed(t === 0.875 || t === 0.925 || t === 0.975 ? 3 : 2)}
          </text>
        </g>
      ))}
      {rows.map((c, k) => {
        const y = top + k * rowH + rowH / 2 - 4;
        const miss = out(Number(c.band.cov.toFixed(3)));
        return (
          <g key={c.key}>
            <text className={miss ? m.rowName : m.rowSub} x={0} y={y + 4} style={narrow ? { fontSize: 11.5 } : undefined}>
              {c.name}
            </text>
            <rect x={X(c.band.covConst) - 3.6} y={y - 3.6} width={7.2} height={7.2} className={l.markHollow} />
            <circle cx={X(c.band.cov)} cy={y} r={4} className={l.mark} />
            {!narrow ? (
              <text className={miss ? m.rowName : m.rowSub} x={W - Rp + 14} y={y + 4} style={{ fontSize: 12 }}>
                {c.band.cov.toFixed(3)}
                {miss ? (c.band.cov > t1 ? ", too wide" : ", too narrow") : ""}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Bands({ data }: { data: M06Data }) {
  const [t0, t1] = RECORD.band.target;
  const covs = data.circuits.map((c) => Number(c.band.cov.toFixed(3)));
  const wide = covs.filter((v) => v > t1 + 1e-9).length;
  const narrow = covs.filter((v) => v < t0).length;
  return (
    <section id="bands" className={s.scene} aria-labelledby="bands-h" data-scene="4">
      <SceneHead id="bands" title="An uncertainty band, right on average">
        A time estimate needs an error bar. M06 fits one whose width grows as the car slows through a timing line, where a metre of station
        error costs more time, and tests it on each circuit with that circuit held out.
      </SceneHead>

      <figure className={m.figure}>
        <Coverage data={data} />
        <Coverage data={data} narrow />
        <figcaption className={s.caption}>
          Share of each circuit&apos;s laps whose withheld K0 error falls inside the band, nested leave-one-circuit-out: speed-only band
          (filled) and a constant band (hollow squares). The shaded range, 0.90 to 0.98, is the pre-registered target. From the committed
          band table; development evidence.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          Averaged over circuits, the speed-only band covers {data.band.cov.toFixed(3)} of laps, against {data.band.covConst.toFixed(3)} for
          a constant band, and it is sharper: interval score {fmt.n(data.band.is, 0)} against {fmt.n(data.band.isConst, 0)}. Circuit by
          circuit it is not calibrated: {data.band.outside} of {data.circuits.length} fall outside the target, {wide} too wide and {narrow}{" "}
          too narrow. Its time term fits to zero on every fold, leaving a station error of {RECORD.band.sigmaM[0].toFixed(2)} to{" "}
          {RECORD.band.sigmaM[1].toFixed(2)}&nbsp;m.
        </p>
        <p className={s.pull} data-reveal>
          An error bar right on average can still be wrong for the circuit you are looking at.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

/** δt = A / v for a 1 m station error: arithmetic on the speed axis, not data. */
function Scenario({ narrow }: { narrow?: boolean }) {
  const W = narrow ? 360 : 1000;
  const L = narrow ? 40 : 60;
  const Rp = narrow ? 14 : 200;
  const top = 22;
  const H = narrow ? 250 : 260;
  const y0 = H - 40;
  const X = (kmh: number) => r1(L + ((kmh - 50) / 250) * (W - L - Rp));
  const Y = (ms: number) => r1(y0 - (ms / 80) * (y0 - top));
  const t = (kmh: number) => (RECORD.scenario.metres / (kmh / 3.6)) * 1000;
  const d = Array.from({ length: 51 }, (_, i) => 50 + i * 5)
    .map((v, i) => `${i ? "L" : "M"}${X(v)} ${Y(t(v))}`)
    .join("");
  const ax = RECORD.scenario.kmh;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Arithmetic, not a measurement: the time error from a 1 m station error is 1 m divided by speed, ${RECORD.scenario.ms} ms at ${ax} km/h and 12 ms at 300 km/h. B50 level ${RECORD.b50} ms.`}
    >
      <text className={m.colHead} x={0} y={12}>
        Time error from 1 m, ms
      </text>
      {[0, 20, 40, 60, 80].map((v) => (
        <g key={v}>
          <path className={v === 0 ? m.axis : s.openGrid1} d={`M${L} ${Y(v)}H${W - Rp}`} />
          <text className={m.axTick} x={L - 6} y={Y(v) + 4} textAnchor="end">
            {v}
          </text>
        </g>
      ))}
      {(narrow ? [50, 150, 250] : [50, 100, 150, 200, 250, 300]).map((v, i, a) => (
        <text key={v} className={m.axTick} x={X(v)} y={H - 12} textAnchor="middle">
          {v}
          {i === a.length - 1 ? " km/h" : ""}
        </text>
      ))}
      <path className={m.refLine} d={`M${L} ${Y(RECORD.b50)}H${W - Rp}`} />
      <text className={m.bandLbl} x={W - Rp - 4} y={Y(RECORD.b50) - 6} textAnchor="end">
        B50 {RECORD.b50} ms
      </text>
      <path className={l.trace} d={d} />
      <circle cx={X(ax)} cy={Y(t(ax))} r={4.4} className={l.mark} />
      <text className={m.val} x={X(ax) + 10} y={Y(t(ax)) + 4}>
        {fmt.n(t(ax), 0)} ms at {ax} km/h
      </text>
      {!narrow ? (
        <text className={m.rowSub} x={W - Rp + 14} y={Y(40)}>
          <tspan x={W - Rp + 14}>Arithmetic on the</tspan>
          <tspan x={W - Rp + 14} dy={15}>speed axis, not a</tspan>
          <tspan x={W - Rp + 14} dy={15}>measurement</tspan>
        </text>
      ) : null}
    </svg>
  );
}

function Limits({ data }: { data: M06Data }) {
  return (
    <section id="limits" className={s.scene} aria-labelledby="limits-h" data-scene="5">
      <SceneHead id="limits" title="What a sector total cannot vouch for">
        A sector duration is the difference of two line crossings. A station error that is zero at both lines and peaks at an apex leaves the
        sector exact and the corner wrong, and every checkpoint test is blind to it.
      </SceneHead>

      <figure className={m.figure}>
        <Scenario />
        <Scenario narrow />
        <figcaption className={s.caption}>
          A conditional scenario, not a measurement: the time error a 1&nbsp;m station error would cause at a given speed, about{" "}
          {RECORD.scenario.ms}&nbsp;ms at a {RECORD.scenario.kmh}&nbsp;km/h apex. No M06 data bound the size of such an error, so no
          corner-level claim follows from the sector results.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The test itself has an open question. FastF1 derives each lap&apos;s start and finish partly from interior timing messages, before
          the fields are masked. A pre-registered counterfactual, moving every lap&apos;s S1 crossing by ±{RECORD.lcShiftMs}&nbsp;ms in the raw
          stream, left the predictors unchanged on all {data.lcSessions} sessions. An independent review then found a pathway that test cannot
          see: if the provider&apos;s sector labels are themselves wrong, the derived boundary and the scored label can move together. Under the
          pre-registered rule, validation stayed blocked and the reserved circuits were never opened. Under the project&apos;s publication
          policy, corner and zone time allocations are <strong>Unavailable</strong> and are not shown.
        </p>
        <p className={s.pull} data-reveal>
          Accurate sector totals say nothing about any one corner.
        </p>
      </div>

      <Originals
        slug="m06"
        figures={FIGURES}
        note="Original M06 research figures, unaltered, twelve-circuit figures first and the first two-circuit stage after them. Each opens at full resolution. Figure M06-11, which prints a model section-time difference between two drivers, remains in the research record and is not shown here."
      />
    </section>
  );
}

/* ------------------------------------------------------------ scene 07 */

function ledger(data: M06Data): LedgerColumn[] {
  const k0 = data.circuits.map((c) => c.rms.K0);
  return [
    {
      head: "Supported, development evidence",
      items: [
        [`K0 reproduces withheld sector durations more closely than frozen D: ${data.weighted.K0.toFixed(1)} against ${data.weighted.D.toFixed(1)} ms, circuit-weighted.`, "M06 7.1"],
        [`On laps where both succeed, K0 is still closer: ${sgn(RECORD.bothSucceed.diff)} ms [${sgn(RECORD.bothSucceed.lo)}, ${sgn(RECORD.bothSucceed.hi)}].`, "M06 7.1"],
        ["D fails where frozen-frame removal leaves an anchor outside the car data, and moves with the lap-boundary derivation.", "M06 8.2, 8.3"],
        ["A speed-only band is calibrated on average across circuits.", "M06 8.1"],
      ],
    },
    {
      head: "Not supported",
      items: [
        ["That K0's advantage survives any plausible anchor-clock offset: at Baku it does not.", "M06 16"],
        ["Any corner-level timing accuracy or resolving power.", "M06 8.4, 8.5"],
        ["A physical cause of the lap-level error, or of D's offset sensitivity.", "M06 16"],
        ["That any leakage could only favour D: the claim was withdrawn.", "M06 8.8"],
      ],
    },
    {
      head: "Open limits",
      items: [
        ["R0: a provider label-error pathway is untested, so validation was never run.", "M06 8.8"],
        [`Per-circuit calibration: the band misses its target on ${data.band.outside} of ${data.circuits.length} circuits.`, "M06 8.1"],
        [`The B50 level is not reached: K0 errs by ${Math.min(...k0).toFixed(1)} to ${Math.max(...k0).toFixed(1)} ms per circuit, against ${RECORD.b50}.`, "M06 15"],
        ["One session per circuit, and no method adopted: the sealed test lies outside M06.", "M06 1"],
      ],
    },
  ];
}

function Interpretation({ data }: { data: M06Data }) {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="6">
      <SceneHead id="interpretation" title="What twelve circuits establish, and what stays open">
        M06 measures registration error where official timing can check it, across twelve circuits, and shows which method holds up and why.
        It does not validate any method, and it says nothing about time inside a corner.
      </SceneHead>
      <Ledger columns={ledger(data)} />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M06Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m06"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m06" art={plateArt} />}
      mark={<ApexMarkInk id="m06c-mark" className={s.wordmark} />}
    >
      <Opening data={data} />
      <Test />
      <BenchScene data={data} />
      <Failures data={data} />
      <Bands data={data} />
      <Limits data={data} />
      <Interpretation data={data} />
      <NextScene
        index={7}
        slug="m06"
        lead="With registration error measured and bounded, the next chapter builds one backend that runs the whole chain, from the official classification to corner observations, for any supported session. Its question:"
        question="Can one backend combine official battles with full corner analysis across seasons?"
        href="/research/m07"
        linkLabel="M07, integrated backend research"
        data={
          <>
            Twelve qualifying sessions, 2020 to 2026, one per circuit: FastF1 3.9.2 car, position and timing data, {fmt.n(RECORD.laps)} scored
            laps. The chapter reads the committed twelve-circuit M06 result tables unchanged.
          </>
        }
        status={<>Real telemetry, development evidence only; validation blocked, R0 not resolved. No corner-level claim. Zone time allocation Unavailable, not shown.</>}
      />
    </ChapterShell>
  );
}
