"use client";

/**
 * M09 scene 03 instrument: the corner-phase anatomy of the showcase battle
 * (Mugello 2020 pole, HAM lap 10 against BOT lap 8), zone by zone. Each event
 * is drawn as its sampling bracket under each of the four registration
 * methods, A filled and B hollow: the event happened somewhere inside the bar,
 * and bars that differ between methods show registration uncertainty, not a
 * different driving event. The readout lists every A-minus-B comparison of the
 * zone with its evidence level, worded as Figure C words it.
 *
 * One tab stop: the arrow keys, Home and End move between zones.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import type { AnatomyZone } from "./facts";
import { EVENTS, MEASURE, REG_METHODS } from "./kinds";

export function Anatomy({ zones, a, b }: { zones: readonly AnatomyZone[]; a: string; b: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [zi, setZi] = useState(0);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(220, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const z = zones[zi];
  const compact = w < 620;
  const labelW = compact ? 104 : 190;
  const rightPad = compact ? 8 : 16;
  const barH = compact ? 3 : 6;
  const barGap = 2;
  const groupGap = 6;
  const rowH = 2 * REG_METHODS.length * (barH + barGap) + groupGap + 14;
  const top = 8;
  const plotH = top + EVENTS.length * rowH;
  const height = plotH + 34;

  // Axis: every bracket of the zone, padded to whole tens of metres.
  const all = z.brackets.flatMap((x) => [x.lo, x.hi]);
  const lo = all.length ? Math.floor((Math.min(...all) - 5) / 10) * 10 : 0;
  const hi = all.length ? Math.ceil((Math.max(...all) + 5) / 10) * 10 : 100;
  const X = (v: number) => Math.round((labelW + ((v - lo) / (hi - lo)) * (w - labelW - rightPad)) * 10) / 10;
  const span = hi - lo;
  const step = span > 400 ? 100 : span > 160 ? 50 : span > 60 ? 20 : 10;
  const ticks: number[] = [];
  for (let t = Math.ceil(lo / step) * step; t <= hi; t += step) ticks.push(t);

  const onKey = (e: React.KeyboardEvent) => {
    let k = zi;
    if (e.key === "ArrowRight" || e.key === "ArrowDown") k = Math.min(zones.length - 1, k + 1);
    else if (e.key === "ArrowLeft" || e.key === "ArrowUp") k = Math.max(0, k - 1);
    else if (e.key === "Home") k = 0;
    else if (e.key === "End") k = zones.length - 1;
    else return;
    e.preventDefault();
    setZi(k);
  };
  const measured = z.entries.filter((x) => x.level === "Measured" && x.outcome === "robust").length;
  const valueText = `${z.zone}: ${z.entries.length} comparisons, ${measured} a measured difference.`;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Zone">
          <span className={l.controlsLbl}>Zone</span>
          {zones.map((x, k) => (
            <button key={x.zone} type="button" className={s.preset} aria-pressed={k === zi} onClick={() => setZi(k)}>
              {x.zone}
            </button>
          ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div className={s.plot} ref={box}>
          <svg
            viewBox={`0 0 ${w} ${height}`}
            width="100%"
            role="slider"
            tabIndex={0}
            aria-label={`Event brackets of ${a} and ${b} by zone. Arrow keys move between zones.`}
            aria-valuemin={1}
            aria-valuemax={zones.length}
            aria-valuenow={zi + 1}
            aria-valuetext={valueText}
            onKeyDown={onKey}
          >
            {ticks.map((t) => (
              <g key={t}>
                <path className={s.openGrid1} d={`M${X(t)} ${top - 4}V${plotH}`} />
                <text className={m.axTick} x={X(t)} y={plotH + 16} textAnchor="middle">
                  {t}
                </text>
              </g>
            ))}
            <text className={m.axTick} x={w - rightPad} y={plotH + 32} textAnchor="end">
              reference distance, m
            </text>
            {EVENTS.map((ev, r) => {
              const y0 = top + r * rowH;
              const mine = z.brackets.filter((x) => x.event === ev);
              return (
                <g key={ev}>
                  <text className={m.rowName} x={0} y={y0 + 16} style={compact ? { fontSize: 10.5 } : undefined}>
                    {MEASURE[ev].short}
                  </text>
                  {mine.length === 0 ? (
                    <text className={m.rowSub} x={labelW} y={y0 + 16}>
                      not observed on both laps
                    </text>
                  ) : null}
                  {(["A", "B"] as const).map((role, ri) =>
                    REG_METHODS.map((meth, mi) => {
                      const br = mine.find((x) => x.role === role && x.method === meth);
                      if (!br) return null;
                      const y = y0 + 4 + (ri * REG_METHODS.length + mi) * (barH + barGap) + (ri ? groupGap : 0);
                      const x0 = X(br.lo);
                      const wd = Math.max(1.5, X(br.hi) - x0);
                      return (
                        <rect
                          key={`${role}${meth}`}
                          x={x0}
                          y={y}
                          width={wd}
                          height={barH}
                          className={role === "A" ? l.bar : l.markHollow}
                          strokeWidth={role === "B" ? 0.9 : undefined}
                        />
                      );
                    }),
                  )}
                </g>
              );
            })}
          </svg>
          <p className={s.axisNote}>
            Each event of {a} (filled, upper four) and {b} (hollow, lower four) as its sampling bracket under registration methods B, C, D and
            E-path, top to bottom: the event happened somewhere inside the bar. Bars that differ between methods show registration uncertainty,
            not a different driving event.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              {z.zone}, {a} minus {b}
            </caption>
            <tbody>
              {z.entries.map((x) => (
                <tr key={x.quantity}>
                  <th scope="row">{x.short}</th>
                  <td style={{ whiteSpace: "normal" }}>
                    {x.level === "Measured" && x.outcome === "robust" ? <strong>{x.text}</strong> : x.text}
                    <span className={s.presetRange} style={{ display: "block" }}>
                      {x.level}, {x.outcome}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={s.readNote}>
            The bracketed envelope spans every method&apos;s sampling bracket: sampling and registration sensitivity together, not a statistical
            interval. One lap per driver; repetition is the next scene.
          </p>
        </div>
      </div>
    </div>
  );
}
