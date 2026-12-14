// The ECharts option for the telemetry graphs, as plain data (no echarts import, so it can be
// unit tested and stays out of the first bundle).
//
// One chart instance holds one stacked plot per visible channel on a shared x axis (reference
// metres, or elapsed time). Traces use each role's official timing colour unaltered, with the
// role's dash style, marker shape and porcelain halo. Replay and pointer cursors and the selected
// zone live on one empty "cursor" series per plot, so they can be updated without touching the
// data series.

import type { EChartsCoreOption } from "echarts/core";

import type { ChannelKey, Role } from "./contract";
import { INSTRUMENT_WELL } from "./identity/resolve";
import type { RoleStyle } from "./identity/resolve";
import { CHANNEL_BY_KEY, MARKER_LIMIT, SHARED_CURSOR } from "./telemetry";
import type { Axis, CursorLine, TracePoint, YScale } from "./telemetry";

export const HALO = "rgba(245, 241, 235, 0.85)";
const TEXT = "rgba(245, 241, 235, 0.78)";
const TEXT_STRONG = "rgba(245, 241, 235, 0.92)";
const LINE_STRONG = "rgba(245, 241, 235, 0.34)";
const LINE_FAINT = "rgba(245, 241, 235, 0.09)";
const POINTER = "rgba(245, 241, 235, 0.6)";
const ZONE_FILL = "rgba(245, 241, 235, 0.1)";
const ZONE_EDGE = "rgba(245, 241, 235, 0.42)";

/** Plot geometry in CSS pixels. The host element's height is `totalHeight`. */
export const LAYOUT = {
  left: 54,
  right: 14,
  top: 20,
  gap: 24,
  axis: 26,
  slider: 20,
  bottom: 8,
  unit: 46,
} as const;

export type PlotChannel = {
  key: ChannelKey | "lap_delta";
  /** The label printed above the plot ("Speed km/h"). */
  title: string;
  discrete: boolean;
  scale: YScale;
  traces: Record<Role, TracePoint[]>;
  weight: number;
};

export type PlotInput = {
  axis: Axis;
  channels: PlotChannel[];
  styles: Record<Role, RoleStyle | null>;
  /** The right end of the x axis: lap length in metres, or the longest lap in milliseconds. */
  xMax: number;
  xMin?: number;
  zoomable?: boolean;
  density?: PlotDensity;
  fontFamily: string;
};

export type PlotLayout = { tops: number[]; heights: number[]; total: number };
export type PlotDensity = "standard" | "compact" | "desktop";

const DENSITIES = {
  standard: { top: LAYOUT.top, gap: LAYOUT.gap, unit: LAYOUT.unit, tail: LAYOUT.axis + LAYOUT.slider + LAYOUT.bottom },
  compact: { top: LAYOUT.top, gap: 11, unit: 29, tail: 39 },
  desktop: { top: 13, gap: 5, unit: 22, tail: 29 },
};

/** Pixel rows of the stacked plots. Each plot's height follows its weight. */
export function plotLayout(weights: number[], density: PlotDensity = "standard"): PlotLayout {
  const tops: number[] = [];
  const heights: number[] = [];
  const { top, gap, unit, tail } = DENSITIES[density];
  let y = top;
  weights.forEach((w, i) => {
    const weight = density === "desktop" && w > 1 ? 1 + (w - 1) / 2 : w;
    const h = Math.round(unit * Math.max(weight, 0.6));
    tops.push(y);
    heights.push(h);
    y += h + (i < weights.length - 1 ? gap : 0);
  });
  return { tops, heights, total: y + tail };
}

function axisLabel(axis: Axis, v: number): string {
  if (axis === "distance") return `${Math.round(v)} m`;
  const s = v / 1000;
  return `${Number.isInteger(s) ? s : s.toFixed(1)} s`;
}

function yLabel(key: PlotChannel["key"], v: number): string {
  if (key === "brake") return v === 1 ? "On" : v === 0 ? "Off" : "";
  if (key === "lap_delta") return v === 0 ? "0" : `${v < 0 ? "−" : "+"}${Math.abs(v).toLocaleString("en-GB", { maximumFractionDigits: 2 })}`;
  return String(Math.round(v));
}

function dash(style: RoleStyle | null): "solid" | "dashed" {
  return style?.dash === "dashed" ? "dashed" : "solid";
}

/** The vertical lines of one plot as markLine items: halos first, so every line sits on top. */
export function cursorLineData(lines: CursorLine[], pointer: number[]): unknown[] {
  const item = (x: number, color: string, type: "solid" | "dashed" | "dotted", width: number) => ({
    xAxis: x,
    lineStyle: { color, type, width },
  });
  const out: unknown[] = [];
  for (const l of lines) if (l.halo) out.push(item(l.x, HALO, l.dash, 4));
  for (const l of lines) out.push(item(l.x, l.colour, l.dash, 1.75));
  for (const x of pointer) out.push(item(x, POINTER, "dotted", 1));
  return out;
}

export function cursorSeries(
  index: number,
  lines: CursorLine[],
  pointer: number[],
  bands: Array<[number, number]>,
  zoneLabel: string | null,
): unknown {
  return {
    id: `cursor:${index}`,
    markLine: {
      silent: true,
      animation: false,
      symbol: "none",
      label: { show: false },
      data: cursorLineData(lines, pointer),
    },
    markArea: {
      silent: true,
      animation: false,
      itemStyle: { color: ZONE_FILL, borderColor: ZONE_EDGE, borderWidth: 1 },
      label: { show: index === 0 && zoneLabel !== null, color: TEXT_STRONG, fontSize: 11, position: "insideTopLeft" },
      data: bands.map(([a, b], i) => [
        { name: i === 0 ? (zoneLabel ?? "") : "", xAxis: a },
        { xAxis: b },
      ]),
    },
  };
}

export function buildOption(input: PlotInput): EChartsCoreOption {
  const { axis, channels, styles, xMin = 0, xMax, fontFamily, zoomable = true, density = "standard" } = input;
  const compact = density !== "standard";
  const desktop = density === "desktop";
  const layout = plotLayout(channels.map((c) => c.weight), density);
  const last = channels.length - 1;
  const all = channels.map((_, i) => i);

  const grids = channels.map((_, i) => ({
    left: LAYOUT.left,
    right: LAYOUT.right,
    top: layout.tops[i],
    height: layout.heights[i],
  }));

  const xAxes = channels.map((_, i) => ({
    type: "value" as const,
    gridIndex: i,
    min: xMin,
    max: xMax,
    splitNumber: compact ? 5 : undefined,
    axisLine: { show: true, lineStyle: { color: LINE_STRONG } },
    axisTick: { show: i === last, lineStyle: { color: LINE_STRONG } },
    axisLabel: {
      show: i === last,
      color: TEXT,
      fontSize: compact ? 10 : 11,
      margin: compact ? 4 : 8,
      hideOverlap: true,
      formatter: (v: number) => axisLabel(axis, v),
    },
    splitLine: { show: true, lineStyle: { color: LINE_FAINT } },
    axisPointer: {
      show: true,
      snap: false,
      lineStyle: { color: POINTER, width: 1, type: "solid" as const },
      label: { show: false },
    },
  }));

  const yAxes = channels.map((c, i) => ({
    type: "value" as const,
    gridIndex: i,
    min: c.scale.min,
    max: c.scale.max,
    name: desktop ? "" : c.title,
    nameLocation: "end" as const,
    nameGap: compact ? 3 : 7,
    nameTextStyle: { color: TEXT_STRONG, fontSize: compact ? 10 : 11, align: "left" as const, padding: [0, 0, 0, -(LAYOUT.left - 8)] },
    axisLine: { show: false },
    axisTick: { show: false, customValues: c.scale.ticks },
    axisLabel: {
      color: TEXT,
      fontSize: compact ? 10 : 11,
      margin: compact ? 5 : 8,
      hideOverlap: true,
      customValues: c.scale.ticks,
      formatter: (v: number) => yLabel(c.key, v),
    },
    splitLine: { show: true, lineStyle: { color: LINE_FAINT } },
    axisPointer: { show: false },
  }));

  const series: unknown[] = [];
  channels.forEach((c, i) => {
    if (c.key === "lap_delta") {
      series.push({
        id: c.key,
        type: "line",
        xAxisIndex: i,
        yAxisIndex: i,
        data: c.traces.A,
        connectNulls: false,
        showSymbol: false,
        smooth: false,
        silent: true,
        z: 3,
        lineStyle: { color: SHARED_CURSOR, width: 1.5 },
        markLine: {
          silent: true,
          symbol: "none",
          label: { show: false },
          lineStyle: { color: LINE_STRONG, width: 1, type: "dashed" },
          data: [{ yAxis: 0 }],
        },
      });
    }
    for (const role of ["A", "B"] as const) {
      if (c.key === "lap_delta") continue;
      const style = styles[role];
      const data = c.traces[role];
      if (!style || data.length === 0) continue;
      const base = {
        type: "line" as const,
        xAxisIndex: i,
        yAxisIndex: i,
        data,
        connectNulls: false,
        step: c.discrete ? ("end" as const) : false,
        smooth: false,
        silent: true,
        animation: false,
        sampling: "none" as const,
        clip: true,
        emphasis: { disabled: true },
      };
      const type = dash(style);
      if (style.outline) {
        series.push({
          ...base,
          id: `${c.key}:${role}:halo`,
          z: 2,
          showSymbol: false,
          lineStyle: { color: HALO, width: compact ? 2.8 : 4.5, type },
        });
      }
      series.push({
        ...base,
        id: `${c.key}:${role}`,
        name: `${CHANNEL_BY_KEY[c.key].label} ${role}`,
        z: 3,
        showSymbol: data.length <= MARKER_LIMIT,
        symbol: style.marker === "circle" ? "circle" : "rect",
        symbolSize: compact ? 3.5 : 6,
        lineStyle: { color: style.colour, width: compact ? 1.4 : 2, type },
        itemStyle: {
          color: style.colour,
          borderColor: style.outline ? HALO : INSTRUMENT_WELL,
          borderWidth: style.outline ? 1.25 : 1,
        },
      });
    }
    series.push({
      id: `cursor:${i}`,
      type: "line" as const,
      xAxisIndex: i,
      yAxisIndex: i,
      data: [],
      silent: true,
      animation: false,
      showSymbol: false,
      z: 6,
      markLine: { silent: true, animation: false, symbol: "none", label: { show: false }, data: [] },
      markArea: { silent: true, animation: false, data: [] },
    });
  });

  return {
    animation: false,
    backgroundColor: "transparent",
    textStyle: { fontFamily, color: TEXT },
    grid: grids,
    xAxis: xAxes,
    yAxis: yAxes,
    axisPointer: { link: [{ xAxisIndex: "all" }], snap: false },
    dataZoom: zoomable ? [
      {
        type: "inside",
        xAxisIndex: all,
        filterMode: "none",
        zoomOnMouseWheel: "ctrl",
        moveOnMouseMove: false,
        moveOnMouseWheel: false,
        preventDefaultMouseMove: false,
        minValueSpan: axis === "distance" ? 20 : 400,
      },
      {
        type: "slider",
        xAxisIndex: all,
        filterMode: "none",
        left: LAYOUT.left,
        right: LAYOUT.right,
        bottom: compact ? 4 : LAYOUT.bottom,
        height: desktop ? 10 : compact ? 13 : LAYOUT.slider,
        brushSelect: false,
        showDataShadow: false,
        showDetail: false,
        borderColor: LINE_STRONG,
        backgroundColor: "rgba(245, 241, 235, 0.04)",
        fillerColor: "rgba(245, 241, 235, 0.16)",
        handleSize: "100%",
        handleStyle: { color: SHARED_CURSOR, borderColor: SHARED_CURSOR },
        moveHandleSize: 4,
        moveHandleStyle: { color: "rgba(245, 241, 235, 0.5)" },
        minValueSpan: axis === "distance" ? 20 : 400,
      },
    ] : [],
    series,
  };
}
