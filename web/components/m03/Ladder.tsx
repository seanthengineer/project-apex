"use client";

/**
 * M03 scene 02 instrument: the knockout rule as four ladders. Q1, Q2 and Q3
 * are ranked separately on their own official times; the final classification
 * takes P1 to P10 from Q3, the next places from Q2 and the rest from Q1
 * (FIA 2026 Sporting Regulations, Section B, Art. B2.4.3). A battle is two
 * adjacent ranks in one segment, never two adjacent final positions.
 *
 * The field-size control redraws the rule for 20, 22 and 24 entrants (report
 * section 3). Only the 22-entrant case was analysed (Baku 2026); its battle
 * drivers are named where the M03 record places them. Other field sizes show
 * the rule alone: no session is drawn for them. The paths join the places a
 * named driver holds; ranks not in the published record are left unnamed.
 */
import { useEffect, useRef, useState } from "react";
import { fmt } from "@/components/m02/model";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";

type Col = "Q1" | "Q2" | "Q3" | "Final";
export type LadderBattle = {
  id: "A" | "B" | "C";
  label: string;
  segment: "Q1" | "Q2" | "Q3";
  a: string;
  b: string;
  marginMs: number;
};
/** Where the record places each named Baku driver: column to rank (or final position). */
export type Placement = { driver: string; at: Partial<Record<Col, number>>; noTime?: Col };

type Props = {
  formats: readonly { entrants: number; q1: number; q2: number }[];
  analysed: number;
  battles: readonly LadderBattle[];
  placements: readonly Placement[];
};

const COLS: Col[] = ["Q1", "Q2", "Q3", "Final"];

export function Ladder({ formats, analysed, battles, placements }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [n, setN] = useState(analysed);
  const [bid, setBid] = useState<LadderBattle["id"]>("C");

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(300, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const f = formats.find((x) => x.entrants === n)!;
  const size: Record<Col, number> = { Q1: f.entrants, Q2: f.q1, Q3: f.q2, Final: f.entrants };
  const battle = battles.find((b) => b.id === bid)!;
  const named = n === analysed;
  const ranks: Record<LadderBattle["id"], [Col, number, number]> = {
    A: ["Q3", 1, 2],
    B: ["Q2", f.q2, f.q2 + 1],
    C: ["Q1", f.q1, f.q1 + 1],
  };
  const [bCol, r1, r2] = ranks[bid];

  const compact = w < 620;
  const slotH = compact ? 15 : 16;
  const slotW = compact ? 24 : 30;
  const top = 46;
  const height = top + f.entrants * slotH + 26;
  // Room to the right of the final column for its "from Qn" brackets, and beside each slot for a name.
  const rightPad = compact ? 40 : 74;
  const nameW = compact ? 30 : 40;
  const gap = (w - slotW - rightPad) / 3;
  const cx = (c: Col) => COLS.indexOf(c) * gap;
  const cy = (r: number) => top + (r - 1) * slotH;

  const inBattle = (d: string) => named && (d === battle.a || d === battle.b);

  const finalOf = (c: Col, r: number) =>
    c === "Q3" ? r : c === "Q2" ? (r > f.q2 ? r : null) : c === "Q1" ? (r > f.q1 ? r : null) : r;
  const fp1 = finalOf(bCol, r1);
  const fp2 = finalOf(bCol, r2);

  const describe = named
    ? `${battle.label}: ${battle.segment} rank ${r1} ${battle.a} against rank ${r2} ${battle.b}, ${fmt.n(battle.marginMs)} ms.`
    : `${battle.label}: ${bCol} rank ${r1} against rank ${r2}. Rule only; no ${n}-entrant session was analysed.`;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Field size">
          <span className={l.controlsLbl}>Entrants</span>
          {formats.map((x) => (
            <button key={x.entrants} type="button" className={s.preset} aria-pressed={n === x.entrants} onClick={() => setN(x.entrants)}>
              {x.entrants}
              <span className={s.presetRange}>{x.entrants === analysed ? "Baku 2026" : "rule only"}</span>
            </button>
          ))}
        </div>
        <div className={l.controls} role="group" aria-label="Battle">
          <span className={l.controlsLbl}>Battle</span>
          {battles.map((b) => (
            <button key={b.id} type="button" className={s.preset} aria-pressed={bid === b.id} onClick={() => setBid(b.id)}>
              {b.id}
              <span className={s.presetRange}>{b.segment}</span>
            </button>
          ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div ref={box} className={s.plotBox}>
          <svg className={s.plot} width={w} height={height} viewBox={`0 0 ${w} ${height}`} role="img" aria-label={`Knockout ladders for ${n} entrants. ${describe}`}>
            {COLS.map((c) => (
              <g key={c}>
                <text className={m.colHead} x={cx(c)} y={16}>
                  {c === "Final" ? (compact ? "Final" : "Final position") : c}
                </text>
                <text className={m.colSub} x={cx(c)} y={31}>
                  {c === "Final"
                    ? compact
                      ? "position"
                      : "classification"
                    : c === "Q3"
                      ? `${size[c]} ranked`
                      : `${size[c]} ranked, ${c === "Q1" ? f.q1 : f.q2} through`}
                </text>
                {Array.from({ length: size[c] }, (_, k) => {
                  const r = k + 1;
                  const on = c === bCol ? r === r1 || r === r2 : c === "Final" ? r === fp1 || r === fp2 : false;
                  const y = cy(r);
                  return (
                    <g key={r}>
                      <rect className={on ? `${l.slot} ${l.slotOn}` : l.slot} x={cx(c)} y={y} width={slotW} height={slotH - 3} rx={1} />
                      <text className={on ? `${l.slotLbl} ${l.slotLblOn}` : l.slotLbl} x={cx(c) + slotW / 2} y={y + slotH - 6.5} textAnchor="middle">
                        {c === "Final" ? `P${r}` : r}
                      </text>
                    </g>
                  );
                })}
              </g>
            ))}

            {/* Cut lines: who goes through from each segment. */}
            {(
              [
                ["Q1", f.q1],
                ["Q2", f.q2],
              ] as const
            ).map(([c, k]) => (
              <path key={c} className={l.cut} d={`M${cx(c) - 4} ${cy(k + 1) - 1.5}H${cx(c) + slotW + 4}`} />
            ))}
            {/* Where final places come from. */}
            {(["Q3", "Q2", "Q1"] as const).map((src) => {
              const from = src === "Q3" ? 1 : src === "Q2" ? f.q2 + 1 : f.q1 + 1;
              const to = src === "Q3" ? f.q2 : src === "Q2" ? f.q1 : f.entrants;
              const x = cx("Final") + slotW + 8;
              return (
                <g key={src}>
                  <path className={m.axis} d={`M${x} ${cy(from) + 1}V${cy(to) + slotH - 4}`} />
                  <text className={m.rowSub} x={x + 6} y={(cy(from) + cy(to) + slotH) / 2}>
                    {compact ? src : `from ${src}`}
                  </text>
                </g>
              );
            })}

            {/* The record's named places (22 entrants only) and the paths between them. */}
            {named
              ? placements.map((p) => {
                  const pts = COLS.filter((c) => p.at[c] !== undefined).map((c) => [cx(c) + slotW, cy(p.at[c]!) + (slotH - 3) / 2, c] as const);
                  const hot = inBattle(p.driver);
                  const labelled = (c: Col) => !compact || c === "Final" || c === bCol;
                  return (
                    <g key={p.driver} opacity={hot ? 1 : 0.42}>
                      {pts.slice(1).map(([x, y], i) => {
                        const [px, py, pc] = pts[i];
                        const x0 = px + (labelled(pc) ? nameW + (p.noTime === pc ? 50 : 0) : 2);
                        const x1 = x - slotW - 2;
                        return <path key={i} className={hot ? l.ruleStrong : l.rule} d={`M${x0} ${py}C${(x0 + x1) / 2} ${py} ${(x0 + x1) / 2} ${y} ${x1} ${y}`} />;
                      })}
                      {pts.map(([x, y, c]) =>
                        !labelled(c) ? null : (
                          <text key={c} className={hot ? m.rowName : m.rowSub} x={x + 4} y={y + 4}>
                            {p.driver}
                            {p.noTime === c ? " (no time)" : ""}
                          </text>
                        ),
                      )}
                    </g>
                  );
                })
              : null}
          </svg>
          <p className={s.axisNote}>
            Each column is ranked on its own official times. Filled: the battle&apos;s two ranks and the final positions they produce.
            {named ? " Names are placed where the M03 record puts them; other ranks are not named." : " Rule only: no session of this size is drawn."}
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              Battle {battle.id}, {battle.label}
            </caption>
            <tbody>
              <tr>
                <th scope="row">Compared</th>
                <td>
                  {bCol} rank {r1} against {r2}
                </td>
              </tr>
              <tr>
                <th scope="row">Laps</th>
                <td>{bCol} laps only</td>
              </tr>
              <tr>
                <th scope="row">Final positions</th>
                <td>{fp1 && fp2 ? `P${fp1} and P${fp2}` : `P${fp2}; rank ${r1} goes through`}</td>
              </tr>
              {named ? (
                <>
                  <tr>
                    <th scope="row">Baku 2026</th>
                    <td>
                      {battle.a} against {battle.b}
                    </td>
                  </tr>
                  <tr>
                    <th scope="row">Official margin</th>
                    <td>{fmt.n(battle.marginMs)} ms</td>
                  </tr>
                </>
              ) : null}
            </tbody>
          </table>
          <p className={s.readNote}>
            With {n} entrants, {f.q1} go through from Q1 and {f.q2} from Q2. Official timing; the rule is Art. B2.4.3 of the 2026 Sporting
            Regulations, as M03 applies it.
          </p>
        </div>
      </div>
    </div>
  );
}
