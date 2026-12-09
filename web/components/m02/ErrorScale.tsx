"use client";

/**
 * Scene 03 instrument: what a registration error costs in time.
 *
 * A lap placed δσ metres away from where it really was is read δσ / v early
 * or late (the report's passing-time SD, sd_σ / σ̇, section 2.5). Each mark
 * here is that arithmetic applied to one MEASURED speed sample of the two M01
 * laps: δt = δσ × 3,600 / v, with v in km/h and δt in ms. δσ is an input the
 * reader chooses, not a measured error.
 *
 * The cursor follows M01's contract: it never interpolates. Each lap reports
 * its nearest measured sample on its own speed-integrated distance; the arrow
 * keys step from one measured sample to the next (of either lap).
 */
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { fmt, nearestIndex } from "./model";
import s from "../m01/chapter.module.css";
import m from "./m02.module.css";

type LapIn = { driver: "VER" | "NOR"; lap: number; colour: string; distance: number[]; speed: number[] };

/** M02a: along-track scatter of the position samples, the default error. */
const DEFAULT_ERR = 2.3;
const MS_PER_M = (kmh: number) => 3600 / kmh;

function niceCeil(v: number) {
  const p = 10 ** Math.floor(Math.log10(v));
  const f = v / p;
  return (f <= 1 ? 1 : f <= 2 ? 2 : f <= 2.5 ? 2.5 : f <= 5 ? 5 : 10) * p;
}

export function ErrorScale({ laps }: { laps: [LapIn, LapIn] }) {
  const uid = useId();
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [err, setErr] = useState(DEFAULT_ERR);
  const slowest = useMemo(() => {
    const v = laps[0].speed;
    return laps[0].distance[v.indexOf(Math.min(...v))];
  }, [laps]);
  const [cursor, setCursor] = useState(slowest);
  const dragging = useRef(false);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const d0 = 0;
  const d1 = 5800;
  const padL = compact ? 40 : 52;
  const padR = compact ? 10 : 18;
  const iw = w - padL - padR;
  // The cursor label sits on the first line, the channel label on the second.
  const top = 40;
  const h = compact ? 190 : 260;
  const height = top + h + 40;
  const X = useCallback((d: number) => padL + ((d - d0) / (d1 - d0)) * iw, [padL, iw]);
  const invX = useCallback((px: number) => d0 + ((px - padL) / iw) * (d1 - d0), [padL, iw]);

  const vMin = Math.min(...laps.flatMap((l) => l.speed));
  const vMax = Math.max(...laps.flatMap((l) => l.speed));
  const yMax = niceCeil(err * MS_PER_M(vMin) * 1.04);
  const Y = (ms: number) => top + h * (1 - ms / yMax);
  const yTicks = [0, yMax / 4, yMax / 2, (3 * yMax) / 4, yMax];

  const drawn = useMemo(
    () =>
      laps.map((lap) =>
        lap.distance.map((d, i) => `${i ? "L" : "M"}${X(d).toFixed(1)} ${Y(err * MS_PER_M(lap.speed[i])).toFixed(1)}`).join(""),
      ),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [laps, X, err, yMax, h],
  );

  const stops = useMemo(() => [...laps[0].distance, ...laps[1].distance].sort((p, q) => p - q), [laps]);
  const near = laps.map((lap) => nearestIndex(lap.distance, cursor));

  const setFromPointer = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * w;
    setCursor(Math.min(d1, Math.max(d0, invX(px))));
  };

  const onKey = (e: React.KeyboardEvent) => {
    const at = stops.findIndex((v) => v > cursor + 1e-6);
    let prev = -1;
    for (let k = stops.length - 1; k >= 0; k--)
      if (stops[k] < cursor - 1e-6) {
        prev = k;
        break;
      }
    let next: number | undefined;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") next = at >= 0 ? stops[at] : undefined;
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") next = prev >= 0 ? stops[prev] : undefined;
    else if (e.key === "PageUp") next = stops[Math.min(stops.length - 1, (at >= 0 ? at : stops.length - 1) + 9)];
    else if (e.key === "PageDown") next = stops[Math.max(0, (prev >= 0 ? prev : 0) - 9)];
    else if (e.key === "Home") next = stops[0];
    else if (e.key === "End") next = stops[stops.length - 1];
    else return;
    e.preventDefault();
    if (next !== undefined) setCursor(next);
  };

  const readText = laps
    .map((lap, k) => {
      const i = near[k];
      return `${lap.driver} sample ${i + 1}: ${fmt.n(lap.distance[i], 1)} metres, ${lap.speed[i]} km/h, ${fmt.n(err * MS_PER_M(lap.speed[i]), 1)} milliseconds`;
    })
    .join("; ");

  const cx = X(cursor);
  const clip = `${uid}-clip`;
  const xTicks = compact ? [0, 2000, 4000] : [0, 1000, 2000, 3000, 4000, 5000];
  const gapY = Y(12);

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={s.legend} aria-label="Legend">
          {laps.map((lap) => (
            <span key={lap.driver} className={s.legendItem}>
              <svg width="30" height="12" aria-hidden="true">
                <path d="M1 6H29" stroke={lap.colour} strokeWidth="1.6" />
                {lap.driver === "VER" ? (
                  <circle cx="15" cy="6" r="3.4" fill={lap.colour} />
                ) : (
                  <rect x="11.6" y="2.6" width="6.8" height="6.8" fill={lap.colour} />
                )}
              </svg>
              {lap.driver} lap {lap.lap}
            </span>
          ))}
          <span className={s.legendItem}>
            <svg width="30" height="12" aria-hidden="true">
              <path d="M1 6H29" stroke="currentColor" strokeWidth="1" strokeDasharray="4 3" />
            </svg>
            12&nbsp;ms, the official lap gap (M01)
          </span>
        </div>
        <div className={m.errControl}>
          <label htmlFor={`${uid}-err`} className={m.errLabel}>
            Registration error, δσ
            <output htmlFor={`${uid}-err`} className={m.errValue}>
              {fmt.n(err, 1)}&nbsp;m
            </output>
          </label>
          <input
            id={`${uid}-err`}
            className={m.range}
            type="range"
            min={0.5}
            max={25}
            step={0.1}
            value={err}
            onChange={(e) => setErr(Number(e.target.value))}
            aria-describedby={`${uid}-errnote`}
          />
          <p id={`${uid}-errnote`} className={m.errNote}>
            {err === DEFAULT_ERR ? (
              <>Set to 2.3&nbsp;m, the along-track scatter of the position samples (M02a).</>
            ) : (
              <>
                A chosen value. <button type="button" className={m.textButton} onClick={() => setErr(DEFAULT_ERR)}>Reset to 2.3&nbsp;m</button>
              </>
            )}
          </p>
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
            aria-label="Sample cursor. Arrow keys step from one measured sample to the next."
            aria-valuemin={d0}
            aria-valuemax={d1}
            aria-valuenow={Math.round(cursor * 10) / 10}
            aria-valuetext={`Cursor at ${fmt.n(cursor, 1)} metres. ${readText}`}
            aria-describedby={`${uid}-note`}
            onKeyDown={onKey}
            onPointerDown={(e) => {
              dragging.current = true;
              e.currentTarget.setPointerCapture(e.pointerId);
              setFromPointer(e);
            }}
            onPointerMove={(e) => {
              if (dragging.current || e.pointerType === "mouse") setFromPointer(e);
            }}
            onPointerUp={() => {
              dragging.current = false;
            }}
            onPointerCancel={() => {
              dragging.current = false;
            }}
          >
            <defs>
              <clipPath id={clip}>
                <rect x={padL} y={0} width={iw} height={height} />
              </clipPath>
            </defs>
            <text className={s.channel} x={padL} y={top - 12}>
              Time error, ms
            </text>
            {yTicks.map((v) => (
              <g key={v}>
                <path className={s.grid} d={`M${padL} ${Y(v)}H${w - padR}`} />
                <text className={s.tick} x={padL - 6} y={Y(v) + 3.5} textAnchor="end">
                  {fmt.n(v, v % 1 ? 1 : 0)}
                </text>
              </g>
            ))}
            {gapY > top ? <path className={m.gapLine} d={`M${padL} ${gapY}H${w - padR}`} /> : null}

            <g clipPath={`url(#${clip})`}>
              {[1, 0].map((k) => (
                <path key={laps[k].driver} className={s.series} d={drawn[k]} stroke={laps[k].colour} strokeWidth={k === 0 ? 1.2 : 1.5} opacity={0.55} />
              ))}
              {laps.map((lap) => (
                <g key={`d${lap.driver}`} fill={lap.colour} className={s.dots}>
                  {lap.distance.map((d, i) => {
                    const x = X(d);
                    const y = Y(err * MS_PER_M(lap.speed[i]));
                    return lap.driver === "VER" ? (
                      <circle key={i} cx={x} cy={y} r={1.3} />
                    ) : (
                      <rect key={i} x={x - 1.2} y={y - 1.2} width={2.4} height={2.4} />
                    );
                  })}
                </g>
              ))}
              <path className={s.cursor} d={`M${cx} ${top - 4}V${top + h + 6}`} />
              {laps.map((lap, k) => {
                const i = near[k];
                const x = X(lap.distance[i]);
                const y = Y(err * MS_PER_M(lap.speed[i]));
                return (
                  <g key={`hit${lap.driver}`}>
                    <path className={s.hitLine} stroke={lap.colour} d={`M${x} ${top}V${top + h}`} />
                    {lap.driver === "VER" ? (
                      <circle className={s.hit} cx={x} cy={y} r={5} stroke={lap.colour} />
                    ) : (
                      <rect className={s.hit} x={x - 4.6} y={y - 4.6} width={9.2} height={9.2} stroke={lap.colour} />
                    )}
                  </g>
                );
              })}
            </g>

            {xTicks.map((v) => (
              <g key={`x${v}`}>
                <path className={s.grid} d={`M${X(v)} ${top + h}v5`} />
                <text className={s.tick} x={X(v)} y={top + h + 17} textAnchor="middle">
                  {fmt.n(v)}
                </text>
              </g>
            ))}
            <text
              className={s.cursorLabel}
              x={Math.min(w - padR, Math.max(padL, cx))}
              y={12}
              textAnchor={cx > w - 120 ? "end" : cx < padL + 120 ? "start" : "middle"}
            >
              cursor {fmt.n(cursor, 1)} m
            </text>
          </svg>
          <p className={s.axisNote}>
            Estimated distance, m, each lap on its own speed-integrated axis as in M01. At {fmt.n(err, 1)}&nbsp;m the
            error runs from {fmt.n(err * MS_PER_M(vMax), 1)}&nbsp;ms at {vMax}&nbsp;km/h to{" "}
            {fmt.n(err * MS_PER_M(vMin), 1)}&nbsp;ms at {vMin}&nbsp;km/h.
          </p>
        </div>

        <div className={s.readout} aria-live="off">
          <table className={s.readTable}>
            <caption className={s.readCaption}>Nearest measured sample</caption>
            <thead>
              <tr>
                <th scope="col">
                  <span className={s.srOnly}>Quantity</span>
                </th>
                {laps.map((lap) => (
                  <th key={lap.driver} scope="col">
                    <span className={s.readDriver}>
                      <svg width="10" height="10" aria-hidden="true">
                        {lap.driver === "VER" ? (
                          <circle cx="5" cy="5" r="4" fill={lap.colour} />
                        ) : (
                          <rect x="1" y="1" width="8" height="8" fill={lap.colour} />
                        )}
                      </svg>
                      {lap.driver}
                    </span>
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(
                [
                  ["Sample", (l: LapIn, i: number) => `${i + 1} of ${l.distance.length}`],
                  ["Distance, own axis, m", (l: LapIn, i: number) => fmt.n(l.distance[i], 1)],
                  ["Speed, km/h", (l: LapIn, i: number) => fmt.n(l.speed[i])],
                  ["Time per metre, ms", (l: LapIn, i: number) => fmt.n(MS_PER_M(l.speed[i]), 1)],
                  [`Error at ${fmt.n(err, 1)} m, ms`, (l: LapIn, i: number) => fmt.n(err * MS_PER_M(l.speed[i]), 1)],
                ] as const
              ).map(([label, f]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {laps.map((lap, k) => (
                    <td key={lap.driver}>{f(lap, near[k])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p id={`${uid}-note`} className={s.readNote}>
            Calculated, not measured: δt&nbsp;=&nbsp;δσ&nbsp;×&nbsp;3,600&nbsp;/&nbsp;v for each measured speed sample. δσ is
            the value you choose above. Arrow keys step between measured samples; Page Up and Page Down step ten;
            Home and End go to the ends of the lap.
          </p>
        </div>
      </div>
    </div>
  );
}
