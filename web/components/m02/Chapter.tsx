/**
 * The M02 research chapter (/research/m02): eight scenes, rendered on the
 * server and drawn with the M01 chapter's system (components/m01). Only the
 * two instruments (scenes 03 and 05) and the motion shell are client
 * components.
 *
 * Sources, each tagged where it appears:
 *   - the M01 two-lap extract (scenes 01 and 03): real FastF1 telemetry;
 *   - the committed M02b result tables, read and checked by facts.ts
 *     (scenes 04 to 06): calculated errors, real or SYNTHETIC as labelled;
 *   - values recorded in the M02 research record (model.ts RECORD).
 * No corner or zone time allocation is drawn or printed (publication policy
 * v2.0: Unavailable). The method sheets of scene 04 are an explanatory
 * arrangement; every mark on them is one synthetic lap's recorded error.
 */
import Link from "next/link";
import Image from "next/image";
import type { ReactNode } from "react";
import { ApexMarkInk } from "@/components/research-lab/ApexMarkInk";
import { COLOUR, type LapRecord, type M01Data } from "@/components/m01/facts";
import { ChapterShell } from "@/components/m01/ChapterShell";
import s from "@/components/m01/chapter.module.css";
import { METHODS, METHOD_CODES, RECORD, fmt, type M02Data, type Method } from "./model";
import { ErrorScale } from "./ErrorScale";
import { HeldOut } from "./HeldOut";
import m from "./m02.module.css";

const r1 = (v: number) => Math.round(v * 10) / 10;
const MS_PER_M = (kmh: number) => 3600 / kmh;

/** The full M02 research record. The repository is private for now; the link works once it is public. */
const M02_RECORD = "https://github.com/seanthengineer/project-apex/blob/main/research/m02/README.md";

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "rulers", label: "Six rulers" },
  { id: "cost", label: "Metres into time" },
  { id: "methods", label: "Seven methods" },
  { id: "timing", label: "Withheld lines" },
  { id: "transfer", label: "Synthetic to real" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M03" },
] as const;

/**
 * The published figures shown. Two further M02 figures
 * (m02a_alignment_diagnostics.png, m02b_suzuka_development.png) draw a VER-NOR
 * time difference along the lap, a corner and zone time allocation that
 * publication policy v2.0 does not show; they remain in the research record.
 */
export const FIGURES = [
  { file: "m02a1_openf1_diagnostics.png", w: 2384, h: 754, title: "M02a.1: OpenF1 against FastF1, sources and lap boundaries" },
  { file: "m02b_synthetic_study.png", w: 2533, h: 712, title: "M02b: synthetic known-answer study" },
  { file: "m02b_suzuka_evidence.png", w: 2683, h: 1496, title: "M02b: Suzuka held-out errors, sensitivity and calibration" },
] as const;

function Kind({ children }: { children: ReactNode }) {
  return <span className={s.kind}>{children}</span>;
}

function Mark({ driver, x, y, r }: { driver: "VER" | "NOR"; x: number; y: number; r: number }) {
  return driver === "VER" ? (
    <circle cx={r1(x)} cy={r1(y)} r={r} fill={COLOUR.VER} />
  ) : (
    <rect x={r1(x - r * 0.9)} y={r1(y - r * 0.9)} width={r * 1.8} height={r * 1.8} fill={COLOUR.NOR} />
  );
}

/* ------------------------------------------------------------ scene 01 */

const OY0 = 8;
const OY1 = 52;
const oy = (ms: number, H: number) => H - ((ms - OY0) / (OY1 - OY0)) * H;

function msPath(lap: LapRecord, W: number, H: number) {
  return lap.car.distance
    .map((d, i) => `${i ? "L" : "M"}${r1((d / 5800) * W)} ${r1(oy(MS_PER_M(lap.car.speed[i]), H))}`)
    .join("");
}

function Opening({ m01, data }: { m01: M01Data; data: M02Data }) {
  const [ver, nor] = m01.laps;
  const speeds = [...ver.car.speed, ...nor.car.speed];
  const lo = MS_PER_M(Math.max(...speeds));
  const hi = MS_PER_M(Math.min(...speeds));
  const e = data.eligibility;
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m02-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m02-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M02</span> <span className={s.titleText}>Spatial and timing alignment</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the M02 chapter</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Session</dt>
            <dd>
              2025 Japanese Grand Prix qualifying
              <span className={s.factSub}>Suzuka Circuit. Development data, not independent validation</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Laps</dt>
            <dd>
              <span className={s.factValue}>{e.eligible}</span>
              <span className={s.factSub}>
                of {e.rows} lap rows met the alignment rules: {e.drivers} drivers, {e.teams} teams <Kind>Calculated</Kind>
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Test</dt>
            <dd>
              <span className={s.factValue}>{data.events.length}</span>
              <span className={s.factSub}>
                withheld sector-line crossings, each predicted by {METHOD_CODES.length} methods <Kind>Official timing</Kind>
              </span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Validation gate</dt>
            <dd>
              <span className={s.factValue}>Not met</span>
              <span className={s.factSub}>No validation session has been downloaded; every real-data result here is development evidence</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          {[10, 20, 30, 40].map((v) => (
            <span key={v} className={s.openAxis} style={{ top: `${r1((oy(v, 170) / 170) * 100)}%` }} aria-hidden="true">
              {v}
              {v === 40 ? " ms per metre" : ""}
            </span>
          ))}
          <svg viewBox="0 0 1200 170" aria-hidden="true" focusable="false">
            {[10, 20, 30, 40].map((v) => (
              <path key={v} className={s.openGrid1} d={`M0 ${r1(oy(v, 170))}H1200`} />
            ))}
            {[nor, ver].map((lap) => (
              <path key={lap.driver} className={s.openTrace} d={msPath(lap, 1200, 170)} stroke={COLOUR[lap.driver]} strokeWidth={0.9} />
            ))}
            {[nor, ver].map((lap) => (
              <g key={`m${lap.driver}`}>
                {lap.car.distance.map((d, i) => (
                  <Mark key={i} driver={lap.driver} x={(d / 5800) * 1200} y={oy(MS_PER_M(lap.car.speed[i]), 170)} r={lap.driver === "VER" ? 1.6 : 1.5} />
                ))}
              </g>
            ))}
          </svg>
        </div>
        <figcaption className={s.caption}>
          Milliseconds per metre, 3,600&nbsp;/&nbsp;v with v in km/h, for every measured speed sample of VER lap 16
          (blue circles) and NOR lap 14 (orange squares), each against its own estimated distance, 0 to
          5.8&nbsp;km, as in M01. A lap placed one metre wrong is read {fmt.n(lo)} to {fmt.n(hi)}&nbsp;ms wrong,
          depending on where. Calculated from real FastF1 telemetry; exploratory, not independently validated.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function RulerPlot({ narrow }: { narrow?: boolean }) {
  const rows = RECORD.distanceEstimates;
  const W = narrow ? 520 : 1000;
  const fs = narrow ? 1.35 : 1;
  const L = narrow ? 10 : 300;
  const R = narrow ? 14 : 150;
  const d0 = 5735;
  const d1 = 5815;
  const X = (d: number) => r1(L + ((d - d0) / (d1 - d0)) * (W - L - R));
  const rowH = (narrow ? 46 : 34) * (narrow ? 1.2 : 1);
  const top = 34 * fs;
  const Y = (k: number) => r1(top + k * rowH + (narrow ? rowH * 0.62 : rowH / 2));
  const bottom = top + rows.length * rowH;
  const H = r1(bottom + 44 * fs);
  const f = (px: number) => ({ fontSize: px * fs });
  const ticks = narrow ? [5740, 5770, 5800] : [5740, 5750, 5760, 5770, 5780, 5790, 5800, 5810];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Six estimates of the driven distance of each lap, in metres: ${rows
        .map((r) => `${r.label}, VER ${fmt.n(r.VER, 1)}, NOR ${fmt.n(r.NOR, 1)}`)
        .join("; ")}. Reference line ${fmt.n(RECORD.referenceLineM, 1)}; published circuit length ${fmt.n(RECORD.publishedM)}.`}
    >
      {[
        { d: RECORD.referenceLineM, t: narrow ? "reference line" : `M02a reference line, ${fmt.n(RECORD.referenceLineM, 1)} m`, a: "end" as const },
        { d: RECORD.publishedM, t: narrow ? "published" : `published, ${fmt.n(RECORD.publishedM)} m`, a: "end" as const },
      ].map((ref) => (
        <g key={ref.d}>
          <path className={m.refLine} d={`M${X(ref.d)} ${r1(top - 10 * fs)}V${r1(bottom)}`} />
          <text className={m.refLbl} style={f(11.5)} x={X(ref.d) - 4} y={r1(top - 14 * fs)} textAnchor={ref.a}>
            {ref.t}
          </text>
        </g>
      ))}
      {rows.map((r, k) => {
        const y = Y(k);
        return (
          <g key={r.label}>
            <path className={m.hair} d={`M${narrow ? L : L - 8} ${y}H${W - R}`} />
            {narrow ? (
              <>
                <text className={m.lbl} style={f(12.5)} x={L} y={r1(y - 12 * fs)}>
                  {r.label}
                </text>
                <text className={m.val} style={f(12)} x={W - R} y={r1(y - 12 * fs)} textAnchor="end">
                  {fmt.n(r.VER, 1)} / {fmt.n(r.NOR, 1)}
                </text>
              </>
            ) : (
              <>
                <text className={m.lbl} x={0} y={y - 2}>
                  {r.label}
                </text>
                <text className={`${m.lbl} ${m.lblSoft}`} style={{ fontSize: 11 }} x={0} y={y + 12}>
                  {r.how}
                </text>
              </>
            )}
            <path className={m.axis} d={`M${X(Math.min(r.VER, r.NOR))} ${y}H${X(Math.max(r.VER, r.NOR))}`} />
            <Mark driver="NOR" x={X(r.NOR)} y={y} r={narrow ? 5 : 4.2} />
            <Mark driver="VER" x={X(r.VER)} y={y} r={narrow ? 5 : 4.4} />
            {narrow ? null : (
              <text className={m.val} x={W - R + 14} y={y + 4}>
                {fmt.n(r.VER, 1)} / {fmt.n(r.NOR, 1)}
              </text>
            )}
          </g>
        );
      })}
      {narrow ? null : (
        <text className={`${m.lbl} ${m.lblSoft}`} style={{ fontSize: 11 }} x={W - R + 14} y={r1(top - 14)}>
          VER / NOR, m
        </text>
      )}
      <path className={m.axis} d={`M${L} ${r1(bottom + 6)}H${W - R}`} />
      {ticks.map((t) => (
        <g key={t}>
          <path className={m.axis} d={`M${X(t)} ${r1(bottom + 6)}v5`} />
          <text className={m.axTick} style={f(11.5)} x={X(t)} y={r1(bottom + 24 * fs)} textAnchor="middle">
            {fmt.n(t)}
          </text>
        </g>
      ))}
    </svg>
  );
}

function Rulers() {
  const rows = RECORD.distanceEstimates;
  const spread = (k: "VER" | "NOR") => Math.max(...rows.map((r) => r[k])) - Math.min(...rows.map((r) => r[k]));
  return (
    <section id="rulers" className={s.scene} aria-labelledby="rulers-h" data-scene="1">
      <div className={s.sceneHead}>
        <h2 id="rulers-h" className={s.h2} data-reveal>
          One lap, six rulers
        </h2>
        <p className={s.lede} data-reveal>
          M01 found that each lap carries its own ruler. M02 began by measuring the same two laps six
          ways, from the car&apos;s speed and from its reported positions. The estimates of one lap spread
          over {fmt.n(spread("VER"), 1)}&nbsp;m for VER and {fmt.n(spread("NOR"), 1)}&nbsp;m for NOR.
        </p>
      </div>

      <figure className={m.figure}>
        <RulerPlot />
        <RulerPlot narrow />
        <figcaption className={s.caption}>
          Metres. Six estimates of the driven distance of VER lap 16 (circles) and NOR lap 14 (squares), from the
          M02a report, section 1.3. Calculated from real FastF1 car and position telemetry. The reference line is
          a smoothed path through 20 drivers&apos; fastest laps; the published length is an external figure. The
          position scale is not independently verified, so none of these is a measured length.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The position feed looked like a way out: a separate measurement, on one map for every car. But every
          driver&apos;s fastest lap lies within a median of {fmt.n(RECORD.lateralMedianM[0], 2)} to{" "}
          {fmt.n(RECORD.lateralMedianM[1], 2)}&nbsp;m of Verstappen&apos;s raw path, on a track 12 to 15&nbsp;m wide. The
          coordinates appear already constrained to a common track model: they give a position along the track,
          not a racing line. Their timestamps also scatter by about {fmt.n(RECORD.jitterM, 1)}&nbsp;m along the track,
          roughly {RECORD.jitterMs}&nbsp;ms.
        </p>
        <p className={s.pull} data-reveal>
          Integrated from each car&apos;s own speed, the two laps end 12.5&nbsp;m apart on paths that coincide to
          centimetres: an end-of-lap error of {fmt.n(RECORD.methodAEndS, 3)}&nbsp;s against the official{" "}
          {fmt.n(RECORD.officialGapS, 3)}&nbsp;s.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function Cost({ m01 }: { m01: M01Data }) {
  const laps = m01.laps.map((l) => ({
    driver: l.driver,
    lap: l.lap,
    colour: COLOUR[l.driver],
    distance: l.car.distance,
    speed: l.car.speed,
  })) as Parameters<typeof ErrorScale>[0]["laps"];
  const speeds = m01.laps.flatMap((l) => l.car.speed);
  const vMin = Math.min(...speeds);
  const vMax = Math.max(...speeds);
  const quarter = (RECORD.officialGapS * 1000) / MS_PER_M(vMin);
  return (
    <section id="cost" className={s.scene} aria-labelledby="cost-h" data-scene="2">
      <div className={s.sceneHead}>
        <h2 id="cost-h" className={s.h2} data-reveal>
          A metre of error, in milliseconds
        </h2>
        <p className={s.lede} data-reveal>
          Registration error is measured in metres; a lap comparison is read in milliseconds. The exchange rate
          is the car&apos;s speed. A position δσ metres wrong is read δσ&nbsp;/&nbsp;v seconds wrong, so the same error
          costs {fmt.n(vMax / vMin, 1)} times as much at {vMin}&nbsp;km/h as at {vMax}&nbsp;km/h. Choose an error and
          follow it around both laps.
        </p>
      </div>

      <figure className={s.instrumentFigure}>
        <ErrorScale laps={laps} />
        <figcaption className={s.caption}>
          Calculated from the real FastF1 speed samples of VER lap 16 and NOR lap 14: δt&nbsp;=&nbsp;δσ&nbsp;×&nbsp;3,600&nbsp;/&nbsp;v.
          δσ is chosen by the reader; the default is the along-track scatter of the position samples measured in
          M02a. The arithmetic of the M02b report, sections 2.5 and 8.9. Not a measured error of either lap.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        At the lap&apos;s slowest point, {fmt.n(quarter, 2)}&nbsp;m is 12&nbsp;ms: the whole official gap between these two
        laps.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

const SW = 640;
const SH = 116;
const P = (u: number, v: number) => [r1(4 + 586 * u + 46 * v), r1(110 - 100 * v)] as const;
const plane = () => [P(0, 0), P(1, 0), P(1, 1), P(0, 1)].map((p) => p.join(",")).join(" ");

const LOG0 = Math.log10(2);
const LOG1 = Math.log10(1000);
const U = (ms: number) => 0.05 + (0.9 * (Math.log10(ms) - LOG0)) / (LOG1 - LOG0);

/** What each method leaves open, from the M02b report (sections 2, 5 and 9) and M02a. */
const LEAVES: Record<Method, string> = {
  A: "Any shared reference. Each lap's own speed drifts from lap start; on the simulator it placed the S2 line 207 ms early on average.",
  B: "Where along the lap the error sits. Rescaling corrects the total length only.",
  C: "Official timing. The projected stations keep the telemetry clock and the position timestamps' jitter.",
  D: "Anything between timing lines: its clock correction is a straight line from one line to the next.",
  "E-time": "Slow corners. Smoothed per second, the correction can change a lot per metre at low speed.",
  "E-dist": "A driven line away from the reference, which changes path length most in tight corners.",
  "E-path": "Confirmation on real laps. Its path term rests on an offset n, a nuisance estimate never reported as a racing line.",
};

function Methods({ data }: { data: M02Data }) {
  const ticks = [10, 100, 1000];
  return (
    <section id="methods" className={s.scene} aria-labelledby="methods-h" data-scene="3">
      <div className={s.sceneHead}>
        <h2 id="methods-h" className={s.h2} data-reveal>
          Seven ways to place a lap
        </h2>
        <p className={s.lede} data-reveal>
          M02b built Method E, which combines the speed trace, the position samples projected onto a shared
          reference line and the official timing lines into one estimate of where the car was, with an
          uncertainty. It was tested beside six alternatives, first on a simulator, where the truth is known. Each
          sheet is one method; the marks on it are its errors on 24 simulated laps.
        </p>
      </div>

      <figure className={s.exploded}>
        <ol className={s.sheets} data-explode>
          {METHODS.map((meth) => {
            const mean = data.syntheticMean[meth.code];
            const [mx0, my0] = P(U(mean), 0.1);
            const [mx1, my1] = P(U(mean), 0.92);
            return (
              <li key={meth.code} className={s.sheetRow} data-sheet>
                <svg
                  className={s.sheet}
                  viewBox={`0 0 ${SW} ${SH}`}
                  role="img"
                  aria-label={`${meth.code}: synthetic per-lap RMS error of 24 laps, mean ${fmt.n(mean, 1)} milliseconds, logarithmic scale`}
                >
                  <polygon className={s.sheetPlane} points={plane()} />
                  {ticks.map((t) => {
                    const [ax, ay] = P(U(t), 0.04);
                    const [bx, by] = P(U(t), 0.96);
                    return (
                      <g key={t}>
                        <path className={m.sheetAxis} d={`M${ax} ${ay}L${bx} ${by}`} />
                        <text className={m.sheetTick} x={ax + 3} y={ay - 3}>
                          {fmt.n(t)}
                          {t === 1000 ? " ms" : ""}
                        </text>
                      </g>
                    );
                  })}
                  {data.synthetic.map((lap, k) => {
                    const [x, y] = P(U(lap.rms[meth.code]), 0.2 + (0.62 * k) / (data.synthetic.length - 1));
                    return <circle key={lap.lap} className={m.sheetDot} cx={x} cy={y} r={2.3} />;
                  })}
                  <path className={m.sheetMean} d={`M${mx0} ${my0}L${mx1} ${my1}`} />
                  <text className={m.sheetMeanLbl} x={mx1 + 5} y={my1 + 9}>
                    {fmt.n(mean, mean < 10 ? 1 : 0)} ms
                  </text>
                </svg>
                <span className={s.leader} aria-hidden="true" data-leader />
                <div className={s.note} data-note>
                  <p className={s.noteName}>
                    <span className={m.noteCode}>{meth.code}</span> {meth.name}
                  </p>
                  <p className={s.noteUnit}>Synthetic, mean per-lap RMS {fmt.n(mean, mean < 10 ? 1 : 0)} ms</p>
                  <p className={s.noteDoes}>{meth.adds}</p>
                  <p className={s.noteNot}>
                    <span>Leaves open:</span> {LEAVES[meth.code]}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
        <figcaption className={s.caption}>
          SYNTHETIC, not real telemetry. Per-lap RMS error of each method against the known truth, ms, on a
          logarithmic scale: one mark per simulated lap (stacked by lap number; the vertical position carries no
          value), the line at the mean. The simulator models irregular sampling, position-timestamp jitter,
          quantisation, a speed-scale error, feed lag and a driven line 0 to 3&nbsp;m off the reference. It assumes
          the official timing events are exact on the telemetry clock. M02b report, section 5.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        On the simulator the full model was the most accurate, and its stated uncertainty held:{" "}
        {fmt.pct(RECORD.syntheticCoverage.within1)} of held-out errors within one predicted SD,{" "}
        {fmt.pct(RECORD.syntheticCoverage.within2)} within two.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

function Timing({ data }: { data: M02Data }) {
  return (
    <section id="timing" className={s.scene} aria-labelledby="timing-h" data-scene="4">
      <div className={s.sceneHead}>
        <h2 id="timing-h" className={s.h2} data-reveal>
          Tested where the answer is official
        </h2>
        <p className={s.lede} data-reveal>
          Real telemetry has no known truth between timing lines, but each lap crosses two sector lines at an
          officially timed moment. The study fitted every eligible Suzuka lap with one of those lines withheld,
          predicted when the car crossed it, and compared the prediction with the official time: 200 tests, the
          seven methods on the same crossings.
        </p>
      </div>

      <figure className={s.instrumentFigure}>
        <HeldOut events={data.events} />
        <figcaption className={s.caption}>
          Calculated from the committed M02b result table: {data.eligibility.eligible} eligible laps of 2025 Japanese
          Grand Prix qualifying, real FastF1 telemetry and official timing, each fitted with S1 or S2 withheld; the
          reference line and line stations for each lap were built from the other nine teams&apos; laps. Errors in ms.
          Intervals are the recorded driver-cluster bootstrap 95&nbsp;% intervals of the SD. Development evidence on
          one session, with parameters selected on the same data; not independent validation.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          D, the projection with a straight-line clock correction between timing lines, was closer than the full
          model at the withheld lines, by a margin the paired, driver-clustered comparison resolves: SD difference{" "}
          {fmt.signed(RECORD.paired.sd[0], 1)}&nbsp;ms [{fmt.signed(RECORD.paired.sd[1], 1)},{" "}
          {fmt.signed(RECORD.paired.sd[2], 1)}]. E-path also placed the S2 line {fmt.n(-RECORD.ePathS2Bias[0], 1)}&nbsp;ms
          early on average [{fmt.n(RECORD.ePathS2Bias[1], 1)}, {fmt.n(RECORD.ePathS2Bias[2], 1)}], in each qualifying
          segment; D did not. Choose the Sector 2 line above to see it.
        </p>
        <p className={s.pull} data-reveal>
          That is one measure, at two lines, on one session. It says nothing about accuracy between the lines,
          where no real truth exists.
        </p>
      </div>

      <div className={s.originals}>
        <h3 className={s.h3}>The published figures</h3>
        <p className={s.originalsNote}>
          Original M02 research figures, unaltered. Each opens at full resolution. Two further figures, which draw a
          time difference between the two laps along the lap, remain in the research record and are not shown here.
        </p>
        <ul className={s.originalsList}>
          {FIGURES.map((f) => (
            <li key={f.file}>
              <a href={`/research/m02/figures/${f.file}`} className={s.original} target="_blank" rel="noopener">
                <span className={s.originalImg}>
                  <Image
                    src={`/research/m02/figures/${f.file}`}
                    alt={`${f.title}, the original research figure.`}
                    width={f.w}
                    height={f.h}
                    unoptimized
                    sizes="(max-width: 700px) 45vw, 18vw"
                  />
                </span>
                <span className={s.originalCap}>
                  {f.title}
                  <span className={s.srOnly}> (opens the full-resolution image in a new tab)</span>
                </span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

function Slope({ data, narrow }: { data: M02Data; narrow?: boolean }) {
  const W = narrow ? 350 : 520;
  const top = 58;
  const rowH = 34;
  const H = top + METHOD_CODES.length * rowH + 8;
  const xL = narrow ? 98 : 150;
  const xR = narrow ? 232 : 370;
  const left = [...METHOD_CODES].sort((a, b) => data.syntheticMean[a] - data.syntheticMean[b]);
  const real = Object.fromEntries(data.summary.map((x) => [x.code, x.sd])) as Record<Method, number>;
  const right = [...METHOD_CODES].sort((a, b) => real[a] - real[b]);
  const y = (k: number) => top + k * rowH + rowH / 2;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Rank of each method. Synthetic per-lap RMS, best first: ${left
        .map((c) => `${c} ${fmt.n(data.syntheticMean[c], 1)}`)
        .join(", ")}. Suzuka held-out SD, best first: ${right.map((c) => `${c} ${fmt.n(RECORD.heldOutSd[c][0], 1)}`).join(", ")} milliseconds.`}
    >
      <text className={m.colHead} x={xL} y={16} textAnchor="end">
        Synthetic
      </text>
      <text className={m.colSub} x={xL} y={32} textAnchor="end">
        {narrow ? "per-lap RMS, ms" : "per-lap RMS against truth, ms"}
      </text>
      <text className={m.colHead} x={xR} y={16}>
        Suzuka, real
      </text>
      <text className={m.colSub} x={xR} y={32}>
        {narrow ? "held-out SD, ms" : "SD at withheld lines, ms"}
      </text>
      {METHOD_CODES.map((c) => {
        const a = left.indexOf(c);
        const b = right.indexOf(c);
        const key = c === "D" || c === "E-path";
        const ci = `[${fmt.n(RECORD.heldOutSd[c][1], 1)}, ${fmt.n(RECORD.heldOutSd[c][2], 1)}]`;
        return (
          <g key={c}>
            <path className={key ? `${m.slope} ${m.slopeKey}` : m.slope} d={`M${xL + 8} ${y(a)}L${xR - 8} ${y(b)}`} />
            <circle className={m.slopeDot} cx={xL + 8} cy={y(a)} r={key ? 3.6 : 2.6} />
            <circle className={m.slopeDot} cx={xR - 8} cy={y(b)} r={key ? 3.6 : 2.6} />
            <text className={key ? m.rowName : m.lbl} x={xL - 4} y={y(a) + 4} textAnchor="end">
              {c} {fmt.n(data.syntheticMean[c], data.syntheticMean[c] < 10 ? 1 : 0)}
            </text>
            <text className={key ? m.rowName : m.lbl} x={xR + 4} y={y(b) + (narrow ? -1 : 4)}>
              {c} {fmt.n(RECORD.heldOutSd[c][0], 1)}
              {narrow ? null : <tspan className={m.rowSub}> {ci}</tspan>}
            </text>
            {narrow ? (
              <text className={m.rowSub} x={xR + 4} y={y(b) + 12}>
                {ci}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Coverage({ data, narrow }: { data: M02Data; narrow?: boolean }) {
  const rows = [
    { label: "Synthetic, E-path", sub: `n = ${RECORD.syntheticCoverage.n}`, w1: RECORD.syntheticCoverage.within1, w2: RECORD.syntheticCoverage.within2 },
    { label: "Suzuka, model SD only", sub: `n = ${data.coverage.modelOnly.n}`, w1: data.coverage.modelOnly.within1, w2: data.coverage.modelOnly.within2 },
    { label: "with the gap term", sub: `n = ${data.coverage.withGap.n}`, w1: data.coverage.withGap.within1, w2: data.coverage.withGap.within2 },
    ...data.coverage.soft.map((r) => ({ label: `with σε ${r.sigmaEps} ms`, sub: `n = ${r.n}, soft anchors`, w1: r.within1, w2: r.within2 })),
  ];
  const W = narrow ? 350 : 520;
  const L = narrow ? 0 : 170;
  const R = 12;
  const top = 40;
  const rowH = narrow ? 42 : 32;
  const H = top + rows.length * rowH + 30;
  const X = (p: number) => L + p * (W - L - R);
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Share of held-out errors within one and two predicted SD, against the nominal 68 and 95 percent: ${rows
        .map((r) => `${r.label}, ${fmt.pct(r.w1)} and ${fmt.pct(r.w2)}`)
        .join("; ")}.`}
    >
      <text className={m.colHead} x={0} y={16}>
        Errors inside the stated uncertainty
      </text>
      {[0.68, 0.95].map((p) => (
        <g key={p}>
          <path
            className={m.nominal}
            d={
              narrow
                ? // On phones the marks cross each bar only, clear of the row text.
                  rows.map((_, k) => `M${X(p)} ${top + k * rowH + 16}V${top + k * rowH + 38}`).join("")
                : `M${X(p)} ${top - 10}V${top + rows.length * rowH}`
            }
          />
          <text className={m.refLbl} x={X(p) - 3} y={top - 14} textAnchor="end">
            {narrow ? fmt.pct(p) : `nominal ${fmt.pct(p)}`}
          </text>
        </g>
      ))}
      {rows.map((r, k) => {
        const yy = top + k * rowH;
        const by = narrow ? yy + 18 : yy + 6;
        return (
          <g key={r.label}>
            <text className={k === 0 ? `${m.lbl} ${m.lblSoft}` : m.lbl} x={0} y={yy + 13}>
              {r.label}
              {narrow ? <tspan className={m.rowSub}> {r.sub}</tspan> : null}
            </text>
            {narrow ? (
              <text className={m.val} x={W - R} y={yy + 13} textAnchor="end">
                {fmt.pct(r.w1)} / {fmt.pct(r.w2)}
              </text>
            ) : (
              <text className={m.rowSub} x={0} y={yy + 26}>
                {r.sub}
                <tspan className={m.val}>
                  {"  "}
                  {fmt.pct(r.w1)} / {fmt.pct(r.w2)}
                </tspan>
              </text>
            )}
            <rect className={m.covBar2} x={L} y={by} width={r1(X(r.w2) - L)} height={18} />
            <rect className={m.covBar1} x={L} y={by + 4} width={r1(X(r.w1) - L)} height={10} />
          </g>
        );
      })}
      {[0, 0.5, 1].map((p) => (
        <text key={p} className={m.axTick} x={X(p)} y={H - 6} textAnchor={p === 0 ? "start" : p === 1 ? "end" : "middle"}>
          {fmt.pct(p)}
        </text>
      ))}
    </svg>
  );
}

function Transfer({ data }: { data: M02Data }) {
  return (
    <section id="transfer" className={s.scene} aria-labelledby="transfer-h" data-scene="5">
      <div className={s.sceneHead}>
        <h2 id="transfer-h" className={s.h2} data-reveal>
          A ranking that did not transfer
        </h2>
        <p className={s.lede} data-reveal>
          The best method on the simulator was not the best at real timing lines, and the uncertainty that held on
          the simulator did not hold on real laps: about four times too small.
        </p>
      </div>

      <div className={m.rankGrid}>
        <figure className={m.figure}>
          <Slope data={data} />
          <Slope data={data} narrow />
          <figcaption className={s.caption}>
            Each method&apos;s rank, best at the top. Left: SYNTHETIC per-lap RMS against the known truth (report
            section 5). Right: real held-out SD at the Suzuka timing lines with its driver-cluster 95&nbsp;% interval
            (section 6.2). Different measures on different data; only ranks are compared. The record tests one
            ordering directly, D against E-path, which the paired comparison resolves. Development evidence.
          </figcaption>
        </figure>
        <figure className={m.figure}>
          <Coverage data={data} />
          <Coverage data={data} narrow />
          <figcaption className={s.caption}>
            <span className={m.legendKey} style={{ background: "var(--ink)" }} aria-hidden="true" />
            within one predicted SD,{" "}
            <span className={m.legendKey} style={{ background: "rgb(29 31 34 / 0.3)" }} aria-hidden="true" />
            within two. E-path&apos;s held-out errors against its own predicted SD; the dashed lines are the 68&nbsp;% and
            95&nbsp;% a calibrated model would reach. The σ<sub>ε</sub> rows add an empirical term to every predicted SD and use
            half the laps with soft anchors. Real rows are calculated from the committed tables.
          </figcaption>
        </figure>
      </div>

      <div className={s.twoCol}>
        <p data-reveal>
          Adding a term σ<sub>ε</sub> of 35 to 50&nbsp;ms to every predicted SD brings coverage near the nominal values without
          changing a single error. It is a calibration fitted to this session, not an explanation, and it is never
          used as a ± margin. D&apos;s and E-path&apos;s errors correlate at only {fmt.n(data.paired.corr.DvE, 2)}, which limits
          any noise shared through the official timing events to about 15&nbsp;ms.
        </p>
        <p className={s.pull} data-reveal>
          The source of the roughly 40&nbsp;ms single-lap error at the timing lines remains unexplained.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 07 */

const LEDGER = [
  {
    head: "Established on this development session",
    items: [
      ["D predicts withheld official crossing times more accurately than E-path: paired SD difference +6.1 ms [+1.2, +10.1].", "M02b report 6.2"],
      ["Speed-integrated distance alone is unsuitable for comparing drivers: held-out SD 95.4 ms.", "M02a; M02b 6.2"],
      ["Position coordinates give a position along the track, not a racing line.", "M02a"],
      ["OpenF1 serves the same telemetry samples as FastF1, so it is not independent corroboration.", "M02a.1"],
      ["On the simulator, E-path was the most accurate, with calibrated uncertainty, conditional on the simulator's assumptions.", "M02b 5"],
    ],
  },
  {
    head: "Not established",
    items: [
      ["Accuracy between timing lines, where no real ground truth exists.", "M02b 9"],
      ["Any corner-level time difference: slow-zone steps of 100 to 200 ms are not separable from genuine differences.", "M02b 8.9"],
      ["The cause of the roughly 40 ms error at timing lines, or of E-path's S2 bias.", "M02b 8.7, 8.8"],
      ["That Method E failed, or that it is superior: the record supports neither.", "M02b 8.6"],
    ],
  },
  {
    head: "Later evidence and open limits",
    items: [
      ["At Baku (M04), D's advantage did not replicate: held-out SD 56.9 ms against E-path 50.2 ms, unresolved.", "M04"],
      ["The validation gate is not met: no validation session has been downloaded.", "M02b 10"],
      ["One session, one circuit, qualifying only; parameters were selected on the same data, and the leave-one-team-out test is internal.", "M02b 9"],
      ["Brake is on or off and throttle is not torque; neither was used in M02b.", "M02b 9"],
    ],
  },
] as const;

function Interpretation() {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="6">
      <div className={s.sceneHead}>
        <h2 id="interpretation-h" className={s.h2} data-reveal>
          What alignment established, and what it could not
        </h2>
        <p className={s.lede} data-reveal>
          M02 gave the project a shared reference and a measured error level at the timing lines. It did not give a
          way to say how much time either lap gained or lost in a corner.
        </p>
      </div>
      <div className={s.ledger}>
        {LEDGER.map((col) => (
          <div key={col.head} className={s.ledgerCol} data-reveal>
            <h3 className={s.h3}>{col.head}</h3>
            <ul>
              {col.items.map(([text, src]) => (
                <li key={text}>
                  {text} <span className={s.src}>{src}</span>
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 08 */

function Next() {
  return (
    <section id="next" className={`${s.scene} ${s.next}`} aria-labelledby="next-h" data-scene="7">
      <p className={s.nextLead} data-reveal>
        With corner-level timing out of reach, the research narrowed to the comparisons that decide qualifying: the
        laps either side of a pole or an elimination boundary. The next chapter&apos;s question:
      </p>
      <h2 id="next-h" className={s.nextQ} data-reveal>
        Which laps actually determined pole or progression?
      </h2>
      <p data-reveal>
        <Link href="/research/m03" className={s.nextLink}>
          M03, decisive qualifying battles
          <svg width="22" height="10" viewBox="0 0 22 10" aria-hidden="true">
            <path d="M0 5H20M16 1l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.2" />
          </svg>
        </Link>
      </p>

      <footer className={s.provenance}>
        <h3 className={s.h3}>Provenance</h3>
        <dl>
          <div>
            <dt>Data</dt>
            <dd>
              {RECORD.source}. {RECORD.session}: 292 lap rows, 100 alignment-eligible. Scenes 04 to 06 read the committed
              M02b result tables unchanged; scenes 01 and 03 use the two M01 laps.
            </dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>
              Real telemetry and official timing, and a synthetic known-answer study, each labelled where shown.
              Development evidence on one session; the validation gate is not met.
            </dd>
          </div>
          <div>
            <dt>Full research</dt>
            <dd>
              <a href={M02_RECORD} className={s.recordLink} rel="noopener">
                Read the full M02 research
              </a>
            </dd>
          </div>
        </dl>
      </footer>
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

/** The M02 plate as the gallery shows it (ivory board), for the entrance. */
function GalleryPlate({ art }: { art: ReactNode }) {
  return (
    <span className={`${s.platePaper} ${m.plateIvory}`} data-plate>
      <span className={s.plateFace}>
        <span className={s.plateTop}>
          <span className={s.plateCode}>M02</span>
          <span>Registration</span>
        </span>
        <span className={s.plateArt}>{art}</span>
        <span className={s.plateFoot}>
          <span className={s.plateTitle}>Spatial and timing alignment</span>
          <span className={s.plateState}>Spatial registration</span>
        </span>
      </span>
    </span>
  );
}

export function Chapter({ data, m01, plateArt }: { data: M02Data; m01: M01Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m02"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<GalleryPlate art={plateArt} />}
      mark={<ApexMarkInk id="m02c-mark" className={s.wordmark} />}
    >
      <Opening m01={m01} data={data} />
      <Rulers />
      <Cost m01={m01} />
      <Methods data={data} />
      <Timing data={data} />
      <Transfer data={data} />
      <Interpretation />
      <Next />
    </ChapterShell>
  );
}
