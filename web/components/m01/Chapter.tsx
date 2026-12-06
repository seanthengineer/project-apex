/**
 * The M01 research chapter (/research/m01): seven scenes, rendered on
 * the server from the checked extract (facts.ts). Only the instrument (scene
 * 04) and the motion shell are client components.
 *
 * Kinds of value, kept apart on the page and tagged where they appear:
 *   OFFICIAL      official timing (lap times, the 0.012 s gap);
 *   TELEMETRY     provider-reported samples (FastF1 car and position feeds);
 *   CALCULATED    arithmetic on those samples (distance estimates, intervals);
 *   INTERPOLATED  figure 03's speed-on-position estimate (labelled, never a sample);
 *   INTERPRETATION the chapter's reading, taken from the two M01 READMEs.
 * The isometric sheets of scene 02 are an explanatory arrangement; every mark
 * on them is a measured sample drawn where it was recorded.
 */
import Link from "next/link";
import Image from "next/image";
import type { ReactNode } from "react";
import { ApexMarkInk } from "@/components/research-lab/ApexMarkInk";
import { COLOUR, README, fmt, type LapRecord, type M01Data } from "./facts";
import { Instrument } from "./Instrument";
import { ChapterShell } from "./ChapterShell";
import s from "./chapter.module.css";

const r1 = (v: number) => Math.round(v * 10) / 10;

/** The full M01 research record. The repository is private for now; the link works once it is public. */
const M01_RECORD = "https://github.com/seanthengineer/project-apex/blob/main/research/m01/README.md";

export const SCENES = [
  { id: "opening", label: "Opening" },
  { id: "anatomy", label: "Anatomy of a lap" },
  { id: "distance", label: "Distance" },
  { id: "telemetry", label: "Telemetry" },
  { id: "resolution", label: "Resolution" },
  { id: "interpretation", label: "Interpretation" },
  { id: "next", label: "Toward M02" },
] as const;

export const FIGURES = [
  { file: "01_speed_vs_distance.png", w: 1950, h: 900, title: "Speed against estimated driven distance" },
  { file: "02_throttle_brake.png", w: 1950, h: 1050, title: "Throttle and brake status" },
  { file: "03_track_map_speed.png", w: 2100, h: 960, title: "Telemetry path coloured by speed" },
  { file: "04_gear.png", w: 1950, h: 975, title: "Gear selection" },
  { file: "05_overview_dashboard.png", w: 1950, h: 1950, title: "Car telemetry overview" },
] as const;

function Kind({ children }: { children: ReactNode }) {
  return <span className={s.kind}>{children}</span>;
}

/* ------------------------------------------------------------ scene 01 */

function speedPath(lap: LapRecord, W: number, H: number) {
  const X = (d: number) => (d / 5800) * W;
  const Y = (v: number) => H - ((v - 70) / 260) * H;
  return lap.car.distance.map((d, i) => `${i ? "L" : "M"}${r1(X(d))} ${r1(Y(lap.car.speed[i]))}`).join("");
}

function Opening({ data }: { data: M01Data }) {
  const [ver, nor] = data.laps;
  return (
    <section id="opening" className={`${s.scene} ${s.opening}`} aria-labelledby="m01-title" data-scene="0">
      <div className={s.openGrid}>
        <div className={s.openLead}>
          <h1 id="m01-title" className={s.title} data-intro="lead">
            <span className={s.numeral}>M01</span>{" "}
            <span className={s.titleText}>First telemetry comparison</span>
          </h1>
          <blockquote className={s.question} data-intro="support">
            <p>{README.question}</p>
            <footer>Research question, as recorded in the M01 chapter</footer>
          </blockquote>
        </div>
        <dl className={s.facts} data-intro="facts">
          <div className={s.fact}>
            <dt>Session</dt>
            <dd>
              2025 Japanese Grand Prix qualifying
              <span className={s.factSub}>Suzuka Circuit</span>
            </dd>
          </div>
          {[ver, nor].map((lap) => (
            <div key={lap.driver} className={s.fact}>
              <dt>
                <span className={s.swatch} style={{ background: COLOUR[lap.driver] }} data-shape={lap.driver} aria-hidden="true" />
                {lap.driver === "VER" ? "Max Verstappen" : "Lando Norris"}
              </dt>
              <dd>
                <span className={s.factValue}>{README[lap.driver].time}</span>
                <span className={s.factSub}>
                  lap {lap.lap}, {lap.compound.toLowerCase()} tyres <Kind>Official timing</Kind>
                </span>
              </dd>
            </div>
          ))}
          <div className={`${s.fact} ${s.factGap}`}>
            <dt>Official gap</dt>
            <dd>
              <span className={s.factValue}>+0.012 s</span>
              <span className={s.factSub}>
                NOR minus VER, NOR slower <Kind>Official timing</Kind>
              </span>
            </dd>
          </div>
          <div className={s.fact}>
            <dt>Telemetry</dt>
            <dd>
              {README.VER.car} car samples per lap
              <span className={s.factSub}>
                {README.VER.pos} and {README.NOR.pos} position samples, FastF1 3.9.2 <Kind>Provider telemetry</Kind>
              </span>
            </dd>
          </div>
        </dl>
      </div>

      <figure className={s.openFigure} data-intro="figure">
        <div className={s.openTraces}>
          {[100, 200, 300].map((v) => (
            <span key={v} className={s.openAxis} style={{ top: `${r1(100 - ((v - 70) / 260) * 100)}%` }} aria-hidden="true">
              {v}
              {v === 300 ? " km/h" : ""}
            </span>
          ))}
          <svg viewBox="0 0 1200 170" aria-hidden="true" focusable="false">
            {[100, 200, 300].map((v) => (
              <path key={v} className={s.openGrid1} d={`M0 ${r1(170 - ((v - 70) / 260) * 170)}H1200`} />
            ))}
            {[nor, ver].map((lap) => (
              <path
                key={lap.driver}
                className={s.openTrace}
                d={speedPath(lap, 1200, 170)}
                stroke={COLOUR[lap.driver]}
                strokeWidth={0.9}
              />
            ))}
            {/* Every measured sample, as a mark: VER circles, NOR squares. */}
            {[nor, ver].map((lap) => (
              <g key={`m${lap.driver}`} fill={COLOUR[lap.driver]}>
                {lap.car.distance.map((d, i) => {
                  const x = r1((d / 5800) * 1200);
                  const y = r1(170 - ((lap.car.speed[i] - 70) / 260) * 170);
                  return lap.driver === "VER" ? (
                    <circle key={i} cx={x} cy={y} r={1.6} />
                  ) : (
                    <rect key={i} x={r1(x - 1.4)} y={r1(y - 1.4)} width={2.8} height={2.8} />
                  );
                })}
              </g>
            ))}
          </svg>
        </div>
        <figcaption className={s.caption}>
          Speed, km/h, of VER lap 16 (blue) and NOR lap 14 (orange), each against its own estimated
          distance, 0 to 5.8&nbsp;km. Each mark is one of the {README.VER.car} measured samples of a lap
          (VER circles, NOR squares); the thin lines joining them are drawn, not measured, as in
          figure 01. Real FastF1 telemetry; exploratory, not independently validated.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 02 */

const SW = 640;
const SH = 116;
/** A point on an oblique sheet: u across (time), v up the sheet. */
const P = (u: number, v: number) => [r1(4 + 586 * u + 46 * v), r1(110 - 100 * v)] as const;
const plane = () => [P(0, 0), P(1, 0), P(1, 1), P(0, 1)].map((p) => p.join(",")).join(" ");

type Win = { lap: LapRecord; idx: number[]; pidx: number[]; tA: number; tB: number; iMin: number };

function window12s(lap: LapRecord): Win {
  const c = lap.car;
  const iMin = c.speed.indexOf(Math.min(...c.speed));
  const tC = c.t[iMin];
  const tA = tC - 6;
  const tB = tC + 6;
  const idx = c.t.map((t, i) => (t >= tA && t <= tB ? i : -1)).filter((i) => i >= 0);
  const pidx = lap.pos.t.map((t, i) => (t >= tA && t <= tB ? i : -1)).filter((i) => i >= 0);
  return { lap, idx, pidx, tA, tB, iMin };
}

function Sheet({ children, label }: { children: ReactNode; label: string }) {
  return (
    <svg className={s.sheet} viewBox={`0 0 ${SW} ${SH}`} role="img" aria-label={label}>
      <polygon className={s.sheetPlane} points={plane()} />
      {children}
    </svg>
  );
}

function Anatomy({ data }: { data: M01Data }) {
  const win = window12s(data.laps[0]);
  const { lap, idx, pidx, tA, tB, iMin } = win;
  const c = lap.car;
  const ink = COLOUR.VER;
  const U = (t: number) => 0.03 + (0.94 * (t - tA)) / (tB - tA);
  const V = (x: number) => 0.12 + 0.76 * x;
  const line = (f: (i: number) => number) =>
    idx.map((i, k) => `${k ? "L" : "M"}${P(U(c.t[i]), V(f(i))).join(" ")}`).join("");
  const step = (f: (i: number) => number) => {
    let d = `M${P(U(c.t[idx[0]]), V(f(idx[0]))).join(" ")}`;
    for (let k = 1; k < idx.length; k++) {
      const i = idx[k];
      d += `L${P(U(c.t[i]), V(f(idx[k - 1]))).join(" ")}`;
      d += `L${P(U(c.t[i]), V(f(i))).join(" ")}`;
    }
    return d;
  };
  const dots = (f: (i: number) => number) =>
    idx.map((i) => {
      const [x, y] = P(U(c.t[i]), V(f(i)));
      return <circle key={i} cx={x} cy={y} r={2.4} fill={ink} />;
    });
  const spd = (i: number) => (c.speed[i] - 70) / 260;
  const thr = (i: number) => c.throttle[i] / 100;
  const brk = (i: number) => (c.brake[i] ? 0.82 : 0.18);
  const gear = (i: number) => (c.gear[i] - 1) / 7;

  // The longest gap between consecutive car samples inside the window.
  let gapK = 1;
  for (let k = 1; k < idx.length; k++) if (c.t[idx[k]] - c.t[idx[k - 1]] > c.t[idx[gapK]] - c.t[idx[gapK - 1]]) gapK = k;
  const gapA = c.t[idx[gapK - 1]];
  const gapB = c.t[idx[gapK]];

  // Position samples lie on the sheet as a small map (equal aspect, raw units).
  const px = pidx.map((i) => lap.pos.x[i]);
  const py = pidx.map((i) => lap.pos.y[i]);
  const [x0, x1, y0, y1] = [Math.min(...px), Math.max(...px), Math.min(...py), Math.max(...py)];
  const sc = Math.min(0.5 / (x1 - x0), 0.7 / (y1 - y0) / (586 / 100));
  const mapU = (x: number) => 0.25 + (x - x0) * sc;
  const mapV = (y: number) => 0.15 + (y - y0) * sc * (586 / 100);

  const brakeOn = idx.filter((i) => c.brake[i]).length;
  const gears = idx.map((i) => c.gear[i]);

  const rows: { key: string; name: string; field: string; unit: string; does: string; doesNot: string; draw: ReactNode; label: string }[] = [
    {
      key: "speed",
      name: "Speed",
      field: "Speed",
      unit: "km/h, sampled value",
      does: "The car's reported speed at the moment of each sample.",
      doesNot: "Speed between samples. A minimum corner speed may fall between two of them.",
      label: `Speed samples, ${Math.min(...idx.map((i) => c.speed[i]))} to ${Math.max(...idx.map((i) => c.speed[i]))} km/h`,
      draw: (
        <>
          <path className={s.sheetLine} d={line(spd)} stroke={ink} />
          {dots(spd)}
        </>
      ),
    },
    {
      key: "throttle",
      name: "Throttle",
      field: "Throttle",
      unit: "%, sampled pedal channel",
      does: "How far the accelerator pedal is pressed, 0 to 100 %.",
      doesNot: "Engine torque or wheel force.",
      label: "Throttle samples, 0 to 100 percent",
      draw: (
        <>
          <path className={s.sheetLine} d={line(thr)} stroke={ink} />
          {dots(thr)}
        </>
      ),
    },
    {
      key: "brake",
      name: "Brake",
      field: "Brake",
      unit: "on or off, boolean",
      does: `Whether the brake is applied: on for ${brakeOn} of these ${idx.length} samples.`,
      doesNot: "Brake pressure or deceleration. The switching moment falls between samples.",
      label: `Brake status samples, on for ${brakeOn} of ${idx.length}`,
      draw: (
        <>
          <path className={s.sheetLine} d={step(brk)} stroke={ink} />
          {dots(brk)}
        </>
      ),
    },
    {
      key: "gear",
      name: "Gear",
      field: "nGear",
      unit: "integer, held until the next sample",
      does: `The selected gear, here ${Math.min(...gears)} to ${Math.max(...gears)}.`,
      doesNot: "The exact shift moment, which falls between samples.",
      label: `Gear samples, ${Math.min(...gears)} to ${Math.max(...gears)}`,
      draw: (
        <>
          <path className={s.sheetLine} d={step(gear)} stroke={ink} />
          {dots(gear)}
        </>
      ),
    },
    {
      key: "position",
      name: "Position",
      field: "X, Y",
      unit: "raw position units, separate feed",
      does: `Where the car was reported, on its own clock: ${pidx.length} samples in this window.`,
      doesNot: "Verified metres or racing-line geometry. The coordinate scale is not independently verified.",
      label: `${pidx.length} position samples drawn as a small map`,
      draw: (
        <>
          <path
            className={s.sheetLineSoft}
            d={pidx.map((i, k) => `${k ? "L" : "M"}${P(mapU(lap.pos.x[i]), mapV(lap.pos.y[i])).join(" ")}`).join("")}
          />
          {pidx.map((i) => {
            const [x, y] = P(mapU(lap.pos.x[i]), mapV(lap.pos.y[i]));
            return <rect key={i} x={x - 2} y={y - 2} width={4} height={4} className={s.posDot} />;
          })}
        </>
      ),
    },
    {
      key: "time",
      name: "Timestamps",
      field: "SessionTime",
      unit: "seconds, one clock per feed",
      does: "When each sample was recorded. Car and position samples arrive at different moments.",
      doesNot: `A fixed rate. Intervals vary; the longest here is ${(gapB - gapA).toFixed(2)} s.`,
      label: "Sample times of the car feed (upper row) and the position feed (lower row)",
      draw: (
        <>
          {idx.map((i) => {
            const [xa, ya] = P(U(c.t[i]), 0.56);
            const [xb, yb] = P(U(c.t[i]), 0.86);
            return <path key={i} d={`M${xa} ${ya}L${xb} ${yb}`} stroke={ink} className={s.tickMark} />;
          })}
          {pidx.map((i) => {
            const [xa, ya] = P(U(lap.pos.t[i]), 0.14);
            const [xb, yb] = P(U(lap.pos.t[i]), 0.44);
            return <path key={i} d={`M${xa} ${ya}L${xb} ${yb}`} className={s.tickMarkSoft} />;
          })}
          {(() => {
            const [xa, ya] = P(U(gapA), 0.94);
            const [xb] = P(U(gapB), 0.94);
            return (
              <g className={s.gapMark}>
                <path d={`M${xa} ${ya + 3}V${ya}H${xb}V${ya + 3}`} />
                <text x={(xa + xb) / 2} y={ya - 4} textAnchor="middle">
                  {(gapB - gapA).toFixed(2)} s
                </text>
              </g>
            );
          })()}
        </>
      ),
    },
  ];

  return (
    <section id="anatomy" className={s.scene} aria-labelledby="anatomy-h" data-scene="1">
      <div className={s.sceneHead}>
        <h2 id="anatomy-h" className={s.h2} data-reveal>
          A lap is a few hundred measurements
        </h2>
        <p className={s.lede} data-reveal>
          What looks like a continuous trace is a sequence of samples, each a single reported value
          with a timestamp. Here are twelve seconds of Verstappen&apos;s lap, around its lowest
          recorded speed, taken apart into the channels the chapter uses.
        </p>
      </div>

      <figure className={s.exploded}>
        <ol className={s.sheets} data-explode>
          {rows.map((r) => (
            <li key={r.key} className={s.sheetRow} data-sheet>
              <Sheet label={r.label}>{r.draw}</Sheet>
              <span className={s.leader} aria-hidden="true" data-leader />
              <div className={s.note} data-note>
                <p className={s.noteName}>
                  {r.name} <code>{r.field}</code>
                </p>
                <p className={s.noteUnit}>{r.unit}</p>
                <p className={s.noteDoes}>{r.does}</p>
                <p className={s.noteNot}>
                  <span>Not measured:</span> {r.doesNot}
                </p>
              </div>
            </li>
          ))}
        </ol>
        <figcaption className={s.caption}>
          VER lap 16, the twelve seconds around its lowest recorded speed ({c.speed[iMin]} km/h,{" "}
          {c.t[iMin].toFixed(3)} s from lap start): {idx.length} car samples and {pidx.length} position
          samples, each drawn at its own timestamp. Real FastF1 telemetry. The stacked sheets are an
          explanatory arrangement; every mark on them is a measured sample. Brake and gear are held
          until the next sample, as in figures 02 and 04.
        </figcaption>
      </figure>
    </section>
  );
}

/* ------------------------------------------------------------ scene 03 */

function Ruler({ lap, max }: { lap: LapRecord; max: number }) {
  const d = lap.car.distance;
  const end = lap.checks.estimatedDistanceM;
  return (
    <div className={s.ruler} data-ruler>
      <p className={s.rulerName}>
        <span className={s.swatch} style={{ background: COLOUR[lap.driver] }} data-shape={lap.driver} aria-hidden="true" />
        {lap.driver} lap {lap.lap}
      </p>
      <div className={s.rulerTrack}>
        <div className={s.rulerBar} style={{ width: `${(end / max) * 100}%` }} data-ruler-bar>
          <svg viewBox={`0 0 ${end} 10`} preserveAspectRatio="none" aria-hidden="true" focusable="false">
            {d.map((v, i) => (
              <path key={i} d={`M${r1(v)} 0V10`} stroke={COLOUR[lap.driver]} className={s.rulerTick} />
            ))}
          </svg>
        </div>
      </div>
      <p className={s.rulerEnd}>
        {fmt.m1(end)} m <Kind>Calculated</Kind>
      </p>
    </div>
  );
}

function Inset({ data, from, to, title, note }: { data: M01Data; from: number; to: number; title: string; note?: string }) {
  const W = 400;
  const G = 40; // label gutter
  const X = (v: number) => r1(G + ((v - from) / (to - from)) * (W - G));
  const ticks: number[] = [];
  const stepT = 10;
  for (let v = Math.ceil(from / stepT) * stepT; v <= to; v += stepT) ticks.push(v);
  const pub = README.circuitKm * 1000;
  return (
    <figure className={s.inset}>
      <svg viewBox={`0 0 ${W} 132`} role="img" aria-label={`${title}: the sample positions of both laps and the published circuit length, to scale.`}>
        {data.laps.map((lap, k) => {
          const y = 22 + k * 34;
          const ds = lap.car.distance.filter((v) => v >= from && v <= to);
          const end = lap.checks.estimatedDistanceM;
          return (
            <g key={lap.driver}>
              <text className={s.insetLbl} x={0} y={y + 10}>
                {lap.driver}
              </text>
              <path className={s.insetBase} d={`M${X(Math.max(from, 0))} ${y + 6}H${X(Math.min(to, end))}`} />
              {ds.map((v) => (
                <g key={v}>
                  <path d={`M${X(v)} ${y}V${y + 12}`} stroke={COLOUR[lap.driver]} strokeWidth={1.6} />
                </g>
              ))}
              {ds.length ? (
                <text className={s.insetVal} x={X(from < 100 ? ds[0] : ds[ds.length - 1])} y={y - 6} textAnchor={from < 100 ? "start" : "end"}>
                  {from < 100 ? `first sample ${fmt.m1(ds[0])} m` : `last sample ${fmt.m1(ds[ds.length - 1])} m`}
                </text>
              ) : null}
            </g>
          );
        })}
        {pub >= from && pub <= to ? (
          <g className={s.insetPub}>
            <path d={`M${X(pub)} 8V100`} />
            <text x={X(pub) - 4} y={96} textAnchor="end">
              published 5,807&nbsp;m
            </text>
          </g>
        ) : null}
        {from === 0 ? (
          <g className={s.insetPub}>
            <path d={`M${X(0)} 8V100`} />
            <text x={X(0) + 4} y={96}>
              lap start, 0&nbsp;m
            </text>
          </g>
        ) : null}
        <path className={s.insetAxis} d={`M${G} 110H${W}`} />
        {ticks.map((v) => (
          <g key={v}>
            <path className={s.insetAxis} d={`M${X(v)} 110v4`} />
            {v % 20 === 0 ? (
              <text className={s.insetTick} x={X(v)} y={126} textAnchor="middle">
                {fmt.int(v)}
              </text>
            ) : null}
          </g>
        ))}
      </svg>
      <figcaption className={s.insetCap}>
        {title}, m.{note ? ` ${note}` : ""}
      </figcaption>
    </figure>
  );
}

function Distance({ data }: { data: M01Data }) {
  const [ver, nor] = data.laps;
  const max = README.circuitKm * 1000;
  return (
    <section id="distance" className={s.scene} aria-labelledby="distance-h" data-scene="2">
      <div className={s.sceneHead}>
        <h2 id="distance-h" className={s.h2} data-reveal>
          Two laps, two rulers
        </h2>
        <p className={s.lede} data-reveal>
          The figures plot each lap against distance, but no sensor measures distance here. FastF1
          estimates it by integrating that car&apos;s own speed over time,
          so every lap carries its own ruler. The ticks below are the {README.VER.car} car samples of
          each lap, placed on that lap&apos;s ruler.
        </p>
      </div>

      <figure className={s.rulers}>
        <Ruler lap={ver} max={max} />
        <Ruler lap={nor} max={max} />
        <div className={s.ruler} data-ruler>
          <p className={s.rulerName}>Published circuit length</p>
          <div className={s.rulerTrack}>
            <div className={`${s.rulerBar} ${s.rulerPub}`} style={{ width: "100%" }} data-ruler-bar />
          </div>
          <p className={s.rulerEnd}>5,807 m</p>
        </div>
        <figcaption className={s.caption}>
          At full scale the three rulers look equal. They are not: the estimates end 6.3&nbsp;m apart, and
          25 to 31&nbsp;m short of the published 5.807&nbsp;km. Ticks crowd where the car is slow, because each
          step is speed multiplied by the time between samples (median {README.medianStepM} m).
        </figcaption>
      </figure>

      <div className={s.insets}>
        <Inset
          data={data}
          from={0}
          to={60}
          title="First 60 m of each ruler"
          note={`VER's next sample arrives ${(ver.car.t[1] - ver.car.t[0]).toFixed(2)} s later, at ${fmt.m1(ver.car.distance[1])} m.`}
        />
        <Inset data={data} from={5750} to={5810} title="Last 60 m, against the published length" />
      </div>

      <div className={s.twoCol}>
        <p data-reveal>
          The rulers start differently too. The first car sample arrived {README.VER.firstAt.toFixed(3)}&nbsp;s
          after lap start for VER and {README.NOR.firstAt.toFixed(3)}&nbsp;s for NOR, so the first plotted
          points sit at {README.VER.firstDistance} m and {fmt.m1(README.NOR.firstDistance)} m. That is
          sampling timing, not a driving difference. Why both estimates end short of 5.807&nbsp;km is an
          open question recorded in the M01 figure notes; it concerns the estimate, not the circuit.
        </p>
        <p className={s.pull} data-reveal>
          Equal distance values on the two rulers are therefore not guaranteed to be the same place on
          the circuit. A same-corner comparison needs a shared reference, which M01 did not have.
        </p>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------ scene 04 */

function Telemetry({ data }: { data: M01Data }) {
  const laps = data.laps.map((l) => ({ driver: l.driver, lap: l.lap, colour: COLOUR[l.driver], car: l.car })) as [
    Parameters<typeof Instrument>[0]["laps"][0],
    Parameters<typeof Instrument>[0]["laps"][1],
  ];
  return (
    <section id="telemetry" className={s.scene} aria-labelledby="telemetry-h" data-scene="3">
      <div className={s.sceneHead}>
        <h2 id="telemetry-h" className={s.h2} data-reveal>
          The telemetry, sample by sample
        </h2>
        <p className={s.lede} data-reveal>
          Both laps, redrawn from the same samples as the published figures. Move across the panels,
          or focus them and use the arrow keys: each lap reports its nearest measured sample on its own
          ruler. Nothing is interpolated, and the two samples you read are not guaranteed to share a
          location.
        </p>
      </div>

      <figure className={s.instrumentFigure}>
        <Instrument laps={laps} />
        <figcaption className={s.caption}>
          Real FastF1 car telemetry, 2025 Japanese Grand Prix qualifying, VER lap 16 and NOR lap 14.
          Speed (km/h) and throttle (%) samples joined by straight lines; brake status and gear held
          until the next sample, NOR&apos;s gear dashed, as in figures 02, 04 and 05. Each lap on its own
          speed-integrated distance. Exploratory development evidence, not independently validated.
        </figcaption>
      </figure>

      <div className={s.originals}>
        <h3 className={s.h3}>The five published figures</h3>
        <p className={s.originalsNote}>The original M01 figures, unaltered. Each opens at full resolution.</p>
        <ul className={s.originalsList}>
          {FIGURES.map((f, i) => (
            <li key={f.file}>
              <a href={`/research/m01/figures/${f.file}`} className={s.original} target="_blank" rel="noopener">
                <span className={s.originalImg}>
                  <Image
                    src={`/research/m01/figures/${f.file}`}
                    alt={`Figure 0${i + 1}: ${f.title}, the original M01 figure.`}
                    width={f.w}
                    height={f.h}
                    unoptimized
                    sizes="(max-width: 700px) 45vw, 18vw"
                  />
                </span>
                <span className={s.originalCap}>
                  <span className={s.originalNo}>0{i + 1}</span> {f.title}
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

/* ------------------------------------------------------------ scene 05 */

/**
 * Every interval between consecutive car samples, one mark each (VER above the
 * axis, NOR below), grouped to the nearest 0.04 s, with the 240 ms median
 * interval and the 12 ms official gap drawn beneath to the same scale. Two
 * drawings of the same values: wide, and narrow for phones (type stays legible).
 */
function IntervalChart({ data, narrow }: { data: M01Data; narrow?: boolean }) {
  const W = narrow ? 520 : 1000;
  const per = narrow ? 3 : 6;
  const dot = narrow ? 5.4 : 4.6;
  const fs = narrow ? 1.45 : 1;
  const S = 1.12; // seconds across the axis
  const left = narrow ? 8 : 40;
  const X = (t: number) => r1(left + (t / S) * (W - left - 20));
  const bin = 0.04;
  const stacks = data.laps.map((lap) => {
    const t = lap.car.t;
    const counts = new Map<number, number>();
    for (let i = 1; i < t.length; i++) {
      const k = Math.round((t[i] - t[i - 1]) / bin);
      counts.set(k, (counts.get(k) ?? 0) + 1);
    }
    return counts;
  });
  const maxRows = Math.ceil(Math.max(...stacks.flatMap((c) => [...c.values()])) / per);
  const axisY = r1(34 * fs + maxRows * dot + 8);
  const below = axisY + 8 + maxRows * dot;
  const dots = stacks.flatMap((counts, lapK) =>
    [...counts.entries()].flatMap(([k, n]) =>
      Array.from({ length: n }, (_, j) => {
        const col = j % per;
        const row = Math.floor(j / per);
        const cx = X(k * bin) - ((per - 1) / 2) * dot + col * dot;
        const cy = lapK === 0 ? axisY - 8 - row * dot : axisY + 8 + row * dot;
        return { key: `${lapK}-${k}-${j}`, cx: r1(cx), cy: r1(cy), lapK };
      }),
    ),
  );
  const ticks = narrow ? [0, 0.5, 1.0] : [0, 0.2, 0.4, 0.6, 0.8, 1.0];
  const b1 = r1(below + 34 * fs);
  const b2 = r1(b1 + 32 * fs);
  const axis2 = r1(b2 + 26 * fs);
  const H = r1(axis2 + 20 * fs);
  const f = (px: number) => ({ fontSize: px * fs });
  return (
    <svg
      className={narrow ? s.resNarrow : s.resWide}
      viewBox={`0 0 ${W} ${H}`}
      role="img"
      aria-label="Every interval between consecutive car samples, one mark each, VER above the axis and NOR below, with a 240 millisecond bar and a 12 millisecond bar drawn to the same scale."
    >
      <text className={s.resLbl} style={f(13)} x={narrow ? W - 4 : 0} y={18 * fs} textAnchor={narrow ? "end" : "start"}>
        VER, above
      </text>
      <text className={s.resLbl} style={f(13)} x={narrow ? W - 4 : 0} y={below + 4} textAnchor={narrow ? "end" : "start"}>
        NOR, below
      </text>
      {dots.map((d) =>
        d.lapK === 0 ? (
          <circle key={d.key} cx={d.cx} cy={d.cy} r={dot * 0.4} fill={COLOUR.VER} />
        ) : (
          <rect key={d.key} x={d.cx - dot * 0.37} y={d.cy - dot * 0.37} width={dot * 0.74} height={dot * 0.74} fill={COLOUR.NOR} />
        ),
      )}
      <path className={s.resAxis} d={`M${X(0)} ${axisY}H${X(S)}`} />
      {ticks.map((t) => (
        <path key={t} className={s.resAxis} d={`M${X(t)} ${axisY - 3}v6`} />
      ))}
      <g className={s.medianMark}>
        <path d={`M${X(0.24)} ${axisY - maxRows * dot - 14}V${axisY + maxRows * dot + 10}`} />
        <text style={f(12.5)} x={X(0.24) + 6} y={axisY - maxRows * dot - 6}>
          median 0.24&nbsp;s
        </text>
      </g>

      {/* The two durations, to the same scale as the intervals above. */}
      <g data-bars>
        <rect className={s.barMedian} x={X(0)} y={b1} width={r1(X(0.24) - X(0))} height={14 * fs} data-bar />
        <text className={s.barLbl} style={f(13.5)} x={X(0.24) + 8} y={b1 + 11 * fs}>
          {narrow ? "240 ms, median interval" : "240 ms, one median sample interval"}
        </text>
        <rect className={s.barGap} x={X(0)} y={b2} width={Math.max(1.5, r1(X(0.012) - X(0)))} height={14 * fs} data-bar />
        <text className={s.barLbl} style={f(13.5)} x={X(0.012) + 8} y={b2 + 11 * fs}>
          12&nbsp;ms, the official gap
        </text>
      </g>
      <path className={s.resAxis} d={`M${X(0)} ${axis2}H${X(S)}`} />
      {ticks.map((t) => (
        <text key={t} className={s.resTick} style={f(12)} x={X(t)} y={axis2 + 15 * fs} textAnchor={t === 0 ? "start" : "middle"}>
          {t.toFixed(1)} s
        </text>
      ))}
    </svg>
  );
}

function Resolution({ data }: { data: M01Data }) {
  const [ver, nor] = data.laps;
  return (
    <section id="resolution" className={s.scene} aria-labelledby="resolution-h" data-scene="4">
      <div className={s.sceneHead}>
        <h2 id="resolution-h" className={s.h2} data-reveal>
          Two measurements, two resolutions
        </h2>
        <p className={s.lede} data-reveal>
          The official result and the telemetry come from different measurement processes, and each is
          read at its own resolution.
        </p>
      </div>

      <div className={s.resolutionGrid}>
        <div className={s.resCol} data-reveal>
          <h3 className={s.h3}>Official timing</h3>
          <p className={s.resBig}>
            0.012<span> s</span>
          </p>
          <p>
            VER 1:26.983 and NOR 1:26.995, published to the thousandth of a second. The gap is valid at
            that resolution, and nothing in this chapter questions it.
          </p>
        </div>
        <div className={s.resCol} data-reveal>
          <h3 className={s.h3}>Car telemetry</h3>
          <p className={s.resBig}>
            0.24<span> s</span>
          </p>
          <p>
            The median interval between car samples. In these two laps intervals run from{" "}
            {Math.min(ver.checks.minIntervalS, nor.checks.minIntervalS).toFixed(2)} to{" "}
            {Math.max(ver.checks.maxIntervalS, nor.checks.maxIntervalS).toFixed(2)} s{" "}
            <Kind>Calculated</Kind>. Brake and gear changes happen somewhere
            between two samples; the true switching time is not recorded.
          </p>
        </div>
      </div>

      <figure className={s.resFigure}>
        <IntervalChart data={data} />
        <IntervalChart data={data} narrow />
        <figcaption className={s.caption}>
          Seconds. All {ver.car.t.length - 1} intervals between consecutive car samples of each lap,
          one mark each, grouped to the nearest 0.04&nbsp;s. Beneath, the 240&nbsp;ms median interval and the
          12&nbsp;ms official gap, drawn to the same scale. Calculated from the real FastF1 timestamps.
        </figcaption>
      </figure>

      <p className={s.statement} data-reveal>
        12&nbsp;ms is one twentieth of a median sample interval. That does not make the official gap
        uncertain. It means the traces cannot show where, within the lap, those 12&nbsp;ms arose.
      </p>
    </section>
  );
}

/* ------------------------------------------------------------ scene 06 */

const LEDGER = [
  {
    head: "Observed in the samples",
    items: [
      ["The two speed traces follow a very similar overall shape.", "Figure 01"],
      ["Most of a Suzuka qualifying lap is at full throttle.", "Figure 02"],
      ["Brake status was on for 36 samples (VER) and 34 (NOR).", "Figure 02"],
      ["Gear patterns are similar, with small differences in a few corners.", "Figure 04"],
      ["Speeds run from 74 to 325\u00a0km/h across both laps.", "Figure 03"],
    ],
  },
  {
    head: "Not established",
    items: [
      ["Where, or why, the 0.012\u00a0s gap arose.", "M01 chapter"],
      ["Whether horizontal offsets late in the lap are driving or distance-estimation drift.", "Figure 01"],
      ["Why both distance estimates end 25 to 31\u00a0m short of 5.807\u00a0km.", "Open question 1"],
      ["Racing-line differences, which are at or below the resolution of the position feed.", "Figure 03"],
      ["Whether a gear difference is better or worse driving; it can reflect gearing, set-up or line choice.", "Figure 04"],
    ],
  },
  {
    head: "Not measured",
    items: [
      ["Brake pressure, steering angle, tyre forces, downforce and energy deployment.", "Figure notes"],
      ["Any value between two samples: minimum speeds and switching moments may fall there.", "Figures 01, 02, 04"],
      ["Engine torque or wheel force: throttle is the pedal channel only.", "Figure 02"],
    ],
  },
] as const;

function Interpretation() {
  return (
    <section id="interpretation" className={s.scene} aria-labelledby="interpretation-h" data-scene="5">
      <div className={s.sceneHead}>
        <h2 id="interpretation-h" className={s.h2} data-reveal>
          What the samples show, and what they cannot
        </h2>
        <p className={s.lede} data-reveal>
          M01 established the source channels and the visual conventions of the project. It did not
          establish a location or a cause for the 0.012&nbsp;s difference.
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

/* ------------------------------------------------------------ scene 07 */

function Next() {
  return (
    <section id="next" className={`${s.scene} ${s.next}`} aria-labelledby="next-h" data-scene="6">
      <p className={s.nextLead} data-reveal>
        The comparison exposed the need for a common spatial reference, explicit provenance and timing
        claims bounded by what the data can resolve. That need is the next chapter&apos;s question:
      </p>
      <h2 id="next-h" className={s.nextQ} data-reveal>
        How can two independently sampled laps be compared at the same physical locations on the
        circuit?
      </h2>
      <p data-reveal>
        <Link href="/research/m02" className={s.nextLink}>
          M02, spatial and timing alignment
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
              {README.source}. Each driver&apos;s fastest qualifying lap; car telemetry (speed, throttle,
              brake status, gear, engine speed) with distance estimated from speed, and position
              telemetry. No smoothing or filtering.
            </dd>
          </div>
          <div>
            <dt>Status</dt>
            <dd>Real telemetry. Exploratory development evidence, not independent validation.</dd>
          </div>
          <div>
            <dt>Full research</dt>
            <dd>
              <a href={M01_RECORD} className={s.recordLink} rel="noopener">
                Read the full M01 research
              </a>
            </dd>
          </div>
        </dl>
      </footer>
    </section>
  );
}

/* ------------------------------------------------------------ the chapter */

/** The M01 plate as the gallery shows it, for the entrance. */
function GalleryPlate({ art }: { art: ReactNode }) {
  return (
    <span className={s.platePaper} data-plate>
      <span className={s.plateFace}>
        <span className={s.plateTop}>
          <span className={s.plateCode}>M01</span>
          <span>Suzuka 2025</span>
        </span>
        <span className={s.plateArt}>{art}</span>
        <span className={s.plateFoot}>
          <span className={s.plateTitle}>First telemetry comparison</span>
          <span className={s.plateState}>Lap telemetry</span>
        </span>
      </span>
    </span>
  );
}

export function Chapter({ data, plateArt }: { data: M01Data; plateArt: ReactNode }) {
  return (
    <ChapterShell
      scenes={SCENES.map((x) => ({ id: x.id, label: x.label }))}
      plate={<GalleryPlate art={plateArt} />}
      mark={<ApexMarkInk id="m01c-mark" className={s.wordmark} />}
    >
      <Opening data={data} />
      <Anatomy data={data} />
      <Distance data={data} />
      <Telemetry data={data} />
      <Resolution data={data} />
      <Interpretation />
      <Next />
    </ChapterShell>
  );
}
