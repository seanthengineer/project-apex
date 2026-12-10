"use client";

/**
 * M08 scene 06 instrument (the M08A supplement): the claim registry. Every
 * registered finding from M01 to M08A, one square per claim in its chapter's
 * column, marked by eligibility: filled, supported; half filled, conditional;
 * open, exploratory; struck, prohibited. A filter dims the others. The
 * readout gives the claim's four separate records (software, measurement,
 * research verdict, validation) and its eligibility, with the registry's own
 * statement; a zone time allocation is identified but not restated.
 *
 * One tab stop: the arrow keys move between chapters (left and right) and
 * claims (up and down); Home and End go to the first and last chapter.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import type { Claim } from "./facts";
import { ELIGIBILITY, type Eligibility } from "./kinds";

const ORDER = ["M01", "M02b", "M03", "M04", "M05", "M06", "M07", "M08", "M08A"];
const WORD: Record<Eligibility, string> = { supported: "Supported", conditional: "Conditional", exploratory: "Exploratory", prohibited: "Prohibited" };

function Mark({ e, x, y, size }: { e: Eligibility; x: number; y: number; size: number }) {
  return (
    <g>
      <rect x={x} y={y} width={size} height={size} className={e === "supported" ? `${l.slot} ${l.slotOn}` : l.slot} />
      {e === "conditional" ? <rect x={x} y={y + size / 2} width={size} height={size / 2} className={l.bar} /> : null}
      {e === "prohibited" ? <path d={`M${x + 1} ${y + size - 1}L${x + size - 1} ${y + 1}`} className={l.rule} /> : null}
    </g>
  );
}

export function Registry({ claims }: { claims: readonly Claim[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [filter, setFilter] = useState<Eligibility | "all">("all");
  const cols = ORDER.filter((c) => claims.some((x) => x.chapter === c));
  const byCol = cols.map((c) => claims.filter((x) => x.chapter === c));
  const [col, setCol] = useState(cols.indexOf("M08"));
  const [row, setRow] = useState(0);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(300, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const size = compact ? 18 : 24;
  const gapY = compact ? 6 : 8;
  const colW = (w - 4) / cols.length;
  const top = 28;
  const maxRows = Math.max(...byCol.map((x) => x.length));
  const height = top + maxRows * (size + gapY) + 4;
  const cx = (c: number) => Math.round(c * colW + colW / 2 - size / 2);
  const cy = (r: number) => top + r * (size + gapY);
  const r0 = Math.min(row, byCol[col].length - 1);
  const sel = byCol[col][r0];

  const onKey = (e: React.KeyboardEvent) => {
    let c = col;
    let r = r0;
    if (e.key === "ArrowRight") c = Math.min(cols.length - 1, c + 1);
    else if (e.key === "ArrowLeft") c = Math.max(0, c - 1);
    else if (e.key === "ArrowDown") r = r + 1;
    else if (e.key === "ArrowUp") r = Math.max(0, r - 1);
    else if (e.key === "Home") c = 0;
    else if (e.key === "End") c = cols.length - 1;
    else return;
    e.preventDefault();
    setCol(c);
    setRow(Math.min(r, byCol[c].length - 1));
  };
  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    const b = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - b.left) / b.width) * w;
    const py = ((e.clientY - b.top) / b.height) * height;
    const c = Math.max(0, Math.min(cols.length - 1, Math.floor(px / colW)));
    const r = Math.max(0, Math.min(byCol[c].length - 1, Math.round((py - top - size / 2) / (size + gapY))));
    setCol(c);
    setRow(r);
  };
  const shown = filter === "all" ? claims.length : claims.filter((x) => x.eligibility === filter).length;
  const valueText = `${sel.id}, ${sel.chapter}: ${WORD[sel.eligibility].toLowerCase()}; research verdict ${sel.inference.toLowerCase()}.`;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Eligibility">
          <span className={l.controlsLbl}>Show</span>
          <button type="button" className={s.preset} aria-pressed={filter === "all"} onClick={() => setFilter("all")}>
            All
            <span className={s.presetRange}>{claims.length} claims</span>
          </button>
          {ELIGIBILITY.map((k) => (
            <button key={k} type="button" className={s.preset} aria-pressed={filter === k} onClick={() => setFilter(k)}>
              {WORD[k]}
              <span className={s.presetRange}>{claims.filter((x) => x.eligibility === k).length} claims</span>
            </button>
          ))}
        </div>
        <div className={s.legend} aria-label="Legend">
          {ELIGIBILITY.map((k) => (
            <span key={k} className={s.legendItem}>
              <svg width="16" height="16" aria-hidden="true">
                <Mark e={k} x={2} y={2} size={12} />
              </svg>
              {WORD[k]}
            </span>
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
            aria-label="Registered claims by chapter. Arrow keys move between chapters and claims."
            aria-valuemin={1}
            aria-valuemax={claims.length}
            aria-valuenow={claims.indexOf(sel) + 1}
            aria-valuetext={valueText}
            onKeyDown={onKey}
            onPointerDown={pick}
          >
            {cols.map((c, k) => (
              <text key={c} className={k === col ? m.rowName : m.colHead} x={cx(k) + size / 2} y={top - 10} textAnchor="middle" style={compact ? { fontSize: 9.5 } : undefined}>
                {c}
              </text>
            ))}
            {byCol.map((list, c) =>
              list.map((x, r) => (
                <g key={x.id} opacity={filter === "all" || x.eligibility === filter ? 1 : 0.18}>
                  <Mark e={x.eligibility} x={cx(c)} y={cy(r)} size={size} />
                </g>
              )),
            )}
            <rect x={cx(col) - 4} y={cy(r0) - 4} width={size + 8} height={size + 8} className={l.ruleStrong} rx={2} />
          </svg>
          <p className={s.axisNote}>
            Each square is one registered finding, in the chapter that made it. Showing {shown} of {claims.length}. An open problem restricts
            only the claims that depend on it.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>{sel.id}</caption>
            <tbody>
              <tr>
                <th scope="row">Kind</th>
                <td>{sel.cls}</td>
              </tr>
              <tr>
                <th scope="row">Software</th>
                <td>{sel.software}</td>
              </tr>
              <tr>
                <th scope="row">Measurement</th>
                <td>{sel.measurement}</td>
              </tr>
              <tr>
                <th scope="row">Research verdict</th>
                <td>{sel.inference.toLowerCase()}</td>
              </tr>
              <tr>
                <th scope="row">Validation</th>
                <td>{sel.validation}</td>
              </tr>
              <tr>
                <th scope="row">Eligibility</th>
                <td>
                  <strong>{WORD[sel.eligibility]}</strong>
                </td>
              </tr>
            </tbody>
          </table>
          <p className={s.readNote}>
            {sel.statement ?? "A zone time allocation. It is prohibited as a finding, and its statement is not restated here."}
          </p>
          {sel.conditions ? <p className={s.readNote}>Condition: {sel.conditions}</p> : null}
        </div>
      </div>
    </div>
  );
}
