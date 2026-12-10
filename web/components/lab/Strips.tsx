"use client";

/**
 * Research Lab chapters M03 to M09: the strip instrument, generalised from the
 * M02 held-out instrument (components/m02/HeldOut.tsx) and drawn with the same
 * classes. Each mark is one record from a committed research table, placed on
 * a value axis in its row; marks that would touch are moved apart vertically
 * (lanes), which carries no value. One record is selected at a time; the arrow
 * keys step through all records in order of value, Page keys by ten, Home and
 * End to the extremes; pointer hover or drag selects the nearest mark. The
 * readout table states the selected record's values as the research table
 * gives them. Rendered complete without JavaScript (the default selection).
 */
import { useEffect, useId, useMemo, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "./lab.module.css";

export type StripPoint = {
  id: string;
  row: string;
  x: number;
  /** Marker shape: role A circle (default), role B square. */
  role?: "A" | "B";
  /** Emphasised record (full ink); others are drawn soft. */
  key?: boolean;
  /** Drawn hollow (for example a record that is not interpreted). */
  hollow?: boolean;
  name: string;
  detail: readonly (readonly [string, string])[];
};

export type StripsProps = {
  rows: readonly { key: string; label: string; sub?: string }[];
  points: readonly StripPoint[];
  domain: readonly [number, number];
  ticks: readonly { v: number; label: string }[];
  channel: string;
  refs?: readonly { v: number; label: string }[];
  log?: boolean;
  startId?: string;
  ariaLabel: string;
  axisNote: string;
  readNote: string;
  legend?: readonly { label: string; kind: "key" | "soft" | "hollow" | "square" | "ref" }[];
  /** Optional row filter buttons. */
  filterLabel?: string;
};

const R = 3.2;

export function Strips(p: StripsProps) {
  const uid = useId();
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [sel, setSel] = useState(() => Math.max(0, p.points.findIndex((x) => x.id === p.startId)));
  const dragging = useRef(false);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(280, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const labelW = compact ? 0 : 176;
  const padR = compact ? 10 : 18;
  const rowLabelH = compact ? 18 : 0;
  const lane = compact ? 6.5 : 7.5;
  const top = 30;
  const iw = w - labelW - padR;
  const [d0, d1] = p.domain;
  const t = (v: number) => (p.log ? Math.log10(v) : v);
  const X = (v: number) => labelW + ((Math.max(t(d0), Math.min(t(d1), t(v))) - t(d0)) / (t(d1) - t(d0))) * iw;

  // Lanes: within each row, a mark takes the first lane (0, +1, -1, +2, ...) clear of its neighbours.
  const layout = useMemo(() => {
    const laneOf = new Array<number>(p.points.length).fill(0);
    const maxLane: Record<string, number> = {};
    for (const row of p.rows) {
      const idx = p.points.map((pt, i) => ({ pt, i })).filter(({ pt }) => pt.row === row.key).sort((a, b) => a.pt.x - b.pt.x);
      const lastX: Record<number, number> = {};
      let mx = 0;
      for (const { pt, i } of idx) {
        const px = X(pt.x);
        for (let k = 0; ; k++) {
          const ln = k === 0 ? 0 : k % 2 ? (k + 1) / 2 : -k / 2;
          if (lastX[ln] === undefined || px - lastX[ln] > 2 * R + 1.5) {
            laneOf[i] = ln;
            lastX[ln] = px;
            mx = Math.max(mx, Math.abs(ln));
            break;
          }
        }
      }
      maxLane[row.key] = mx;
    }
    let y = top;
    const rowTop: Record<string, number> = {};
    const rowMid: Record<string, number> = {};
    for (const row of p.rows) {
      const h = Math.max(compact ? 52 : 44, (2 * maxLane[row.key] + 1) * lane + 22) + rowLabelH;
      rowTop[row.key] = y;
      rowMid[row.key] = y + rowLabelH + (h - rowLabelH) / 2;
      y += h;
    }
    return { laneOf, rowTop, rowMid, bottom: y };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.points, p.rows, w]);

  const height = layout.bottom + 34;
  const order = useMemo(() => p.points.map((_, i) => i).sort((a, b) => p.points[a].x - p.points[b].x), [p.points]);
  const pos = (i: number) => ({ x: X(p.points[i].x), y: layout.rowMid[p.points[i].row] + layout.laneOf[i] * lane });

  const pick = (px: number, py: number) => {
    let best = sel;
    let bestD = Infinity;
    p.points.forEach((_, i) => {
      const q = pos(i);
      const d = Math.abs(q.x - px) + Math.abs(q.y - py) * 0.8;
      if (d < bestD) {
        bestD = d;
        best = i;
      }
    });
    setSel(best);
  };
  const fromPointer = (e: React.PointerEvent<SVGSVGElement>) => {
    const r = e.currentTarget.getBoundingClientRect();
    pick(((e.clientX - r.left) / r.width) * w, ((e.clientY - r.top) / r.height) * height);
  };
  const onKey = (e: React.KeyboardEvent) => {
    const at = order.indexOf(sel);
    let next: number | undefined;
    if (e.key === "ArrowRight" || e.key === "ArrowUp") next = order[Math.min(order.length - 1, at + 1)];
    else if (e.key === "ArrowLeft" || e.key === "ArrowDown") next = order[Math.max(0, at - 1)];
    else if (e.key === "PageUp") next = order[Math.min(order.length - 1, at + 10)];
    else if (e.key === "PageDown") next = order[Math.max(0, at - 10)];
    else if (e.key === "Home") next = order[0];
    else if (e.key === "End") next = order[order.length - 1];
    else return;
    e.preventDefault();
    if (next !== undefined) setSel(next);
  };

  const cur = p.points[sel];
  const valueText = `${cur.name}. ${cur.detail.map(([k, v]) => `${k} ${v}`).join(", ")}.`;
  const axisY = layout.bottom;

  return (
    <div className={s.instrument}>
      {p.legend?.length ? (
        <div className={s.instrumentBar}>
          <div className={s.legend} aria-label="Legend">
            {p.legend.map((g) => (
              <span key={g.label} className={s.legendItem}>
                <svg width="22" height="12" aria-hidden="true">
                  {g.kind === "ref" ? (
                    <path d="M11 0V12" className={m.refLine} />
                  ) : g.kind === "square" ? (
                    <rect x="8" y="3" width="6" height="6" className={l.mark} />
                  ) : (
                    <circle cx="11" cy="6" r={R} className={g.kind === "key" ? l.mark : g.kind === "hollow" ? l.markHollow : l.markSoft} />
                  )}
                </svg>
                {g.label}
              </span>
            ))}
          </div>
        </div>
      ) : null}

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg
            className={s.plot}
            width={w}
            height={height}
            viewBox={`0 0 ${w} ${height}`}
            role="slider"
            tabIndex={0}
            aria-label={p.ariaLabel}
            aria-valuemin={1}
            aria-valuemax={order.length}
            aria-valuenow={order.indexOf(sel) + 1}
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
              {p.channel}
            </text>
            {p.ticks.map((tk) => (
              <g key={tk.v}>
                <path className={s.grid} d={`M${X(tk.v)} ${top - 6}V${axisY}`} />
                <text className={s.tick} x={X(tk.v)} y={axisY + 15} textAnchor="middle">
                  {tk.label}
                </text>
              </g>
            ))}
            {p.refs?.map((r) => (
              <g key={r.label}>
                <path className={m.refLine} d={`M${X(r.v)} ${top - 6}V${axisY}`} />
                <text className={m.bandLbl} x={X(r.v) + 4} y={axisY + 30}>
                  {r.label}
                </text>
              </g>
            ))}
            {p.rows.map((row) => (
              <g key={row.key}>
                <path className={s.grid} d={`M${compact ? 0 : labelW} ${layout.rowTop[row.key]}H${w - padR}`} />
                <text className={m.rowName} x={0} y={compact ? layout.rowTop[row.key] + 13 : layout.rowMid[row.key] - 3}>
                  {row.label}
                </text>
                {row.sub ? (
                  <text
                    className={m.rowSub}
                    x={compact ? w - padR : 0}
                    y={compact ? layout.rowTop[row.key] + 13 : layout.rowMid[row.key] + 12}
                    textAnchor={compact ? "end" : "start"}
                  >
                    {row.sub}
                  </text>
                ) : null}
              </g>
            ))}
            {p.points.map((pt, i) => {
              const q = pos(i);
              const cls = pt.hollow ? l.markHollow : pt.key ? l.mark : l.markSoft;
              return pt.role === "B" ? (
                <rect key={pt.id} x={q.x - R * 0.9} y={q.y - R * 0.9} width={R * 1.8} height={R * 1.8} className={cls} />
              ) : (
                <circle key={pt.id} cx={q.x} cy={q.y} r={pt.key ? R + 0.6 : R} className={cls} />
              );
            })}
            {(() => {
              const q = pos(sel);
              return cur.role === "B" ? (
                <rect x={q.x - 5} y={q.y - 5} width={10} height={10} className={l.markSel} />
              ) : (
                <circle cx={q.x} cy={q.y} r={5.4} className={l.markSel} />
              );
            })()}
          </svg>
          <p className={s.axisNote}>{p.axisNote}</p>
        </div>

        <div className={s.readout} aria-live="off">
          <table className={s.readTable}>
            <caption className={s.readCaption}>{cur.name}</caption>
            <tbody>
              {cur.detail.map(([k, v]) => (
                <tr key={k}>
                  <th scope="row">{k}</th>
                  <td>{v}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p id={`${uid}-note`} className={s.readNote}>
            {p.readNote} Arrow keys step through the records in order of value; Home and End go to the extremes.
          </p>
        </div>
      </div>
    </div>
  );
}
