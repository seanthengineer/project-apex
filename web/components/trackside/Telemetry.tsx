"use client";

import { Fragment, useCallback, useEffect, useId, useMemo, useRef, useState, useSyncExternalStore } from "react";

import type { ClockSnapshot } from "@/lib/trackside/clock";
import type { ChannelKey, LapSeries, Role, Series, Zone } from "@/lib/trackside/contract";
import { UNAVAILABLE, lapTime } from "@/lib/trackside/format";
import { lapFinished, roleStationAt } from "@/lib/trackside/geometry";
import type { RoleStyle } from "@/lib/trackside/identity/resolve";
import { useTrackside } from "@/lib/trackside/store";
import {
  CHANNELS,
  CHANNEL_BY_KEY,
  channelState,
  deltaScale,
  deltaSupported,
  finiteValues,
  followWindow,
  hoverLines,
  lapDeltaTrace,
  readingAt,
  replayCursors,
  traceData,
  yScale,
  zoneBands,
  zoneWindow,
} from "@/lib/trackside/telemetry";
import type { Axis } from "@/lib/trackside/telemetry";
import { LAYOUT, buildOption, cursorSeries, plotLayout } from "@/lib/trackside/telemetryChart";
import type { PlotChannel } from "@/lib/trackside/telemetryChart";

import { ChannelToggles } from "./ChannelToggles";
import type { ECharts } from "./echarts";
import { usePair } from "./pair";
import { PaneState } from "./PaneState";
import { RoleKey } from "./RoleKey";
import styles from "./Telemetry.module.css";
import { useClock, useClockSubscription, useTracksideStore } from "./TracksideContext";

const ROLES: Role[] = ["A", "B"];
const desktopQuery = "(min-width: 80rem) and (pointer: fine)";

function subscribeDesktop(onChange: () => void): () => void {
  const query = window.matchMedia(desktopQuery);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

const isDesktop = () => window.matchMedia(desktopQuery).matches;
const serverDesktop = () => false;

type Window = { axis: Axis; start: number; end: number };
const TABS = ["Telemetry", "Lap Delta"] as const;
type Tab = (typeof TABS)[number];
type View = "full" | "follow" | "manual";

type Live = {
  axis: Axis;
  xMax: number;
  lengthM: number;
  tops: number[];
  heights: number[];
  elapsed: Record<Role, LapSeries | null>;
  finishMs: Record<Role, number | null>;
};

/** An elapsed time for the cursor: `12.400 s` under a minute, `1:11.525` above. */
function elapsedText(ms: number): string {
  const text = lapTime(ms);
  return ms < 60_000 ? `${text} s` : text;
}

function maxElapsed(...series: Array<Series | null>): number {
  let max = 0;
  for (const s of series) {
    for (const role of ROLES) {
      for (const p of s?.roles[role]?.points ?? []) if (p.elapsed_ms !== null && p.elapsed_ms > max) max = p.elapsed_ms;
    }
  }
  return max;
}

function maxStation(series: Series): number {
  let max = 0;
  for (const role of ROLES) {
    for (const p of series.roles[role]?.points ?? []) if (p.station_m !== null && p.station_m > max) max = p.station_m;
  }
  return max;
}

/** What the test seam returns: the parts of the live chart option a test needs to check. */
type ChartSummary = {
  axis: Axis;
  grids: number;
  series: Array<{
    id: string;
    step: unknown;
    connectNulls: unknown;
    lineType: unknown;
    colour: unknown;
    symbol: unknown;
    data: Array<[number, number | null]>;
  }>;
  zoom: { start: number; end: number; startValue: number | null; endValue: number | null } | null;
  zoneBands: number;
  /** x positions of the replay cursors on the first plot (halos excluded). */
  cursorX: number[];
};

function summarise(chart: ECharts, axis: Axis): ChartSummary {
  const option = chart.getOption() as {
    series?: Array<Record<string, unknown>>;
    grid?: unknown[];
    dataZoom?: Array<Record<string, unknown>>;
  };
  const num = (v: unknown) => (typeof v === "number" ? v : null);
  const series = (option.series ?? []).filter((s) => !String(s.id).startsWith("cursor:"));
  const first = (option.series ?? []).find((s) => s.id === "cursor:0");
  const area = first?.markArea as { data?: unknown[] } | undefined;
  const lines = ((first?.markLine as { data?: Array<{ xAxis?: number; lineStyle?: { width?: number } }> } | undefined)?.data ?? []);
  const zoom = option.dataZoom?.[0];
  return {
    axis,
    grids: option.grid?.length ?? 0,
    series: series.map((s) => {
      const lineStyle = (s.lineStyle ?? {}) as { type?: unknown; color?: unknown };
      return {
        id: String(s.id),
        step: s.step,
        connectNulls: s.connectNulls,
        lineType: lineStyle.type,
        colour: lineStyle.color,
        symbol: s.symbol,
        data: (s.data ?? []) as Array<[number, number | null]>,
      };
    }),
    zoom: zoom
      ? { start: num(zoom.start) ?? 0, end: num(zoom.end) ?? 100, startValue: num(zoom.startValue), endValue: num(zoom.endValue) }
      : null,
    zoneBands: area?.data?.length ?? 0,
    cursorX: lines.filter((l) => (l.lineStyle?.width ?? 0) < 3 && typeof l.xAxis === "number").map((l) => l.xAxis as number),
  };
}

type Reading = { kind: "station" | "elapsed"; at: number };

type BodyProps = {
  source: Series;
  distance: Series | null;
  elapsed: Series | null;
  onAxis: (axis: Axis) => void;
  chosen: ReadonlySet<ChannelKey>;
  onToggle: (key: ChannelKey) => void;
};

function TelemetryBody({ source, distance, elapsed, onAxis, chosen, onToggle }: BodyProps) {
  const store = useTracksideStore();
  const clock = useClock();
  const pair = usePair(store);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const reference = useTrackside(store, (s) => s.reference.data);
  const comparison = useTrackside(store, (s) => s.comparison.data);
  const duration = comparison?.elapsed_end_ms ?? null;
  const tableId = useId();
  const [tab, setTab] = useState<Tab>("Telemetry");
  const isDelta = tab === "Lap Delta";
  const desktop = useSyncExternalStore(subscribeDesktop, isDesktop, serverDesktop);
  const density = desktop && !isDelta ? "desktop" : "compact";
  const [view, setView] = useState<View>("full");
  const viewRef = useRef<View>("full");
  const windowRef = useRef<Window | null>(null);
  const changeView = useCallback((next: View) => {
    if (viewRef.current === next) return;
    viewRef.current = next;
    setView(next);
  }, []);
  const recordWindow = useCallback((axis: Axis, start: number, end: number, extent: number) => {
    const full = start <= extent * 0.0001 && end >= extent * 0.9999;
    changeView(full ? "full" : "manual");
    windowRef.current = { axis, start, end };
    if (axis === "distance") {
      store.setInspection(full ? null : [Math.round(start * 10) / 10, Math.round(end * 10) / 10]);
    }
  }, [changeView, store]);

  const styleA = pair.A?.style ?? null;
  const styleB = pair.B?.style ?? null;
  const codeA = pair.A?.driver.code ?? "A";
  const codeB = pair.B?.driver.code ?? "B";
  const codes = useMemo<Record<Role, string>>(() => ({ A: codeA, B: codeB }), [codeA, codeB]);
  const styleOf = useMemo<Record<Role, RoleStyle | null>>(() => ({ A: styleA, B: styleB }), [styleA, styleB]);

  const effectiveAxis = isDelta ? "distance" : source.axis;
  const lengthM = reference?.length_m ?? maxStation(distance ?? source);
  const xMax = effectiveAxis === "distance" ? lengthM : (duration ?? maxElapsed(source));
  const finishA = pair.A?.duration?.value_ms ?? null;
  const finishB = pair.B?.duration?.value_ms ?? null;
  const finishMs = useMemo(() => ({ A: finishA, B: finishB }), [finishA, finishB]);
  const elapsedRoles = useMemo<Record<Role, LapSeries | null>>(
    () => ({ A: elapsed?.roles.A ?? null, B: elapsed?.roles.B ?? null }),
    [elapsed],
  );

  const zone = useMemo<Zone | null>(
    () => (zoneId !== null ? (reference?.zones.find((z) => z.zone_id === zoneId) ?? null) : null),
    [reference, zoneId],
  );

  // ----- channels

  const toggles = useMemo(
    () => CHANNELS.map((spec) => ({ spec, state: channelState(source.channels.find((c) => c.key === spec.key)) })),
    [source],
  );
  const visible = useMemo(
    () => toggles.filter((t) => t.state.enabled && chosen.has(t.spec.key)).map((t) => t.spec),
    [toggles, chosen],
  );

  const referenceId = reference?.reference_id ?? null;
  const deltaTrace = useMemo(() => lapDeltaTrace(elapsed, comparison, referenceId), [elapsed, comparison, referenceId]);
  const plotChannels = useMemo<PlotChannel[]>(() => {
    if (isDelta) {
      return [{
        key: "lap_delta",
        title: "Modelled lap delta (s)",
        discrete: false,
        scale: deltaScale(deltaTrace),
        traces: { A: deltaTrace, B: [] },
        weight: 3.8,
      }];
    }
    return visible.map((spec) => {
      const traces = {
        A: traceData(source.roles.A, spec.key, effectiveAxis),
        B: traceData(source.roles.B, spec.key, effectiveAxis),
      };
      const values = [...finiteValues(traces.A), ...finiteValues(traces.B)];
      const unit = spec.key === "brake" ? "On/Off" : spec.unit;
      return {
        key: spec.key,
        title: unit ? `${spec.label} ${unit}` : spec.label,
        discrete: spec.discrete,
        scale: yScale(spec.key, values),
        traces,
        weight: spec.weight,
      };
    });
  }, [visible, source, effectiveAxis, isDelta, deltaTrace]);
  const hasData = xMax > 0 && plotChannels.some((c) => c.traces.A.length > 0 || c.traces.B.length > 0);
  const layout = useMemo(() => plotLayout(plotChannels.map((c) => c.weight), density), [plotChannels, density]);
  const chartHeight = plotChannels.length > 0 ? layout.total : 0;

  // ----- the chart instance

  const [chart, setChart] = useState<ECharts | null>(null);
  const [chartError, setChartError] = useState(false);
  const [retry, setRetry] = useState(0);
  const hostRef = useRef<HTMLDivElement>(null);
  const rootRef = useRef<HTMLDivElement>(null);
  const hoverRef = useRef<HTMLDivElement>(null);
  const sliderRef = useRef<HTMLInputElement>(null);
  const fontRef = useRef("system-ui, sans-serif");
  const insideRef = useRef(false);
  const pointerTimeRef = useRef<number | null>(null);
  const lastCursorKey = useRef("");
  const appliedOption = useRef<ECharts | null>(null);
  const previousZone = useRef<number | null>(null);
  const liveRef = useRef<Live | null>(null);
  const paintRef = useRef<(snap: ClockSnapshot) => void>(() => {});
  const hasChart = chartHeight > 0 && hasData;

  useEffect(() => {
    liveRef.current = { axis: effectiveAxis, xMax, lengthM, tops: layout.tops, heights: layout.heights, elapsed: elapsedRoles, finishMs };
  });

  useEffect(() => {
    const node = hostRef.current;
    if (!hasChart || !node) return;
    let cancelled = false;
    let instance: ECharts | null = null;
    let observer: ResizeObserver | null = null;
    let onInspect: ((event: Event) => void) | null = null;

    const initialize = (echarts: (typeof import("./echarts"))["echarts"]) => {
      fontRef.current = getComputedStyle(node).getPropertyValue("--font-din").trim() || fontRef.current;
      const created = echarts.init(node, null, { renderer: "canvas" });
      instance = created;
      // The animation loop sleeps almost at once when nothing is changing: no idle frames.
      const zr = created.getZr();
      zr.setSleepAfterStill(1);

      const locate = (event: { offsetX: number; offsetY: number }): number | null => {
        const live = liveRef.current;
        if (!live || live.tops.length === 0) return null;
        const top = live.tops[0];
        const bottom = live.tops[live.tops.length - 1] + live.heights[live.heights.length - 1];
        const width = node.clientWidth;
        if (event.offsetX < LAYOUT.left || event.offsetX > width - LAYOUT.right) return null;
        if (event.offsetY < top || event.offsetY > bottom) return null;
        const value = created.convertFromPixel({ xAxisIndex: 0 }, event.offsetX);
        const x = Array.isArray(value) ? value[0] : value;
        return typeof x === "number" && Number.isFinite(x) ? Math.min(Math.max(x, 0), live.xMax) : null;
      };

      const stationFor = (timeMs: number): number | null => {
        const live = liveRef.current;
        if (!live) return null;
        for (const role of ROLES) {
          const s = live.elapsed[role];
          const at = roleStationAt(s, timeMs, live.lengthM, live.finishMs[role]).stationM;
          if (at !== null) return at;
        }
        return null;
      };

      let dragging = false;
      const leave = () => {
        dragging = false;
        insideRef.current = false;
        pointerTimeRef.current = null;
        clock.hover(null);
        paintRef.current(clock.getSnapshot());
      };
      const scrub = (x: number) => {
        if (viewRef.current === "follow") changeView("manual");
        if (liveRef.current?.axis === "elapsed") {
          clock.pause();
          clock.seekElapsed(x);
        } else {
          clock.scrubDistance(x);
        }
      };
      const hover = (x: number) => {
        insideRef.current = true;
        if (liveRef.current?.axis === "elapsed") {
          pointerTimeRef.current = x;
          clock.hover(stationFor(x));
          paintRef.current(clock.getSnapshot());
        } else {
          pointerTimeRef.current = null;
          clock.hover(x);
        }
      };

      zr.on("mousemove", (event) => {
        const x = locate(event);
        if (x === null) {
          if (insideRef.current) leave();
          return;
        }
        if (dragging) scrub(x);
        hover(x);
      });
      zr.on("mousedown", (event) => {
        const raw = event.event as MouseEvent;
        if (typeof raw.button === "number" && raw.button !== 0) return;
        const x = locate(event);
        if (x === null) return;
        dragging = true;
        scrub(x);
        hover(x);
      });
      zr.on("mouseup", (event) => {
        dragging = false;
        // A finger has no resting position: stop inspecting when it lifts.
        if ("changedTouches" in (event.event as object)) leave();
      });
      zr.on("globalout", leave);

      created.on("datazoom", (params: unknown) => {
        const live = liveRef.current;
        if (!live) return;
        type ZoomRange = { start?: number; end?: number; startValue?: number; endValue?: number };
        const p = params as ZoomRange & { batch?: ZoomRange[] };
        const b = p.batch?.[0] ?? p;
        const start = b.startValue ?? (typeof b.start === "number" ? b.start / 100 * live.xMax : null);
        const end = b.endValue ?? (typeof b.end === "number" ? b.end / 100 * live.xMax : null);
        if (start !== null && end !== null) recordWindow(live.axis, start, end, live.xMax);
      });

      onInspect = (event: Event) => {
        const detail = (event as CustomEvent<{ resolve: (value: ChartSummary) => void }>).detail;
        detail.resolve(summarise(created, liveRef.current?.axis ?? "distance"));
      };
      node.addEventListener("trackside:chart-inspect", onInspect);

      setChart(created);
    };

    const reportError = () => {
      observer?.disconnect();
      if (!cancelled) setChartError(true);
    };
    void import("./echarts").then(({ echarts }) => {
      if (cancelled) return;
      let seen = "";
      const measure = () => {
        const width = node.clientWidth;
        const height = node.clientHeight;
        if (!width || !height) return;
        const size = `${width}x${height}`;
        if (size === seen) return;
        seen = size;
        try {
          if (instance) instance.resize();
          else initialize(echarts);
        } catch {
          reportError();
        }
      };
      observer = new ResizeObserver(measure);
      observer.observe(node);
      measure();
    }).catch(reportError);

    return () => {
      cancelled = true;
      observer?.disconnect();
      if (onInspect) node.removeEventListener("trackside:chart-inspect", onInspect);
      if (instance) {
        instance.dispose();
        setChart((active) => active === instance ? null : active);
      }
      appliedOption.current = null;
    };
  }, [hasChart, chartError, changeView, clock, recordWindow, retry]);

  // Apply the data: a full replace, then put the zoom window back where the person had it.
  useEffect(() => {
    if (!chart || chart.isDisposed() || !hasChart || chartError) return;
    appliedOption.current = null;
    try {
      chart.setOption(
        buildOption({ axis: effectiveAxis, channels: plotChannels, styles: styleOf, xMax, fontFamily: fontRef.current, density }),
        { notMerge: true },
      );
    } catch {
      // Keep the failed chart out of clock updates while React replaces its host.
      queueMicrotask(() => {
        if (!chart.isDisposed() && !appliedOption.current) setChartError(true);
      });
      return;
    }
    appliedOption.current = chart;
    lastCursorKey.current = "";
    const saved = windowRef.current;
    if (saved && saved.axis === effectiveAxis && (saved.start > 0 || saved.end < xMax)) {
      chart.dispatchAction({ type: "dataZoom", startValue: saved.start, endValue: saved.end }, { silent: true });
    }
  }, [chart, chartError, hasChart, plotChannels, styleOf, xMax, effectiveAxis, density]);

  // The selected zone sets the zoom window on the distance axis.
  useEffect(() => {
    if (!zone) {
      previousZone.current = null;
      return;
    }
    if (!chart || chart.isDisposed() || appliedOption.current !== chart || chartError || effectiveAxis !== "distance" || lengthM <= 0) return;
    if (previousZone.current === zone.zone_id) return;
    previousZone.current = zone.zone_id;
    const [start, end] = zoneWindow(zone, lengthM);
    // Selection is deliberate inspection. ECharts only describes some zooms as percentages.
    chart.dispatchAction({ type: "dataZoom", startValue: start, endValue: end });
  }, [chart, chartError, zone, effectiveAxis, lengthM]);

  // ----- cursors and the readout, painted outside React on every clock notification

  const paint = useCallback(
    (snap: ClockSnapshot) => {
      const root = rootRef.current;
      const activeChart = chart && !chart.isDisposed() && appliedOption.current === chart ? chart : null;
      const gridCount = layout.tops.length;
      const lines = replayCursors({
        axis: effectiveAxis,
        mode: snap.mode,
        elapsedMs: snap.elapsedMs,
        stationM: snap.stationM,
        lengthM,
        elapsed: elapsedRoles,
        finishMs,
        styles: styleOf,
      });
      if (activeChart && gridCount > 0 && viewRef.current === "follow") {
        const next = followWindow(lines, xMax, effectiveAxis);
        const old = windowRef.current;
        const needsWindow = !old || old.axis !== effectiveAxis || Math.abs((old.end - old.start) - (next ? next[1] - next[0] : 0)) > xMax / 100;
        if (next && (needsWindow || (old && snap.playing && Math.abs(next[0] - old.start) > xMax / 150))) {
          windowRef.current = { axis: effectiveAxis, start: next[0], end: next[1] };
          activeChart.dispatchAction({ type: "dataZoom", startValue: next[0], endValue: next[1] }, { silent: true });
        }
      }
      const pointerTime = pointerTimeRef.current;
      const reading: Reading =
        pointerTime !== null
          ? { kind: "elapsed", at: pointerTime }
          : snap.hoverM !== null
            ? { kind: "station", at: snap.hoverM }
            : snap.mode === "distance" && snap.stationM !== null
              ? { kind: "station", at: snap.stationM }
              : { kind: "elapsed", at: snap.elapsedMs };

      if (root) {
        const readAxis: Axis = reading.kind === "station" ? "distance" : "elapsed";
        for (const cell of root.querySelectorAll<HTMLElement>("[data-cell]")) {
          const [key, role] = (cell.dataset.cell ?? "").split(":") as [ChannelKey, Role];
          const series = reading.kind === "station" ? distance?.roles[role] : elapsed?.roles[role];
          const finished = reading.kind === "elapsed" && lapFinished(reading.at, finishMs[role]);
          const value = series ? readingAt(series, reading.at, key, readAxis) : UNAVAILABLE;
          const text = finished ? "Finished" : value === UNAVAILABLE ? "–" : value;
          if (cell.textContent !== text) {
            cell.textContent = text;
            if (cell.tagName === "TD") {
              if (text === "–") cell.setAttribute("aria-label", UNAVAILABLE);
              else cell.removeAttribute("aria-label");
            }
          }
        }
        const position = reading.kind === "station" ? `${Math.round(reading.at)} m` : elapsedText(reading.at);
        for (const node of root.querySelectorAll<HTMLElement>("[data-position]")) {
          if (node.textContent !== position) node.textContent = position;
        }
        if (isDelta) {
          const station = reading.kind === "station" ? reading.at : lines[0]?.x;
          // Pointwise time resolution has no matching backend evidence.
          const value = station !== undefined && deltaSupported(deltaTrace, station) ? "Unresolved" : "–";
          for (const node of root.querySelectorAll<HTMLElement>("[data-delta-reading]")) {
            if (node.textContent !== value) node.textContent = value;
          }
        }
        const slider = sliderRef.current;
        if (slider) {
          let value: number;
          let text: string;
          if (effectiveAxis === "distance") {
            let station = reading.kind === "station" ? reading.at : null;
            if (station === null) {
              for (const role of ROLES) {
                const s = elapsedRoles[role];
                const at = roleStationAt(s, snap.elapsedMs, lengthM, finishMs[role]).stationM;
                if (at !== null) {
                  station = at;
                  break;
                }
              }
            }
            value = station ?? 0;
            text = `${Math.round(value)} m`;
          } else {
            value = reading.kind === "elapsed" ? reading.at : snap.elapsedMs;
            text = elapsedText(value);
          }
          const rounded = String(Math.round(value));
          if (slider.value !== rounded) slider.value = rounded;
          if (slider.getAttribute("aria-valuetext") !== text) slider.setAttribute("aria-valuetext", text);
        }
      }

      // A pointer inside another pane (the map) is echoed as a plain overlay line, so hovering
      // elsewhere never redraws the canvas.
      const line = hoverRef.current;
      if (line) {
        const echo = !insideRef.current ? hoverLines(effectiveAxis, snap.hoverM, elapsedRoles)[0] : undefined;
        const width = hostRef.current?.clientWidth ?? 0;
        const px = activeChart && echo !== undefined ? activeChart.convertToPixel({ xAxisIndex: 0 }, echo) : null;
        const x = typeof px === "number" ? px : Array.isArray(px) ? px[0] : null;
        if (x !== null && Number.isFinite(x) && x >= LAYOUT.left && x <= width - LAYOUT.right) {
          line.style.transform = `translateX(${x.toFixed(1)}px)`;
          line.style.visibility = "visible";
        } else {
          line.style.visibility = "hidden";
        }
      }

      if (!activeChart || gridCount === 0) return;
      const bands = effectiveAxis === "distance" ? zoneBands(zone, lengthM) : [];
      const key = JSON.stringify([
        gridCount,
        lines.map((l) => [Math.round(l.x * 10) / 10, l.role]),
        bands,
        zone?.label ?? null,
      ]);
      if (key === lastCursorKey.current) return;
      lastCursorKey.current = key;
      const series = [];
      for (let i = 0; i < gridCount; i++) series.push(cursorSeries(i, lines, [], bands, zone?.label ?? null));
      activeChart.setOption({ series });
    },
    [chart, layout, effectiveAxis, xMax, distance, elapsed, elapsedRoles, lengthM, finishMs, styleOf, zone, isDelta, deltaTrace],
  );

  useEffect(() => {
    paintRef.current = paint;
  }, [paint]);
  useClockSubscription(paint);

  // ----- zoom controls (the pointer path has the slider; these are the keyboard path)

  const currentWindow = (): [number, number] => {
    const w = windowRef.current;
    return w && w.axis === effectiveAxis ? [w.start, w.end] : [0, xMax];
  };
  const zoomTo = (start: number, end: number) => {
    if (!chart || chart.isDisposed() || appliedOption.current !== chart) return;
    const s = Math.max(0, start);
    const e = Math.min(xMax, end);
    recordWindow(effectiveAxis, s, e, xMax);
    chart.dispatchAction({ type: "dataZoom", startValue: s, endValue: e }, { silent: true });
  };
  const zoomBy = (factor: number) => {
    const [s, e] = currentWindow();
    const mid = (s + e) / 2;
    const half = ((e - s) / 2) * factor;
    const minSpan = effectiveAxis === "distance" ? 20 : 400;
    const span = Math.min(Math.max(half * 2, minSpan), xMax);
    let start = mid - span / 2;
    let end = mid + span / 2;
    if (start < 0) [start, end] = [0, span];
    if (end > xMax) [start, end] = [xMax - span, xMax];
    zoomTo(start, end);
  };
  const resetZoom = () => {
    changeView("full");
    zoomTo(0, xMax);
    if (effectiveAxis === "distance") store.setInspection(null);
  };
  const startFollow = () => {
    windowRef.current = null;
    changeView("follow");
    store.setInspection(null);
    paintRef.current(clock.getSnapshot());
  };

  const onInspect = (value: number) => {
    if (viewRef.current === "follow") changeView("manual");
    if (effectiveAxis === "distance") clock.scrubDistance(value);
    else {
      clock.pause();
      clock.seekElapsed(value);
    }
  };

  // ----- markup

  const names = visible.map((v) => v.label.toLowerCase());
  const approximateDistance = distance && Object.values(comparison?.alignment ?? {}).some((method) => method === "approximate" || method === "speed_scaled");
  const nameList =
    names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : (names[0] ?? "no channels");
  const summary = isDelta
    ? `Estimated lap delta in seconds for ${codeA} minus ${codeB}.`
    : `Telemetry graph of ${nameList} against ${
    effectiveAxis === "distance" ? "lap distance in metres" : "elapsed time in seconds"
  } for ${codeA} (role A) and ${codeB} (role B). The values at the cursor are in the table that follows.`;
  const plotReady = hasChart && !chartError;
  const activeTabId = `${tableId}-tab-${isDelta ? 1 : 0}`;

  return (
    <div className={styles.root} ref={rootRef} data-testid="telemetry">
      <div className={styles.controls}>
        <div className={styles.group} role="tablist" aria-label="Telemetry view">
          {TABS.map((name, index) => (
            <button
              key={name}
              type="button"
              role="tab"
              className={styles.button}
              aria-selected={tab === name}
              aria-controls={`${tableId}-plot`}
              id={`${tableId}-tab-${index}`}
              tabIndex={tab === name ? 0 : -1}
              onClick={() => setTab(name)}
              onKeyDown={(event) => {
                const key = event.key;
                if (key !== "ArrowLeft" && key !== "ArrowRight" && key !== "Home" && key !== "End") return;
                event.preventDefault();
                const next = key === "Home" ? 0 : key === "End" ? TABS.length - 1 : 1 - index;
                setTab(TABS[next]);
                document.getElementById(`${tableId}-tab-${next}`)?.focus();
              }}
            >
              {name}
            </button>
          ))}
        </div>
        <div className={styles.tools}>
          {!isDelta && <div className={styles.group} role="group" aria-label="Horizontal axis">
            <button
              type="button"
              className={styles.button}
              aria-pressed={effectiveAxis === "distance"}
              aria-disabled={distance ? undefined : true}
              data-testid="telemetry-axis-distance"
              onClick={() => {
                if (distance) onAxis("distance");
              }}
            >
              Distance
              {approximateDistance && <span role="img" aria-label="Approximate"> ≈</span>}
            </button>
            <button
              type="button"
              className={styles.button}
              aria-pressed={effectiveAxis === "elapsed"}
              aria-disabled={elapsed ? undefined : true}
              data-testid="telemetry-axis-time"
              onClick={() => {
                if (elapsed) onAxis("elapsed");
              }}
            >
              Time
            </button>
          </div>}
          <div className={styles.group} role="group" aria-label="Graph framing">
            <button type="button" className={styles.button} aria-pressed={view === "full"} disabled={!plotReady} onClick={resetZoom}>
              Full Lap
            </button>
            <button type="button" className={styles.button} aria-pressed={view === "follow"} disabled={!plotReady} onClick={startFollow}>
              Auto Follow
            </button>
          </div>
          <div className={styles.group} role="group" aria-label="Zoom">
            <button type="button" className={styles.button} aria-label="Zoom in" title="Zoom in" onClick={() => zoomBy(0.5)} disabled={!plotReady}>
              +
            </button>
            <button type="button" className={styles.button} aria-label="Zoom out" title="Zoom out" onClick={() => zoomBy(2)} disabled={!plotReady}>
              &minus;
            </button>
            <button
              type="button"
              className={styles.button}
              aria-label="Reset zoom"
              title="Reset zoom"
              onClick={resetZoom}
              disabled={!plotReady}
              data-testid="telemetry-zoom-reset"
            >
              Reset
            </button>
          </div>
        </div>
      </div>

      <div role="tabpanel" className={styles.panel} id={`${tableId}-plot`} aria-labelledby={activeTabId}>
        <div className={styles.plot} data-delta={isDelta}>
          {!isDelta && <ChannelToggles channels={toggles} selected={chosen} codes={codes} onToggle={onToggle} />}
          {plotReady ? (
            <div className={styles.well}>
              <div
                ref={hostRef}
                className={styles.chart}
                style={{ height: `${chartHeight}px` }}
                role="img"
                aria-label={summary}
                data-testid="telemetry-chart"
                data-ready={chart ? "true" : "false"}
                data-axis={effectiveAxis}
              />
              <div
                ref={hoverRef}
                className={styles.hover}
                aria-hidden="true"
                data-testid="telemetry-hover-line"
                style={{ top: `${layout.tops[0]}px`, height: `${layout.tops[layout.tops.length - 1] + layout.heights[layout.heights.length - 1] - layout.tops[0]}px`, visibility: "hidden" }}
              />
            </div>
          ) : (
            <div className={styles.well} data-empty="true">
              <p className={styles.empty} data-testid="telemetry-empty">
                {chartError
                  ? "The graph could not be drawn."
                  : isDelta
                    ? "Lap delta is unavailable for these laps."
                    : plotChannels.length === 0 ? "Choose at least one channel to draw." : "No readings are available for these channels."}
              </p>
              {chartError && (
                <button type="button" className={`${styles.button} ${styles.retry}`} onClick={() => { setChartError(false); setRetry((value) => value + 1); }}>
                  Retry graph
                </button>
              )}
            </div>
          )}
        </div>

        <div className={styles.readoutRow}>
          {isDelta ? (
            <div className={styles.deltaReadout}>
              <span className={styles.cellLabel}>Estimated {codeA} − {codeB}</span>
              <span className={styles.number} data-delta-reading>–</span>
            </div>
          ) : <div className={styles.readout} aria-hidden="true" data-testid="telemetry-readout">
            <span className={styles.corner} />
            {ROLES.map((role) => (
              <span className={styles.who} key={role} data-testid={`telemetry-key-${role}`}>
                <RoleKey style={styleOf[role]} />
                <span className={styles.code}>{codes[role]}</span>
                <span className={styles.roleName}>Role {role}</span>
              </span>
            ))}
            {visible.map((spec) => (
              <Fragment key={spec.key}>
                <span className={styles.cellLabel}>{spec.label}</span>
                {ROLES.map((role) => (
                  <span
                    className={styles.number}
                    key={role}
                    data-cell={`${spec.key}:${role}`}
                    data-testid={`readout-${spec.key}-${role}`}
                  >
                    –
                  </span>
                ))}
              </Fragment>
            ))}
          </div>}
          <label className={styles.inspect}>
            <span className={styles.inspectHead}>
              <span className={styles.cellLabel}>Inspect</span>
              <span className={styles.position} data-position data-testid="telemetry-position" />
            </span>
            <input
              ref={sliderRef}
              className={styles.slider}
              type="range"
              min={0}
              max={Math.max(1, Math.round(xMax))}
              step={1}
              defaultValue={0}
              disabled={!plotReady}
              data-testid="telemetry-inspect"
              aria-label={effectiveAxis === "distance" ? "Inspect distance along the lap" : "Inspect elapsed time"}
              onInput={(event) => onInspect(Number(event.currentTarget.value))}
            />
          </label>
        </div>

        {!isDelta && <table className="visually-hidden" aria-labelledby={tableId} data-testid="telemetry-table">
          <caption id={tableId}>
            Telemetry values at the cursor, <span data-position />
          </caption>
          <thead>
            <tr>
              <th scope="col">Channel</th>
              <th scope="col">
                {codeA} (role A)
              </th>
              <th scope="col">
                {codeB} (role B)
              </th>
            </tr>
          </thead>
          <tbody>
            {visible.map((spec) => (
              <tr key={spec.key}>
                <th scope="row">{spec.key === "brake" ? "Brake status" : CHANNEL_BY_KEY[spec.key].label}{spec.unit ? ` (${spec.unit})` : ""}</th>
                {ROLES.map((role) => (
                  <td key={role} data-cell={`${spec.key}:${role}`} aria-label={UNAVAILABLE}>
                    –
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>}
      </div>
    </div>
  );
}

/** The telemetry slot: stacked graphs for the pair's channels, with their toggles and readout. */
export function Telemetry() {
  const store = useTracksideStore();
  const distance = useTrackside(store, (s) => s.distance);
  const elapsed = useTrackside(store, (s) => s.elapsed);
  const [axis, setAxis] = useState<Axis>("distance");
  const [chosen, setChosen] = useState<ReadonlySet<ChannelKey>>(
    () => new Set(CHANNELS.filter((c) => c.defaultOn).map((c) => c.key)),
  );

  // Start fetching the charting code now, so it is usually in before the first series arrives.
  useEffect(() => {
    void import("./echarts").catch(() => {});
  }, []);

  const onToggle = useCallback((key: ChannelKey) => {
    setChosen((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }, []);

  const distanceData = distance.data;
  const elapsedData = elapsed.data && (!distanceData || elapsed.data.comparison_id === distanceData.comparison_id)
    ? elapsed.data : null;
  const source = (axis === "elapsed" ? elapsedData ?? distanceData : distanceData ?? elapsedData);
  const fallbackAxis = distance.status === "unavailable" && elapsed.status !== "unavailable" ? "elapsed" : "distance";

  if (!source) return (
    <PaneState
      pane={fallbackAxis === "elapsed" ? elapsed : distance}
      title="Telemetry"
      idleText="Speed, throttle, brake status and gear appear when a battle or two laps are chosen."
      readyText="The telemetry traces are loaded."
      variant="well"
      onRetry={() => void store.retry(fallbackAxis)}
    />
  );

  return (
    <TelemetryBody
      key={source.comparison_id}
      source={source}
      distance={distanceData}
      elapsed={elapsedData}
      onAxis={setAxis}
      chosen={chosen}
      onToggle={onToggle}
    />
  );
}
