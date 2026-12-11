"use client";

import { useCallback, useRef } from "react";

import type { ClockSnapshot } from "@/lib/trackside/clock";
import { RATES } from "@/lib/trackside/clock";
import type { Role } from "@/lib/trackside/contract";
import { lapTime } from "@/lib/trackside/format";
import { STATUS_TEXT, roleReplay } from "@/lib/trackside/replay";
import { useTrackside } from "@/lib/trackside/store";

import { usePair } from "./pair";
import { RoleKey } from "./RoleKey";
import styles from "./ReplayBar.module.css";
import { useClock, useClockSnapshot, useClockSubscription, useTracksideStore } from "./TracksideContext";

const ROLES: Role[] = ["A", "B"];

/** "12.4 s of 1:11.525" for the slider's spoken value. */
function valueText(elapsedMs: number, durationMs: number): string {
  return `${(elapsedMs / 1000).toFixed(1)} s of ${lapTime(durationMs)}`;
}

function IconPlay() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
      <path d="M4 2.5v11l9-5.5z" fill="currentColor" />
    </svg>
  );
}
function IconPause() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
      <path d="M4 2.5h3v11H4zM9 2.5h3v11H9z" fill="currentColor" />
    </svg>
  );
}
function IconRestart() {
  return (
    <svg viewBox="0 0 16 16" width="14" height="14" aria-hidden="true" focusable="false">
      <path d="M3 8a5 5 0 1 0 1.6-3.7M3 2.5v3h3" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

type Props = {
  hasZones: boolean;
  lengthM: number;
  /** Select the previous (-1) or next (1) zone and centre it on the map. */
  onStepZone: (direction: 1 | -1) => void;
};

/**
 * The lap replay controls. The clock is the single authority: this bar writes to it and reads it
 * back, and per-frame values (slider, readout, status chips) are written to the DOM through refs
 * so no React render happens on a frame.
 */
export function ReplayBar({ hasZones, lengthM, onStepZone }: Props) {
  const store = useTracksideStore();
  const clock = useClock();
  const pair = usePair(store);
  const elapsed = useTrackside(store, (s) => s.elapsed.data);
  const distance = useTrackside(store, (s) => s.distance.data);

  const playing = useClockSnapshot((s) => s.playing);
  const rate = useClockSnapshot((s) => s.rate);
  const durationMs = useClockSnapshot((s) => s.durationMs);
  const mode = useClockSnapshot((s) => s.mode);

  const sliderRef = useRef<HTMLInputElement>(null);
  const readoutRef = useRef<HTMLOutputElement>(null);
  const statusRefs = useRef<Record<Role, HTMLSpanElement | null>>({ A: null, B: null });
  const chipRefs = useRef<Record<Role, HTMLLIElement | null>>({ A: null, B: null });

  const ready = durationMs > 0 && elapsed !== null;

  const draw = useCallback(
    (snap: ClockSnapshot) => {
      const slider = sliderRef.current;
      if (slider) {
        const v = String(Math.round(snap.elapsedMs));
        if (slider.value !== v) slider.value = v;
        slider.style.setProperty("--p", snap.durationMs > 0 ? `${((snap.elapsedMs / snap.durationMs) * 100).toFixed(2)}%` : "0%");
        const text = valueText(snap.elapsedMs, snap.durationMs);
        if (slider.getAttribute("aria-valuetext") !== text) slider.setAttribute("aria-valuetext", text);
      }
      const readout = readoutRef.current;
      if (readout) {
        const text = `${lapTime(snap.elapsedMs)} / ${lapTime(snap.durationMs)}`;
        if (readout.textContent !== text) readout.textContent = text;
      }
      for (const role of ROLES) {
        const state = roleReplay(elapsed?.roles[role] ?? null, distance?.roles[role] ?? null, snap, lengthM);
        const span = statusRefs.current[role];
        const text = STATUS_TEXT[state.status];
        if (span && span.textContent !== text) span.textContent = text;
        const chip = chipRefs.current[role];
        if (chip && chip.dataset.status !== state.status) chip.dataset.status = state.status;
      }
    },
    [elapsed, distance, lengthM],
  );
  useClockSubscription(draw);

  return (
    <div className={styles.bar} role="group" aria-label="Lap replay" data-testid="replay-bar">
      <div className={styles.transport}>
        <button type="button" className={styles.button} onClick={() => clock.toggle()} disabled={!ready} data-testid="replay-toggle">
          {playing ? <IconPause /> : <IconPlay />}
          <span>{playing ? "Pause" : "Play"}</span>
        </button>
        <button type="button" className={styles.button} onClick={() => clock.restart()} disabled={!ready}>
          <IconRestart />
          <span>Restart</span>
        </button>
        <input
          ref={sliderRef}
          className={styles.slider}
          type="range"
          aria-label="Replay position"
          min={0}
          max={Math.max(durationMs, 0)}
          step={100}
          defaultValue={0}
          disabled={!ready}
          onChange={(event) => clock.seekElapsed(Number(event.currentTarget.value))}
          data-testid="replay-slider"
        />
        <span ref={readoutRef} className={styles.readout} data-testid="replay-readout">
          {lapTime(0)} / {lapTime(durationMs)}
        </span>
        <label className={styles.rate}>
          <span className="visually-hidden">Replay rate</span>
          <select value={rate} onChange={(event) => clock.setRate(Number(event.currentTarget.value))} disabled={!ready}>
            {RATES.map((r) => (
              <option key={r} value={r}>
                {r}×
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className={styles.controls}>
        <ul className={styles.chips} aria-label="Driver replay status">
          {ROLES.map((role) => {
            const view = pair[role];
            return (
              <li
                key={role}
                ref={(node) => {
                  chipRefs.current[role] = node;
                }}
                className={styles.chip}
                data-role={role}
                data-status="no-position"
                data-testid={`replay-status-${role}`}
              >
                <RoleKey style={view?.style ?? null} />
                <span className={styles.code}>{view?.driver.code ?? `Role ${role}`}</span>
                <span
                  className={styles.status}
                  ref={(node) => {
                    statusRefs.current[role] = node;
                  }}
                >
                  {STATUS_TEXT["no-position"]}
                </span>
              </li>
            );
          })}
        </ul>

        {mode === "distance" && <p className={styles.mode}>Inspecting a station on the line</p>}

        <div className={styles.nav}>
          <button type="button" className={styles.button} onClick={() => onStepZone(-1)} disabled={!hasZones}>
            <span>Previous zone</span>
          </button>
          <button type="button" className={styles.button} onClick={() => onStepZone(1)} disabled={!hasZones}>
            <span>Next zone</span>
          </button>
        </div>
      </div>
    </div>
  );
}
