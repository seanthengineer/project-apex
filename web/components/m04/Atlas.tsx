"use client";

/**
 * M04 scene 03 instrument: the corner atlas, one zone at a time.
 *
 * For the selected zone it draws the observed event brackets of both deciding
 * laps on the shared station axis (method D registration): each bracket runs
 * from the last car sample before a transition to the first after it, so its
 * width is the sampling uncertainty, not a confidence interval. An event's
 * order is called observed only where the two brackets are disjoint under all
 * four registration methods (report section 6); elsewhere the brackets
 * overlap and no order is claimed. Station differences are metres, not time:
 * nothing here allocates lap time to a zone (publication policy v2.0).
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";

type Ev = "lift" | "brake_on" | "decel_onset" | "min_speed" | "brake_off" | "pickup" | "full_throttle";
type Br = { lo: number; hi: number } | null;
export type AtlasZone = { id: number; name: string; kinks: string; start: number; entry: number; apex: number; exit: number | null; end: number; vMinRef: number };
export type AtlasDesc = { zone: number; minSpeed: number; gearAtMin: number; entryMax: number; peakDecel: number; ev: Record<Ev, Br> };
export type AtlasCompare = { zone: number; event: Ev; lo: number | null; hi: number | null; disjoint: boolean; n: number };
export type AtlasDriver = { code: string; team: string; colour: string; role: "A" | "B" };

type Props = {
  zones: readonly AtlasZone[];
  a: readonly AtlasDesc[];
  b: readonly AtlasDesc[];
  compare: readonly AtlasCompare[];
  drivers: readonly [AtlasDriver, AtlasDriver];
  events: readonly Ev[];
  names: Record<Ev, string>;
  start: number;
};

const r1 = (v: number) => Math.round(v * 10) / 10;
const VERB: Record<Ev, [string, string]> = {
  lift: ["earlier", "later"],
  brake_on: ["earlier", "later"],
  decel_onset: ["earlier", "later"],
  min_speed: ["earlier", "later"],
  brake_off: ["earlier", "later"],
  pickup: ["earlier", "later"],
  full_throttle: ["earlier", "later"],
};

function Mark({ role, x, y, colour }: { role: "A" | "B"; x: number; y: number; colour: string }) {
  return role === "A" ? (
    <circle cx={x} cy={y} r={4.4} fill={colour} stroke="var(--paper)" strokeWidth={1} />
  ) : (
    <rect x={x - 4} y={y - 4} width={8} height={8} fill={colour} stroke="var(--paper)" strokeWidth={1} />
  );
}

export function Atlas({ zones, a, b, compare, drivers, events, names, start }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [zid, setZid] = useState(start);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(300, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const z = zones.find((x) => x.id === zid)!;
  const da = a.find((x) => x.zone === zid)!;
  const db = b.find((x) => x.zone === zid)!;
  const cmp = (e: Ev) => compare.find((c) => c.zone === zid && c.event === e)!;
  const [A, B] = drivers;

  const compact = w < 620;
  const labelW = compact ? 0 : 150;
  const rightPad = compact ? 12 : 24;
  const top = 50;
  const rowH = compact ? 58 : 36;
  const height = top + events.length * rowH + 30;

  const all = events.flatMap((e) => [da.ev[e], db.ev[e]]).filter((x): x is { lo: number; hi: number } => !!x);
  const lo = Math.max(z.start, Math.min(z.entry, ...all.map((x) => x.lo)) - 40);
  const hi = Math.min(z.end, Math.max(z.exit ?? z.apex, ...all.map((x) => x.hi)) + 40);
  const X = (v: number) => r1(labelW + ((v - lo) / (hi - lo)) * (w - labelW - rightPad));
  const span = hi - lo;
  const step = span > 400 ? 100 : span > 180 ? 50 : 25;
  const ticks: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) ticks.push(t);

  const phases = [
    { name: "approach", from: z.start, to: z.entry },
    { name: "entry", from: z.entry, to: z.apex },
    { name: "exit", from: z.apex, to: z.exit ?? z.end },
    ...(z.exit !== null ? [{ name: "straight", from: z.exit, to: z.end }] : []),
  ]
    .map((p) => ({ ...p, from: Math.max(p.from, lo), to: Math.min(p.to, hi) }))
    .filter((p) => p.to - p.from > 1);

  const resolved = events.filter((e) => cmp(e).disjoint);
  const say = (e: Ev) => {
    const c = cmp(e);
    const near = Math.round(Math.min(Math.abs(c.lo!), Math.abs(c.hi!)));
    const far = Math.round(Math.max(Math.abs(c.lo!), Math.abs(c.hi!)));
    return `${A.code} ${near} to ${far} m ${c.lo! < 0 ? VERB[e][0] : VERB[e][1]}`;
  };
  const dMin = da.minSpeed - db.minSpeed;
  const zoneLabel = `Z${z.id} · ${z.name}`;
  const describe = `${zoneLabel}, stations ${Math.round(lo)} to ${Math.round(hi)} m. ${resolved.length ? `Observed order: ${resolved.map((e) => `${names[e]}, ${say(e)}`).join("; ")}.` : "No event order is resolved in this zone."}`;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Zone">
          <span className={l.controlsLbl}>Zone</span>
          {zones.map((x) => (
            <button key={x.id} type="button" className={s.preset} aria-pressed={zid === x.id} onClick={() => setZid(x.id)}>
              Z{x.id}
              <span className={s.presetRange}>{x.name}</span>
            </button>
          ))}
        </div>
        <div className={s.legend} aria-label="Legend">
          {drivers.map((d) => (
            <span key={d.code} className={s.legendItem}>
              <svg width="22" height="12" aria-hidden="true">
                <path d="M2 6H20" stroke={d.colour} strokeWidth={1.6} />
                <Mark role={d.role} x={11} y={6} colour={d.colour} />
              </svg>
              {d.code}, {d.team}
            </span>
          ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg className={s.plot} width={w} height={height} viewBox={`0 0 ${w} ${height}`} role="img" aria-label={describe}>
            {phases.map((p, i) => (
              <g key={p.name}>
                {i % 2 === 0 ? <rect className={l.band} x={X(p.from)} y={top - 14} width={Math.max(0, X(p.to) - X(p.from))} height={events.length * rowH + 6} /> : null}
                {X(p.to) - X(p.from) > 44 ? (
                  <text className={m.colSub} x={X(p.from) + 4} y={top - 20}>
                    {p.name}
                  </text>
                ) : null}
              </g>
            ))}
            <text className={m.colHead} x={compact ? 0 : 0} y={14}>
              {zoneLabel}
              {z.kinks ? `, with ${z.kinks}` : ""}
            </text>
            <path className={l.cut} d={`M${X(z.apex)} ${top - 14}V${top + events.length * rowH - 8}`} />
            {events.map((e, k) => {
              const y = top + k * rowH + (compact ? 34 : rowH / 2);
              const c = cmp(e);
              const status =
                c.n === 0 ? (!da.ev[e] && !db.ev[e] ? "neither lap" : "one lap only") : c.disjoint ? "order observed" : "brackets overlap";
              return (
                <g key={e}>
                  <text className={c.disjoint ? m.rowName : m.rowSub} x={0} y={compact ? y - 19 : y - 1}>
                    {names[e]}
                  </text>
                  <text className={m.rowSub} x={compact ? w - rightPad : 0} y={compact ? y - 19 : y + 12} textAnchor={compact ? "end" : "start"} opacity={c.disjoint ? 1 : 0.7}>
                    {status}
                  </text>
                  {([
                    [da.ev[e], A, -6],
                    [db.ev[e], B, 6],
                  ] as const).map(([br, d, dy]) =>
                    br ? (
                      <g key={d.code}>
                        <path d={`M${X(br.lo)} ${y + dy - 3}v6M${X(br.lo)} ${y + dy}H${X(br.hi)}M${X(br.hi)} ${y + dy - 3}v6`} stroke={d.colour} strokeWidth={c.disjoint ? 2 : 1.3} fill="none" />
                        <Mark role={d.role} x={X((br.lo + br.hi) / 2)} y={y + dy} colour={d.colour} />
                      </g>
                    ) : (
                      <text key={d.code} className={m.rowSub} x={X(lo) + 2} y={y + dy + 4} style={{ fontSize: 10.5 }}>
                        {d.code}: none observed
                      </text>
                    ),
                  )}
                </g>
              );
            })}
            {ticks.map((t, i) => (
              <g key={t}>
                <path className={m.axis} d={`M${X(t)} ${height - 26}v5`} />
                <text className={m.axTick} x={X(t)} y={height - 8} textAnchor="middle">
                  {t}
                  {i === ticks.length - 1 ? " m" : ""}
                </text>
              </g>
            ))}
            <path className={m.axis} d={`M${X(lo)} ${height - 26}H${X(hi)}`} />
          </svg>
          <p className={s.axisNote}>
            Station on the shared reference, m. Each bar spans the last sample before a transition and the first after it; the mark is its midpoint.
            The burgundy line is the reference minimum-speed station. {hi < z.end ? `The zone continues to ${Math.round(z.end)} m.` : ""}
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>{zoneLabel}</caption>
            <tbody>
              <tr>
                <th scope="row">Minimum speed</th>
                <td>
                  {A.code} {da.minSpeed}, {B.code} {db.minSpeed} km/h
                </td>
              </tr>
              <tr>
                <th scope="row">Difference</th>
                <td>
                  {dMin > 0 ? "+" : dMin < 0 ? "−" : ""}
                  {Math.abs(dMin)} km/h{Math.abs(dMin) >= 3 ? ", 3 or more" : ""}
                </td>
              </tr>
              <tr>
                <th scope="row">Gear at minimum</th>
                <td>
                  {da.gearAtMin} and {db.gearAtMin}
                </td>
              </tr>
              <tr>
                <th scope="row">Reference minimum</th>
                <td>{Math.round(z.vMinRef)} km/h</td>
              </tr>
              <tr>
                <th scope="row">Orders observed</th>
                <td>{resolved.length ? `${resolved.length} of ${events.length}` : "none"}</td>
              </tr>
            </tbody>
          </table>
          {resolved.map((e) => (
            <p key={e} className={s.readNote}>
              <strong>{names[e]}</strong>: {say(e)}.
            </p>
          ))}
          <p className={s.readNote}>
            Observed: sampled minimum speeds (1 km/h steps) and event brackets from car samples about 0.24&nbsp;s apart. An order counts only where
            the brackets are disjoint under all four registration methods; the metres quoted span those methods. Station differences are not time
            differences.
          </p>
        </div>
      </div>
    </div>
  );
}
