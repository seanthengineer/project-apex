/**
 * The M03 research chapter (/research/m03): seven scenes, rendered on the
 * server and drawn with the M01 chapter's system, as M02 is. The two
 * instruments (scenes 02 and 05) and the motion shell are client components.
 *
 * Sources, each tagged where it appears: the committed M03 result tables,
 * read and checked by facts.ts, and values stated in the M03 report (RECORD).
 * Everything here is official classification and timing metadata from one
 * development session, 2026 Azerbaijan Grand Prix qualifying; M03 loaded no
 * car or position telemetry. Exact official times are printed for battle
 * drivers only; other drivers appear as ranks and exact relative gaps, as in
 * the M03 figures. No margin is located within a lap (publication policy
 * v2.0: corner or zone time allocation is Unavailable).
 */
import type { ReactNode } from "react";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { Cols, Kind, LabPlate, Ledger, NextScene, Originals, RoleMark, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import { Strips, type StripPoint } from "@/components/lab/Strips";
import l from "@/components/lab/lab.module.css";
import { RECORD, type Battle, type M03Data } from "./facts";
import { Ladder, type Placement } from "./Ladder";

const r1 = (v: number) => Math.round(v * 10) / 10;
const lapTime = (ms: number) => `${Math.floor(ms / 60000)}:${((ms % 60000) / 1000).toFixed(3).padStart(6, "0")}`;

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "segments", label: "Three competitions" },
  { id: "rank", label: "Segment rank" },
  { id: "checks", label: "Four checks" },
  { id: "evidence", label: "The counted laps" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M04" },
] as const;

export const FIGURES = [
  { file: "m03_01_battle_overview.png", w: 2600, h: 1520, title: "M03-01: the pole and advancement battles" },
  { file: "m03_02_margin_comparison.png", w: 2600, h: 1000, title: "M03-02: the margins on one millisecond scale" },
  { file: "m03_03_classification_ladders.png", w: 2800, h: 1880, title: "M03-03: Q1, Q2 and Q3 ranked separately" },
  { file: "m03_04_advancement_boundaries.png", w: 2600, h: 1160, title: "M03-04: the advancement boundaries" },
  { file: "m03_05_lap_selection_evidence.png", w: 2400, h: 2920, title: "M03-05: lap-selection evidence" },
  { file: "m03_06_gap_context.png", w: 2600, h: 1080, title: "M03-06: the margins among neighbouring gaps" },
] as const;

const NAME: Record<Battle["id"], string> = { A: "Pole", B: "Q3 cut", C: "Q2 cut", S1: "P2 against P3" };
const LONG: Record<Battle["id"], string> = {
  A: "Pole position battle",
  B: "Q3 advancement boundary",
  C: "Q2 advancement boundary",
  S1: "Supplemental, approved by the owner",
};

/* ------------------------------------------------------------ scene 01 */

function MarginBars({ data, narrow }: { data: M03Data; narrow?: boolean }) {
  const rows = [...data.battles].sort((a, b) => b.marginMs - a.marginMs);
  const W = narrow ? 360 : 1200;
  const L = narrow ? 0 : 330;
  const Rp = narrow ? 8 : 90;
  const top = narrow ? 18 : 16;
  const rowH = narrow ? 58 : 34;
  const H = top + rows.length * rowH + (narrow ? 34 : 30);
  const X = (ms: number) => r1(L + (ms / 900) * (W - L - Rp));
  const ticks = narrow ? [0, 400, 800] : [0, 200, 400, 600, 800];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      aria-label={`Official margins, ms: ${rows.map((b) => `${NAME[b.id]}, ${b.a} ahead of ${b.b} by ${b.marginMs}`).join("; ")}.`}
      role="img"
    >
      {ticks.map((t) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 6}V${top + rows.length * rowH}`} />
          <text className={m.axTick} x={X(t)} y={H - 6} textAnchor="middle">
            {fmt.n(t)}
            {t === ticks[ticks.length - 1] ? " ms" : ""}
          </text>
        </g>
      ))}
      {rows.map((b, k) => {
        const y = top + k * rowH + (narrow ? 36 : rowH / 2);
        return (
          <g key={b.id}>
            <text className={m.rowName} x={0} y={narrow ? y - 16 : y - 2}>
              {NAME[b.id]}, {b.segment}
            </text>
            <text className={m.rowSub} x={narrow ? W - Rp : 0} y={narrow ? y - 16 : y + 12} textAnchor={narrow ? "end" : "start"}>
              {b.a} ahead of {b.b}
            </text>
            <path className={l.ruleStrong} d={`M${X(0)} ${y}H${X(b.marginMs)}`} />
            <RoleMark role="A" x={X(0)} y={y} r={4.2} className={l.mark} />
            <RoleMark role="B" x={X(b.marginMs)} y={y} r={4.2} className={l.mark} />
            <text className={m.val} x={X(b.marginMs) + 10} y={y + 4}>
              {fmt.n(b.marginMs)} ms
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function Opening({ data }: { data: M03Data }) {
  const fmtFor = RECORD.formats.find((f) => f.entrants === data.entrants)!;
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m03-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m03-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M03</span> <span className={s.titleText}>Decisive qualifying battles</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the M03 chapter</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Session</dt>
            <dd>
              {RECORD.session}
              <span className={s.factSub}>Baku City Circuit. One development case</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Field</dt>
            <dd>
              <span className={s.factValue}>{data.entrants}</span>
              <span className={s.factSub}>
                entrants: {fmtFor.q1} go through from Q1, {fmtFor.q2} from Q2 <Kind>Official</Kind>
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Battles</dt>
            <dd>
              <span className={s.factValue}>3 + 1</span>
              <span className={s.factSub}>
                primary battles and one approved supplemental pair, each lap confirmed by its official set time
              </span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Telemetry</dt>
            <dd>
              <span className={s.factValue}>None</span>
              <span className={s.factSub}>Official classification and timing metadata only; no car or position data was loaded</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <MarginBars data={data} />
          <MarginBars data={data} narrow />
        </div>
        <figcaption className={s.caption}>
          Official margins, ms: the counted lap time of the driver behind (square) minus that of the driver ahead (circle), from the FIA
          classification as verified in M03. In the project&apos;s convention ΔT&nbsp;=&nbsp;T<sub>A</sub>&nbsp;−&nbsp;T<sub>B</sub>, so each ΔT is the
          negative of its margin. Whole-lap differences, exact to the millisecond; the 1&nbsp;ms gap equals the published timing resolution.
          They do not say where in the lap any of it arose.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function placements(data: M03Data): Placement[] {
  const by = Object.fromEntries(data.battles.map((b) => [b.id, b])) as Record<Battle["id"], Battle>;
  const { A, B, C, S1 } = by;
  return [
    { driver: A.a, at: { Q3: A.rankA, Final: A.posA } },
    { driver: A.b, at: { Q3: A.rankB, Final: A.posB } },
    { driver: S1.b, at: { Q3: S1.rankB, Final: S1.posB } },
    // COL was last through from Q2 (rank 10) and classified P10, so tenth in Q3.
    { driver: B.a, at: { Q2: B.rankA, Q3: B.posA, Final: B.posA } },
    { driver: B.b, at: { Q2: B.rankB, Final: B.posB } },
    // LAW: Q1 rank 16, then classified P12 from Q2 (positions 11 to 16 come from Q2 in order).
    { driver: C.a, at: { Q1: C.rankA, Q2: C.posA, Final: C.posA } },
    { driver: C.b, at: { Q1: C.rankB, Final: C.posB } },
    // ANT: Q1 rank 15 (report 7.3), no Q2 time, classified P16 behind the fifteen Q2 runners.
    { driver: "ANT", at: { Q1: C.rankA - 1, Q2: RECORD.antFinal, Final: RECORD.antFinal }, noTime: "Q2" },
  ];
}

function Segments({ data }: { data: M03Data }) {
  const battles = data.battles
    .filter((b) => b.id !== "S1")
    .map((b) => ({ id: b.id as "A" | "B" | "C", label: LONG[b.id], segment: b.segment, a: b.a, b: b.b, marginMs: b.marginMs }));
  return (
    <section id="segments" className={s.scene} aria-labelledby="segments-h" data-scene="1">
      <SceneHead id="segments" title="Three competitions, not one">
        A qualifying session is three knockout rounds, each ranked on its own laps. The pole battle is fought in Q3. The cut into Q3 is
        decided by Q2 laps, and the cut into Q2 by Q1 laps. M03 defines each battle by adjacent ranks inside the segment that decided it.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Ladder formats={RECORD.formats} analysed={data.entrants} battles={battles} placements={placements(data)} />
        <figcaption className={s.caption}>
          The rule M03 applies, from the 2026 Sporting Regulations (Section B, Issue 08, Art. B2.4.3), with the advancement counts keyed to
          the classified field size (report section 3). Only the 22-entrant case was run end to end, on Baku 2026; the 20 and 24-entrant
          formats are tested on synthetic fixtures and are drawn here as the rule only.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function RankFigure({ data, narrow }: { data: M03Data; narrow?: boolean }) {
  const C = data.battles.find((b) => b.id === "C")!;
  const ant = RECORD.antQ1Ms - C.timeA;
  const bor = C.timeB - C.timeA;
  const W = narrow ? 360 : 1000;
  const L = narrow ? 62 : 70;
  const Rp = narrow ? 34 : 70;
  const X = (ms: number) => r1(L + ((ms + 60) / 360) * (W - L - Rp));
  const y0 = narrow ? 92 : 86;
  const H = narrow ? 250 : 210;
  const pts = [
    { d: "ANT", ms: ant, rank: C.rankA - 1, fin: RECORD.antFinal, role: "A" as const, soft: true },
    { d: C.a, ms: 0, rank: C.rankA, fin: C.posA, role: "A" as const, soft: false },
    { d: C.b, ms: bor, rank: C.rankB, fin: C.posB, role: "B" as const, soft: false },
  ];
  const cutX = X((0 + bor) / 2);
  const ticks = narrow ? [0, 100, 200] : [-50, 0, 50, 100, 150, 200, 250];
  const fs = narrow ? 1.12 : 1;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Q1 times relative to ${C.a}, ms: ANT ${fmt.signed(ant)}, Q1 rank 15, final P16; ${C.a} 0, rank 16, final P${C.posA}; ${C.b} ${fmt.signed(bor)}, rank 17, final P${C.posB}. The cut falls between ranks 16 and 17. Rule pair ${C.a} and ${C.b}, ${bor} ms; the earlier brief's pair ANT and ${C.b}, ${RECORD.brief.marginMs} ms.`}
    >
      <text className={m.colHead} x={0} y={14}>
        Q1, relative to the last driver through
      </text>
      <path className={l.cut} d={`M${cutX} ${y0 - 46}V${y0 + 20}`} />
      <text className={l.cutLbl} x={cutX + 6} y={y0 - 36}>
        Q2 cut
      </text>
      <path className={m.axis} d={`M${L} ${y0}H${W - Rp}`} />
      {ticks.map((t) => (
        <g key={t}>
          <path className={m.axis} d={`M${X(t)} ${y0 + 24}v5`} />
          <text className={m.axTick} style={{ fontSize: 11.5 * fs }} x={X(t)} y={y0 + 44} textAnchor="middle">
            {fmt.signed(t)}
            {t === ticks[ticks.length - 1] ? " ms" : ""}
          </text>
        </g>
      ))}
      <path className={m.axis} d={`M${L} ${y0 + 24}H${W - Rp}`} />
      {pts.map((p, i) => (
        <g key={p.d} opacity={p.soft ? 0.55 : 1}>
          <RoleMark role={p.role} x={X(p.ms)} y={y0} r={5} className={l.mark} />
          <text
            className={m.rowName}
            style={{ fontSize: 12.5 * fs }}
            x={X(p.ms) + (i === 0 ? -8 : 8)}
            y={y0 - 12 - (narrow && i < 2 ? (1 - i) * 16 : 0)}
            textAnchor={i === 0 ? "end" : "start"}
          >
            {p.d}
          </text>
          <text
            className={m.rowSub}
            style={{ fontSize: 11 * fs }}
            x={X(p.ms) + (i === 0 ? -8 : 8)}
            y={y0 + 16}
            textAnchor={i === 0 ? "end" : "start"}
          >
            {narrow ? `${p.rank} · P${p.fin}` : `Q1 rank ${p.rank} · final P${p.fin}`}
          </text>
        </g>
      ))}
      {[
        { from: 0, to: bor, label: `rule: ${C.a} against ${C.b}, ${bor} ms`, y: y0 + (narrow ? 80 : 78), strong: true },
        { from: ant, to: bor, label: `brief: ANT against ${C.b}, ${RECORD.brief.marginMs} ms`, y: y0 + (narrow ? 122 : 108), strong: false },
      ].map((b) => (
        <g key={b.label}>
          <path className={b.strong ? l.ruleStrong : m.refLine} d={`M${X(b.from)} ${b.y - 5}V${b.y}H${X(b.to)}V${b.y - 5}`} />
          <text className={b.strong ? m.val : m.refLbl} style={{ fontSize: (b.strong ? 12 : 11.5) * fs }} x={narrow ? X(b.from) : X(b.to) + 8} y={narrow ? b.y + 17 : b.y + 4}>
            {b.label}
          </text>
        </g>
      ))}
    </svg>
  );
}

function Rank({ data }: { data: M03Data }) {
  const C = data.battles.find((b) => b.id === "C")!;
  return (
    <section id="rank" className={s.scene} aria-labelledby="rank-h" data-scene="2">
      <SceneHead id="rank" title="Rank in the segment, not final position">
        The assignment brief expected battle C to be Antonelli against Bortoleto, {RECORD.brief.marginMs}&nbsp;ms: the drivers classified 16th
        and 17th. M03 found a different pair. Antonelli was 15th in Q1 and went through, but set no time in Q2, so he was classified 16th
        behind the fifteen Q2 runners. The last driver through from Q1 was {C.a}.
      </SceneHead>

      <figure className={m.figure}>
        <RankFigure data={data} />
        <RankFigure data={data} narrow />
        <figcaption className={s.caption}>
          Official Q1 times relative to {C.a}, ms, from the FIA classification (report section 7.3); circles are drivers through to Q2, the
          square the first driver out. Antonelli is not a battle driver and appears only as a relative gap. The reason he did not run in Q2
          is not established by the data M03 loaded.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        Ranked on Q1 laps, the Q2 boundary is {C.a} against {C.b}: {C.marginMs}&nbsp;ms, not {RECORD.brief.marginMs}.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

const SW = 640;
const SH = 116;
const P = (u: number, v: number) => [r1(4 + 586 * u + 46 * v), r1(110 - 100 * v)] as const;
const plane = () => [P(0, 0), P(1, 0), P(1, 1), P(0, 1)].map((p) => p.join(",")).join(" ");

function LapTicks({ data, show }: { data: M03Data; show: "segments" | "validity" }) {
  const segs = ["Q1", "Q2", "Q3"];
  const n = data.auditMarks.length;
  const gapU = 0.03;
  const unit = (0.9 - 2 * gapU) / n;
  let u = 0.05;
  const out: ReactNode[] = [];
  segs.forEach((seg, si) => {
    const marks = data.auditMarks.filter((x) => x.seg === seg);
    const u0 = u;
    marks.forEach((mk, i) => {
      const uu = u + i * unit;
      const hi = show === "validity" && mk.del ? 0.86 : 0.62;
      const [ax, ay] = P(uu, 0.22);
      const [bx, by] = P(uu, hi);
      out.push(
        <path
          key={`${seg}${i}`}
          d={`M${ax} ${ay}L${bx} ${by}`}
          className={show === "validity" ? (mk.del === 2 ? m.sheetMean : mk.del === 1 ? m.sheetAxis : m.sheetAxis) : m.sheetAxis}
          style={show === "validity" && mk.del === 2 ? { strokeWidth: 1.4 } : undefined}
        />,
      );
    });
    u += marks.length * unit;
    const [lx, ly] = P((u0 + u) / 2, 0.06);
    out.push(
      <text key={`l${seg}`} className={m.sheetTick} x={lx} y={ly + 2} textAnchor="middle">
        {seg} {marks.length}
      </text>,
    );
    if (si < 2) u += gapU;
  });
  return <>{out}</>;
}

function Checks({ data }: { data: M03Data }) {
  const off = data.offsets.map((o) => o.offsetS);
  const battleDrivers = new Set(data.laps.map((x) => `${x.segment}${x.driver}`));
  const sheets: { key: string; name: string; unit: string; does: string; not: string; art: ReactNode; label: string }[] = [
    {
      key: "assign",
      name: "Assign each lap to its segment",
      unit: `${data.provenance.assigned} laps; ${data.provenance.assignedAgree} agree with FastF1's own split`,
      does: "A lap belongs to the segment whose start precedes its end, so a lap begun before the chequered flag stays in its segment.",
      not: "Interrupted and restarted segments: the adapter stops and asks for a documented mapping.",
      label: `${data.audit.laps} laps assigned to Q1, Q2 and Q3; each tick is one lap row.`,
      art: <LapTicks data={data} show="segments" />,
    },
    {
      key: "deletions",
      name: "Match race-control deletions by clock time",
      unit: `${data.provenance.rcMatched} of ${data.provenance.rcMessages} messages matched`,
      does: "Each deletion message is placed on the lap whose start and end contain its incident time; a stated time must equal the lap time.",
      not: "Lap numbers. Race control's lap number was the provider's plus one for every message; matching by number would delete the wrong laps.",
      label: `${data.deletions.length} deletions: provider lap number (dot) and race-control lap number (ring), joined.`,
      art: (
        <>
          {[0, 5, 10, 15, 20, 25].map((t) => {
            const [ax, ay] = P(0.05 + (t / 25) * 0.9, 0.06);
            const [bx, by] = P(0.05 + (t / 25) * 0.9, 0.96);
            return (
              <g key={t}>
                <path className={m.sheetAxis} d={`M${ax} ${ay}L${bx} ${by}`} />
                <text className={m.sheetTick} x={ax + 3} y={ay - 3}>
                  {t}
                  {t === 25 ? " lap" : ""}
                </text>
              </g>
            );
          })}
          {data.deletions.map((d, k) => {
            const v = 0.18 + (0.72 * k) / (data.deletions.length - 1);
            const [x0, y0] = P(0.05 + (d.lap / 25) * 0.9, v);
            const [x1, y1] = P(0.05 + (d.rcLap / 25) * 0.9, v);
            return (
              <g key={k}>
                <path className={m.sheetAxis} d={`M${x0} ${y0}L${x1} ${y1}`} style={{ stroke: "var(--ink)" }} />
                <circle className={m.sheetDot} cx={x0} cy={y0} r={2.1} />
                <circle cx={x1} cy={y1} r={2.1} fill="none" stroke="var(--ink)" strokeWidth={1} />
              </g>
            );
          })}
        </>
      ),
    },
    {
      key: "validity",
      name: "Audit validity in both directions",
      unit: `${data.audit.deletedLaps} laps deleted; ${data.audit.conflicts} carry no provider flag`,
      does: "A lap counts only if no standing race-control deletion is matched to it and the provider does not flag it. A later reinstatement wins.",
      not: `Nothing for the battles: none of the ${data.audit.conflicts} unflagged deletions (${data.audit.conflictPit} pit in-laps, 2 without a lap time) is a selected lap.`,
      label: `${data.audit.laps} laps; the tall ticks are deleted laps, the heavy ones deleted by race control without the provider's flag.`,
      art: <LapTicks data={data} show="validity" />,
    },
    {
      key: "counted",
      name: "Find the lap with the official time",
      unit: `${data.offsets.length} official times, each matched to one counted lap`,
      does: "Among a driver's laps in the segment, the one whose time equals the official time to the millisecond, confirmed by the FIA time of day it was set.",
      not: "Clock synchronisation. The set-time offsets identify the lap; they are whole seconds against a clock placed to about ±1 s.",
      label: `${data.offsets.length} lap end minus FIA set time offsets, 0 to 1.5 s; battle laps are full marks.`,
      art: (
        <>
          {[0, 0.5, 1, 1.5].map((t) => {
            const [ax, ay] = P(0.05 + (t / 1.5) * 0.9, 0.06);
            const [bx, by] = P(0.05 + (t / 1.5) * 0.9, 0.96);
            return (
              <g key={t}>
                <path className={m.sheetAxis} d={`M${ax} ${ay}L${bx} ${by}`} />
                <text className={m.sheetTick} x={ax + 3} y={ay - 3}>
                  {t.toFixed(1)}
                  {t === 1.5 ? " s" : ""}
                </text>
              </g>
            );
          })}
          {data.offsets.map((o, k) => {
            const [x, y] = P(0.05 + (o.offsetS / 1.5) * 0.9, 0.2 + (0.62 * k) / (off.length - 1));
            const key = battleDrivers.has(`${o.segment}${o.driver}`);
            return <circle key={k} className={m.sheetDot} cx={x} cy={y} r={key ? 3 : 2} style={key ? { opacity: 1 } : { opacity: 0.4 }} />;
          })}
        </>
      ),
    },
  ];
  return (
    <section id="checks" className={s.scene} aria-labelledby="checks-h" data-scene="3">
      <SceneHead id="checks" title="Four checks before a lap counts">
        The official classification is the authority for every time. The work is to locate the one lap that carried each time, and to show
        that it counted. M03 does it in four steps, each kept separate so that a failure is reported, never resolved by a guess.
      </SceneHead>

      <figure className={s.exploded}>
        <ol className={s.sheets} data-explode>
          {sheets.map((sh) => (
            <li key={sh.key} className={s.sheetRow} data-sheet>
              <svg className={s.sheet} viewBox={`0 0 ${SW} ${SH}`} role="img" aria-label={sh.label}>
                <polygon className={s.sheetPlane} points={plane()} />
                {sh.art}
              </svg>
              <span className={s.leader} aria-hidden="true" data-leader />
              <div className={s.note} data-note>
                <p className={s.noteName}>{sh.name}</p>
                <p className={s.noteUnit}>{sh.unit}</p>
                <p className={s.noteDoes}>{sh.does}</p>
                <p className={s.noteNot}>
                  <span>Leaves open:</span> {sh.not}
                </p>
              </div>
            </li>
          ))}
        </ol>
        <figcaption className={s.caption}>
          Calculated from the committed M03 tables for {RECORD.session}: the validity audit of {data.audit.laps} lap rows, the{" "}
          {data.deletions.length} matched race-control deletions and the {data.offsets.length} set-time checks. Official timing metadata from
          FastF1 and the FIA classification; no telemetry. Within each sheet the vertical position only keeps marks apart.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

function Evidence({ data }: { data: M03Data }) {
  const lapOf = new Map(data.laps.map((x) => [`${x.segment}${x.driver}`, x]));
  const battleOf = (x: { segment: string; driver: string }) => data.laps.filter((y) => y.segment === x.segment && y.driver === x.driver);
  const points: StripPoint[] = data.offsets.map((o) => {
    const lap = lapOf.get(`${o.segment}${o.driver}`);
    const bs = battleOf(o);
    const detail: [string, string][] = [
      ["Segment", o.segment],
      ["Lap end − FIA set time", `${fmt.signed(o.offsetS, 2)} s`],
      ["Selection", "exact lap time; set time confirms"],
    ];
    if (lap) {
      detail.push(["Battle", bs.map((b) => `${b.battle} (${b.role === "A" ? "ahead" : "behind"})`).join(", ")]);
      detail.push(["FastF1 lap", String(lap.lap)]);
      detail.push(["Official time", lapTime(lap.officialMs)]);
      detail.push(["Tyre", `${lap.compound.toLowerCase()}, ${lap.tyreLife} laps old`]);
      detail.push(["Track status", lap.trackStatus]);
    }
    return {
      id: `${o.segment}${o.driver}`,
      row: o.segment,
      x: o.offsetS,
      key: !!lap,
      role: lap && bs.every((b) => b.role === "B") ? "B" : "A",
      name: `${o.driver}, ${o.segment}${lap ? ", battle lap" : ""}`,
      detail,
    };
  });
  const segN = (seg: string) => data.offsets.filter((o) => o.segment === seg).length;
  const uniq = data.laps.filter((x, i, a) => a.findIndex((y) => y.driver === x.driver && y.segment === x.segment) === i);
  const C = data.battles.find((b) => b.id === "C")!;
  return (
    <section id="evidence" className={s.scene} aria-labelledby="evidence-h" data-scene="4">
      <SceneHead id="evidence" title="The laps that counted">
        Every one of the {data.offsets.length} official segment times matched exactly one undeleted lap, and the time of day printed on the
        FIA classification confirmed each match. Choose a time to see how it was identified.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Strips
          rows={["Q3", "Q2", "Q1"].map((seg) => ({ key: seg, label: seg, sub: `${segN(seg)} official times` }))}
          points={points}
          domain={[0, 1.5]}
          ticks={[0, 0.25, 0.5, 0.75, 1, 1.25, 1.5].map((v) => ({ v, label: v.toFixed(2) }))}
          channel="Lap end minus FIA set time, s"
          startId={`Q1${C.a}`}
          ariaLabel="Set-time check for each official time. Arrow keys step through them in order of offset."
          axisNote={`All ${data.offsets.length} official times: ${data.entrants} in Q1, ${segN("Q2")} in Q2, ${segN("Q3")} in Q3. Full marks are battle laps (circle ahead, square behind).`}
          readNote="Calculated: the end of the matched lap on the provider's clock minus the whole-second time of day printed by the FIA. It identifies the lap; it is not a millisecond clock comparison."
          legend={[
            { label: "Battle lap, ahead", kind: "key" },
            { label: "Battle lap, behind", kind: "square" },
            { label: "Other official time", kind: "soft" },
          ]}
        />
        <figcaption className={s.caption}>
          Calculated from the committed lap-match table: {RECORD.session}, FastF1 lap timing with the session clock anchored in UTC on six
          paired events (spread {RECORD.clockSpreadS}&nbsp;s, treated as ±1&nbsp;s), against the FIA set times. Seconds. Offsets of{" "}
          {RECORD.setOffset.min.toFixed(2)} to {RECORD.setOffset.max.toFixed(2)}&nbsp;s are consistent with whole-second FIA times on that clock.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <div className={l.tableWrap} role="region" aria-label="Context of the battle laps, recorded, not used to exclude" tabIndex={0}>
          <table className={l.table}>
            <caption>Context of the battle laps, recorded, not used to exclude</caption>
            <Cols spans={[1, 1, 1, 2, 2, 5]} />
            <thead>
              <tr>
                <th scope="col">Driver</th>
                <th scope="col">Battle</th>
                <th scope="col">Lap</th>
                <th scope="col" className={l.num}>
                  Official time
                </th>
                <th scope="col" className={l.num}>
                  Tyre age
                </th>
                <th scope="col">During the lap</th>
              </tr>
            </thead>
            <tbody>
              {uniq.map((x) => {
                const bs = data.laps.filter((y) => y.driver === x.driver && y.segment === x.segment).map((y) => y.battle);
                const yellow = x.flags
                  .split("; ")
                  .filter((f) => f.includes("YELLOW"))
                  .map((f) => f.replace(/.*SECTOR /, ""));
                const notes = [
                  x.trackStatus === "green" ? "green throughout" : `track status ${x.trackStatus}`,
                  yellow.length ? `yellow in marshal sectors ${[...new Set(yellow)].sort((a, b) => +a - +b).join(", ")}` : null,
                  x.flags.includes("CHEQUERED") ? "finished after the chequered flag" : null,
                ].filter(Boolean);
                return (
                  <tr key={`${x.segment}${x.driver}`}>
                    <th scope="row">
                      {x.driver}
                      <span className={l.cellNote}>{x.team}</span>
                    </th>
                    <td>{bs.join(", ")}</td>
                    <td>
                      {x.segment}, lap {x.lap}
                    </td>
                    <td className={l.num}>{lapTime(x.officialMs)}</td>
                    <td className={l.num}>{x.tyreLife}</td>
                    <td>
                      {notes.join("; ")}
                      {x.steward ? (
                        <span className={l.cellNote}>Yellow-flag infringement noted, then reviewed by the stewards: no further investigation.</span>
                      ) : null}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed selected-laps table. All on soft tyres; tyre age is FastF1&apos;s count of laps on the set. Track status is
          circuit-wide, and marshal sectors are not timing sectors. Yellows, red flags and the chequered flag are context; M03 does not
          exclude a lap for them, and none of the conditions is used to explain a margin.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The match is exact arithmetic: every duration is held as a whole number of milliseconds, so a 1&nbsp;ms margin survives as 1&nbsp;ms. M03
          also found that the provider&apos;s deletion flag alone is incomplete: {data.audit.conflicts} laps deleted by race control carry no
          flag. FastF1 and the FIA document agree on {data.provenance.fieldsAgreeing} of {data.provenance.fieldsCompared} classification fields,
          which shows the provider parsed the official result correctly; both come from the same timing system, so it is not a second
          measurement.
        </p>
        <p className={s.pull} data-reveal>
          A margin of 92&nbsp;ms at the Q3 cut is a real 92&nbsp;ms. Where in the lap it arose is a separate question that these times cannot
          answer.
        </p>
      </div>

      <Originals
        slug="m03"
        figures={FIGURES}
        note="Original M03 research figures, unaltered. Each opens at full resolution. They show official timing only, with exact times for battle drivers alone."
      />
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

function ledger(data: M03Data): LedgerColumn[] {
  return [
    {
      head: "Established on this session",
      items: [
        ["Pole RUS against LEC, 837 ms; Q3 cut COL against BEA, 92 ms; Q2 cut LAW against BOR, 264 ms; approved supplemental LEC against PIA, 1 ms.", "M03 7.2"],
        ["Each battle's two laps, identified by exact lap time and confirmed by the FIA set time.", "M03 7.4"],
        [`All ${data.offsets.length} official times matched to one undeleted lap.`, "M03 7.4"],
        ["Race-control deletions must be matched by clock time: the lap numbers differ by one in every message.", "M03 5"],
        ["The provider's deletion flag alone is incomplete.", "M03 7.4"],
      ],
    },
    {
      head: "Not established",
      items: [
        ["Where within the lap any margin arose, or which corner decided it.", "M03 8, 12"],
        ["Why a car was faster, or whether the driver or the car made the difference.", "M03 1"],
        ["Millisecond synchronisation of the official and provider clocks: the origin is ±1 s evidence.", "M03 2, 7.4"],
        ["Why Antonelli set no time in Q2.", "M03 7.3"],
        ["How the 1 ms gap between P2 and P3 could be apportioned: it equals the timing resolution.", "M03 8"],
      ],
    },
    {
      head: "Open limits",
      items: [
        ["One development session. The 20 and 24-entrant formats, sprint qualifying, ties and red-flag restarts are tested synthetically only.", "M03 10"],
        ["The FIA reference is a local manual transcription; its reuse rights are not established, so it is not redistributed.", "M03 10"],
        ["Restarted segments and the 107 % rule's unclassified order are not modelled; they are flagged, never inferred.", "M03 9, 10"],
        ["The rules are checked against the 2026 regulations only.", "M03 10"],
      ],
    },
  ];
}

function Interpretation({ data }: { data: M03Data }) {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="5">
      <SceneHead id="interpretation" title="What discovery established, and what it leaves to telemetry">
        M03 turns a session result into an auditable specification: the drivers, the segments, the exact laps and their context. It makes no
        claim about where any of these margins arose.
      </SceneHead>
      <Ledger columns={ledger(data)} />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M03Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m03"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m03" art={plateArt} />}
    >
      <Opening data={data} />
      <Segments data={data} />
      <Rank data={data} />
      <Checks data={data} />
      <Evidence data={data} />
      <Interpretation data={data} />
      <NextScene
        index={6}
        slug="m03"
        lead="With the deciding laps fixed, the next chapter loads car and position telemetry for exactly those laps and compares them corner by corner, on one shared reference. Its question:"
        question="What differs at entry, minimum speed, exit and the following straight?"
        href="/research/m04"
        linkLabel="M04, two-driver corner atlas"
        data={
          <>
            {RECORD.session}: FIA Document 51 (final qualifying classification), checked locally, and FastF1 3.9.2 timing metadata, session
            key 11373; {data.provenance.drivers} drivers, {data.provenance.laps} laps. The chapter reads the committed M03 result tables
            unchanged.
          </>
        }
        status={<>Official classification and timing only, no telemetry. One development session; the engine is general but run end to end on Baku alone.</>}
      />
    </ChapterShell>
  );
}
