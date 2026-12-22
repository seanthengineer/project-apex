"use client";

/**
 * M05 scene 02 instrument: within-driver spread against the difference
 * between drivers, one descriptor at a time, all ten zones.
 *
 * Each bar spans one driver's laps (lowest to highest, method D); the mark is
 * the driver's median. A contrast "exceeds within-driver variation" only when
 * the two drivers' laps separate completely, in the same direction under all
 * four registration methods, with a sign that survives removing any lap
 * (report section 3). The verdict printed is the committed one; nothing is
 * recomputed here. Event stations are drawn relative to the midpoint of the
 * two medians in each zone, because zones sit at different stations.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";

type Range = { n: number; med: number; min: number; max: number };
export type SpreadContrast = {
  zone: number;
  zoneName: string;
  descriptor: string;
  /** Null where too few laps have data. */
  a: Range | null;
  b: Range | null;
  delta: number;
  verdict: string;
  methodsSeparated: number;
  lo: number | null;
  hi: number | null;
  segments: string;
};
export type SpreadDescriptor = { key: string; label: string; unit: string; kind: string; relative?: boolean; dp: number };
type Driver = { code: string; team: string; colour: string; role: "A" | "B" };

type Props = {
  contrasts: readonly SpreadContrast[];
  descriptors: readonly SpreadDescriptor[];
  drivers: readonly [Driver, Driver];
  start: { descriptor: string; zone: number };
};

const r1 = (v: number) => Math.round(v * 10) / 10;
const minus = (v: string) => v.replace(/-/g, "−");
const sgn = (v: number, dp: number) => {
  const t = Math.abs(v).toFixed(dp);
  return Number(t) === 0 ? t : `${v < 0 ? "−" : "+"}${t}`;
};

function Mark({ role, x, y, colour, r = 4.4 }: { role: "A" | "B"; x: number; y: number; colour: string; r?: number }) {
  return role === "A" ? (
    <circle cx={x} cy={y} r={r} fill={colour} stroke="var(--paper)" strokeWidth={1} />
  ) : (
    <rect x={x - r + 0.4} y={y - r + 0.4} width={2 * r - 0.8} height={2 * r - 0.8} fill={colour} stroke="var(--paper)" strokeWidth={1} />
  );
}

export function Spread({ contrasts, descriptors, drivers, start }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [dk, setDk] = useState(start.descriptor);
  const [zid, setZid] = useState(start.zone);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(220, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const desc = descriptors.find((d) => d.key === dk)!;
  const rows = contrasts.filter((c) => c.descriptor === dk).sort((p, q) => p.zone - q.zone);
  const [A, B] = drivers;
  const off = (c: SpreadContrast) => (desc.relative && c.a && c.b ? (c.a.med + c.b.med) / 2 : 0);
  const vals = rows.flatMap((c) => (c.a && c.b ? [c.a.min - off(c), c.a.max - off(c), c.b.min - off(c), c.b.max - off(c)] : []));
  const pad = (Math.max(...vals) - Math.min(...vals)) * 0.06 || 1;
  const lo = Math.min(...vals) - pad;
  const hi = Math.max(...vals) + pad;

  const compact = w < 620;
  const labelW = compact ? 44 : 118;
  const verdictW = compact ? 0 : 108;
  const rightPad = 10;
  const top = 12;
  const rowH = compact ? 34 : 30;
  const height = top + rows.length * rowH + 30;
  const X = (v: number) => r1(labelW + ((v - lo) / (hi - lo)) * (w - labelW - verdictW - rightPad));
  const span = hi - lo;
  const raw = span / (compact ? 3 : 6);
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((k) => k >= raw)!;
  const ticks: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(Math.round(t * 1000) / 1000);

  const cur = rows.find((c) => c.zone === zid) ?? rows[0];
  const nEx = rows.filter((c) => c.verdict === "exceeds").length;
  const fmt = (v: number) => v.toFixed(desc.dp);
  const verdictText = (c: SpreadContrast) =>
    c.verdict === "exceeds" ? "exceeds" : c.verdict === "too few laps" ? "too few laps" : "overlapping";

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Descriptor">
          <span className={l.controlsLbl}>Measure</span>
          {descriptors.map((d) => (
            <button key={d.key} type="button" className={s.preset} aria-pressed={dk === d.key} onClick={() => setDk(d.key)}>
              {d.label}
              <span className={s.presetRange}>{d.kind}</span>
            </button>
          ))}
        </div>
      </div>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Zone">
          <span className={l.controlsLbl}>Zone</span>
          {rows.map((c) => (
            <button key={c.zone} type="button" className={s.preset} aria-pressed={cur.zone === c.zone} aria-label={`Z${c.zone}, ${c.zoneName}`} onClick={() => setZid(c.zone)}>
              Z{c.zone}
            </button>
          ))}
        </div>
        <div className={s.legend} aria-label="Legend">
          {drivers.map((d) => (
            <span key={d.code} className={s.legendItem}>
              <svg width="22" height="12" aria-hidden="true">
                <path d="M2 6H20" stroke={d.colour} strokeWidth={2.4} opacity={0.45} />
                <Mark role={d.role} x={11} y={6} colour={d.colour} r={4} />
              </svg>
              {d.code}, {d.team}: laps and median
            </span>
          ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg
            className={s.plot}
            width={w}
            height={height}
            viewBox={`0 0 ${w} ${height}`}
            role="img"
            aria-label={`${desc.label}, ${desc.unit}, method D, ten zones. ${nEx} of ${rows.length} exceed within-driver variation.`}
          >
            {ticks.map((t) => (
              <path key={t} className={s.openGrid1} d={`M${X(t)} ${top - 4}V${top + rows.length * rowH - 4}`} />
            ))}
            {rows.map((c, k) => {
              const y = top + k * rowH + rowH / 2 - 2;
              const on = c.zone === cur.zone;
              const ex = c.verdict === "exceeds";
              const o = off(c);
              return (
                <g key={c.zone} onClick={() => setZid(c.zone)} style={{ cursor: "pointer" }}>
                  {on ? <rect className={l.band} x={0} y={y - rowH / 2 + 2} width={w} height={rowH - 2} /> : null}
                  <text className={ex || on ? m.rowName : m.rowSub} x={0} y={y + 4}>
                    Z{c.zone}
                    {compact ? "" : ` · ${c.zoneName}`}
                  </text>
                  {!c.a || !c.b ? null : (
                    <>
                      {([
                        [c.a, A, -5],
                        [c.b, B, 5],
                      ] as const).map(([r, d, dy]) => (
                        <g key={d.code}>
                          <path d={`M${X(r.min - o)} ${y + dy}H${X(r.max - o)}`} stroke={d.colour} strokeWidth={ex ? 4 : 3} opacity={ex ? 0.7 : 0.4} strokeLinecap="round" />
                          <Mark role={d.role} x={X(r.med - o)} y={y + dy} colour={d.colour} r={3.6} />
                        </g>
                      ))}
                    </>
                  )}
                  {!compact ? (
                    <text className={ex ? m.val : m.rowSub} x={w - rightPad} y={y + 4} textAnchor="end">
                      {verdictText(c)}
                    </text>
                  ) : ex ? (
                    <text className={m.val} x={w - rightPad} y={y - 6} textAnchor="end" style={{ fontSize: 10 }}>
                      exceeds
                    </text>
                  ) : null}
                </g>
              );
            })}
            {ticks.map((t, i) => (
              <text key={t} className={m.axTick} x={X(t)} y={height - 8} textAnchor="middle">
                {desc.relative && t > 0 ? "+" : ""}
                {minus(String(t))}
                {i === ticks.length - 1 ? ` ${desc.unit}` : ""}
              </text>
            ))}
          </svg>
          <p className={s.axisNote}>
            {desc.relative
              ? "Station, m, relative to the midpoint of the two drivers' medians in each zone; negative is earlier on the lap."
              : `${desc.label}, ${desc.unit}.`}{" "}
            Bars span each driver&apos;s laps under method D; heavier bars are contrasts that exceed within-driver variation.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              Z{cur.zone} · {cur.zoneName}, {desc.label.toLowerCase()}
            </caption>
            <tbody>
              {!cur.a || !cur.b ? (
                <tr>
                  <th scope="row">Laps</th>
                  <td>too few with data</td>
                </tr>
              ) : (
                <>
                  <tr>
                    <th scope="row">{A.code}, median</th>
                    <td>
                      {fmt(cur.a.med)} {desc.unit} ({cur.a.n})
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">{A.code}, laps</th>
                    <td>
                      {fmt(cur.a.min)} to {fmt(cur.a.max)}
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">{B.code}, median</th>
                    <td>
                      {fmt(cur.b.med)} {desc.unit} ({cur.b.n})
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">{B.code}, laps</th>
                    <td>
                      {fmt(cur.b.min)} to {fmt(cur.b.max)}
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">Δ medians</th>
                    <td>
                      {sgn(cur.delta, desc.dp)} {desc.unit}
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">Verdict</th>
                    <td>
                      {verdictText(cur)}, {cur.methodsSeparated} of 4 methods
                    </td>
                  </tr>
                </>
              )}
            </tbody>
          </table>
          {cur.segments && cur.verdict !== "too few laps" ? (
            <p className={s.readNote}>
              <strong>Δ within each segment:</strong> {minus(cur.segments.replace(/:/g, " ").replace(/ (Q\d)/g, "; $1"))}
            </p>
          ) : null}
          <p className={s.readNote}>
            {desc.kind}. Lap values from {A.code}&apos;s 8 and {B.code}&apos;s 7 eligible laps; Δ is {A.code} minus {B.code}. Removed frozen-feed samples
            count as unknown; no descriptor is interpolated across them.
          </p>
        </div>
      </div>
    </div>
  );
}
