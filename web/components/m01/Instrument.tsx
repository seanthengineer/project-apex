"use client";

/**
 * Scene 04, the chapter's instrument: the real car-feed samples of both laps,
 * redrawn from the extract with the processing of figures 01, 02, 04 and 05
 * (speed and throttle joined by straight lines, brake and gear held until the
 * next sample, NOR's gear dashed). Each lap sits on its own estimated
 * distance axis, exactly as in the originals.
 *
 * The cursor never interpolates. A pointer, a finger or the arrow keys set a
 * cursor distance; each lap then reports its NEAREST MEASURED SAMPLE on its
 * own axis, with that sample's index, timestamp and values, and how far that
 * sample lies from the cursor. The arrow keys step from one measured sample to
 * the next (of either lap), so every keyboard stop is a real sample.
 */
import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import type { CarSamples } from "./facts";
import { nearestIndex } from "./facts";
import s from "./chapter.module.css";

type LapIn = { driver: "VER" | "NOR"; lap: number; colour: string; car: CarSamples };

const PRESETS = [
  { id: "lap", label: "Full lap", range: [0, 5800] as const },
  { id: "low", label: "Lowest-speed section", range: [2550, 3250] as const },
] as const;
type PresetId = (typeof PRESETS)[number]["id"];

const SPEED: [number, number] = [70, 330];
const nf = (v: number, d = 0) =>
  v.toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d });

export function Instrument({ laps }: { laps: [LapIn, LapIn] }) {
  const uid = useId();
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [preset, setPreset] = useState<PresetId>("lap");
  const [cursor, setCursor] = useState(() => laps[0].car.distance[laps[0].car.speed.indexOf(Math.min(...laps[0].car.speed))]);
  const dragging = useRef(false);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const [d0, d1] = PRESETS.find((p) => p.id === preset)!.range;
  const padL = compact ? 34 : 46;
  const padR = compact ? 10 : 18;
  const iw = w - padL - padR;
  const X = useCallback((d: number) => padL + ((d - d0) / (d1 - d0)) * iw, [padL, d0, d1, iw]);
  const invX = useCallback((px: number) => d0 + ((px - padL) / iw) * (d1 - d0), [padL, d0, d1, iw]);

  // Panel geometry (pixels). Each panel keeps its own single y-scale, as in figure 05.
  const panels = useMemo(() => {
    const hS = compact ? 150 : 210;
    const hT = compact ? 64 : 84;
    const hB = compact ? 30 : 34;
    const hG = compact ? 70 : 92;
    const gap = compact ? 24 : 28;
    let y = 22;
    const speed = { top: y, h: hS };
    y += hS + gap;
    const throttle = { top: y, h: hT };
    y += hT + gap;
    const brake = { top: y, h: hB };
    y += hB + gap;
    const gear = { top: y, h: hG };
    y += hG + 34;
    return { speed, throttle, brake, gear, height: y };
  }, [compact]);

  const Ys = (v: number) => panels.speed.top + panels.speed.h * (1 - (v - SPEED[0]) / (SPEED[1] - SPEED[0]));
  const Yt = (v: number) => panels.throttle.top + panels.throttle.h * (1 - v / 100);
  const Yg = (g: number) => panels.gear.top + panels.gear.h * (1 - (g - 1) / 7);

  const zoomed = preset !== "lap";

  /** Sample indices that fall in the shown range, plus one either side so lines reach the frame. */
  const inRange = useCallback(
    (dist: number[]) => {
      let a = 0;
      while (a < dist.length - 1 && dist[a + 1] < d0) a++;
      let b = dist.length - 1;
      while (b > 0 && dist[b - 1] > d1) b--;
      return [a, b] as const;
    },
    [d0, d1],
  );

  const drawn = useMemo(
    () =>
      laps.map((lap) => {
        const c = lap.car;
        const [a, b] = inRange(c.distance);
        const pts = (fy: (i: number) => number) => {
          let p = "";
          for (let i = a; i <= b; i++) p += `${i === a ? "M" : "L"}${X(c.distance[i]).toFixed(1)} ${fy(i).toFixed(1)}`;
          return p;
        };
        let gear = `M${X(c.distance[a]).toFixed(1)} ${Yg(c.gear[a]).toFixed(1)}`;
        for (let i = a + 1; i <= b; i++) {
          gear += `H${X(c.distance[i]).toFixed(1)}`;
          if (c.gear[i] !== c.gear[i - 1]) gear += `V${Yg(c.gear[i]).toFixed(1)}`;
        }
        const brakes: [number, number][] = [];
        for (let i = a; i < b; i++) if (c.brake[i]) brakes.push([c.distance[i], c.distance[i + 1]]);
        return {
          speed: pts((i) => Ys(c.speed[i])),
          throttle: pts((i) => Yt(c.throttle[i])),
          gear,
          brakes,
          idx: Array.from({ length: b - a + 1 }, (_, k) => a + k),
        };
      }),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [laps, inRange, X, panels],
  );

  /** Every measured sample distance of either lap, ascending: the keyboard's stops. */
  const stops = useMemo(
    () => [...laps[0].car.distance, ...laps[1].car.distance].sort((p, q) => p - q),
    [laps],
  );

  const near = laps.map((lap) => nearestIndex(lap.car.distance, cursor));
  const readText = laps
    .map((lap, k) => {
      const i = near[k];
      const c = lap.car;
      return `${lap.driver} sample ${i + 1}: ${nf(c.distance[i], 1)} metres, ${c.speed[i]} km/h, throttle ${c.throttle[i]} percent, brake ${c.brake[i] ? "on" : "off"}, gear ${c.gear[i]}`;
    })
    .join("; ");

  const setFromPointer = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * w;
    setCursor(Math.min(d1, Math.max(d0, invX(px))));
  };

  const onKey = (e: React.KeyboardEvent) => {
    const at = stops.findIndex((v) => v > cursor + 1e-6);
    const prev = (() => {
      for (let k = stops.length - 1; k >= 0; k--) if (stops[k] < cursor - 1e-6) return k;
      return -1;
    })();
    const inside = stops.filter((v) => v >= d0 && v <= d1);
    let next: number | undefined;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") next = at >= 0 ? stops[at] : undefined;
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") next = prev >= 0 ? stops[prev] : undefined;
    else if (e.key === "PageUp") next = stops[Math.min(stops.length - 1, (at >= 0 ? at : stops.length - 1) + 9)];
    else if (e.key === "PageDown") next = stops[Math.max(0, (prev >= 0 ? prev : 0) - 9)];
    else if (e.key === "Home") next = inside[0];
    else if (e.key === "End") next = inside[inside.length - 1];
    else return;
    e.preventDefault();
    if (next !== undefined) setCursor(Math.min(d1, Math.max(d0, next)));
  };

  const choose = (id: PresetId) => {
    setPreset(id);
    const [a, b] = PRESETS.find((p) => p.id === id)!.range;
    if (cursor < a || cursor > b) setCursor((a + b) / 2);
  };

  const xTicks = useMemo(() => {
    const step = zoomed ? 100 : compact ? 1000 : 500;
    const t: number[] = [];
    for (let v = Math.ceil(d0 / step) * step; v <= d1; v += step) t.push(v);
    return t;
  }, [d0, d1, zoomed, compact]);

  const cx = X(cursor);
  const clip = `${uid}-clip`;
  const rDot = zoomed ? 2.6 : 1.15;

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
              <path d="M15 0V12" stroke="currentColor" strokeWidth="1" strokeDasharray="2 2" />
            </svg>
            Cursor, not a sample
          </span>
        </div>
        <div className={s.presets} role="group" aria-label="Distance range">
          {PRESETS.map((p) => (
            <button
              key={p.id}
              type="button"
              className={s.preset}
              aria-pressed={preset === p.id}
              onClick={() => choose(p.id)}
            >
              {p.label}
              <span className={s.presetRange}>
                {nf(p.range[0])} to {nf(p.range[1])} m
              </span>
            </button>
          ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg
            className={s.plot}
            width={w}
            height={panels.height}
            viewBox={`0 0 ${w} ${panels.height}`}
            role="slider"
            tabIndex={0}
            aria-label="Sample cursor. Arrow keys step from one measured sample to the next."
            aria-valuemin={d0}
            aria-valuemax={d1}
            aria-valuenow={Math.round(cursor * 10) / 10}
            aria-valuetext={`Cursor at ${nf(cursor, 1)} metres. ${readText}`}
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
                <rect x={padL} y={0} width={iw} height={panels.height} />
              </clipPath>
            </defs>

            {/* Frames, y-scales and channel names. */}
            {[100, 200, 300].map((v) => (
              <g key={`s${v}`}>
                <path className={s.grid} d={`M${padL} ${Ys(v)}H${w - padR}`} />
                <text className={s.tick} x={padL - 6} y={Ys(v) + 3.5} textAnchor="end">
                  {v}
                </text>
              </g>
            ))}
            {[0, 50, 100].map((v) => (
              <g key={`t${v}`}>
                <path className={s.grid} d={`M${padL} ${Yt(v)}H${w - padR}`} />
                <text className={s.tick} x={padL - 6} y={Yt(v) + 3.5} textAnchor="end">
                  {v}
                </text>
              </g>
            ))}
            {[2, 4, 6, 8].map((v) => (
              <g key={`g${v}`}>
                <path className={s.grid} d={`M${padL} ${Yg(v)}H${w - padR}`} />
                <text className={s.tick} x={padL - 6} y={Yg(v) + 3.5} textAnchor="end">
                  {v}
                </text>
              </g>
            ))}
            <text className={s.channel} x={padL} y={panels.speed.top - 9}>
              Speed, km/h
            </text>
            <text className={s.channel} x={padL} y={panels.throttle.top - 9}>
              Throttle, %
            </text>
            <text className={s.channel} x={padL} y={panels.brake.top - 9}>
              Brake status, on or off (not pressure)
            </text>
            <text className={s.channel} x={padL} y={panels.gear.top - 9}>
              Gear
            </text>
            {laps.map((lap, k) => (
              <text
                key={lap.driver}
                className={s.tick}
                x={padL - 6}
                y={panels.brake.top + 9 + k * 16}
                textAnchor="end"
              >
                {lap.driver}
              </text>
            ))}

            <g clipPath={`url(#${clip})`}>
              {/* NOR first, VER above and finer, as in the gallery plate: both stay visible. */}
              {[1, 0].map((k) => (
                <g key={laps[k].driver}>
                  <path className={s.series} d={drawn[k].speed} stroke={laps[k].colour} strokeWidth={k === 0 ? 1.3 : 1.7} />
                  <path className={s.series} d={drawn[k].throttle} stroke={laps[k].colour} strokeWidth={1.1} />
                  <path
                    className={s.series}
                    d={drawn[k].gear}
                    stroke={laps[k].colour}
                    strokeWidth={1.2}
                    strokeDasharray={k === 1 ? "4 3" : undefined}
                  />
                </g>
              ))}
              {laps.map((lap, k) =>
                drawn[k].brakes.map(([a, b]) => (
                  <rect
                    key={`${lap.driver}${a}`}
                    x={X(a)}
                    y={panels.brake.top + 3 + k * 16}
                    width={Math.max(1, X(b) - X(a))}
                    height={11}
                    fill={lap.colour}
                  />
                )),
              )}
              {/* Every measured sample is a dot: a lap is samples, not a line. */}
              {laps.map((lap, k) => (
                <g key={`dots${lap.driver}`} fill={lap.colour} className={s.dots}>
                  {drawn[k].idx.map((i) =>
                    lap.driver === "VER" ? (
                      <circle key={i} cx={X(lap.car.distance[i])} cy={Ys(lap.car.speed[i])} r={rDot} />
                    ) : (
                      <rect
                        key={i}
                        x={X(lap.car.distance[i]) - rDot}
                        y={Ys(lap.car.speed[i]) - rDot}
                        width={rDot * 2}
                        height={rDot * 2}
                      />
                    ),
                  )}
                </g>
              ))}

              {/* The cursor: a position, never a measurement. */}
              <path className={s.cursor} d={`M${cx} ${panels.speed.top - 4}V${panels.gear.top + panels.gear.h + 6}`} />

              {/* The nearest measured sample of each lap, on its own axis. */}
              {laps.map((lap, k) => {
                const i = near[k];
                const c = lap.car;
                const x = X(c.distance[i]);
                const mark = (y: number, key: string) =>
                  lap.driver === "VER" ? (
                    <circle key={key} className={s.hit} cx={x} cy={y} r={5} stroke={lap.colour} />
                  ) : (
                    <rect key={key} className={s.hit} x={x - 4.6} y={y - 4.6} width={9.2} height={9.2} stroke={lap.colour} />
                  );
                return (
                  <g key={`hit${lap.driver}`}>
                    <path
                      className={s.hitLine}
                      stroke={lap.colour}
                      d={`M${x} ${panels.speed.top}V${panels.gear.top + panels.gear.h}`}
                    />
                    {mark(Ys(c.speed[i]), "s")}
                    {mark(Yt(c.throttle[i]), "t")}
                    {mark(panels.brake.top + 8.5 + k * 16, "b")}
                    {mark(Yg(c.gear[i]), "g")}
                  </g>
                );
              })}
            </g>

            {/* Distance axis: one plotted axis, two independent estimates. */}
            {xTicks.map((v) => (
              <g key={`x${v}`}>
                <path className={s.grid} d={`M${X(v)} ${panels.gear.top + panels.gear.h}v5`} />
                <text className={s.tick} x={X(v)} y={panels.gear.top + panels.gear.h + 17} textAnchor="middle">
                  {nf(v)}
                </text>
              </g>
            ))}
            <text className={s.cursorLabel} x={Math.min(w - padR, Math.max(padL, cx))} y={12} textAnchor={cx > w - 120 ? "end" : cx < padL + 120 ? "start" : "middle"}>
              cursor {nf(cursor, 1)} m
            </text>
          </svg>
          <p className={s.axisNote}>
            Estimated distance, m. One plotted axis carries two independent estimates: each lap&apos;s
            own speed-integrated distance.
          </p>
        </div>

        <div className={s.readout} aria-live="off">
          <table className={s.readTable}>
            <caption className={s.readCaption}>Nearest measured sample</caption>
            <thead>
              <tr>
                <th scope="col">
                  <span className={s.srOnly}>Channel</span>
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
                  ["Sample", (c: CarSamples, i: number) => `${i + 1} of ${c.t.length}`],
                  ["Time from lap start, s", (c: CarSamples, i: number) => c.t[i].toFixed(3)],
                  ["Distance, own axis, m", (c: CarSamples, i: number) => nf(c.distance[i], 1)],
                  ["From cursor, m", (c: CarSamples, i: number) => {
                    const v = c.distance[i] - cursor;
                    return `${v >= 0 ? "+" : "−"}${nf(Math.abs(v), 1)}`;
                  }],
                  ["Speed, km/h", (c: CarSamples, i: number) => nf(c.speed[i])],
                  ["Throttle, %", (c: CarSamples, i: number) => nf(c.throttle[i])],
                  ["Brake status", (c: CarSamples, i: number) => (c.brake[i] ? "On" : "Off")],
                  ["Gear", (c: CarSamples, i: number) => String(c.gear[i])],
                  ["Engine, rev/min", (c: CarSamples, i: number) => nf(c.rpm[i])],
                ] as const
              ).map(([label, f]) => (
                <tr key={label}>
                  <th scope="row">{label}</th>
                  {laps.map((lap, k) => (
                    <td key={lap.driver}>{f(lap.car, near[k])}</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
          <p id={`${uid}-note`} className={s.readNote}>
            Values are read from the nearest measured sample of each lap, never interpolated. The two
            samples sit on separate distance estimates, so they are not guaranteed to be at the same
            place on the circuit. Arrow keys step between measured samples; Page Up and Page Down
            step ten; Home and End go to the ends of the range.
          </p>
        </div>
      </div>
    </div>
  );
}
