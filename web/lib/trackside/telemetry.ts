// Pure helpers for the telemetry graphs: which channels exist, how a lap's samples become line
// data with real breaks, how a value is read at the cursor, and where the replay cursors sit.
//
// Nothing here draws. The chart option is built in telemetryChart.ts and the component feeds it.
// Rules that hold throughout:
// - A line is broken, never bridged, wherever the lap has a `break_before` entry for the channel,
//   a null sample, a sample outside the channel's supported coverage, a jump from one coverage
//   interval to another, or (on the elapsed axis) more than 600 ms between two samples.
// - Brake is drawn as 0/1 and gear and DRS as steps. Nothing discrete is ever smoothed.
// - A value that cannot be supported reads "Unavailable", never 0.

import type { ChannelInfo, ChannelKey, Comparison, LapSeries, Role, Series, Zone } from "./contract";
import type { ClockMode } from "./clock";
import { UNAVAILABLE, measurement } from "./format";
import { MAX_ADJACENCY_MS, roleStationAt, valueAt } from "./geometry";
import type { Axis } from "./geometry";
import type { RoleStyle } from "./identity/resolve";

export type { Axis };

// ------------------------------------------------------------------ channels

export type ChannelSpec = {
  key: ChannelKey;
  /** The toggle and axis label. */
  label: string;
  /** Unit text printed beside the label and values ("" for none). */
  unit: string;
  /** Discrete channels draw as steps and read the latest sample at or before the cursor. */
  discrete: boolean;
  /** On at first load. */
  defaultOn: boolean;
  /** Relative height of the channel's plot. */
  weight: number;
};

export const CHANNELS: readonly ChannelSpec[] = [
  { key: "speed_kmh", label: "Speed", unit: "km/h", discrete: false, defaultOn: true, weight: 2 },
  { key: "throttle_pct", label: "Throttle", unit: "%", discrete: false, defaultOn: true, weight: 1 },
  { key: "brake", label: "Brake", unit: "", discrete: true, defaultOn: true, weight: 0.8 },
  { key: "gear", label: "Gear", unit: "", discrete: true, defaultOn: true, weight: 1 },
  { key: "rpm", label: "RPM", unit: "rpm", discrete: false, defaultOn: false, weight: 1 },
  { key: "drs_code", label: "DRS code", unit: "", discrete: true, defaultOn: false, weight: 0.8 },
];

export const CHANNEL_BY_KEY: Record<ChannelKey, ChannelSpec> = Object.fromEntries(
  CHANNELS.map((c) => [c.key, c]),
) as Record<ChannelKey, ChannelSpec>;

export type ChannelState = {
  /** The toggle can be switched on. */
  enabled: boolean;
  /** Why it cannot, in words for the person looking at the page. Null when enabled. */
  reason: string | null;
  /** Roles whose lap has no data for this channel (the other role may still have some). */
  missing: Role[];
};

const NO_DATA_REASON = "The backend reports no data for this channel on either lap.";
const NOT_LISTED_REASON = "This channel is not part of this comparison.";

/** Availability of one channel from the backend's channel metadata. */
export function channelState(info: ChannelInfo | undefined): ChannelState {
  if (!info) return { enabled: false, reason: NOT_LISTED_REASON, missing: ["A", "B"] };
  const missing = (["A", "B"] as const).filter((r) => info.availability_by_role[r] === "unavailable");
  if (missing.length === 2) {
    return { enabled: false, reason: info.reasons[0]?.message ?? NO_DATA_REASON, missing: [...missing] };
  }
  return { enabled: true, reason: null, missing: [...missing] };
}

// ------------------------------------------------------------------ line data

/** One plotted sample: the axis value and the channel value, null where the line must break. */
export type TracePoint = [number, number | null];

function axisOfPoint(p: LapSeries["points"][number], axis: Axis): number | null {
  const x = axis === "elapsed" ? p.elapsed_ms : p.station_m;
  return x !== null && Number.isFinite(x) ? x : null;
}

function plotted(raw: number | boolean | null | undefined): number | null {
  if (typeof raw === "boolean") return raw ? 1 : 0;
  return typeof raw === "number" && Number.isFinite(raw) ? raw : null;
}

/**
 * The samples of one channel as line data. A null item is inserted wherever the line must not
 * continue, so a chart that does not connect nulls shows a real gap. Brake becomes 0/1.
 */
export function traceData(series: LapSeries | null, key: ChannelKey, axis: Axis): TracePoint[] {
  if (!series) return [];
  const coverage = series.coverage[key] ?? [];
  const out: TracePoint[] = [];
  let prevX = 0;
  let prevValid = false;
  let prevInterval = -1;
  for (const p of series.points) {
    const x = axisOfPoint(p, axis);
    if (x === null) continue;
    const y = plotted(p.values[key]);
    const interval = coverage.findIndex((iv) => x >= iv[0] && x <= iv[1]);
    const valid = y !== null && interval >= 0;
    if (valid && prevValid) {
      const brokenHere =
        p.break_before.includes(key) ||
        interval !== prevInterval ||
        (axis === "elapsed" && x - prevX > MAX_ADJACENCY_MS);
      if (brokenHere) out.push([(prevX + x) / 2, null]);
    }
    out.push([x, valid ? y : null]);
    prevX = x;
    prevValid = valid;
    prevInterval = interval;
  }
  return out;
}

/** The finite channel values of some line data. */
export function finiteValues(data: TracePoint[]): number[] {
  const out: number[] = [];
  for (const [, y] of data) if (y !== null) out.push(y);
  return out;
}

/** The most items the dense data may have before sample markers are left off. */
export const MARKER_LIMIT = 90;

// ------------------------------------------------------------------ y scales

export type YScale = { min: number; max: number; ticks: number[] };

function range(from: number, to: number, step: number): number[] {
  const out: number[] = [];
  for (let v = from; v <= to + step * 1e-9; v += step) out.push(Math.round(v * 1e6) / 1e6);
  return out;
}

/** A fixed, readable y range and tick set for a channel from the values actually plotted. */
export function yScale(key: ChannelKey, values: number[]): YScale {
  const lo = values.length ? Math.min(...values) : 0;
  const hi = values.length ? Math.max(...values) : 1;
  switch (key) {
    case "speed_kmh": {
      return measuredScale(lo, hi, 20);
    }
    case "throttle_pct":
      return { min: 0, max: 100, ticks: [0, 50, 100] };
    case "brake":
      return { min: -0.3, max: 1.3, ticks: [0, 1] };
    case "gear":
    case "drs_code": {
      const a = Math.floor(lo);
      const b = Math.max(Math.ceil(hi), a + 1);
      const step = Math.max(1, Math.ceil((b - a + 1) / 4));
      return { min: a - 0.7, max: b + 0.7, ticks: range(a, b, step) };
    }
    case "rpm": {
      return measuredScale(lo, hi, 500);
    }
  }
}

/** Rounded ticks across the measured span, with a useful minimum range for a nearly flat trace. */
function measuredScale(lo: number, hi: number, minimumSpan: number): YScale {
  const span = Math.max(hi - lo, minimumSpan);
  const target = span / 4;
  const magnitude = 10 ** Math.floor(Math.log10(target));
  const steps = [1, 2, 2.5, 5, 10];
  const scaledTarget = target / magnitude;
  const step = steps.reduce((best, next) =>
    Math.abs(next - scaledTarget) < Math.abs(best - scaledTarget) ? next : best,
  ) * magnitude;
  const padding = (span - (hi - lo)) / 2 + span * 0.06;
  const min = Math.max(0, Math.floor((lo - padding) / step) * step);
  const max = Math.max(min + step, Math.ceil((hi + padding) / step) * step);
  return { min, max, ticks: range(min, max, step) };
}

// ------------------------------------------------------------------ readings

/** A channel value for display. Null is "Unavailable". Brake is On or Off, never a number. */
export function formatReading(key: ChannelKey, value: number | boolean | null | undefined): string {
  if (value === null || value === undefined) return UNAVAILABLE;
  if (key === "brake") {
    if (value === true || value === 1) return "On";
    if (value === false || value === 0) return "Off";
    return UNAVAILABLE;
  }
  if (typeof value === "boolean") return UNAVAILABLE;
  // The provider reports whole units; an interpolated value is shown at that same precision.
  switch (key) {
    case "speed_kmh":
      return measurement(value, "km/h", 1);
    case "throttle_pct":
      return measurement(value, "%", 1);
    case "rpm":
      return measurement(value, "rpm", 1);
    case "gear":
    case "drs_code":
      return String(Math.round(value));
  }
}

/** One role's formatted value at an axis value, gap-aware. */
export function readingAt(series: LapSeries | null, at: number, key: ChannelKey, axis: Axis): string {
  if (!series) return UNAVAILABLE;
  const discrete = CHANNEL_BY_KEY[key].discrete;
  return formatReading(key, valueAt(series, at, key, discrete ? "discrete" : "continuous", axis));
}

// ------------------------------------------------------------------ station and time

/**
 * The elapsed time at which a lap passes a reference station, or null where it cannot be
 * supported: no bracketing samples, a position gap or break, samples more than 600 ms apart, or
 * a start/finish wrap. Used only to place cursors; no time difference is ever derived from it.
 */
export function elapsedAtStation(series: LapSeries | null, stationM: number): number | null {
  if (!series || !Number.isFinite(stationM)) return null;
  const position = series.coverage.position ?? [];
  const inside = (t: number) => position.findIndex((iv) => t >= iv[0] && t <= iv[1]);
  const points = series.points;
  for (let i = 0; i < points.length; i++) {
    const a = points[i];
    if (a.station_m === null || a.elapsed_ms === null) continue;
    if (a.station_m === stationM) return inside(a.elapsed_ms) >= 0 ? a.elapsed_ms : null;
    const b = points[i + 1];
    if (!b || b.station_m === null || b.elapsed_ms === null) continue;
    if (!(a.station_m < stationM && stationM < b.station_m)) continue;
    const ia = inside(a.elapsed_ms);
    if (ia < 0 || ia !== inside(b.elapsed_ms)) return null;
    if (b.break_before.includes("position")) return null;
    if (b.elapsed_ms - a.elapsed_ms > MAX_ADJACENCY_MS) return null;
    const f = (stationM - a.station_m) / (b.station_m - a.station_m);
    return a.elapsed_ms + f * (b.elapsed_ms - a.elapsed_ms);
  }
  return null;
}

type Passage = { start: number; end: number; fromMs: number; toMs: number };

/** Invert only supported, forward position segments. A revisited station is ambiguous. */
function passages(series: LapSeries): Passage[] {
  const segments: Passage[] = [];
  const coverage = series.coverage.position ?? [];
  let interval = 0;
  for (let i = 1; i < series.points.length; i++) {
    const a = series.points[i - 1];
    const b = series.points[i];
    if (a.station_m === null || b.station_m === null || a.elapsed_ms === null || b.elapsed_ms === null) continue;
    const from = a.elapsed_ms;
    const to = b.elapsed_ms;
    const start = a.station_m;
    const end = b.station_m;
    if (![from, to, start, end].every(Number.isFinite)) continue;
    if (end <= start || to <= from || to - from > MAX_ADJACENCY_MS || b.break_before.includes("position")) continue;
    while (interval < coverage.length && coverage[interval][1] < to) interval++;
    const supported = coverage[interval];
    if (supported && supported[0] <= from && to <= supported[1]) segments.push({ start, end, fromMs: from, toMs: to });
  }
  segments.sort((a, b) => a.start - b.start);
  const ambiguous = segments.some((sample, index) => {
    const previous = segments[index - 1];
    return previous && (sample.start < previous.end || (sample.start === previous.end && sample.fromMs !== previous.toMs));
  });
  return ambiguous ? [] : segments;
}

function passageTime(passage: Passage, at: number): number {
  return passage.fromMs + (at - passage.start) * (passage.toMs - passage.fromMs) / (passage.end - passage.start);
}

/**
 * Modelled elapsed difference in seconds (A minus B) on the same reference. Compare only
 * the intersections of supported positions from matching position-based methods.
 */
export function lapDeltaTrace(elapsed: Series | null, comparison: Comparison | null, referenceId: string | null): TracePoint[] {
  if (!elapsed || !comparison || !referenceId || elapsed.axis !== "elapsed"
    || elapsed.comparison_id !== comparison.comparison_id || elapsed.reference_id !== referenceId
    || comparison.reference_id !== referenceId || !elapsed.roles.A || !elapsed.roles.B) return [];
  const { alignment } = comparison;
  if ((alignment?.A !== "research" && alignment?.A !== "approximate") || alignment.A !== alignment.B) return [];

  const a = passages(elapsed.roles.A);
  const b = passages(elapsed.roles.B);
  const result: TracePoint[] = [];
  for (let i = 0, j = 0; i < a.length && j < b.length;) {
    const start = Math.max(a[i].start, b[j].start);
    const end = Math.min(a[i].end, b[j].end);
    if (start < end) {
      const value = (at: number) => (passageTime(a[i], at) - passageTime(b[j], at)) / 1000;
      const last = result.at(-1);
      if (!last || last[0] < start) {
        if (last) result.push([(last[0] + start) / 2, null]);
        result.push([start, value(start)]);
      }
      result.push([end, value(end)]);
    }
    if (a[i].end <= b[j].end) i++;
    else j++;
  }
  return result;
}

/** Whether the diagnostic trace has positional support at a station. */
export function deltaSupported(data: TracePoint[], at: number): boolean {
  let low = 0;
  let high = data.length;
  while (low < high) {
    const mid = (low + high) >> 1;
    if (data[mid][0] < at) low = mid + 1;
    else high = mid;
  }
  const next = data[low];
  const previous = data[low - 1];
  return Boolean(next && next[1] !== null && (next[0] === at || (previous && previous[1] !== null)));
}

export function deltaScale(data: TracePoint[]): YScale {
  const max = data.reduce((bound, [, value]) => value === null ? bound : Math.max(bound, Math.abs(value)), 0.05);
  const magnitude = 10 ** Math.floor(Math.log10(max));
  const step = [1, 2, 2.5, 5, 10].find((part) => part * magnitude >= max) ?? 10;
  const bound = step * magnitude;
  return { min: -bound, max: bound, ticks: [-bound, 0, bound] };
}

/** Keep both supported replay markers in view when possible, with useful look-ahead. */
export function followWindow(lines: CursorLine[], extent: number, axis: Axis): [number, number] | null {
  if (!(extent > 0) || lines.length === 0) return null;
  const points = lines.map((line) => line.x);
  const first = Math.min(...points);
  const last = Math.max(...points);
  const span = Math.min(extent, Math.max((last - first) * 1.4, extent * 0.24, axis === "distance" ? 20 : 400));
  const start = Math.min(extent - span, Math.max(0, (first + last) / 2 - span * 0.42));
  return [start, start + span];
}

// ------------------------------------------------------------------ cursors

export type CursorLine = {
  /** Position on the plotted axis. */
  x: number;
  /** The role it belongs to, or null for a cursor both roles share. */
  role: Role | null;
  colour: string;
  dash: "solid" | "dashed";
  /** Draw a porcelain halo beneath it. */
  halo: boolean;
};

export const SHARED_CURSOR = "rgba(245, 241, 235, 0.92)";

export type CursorInput = {
  axis: Axis;
  mode: ClockMode;
  elapsedMs: number;
  stationM: number | null;
  lengthM: number;
  /** The elapsed series of each role, for positions and times. Null until it has loaded. */
  elapsed: Record<Role, LapSeries | null>;
  finishMs?: Record<Role, number | null>;
  styles: Record<Role, RoleStyle | null>;
};

/**
 * Where the replay cursors sit on the plotted axis. In elapsed replay on the distance axis each
 * role has its own cursor at its own supported station; on the time axis both share one. In
 * station inspection the cases swap. A role with no supported position has no cursor.
 */
export function replayCursors(input: CursorInput): CursorLine[] {
  const { axis, mode, elapsed, styles } = input;
  const roleLine = (role: Role, x: number): CursorLine => ({
    x,
    role,
    colour: styles[role]?.colour ?? SHARED_CURSOR,
    dash: styles[role]?.dash ?? "solid",
    halo: styles[role]?.outline ?? false,
  });
  const shared = (x: number): CursorLine => ({ x, role: null, colour: SHARED_CURSOR, dash: "solid", halo: false });

  if (mode === "elapsed") {
    if (axis === "elapsed") return [shared(input.elapsedMs)];
    const out: CursorLine[] = [];
    for (const role of ["A", "B"] as const) {
      const s = elapsed[role];
      if (!s) continue;
      const at = roleStationAt(s, input.elapsedMs, input.lengthM, input.finishMs?.[role]);
      if (at.stationM !== null) out.push(roleLine(role, at.stationM));
    }
    return out;
  }

  const station = input.stationM;
  if (station === null) return [];
  if (axis === "distance") return [shared(station)];
  const out: CursorLine[] = [];
  for (const role of ["A", "B"] as const) {
    const t = elapsedAtStation(elapsed[role], station);
    if (t !== null) out.push(roleLine(role, t));
  }
  return out;
}

/** Pointer inspection lines (from outside the chart): one shared line per supported position. */
export function hoverLines(
  axis: Axis,
  stationM: number | null,
  elapsed: Record<Role, LapSeries | null>,
): number[] {
  if (stationM === null) return [];
  if (axis === "distance") return [stationM];
  const out: number[] = [];
  for (const role of ["A", "B"] as const) {
    const t = elapsedAtStation(elapsed[role], stationM);
    if (t !== null) out.push(t);
  }
  return out;
}

// ------------------------------------------------------------------ zones

/** The metre bands a zone covers on the distance axis (two when it wraps through the line). */
export function zoneBands(zone: Zone | null, lengthM: number): Array<[number, number]> {
  if (!zone || !(lengthM > 0)) return [];
  if (zone.end_m >= zone.start_m) return [[zone.start_m, zone.end_m]];
  return [
    [zone.start_m, lengthM],
    [0, zone.end_m],
  ];
}

/** The zoom window for a zone. A zone that wraps through the line shows the whole lap. */
export function zoneWindow(zone: Zone, lengthM: number): [number, number] {
  return zone.end_m >= zone.start_m ? [zone.start_m, zone.end_m] : [0, lengthM];
}
