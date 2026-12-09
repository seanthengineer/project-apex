"use client";

/**
 * Scene 05 instrument: the 200 withheld official timing-line crossings of
 * the Suzuka development study, each predicted by all seven methods.
 *
 * Every mark is one CALCULATED error from the committed result table
 * (docs/research/m02b/results/suzuka_heldout_all_methods.csv):
 * predicted minus official crossing time, ms; positive means the method
 * places the crossing later. The vertical spread inside a row only keeps
 * marks apart (each crossing has the same offset in every row, so one
 * crossing can be followed down the rows); it carries no value.
 *
 * One crossing is selected at a time and highlighted in every row. The
 * arrow keys step through the crossings shown, ordered by E-path's error.
 * Driver codes identify laps only; no performance reading is made.
 */
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { METHOD_CODES, RECORD, fmt, type HeldOutEvent } from "./model";
import s from "../m01/chapter.module.css";
import m from "./m02.module.css";

type Filter = "both" | "S1" | "S2";

const LIM = 330;
const mean = (xs: number[]) => xs.reduce((p, q) => p + q, 0) / xs.length;
const sd = (xs: number[]) => {
  const mu = mean(xs);
  return Math.sqrt(xs.reduce((p, q) => p + (q - mu) ** 2, 0) / (xs.length - 1));
};
/** Fixed offset for crossing i, the same in every row: -4..4 steps. */
const spreadOf = (i: number) => ((i * 7) % 9) - 4;

export function HeldOut({ events }: { events: HeldOutEvent[] }) {
  const uid = useId();
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [filter, setFilter] = useState<Filter>("both");
  const start = useMemo(() => {
    const i = events.findIndex((e) => e.drv === "VER" && e.lap === 16 && e.line === "S2");
    return i >= 0 ? i : 0;
  }, [events]);
  const [sel, setSel] = useState(start);
  const dragging = useRef(false);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const shown = useMemo(
    () => events.map((e, i) => ({ e, i })).filter(({ e }) => filter === "both" || e.line === filter),
    [events, filter],
  );
  const order = useMemo(() => [...shown].sort((a, b) => a.e.err["E-path"] - b.e.err["E-path"]).map(({ i }) => i), [shown]);
  const selShown = filter === "both" || events[sel].line === filter;

  const compact = w < 620;
  const labelW = compact ? 0 : 168;
  const padR = compact ? 8 : 14;
  const rowLabelH = compact ? 18 : 0;
  const rowH = compact ? 58 : 50;
  const top = 30;
  const iw = w - labelW - padR;
  const X = (v: number) => labelW + ((Math.max(-LIM, Math.min(LIM, v)) + LIM) / (2 * LIM)) * iw;
  const invX = (px: number) => ((px - labelW) / iw) * 2 * LIM - LIM;
  const rowY = (k: number) => top + k * rowH + rowLabelH + (rowH - rowLabelH) / 2;
  const step = compact ? 2.4 : 2.6;
  const height = top + METHOD_CODES.length * rowH + 34;
  const ticks = compact ? [-300, -150, 0, 150, 300] : [-300, -200, -100, 0, 100, 200, 300];

  const stats = useMemo(
    () =>
      METHOD_CODES.map((code) => {
        const xs = shown.map(({ e }) => e.err[code]);
        return { code, mean: mean(xs), sd: sd(xs) };
      }),
    [shown],
  );

  const pick = (px: number, py: number) => {
    const k = Math.min(METHOD_CODES.length - 1, Math.max(0, Math.floor((py - top) / rowH)));
    const code = METHOD_CODES[k];
    const v = invX(px);
    let best = sel;
    let bestD = Infinity;
    for (const { e, i } of shown) {
      const dx = Math.abs(X(e.err[code]) - px);
      const dy = Math.abs(rowY(k) + spreadOf(i) * step - py);
      const d = dx + dy * 0.6;
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    }
    if (Number.isFinite(v)) setSel(best);
  };

  const fromPointer = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    pick(((e.clientX - r.left) / r.width) * w, ((e.clientY - r.top) / r.height) * height);
  };

  const onKey = (e: React.KeyboardEvent) => {
    const at = order.indexOf(sel);
    let next: number | undefined;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") next = order[at < 0 ? 0 : Math.min(order.length - 1, at + 1)];
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") next = order[at < 0 ? 0 : Math.max(0, at - 1)];
    else if (e.key === "PageUp") next = order[Math.min(order.length - 1, Math.max(0, at) + 10)];
    else if (e.key === "PageDown") next = order[Math.max(0, at - 10)];
    else if (e.key === "Home") next = order[0];
    else if (e.key === "End") next = order[order.length - 1];
    else return;
    e.preventDefault();
    if (next !== undefined) setSel(next);
  };

  const ev = events[sel];
  const evName = `${ev.drv} lap ${ev.lap}, line ${ev.line}`;
  const gain = Math.abs(ev.err["E-path"]) - Math.abs(ev.err.D);
  const valueText = `${evName}. ${METHOD_CODES.map((c) => `${c} ${fmt.signed(ev.err[c], 1)} ms`).join(", ")}.`;

  const changeFilter = (f: Filter) => {
    setFilter(f);
    if (f !== "both" && events[sel].line !== f) {
      const i = events.findIndex((e) => e.drv === ev.drv && e.lap === ev.lap && e.line === f);
      setSel(i >= 0 ? i : events.findIndex((e) => e.line === f));
    }
  };

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={m.filters} role="group" aria-label="Timing line shown">
          <span className={m.filtersLbl}>Withheld line</span>
          {(
            [
              ["both", "Both", "200 crossings"],
              ["S1", "Sector 1 line", "100"],
              ["S2", "Sector 2 line", "100"],
            ] as const
          ).map(([f, name, n]) => (
            <button key={f} type="button" className={s.preset} aria-pressed={filter === f} onClick={() => changeFilter(f)}>
              {name}
              <span className={s.presetRange}>{n}</span>
            </button>
          ))}
        </div>
        <div className={s.legend} aria-label="Legend">
          <span className={s.legendItem}>
            <svg width="22" height="12" aria-hidden="true">
              <circle cx="11" cy="6" r="2.6" className={m.ev} style={{ opacity: 0.6 }} />
            </svg>
            One withheld crossing
          </span>
          <span className={s.legendItem}>
            <svg width="30" height="12" aria-hidden="true">
              <path d="M2 6H28M2 2V10M28 2V10" className={m.spread} />
            </svg>
            Mean ± 1 SD of the errors shown
          </span>
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg
            className={s.plot}
            width={w}
            height={height}
            viewBox={`0 0 ${w} ${height}`}
            role="slider"
            tabIndex={0}
            aria-label="Withheld crossings. Arrow keys step through them in order of E-path's error."
            aria-valuemin={1}
            aria-valuemax={order.length}
            aria-valuenow={Math.max(1, order.indexOf(sel) + 1)}
            aria-valuetext={valueText}
            aria-describedby={`${uid}-note`}
            onKeyDown={onKey}
            onPointerDown={(e) => {
              dragging.current = true;
              e.currentTarget.setPointerCapture(e.pointerId);
              fromPointer(e);
            }}
            onPointerMove={(e) => {
              if (dragging.current || e.pointerType === "mouse") fromPointer(e);
            }}
            onPointerUp={() => {
              dragging.current = false;
            }}
            onPointerCancel={() => {
              dragging.current = false;
            }}
          >
            <text className={s.channel} x={labelW} y={12}>
              Predicted minus official crossing time, ms
            </text>
            {ticks.map((v) => (
              <g key={v}>
                <path className={v === 0 ? m.zero : s.grid} d={`M${X(v)} ${top - 6}V${top + METHOD_CODES.length * rowH}`} />
                <text className={s.tick} x={X(v)} y={top + METHOD_CODES.length * rowH + 15} textAnchor="middle">
                  {fmt.signed(v)}
                </text>
              </g>
            ))}
            <text className={m.bandLbl} x={X(0) + 5} y={top + METHOD_CODES.length * rowH + 30}>
              later →
            </text>
            <text className={m.bandLbl} x={X(0) - 5} y={top + METHOD_CODES.length * rowH + 30} textAnchor="end">
              ← earlier
            </text>

            {METHOD_CODES.map((code, k) => {
              const st = stats[k];
              const rec = RECORD.heldOutSd[code];
              const y = rowY(k);
              const key = code === "D" || code === "E-path";
              return (
                <g key={code} className={key ? m.rowKey : undefined}>
                  <path className={s.grid} d={`M${compact ? 0 : labelW} ${top + k * rowH}H${w - padR}`} />
                  <text className={m.rowName} x={0} y={compact ? top + k * rowH + 13 : y - 3}>
                    {code}
                  </text>
                  <text
                    className={m.rowSub}
                    x={compact ? w - padR : 0}
                    y={compact ? top + k * rowH + 13 : y + 12}
                    textAnchor={compact ? "end" : "start"}
                  >
                    {filter === "both"
                      ? `SD ${fmt.n(rec[0], 1)} [${fmt.n(rec[1], 1)}, ${fmt.n(rec[2], 1)}]`
                      : `mean ${fmt.signed(st.mean, 0)}, SD ${fmt.n(st.sd, 1)}`}
                  </text>
                  <g>
                    {events.map((e, i) => {
                      const on = filter === "both" || e.line === filter;
                      return (
                        <circle
                          key={i}
                          cx={X(e.err[code])}
                          cy={y + spreadOf(i) * step}
                          r={compact ? 2.2 : 2.5}
                          className={on ? m.ev : `${m.ev} ${m.evOff}`}
                        />
                      );
                    })}
                  </g>
                  <path
                    className={m.spread}
                    d={`M${X(st.mean - st.sd)} ${y + 15}H${X(st.mean + st.sd)}M${X(st.mean - st.sd)} ${y + 12}V${y + 18}M${X(st.mean + st.sd)} ${y + 12}V${y + 18}M${X(st.mean)} ${y + 11}V${y + 19}`}
                  />
                </g>
              );
            })}

            {selShown ? (
              <g>
                <path
                  className={m.link}
                  d={METHOD_CODES.map((c, k) => `${k ? "L" : "M"}${X(ev.err[c]).toFixed(1)} ${(rowY(k) + spreadOf(sel) * step).toFixed(1)}`).join("")}
                />
                {METHOD_CODES.map((c, k) => (
                  <circle key={c} className={m.evSel} cx={X(ev.err[c])} cy={rowY(k) + spreadOf(sel) * step} r={4.6} />
                ))}
              </g>
            ) : null}
          </svg>
          <p className={s.axisNote}>
            {filter === "both" ? "All 200 crossings" : `The 100 crossings of the ${filter} line`}; errors beyond ±{LIM}&nbsp;ms would
            sit at the edge (none do). Row labels: {filter === "both" ? "SD and its recorded driver-cluster 95 % interval, ms" : "mean and SD of the crossings shown, ms"}.
          </p>
        </div>

        <div className={s.readout} aria-live="off">
          <table className={s.readTable}>
            <caption className={s.readCaption}>{evName}</caption>
            <thead>
              <tr>
                <th scope="col">Method</th>
                <th scope="col">Error, ms</th>
              </tr>
            </thead>
            <tbody>
              {METHOD_CODES.map((c) => (
                <tr key={c}>
                  <th scope="row">{c}</th>
                  <td>{fmt.signed(ev.err[c], 1)}</td>
                </tr>
              ))}
              <tr>
                <th scope="row">|E-path| − |D|</th>
                <td>{fmt.signed(gain, 1)}</td>
              </tr>
            </tbody>
          </table>
          <p id={`${uid}-note`} className={s.readNote}>
            Calculated: predicted minus official crossing time; positive means the method places the crossing
            later. {gain < 0 ? "Here E-path is closer than D." : gain > 0 ? "Here D is closer than E-path." : "Here the two are equally close."}{" "}
            Driver codes identify laps only. Arrow keys step through the crossings shown in order of E-path&apos;s
            error; Home and End go to the extremes.
          </p>
          <dl className={m.paired}>
            <dt>Paired, E-path minus D</dt>
            <dd>The same 200 crossings, driver-cluster bootstrap, 4,000 resamples. Positive means D is closer.</dd>
            {(
              [
                ["SD", RECORD.paired.sd],
                ["RMS", RECORD.paired.rms],
                ["Mean |e|", RECORD.paired.meanAbs],
              ] as const
            ).map(([name, [v, lo, hi]]) => (
              <dd key={name} className={m.pairedRow}>
                <span>{name}</span>
                <span>
                  {fmt.signed(v, 1)} ms [{fmt.signed(lo, 1)}, {fmt.signed(hi, 1)}]
                </span>
              </dd>
            ))}
            <dd className={m.pairedRow}>
              <span>E-path closer</span>
              <span>
                {RECORD.paired.ePathCloser} of {RECORD.paired.events}
              </span>
            </dd>
          </dl>
        </div>
      </div>
    </div>
  );
}
