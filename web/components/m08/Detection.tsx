"use client";

/**
 * M08 scene 03 instrument: the planted-fault study. Four fault types by six
 * sizes, 60 faults each, planted in real calibration laps on six circuits so
 * the truth is known. Each square fills to the share the chosen screen
 * flagged; the readout gives all four screens for the selected condition, so
 * their complementarity is visible (the anchor test misses off-circuit faults,
 * the consensus test misses time displacements).
 *
 * One tab stop: the arrow keys move between sizes (left and right) and fault
 * types (up and down); Home and End go to the smallest and largest size.
 */
import { useEffect, useRef, useState } from "react";
import s from "@/components/m01/chapter.module.css";
import m from "@/components/m02/m02.module.css";
import l from "@/components/lab/lab.module.css";
import type { Cell } from "./facts";
import { FAULTS, SCREENS, type Fault, type Screen } from "./kinds";

const SCREEN_TEXT: Record<Screen, [string, string]> = {
  anchor: ["Anchor", "start and finish at the line"],
  kinematic: ["Kinematic", "position path against speed"],
  consensus: ["Consensus", "crossed by the other laps"],
  combined: ["Combined", "any of the three, M08's screen"],
};

const FAULT_TEXT: Record<Fault, [string, string]> = {
  spike: ["Spike", "one sample, off the circuit"],
  run: ["Run", "three samples, off the circuit"],
  drift: ["Drift", "ten samples, ramping off and back"],
  timewarp: ["Time displacement", "on the circuit, ahead in time"],
};

const pct = (k: number, n: number) => `${Math.round((k / n) * 100)} %`;

export function Detection({ cells }: { cells: readonly Cell[] }) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(880);
  const [screen, setScreen] = useState<Screen>("combined");
  const sizes = [...new Set(cells.map((c) => c.size))].sort((a, b) => a - b);
  const [row, setRow] = useState(FAULTS.indexOf("timewarp"));
  const [col, setCol] = useState(sizes.indexOf(50));

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const ro = new ResizeObserver(([e]) => setW(Math.max(300, Math.round(e.contentRect.width))));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const compact = w < 620;
  const labelW = compact ? 104 : 200;
  const gap = compact ? 6 : 10;
  const cell = Math.max(24, Math.min(54, Math.floor((w - labelW - 5 * gap) / 6)));
  const rowH = cell + (compact ? 12 : 16);
  const top = 30;
  const height = top + FAULTS.length * rowH + 4;
  const cx = (c: number) => labelW + c * (cell + gap);
  const cy = (r: number) => top + r * rowH;
  const at = (r: number, c: number) => cells.find((x) => x.fault === FAULTS[r] && x.size === sizes[c])!;
  const sel = at(row, col);

  const onKey = (e: React.KeyboardEvent) => {
    let r = row;
    let c = col;
    if (e.key === "ArrowRight") c = Math.min(sizes.length - 1, c + 1);
    else if (e.key === "ArrowLeft") c = Math.max(0, c - 1);
    else if (e.key === "ArrowDown") r = Math.min(FAULTS.length - 1, r + 1);
    else if (e.key === "ArrowUp") r = Math.max(0, r - 1);
    else if (e.key === "Home") c = 0;
    else if (e.key === "End") c = sizes.length - 1;
    else return;
    e.preventDefault();
    setRow(r);
    setCol(c);
  };
  const pick = (e: React.PointerEvent<SVGSVGElement>) => {
    const b = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - b.left) / b.width) * w;
    const py = ((e.clientY - b.top) / b.height) * height;
    const c = Math.round((px - labelW - cell / 2) / (cell + gap));
    const r = Math.round((py - top - cell / 2) / rowH);
    setCol(Math.max(0, Math.min(sizes.length - 1, c)));
    setRow(Math.max(0, Math.min(FAULTS.length - 1, r)));
  };
  const valueText = `${FAULT_TEXT[sel.fault][0]}, ${sel.size} m: the ${SCREEN_TEXT[screen][0].toLowerCase()} screen flagged ${sel.hits[screen]} of ${sel.n}.`;
  const at100 = cx(sizes.indexOf(100)) - gap / 2;

  return (
    <div className={s.instrument}>
      <div className={s.instrumentBar}>
        <div className={l.controls} role="group" aria-label="Screen">
          <span className={l.controlsLbl}>Screen</span>
          {SCREENS.map((k) => (
            <button key={k} type="button" className={s.preset} aria-pressed={screen === k} onClick={() => setScreen(k)}>
              {SCREEN_TEXT[k][0]}
              <span className={s.presetRange}>{SCREEN_TEXT[k][1]}</span>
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
            aria-label="Planted faults by type and size. Arrow keys move between sizes and fault types."
            aria-valuemin={1}
            aria-valuemax={cells.length}
            aria-valuenow={row * sizes.length + col + 1}
            aria-valuetext={valueText}
            onKeyDown={onKey}
            onPointerDown={pick}
          >
            {sizes.map((z, c) => (
              <text key={z} className={m.colHead} x={cx(c) + cell / 2} y={top - 12} textAnchor="middle">
                {z}
                {c === sizes.length - 1 ? " m" : ""}
              </text>
            ))}
            <path className={m.refLine} d={`M${at100} ${top - 6}V${height - 2}`} />
            {FAULTS.map((f, r) => (
              <g key={f}>
                <text className={r === row ? m.rowName : m.rowSub} x={0} y={cy(r) + cell / 2 - (compact ? 0 : 3)}>
                  {FAULT_TEXT[f][0]}
                </text>
                {!compact ? (
                  <text className={m.rowSub} x={0} y={cy(r) + cell / 2 + 13} style={{ fontSize: 11 }}>
                    {FAULT_TEXT[f][1]}
                  </text>
                ) : null}
                {sizes.map((z, c) => {
                  const x = at(r, c);
                  const k = x.hits[screen] / x.n;
                  const hh = Math.round(k * cell * 10) / 10;
                  return (
                    <g key={z}>
                      <rect x={cx(c)} y={cy(r)} width={cell} height={cell} className={l.slot} />
                      {hh > 0 ? <rect x={cx(c)} y={cy(r) + cell - hh} width={cell} height={hh} className={l.bar} /> : null}
                    </g>
                  );
                })}
              </g>
            ))}
            <rect x={cx(col) - 5} y={cy(row) - 5} width={cell + 10} height={cell + 10} className={l.ruleStrong} rx={2} />
          </svg>
          <p className={s.axisNote}>
            Each square is 60 faults of one type and size, planted in real calibration laps on six circuits; it fills to the share the chosen
            screen flagged. The rule marks 100 m, the size from which the protocol required detection.
          </p>
        </div>

        <div className={s.readout} aria-live="polite">
          <table className={s.readTable}>
            <caption className={s.readCaption}>
              {FAULT_TEXT[sel.fault][0]}, {sel.size} m
            </caption>
            <tbody>
              <tr>
                <th scope="row">Planted</th>
                <td>{sel.n} faults, 6 circuits</td>
              </tr>
              {SCREENS.map((k) => (
                <tr key={k}>
                  <th scope="row">{SCREEN_TEXT[k][0]}</th>
                  <td>
                    {k === screen ? <strong>{sel.hits[k]}</strong> : sel.hits[k]} of {sel.n}, {pct(sel.hits[k], sel.n)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className={s.readNote}>{FAULT_TEXT[sel.fault][1][0].toUpperCase() + FAULT_TEXT[sel.fault][1].slice(1)}.</p>
          <p className={s.readNote}>
            Planted faults have a known truth; real laps do not. A flagged real lap is not proven faulty, and an unflagged one is not proven
            clean.
          </p>
        </div>
      </div>
    </div>
  );
}
