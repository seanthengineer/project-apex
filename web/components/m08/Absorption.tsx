"use client";

/**
 * M08 scene 04 instrument: does a prediction follow its own timing label?
 * For the chosen method, each session's fitted absorption slope β (consistent
 * label errors, full pipeline) with its 95 % interval, against the
 * pre-registered limit |β| ≤ 0.05, and the two pooled estimates. Twelve
 * development sessions, then the five prospective sessions that could be
 * tested. The deliberately leaky control shows that the test responds.
 *
 * One tab stop: the arrow keys move between sessions; Home and End go to the
 * first and last.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import { fmt } from "@/components/m02/model";
import type { Pooled, Slope } from "./facts";
import { METHODS, type Method, type Panel } from "./kinds";

const METHOD_TEXT: Record<Method, [string, string]> = {
  K0: ["K0", "the method M06 favoured"],
  D: ["D", "M02's frozen method"],
  "K0-LO": ["K0-LO", "K0, line-only boundaries"],
  "D-LO": ["D-LO", "D, line-only boundaries"],
  "D-leak": ["Leaky control", "built to follow the label"],
};

const b3 = (v: number) => fmt.signed(v, 3);

export function Absorption({
  slopes,
  pooled,
  limit,
}: {
  slopes: Readonly<Record<Method, readonly Slope[]>>;
  pooled: Readonly<Record<Panel, Readonly<Record<Method, Pooled>>>>;
  limit: number;
}) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [method, setMethod] = useState<Method>("D");
  const list = slopes[method];
  const [row, setRow] = useState(() => Math.max(0, list.findIndex((x) => x.label === "Portimão 2021")));

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(220, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const labelW = compact ? 112 : 190;
  const rightPad = compact ? 10 : 24;
  const rowH = compact ? 20 : 22;
  const top = 30;
  const dev = list.filter((x) => x.panel === "development").length;
  const gapAfterDev = 26;
  const pooledTop = top + list.length * rowH + gapAfterDev + 22;
  const height = pooledTop + 2 * rowH + 34;
  const yOf = (i: number) => top + i * rowH + (i >= dev ? gapAfterDev : 0) + rowH / 2;

  // Axis: at least ±0.3, wide enough for every interval of the chosen method.
  const all = [...list.flatMap((x) => [x.lo, x.hi]), pooled.development[method].lo, pooled.development[method].hi, pooled.prospective[method].hi];
  const lo = Math.min(-0.3, Math.floor(Math.min(...all) * 10) / 10);
  const hi = Math.max(0.3, Math.ceil(Math.max(...all) * 10) / 10);
  const X = (v: number) => Math.round((labelW + ((v - lo) / (hi - lo)) * (w - labelW - rightPad)) * 10) / 10;
  const ticks: number[] = [];
  const step = hi - lo > 1 ? 0.25 : 0.1;
  for (let t = Math.ceil(lo / step) * step; t <= hi + 1e-9; t += step) ticks.push(Math.round(t * 100) / 100);

  const i = Math.min(row, list.length - 1);
  const sel = list[i];
  const inside = Math.abs(sel.beta) <= limit && sel.lo >= -limit && sel.hi <= limit;
  const clears = sel.lo > limit || sel.hi < -limit;
  const verdict = inside ? "inside the limit, interval included" : clears ? "outside: the interval clears the limit" : Math.abs(sel.beta) <= limit ? "estimate inside, interval reaches past the limit" : "estimate outside the limit";

  const onKey = (e: React.KeyboardEvent) => {
    let r = i;
    if (e.key === "ArrowDown" || e.key === "ArrowRight") r = Math.min(list.length - 1, r + 1);
    else if (e.key === "ArrowUp" || e.key === "ArrowLeft") r = Math.max(0, r - 1);
    else if (e.key === "Home") r = 0;
    else if (e.key === "End") r = list.length - 1;
    else return;
    e.preventDefault();
    setRow(r);
  };
  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    const b = e.currentTarget.getBoundingClientRect();
    const py = ((e.clientY - b.top) / b.height) * height;
    let best = 0;
    list.forEach((_, k) => {
      if (Math.abs(yOf(k) - py) < Math.abs(yOf(best) - py)) best = k;
    });
    setRow(best);
  };
  const valueText = `${sel.label}, ${METHOD_TEXT[method][0]}: β ${b3(sel.beta)}, 95 % interval ${b3(sel.lo)} to ${b3(sel.hi)}; ${verdict}.`;
  const bandTop = top - 8;
  const bandBottom = pooledTop + 2 * rowH;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Method">
          <span className={l.controlsLbl}>Method</span>
          {METHODS.map((k) => (
            <button key={k} type="button" className={s.preset} aria-pressed={method === k} onClick={() => setMethod(k)}>
              {METHOD_TEXT[k][0]}
              <span className={s.presetRange}>{METHOD_TEXT[k][1]}</span>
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
            aria-label="Absorption slope by session. Arrow keys move between sessions."
            aria-valuemin={1}
            aria-valuemax={list.length}
            aria-valuenow={i + 1}
            aria-valuetext={valueText}
            onKeyDown={onKey}
            onPointerDown={pick}
          >
            <rect className={l.band} x={X(-limit)} y={bandTop} width={X(limit) - X(-limit)} height={bandBottom - bandTop} />
            <text className={m.bandLbl} x={X(limit) + 4} y={top - 14}>
              limit ±{limit}
            </text>
            <path className={m.axis} d={`M${X(0)} ${bandTop}V${bandBottom}`} />
            {ticks.map((t) => (
              <g key={t}>
                <text className={m.axTick} x={X(t)} y={height - 6} textAnchor="middle">
                  {t === 0 ? "0" : fmt.signed(t, step < 0.2 ? 1 : 2)}
                </text>
              </g>
            ))}
            <text className={m.colHead} x={0} y={top - 14}>
              Development
            </text>
            <text className={m.colHead} x={0} y={top + dev * rowH + gapAfterDev - 6}>
              Prospective
            </text>
            {list.map((x, k) => {
              const y = yOf(k);
              const on = k === i;
              return (
                <g key={x.key}>
                  <text className={on ? m.rowName : m.rowSub} x={0} y={y + 4} style={compact ? { fontSize: 11 } : undefined}>
                    {x.label}
                  </text>
                  <path className={on ? l.ruleStrong : l.rule} d={`M${X(x.lo)} ${y}H${X(x.hi)}`} />
                  <circle cx={X(x.beta)} cy={y} r={on ? 5 : 3.6} className={on ? l.markSel : l.mark} />
                </g>
              );
            })}
            <text className={m.colHead} x={0} y={pooledTop - 8}>
              Pooled
            </text>
            {(["development", "prospective"] as const).map((p, k) => {
              const y = pooledTop + k * rowH + rowH / 2;
              const q = pooled[p][method];
              const d = 5.5;
              return (
                <g key={p}>
                  <text className={m.rowName} x={0} y={y + 4} style={compact ? { fontSize: 11 } : undefined}>
                    {p === "development" ? `${q.sessions} development` : `${q.sessions} prospective`}
                  </text>
                  <path className={l.ruleStrong} d={`M${X(q.lo)} ${y}H${X(q.hi)}`} />
                  <path className={l.mark} d={`M${X(q.beta) - d} ${y}L${X(q.beta)} ${y - d}L${X(q.beta) + d} ${y}L${X(q.beta)} ${y + d}Z`} />
                </g>
              );
            })}
          </svg>
          <p className={s.axisNote}>
            β is the fitted slope of the prediction change on the applied label error: 0 means no linear association, 1 means the prediction
            copies the error. Consistent errors in the sector values, full pipeline; intervals resample folds or circuits, never laps.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              {sel.label}, {METHOD_TEXT[method][0]}
            </caption>
            <tbody>
              <tr>
                <th scope="row">Evidence</th>
                <td>{sel.panel === "development" ? "development session" : "prospective, opened after the freeze"}</td>
              </tr>
              <tr>
                <th scope="row">β</th>
                <td>
                  {b3(sel.beta)} [{b3(sel.lo)}, {b3(sel.hi)}]
                </td>
              </tr>
              <tr>
                <th scope="row">Against ±{limit}</th>
                <td>{verdict}</td>
              </tr>
              <tr>
                <th scope="row">Largest move</th>
                <td>{fmt.n(sel.maxDeltaMs, 1)} ms</td>
              </tr>
              <tr>
                <th scope="row">Laps, folds</th>
                <td>
                  {sel.n}, {sel.groups}
                </td>
              </tr>
              {(["development", "prospective"] as const).map((p) => (
                <tr key={p}>
                  <th scope="row">Pooled, {p}</th>
                  <td>
                    {b3(pooled[p][method].beta)} [{b3(pooled[p][method].lo)}, {b3(pooled[p][method].hi)}]
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={s.readNote}>
            A slope bounds only a response proportional to the error. A move that is large but not proportional, or that differs in sign
            between circuits, is not bounded by it.
          </p>
        </div>
      </div>
    </div>
  );
}
