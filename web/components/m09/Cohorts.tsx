"use client";

/**
 * M09 scene 04 instrument: repeated-lap cohorts for all 18 battles. Each
 * pair's eligible laps in the session are compared with the M05 rule: a
 * contrast separates when every lap of one driver lies beyond every lap of
 * the other under all four registration methods. A separated cell is ink,
 * with a circle where driver A is higher and a square where B is; an
 * overlapping cell is blank; a dashed cell had too few laps with a usable
 * value. A battle whose cohort is unsupported (a driver with fewer than three
 * eligible laps) is not drawn.
 *
 * Drivers are told apart by role (A circle, B square), not team colour: the
 * panel spans 36 drivers in three eras, and the separations are the subject.
 *
 * One tab stop on the grid: the arrow keys move between zones (left and right)
 * and measures (up and down); Home and End go to the first and last zone.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import { fmt } from "@/components/m02/model";
import type { Battle, CohortGrid } from "./facts";
import { DESCRIPTORS, MEASURE } from "./kinds";

const SHORT: Record<string, string> = { A: "Pole", B: "Q3 cut", C: "Q2 cut" };

export function Cohorts({ battles, grids, start }: { battles: readonly Battle[]; grids: readonly CohortGrid[]; start: string }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const sessions = [...new Set(battles.map((b) => b.session))];
  const [key, setKey] = useState(start);
  const [row, setRow] = useState(DESCRIPTORS.indexOf("min_speed_kmh"));
  const [col, setCol] = useState(0);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(300, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const battle = battles.find((b) => b.key === key)!;
  const grid = grids.find((g) => g.key === key) ?? null;
  const zones = grid?.zones ?? [];
  const c = Math.min(col, Math.max(0, zones.length - 1));
  const cell = grid?.cells.find((x) => x.zone === zones[c] && x.descriptor === DESCRIPTORS[row]) ?? null;
  const { a, b } = battle;

  const compact = w < 620;
  const labelW = compact ? 126 : 190;
  const gap = compact ? 3 : 5;
  const size = Math.max(12, Math.min(30, Math.floor((w - labelW - gap * Math.max(1, zones.length - 1)) / Math.max(1, zones.length))));
  const top = 22;
  const rowH = size + gap;
  const height = top + DESCRIPTORS.length * rowH + 4;
  const cx = (k: number) => labelW + k * (size + gap);
  const cy = (r: number) => top + r * rowH;

  const choose = (k: string) => {
    setKey(k);
  };
  const onKey = (e: React.KeyboardEvent) => {
    if (!grid) return;
    let r = row;
    let k = c;
    if (e.key === "ArrowRight") k = Math.min(zones.length - 1, k + 1);
    else if (e.key === "ArrowLeft") k = Math.max(0, k - 1);
    else if (e.key === "ArrowDown") r = Math.min(DESCRIPTORS.length - 1, r + 1);
    else if (e.key === "ArrowUp") r = Math.max(0, r - 1);
    else if (e.key === "Home") k = 0;
    else if (e.key === "End") k = zones.length - 1;
    else return;
    e.preventDefault();
    setRow(r);
    setCol(k);
  };
  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    if (!grid) return;
    const bb = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - bb.left) / bb.width) * w;
    const py = ((e.clientY - bb.top) / bb.height) * height;
    setCol(Math.max(0, Math.min(zones.length - 1, Math.round((px - labelW - size / 2) / (size + gap)))));
    setRow(Math.max(0, Math.min(DESCRIPTORS.length - 1, Math.round((py - top - size / 2) / rowH))));
  };

  const M = MEASURE[DESCRIPTORS[row]];
  const dec = M.unit === "gear" ? 0 : 1;
  const high = cell && cell.verdict === "exceeds" ? (cell.direction > 0 ? a.driver : b.driver) : null;
  const low = high === a.driver ? b.driver : a.driver;
  const verdict = !cell
    ? "not judged"
    : cell.verdict === "exceeds"
      ? `separate: every lap of ${high} lies above every lap of ${low} under all four methods`
      : cell.verdict === "overlapping"
        ? "overlap: the laps do not separate under every method"
        : "not judged: fewer than two usable laps for a driver";
  const short = battle.cohort.nA < 3 ? [a.driver, battle.cohort.nA] : [b.driver, battle.cohort.nB];
  const valueText = grid && cell ? `${battle.sessionLabel} ${SHORT[battle.battle]}, Z${cell.zone} ${M.label}: ${verdict}.` : `${battle.sessionLabel} ${SHORT[battle.battle]}: cohort unsupported.`;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Session">
          <span className={l.controlsLbl}>Session</span>
          {sessions.map((k) => {
            const first = battles.find((x) => x.session === k)!;
            return (
              <button key={k} type="button" className={s.preset} aria-pressed={battle.session === k} onClick={() => choose(`${k}-${battle.battle}`)}>
                {first.sessionLabel}
              </button>
            );
          })}
        </div>
        <div className={l.controls} role="group" aria-label="Battle">
          <span className={l.controlsLbl}>Battle</span>
          {battles
            .filter((x) => x.session === battle.session)
            .map((x) => (
              <button key={x.key} type="button" className={s.preset} aria-pressed={x.key === key} onClick={() => choose(x.key)}>
                {SHORT[x.battle]}
                <span className={s.presetRange}>
                  {x.a.driver} against {x.b.driver}
                </span>
              </button>
            ))}
        </div>
      </div>

      <div className={s.instrumentBody}>
        <div className={s.plot} ref={box}>
          {grid ? (
            <svg
              viewBox={`0 0 ${w} ${height}`}
              width="100%"
              role="slider"
              tabIndex={0}
              aria-label="Repeated-lap contrasts by measure and zone. Arrow keys move between zones and measures."
              aria-valuemin={1}
              aria-valuemax={zones.length * DESCRIPTORS.length}
              aria-valuenow={row * zones.length + c + 1}
              aria-valuetext={valueText}
              onKeyDown={onKey}
              onPointerDown={pick}
            >
              {zones.map((zn, k) => (
                <text key={zn} className={m.colHead} x={cx(k) + size / 2} y={top - 8} textAnchor="middle" style={compact ? { fontSize: 9.5 } : undefined}>
                  {compact ? zn : `Z${zn}`}
                </text>
              ))}
              {DESCRIPTORS.map((d, r) => (
                <g key={d}>
                  <text className={r === row ? m.rowName : m.rowSub} x={0} y={cy(r) + size / 2 + 4} style={compact ? { fontSize: 10 } : undefined}>
                    {MEASURE[d].short}
                  </text>
                  {zones.map((zn, k) => {
                    const x = grid.cells.find((q) => q.zone === zn && q.descriptor === d);
                    if (!x) return null;
                    const X0 = cx(k);
                    const Y0 = cy(r);
                    if (x.verdict === "too few laps") return <rect key={zn} x={X0 + 0.5} y={Y0 + 0.5} width={size - 1} height={size - 1} className={l.barHatch} />;
                    if (x.verdict === "overlapping") return <rect key={zn} x={X0} y={Y0} width={size} height={size} className={l.slot} />;
                    const g = size * 0.22;
                    return (
                      <g key={zn}>
                        <rect x={X0} y={Y0} width={size} height={size} className={`${l.slot} ${l.slotOn}`} />
                        {x.direction > 0 ? (
                          <circle cx={X0 + size / 2} cy={Y0 + size / 2} r={g} fill="var(--paper-hi)" />
                        ) : (
                          <rect x={X0 + size / 2 - g} y={Y0 + size / 2 - g} width={2 * g} height={2 * g} fill="var(--paper-hi)" />
                        )}
                      </g>
                    );
                  })}
                </g>
              ))}
              <rect x={cx(c) - 4} y={cy(row) - 4} width={size + 8} height={size + 8} className={l.ruleStrong} rx={2} />
            </svg>
          ) : (
            <p className={s.readNote}>
              Unsupported cohort: {short[0]} has {short[1]} eligible laps in this session, and the rule needs at least three for each driver. No
              repeat is judged here; the deciding-lap comparison stands alone.
            </p>
          )}
          <p className={s.axisNote}>
            Ink: every lap of one driver lies beyond every lap of the other under all four methods, with a circle where {a.driver} (A) is higher
            and a square where {b.driver} (B) is. Blank: the laps overlap. Dashed: fewer than two usable laps for a driver, not judged.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>{grid && cell ? `Z${cell.zone}, ${M.label}` : `${battle.sessionLabel}, ${SHORT[battle.battle]}`}</caption>
            <tbody>
              <tr>
                <th scope="row">Cohort</th>
                <td>
                  {battle.cohort.status}, {a.driver} {battle.cohort.nA} laps, {b.driver} {battle.cohort.nB}
                </td>
              </tr>
              {grid ? (
                <tr>
                  <th scope="row">Separate</th>
                  <td>
                    {battle.cohort.separating} of {battle.cohort.judged} judged
                  </td>
                </tr>
              ) : null}
              {grid && cell ? (
                <>
                  {cell.nA !== null && cell.nB !== null ? (
                    <tr>
                      <th scope="row">Laps used</th>
                      <td>
                        {a.driver} {cell.nA}, {b.driver} {cell.nB}
                      </td>
                    </tr>
                  ) : null}
                  <tr>
                    <th scope="row">Verdict</th>
                    <td>{cell.verdict === "exceeds" ? `separate, ${high} higher` : cell.verdict === "overlapping" ? "overlap" : "not judged"}</td>
                  </tr>
                  {cell.delta !== null ? (
                    <tr>
                      <th scope="row">Difference of medians</th>
                      <td>
                        {fmt.signed(cell.delta, dec)} {M.unit}
                      </td>
                    </tr>
                  ) : null}
                  <tr>
                    <th scope="row">Level</th>
                    <td>{cell.level ? <strong>{cell.level}</strong> : "none stated"}</td>
                  </tr>
                </>
              ) : null}
            </tbody>
          </table>
          {grid && cell ? <p className={s.readNote}>{verdict[0].toUpperCase() + verdict.slice(1)}.</p> : null}
          <p className={s.readNote}>
            A separation is Supported within this one session only. Laps share runs, tyre sets and session time, so it is a descriptive repeat,
            not a p-value.
          </p>
        </div>
      </div>
    </div>
  );
}
