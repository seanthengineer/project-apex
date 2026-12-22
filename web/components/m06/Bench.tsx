"use client";

/**
 * M06 scene 03 instrument: one circuit at a time, the withheld S1→S2 duration
 * error of the six methods the report tabulates, against an anchor-clock
 * offset δ applied to the target lap's start and finish anchors.
 *
 * Every value is a committed one: the penalised duration RMS per circuit and
 * method (report 7.1; failed laps scored at twice D's largest error, the
 * frozen R-fail rule), the offset follow-up at every 5 ms in the
 * pre-registered ±65 ms (E-path and E-dist were run at seven offsets only, and
 * are drawn only there), the unpenalised result on laps where D and K0 both
 * succeed, and the nested leave-one-circuit-out band coverage. δ is a
 * sensitivity input, not a measured clock offset. Nothing is recomputed here
 * but the differences printed in the readout.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import type { Circuit, Method } from "./facts";

const r1 = (v: number) => Math.round(v * 10) / 10;
const sgn = (v: number, dp = 1) => {
  const t = Math.abs(v).toFixed(dp);
  return Number(t) === 0 ? t : `${v < 0 ? "−" : "+"}${t}`;
};

/** How each method is drawn: the frozen baseline and the control in full ink, the other candidates soft, E as marks. */
const STYLE: Record<Method, { cls: string; line: boolean; mark?: "soft" | "hollow" }> = {
  D: { cls: l.ruleStrong, line: true },
  K0: { cls: l.trace, line: true },
  K1b: { cls: l.traceSoft, line: true },
  K1c: { cls: l.traceSoft, line: true },
  "E-path": { cls: "", line: false, mark: "soft" },
  "E-dist": { cls: "", line: false, mark: "hollow" },
};

export function Bench({ circuits, methods, start }: { circuits: readonly Circuit[]; methods: readonly Method[]; start: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [key, setKey] = useState(start);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(220, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const c = circuits.find((x) => x.key === key) ?? circuits[0];
  const compact = w < 620;
  const L = compact ? 36 : 52;
  const Rp = compact ? 54 : 74;
  const top = 26;
  const H = compact ? 300 : 340;
  const y0 = H - 40;
  const d0 = -65;
  const d1 = 65;
  const X = (d: number) => r1(L + ((d - d0) / (d1 - d0)) * (w - L - Rp));

  const vals = c.offsets.flatMap((o) => methods.map((k) => o.rms[k]).filter((v): v is number => v !== undefined));
  const raw = Math.max(...vals) / 4;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((k) => k >= raw)!;
  const yMax = Math.ceil(Math.max(...vals) / step) * step;
  const Y = (v: number) => r1(y0 - (v / yMax) * (y0 - top));
  const yTicks: number[] = [];
  for (let t = 0; t <= yMax + 1e-9; t += step) yTicks.push(Math.round(t * 100) / 100);
  const xTicks = compact ? [-60, -30, 0, 30, 60] : [-60, -45, -30, -15, 0, 15, 30, 45, 60];

  // Labels at the right-hand end, nudged apart so they never overlap.
  const last = c.offsets[c.offsets.length - 1];
  const ends = methods
    .map((k) => {
      const pts = c.offsets.filter((o) => o.rms[k] !== undefined);
      return { k, y: Y(pts[pts.length - 1].rms[k]!) };
    })
    .sort((a, b) => a.y - b.y);
  for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 13) ends[i].y = ends[i - 1].y + 13;

  const zero = c.offsets.find((o) => o.delta === 0)!;
  const first = c.offsets[0];
  const lineFor = (k: Method) =>
    c.offsets
      .filter((o) => o.rms[k] !== undefined)
      .map((o, i) => `${i ? "L" : "M"}${X(o.delta)} ${Y(o.rms[k]!)}`)
      .join("");

  const fails = (k: Method) => (c.fail[k] ? `, ${c.fail[k]} failed` : "");

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Circuit">
          <span className={l.controlsLbl}>Circuit</span>
          {circuits.map((x) => (
            <button key={x.key} type="button" className={s.preset} aria-pressed={x.key === c.key} onClick={() => setKey(x.key)}>
              {x.name}
              <span className={s.presetRange}>{x.year}</span>
            </button>
          ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg
            className={s.plot}
            width={w}
            height={H}
            viewBox={`0 0 ${w} ${H}`}
            role="img"
            aria-label={`${c.name} ${c.year}: withheld S1 to S2 duration RMS against an anchor-clock offset from −65 to +65 ms. D ${first.rms.D!.toFixed(1)} to ${last.rms.D!.toFixed(1)} ms; K0 ${zero.rms.K0!.toFixed(1)} ms at every offset.`}
          >
            <text className={s.channel} x={L} y={12}>
              Duration RMS, ms
            </text>
            {yTicks.map((t) => (
              <g key={t}>
                <path className={t === 0 ? m.axis : s.openGrid1} d={`M${L} ${Y(t)}H${w - Rp}`} />
                <text className={m.axTick} x={L - 6} y={Y(t) + 4} textAnchor="end">
                  {t}
                </text>
              </g>
            ))}
            {xTicks.map((t, i) => (
              <text key={t} className={m.axTick} x={X(t)} y={H - 18} textAnchor="middle">
                {t > 0 ? "+" : t < 0 ? "−" : ""}
                {Math.abs(t)}
                {i === xTicks.length - 1 ? " ms" : ""}
              </text>
            ))}
            <path className={m.refLine} d={`M${X(0)} ${top - 6}V${y0}`} />
            <text className={m.bandLbl} x={X(0) + 5} y={top + 4}>
              recorded anchors
            </text>
            {methods.map((k) => {
              const st = STYLE[k];
              if (st.line) return <path key={k} className={st.cls} d={lineFor(k)} fill="none" />;
              return (
                <g key={k}>
                  {c.offsets
                    .filter((o) => o.rms[k] !== undefined)
                    .map((o) => (
                      <circle key={o.delta} cx={X(o.delta)} cy={Y(o.rms[k]!)} r={3} className={st.mark === "hollow" ? l.markHollow : l.markSoft} />
                    ))}
                </g>
              );
            })}
            {methods.map((k) => (
              <circle key={k} cx={X(0)} cy={Y(zero.rms[k]!)} r={k === "D" || k === "K0" ? 3.6 : 2.6} className={k === "D" || k === "K0" ? l.mark : l.markSoft} />
            ))}
            {ends.map((e) => (
              <text key={e.k} className={e.k === "D" || e.k === "K0" ? m.rowName : m.rowSub} x={w - Rp + 8} y={e.y + 4} style={{ fontSize: compact ? 11 : 12.5 }}>
                {e.k}
              </text>
            ))}
            <text className={m.axTick} x={w - Rp} y={H - 2} textAnchor="end">
              anchor-clock offset δ
            </text>
          </svg>
          <p className={s.axisNote}>
            Withheld S1→S2 duration error of every scored lap, root mean square, against an offset δ added to the target lap&apos;s start and
            finish anchors. δ is a sensitivity input over the pre-registered ±65&nbsp;ms, not a measured clock error. K0 uses no target-lap
            anchor, so its line is flat; steps in the other lines are laps failing and being scored by the penalty rule.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              {c.name} {c.year}
            </caption>
            <tbody>
              <tr>
                <th scope="row">Laps scored</th>
                <td>{c.n}</td>
              </tr>
              <tr>
                <th scope="row">Line speed, S1 and S2</th>
                <td>
                  {c.v[0]} and {c.v[1]} km/h
                </td>
              </tr>
              {methods.map((k) => (
                <tr key={k}>
                  <th scope="row">{k}</th>
                  <td>
                    {c.rms[k].toFixed(1)} ms{fails(k)}
                  </td>
                </tr>
              ))}
              <tr>
                <th scope="row">K0 − D</th>
                <td>{sgn(c.rms.K0 - c.rms.D)} ms</td>
              </tr>
              <tr>
                <th scope="row">Both succeed, K0 − D</th>
                <td>{sgn(c.both.K0 - c.both.D)} ms</td>
              </tr>
              <tr>
                <th scope="row">K0 band coverage</th>
                <td>{c.band.cov.toFixed(3)}</td>
              </tr>
            </tbody>
          </table>
          <p className={s.readNote}>
            Across the offsets, D runs from {first.rms.D!.toFixed(1)} to {last.rms.D!.toFixed(1)}&nbsp;ms and K0 stays at{" "}
            {zero.rms.K0!.toFixed(1)}&nbsp;ms. RMS at the recorded anchors, penalty rule applied; &ldquo;both succeed&rdquo; drops the laps either
            method failed. Coverage is the share of laps inside K0&apos;s speed-only band, held out by circuit (target 0.90 to 0.98).
          </p>
        </div>
      </div>
    </div>
  );
}
