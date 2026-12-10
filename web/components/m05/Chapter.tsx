/**
 * The M05 research chapter (/research/m05): seven scenes on the M01 chapter
 * system. The spread instrument (scene 02) and the motion shell are client
 * components; every other figure is drawn on the server.
 *
 * Sources: the committed, corrected M05 result tables (26 Nov 2026), read and
 * checked by facts.ts, and values stated in the M05 report (RECORD). Real
 * FastF1 telemetry: 8 RUS and 7 LEC eligible laps of 2026 Azerbaijan Grand
 * Prix qualifying; development evidence, not independently validated. No zone
 * or corner time is drawn or printed (publication policy v2.0: Unavailable):
 * figure M05-07, which draws model zone-time differences, stays in the record.
 */
import type { ReactNode } from "react";
import { ApexMarkInk } from "@/components/research-lab/ApexMarkInk";
import { ChapterShell } from "@/components/m01/ChapterShell";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import { Kind, LabPlate, Ledger, NextScene, Originals, SceneHead, type LedgerColumn } from "@/components/lab/Parts";
import l from "@/components/lab/lab.module.css";
import { RECORD, type Down, type M05Data } from "./facts";
import { Spread, type SpreadDescriptor } from "./Spread";

const r1 = (v: number) => Math.round(v * 10) / 10;
const lapTime = (ms: number) => `${Math.floor(ms / 60000)}:${((ms % 60000) / 1000).toFixed(3).padStart(6, "0")}`;

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "spread", label: "Within and between" },
  { id: "repeat", label: "What repeats" },
  { id: "downstream", label: "Onto the straight" },
  { id: "timing", label: "Timing" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M06" },
] as const;

/** Figure M05-07 (model zone-time differences against the 104 ms bound) is withheld; its route answers 404. */
export const FIGURES = [
  { file: "m05_01_dataset_audit.png", w: 3400, h: 2064, title: "M05-01: the lap cohort and its audit" },
  { file: "m05_02_repeatability_maps.png", w: 3400, h: 1624, title: "M05-02: within-driver speed variation around the lap" },
  { file: "m05_03_multilap_overlay.png", w: 3400, h: 2974, title: "M05-03: every eligible lap as a trace" },
  { file: "m05_04_entry_braking_minimum.png", w: 3800, h: 3064, title: "M05-04: approach, braking and minimum speed" },
  { file: "m05_05_corner_exit.png", w: 3800, h: 3064, title: "M05-05: corner exit and event support" },
  { file: "m05_06_exit_to_straight.png", w: 3800, h: 3254, title: "M05-06: from the exit onto the straight" },
] as const;

const DESCRIPTORS: SpreadDescriptor[] = [
  { key: "entry_speed_max_kmh", label: "Approach speed", unit: "km/h", kind: "Measured: highest sample before deceleration", dp: 0 },
  { key: "approach_ref_speed_kmh", label: "Entry speed", unit: "km/h", kind: "Interpolated at the reference entry", dp: 1 },
  { key: "brake_on", label: "Final brake on", unit: "m", kind: "Bracketed station", relative: true, dp: 1 },
  { key: "min_speed_kmh", label: "Minimum speed", unit: "km/h", kind: "Measured: lowest sample", dp: 1 },
  { key: "gear_at_min", label: "Gear at minimum", unit: "gear", kind: "Measured at the lowest-speed sample", dp: 1 },
  { key: "exit_ref_speed_kmh", label: "Exit speed", unit: "km/h", kind: "Interpolated at the reference exit", dp: 1 },
  { key: "exit_accel_ms2", label: "Exit acceleration", unit: "m/s²", kind: "Derived in time, registration-free", dp: 2 },
  { key: "end_speed_kmh", label: "Zone-end speed", unit: "km/h", kind: "Interpolated at the zone end", dp: 1 },
];

const C = RECORD.colour;

function TeamMark({ role, x, y, r = 4.4, hollow }: { role: "A" | "B"; x: number; y: number; r?: number; hollow?: boolean }) {
  const c = C[role];
  const paint = hollow ? { fill: "var(--paper)", stroke: c, strokeWidth: 1.4 } : { fill: c, stroke: "var(--paper)", strokeWidth: 1 };
  return role === "A" ? <circle cx={x} cy={y} r={r} {...paint} /> : <rect x={x - r + 0.4} y={y - r + 0.4} width={2 * r - 0.8} height={2 * r - 0.8} {...paint} />;
}

/* ------------------------------------------------------------ scene 01 */

function LapStrip({ data, narrow }: { data: M05Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 34 : 80;
  const Rp = narrow ? 12 : 30;
  const segs = ["Q1", "Q2", "Q3"];
  const top = 20;
  const rowH = narrow ? 58 : 46;
  const H = top + segs.length * rowH + 34;
  const X = (ms: number) => r1(L + ((ms - 102300) / 3300) * (W - L - Rp));
  const ticks = narrow ? [102500, 104000, 105500] : [102500, 103000, 103500, 104000, 104500, 105000, 105500];
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`The 15 eligible lap times: ${data.laps.map((x) => `${x.driver} lap ${x.lap} ${x.segment} ${lapTime(x.ms)}`).join("; ")}.`}
    >
      {ticks.map((t) => (
        <g key={t}>
          <path className={s.openGrid1} d={`M${X(t)} ${top - 8}V${top + segs.length * rowH - 6}`} />
          <text className={m.axTick} x={X(t)} y={H - 8} textAnchor="middle">
            {lapTime(t)}
          </text>
        </g>
      ))}
      {segs.map((seg, k) => {
        const y = top + k * rowH + rowH / 2 - 4;
        const laps = data.laps.filter((x) => x.segment === seg);
        return (
          <g key={seg}>
            <text className={m.rowName} x={0} y={y + 4}>
              {seg}
            </text>
            {laps.map((x) => {
              const role = x.driver === "RUS" ? "A" : "B";
              const yy = y + (role === "A" ? -7 : 7);
              const pair = (x.driver === "RUS" && x.lap === 25) || (x.driver === "LEC" && x.lap === 22);
              return (
                <g key={`${x.driver}${x.lap}`}>
                  <TeamMark role={role} x={X(x.ms)} y={yy} r={pair ? 5.4 : 4.2} />
                  {pair ? (
                    // RUS's label sits to the left; LEC's goes below, clear of LEC's neighbouring Q3 lap.
                    <text
                      className={m.rowSub}
                      x={role === "A" ? X(x.ms) - 9 : X(x.ms)}
                      y={role === "A" ? yy + 4 : yy + 19}
                      textAnchor={role === "A" ? "end" : "middle"}
                      style={narrow ? { fontSize: 10.5 } : undefined}
                    >
                      {narrow ? `M04 ${x.driver}` : `M04 lap, ${x.driver} ${x.lap}`}
                    </text>
                  ) : null}
                </g>
              );
            })}
          </g>
        );
      })}
    </svg>
  );
}

function Opening({ data }: { data: M05Data }) {
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m05-title" data-scene="0">
      <div className={s.openGrid}>
        <div>
          <h1 id="m05-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M05</span> <span className={s.titleText}>Corner dynamics and repeatability</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{RECORD.question}</p>
            <footer>Research question, as recorded in the M05 chapter</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Laps</dt>
            <dd>
              <span className={s.factValue}>8 + 7</span>
              <span className={s.factSub}>
                eligible laps of RUS and LEC, of {RECORD.inSession.RUS} and {RECORD.inSession.LEC} run, all on soft tyres <Kind>Pre-registered rules</Kind>
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Contrasts</dt>
            <dd>
              <span className={s.factValue}>
                {data.exceeds.length} of {data.tested}
              </span>
              <span className={s.factSub}>descriptor and zone contrasts in which every lap of one driver lies beyond every lap of the other</span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Removed</dt>
            <dd>
              <span className={s.factValue}>
                {RECORD.removed.RUS} + {RECORD.removed.LEC}
              </span>
              <span className={s.factSub}>frozen car-feed samples taken out before registration, as unknown</span>
            </dd>
          </div>
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Corner timing</dt>
            <dd>
              <span className={s.factValue}>Unavailable</span>
              <span className={s.factSub}>no zone time separates; none is shown</span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          <LapStrip data={data} />
          <LapStrip data={data} narrow />
        </div>
        <figcaption className={s.caption}>
          Official lap times of the 15 eligible laps, {RECORD.session}, by segment: RUS circles, LEC squares; the larger marks are the pole
          pair M04 compared. Laps get quicker through the session, so segments are not equivalent conditions. M04&apos;s pair is one lap
          from each driver&apos;s spread.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

function SpreadScene({ data }: { data: M05Data }) {
  return (
    <section id="spread" className={s.scene} aria-labelledby="spread-h" data-scene="1">
      <SceneHead id="spread" title="Within one driver, between two">
        A single lap is one draw from a driver&apos;s own spread. M05 sets each driver&apos;s laps side by side, zone by zone, and asks whether
        the two spreads separate completely. Choose a measure and a zone.
      </SceneHead>

      <figure className={s.instrumentFigure}>
        <Spread
          contrasts={data.contrasts}
          descriptors={DESCRIPTORS}
          drivers={[
            { code: "RUS", team: "Mercedes", colour: C.A, role: "A" },
            { code: "LEC", team: "Ferrari", colour: C.B, role: "B" },
          ]}
          start={{ descriptor: "min_speed_kmh", zone: 10 }}
        />
        <figcaption className={s.caption}>
          Calculated from the committed contrast and verdict tables: real FastF1 telemetry, 8 RUS and 7 LEC laps, registered with method D;
          the verdict also requires the same separation under methods B, C and E-path. Development evidence from one session. Brake is an
          on/off status and throttle a pedal channel; neither is force or torque.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        At T16 the pole lap&apos;s 125&nbsp;km/h was RUS&apos;s fastest of eight. His median minimum is 5&nbsp;km/h above LEC&apos;s, and the
        laps overlap.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function GearRpm({ data, narrow }: { data: M05Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1000;
  const L = narrow ? 40 : 60;
  const Rp = narrow ? 14 : 200;
  const top = 22;
  const H = narrow ? 260 : 270;
  const y0 = H - 40;
  const X = (rpm: number) => r1(L + ((rpm - 8000) / 3200) * (W - L - Rp));
  const Y = (kmh: number) => r1(y0 - ((kmh - 112) / 15) * (y0 - top));
  const pts = data.t16;
  return (
    <svg
      className={narrow ? m.narrow : m.wide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`T16, lowest-speed sample of each lap: RUS in third gear on all 8 laps at 8,375 to 8,918 rpm; LEC in second on all 7 at 10,352 to 10,917 rpm. Team-mates HAM and ANT in second.`}
    >
      {[115, 120, 125].map((v) => (
        <g key={v}>
          <path className={s.openGrid1} d={`M${L} ${Y(v)}H${W - Rp}`} />
          <text className={m.axTick} x={L - 6} y={Y(v) + 4} textAnchor="end">
            {v}
          </text>
        </g>
      ))}
      <text className={m.colHead} x={0} y={12}>
        Lowest speed, km/h
      </text>
      {(narrow ? [8500, 9500, 10500] : [8000, 8500, 9000, 9500, 10000, 10500, 11000]).map((t, i, a) => (
        <text key={t} className={m.axTick} x={X(t)} y={H - 12} textAnchor="middle">
          {fmt.n(t)}
          {i === a.length - 1 ? " rpm" : ""}
        </text>
      ))}
      <path className={m.axis} d={`M${L} ${y0 + 8}H${W - Rp}`} />
      {pts.map((p) => {
        const role = p.driver === "RUS" || p.driver === "ANT" ? "A" : "B";
        return <TeamMark key={`${p.driver}${p.lap}`} role={role} x={X(p.rpm)} y={Y(p.minSpeed)} r={4.2} hollow={p.group !== "M05 cohort"} />;
      })}
      <text className={m.val} x={X(8650)} y={Y(126.6)} textAnchor="middle">
        RUS, 3rd gear
      </text>
      <text className={m.val} x={X(10600)} y={Y(121.6)} textAnchor="middle">
        LEC, 2nd gear
      </text>
      {!narrow ? (
        <text className={m.rowSub} x={W - Rp + 14} y={Y(118)}>
          <tspan x={W - Rp + 14}>Hollow: team-mates,</tspan>
          <tspan x={W - Rp + 14} dy={15}>HAM (Ferrari) and</tspan>
          <tspan x={W - Rp + 14} dy={15}>ANT (Mercedes), 2nd</tspan>
        </text>
      ) : null}
    </svg>
  );
}

function Repeat({ data }: { data: M05Data }) {
  const ex = (z: number, d: string) => data.exceeds.find((c) => c.zone === z && c.descriptor === d)!;
  const rows: { obs: string; detail: string; contrasts: string }[] = [
    {
      obs: "Lap start",
      detail: `LEC about 10 km/h faster before T1 on every lap: approach ${fmt.n(ex(1, "entry_speed_max_kmh").a!.med)} against ${fmt.n(ex(1, "entry_speed_max_kmh").b!.med)} km/h (medians). Set before the timed lap; the preparation lap and energy use are not observed.`,
      contrasts: "T1 approach, entry speed, speed drop",
    },
    {
      obs: "The ends of two runs",
      detail: `RUS 8 to 11 km/h faster at the ends of the runs into T2 and into T15: ${fmt.signed(ex(1, "end_speed_kmh").delta, 1)} and ${fmt.signed(ex(8, "end_speed_kmh").delta, 1)} km/h at the zone ends.`,
      contrasts: "T1 zone end, T2 entry and approach, T11–T12 zone end, T2 speed drop",
    },
    {
      obs: "T15 approach",
      detail: `RUS's highest sampled speed before deceleration is ${fmt.n(Math.abs(ex(9, "entry_speed_max_kmh").delta))} km/h higher (medians). Not the speed at brake application; the minima overlap.`,
      contrasts: "T15 approach, speed drop",
    },
    {
      obs: "T16 gear",
      detail: "RUS in 3rd gear at the minimum on all 8 laps, LEC in 2nd on all 7; engine speed about 1,900 rpm apart.",
      contrasts: "T16 gear at minimum",
    },
  ];
  return (
    <section id="repeat" className={s.scene} aria-labelledby="repeat-h" data-scene="2">
      <SceneHead id="repeat" title="Four observations that repeat">
        Eleven contrasts separate under all four methods, and every one keeps its sign in Q1, Q2 and Q3. Several measure the same stretch of
        track, so the eleven reduce to four repeated observations. None is a braking point, a minimum speed or an exit event.
      </SceneHead>

      <figure className={m.figure}>
        <div className={l.tableWrap}>
          <table className={l.table}>
            <caption>The eleven contrasts, read as four observations</caption>
            <thead>
              <tr>
                <th scope="col">Observation</th>
                <th scope="col">What repeats</th>
                <th scope="col">Contrasts</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.obs}>
                  <th scope="row">{r.obs}</th>
                  <td>{r.detail}</td>
                  <td>
                    <span className={l.cellNote}>{r.contrasts}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <figcaption className={s.caption}>
          From the committed verdict table, method D medians. Every lap of one driver lies beyond every lap of the other, under B, C, D and
          E-path. Observable behaviours of these two car and driver combinations in this session: not shown to cause any time difference, and
          not separable into car, power unit and driver.
        </figcaption>
      </figure>

      <figure className={`${m.figure} ${l.block}`}>
        <GearRpm data={data} />
        <GearRpm data={data} narrow />
        <figcaption className={s.caption}>
          T16, each lap&apos;s lowest-speed sample: engine speed against speed, measured, from the committed T16 table. Filled marks are the
          M05 laps; hollow marks are team-mates&apos; push laps, descriptive context outside the cohort (ANT has one). The measured gear ratios
          differ by only 0.5 to 4&nbsp;% between the cars, so the engine-speed gap comes mainly from the gear chosen. Energy harvest and
          deployment are not observed; nothing here shows a gear was chosen for either.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          Under the relabelling reference, which assigns the driver labels to the 15 laps in every possible way, the mean count of such
          contrasts is {data.chance.all.mean.toFixed(3)} ({fmt.n(data.chance.all.n)} relabellings) and {data.chance.seg.mean.toFixed(3)} within
          segments. That is descriptive: laps in one run share a tyre set and conditions, so they are not exchangeable. Taking the run as the
          unit leaves six, and the observed count reaches the floor of {RECORD.runFloor.unrestricted}.
        </p>
        <p className={s.pull} data-reveal>
          One session cannot carry stronger inferential evidence than that.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function DownPanel({ rows, narrow }: { rows: Down[]; narrow?: boolean }) {
  const W = narrow ? 360 : 560;
  const L = 44;
  const Rp = 12;
  const top = 30;
  const H = 250;
  const y0 = H - 46;
  const ds = rows.map((r) => r.d);
  const X = (i: number) => r1(L + 20 + (i / Math.max(1, ds.length - 1)) * (W - L - Rp - 40));
  const rel = rows.map((r) => (r.a && r.b ? (r.a.med + r.b.med) / 2 : 0));
  const vals = rows.flatMap((r, i) => (r.a && r.b ? [r.a.min - rel[i], r.a.max - rel[i], r.b.min - rel[i], r.b.max - rel[i]] : []));
  const lim = Math.max(8, Math.ceil(Math.max(...vals.map(Math.abs)) / 4) * 4);
  const Y = (v: number) => r1(top + ((lim - v) / (2 * lim)) * (y0 - top));
  const z = rows[0];
  const cls = z.zone === 10 ? "emerges" : "unresolved";
  return (
    <svg
      className={l.panel}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label={`Z${z.zone} ${z.zoneName}: speed after the reference exit, each driver's laps relative to the midpoint of the two medians. ${rows
        .map((r) => `${r.d} m ${r.verdict}`)
        .join("; ")}. Class: ${cls}.`}
    >
      <text className={m.colHead} x={0} y={14}>
        Z{z.zone} · {z.zoneName}
      </text>
      <text className={cls === "emerges" ? m.val : m.rowSub} x={W - Rp} y={14} textAnchor="end">
        {cls}
      </text>
      {[-lim, 0, lim].map((v) => (
        <g key={v}>
          <path className={v === 0 ? m.axis : s.openGrid1} d={`M${L} ${Y(v)}H${W - Rp}`} />
          <text className={m.axTick} x={L - 6} y={Y(v) + 4} textAnchor="end">
            {v > 0 ? "+" : v < 0 ? "−" : ""}
            {Math.abs(v)}
          </text>
        </g>
      ))}
      {rows.map((r, i) => (
        <g key={r.d}>
          <text className={m.axTick} x={X(i)} y={H - 26} textAnchor="middle">
            {r.d === 0 ? "exit" : `+${r.d}`}
          </text>
          {/* Only stations the record supports are drawn: an "unsupported" station shows no bars even where medians exist. */}
          {r.a && r.b && r.verdict !== "unsupported" && r.verdict !== "too few laps" ? (
            <>
              {([
                [r.a, "A", -5],
                [r.b, "B", 5],
              ] as const).map(([g, role, dx]) => (
                <g key={role}>
                  <path d={`M${X(i) + dx} ${Y(g.min - rel[i])}V${Y(g.max - rel[i])}`} stroke={C[role]} strokeWidth={r.verdict === "exceeds" ? 4 : 3} opacity={r.verdict === "exceeds" ? 0.75 : 0.4} strokeLinecap="round" />
                  <TeamMark role={role} x={X(i) + dx} y={Y(g.med - rel[i])} r={3.4} />
                </g>
              ))}
              {r.verdict === "exceeds" ? (
                <text className={m.val} x={X(i)} y={top - 4} textAnchor="middle" style={{ fontSize: 11 }}>
                  separates
                </text>
              ) : null}
            </>
          ) : (
            <text className={m.rowSub} x={X(i)} y={Y(0) - 8} textAnchor="middle" style={{ fontSize: 10.5 }}>
              {r.verdict === "too few laps" ? "too few" : "unsupported"}
            </text>
          )}
        </g>
      ))}
      <text className={m.axTick} x={W - Rp} y={H - 8} textAnchor="end">
        m after the reference exit
      </text>
    </svg>
  );
}

function Downstream({ data }: { data: M05Data }) {
  const zones = [10, 8, 2];
  const t400 = data.down.find((x) => x.zone === 10 && x.d === 400)!;
  return (
    <section id="downstream" className={s.scene} aria-labelledby="downstream-h" data-scene="3">
      <SceneHead id="downstream" title="From the corner exit onto the straight">
        Three zones are followed by at least 300&nbsp;m of full throttle. At pre-set distances after each exit, M05 compares every lap&apos;s
        speed. The question is whether a difference at the exit is carried down the straight.
      </SceneHead>

      <figure className={m.figure}>
        <div className={l.figGrid}>
          {zones.map((z) => (
            <DownPanel key={z} rows={data.down.filter((x) => x.zone === z)} />
          ))}
        </div>
        <figcaption className={s.caption}>
          From the committed downstream tables, method D: each driver&apos;s laps (bar) and median (mark) at fixed distances after the
          reference exit, km/h relative to the midpoint of the two medians. Speeds are interpolated between measured samples; a station is
          unsupported where the nearest sample is over 60&nbsp;m away or the bracketing samples straddle removed data.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          After T16, LEC is quicker at the exit, and 400&nbsp;m later every RUS lap is faster than every LEC lap:{" "}
          {t400.a!.min.toFixed(1)} to {t400.a!.max.toFixed(1)} against {t400.b!.min.toFixed(1)} to {t400.b!.max.toFixed(1)}&nbsp;km/h, in every
          segment and under every method. That includes RUS&apos;s slowest exit of all fifteen laps. The difference emerges on the straight; its
          cause is not identified. After T11–T12, RUS&apos;s car feed is frozen 50 to 100&nbsp;m on, and the 200&nbsp;m station separates under
          three methods, not four: unresolved.
        </p>
        <p className={s.pull} data-reveal>
          No corner exit is shown to produce a downstream time gain.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 05 */

function SectorStrip({ data, narrow }: { data: M05Data; narrow?: boolean }) {
  const W = narrow ? 360 : 1200;
  const L = narrow ? 40 : 90;
  const Rp = narrow ? 12 : 140;
  const top = 16;
  const rowH = narrow ? 48 : 42;
  const items = [
    { k: 0, name: "S1", key: "sector1_ms" },
    { k: 1, name: "S2", key: "sector2_ms" },
    { k: 2, name: "S3", key: "sector3_ms" },
  ];
  const H = top + items.length * rowH + 32;
  const X = (ms: number) => r1(L + ((ms + 600) / 1400) * (W - L - Rp));
  const med = (xs: number[]) => {
    const v = [...xs].sort((a, b) => a - b);
    return v.length % 2 ? v[v.length >> 1] : (v[v.length / 2 - 1] + v[v.length / 2]) / 2;
  };
  return (
    <svg className={narrow ? m.narrow : m.wide} viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Official sector times of the 15 laps, ms relative to LEC's median in each sector. The two drivers' laps overlap in every sector.">
      {(narrow ? [-400, 0, 400] : [-600, -400, -200, 0, 200, 400, 600]).map((t, i, a) => (
        <g key={t}>
          <path className={t === 0 ? m.axis : s.openGrid1} d={`M${X(t)} ${top - 6}V${top + items.length * rowH - 6}`} />
          <text className={m.axTick} x={X(t)} y={H - 8} textAnchor="middle">
            {t > 0 ? "+" : t < 0 ? "−" : ""}
            {Math.abs(t)}
            {i === a.length - 1 ? " ms" : ""}
          </text>
        </g>
      ))}
      {items.map((it, j) => {
        const y = top + j * rowH + rowH / 2 - 4;
        const lec = med(data.laps.filter((x) => x.driver === "LEC").map((x) => x.s[it.k]));
        const v = data.sectors.find((x) => x.key === it.key)!;
        return (
          <g key={it.name}>
            <text className={m.rowName} x={0} y={y + 4}>
              {it.name}
            </text>
            {data.laps.map((x) => (
              <TeamMark key={`${x.driver}${x.lap}`} role={x.driver === "RUS" ? "A" : "B"} x={X(x.s[it.k] - lec)} y={y + (x.driver === "RUS" ? -6 : 6)} r={3.8} />
            ))}
            {!narrow ? (
              <text className={m.rowSub} x={W - Rp + 14} y={y + 4}>
                Δ {fmt.signed(v.delta, 0)} ms, {v.verdict}
              </text>
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

function Timing({ data }: { data: M05Data }) {
  const s2 = (d: string) => data.lineC.find((x) => x.line === "S2" && x.driver === d)!;
  const sec = (k: string) => data.sectors.find((x) => x.key === k)!;
  return (
    <section id="timing" className={s.scene} aria-labelledby="timing-h" data-scene="4">
      <SceneHead id="timing" title="More laps, and still no corner time">
        The exact official sectors are the only timing that needs no model. Across fifteen laps they lean to RUS in S2 and S3 in every segment,
        but each driver&apos;s own laps vary by as much, so no sector separates.
      </SceneHead>

      <figure className={m.figure}>
        <SectorStrip data={data} />
        <SectorStrip data={data} narrow />
        <figcaption className={s.caption}>
          Official sector times of every eligible lap, ms relative to LEC&apos;s median in that sector: RUS circles, LEC squares. Exact
          timing, no model. Median differences, RUS minus LEC: S1 {fmt.signed(sec("sector1_ms").delta, 0)}, S2 {fmt.signed(sec("sector2_ms").delta, 0)}, S3{" "}
          {fmt.signed(Math.sign(sec("sector3_ms").delta) * Math.round(Math.abs(sec("sector3_ms").delta)), 0)}&nbsp;ms. Conditions improve through the session; a post-hoc adjustment for that
          changes no verdict.
        </figcaption>
      </figure>

      <div className={s.twoCol}>
        <p data-reveal>
          Within a zone, a model-dependent time would have to clear {RECORD.boundMs}&nbsp;ms, the screen set by the held-out error, and none
          does. The repeated laps also expose why: the registration methods disagree with one another differently for each driver. At the
          official S2 line, where the true station is known, the positions-only method places LEC a median {fmt.n(s2("LEC").med, 1)}&nbsp;m past
          the line and RUS {fmt.n(s2("RUS").med, 1)}&nbsp;m. Errors that differ by driver do not average away. Under the project&apos;s
          publication policy, zone times are <strong>Unavailable</strong> and are not shown.
        </p>
        <p className={s.pull} data-reveal>
          The binding constraint is registration accuracy, not the number of laps.
        </p>
      </div>

      <Originals
        slug="m05"
        figures={FIGURES}
        note="Original M05 research figures, as corrected on 26 November 2026, unaltered. Each opens at full resolution. Figure M05-07, which draws model-dependent zone-time differences, remains in the research record and is not shown here."
      />
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

function ledger(): LedgerColumn[] {
  return [
    {
      head: "Repeated across laps",
      items: [
        ["LEC about 10 km/h faster before T1; RUS 8 to 11 km/h faster at the ends of the runs into T2 and T15.", "M05 4.1"],
        ["RUS's highest sampled speed before deceleration into T15 is 9 km/h higher.", "M05 4.1"],
        ["RUS in 3rd gear at the T16 minimum on all 8 laps, LEC in 2nd on all 7.", "M05 4.5"],
        ["400 m after T16, every RUS lap faster than every LEC lap.", "M05 5"],
      ],
    },
    {
      head: "Not established",
      items: [
        ["Any braking-point, minimum-speed or exit-event difference: all overlap.", "M05 4.2 to 4.4"],
        ["The lean towards LEC in exit speed: within the size of driver-specific station offsets.", "M05 4.4"],
        ["Any corner or zone time difference: none clears the 104 ms screen.", "M05 6.2"],
        ["A driver difference, or any cause: labels are tied to different cars, teams and power units.", "M05 4"],
      ],
    },
    {
      head: "Open limits and corrections",
      items: [
        ["One session, two drivers; laps in one run share a tyre set, so the run is closer to the unit of replication.", "M05 4, 9"],
        ["Corrected 26 November 2026: frozen car-feed frames removed before registration; the T11–T12 downstream result and a braking observation withdrawn.", "M05 13"],
        ["Energy harvest, deployment and battery state are not observed.", "M05 4.5"],
        ["Tyre temperature, wear and traffic are not observed.", "M05 2"],
      ],
    },
  ];
}

function Interpretation() {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="5">
      <SceneHead id="interpretation" title="What repeats, and what one lap could not tell">
        M05 shows which behaviours repeat across laps, and that several single-lap differences in M04 were within ordinary lap-to-lap variation.
        It also shows that local time gains still cannot be measured in this data.
      </SceneHead>
      <Ledger columns={ledger()} />
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

export function Chapter({ data, plateArt }: { data: M05Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      chapter="m05"
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<LabPlate slug="m05" art={plateArt} />}
      mark={<ApexMarkInk id="m05c-mark" className={s.wordmark} />}
    >
      <Opening data={data} />
      <SpreadScene data={data} />
      <Repeat data={data} />
      <Downstream data={data} />
      <Timing data={data} />
      <Interpretation />
      <NextScene
        index={6}
        slug="m05"
        lead="Repeated laps leave registration error as the binding constraint. The next chapter measures that error against official timing lines across twelve circuits. Its question:"
        question="How accurately do telemetry-derived passing times reproduce official timing-line intervals across circuits?"
        href="/research/m06"
        linkLabel="M06, registration accuracy"
        data={
          <>
            {RECORD.session}: FastF1 3.9.2 car, position and timing data for every RUS and LEC lap, audited under rules fixed before any
            descriptor was computed. The chapter reads the committed, corrected M05 result tables unchanged.
          </>
        }
        status={<>Real telemetry, one session, development evidence; not independently validated. Zone time allocation Unavailable, not shown.</>}
      />
    </ChapterShell>
  );
}
