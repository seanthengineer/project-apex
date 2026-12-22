"use client";

/**
 * M07 scene 02 instrument: every battle the backend attempted, one cell per
 * battle (A pole, B the Q3 cut, C the Q2 cut) and one row per session, under
 * either rule set the record keeps: amendment A1 (20 sessions, the decision
 * figure) or the original frozen rules (the first 13 sessions, kept as
 * history). Cells: filled, complete; open, limited; struck, rejected; a dashed
 * frame marks a battle outside the eligible denominator (telemetry E3 or
 * metadata E4). The readout states the selected battle as the committed
 * evidence matrix records it, reason codes written out as words.
 *
 * One tab stop: the arrow keys move between battles (left and right) and
 * sessions (up and down); Home and End go to the first and last session.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import type { Battle, Session } from "./facts";

const NAME = { A: "pole position, Q3 laps", B: "the Q3 cut, Q2 laps", C: "the Q2 cut, Q1 laps" } as const;
const FAIL = { E3: "telemetry (E3)", E4: "circuit metadata (E4)" } as const;

export function Matrix({ sessions, start }: { sessions: readonly Session[]; start: { session: string; battle: "A" | "B" | "C" } }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [rules, setRules] = useState<"a1" | "original">("a1");
  const [row, setRow] = useState(() => Math.max(0, sessions.findIndex((x) => x.key === start.session)));
  const [col, setCol] = useState(() => "ABC".indexOf(start.battle));

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(220, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const cell = compact ? 26 : 30;
  const gapX = 8;
  const rowH = compact ? 30 : 32;
  const labelW = compact ? 118 : 140;
  const blockW = labelW + 3 * cell + 2 * gapX;
  const groups = [
    { title: "Original 13 sessions", rows: sessions.map((x, i) => ({ x, i })).filter(({ x }) => !x.prospective) },
    { title: "Seven opened later", rows: sessions.map((x, i) => ({ x, i })).filter(({ x }) => x.prospective) },
  ];
  // Desktop: the two groups side by side; phone: one above the other.
  const top = 46;
  const pos = (i: number) => {
    const g = sessions[i].prospective ? 1 : 0;
    const k = groups[g].rows.findIndex((r) => r.i === i);
    if (compact) return { x: 0, y: top + (g ? groups[0].rows.length * rowH + 52 : 0) + k * rowH };
    return { x: g ? Math.max(blockW + 48, w / 2 + 8) : 0, y: top + k * rowH };
  };
  const height = compact ? top + sessions.length * rowH + 52 + 10 : top + groups[0].rows.length * rowH + 10;
  const cx = (c: number) => labelW + c * (cell + gapX);

  const list = (x: Session): readonly Battle[] | null => (rules === "a1" ? x.a1 : x.original);
  const sel = sessions[row];
  const cur = list(sel)?.[col] ?? null;
  const base = sel.a1[col];

  const onKey = (e: React.KeyboardEvent) => {
    let r = row;
    let c = col;
    if (e.key === "ArrowRight") c = Math.min(2, c + 1);
    else if (e.key === "ArrowLeft") c = Math.max(0, c - 1);
    else if (e.key === "ArrowDown") r = Math.min(sessions.length - 1, r + 1);
    else if (e.key === "ArrowUp") r = Math.max(0, r - 1);
    else if (e.key === "Home") r = 0;
    else if (e.key === "End") r = sessions.length - 1;
    else return;
    e.preventDefault();
    setRow(r);
    setCol(c);
  };
  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    const b = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - b.left) / b.width) * w;
    const py = ((e.clientY - b.top) / b.height) * height;
    let best = { d: Infinity, r: row, c: col };
    sessions.forEach((_, i) => {
      const p = pos(i);
      for (let c = 0; c < 3; c++) {
        const d = Math.abs(p.x + cx(c) + cell / 2 - px) + Math.abs(p.y + cell / 2 - py);
        if (d < best.d) best = { d, r: i, c };
      }
    });
    setRow(best.r);
    setCol(best.c);
  };

  const rate = (rows: Battle[]) => {
    const el = rows.filter((b) => b.eligible);
    return `${el.filter((b) => b.status === "complete").length} of ${el.length}`;
  };
  const shown = sessions.flatMap((x) => list(x) ?? []);
  const valueText = cur
    ? `${sel.label}, battle ${cur.battle}: ${cur.status}${cur.eligible ? "" : ", not eligible"}.`
    : `${sel.label}, battle ${base.battle}: not yet opened under the original rules.`;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Rules">
          <span className={l.controlsLbl}>Rules</span>
          <button type="button" className={s.preset} aria-pressed={rules === "a1"} onClick={() => setRules("a1")}>
            Amendment A1
            <span className={s.presetRange}>20 sessions, the decision figure</span>
          </button>
          <button type="button" className={s.preset} aria-pressed={rules === "original"} onClick={() => setRules("original")}>
            Original rules
            <span className={s.presetRange}>13 sessions, kept as history</span>
          </button>
        </div>
        <div className={s.legend} aria-label="Legend">
          {(
            [
              ["complete", "Complete"],
              ["limited", "Limited"],
              ["rejected", "Rejected"],
              ["ineligible", "Not eligible"],
            ] as const
          ).map(([k, t]) => (
            <span key={k} className={s.legendItem}>
              <svg width="16" height="16" aria-hidden="true">
                <rect x="2" y="2" width="12" height="12" className={k === "complete" ? `${l.slot} ${l.slotOn}` : l.slot} />
                {k === "rejected" ? <path d="M3 13L13 3" className={l.rule} /> : null}
                {k === "ineligible" ? <rect x="0.5" y="0.5" width="15" height="15" className={l.barHatch} /> : null}
              </svg>
              {t}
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
            role="slider"
            tabIndex={0}
            aria-label="Battles by session. Arrow keys move between battles and sessions."
            aria-valuemin={1}
            aria-valuemax={sessions.length * 3}
            aria-valuenow={row * 3 + col + 1}
            aria-valuetext={valueText}
            onKeyDown={onKey}
            onPointerDown={pick}
          >
            {groups.map((g) => {
              if (!g.rows.length) return null;
              const p0 = pos(g.rows[0].i);
              return (
                <g key={g.title}>
                  <text className={s.channel} x={p0.x} y={p0.y - 26}>
                    {g.title}
                  </text>
                  {(["A", "B", "C"] as const).map((b, c) => (
                    <text key={b} className={m.axTick} x={p0.x + cx(c) + cell / 2} y={p0.y - 8} textAnchor="middle">
                      {b}
                    </text>
                  ))}
                  {g.rows.map(({ x, i }) => {
                    const p = pos(i);
                    const bs = list(x);
                    return (
                      <g key={x.key}>
                        <text className={i === row ? m.rowName : m.rowSub} x={p.x} y={p.y + cell / 2 + 4} style={compact ? { fontSize: 11.5 } : undefined}>
                          {x.label}
                        </text>
                        {[0, 1, 2].map((c) => {
                          const bt = bs?.[c];
                          const X = p.x + cx(c);
                          if (!bt)
                            return <rect key={c} x={X + 4} y={p.y + 4} width={cell - 8} height={cell - 8} className={l.barHatch} opacity={0.4} />;
                          return (
                            <g key={c}>
                              <rect x={X} y={p.y} width={cell} height={cell} className={bt.status === "complete" ? `${l.slot} ${l.slotOn}` : l.slot} />
                              {bt.status === "rejected" ? <path d={`M${X + 3} ${p.y + cell - 3}L${X + cell - 3} ${p.y + 3}`} className={l.rule} /> : null}
                              {!bt.eligible ? <rect x={X - 3.5} y={p.y - 3.5} width={cell + 7} height={cell + 7} className={l.barHatch} /> : null}
                            </g>
                          );
                        })}
                      </g>
                    );
                  })}
                </g>
              );
            })}
            {(() => {
              const p = pos(row);
              return <rect x={p.x + cx(col) - 6} y={p.y - 6} width={cell + 12} height={cell + 12} className={l.ruleStrong} rx={2} />;
            })()}
          </svg>
          <p className={s.axisNote}>
            Each square is one battle: A, the pole position battle; B and C, the last driver through each knockout cut against the first out.
            Under these rules: {rate(shown)} eligible battles complete.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              {sel.label}, battle {base.battle}
            </caption>
            <tbody>
              <tr>
                <th scope="row">Battle</th>
                <td>{NAME[base.battle]}</td>
              </tr>
              <tr>
                <th scope="row">Laps</th>
                <td>
                  {base.a} lap {base.lapA} against {base.b} lap {base.lapB}
                </td>
              </tr>
              <tr>
                <th scope="row">Official margin</th>
                <td>{base.marginMs === 0 ? "0 ms, a tie" : `${base.marginMs} ms`}</td>
              </tr>
              {cur ? (
                <>
                  <tr>
                    <th scope="row">Status</th>
                    <td>{cur.status}</td>
                  </tr>
                  <tr>
                    <th scope="row">Eligible</th>
                    <td>{cur.eligible ? "yes" : `no: ${cur.fails.map((f) => FAIL[f as keyof typeof FAIL]).join(", ")}`}</td>
                  </tr>
                </>
              ) : (
                <tr>
                  <th scope="row">Status</th>
                  <td>opened after the original assessment</td>
                </tr>
              )}
              <tr>
                <th scope="row">FIA classification</th>
                <td>{base.fia}</td>
              </tr>
              <tr>
                <th scope="row">Set times</th>
                <td>
                  confirmed, {base.setTime[0].toFixed(2)} and {base.setTime[1].toFixed(2)} s
                </td>
              </tr>
              <tr>
                <th scope="row">Longest gap</th>
                <td>{base.gap ? `${base.gap[0].toFixed(2)} and ${base.gap[1].toFixed(2)} s` : "not measured: rejected at the reference check"}</td>
              </tr>
              <tr>
                <th scope="row">Context</th>
                <td>{base.context.length ? base.context.join("; ") : "none recorded"}</td>
              </tr>
            </tbody>
          </table>
          {cur && cur.reasons.length ? (
            cur.reasons.map((t) => (
              <p key={t} className={s.readNote}>
                {t}
              </p>
            ))
          ) : cur ? (
            <p className={s.readNote}>No limiting reason.</p>
          ) : null}
          <p className={s.readNote}>
            Set times: each deciding lap&apos;s end against the official time of day, which the FIA prints to the second. Longest gap: between
            retained car samples after frozen frames are removed; above 1.5 s the battle is not eligible. Context is reported and never
            downgrades a battle under A1.
          </p>
        </div>
      </div>
    </div>
  );
}
