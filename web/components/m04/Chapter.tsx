/**
 * The M04 research chapter (/research/m04): seven scenes on the M01 chapter
 * system, as M02 and M03 are. The atlas instrument (scene 03) and the motion
 * shell are client components; every other figure is drawn on the server.
 *
 * Sources: the committed M04 result tables, read and checked by facts.ts, and
 * values stated in the M04 report (RECORD). One lap pair, RUS lap 25 against
 * LEC lap 22, 2026 Azerbaijan Grand Prix qualifying: real FastF1 telemetry,
 * development evidence. Nothing here allocates lap time to a zone or corner
 * (publication policy v2.0: Unavailable, not shown): figure M04-06 and the
 * zone-delta tables stay in the research record. Raw telemetry, the reference
 * geometry and the corner-marker coordinates are not redistributed; the page
 * draws only the committed summary tables.
 */
import type { ReactNode } from "react";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { Cols, Kind, LabPlate, Ledger, NextScene, Originals, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import l from "@/components/lab/lab.module.css";
import { EVENTS, EVENT_NAME, RECORD, type M04Data } from "./facts";
import { Atlas, type AtlasDriver } from "./Atlas";

const r1 = (v: number) => Math.round(v * 10) / 10;
const lapTime = (ms: number) => `${Math.floor(ms / 60000)}:${((ms % 60000) / 1000).toFixed(3).padStart(6, "0")}`;
const secs = (ms: number) => (ms / 1000).toFixed(3);

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "reference", label: "One reference" },
  { id: "atlas", label: "Corner atlas" },
  { id: "events", label: "Resolved events" },
  { id: "limits", label: "Timing limits" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M05" },
] as const;

/** Figure M04-06 (cumulative ΔT and zone allocations) is withheld: it is not listed, and its route answers 404. */
export const FIGURES = [
  { file: "m04_01_speed_maps.png", w: 3400, h: 1544, title: "M04-01: speed around the circuit, both laps" },
  { file: "m04_02_brake_throttle_accel_maps.png", w: 3000, h: 2924, title: "M04-02: brake, throttle and acceleration maps" },
  { file: "m04_03_full_lap_overlay.png", w: 3400, h: 2724, title: "M04-03: full-lap overlay on the shared reference" },
  { file: "m04_04_corner_deep_dive.png", w: 3800, h: 2904, title: "M04-04: corner deep dive" },
  { file: "m04_05_corner_summary.png", w: 3400, h: 2134, title: "M04-05: zone-by-zone summary" },
  { file: "m04_07_corner_atlas.png", w: 3600, h: 2434, title: "M04-07: the corner atlas" },
] as const;

function drivers(data: M04Data): [AtlasDriver, AtlasDriver] {
  const [a, b] = data.laps;
  return [
    { code: a.driver, team: a.team, colour: RECORD.colour.A, role: "A" },
    { code: b.driver, team: b.team, colour: RECORD.colour.B, role: "B" },
  ];
}

function TeamMark({ role, x, y, r = 4.4 }: { role: "A" | "B"; x: number; y: number; r?: number }) {
  const c = RECORD.colour[role];
  return role === "A" ? (
    <circle cx={x} cy={y} r={r} fill={c} stroke="var(--paper)" strokeWidth={1} />
  ) : (
    <rect x={x - r + 0.4} y={y - r + 0.4} width={2 * r - 0.8} height={2 * r - 0.8} fill={c} stroke="var(--paper)" strokeWidth={1} />
  );
}

/* ------------------------------------------------------------ scene 01 */

function SectorBars({ data, narrow }: { data: M04Data; narrow?: boolean }) {
  const rows = data.sectors;
  const W = narrow ? 360 : 1200;
  const L = narrow ? 0 : 300;
  const Rp = narrow ? 52 : 120;
  const top = narrow ? 22 : 18;
  const rowH = narrow ? 58 : 36;
  const H = top + rows.length * rowH + (narrow ? 30 : 30);
  const X = (ms: number) => r1(W - Rp - (-ms / 900) * (W - L - Rp));
  const ticks = narrow ? [0, -400, -800] : [0, -200, -400, -600, -800];
  const [a, b] = data.laps;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Official sector differences, ${a.driver} minus ${b.driver}, ms: ${rows.map((x) => `${x.seg === "lap" ? "lap" : x.seg} ${fmt.signed(x.d)}`).join("; ")}.`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 8}V${top + rows.length * rowH - 6}`} />
          <text className={m.axTick} x={X(t)} y={H - 6} textAnchor="middle">
            {fmt.signed(t)}
            {t === ticks[ticks.length - 1] ? " ms" : ""}
          </text>
        </g>
      ))}
      {rows.map((x, k) => {
        const y = top + k * rowH + (narrow ? 34 : rowH / 2);
        const lap = x.seg === "lap";
        return (
          <g key={x.seg}>
            <text className={m.rowName} x={0} y={narrow ? y - 15 : y - 2}>
              {lap ? "Lap" : x.seg === "S1" ? "Sector 1" : x.seg === "S2" ? "Sector 2" : "Sector 3"}
            </text>
            <text className={m.rowSub} x={narrow ? W - Rp : 0} y={narrow ? y - 15 : y + 12} textAnchor={narrow ? "end" : "start"}>
              {lap ? `${lapTime(x.a)} against ${lapTime(x.b)}` : `${secs(x.a)} against ${secs(x.b)} s`}
            </text>
            <path className={lap ? l.ruleStrong : l.rule} d={`M${X(0)} ${y}H${X(x.d)}`} style={lap ? undefined : { strokeWidth: 6, opacity: 0.32 }} />
            <TeamMark role="A" x={X(x.d)} y={y} r={lap ? 4.6 : 3.8} />
            <text className={m.val} x={X(0) + 10} y={y + 4}>
              {fmt.signed(x.d)} ms
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function Opening({ data }: { data: M04Data }) {
  const [a, b] = data.laps;
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m04-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m04-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M04</span> <span className={s.titleText}>Two-driver corner atlas</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the M04 chapter</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Pole battle</dt>
            <dd>
              {a.driver} lap {a.lap}, {lapTime(a.ms)}
              <span className={s.factSub}>
                against {b.driver} lap {b.lap}, {lapTime(b.ms)}. The laps M03 fixed <Kind>Official</Kind>
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Reference</dt>
            <dd>
              <span className={s.factValue}>{fmt.n(data.ref.length, 1)} m</span>
              <span className={s.factSub}>
                one shared station axis, built from {data.calib.laps} laps of {data.calib.drivers} other drivers
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Zones</dt>
            <dd>
              <span className={s.factValue}>{data.zones.length}</span>
              <span className={s.factSub}>data-defined corner regions, Z1 to Z10, each named by the turns it holds</span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Zone timing</dt>
            <dd>
              <span className={s.factValue}>Unavailable</span>
              <span className={s.factSub}>no part of the {fmt.n(-a.ms + b.ms)} ms is assigned to a corner; only the official sectors are exact</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <SectorBars data={data} />
          <SectorBars data={data} narrow />
        </div>
        <figcaption className={s.caption}>
          Official sector and lap times, {RECORD.session}, ms: ΔT&nbsp;=&nbsp;T<sub>{a.driver}</sub>&nbsp;−&nbsp;T<sub>{b.driver}</sub>, so negative
          means {a.driver} was quicker. Exact differences of whole official times, the finest timing division the data contains. Each sector is
          about a third of the lap; they do not locate the gap more finely than that.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function ZoneStrip({ data, narrow }: { data: M04Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 4 : 10;
  const Rp = narrow ? 8 : 16;
  const X = (v: number) => r1(L + (v / data.ref.length) * (W - L - Rp));
  const y0 = narrow ? 168 : 150;
  const V = (kmh: number) => r1(y0 - 12 - ((kmh - 60) / 80) * (y0 - 60));
  const H = y0 + (narrow ? 54 : 78);
  // Zones are labelled at their centres, alternating between two rows so narrow neighbours (Z6 to Z8) never collide.
  const rowOf = (id: number) => (id % 2 ? 0 : 1);
  const lines = [
    { at: 0, label: "start / finish" },
    { at: data.ref.s1, label: "S1" },
    { at: data.ref.s2, label: "S2" },
  ];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Ten zones along the ${fmt.n(data.ref.length, 1)} m reference: ${data.zones.map((z) => `Z${z.id} ${z.name}, ${Math.round(z.start)} to ${Math.round(z.end)} m, reference minimum ${Math.round(z.vMinRef)} km/h`).join("; ")}.`}
    >
      <text className={m.colHead} x={0} y={14}>
        Reference minimum speed, km/h
      </text>
      {[80, 100, 120].map((v) => (
        <g key={v}>
          <path className={s.openGrid1} d={`M${L} ${V(v)}H${W - Rp}`} />
          <text className={m.axTick} x={W - Rp} y={V(v) - 4} textAnchor="end">
            {v}
          </text>
        </g>
      ))}
      {data.zones.map((z, i) => (
        <g key={z.id}>
          {i % 2 === 0 ? <rect className={l.band} x={X(z.start)} y={y0 - 4} width={X(z.end) - X(z.start)} height={10} /> : null}
          <path className={m.axis} d={`M${X(z.start)} ${y0 - 8}V${y0 + 10}`} />
          <path className={l.rule} d={`M${X(z.apex)} ${y0 - 4}V${V(z.vMinRef)}`} />
          <circle className={l.mark} cx={X(z.apex)} cy={V(z.vMinRef)} r={narrow ? 3 : 3.6} />
          <text
            className={m.rowName}
            x={X(z.apex)}
            y={y0 + (narrow ? 24 + rowOf(z.id) * 14 : 26 + rowOf(z.id) * 32)}
            textAnchor="middle"
            style={narrow ? { fontSize: 10.5 } : undefined}
          >
            Z{z.id}
          </text>
          {!narrow ? (
            <text className={m.rowSub} x={X(z.apex)} y={y0 + 40 + rowOf(z.id) * 32} textAnchor="middle">
              {z.name}
            </text>
          ) : null}
        </g>
      ))}
      {lines.map((x) => (
        <g key={x.label}>
          <path className={l.cut} d={`M${X(x.at)} ${40}V${y0 + 10}`} />
          <text className={l.cutLbl} x={X(x.at) + 5} y={48}>
            {x.label}
          </text>
        </g>
      ))}
      {narrow ? (
        <text className={m.axTick} x={W - Rp} y={H - 4} textAnchor="end">
          {fmt.n(data.ref.length, 0)} m
        </text>
      ) : null}
    </svg>
  );
}

function Reference({ data }: { data: M04Data }) {
  return (
    <section id="reference" className={s.scene} aria-labelledby="reference-h" data-scene="1">
      <SceneHead id="reference" title="One reference, ten zones">
        Two laps can be compared at the same place only if both are placed on one track coordinate. M04 builds that coordinate from{" "}
        {data.calib.laps} qualifying laps by {data.calib.drivers} drivers, leaving out both battle teams, then divides it into ten zones from
        the speed profile itself, not from the turn numbers.
      </SceneHead>

      <figure className={m.figure}>
        <ZoneStrip data={data} />
        <ZoneStrip data={data} narrow />
        <figcaption className={s.caption}>
          Zones from the committed zone table: a zone holds one speed minimum of the reference speed profile with at least 15&nbsp;km/h
          prominence, and its boundaries are the fastest points between minima. Dots are the reference minimum speed at its station, the
          slowest point of the median calibration lap, not a geometric apex. Burgundy lines are the official timing lines. Zones are labelled Z1
          to Z10, distinct from the circuit&apos;s turns T1 to T20.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          The reference is {fmt.n(data.ref.length, 1)}&nbsp;m long, {fmt.n(data.ref.pct, 2)}&nbsp;% short of the published{" "}
          {fmt.n(RECORD.publishedLengthM)}&nbsp;m. Elevation accounts for {fmt.n(data.ref.elevation, 1)}&nbsp;m of the {fmt.n(data.ref.shortfall, 1)}
          &nbsp;m; that the rest is a different centreline convention is a hypothesis M04 did not test. The positions follow a common model path
          (M02a), so the reference is a coordinate, not a racing line.
        </p>
        <p className={s.pull} data-reveal>
          Every corner difference in this chapter is a difference on this one coordinate.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function MinSpeeds({ data, narrow }: { data: M04Data; narrow?: boolean }) {
  const a = data.desc.filter((d) => d.driver === data.laps[0].driver);
  const b = data.desc.filter((d) => d.driver === data.laps[1].driver);
  const W = narrow ? 360 : 1000;
  const L = narrow ? 70 : 130;
  const Rp = narrow ? 40 : 110;
  const top = 34;
  const rowH = narrow ? 30 : 26;
  const H = top + data.zones.length * rowH + 28;
  const X = (v: number) => r1(L + ((v - 65) / 70) * (W - L - Rp));
  const ticks = narrow ? [70, 100, 130] : [70, 80, 90, 100, 110, 120, 130];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Sampled minimum speed per zone, km/h, ${data.laps[0].driver} against ${data.laps[1].driver}: ${data.zones.map((z, i) => `Z${z.id} ${a[i].minSpeed} and ${b[i].minSpeed}`).join("; ")}.`}
    >
      <text className={m.colHead} x={0} y={14}>
        Minimum speed, km/h
      </text>
      <text className={m.colHead} x={W} y={14} textAnchor="end">
        {narrow ? "Δ" : `Δ ${data.laps[0].driver} − ${data.laps[1].driver}`}
      </text>
      {ticks.map((t) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 6}V${top + data.zones.length * rowH - 6}`} />
          <text className={m.axTick} x={X(t)} y={H - 6} textAnchor="middle">
            {t}
          </text>
        </g>
      ))}
      {data.zones.map((z, i) => {
        const y = top + i * rowH + rowH / 2 - 4;
        const d = a[i].minSpeed - b[i].minSpeed;
        const big = Math.abs(d) >= 3;
        return (
          <g key={z.id}>
            <text className={big ? m.rowName : m.rowSub} x={0} y={y + 4}>
              Z{z.id}
              {narrow ? "" : ` · ${z.name}`}
            </text>
            <path className={big ? l.ruleStrong : l.rule} d={`M${X(a[i].minSpeed)} ${y}H${X(b[i].minSpeed)}`} />
            {/* The square is drawn larger than the circle so an equal minimum still shows both marks. */}
            <TeamMark role="B" x={X(b[i].minSpeed)} y={y} r={5} />
            <TeamMark role="A" x={X(a[i].minSpeed)} y={y} r={3.4} />
            <text className={big ? m.val : m.rowSub} x={W} y={y + 4} textAnchor="end">
              {d === 0 ? "0" : fmt.signed(d)}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

function AtlasScene({ data }: { data: M04Data }) {
  const [A, B] = drivers(data);
  const by = (code: string) => data.desc.filter((d) => d.driver === code);
  return (
    <section id="atlas" className={s.scene} aria-labelledby="atlas-h" data-scene="2">
      <SceneHead id="atlas" title="Corner by corner, what the samples show">
        Each zone is read in four phases: approach, entry to the minimum, exit to full throttle, and the straight that follows. A car sample
        arrives about every {data.sampling.median.toFixed(2)}&nbsp;s, so every braking or throttle event is a bracket between two samples, not a
        point. Choose a zone.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Atlas
          zones={data.zones}
          a={by(A.code)}
          b={by(B.code)}
          compare={data.compare}
          drivers={[A, B]}
          events={EVENTS}
          names={EVENT_NAME}
          start={8}
        />
        <figcaption className={s.caption}>
          Calculated from the committed descriptor and event-comparison tables: real FastF1 car telemetry for {A.code} lap{" "}
          {data.laps[0].lap} and {B.code} lap {data.laps[1].lap}, registered to the reference with method D. Brake is an on/off status, not
          pressure; throttle is the pedal channel, not torque. One lap pair from one development session.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <MinSpeeds data={data} />
        <MinSpeeds data={data} narrow />
        <figcaption className={s.caption}>
          The lowest sampled speed in each zone, km/h, observed in 1&nbsp;km/h steps; a parabola through each minimum and its neighbours moves it
          by at most 0.7&nbsp;km/h. Differences of 3&nbsp;km/h or more, one step per lap plus that sampling sensitivity, are drawn heavier. A
          higher minimum speed is not shown to gain time.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        The largest is at T16, onto the 1.8&nbsp;km run to the line: {RECORD.minRus[9]} against {RECORD.minLec[9]}&nbsp;km/h.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function EventMatrix({ data }: { data: M04Data }) {
  const W = 1000;
  const L = 170;
  const colW = (W - L) / data.zones.length;
  const top = 44;
  const rowH = 40;
  const H = top + EVENTS.length * rowH + 8;
  const resolved = data.compare.filter((c) => c.disjoint).length;
  return (
    <svg
      className={m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`${data.compare.length} event comparisons, seven events by ten zones; ${resolved} resolved under all four methods.`}
    >
      {data.zones.map((z, j) => (
        <g key={z.id}>
          <text className={m.colHead} x={L + j * colW + colW / 2} y={16} textAnchor="middle">
            Z{z.id}
          </text>
          <text className={m.colSub} x={L + j * colW + colW / 2} y={31} textAnchor="middle">
            {z.name}
          </text>
        </g>
      ))}
      {EVENTS.map((e, i) => {
        const y = top + i * rowH + rowH / 2;
        return (
          <g key={e}>
            <path className={s.openGrid1} d={`M${L - 6} ${y}H${W}`} />
            <text className={m.rowName} x={0} y={y + 4}>
              {EVENT_NAME[e]}
            </text>
            {data.zones.map((z, j) => {
              const c = data.compare.find((x) => x.zone === z.id && x.event === e)!;
              const cx = L + j * colW + colW / 2;
              if (c.n === 0) return <path key={z.id} className={m.axis} d={`M${cx - 5} ${y}H${cx + 5}`} />;
              if (!c.disjoint) return <circle key={z.id} className={l.markHollow} cx={cx} cy={y} r={4} />;
              return (
                <g key={z.id}>
                  <rect x={cx - colW / 2 + 4} y={y - 13} width={colW - 8} height={26} fill="var(--ink)" rx={1} />
                  <text x={cx} y={y + 4} textAnchor="middle" fill="var(--paper)" className={m.axTick} style={{ fill: "var(--paper)" }}>
                    {fmt.signed(Math.round(c.lo!))} to {fmt.signed(Math.round(c.hi!))}
                  </text>
                </g>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

function EventMatrixNarrow({ data }: { data: M04Data }) {
  const W = 360;
  const L = 62;
  const colW = (W - L) / EVENTS.length;
  const top = 64;
  const rowH = 26;
  const H = top + data.zones.length * rowH + 6;
  const SHORT: Record<string, string> = {
    lift: "Lift",
    brake_on: "Brake on",
    decel_onset: "Decel",
    min_speed: "Min",
    brake_off: "Brake off",
    pickup: "Pickup",
    full_throttle: "Full",
  };
  return (
    <svg className={m.narrow} viewBox={`0 0 ${W} ${H}`} role="img" aria-label={`${data.compare.length} event comparisons, ten zones by seven events; filled cells are resolved under all four methods.`}>
      {EVENTS.map((e, j) => (
        <text key={e} className={m.colSub} x={L + j * colW + colW / 2} y={top - 12} textAnchor="end" transform={`rotate(-40 ${L + j * colW + colW / 2} ${top - 12})`} style={{ fontSize: 10.5 }}>
          {SHORT[e]}
        </text>
      ))}
      {data.zones.map((z, i) => {
        const y = top + i * rowH + rowH / 2;
        return (
          <g key={z.id}>
            <text className={m.rowName} x={0} y={y + 4} style={{ fontSize: 11.5 }}>
              Z{z.id}
            </text>
            {EVENTS.map((e, j) => {
              const c = data.compare.find((x) => x.zone === z.id && x.event === e)!;
              const cx = L + j * colW + colW / 2;
              if (c.n === 0) return <path key={e} className={m.axis} d={`M${cx - 4} ${y}H${cx + 4}`} />;
              return c.disjoint ? (
                <rect key={e} x={cx - 8} y={y - 8} width={16} height={16} fill="var(--ink)" rx={1} />
              ) : (
                <circle key={e} className={l.markHollow} cx={cx} cy={y} r={3.6} />
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

function Events({ data }: { data: M04Data }) {
  const res = data.compare.filter((c) => c.disjoint);
  const [A] = drivers(data);
  const z = (id: number) => data.zones.find((x) => x.id === id)!;
  return (
    <section id="events" className={s.scene} aria-labelledby="events-h" data-scene="3">
      <SceneHead id="events" title="Seven events every method resolves">
        Seven events in ten zones give {data.compare.length} comparisons. An order counts as observed only when the two laps&apos; brackets
        are disjoint under all four registration methods. {res.length} pass; all {res.length} keep the same direction under every method.
      </SceneHead>

      <figure className={m.figure}>
        <EventMatrix data={data} />
        <EventMatrixNarrow data={data} />
        <figcaption className={s.caption}>
          From the committed event-comparison table. Filled cells are resolved, printed as the station difference {A.code} minus{" "}
          {data.laps[1].driver} in metres, its range over methods B, C, D and E-path (negative means {A.code}&apos;s event came earlier). Rings
          are brackets that overlap under at least one method; dashes are events one lap does not show. Metres along the reference, not time.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          At {z(2).name}, {A.code}&apos;s final lift came 16 to 20&nbsp;m earlier; at {z(6).name}, {A.code} released the brake 6 to 14&nbsp;m later.
          The other five are one complex, {z(8).name}, where the laps used different brake-application patterns: the final brake-on stations
          differ by 34 to 41&nbsp;m, and {A.code}&apos;s minimum, throttle pickup and full throttle all come later, by 7 to 25&nbsp;m.
        </p>
        <p className={s.pull} data-reveal>
          Everywhere else the brackets overlap, and no braking or throttle difference is claimed.
        </p>
      </div>

      <figure className={`${m.figure} ${l.block}`}>
      <div className={l.tableWrap} role="region" aria-label="Speed differences held over hundreds of metres, observed, interpolated between samples" tabIndex={0}>
        <table className={l.table}>
          <caption>Speed differences held over hundreds of metres, observed, interpolated between samples</caption>
          <Cols spans={[4, 2, 2, 2, 2]} />
          <thead>
            <tr>
              <th scope="col">Section</th>
              <th scope="col" className={l.num}>
                Station, m
              </th>
              <th scope="col" className={l.num}>
                {A.code}, km/h
              </th>
              <th scope="col" className={l.num}>
                {data.laps[1].driver}, km/h
              </th>
              <th scope="col" className={l.num}>
                Δv
              </th>
            </tr>
          </thead>
          <tbody>
            {RECORD.sustained.map((x) => (
              <tr key={x.section}>
                <th scope="row">{x.section}</th>
                <td className={l.num}>
                  {fmt.n(x.from)} to {fmt.n(x.to)}
                </td>
                <td className={l.num}>{x.rus}</td>
                <td className={l.num}>{x.lec}</td>
                <td className={l.num}>
                  {fmt.signed(x.dv)}
                  <span className={l.cellNote}>
                    {fmt.signed(x.lo)} to {fmt.signed(x.hi)}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <figcaption className={s.caption}>
        Report section 7.1. The official speed traps agree in direction: {data.laps[0].st} against {data.laps[1].st}&nbsp;km/h at the speed
        trap, {data.laps[0].fl} against {data.laps[1].fl} at the line. On the run to T1, {A.code} was in seventh gear and {data.laps[1].driver} in
        eighth: the difference is set before the timed lap begins. Speed on the straights may reflect 2026 energy deployment, which this data
        cannot observe.
      </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

const SW = 640;
const SH = 116;
const P = (u: number, v: number) => [r1(4 + 586 * u + 46 * v), r1(110 - 100 * v)] as const;
const plane = () => [P(0, 0), P(1, 0), P(1, 1), P(0, 1)].map((p) => p.join(",")).join(" ");

function MethodArt({ data, code }: { data: M04Data; code: string }) {
  const U = (ms: number) => 0.05 + (ms / 150) * 0.9;
  return (
    <>
      {[0, 50, 100, 150].map((t) => {
        const [ax, ay] = P(U(t), 0.06);
        const [bx, by] = P(U(t), 0.96);
        return (
          <g key={t}>
            <path className={m.sheetAxis} d={`M${ax} ${ay}L${bx} ${by}`} />
            <text className={m.sheetTick} x={ax + 3} y={ay - 3}>
              {t}
              {t === 150 ? " ms" : ""}
            </text>
          </g>
        );
      })}
      {data.methods.map((x, k) => {
        const on = x.code === code;
        const v = 0.24 + k * 0.19;
        const [x0, y0] = P(U(x.lo), v);
        const [x1, y1] = P(U(x.hi), v);
        const [cx, cy] = P(U(x.sd), v);
        return (
          <g key={x.code} opacity={on ? 1 : 0.32}>
            <path className={m.sheetAxis} d={`M${x0} ${y0}L${x1} ${y1}`} style={{ stroke: "var(--ink)", strokeWidth: on ? 1.6 : 1 }} />
            <circle className={m.sheetDot} cx={cx} cy={cy} r={on ? 3.2 : 2.2} />
            <text className={m.sheetTick} x={x1 + 6} y={y1 + 3}>
              {x.code}
            </text>
          </g>
        );
      })}
    </>
  );
}

function MsPerMetre({ narrow }: { narrow?: boolean }) {
  const W = narrow ? 360 : 1000;
  const L = narrow ? 34 : 50;
  const Rp = narrow ? 10 : 30;
  const H = narrow ? 210 : 220;
  const y0 = H - 34;
  const X = (kmh: number) => r1(L + ((kmh - 60) / 280) * (W - L - Rp));
  const Y = (ms: number) => r1(y0 - (ms / 60) * (y0 - 24));
  const f = (kmh: number) => 3600 / kmh;
  const d = Array.from({ length: 57 }, (_, i) => 60 + i * 5)
    .map((v, i) => `${i ? "L" : "M"}${X(v)} ${Y(f(v))}`)
    .join("");
  return (
    <svg className={narrow ? m.narrow : m.wide} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Time worth one metre of station error, ms, against speed: 40 ms at 90 km/h, 12 ms at 300 km/h.">
      <text className={m.colHead} x={0} y={14}>
        One metre of station error, in ms
      </text>
      {[0, 20, 40, 60].map((t) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${L} ${Y(t)}H${W - Rp}`} />
          <text className={m.axTick} x={L - 6} y={Y(t) + 4} textAnchor="end">
            {t}
          </text>
        </g>
      ))}
      {(narrow ? [100, 200, 300] : [60, 100, 150, 200, 250, 300, 340]).map((t, i, arr) => (
        <text key={t} className={m.axTick} x={X(t)} y={H - 10} textAnchor="middle">
          {t}
          {i === arr.length - 1 ? " km/h" : ""}
        </text>
      ))}
      <path className={l.trace} d={d} />
      {[90, 300].map((v) => (
        <g key={v}>
          <circle className={l.mark} cx={X(v)} cy={Y(f(v))} r={4} />
          <text className={m.val} x={v > 200 ? X(v) : X(v) + 8} y={Y(f(v)) - 10} textAnchor={v > 200 ? "middle" : "start"}>
            {Math.round(f(v))} ms at {v} km/h
          </text>
        </g>
      ))}
    </svg>
  );
}

function Limits({ data }: { data: M04Data }) {
  const pr = (c: string) => data.paired.find((x) => x.cmp === c)!;
  const D = data.methods.find((x) => x.code === "D")!;
  const sheets: { code: string; name: string; does: string; not: string }[] = [
    {
      code: "B",
      name: "B, speed-integrated distance",
      does: "Integrates wheel speed and rescales so the finish lands on the reference length.",
      not: "Anything between the start and the finish: the error grows through the lap.",
    },
    {
      code: "C",
      name: "C, projected positions",
      does: "Projects each position sample onto the reference and smooths it in time.",
      not: "The official timing lines: it is not anchored to them.",
    },
    {
      code: "D",
      name: "D, projection with a clock correction",
      does: "C plus a straight-line clock correction through the start, S1, S2 and the finish. The primary method, by convention.",
      not: `A validated advantage: at Baku it carries a ${fmt.signed(D.bias, 0)} ms mean bias at withheld lines.`,
    },
    {
      code: "E-path",
      name: "E-path, the full model",
      does: "A smoothing model with a curvature path term, near-hard anchored at the timing lines (M02b).",
      not: "Accuracy beyond D's that the paired test resolves.",
    },
  ];
  return (
    <section id="limits" className={s.scene} aria-labelledby="limits-h" data-scene="4">
      <SceneHead id="limits" title="Why the atlas gives places, not time">
        Every station comes from a reconstruction, and M04 runs four. Each was tested by refitting the Baku laps with one official timing
        line withheld and predicting when the car crossed it: {data.paired[0].n} predictions per method, against the official time.
      </SceneHead>

      <figure className={s.exploded}>
        <ol className={s.sheets} data-explode>
          {sheets.map((sh) => {
            const x = data.methods.find((y) => y.code === sh.code)!;
            return (
              <li key={sh.code} className={s.sheetRow} data-sheet>
                <svg className={s.sheet} viewBox={`0 0 ${SW} ${SH}`} role="img" aria-label={`Held-out SD for each method with its 95% interval; ${sh.code} highlighted: ${fmt.n(x.sd, 1)} ms [${fmt.n(x.lo, 1)}, ${fmt.n(x.hi, 1)}].`}>
                  <polygon className={s.sheetPlane} points={plane()} />
                  <MethodArt data={data} code={sh.code} />
                </svg>
                <span className={s.leader} aria-hidden="true" data-leader />
                <div className={s.note} data-note>
                  <p className={s.noteName}>{sh.name}</p>
                  <p className={s.noteUnit}>
                    held-out SD {fmt.n(x.sd, 1)} ms [{fmt.n(x.lo, 1)}, {fmt.n(x.hi, 1)}]
                  </p>
                  <p className={s.noteDoes}>{sh.does}</p>
                  <p className={s.noteNot}>
                    <span>Leaves open:</span> {sh.not}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
        <figcaption className={s.caption}>
          Calculated from the committed Baku held-out table: {RECORD.session}, real telemetry, laps of other teams&apos; drivers left out in
          turn. SD of the error at withheld official lines, ms, with driver-clustered bootstrap 95&nbsp;% intervals. Development evidence on the
          session being analysed, not independent validation. Paired against D: C {fmt.signed(pr("C - D").d, 1)}&nbsp;ms [
          {fmt.signed(pr("C - D").lo, 1)}, {fmt.signed(pr("C - D").hi, 1)}], E-path {fmt.signed(pr("E-path - D").d, 1)}&nbsp;ms [
          {fmt.signed(pr("E-path - D").lo, 1)}, {fmt.signed(pr("E-path - D").hi, 1)}]: unresolved. B {fmt.signed(pr("B - D").d, 1)}&nbsp;ms.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <MsPerMetre />
        <MsPerMetre narrow />
        <figcaption className={s.caption}>
          Analytic, not measured: a station error δσ moves the passing time by δt&nbsp;=&nbsp;δσ/v. The methods disagree by 10 to 23&nbsp;m in
          slow sections (report section 8.4), which at corner speeds is hundreds of milliseconds, far more than the methods&apos; differences in held-out SD.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          M04 also computed a model-dependent time difference along the lap and split it by zone. The check above puts D&apos;s error at a single
          withheld line at about {fmt.n(data.sigmaEpsMs, 0)}&nbsp;ms, and between the lines, where the methods disagree by metres at corner
          speed, nothing bounds it more tightly. Under the project&apos;s publication policy those zone allocations are <strong>Unavailable</strong>{" "}
          and are not shown. Figure M04-06, which draws them, stays in the research record.
        </p>
        <p className={s.pull} data-reveal>
          The atlas says where the laps differ. It does not say what each difference cost.
        </p>
      </div>

      <Originals
        slug="m04"
        figures={FIGURES}
        note="Original M04 research figures, unaltered. Each opens at full resolution. Figure M04-06, which draws a model-dependent time difference along the lap and by zone, remains in the research record and is not shown here."
      />
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

function ledger(data: M04Data): LedgerColumn[] {
  const [a, b] = data.laps;
  const big = RECORD.minRus.filter((v, i) => Math.abs(v - RECORD.minLec[i]) >= 3).length;
  return [
    {
      head: "Observed on this lap pair",
      items: [
        [`${a.driver} lap ${a.lap} against ${b.driver} lap ${b.lap}: exact sector differences −70, −414 and −353 ms; −837 ms over the lap.`, "M04 8.1"],
        ["Seven event orders resolved under all four methods: T2 lift, T7 brake release and five in T11–T12.", "M04 7.3"],
        [`Minimum speeds differ by 3 km/h or more in ${big === 6 ? "six" : big} zones, most at T16: 125 against 116 km/h.`, "M04 7.2"],
        ["Speed differences held over hundreds of metres, in the direction of the official speed traps.", "M04 7.1"],
      ],
    },
    {
      head: "Not established",
      items: [
        ["How much of the 837 ms any zone or corner contributed: model-dependent, Unavailable under policy.", "M04 8.2"],
        ["That any observed difference gained or lost time.", "M04 7.4"],
        ["Driving technique, style or cause, or whether the driver or the car made a difference.", "M04 7"],
        ["Which registration method is most accurate at Baku: the paired differences are unresolved.", "M04 8.3"],
      ],
    },
    {
      head: "Open limits",
      items: [
        ["One lap pair from one development session; a second pair, battle C, sits under yellow-flag context and stays in the record.", "M04 7.5"],
        [`${data.quality.lapsWithSuspect} of ${data.quality.laps} laps carry repeated-sample suspects, ${data.quality.suspectTotal} samples in all; ${a.driver}'s lap has ${data.sampling.suspectA}.`, "M04 10"],
        ["The reference is 0.71 % short of the published length; the centreline explanation is untested.", "M04 3.1"],
        ["Raw telemetry, the reference geometry and the corner markers are not redistributed.", "M04 2"],
      ],
    },
  ];
}

function Interpretation({ data }: { data: M04Data }) {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="5">
      <SceneHead id="interpretation" title="What one lap pair can show, and what it cannot">
        M04 places two laps on one coordinate and reads them corner by corner. It finds where the samples separate beyond their own
        uncertainty, and it declines to say what those separations were worth.
      </SceneHead>
      <Ledger columns={ledger(data)} />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M04Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m04"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m04" art={plateArt} />}
    >
      <Opening data={data} />
      <Reference data={data} />
      <AtlasScene data={data} />
      <Events data={data} />
      <Limits data={data} />
      <Interpretation data={data} />
      <NextScene
        index={6}
        slug="m04"
        lead="One lap each cannot separate a pattern from an ordinary variation between laps. The next chapter brings in every comparable qualifying lap of the same two drivers. Its question:"
        question="Which of these differences hold across repeated laps?"
        href="/research/m05"
        linkLabel="M05, corner dynamics and repeatability"
        data={
          <>
            {RECORD.session}: FastF1 3.9.2 car, position and timing data, session key {RECORD.sessionKey}; {data.sampling.carA} and{" "}
            {data.sampling.carB} car samples on the two laps. The chapter reads the committed M04 result tables unchanged.
          </>
        }
        status={<>Real telemetry, one lap pair, development evidence. Zone time allocation Unavailable, not shown.</>}
      />
    </ChapterShell>
  );
}
