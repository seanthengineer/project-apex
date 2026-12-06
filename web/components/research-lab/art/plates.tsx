/**
 * The Research Lab's chapter drawings (approved in Prototype 02). Ten are
 * drawn; the gallery shows M01 to M09 (content.ts), and M10's is kept.
 *
 * Rendered on the server, so the drawing data never ships to the browser.
 * Two kinds of geometry, kept apart and labelled on each plate:
 *   - MEASURED: M01's speed, throttle, brake status and gear, and every
 *     circuit outline (M01, M02, M06, M09), come from the local FastF1 cache
 *     through web/scripts/gallery_geometry.py (data/geometry.json).
 *   - SCHEMATIC: everything else is explanatory geometry. It carries no
 *     value, and each such plate says so.
 * Numbers printed on a plate restate the chapter's published README.
 */
import type { ReactNode } from "react";
import geo from "../data/geometry.json";
import s from "../gallery.module.css";
import {
  Arrow,
  Bracket,
  Cross,
  Label,
  Plate,
  curve,
  fitInto,
  pathOf,
  r1,
  seeded,
  smooth,
  type Pt,
} from "./common";

type Circuit = { name: string; points: number[][] };
const circuits = geo.circuits as Record<string, Circuit>;
const outline = (key: string): Pt[] => circuits[key].points.map((p) => [p[0], p[1]] as const);

/* ------------------------------------------------------------------ M01 */

type Lap = {
  driver: string;
  lap: number;
  distance: number[];
  speed: number[];
  throttle: number[];
  brake: boolean[];
  gear: number[];
};

function M01() {
  const laps = geo.m01.laps as Lap[];
  const X = (d: number) => 16 + (d / 5800) * 268;
  const V = (v: number) => 194 - ((v - 60) / 280) * 124;
  const T = (t: number) => 229 - (t / 100) * 20;
  const G = (g: number) => 277 - ((g - 1) / 7) * 18;
  const colour = ["var(--ver)", "var(--nor)"];
  const brakeRuns = (lap: Lap) => {
    const runs: [number, number][] = [];
    let start = -1;
    lap.brake.forEach((b, i) => {
      if (b && start < 0) start = i;
      if ((!b || i === lap.brake.length - 1) && start >= 0) {
        runs.push([lap.distance[start], lap.distance[i]]);
        start = -1;
      }
    });
    return runs;
  };
  const gearPath = (lap: Lap) => {
    let d = `M${r1(X(lap.distance[0]))} ${r1(G(lap.gear[0]))}`;
    for (let i = 1; i < lap.gear.length; i++) {
      d += `H${r1(X(lap.distance[i]))}`;
      if (lap.gear[i] !== lap.gear[i - 1]) d += `V${r1(G(lap.gear[i]))}`;
    }
    return d;
  };
  return (
    <Plate>
      <path className={s.ln2} d={pathOf(fitInto(outline("suzuka"), 212, 14, 72, 38), true)} />
      <Label x={16} y={24} tone="ink" size={11}>
        Speed, km/h
      </Label>
      <Label x={16} y={36}>
        VER lap 16 · NOR lap 14 · official gap 0.012 s
      </Label>
      {[100, 200, 300].map((v) => (
        <g key={v}>
          <path className={s.hair} d={`M16 ${r1(V(v))}H284`} />
          <Label x={284} y={V(v) - 2.5} anchor="end" size={7}>
            {v}
          </Label>
        </g>
      ))}
      {/* NOR first, VER above and finer: the two real traces nearly coincide, both stay visible. */}
      {[1, 0].map((k) => (
        <path
          key={laps[k].driver}
          className={s.trace}
          style={{ stroke: colour[k], strokeWidth: k === 0 ? 0.8 : 1.2 }}
          d={pathOf(laps[k].distance.map((d, i) => [X(d), V(laps[k].speed[i])] as const))}
        />
      ))}
      <Label x={284} y={206} anchor="end" size={7}>
        Throttle %
      </Label>
      {laps.map((lap, k) => (
        <path
          key={lap.driver}
          className={s.traceThin}
          style={{ stroke: colour[k] }}
          d={pathOf(lap.distance.map((d, i) => [X(d), T(lap.throttle[i])] as const))}
        />
      ))}
      <Label x={284} y={236} anchor="end" size={7}>
        Brake on / off
      </Label>
      {laps.map((lap, k) =>
        brakeRuns(lap).map(([a, b]) => (
          <rect
            key={`${lap.driver}${a}`}
            x={r1(X(a))}
            y={239 + k * 6}
            width={Math.max(1.2, r1(X(b) - X(a)))}
            height={3.6}
            style={{ fill: colour[k] }}
          />
        )),
      )}
      <Label x={284} y={256} anchor="end" size={7}>
        Gear
      </Label>
      {laps.map((lap, k) => (
        <path key={lap.driver} className={s.traceThin} style={{ stroke: colour[k] }} d={gearPath(lap)} />
      ))}
      <path className={s.ln2} d="M16 287H83.4M16 284.5V289.5M83.4 284.5V289.5" />
      <Label x={88} y={290} size={7}>
        1.5 km · each lap on its own distance axis · measured
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M02 */

function M02() {
  const all = outline("suzuka");
  const section = all.slice(Math.round(all.length * 0.02), Math.round(all.length * 0.42));
  const ref = fitInto(section, 30, 34, 240, 160);
  const lapA = ref.map(([x, y]) => [x + 7 + (y - 110) * 0.03, y - 8] as const);
  const lapB = ref.map(([x, y]) => [x - 6, y + 9 - (x - 150) * 0.02] as const);
  const nodes = ref.filter((_, i) => i % 9 === 4);
  return (
    <Plate>
      <path className={s.envelope} d={pathOf(ref)} />
      <path className={s.accLine} d={pathOf(ref)} />
      <path className={s.ln} d={pathOf(lapA)} />
      <path className={s.dashLine} d={pathOf(lapB)} />
      {ref.map((p, i) =>
        i % 9 === 4 ? (
          <g key={i}>
            <path className={s.hair} d={`M${r1(lapA[i][0])} ${r1(lapA[i][1])}L${r1(p[0])} ${r1(p[1])}L${r1(lapB[i][0])} ${r1(lapB[i][1])}`} />
            <circle className={s.inkFill} cx={r1(lapA[i][0])} cy={r1(lapA[i][1])} r={1.4} />
            <circle className={s.inkFillSoft} cx={r1(lapB[i][0])} cy={r1(lapB[i][1])} r={1.4} />
          </g>
        ) : null,
      )}
      {nodes.map((p, i) => (
        <circle key={i} className={s.accFill} cx={r1(p[0])} cy={r1(p[1])} r={2} />
      ))}
      <Label x={16} y={24} tone="ink" size={11}>
        Registration to one reference
      </Label>
      <path className={s.hair} d="M16 216H284" />
      <path className={s.ln} d="M16 232H40" />
      <Label x={46} y={235}>
        Lap A, offset for illustration
      </Label>
      <path className={s.dashLine} d="M16 248H40" />
      <Label x={46} y={251}>
        Lap B, offset for illustration
      </Label>
      <path className={s.envelope} d="M16 264H40" />
      <path className={s.accLine} d="M16 264H40" />
      <Label x={46} y={267}>
        Reference path and uncertainty envelope
      </Label>
      <Label x={16} y={290} size={7}>
        Section of Suzuka from position data · offsets schematic
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M03 */

function M03() {
  const cols = [62, 150, 238];
  const counts = [20, 15, 10];
  const y = (i: number) => 58 + i * 10.2;
  const rnd = seeded(3);
  // Each segment ranks its own laps: the order resets (schematic shuffle, not a classification).
  const order = (n: number) => {
    const a = Array.from({ length: n }, (_, i) => i);
    for (let i = n - 1; i > 0; i--) {
      const j = Math.max(0, Math.min(n - 1, i + Math.round((rnd() - 0.5) * 6)));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a;
  };
  const q2 = order(15);
  const q3 = order(10);
  const cuts = [
    { col: 0, after: 14, tag: "C" },
    { col: 1, after: 9, tag: "B" },
    { col: 2, after: 0, tag: "A" },
  ];
  return (
    <Plate>
      {cols.map((cx, c) => (
        <g key={c}>
          <Label x={cx} y={34} anchor="middle" tone="ink" size={12} face="text">
            {`Q${c + 1}`}
          </Label>
          <Label x={cx} y={45} anchor="middle" size={7}>
            {`${counts[c]} cars`}
          </Label>
          {Array.from({ length: counts[c] }, (_, i) => {
            const out = c < 2 && i >= counts[c + 1];
            return (
              <path
                key={i}
                className={out ? s.dashLine : c === 2 && i === 0 ? s.ln : s.ln2}
                d={`M${cx - 20} ${r1(y(i))}H${cx + 20}`}
              />
            );
          })}
        </g>
      ))}
      {q2.map((to, from) => (
        <path
          key={`a${from}`}
          className={s.hair}
          d={`M84 ${r1(y(from))}C106 ${r1(y(from))} 106 ${r1(y(to))} 128 ${r1(y(to))}`}
        />
      ))}
      {q3.map((to, from) => (
        <path
          key={`b${from}`}
          className={s.hair}
          d={`M172 ${r1(y(from))}C194 ${r1(y(from))} 194 ${r1(y(to))} 216 ${r1(y(to))}`}
        />
      ))}
      {cuts.map((k) => {
        const cx = cols[k.col];
        const cy = (y(k.after) + y(k.after + 1)) / 2;
        return (
          <g key={k.tag}>
            <path className={s.accLine} d={`M${cx - 30} ${r1(cy)}H${cx + 26}`} strokeDasharray="3 2" />
            <path
              className={s.accLine}
              d={`M${cx - 24} ${r1(y(k.after))}H${cx - 27}V${r1(y(k.after + 1))}H${cx - 24}`}
            />
            <circle className={s.accRing} cx={cx - 36} cy={r1(cy)} r={5.5} />
            <Label x={cx - 36} y={cy + 2.6} anchor="middle" tone="acc" size={7.5}>
              {k.tag}
            </Label>
          </g>
        );
      })}
      <Label x={16} y={276} face="text" size={7}>
        A pole, P1 | P2 · B Q3 cut, P10 | P11 · C Q2 cut, P15 | P16
      </Label>
      <Label x={16} y={290} size={7}>
        Schematic · each segment ranked on its own · cut positions follow each season&apos;s rules
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M04 */

function cornerCentreline(): { pts: Pt[]; marks: Record<string, number> } {
  const pts: Pt[] = [];
  for (let x = 16; x <= 112; x += 4) pts.push([x, 132]);
  const n = 24;
  for (let i = 1; i <= n; i++) {
    const th = ((90 - (60 * i) / n) * Math.PI) / 180;
    pts.push([112 + 50 * Math.cos(th), 82 + 50 * Math.sin(th)]);
  }
  const [ex, ey] = pts[pts.length - 1];
  for (let k = 4; k <= 100; k += 4) pts.push([ex + 0.5 * k, ey - 0.866 * k]);
  return { pts, marks: { apexStart: 25, mid: 25 + 12, exit: 25 + 24 } };
}

function offset(pts: readonly Pt[], d: number): Pt[] {
  return pts.map((p, i) => {
    const a = pts[Math.max(0, i - 1)];
    const b = pts[Math.min(pts.length - 1, i + 1)];
    const dx = b[0] - a[0];
    const dy = b[1] - a[1];
    const l = Math.hypot(dx, dy) || 1;
    return [p[0] + (-dy / l) * d, p[1] + (dx / l) * d] as const;
  });
}

function M04() {
  const { pts, marks } = cornerCentreline();
  const inner = offset(pts, -9);
  const outer = offset(pts, 9);
  const len: number[] = [0];
  for (let i = 1; i < pts.length; i++)
    len.push(len[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  const L = len[len.length - 1];
  const xOf = (i: number) => 16 + (len[i] / L) * 268;
  const vA = (u: number) => 0.95 - 0.63 * smooth(0.24, 0.47, u) + 0.55 * smooth(0.5, 1, u);
  const vB = (u: number) => 0.95 - 0.66 * smooth(0.22, 0.46, u) + 0.52 * smooth(0.5, 1, u);
  const Y = (v: number) => 272 - v * 82;
  const brakeA = 0.24;
  const brakeB = 0.22;
  return (
    <Plate>
      {pts.map((p, i) =>
        i > 10 && i < 25 && i % 2 === 0 ? (
          <path
            key={i}
            className={s.hair}
            d={`M${r1(inner[i][0])} ${r1(inner[i][1])}L${r1(outer[i][0] + 4)} ${r1(outer[i][1])}`}
          />
        ) : null,
      )}
      <path className={s.ln} d={pathOf(inner)} />
      <path className={s.ln} d={pathOf(outer)} />
      <path className={s.dashLine} d={pathOf(pts)} />
      <circle
        className={s.accDash}
        cx={r1(pts[marks.mid][0])}
        cy={r1(pts[marks.mid][1])}
        r={14}
      />
      <path
        className={s.accLine}
        d={`M${r1(inner[marks.exit][0])} ${r1(inner[marks.exit][1])}L${r1(outer[marks.exit][0])} ${r1(outer[marks.exit][1])}`}
      />
      <Arrow x={r1(pts[pts.length - 1][0])} y={r1(pts[pts.length - 1][1])} angle={-Math.PI / 3} />
      <Label x={16} y={24} tone="ink" size={11}>
        Anatomy of a corner
      </Label>
      <Label x={18} y={118}>
        Entry
      </Label>
      <Label x={60} y={118}>
        Braking
      </Label>
      <Label x={134} y={160} tone="acc">
        Minimum speed
      </Label>
      <Label x={176} y={112}>
        Exit
      </Label>
      <g transform="translate(212 92) rotate(-60)">
        <Label x={0} y={0}>
          Following straight
        </Label>
      </g>
      {[Math.round(pts.length * brakeA), marks.mid, marks.exit].map((i) => (
        <path key={i} className={s.hair} strokeDasharray="2 3" d={`M${r1(xOf(i))} 168V280`} />
      ))}
      <Label x={284} y={184} anchor="end">
        Speed along the reference
      </Label>
      <path className={s.ln} d={pathOf(curve((u) => Y(vA(u)), 16, 284))} />
      <path className={s.dashLine} d={pathOf(curve((u) => Y(vB(u)), 16, 284))} />
      <Bracket x0={16 + brakeA * 268 - 5} x1={16 + brakeA * 268 + 5} y={Y(vA(brakeA)) - 10} />
      <Bracket x0={16 + brakeB * 268 - 5} x1={16 + brakeB * 268 + 5} y={Y(vB(brakeB)) - 19} />
      <Label x={284} y={Y(vA(1)) - 4} anchor="end" tone="ink" size={8}>
        A
      </Label>
      <Label x={284} y={Y(vB(1)) + 10} anchor="end" size={8}>
        B
      </Label>
      <Label x={90} y={Y(vA(brakeA)) - 14} tone="acc" size={7}>
        onset brackets
      </Label>
      <Label x={16} y={292} size={7}>
        Schematic · illustrative profiles, not measured
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M05 */

function M05() {
  const rnd = seeded(5);
  const Y = (v: number) => 236 - v * 168;
  const lapFn = (fam: 0 | 1) => {
    const bShift = (rnd() - 0.5) * 0.03;
    const minShift = (rnd() - 0.5) * 0.05;
    const tail = fam === 0 ? 0.6 : 0.52;
    const tailNoise = (rnd() - 0.5) * 0.025;
    return (u: number) =>
      0.93 -
      (0.62 + minShift) * smooth(0.2 + bShift, 0.44, u) +
      (tail + tailNoise + minShift * 0.6) * smooth(0.48, 1, u);
  };
  const famA = Array.from({ length: 8 }, () => lapFn(0));
  const famB = Array.from({ length: 7 }, () => lapFn(1));
  const env = (fam: ((u: number) => number)[]) => {
    const top = curve((u) => Y(Math.max(...fam.map((f) => f(u)))), 16, 284, 120);
    const bot = curve((u) => Y(Math.min(...fam.map((f) => f(u)))), 16, 284, 120);
    return pathOf([...top, ...bot.reverse()], true);
  };
  const median = (u: number) => {
    const v = famA.map((f) => f(u)).sort((a, b) => a - b);
    return (v[3] + v[4]) / 2;
  };
  return (
    <Plate>
      <Label x={16} y={24} tone="ink" size={11}>
        Repeated laps, one corner
      </Label>
      <path className={s.envSoft} d={env(famA)} />
      <path className={s.envAcc} d={env(famB)} />
      {famA.map((f, i) => (
        <path key={`a${i}`} className={s.ghost} d={pathOf(curve((u) => Y(f(u)), 16, 284, 120))} />
      ))}
      {famB.map((f, i) => (
        <path key={`b${i}`} className={s.ghostAcc} d={pathOf(curve((u) => Y(f(u)), 16, 284, 120))} />
      ))}
      <path className={s.ln} d={pathOf(curve((u) => Y(median(u)), 16, 284, 120))} />
      {/* Counterexample: one lap pair's gap at the minimum, inside overlapping envelopes. */}
      <path
        className={s.accLine}
        d={`M122 ${r1(Y(famA[0](0.396)))}V${r1(Y(famB[0](0.396)))}M119 ${r1(Y(famA[0](0.396)))}H125M119 ${r1(Y(famB[0](0.396)))}H125`}
      />
      <Label x={44} y={214} tone="acc">
        one lap&apos;s gap
      </Label>
      <Label x={44} y={224} tone="acc">
        does not repeat
      </Label>
      <path className={s.hair} strokeDasharray="2 3" d="M136 44V246" />
      <path className={s.hair} strokeDasharray="2 3" d="M262 44V246" />
      <Label x={140} y={56}>
        Envelopes overlap
      </Label>
      <Label x={140} y={66}>
        no claim
      </Label>
      <Label x={258} y={56} anchor="end" tone="acc">
        Separate on
      </Label>
      <Label x={258} y={66} anchor="end" tone="acc">
        every lap
      </Label>
      <path className={s.hair} d="M16 254H284" />
      <path className={s.ghost} d="M16 268H40" />
      <Label x={46} y={271}>
        Driver A, 8 laps, with median
      </Label>
      <path className={s.ghostAcc} d="M16 282H40" />
      <Label x={46} y={285}>
        Driver B, 7 laps
      </Label>
      <Label x={284} y={290} anchor="end" size={7}>
        Schematic of the test
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M06 */

const M06_CIRCUITS = [
  "suzuka",
  "baku",
  "jeddah",
  "lasvegas",
  "lecastellet",
  "marinabay",
  "melbourne",
  "mexicocity",
  "montreal",
  "portimao",
  "sakhir",
  "sochi",
];

function M06() {
  const cw = 68;
  const ch = 70;
  return (
    <Plate>
      <Label x={16} y={24} tone="ink" size={11}>
        Twelve circuits, one frame
      </Label>
      {M06_CIRCUITS.map((key, i) => {
        const x = 14 + (i % 4) * cw;
        const y = 36 + Math.floor(i / 4) * ch;
        const o = fitInto(outline(key), x + 11, y + 10, cw - 22, ch - 20);
        return (
          <g key={key}>
            <Cross x={x} y={y} r={2.5} />
            <path className={s.ln2} d={pathOf(o, true)} />
            <circle className={s.accFill} cx={r1(o[0][0])} cy={r1(o[0][1])} r={1.8} />
          </g>
        );
      })}
      <Cross x={286} y={36} r={2.5} />
      <Cross x={14} y={246} r={2.5} />
      <Cross x={286} y={246} r={2.5} />
      <Label x={16} y={262}>
        Outlines from position data · line start marked
      </Label>
      <Label x={16} y={276} tone="acc">
        K0 61.5 ms · D 91.1 ms circuit-weighted RMS
      </Label>
      <Label x={16} y={290} size={7}>
        Development result · independent validation blocked
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M07 */

function Box({
  x,
  y,
  w,
  h,
  label,
  sub,
}: {
  x: number;
  y: number;
  w: number;
  h: number;
  label: string;
  sub?: string;
}) {
  const d = 3.5;
  return (
    <g>
      <path className={s.hair} d={`M${x} ${y}L${x + d} ${y - d}H${x + w + d}V${y + h - d}L${x + w} ${y + h}M${x + w} ${y}L${x + w + d} ${y - d}`} />
      <rect className={s.box} x={x} y={y} width={w} height={h} />
      <Label x={x + w / 2} y={y + (sub ? h / 2 - 1 : h / 2 + 2.6)} anchor="middle" tone="ink" size={7}>
        {label}
      </Label>
      {sub ? (
        <Label x={x + w / 2} y={y + h / 2 + 8} anchor="middle" size={6}>
          {sub}
        </Label>
      ) : null}
    </g>
  );
}

function M07() {
  const pct = 36 / 41;
  return (
    <Plate>
      <Label x={16} y={20} tone="ink" size={11}>
        One backend, three battles
      </Label>
      <Box x={14} y={32} w={78} h={22} label="Season · GP" />
      <Box x={108} y={32} w={78} h={22} label="FIA classification" />
      <Box x={202} y={32} w={80} h={22} label="FastF1 telemetry" />
      <path className={s.ln2} d="M53 54V88M147 54V70H48V88M241 54V70H120V88" />
      <Box x={14} y={88} w={56} h={30} label="Discover" sub="battles" />
      <Box x={86} y={88} w={56} h={30} label="Clean" sub="frozen frames" />
      <Box x={158} y={88} w={56} h={30} label="Register" sub="reference m" />
      <Box x={230} y={88} w={54} h={30} label="Corners" sub="zones" />
      <path className={s.ln2} d="M70 103H86M142 103H158M214 103H230" />
      <Arrow x={86} y={103} angle={0} size={3.5} />
      <Arrow x={158} y={103} angle={0} size={3.5} />
      <Arrow x={230} y={103} angle={0} size={3.5} />
      <path className={s.ln2} d="M257 118V140H158" />
      <path className={s.boxAcc} d="M150 130L162 142L150 154L138 142Z" />
      <Label x={168} y={157} size={7}>
        status gate, coded reasons
      </Label>
      <path className={s.ln2} d="M150 154V176M150 176H56V186M150 176V186M150 176H244V186" />
      <Box x={16} y={186} w={80} h={20} label="Complete" />
      <Box x={110} y={186} w={80} h={20} label="Limited" />
      <Box x={204} y={186} w={80} h={20} label="Rejected" />
      <rect className={s.box} x={30} y={236} width={240} height={8} />
      <rect className={s.inkFill} x={30} y={236} width={r1(240 * pct)} height={8} />
      <path className={s.accLine} d={`M${30 + 240 * 0.9} 230V250`} />
      <Label x={30 + 240 * 0.9} y={227} anchor="middle" tone="acc" size={7}>
        90% target
      </Label>
      <Label x={30} y={254} size={6.5}>
        0
      </Label>
      <Label x={270} y={254} anchor="end" size={6.5}>
        100%
      </Label>
      <Label x={30} y={270} tone="ink">
        36 of 41 eligible battles complete · 87.8%
      </Label>
      <Label x={30} y={283} size={7}>
        20 development sessions, 2019 to 2026 · target not met
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M08 */

function M08() {
  const wave = curve((u) => 40 + Math.sin(u * Math.PI * 5) * 3.2 * (1 - u * 0.4), 24, 116, 60);
  return (
    <Plate>
      <Label x={70} y={22} anchor="middle" tone="ink" size={8}>
        Position feed
      </Label>
      <path className={s.ln} d={pathOf(wave)} />
      <Label x={226} y={22} anchor="middle" tone="ink" size={8}>
        Timing labels
      </Label>
      <path className={s.ln} d="M180 40H272" />
      {[
        [196, "S1"],
        [226, "S2"],
        [256, "S3"],
      ].map(([x, t]) => (
        <g key={t as string}>
          <path className={s.ln} d={`M${x} 35V45`} />
          <Label x={(x as number) + 3} y={34} size={6.5}>
            {t as string}
          </Label>
        </g>
      ))}
      <path className={s.ln2} d="M70 48V122" />
      {["Anchor", "Kinematic", "Consensus"].map((t, i) => (
        <g key={t}>
          <circle className={s.box} cx={70} cy={62 + i * 18} r={4.5} />
          <path className={s.ln2} d={`M67.6 ${62 + i * 18}L69.4 ${64 + i * 18}L72.8 ${59.6 + i * 18}`} />
          <Label x={80} y={64.5 + i * 18} size={7}>
            {t}
          </Label>
        </g>
      ))}
      <Box x={22} y={122} w={96} h={20} label="Circuit reference" />
      <path className={s.ln2} d="M226 48V64" />
      <Box x={176} y={64} w={100} h={22} label="Parser counterfactuals" />
      <path className={s.ln2} d="M226 86V104" />
      <circle className={s.accDash} cx={226} cy={114} r={9} />
      <Label x={226} y={116.5} anchor="middle" tone="acc" size={7}>
        R0
      </Label>
      <Label x={240} y={136} anchor="middle" tone="acc" size={6.5}>
        label question unresolved
      </Label>
      <path className={s.ln2} d="M70 142V156H118M226 123V156H184" />
      <Box x={118} y={148} w={66} h={18} label="Scored laps" />
      <path className={s.dashLine} d="M151 166V190" />
      <rect className={s.layer} x={14} y={190} width={272} height={94} />
      <Label x={22} y={204} tone="acc" size={7.5}>
        M08A · claim evidence · 41 registered claims
      </Label>
      {["Software verification", "Measurement qualification", "Research verdict", "Application eligibility"].map(
        (t, i) => (
          <g key={t}>
            <path className={s.hair} d={`M30 ${216 + i * 15}H270`} />
            <Label x={36} y={226 + i * 15} size={7}>
              {t}
            </Label>
            <rect className={s.box} x={258} y={219 + i * 15} width={7} height={7} />
          </g>
        ),
      )}
      <path className={s.hair} d="M30 276H270" />
      <Label x={270} y={293} anchor="end" size={6.5}>
        One claim, four separate records
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M09 */

function M09() {
  const cuts = [0, 0.2, 0.38, 0.52, 0.66, 0.8, 1];
  const names = ["Approach", "Braking", "Minimum", "Pickup", "Full", "Exit"];
  const v = (u: number) => 0.9 - 0.62 * smooth(0.2, 0.42, u) + 0.6 * smooth(0.48, 0.82, u);
  const X = (u: number) => 16 + u * 268;
  const Y = (val: number) => 168 - val * 92;
  const events = [0.2, 0.43, 0.5, 0.82];
  return (
    <Plate>
      <path className={s.ln2} d={pathOf(fitInto(outline("mugello"), 226, 10, 58, 40), true)} />
      <Label x={16} y={24} tone="ink" size={11}>
        Six phases, four methods
      </Label>
      <Label x={16} y={36} size={7}>
        Speed through one zone, schematic
      </Label>
      {cuts.slice(1, -1).map((u) => (
        <path key={u} className={s.hair} strokeDasharray="2 3" d={`M${r1(X(u))} 52V176`} />
      ))}
      {names.map((n, i) => (
        <Label key={n} x={(X(cuts[i]) + X(cuts[i + 1])) / 2} y={62} anchor="middle" size={6.5}>
          {n}
        </Label>
      ))}
      {[-1.8, -0.6, 0.6, 1.8].map((dx) => (
        <path key={dx} className={s.hair} d={pathOf(curve((u) => Y(v(u)), 16 + dx, 284 + dx, 100))} />
      ))}
      <path className={s.ln} d={pathOf(curve((u) => Y(v(u)), 16, 284, 100))} />
      {events.map((u) => (
        <Bracket key={u} x0={X(u) - 5} x1={X(u) + 5} y={Y(v(u)) - 9} h={4} />
      ))}
      <path className={s.hair} d="M16 188H284" />
      <Label x={16} y={204} tone="ink" size={8}>
        Evidence gate
      </Label>
      {[
        ["Measured", "full"],
        ["Supported", "half"],
        ["Exploratory", "ring"],
        ["Unavailable", "cross"],
      ].map(([t, g], i) => {
        const cy = 218 + i * 15;
        return (
          <g key={t}>
            {g === "full" ? <circle className={s.inkFill} cx={21} cy={cy - 2.5} r={3.2} /> : null}
            {g === "half" ? (
              <>
                <circle className={s.box} cx={21} cy={cy - 2.5} r={3.2} />
                <path className={s.inkFill} d={`M21 ${cy - 5.7}A3.2 3.2 0 0 0 21 ${cy + 0.7}Z`} />
              </>
            ) : null}
            {g === "ring" ? <circle className={s.box} cx={21} cy={cy - 2.5} r={3.2} /> : null}
            {g === "cross" ? (
              <path className={s.ln2} d={`M18 ${cy - 5.5}L24 ${cy + 0.5}M24 ${cy - 5.5}L18 ${cy + 0.5}`} />
            ) : null}
            <Label x={30} y={cy} size={7}>
              {t}
            </Label>
          </g>
        );
      })}
      <path className={s.hair} d="M150 194V280" />
      <Label x={162} y={204} tone="ink" size={8}>
        Pre-registered
      </Label>
      {[
        ["H1", "pass"],
        ["H2", "pass"],
        ["H3", "not evaluable"],
      ].map(([h, verdict], i) => (
        <g key={h}>
          <Label x={162} y={220 + i * 15} tone="ink" size={7.5}>
            {h}
          </Label>
          <Label x={180} y={220 + i * 15} size={7}>
            {verdict}
          </Label>
        </g>
      ))}
      <Label x={162} y={266} size={6.5}>
        associations, development panel
      </Label>
      <Label x={162} y={280} size={6.5}>
        6 sessions · 18 battles
      </Label>
    </Plate>
  );
}

/* ------------------------------------------------------------------ M10 */

function Iso({
  cx,
  cy,
  w,
  d,
  t = 4,
  dashed = false,
  label,
}: {
  cx: number;
  cy: number;
  w: number;
  d: number;
  t?: number;
  dashed?: boolean;
  label: string;
}) {
  const top = `M${cx - w / 2} ${cy}L${cx} ${cy - d / 2}L${cx + w / 2} ${cy}L${cx} ${cy + d / 2}Z`;
  const side = `M${cx - w / 2} ${cy}V${cy + t}L${cx} ${cy + d / 2 + t}L${cx + w / 2} ${cy + t}V${cy}`;
  return (
    <g>
      <path className={dashed ? s.isoSideDash : s.isoSide} d={side} />
      <path className={dashed ? s.isoTopDash : s.isoTop} d={top} />
      <path className={s.hair} d={`M${cx} ${cy + d / 2}V${cy + d / 2 + t}`} />
      <Label x={cx} y={cy + 2.5} anchor="middle" tone="ink" size={7.5}>
        {label}
      </Label>
    </g>
  );
}

function M10() {
  return (
    <Plate>
      <Label x={16} y={20} tone="ink" size={11}>
        The website, exploded
      </Label>
      <path className={s.hair} strokeDasharray="2 3" d="M65 236V64M235 236V64M150 268V96" />
      <Iso cx={150} cy={236} w={176} d={64} label="Research code and outputs" />
      <Iso cx={150} cy={178} w={150} d={54} dashed label="Data packages" />
      <Iso cx={98} cy={122} w={88} d={34} label="Trackside" />
      <Iso cx={202} cy={122} w={88} d={34} label="Research Lab" />
      <Iso cx={150} cy={66} w={150} d={54} label="Browser" />
      <Label x={286} y={162} anchor="end" tone="acc" size={6.5}>
        planned
      </Label>
      <Label x={14} y={146} size={6.5}>
        in progress
      </Label>
      <Label x={286} y={146} anchor="end" size={6.5}>
        this prototype
      </Label>
      <Label x={286} y={278} anchor="end" size={6.5}>
        src/apex · M01 to M09
      </Label>
      <Label x={16} y={292} size={7}>
        Product engineering chapter, not an experiment
      </Label>
    </Plate>
  );
}

export const PLATES: Record<string, () => ReactNode> = {
  m01: M01,
  m02: M02,
  m03: M03,
  m04: M04,
  m05: M05,
  m06: M06,
  m07: M07,
  m08: M08,
  m09: M09,
  m10: M10,
};
