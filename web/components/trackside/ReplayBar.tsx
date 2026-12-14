"use client";

import { useCallback, useRef } from "react";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";

import type { ClockSnapshot } from "@/lib/trackside/clock";
import { RATES } from "@/lib/trackside/clock";
import { lapTime } from "@/lib/trackside/format";
import { useTrackside } from "@/lib/trackside/store";

import styles from "./ReplayBar.module.css";
import { useClock, useClockSnapshot, useClockSubscription, useTracksideStore } from "./TracksideContext";

/** "12.4 s of 1:11.525" for the slider's spoken value. */
function valueText(elapsedMs: number, durationMs: number): string {
  return `${(elapsedMs / 1000).toFixed(1)} s of ${lapTime(durationMs)}`;
}

/** Whole metres with a thousands separator: "1,234 m". */
function stationText(stationM: number): string {
  return `${Math.round(stationM).toLocaleString("en-GB")} m`;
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
function IconChevron({ direction }: { direction: "left" | "right" }) {
  return (
    <svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true" focusable="false">
      <path d={direction === "left" ? "M10 3L5 8l5 5" : "M6 3l5 5-5 5"} fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}

type Props = {
  hasZones: boolean;
  /** Select the previous (-1) or next (1) zone and centre it on the map. */
  onStepZone: (direction: 1 | -1) => void;
};

/**
 * The lap replay controls in one row. The clock is the single authority: this bar writes to it
 * and reads it back, and per-frame values (slider, readout) are written to the DOM through refs
 * so no React render happens on a frame.
 */
export function ReplayBar({ hasZones, onStepZone }: Props) {
  const store = useTracksideStore();
  const clock = useClock();
  const elapsed = useTrackside(store, (s) => s.elapsed.data);

  const playing = useClockSnapshot((s) => s.playing);
  const rate = useClockSnapshot((s) => s.rate);
  const durationMs = useClockSnapshot((s) => s.durationMs);

  const sliderRef = useRef<HTMLInputElement>(null);
  const readoutRef = useRef<HTMLSpanElement>(null);
  const spokenSecond = useRef(-1);

  const ready = durationMs > 0 && elapsed !== null;

  const draw = useCallback((snap: ClockSnapshot) => {
    const station = snap.mode === "distance" && snap.stationM !== null;
    const slider = sliderRef.current;
    if (slider) {
      const v = String(Math.round(snap.elapsedMs));
      if (slider.value !== v) slider.value = v;
      slider.style.setProperty("--p", snap.durationMs > 0 ? `${((snap.elapsedMs / snap.durationMs) * 100).toFixed(2)}%` : "0%");
      // The spoken value changes about once a second while playing, at once otherwise.
      const second = Math.floor(snap.elapsedMs / 1000);
      if (!snap.playing || second !== spokenSecond.current) {
        spokenSecond.current = second;
        const text = station
          ? `Paused while inspecting a station. Replay position ${valueText(snap.elapsedMs, snap.durationMs)}`
          : valueText(snap.elapsedMs, snap.durationMs);
        if (slider.getAttribute("aria-valuetext") !== text) slider.setAttribute("aria-valuetext", text);
      }
      slider.dataset.station = station ? "true" : "false";
    }
    const readout = readoutRef.current;
    if (readout) {
      // At a scrubbed station the elapsed time is not that station's time: show the station.
      const text = station ? `Station ${stationText(snap.stationM as number)}` : `${lapTime(snap.elapsedMs)} / ${lapTime(snap.durationMs)}`;
      if (readout.textContent !== text) readout.textContent = text;
      readout.dataset.kind = station ? "station" : "time";
    }
  }, []);
  useClockSubscription(draw);

  // step="any" lets the slider reach the exact end; arrow keys move in readable steps.
  const onSliderKey = (event: ReactKeyboardEvent<HTMLInputElement>) => {
    const snap = clock.getSnapshot();
    const big = event.shiftKey ? 1000 : 100;
    let next: number | null = null;
    switch (event.key) {
      case "ArrowRight":
      case "ArrowUp":
        next = snap.elapsedMs + big;
        break;
      case "ArrowLeft":
      case "ArrowDown":
        next = snap.elapsedMs - big;
        break;
      case "PageUp":
        next = snap.elapsedMs + 1000;
        break;
      case "PageDown":
        next = snap.elapsedMs - 1000;
        break;
      case "Home":
        next = 0;
        break;
      case "End":
        next = snap.durationMs;
        break;
      default:
        return;
    }
    event.preventDefault();
    clock.seekElapsed(next);
  };

  return (
    <div className={styles.bar} role="group" aria-label="Lap replay" data-testid="replay-bar">
      <button type="button" className={styles.button} onClick={() => clock.toggle()} disabled={!ready} data-testid="replay-toggle">
        {playing ? <IconPause /> : <IconPlay />}
        <span>{playing ? "Pause" : "Play"}</span>
      </button>
      <button type="button" className={`${styles.button} ${styles.iconButton}`} onClick={() => clock.restart()} disabled={!ready} aria-label="Restart" title="Restart">
        <IconRestart />
      </button>
      <input
        ref={sliderRef}
        className={styles.slider}
        type="range"
        aria-label="Replay position"
        min={0}
        max={Math.max(durationMs, 0)}
        step="any"
        defaultValue={0}
        disabled={!ready}
        onChange={(event) => clock.seekElapsed(Number(event.currentTarget.value))}
        onKeyDown={onSliderKey}
        data-testid="replay-slider"
      />
      <span ref={readoutRef} className={styles.readout} data-testid="replay-readout" data-kind="time">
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
      <div className={styles.zones}>
        <button type="button" className={`${styles.button} ${styles.zoneButton}`} onClick={() => onStepZone(-1)} disabled={!hasZones} aria-label="Previous zone" title="Previous zone">
          <IconChevron direction="left" />
          <span>Zone</span>
        </button>
        <button type="button" className={`${styles.button} ${styles.zoneButton}`} onClick={() => onStepZone(1)} disabled={!hasZones} aria-label="Next zone" title="Next zone">
          <span>Zone</span>
          <IconChevron direction="right" />
        </button>
      </div>
    </div>
  );
}
