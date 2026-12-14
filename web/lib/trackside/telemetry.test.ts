import { describe, expect, it } from "vitest";

import type { ChannelInfo, Comparison, LapSeries, Series, Zone } from "./contract";
import type { RoleStyle } from "./identity/resolve";
import {
  channelState,
  deltaSupported,
  elapsedAtStation,
  followWindow,
  formatReading,
  hoverLines,
  lapDeltaTrace,
  readingAt,
  replayCursors,
  traceData,
  yScale,
  zoneBands,
  zoneWindow,
} from "./telemetry";
import { buildOption, cursorLineData, plotLayout } from "./telemetryChart";
import type { PlotChannel } from "./telemetryChart";

type Values = LapSeries["points"][number]["values"];

const point = (
  station_m: number | null,
  elapsed_ms: number | null,
  values: Values,
  break_before: LapSeries["points"][number]["break_before"] = [],
) => ({ station_m, elapsed_ms, values, break_before });

const deltaComparison = {
  comparison_id: "pair",
  reference_id: "circuit",
  alignment: { A: "research", B: "research" },
} as Comparison;

const deltaSeries: Series = {
  axis: "elapsed",
  comparison_id: "pair",
  reference_id: "circuit",
  channels: [],
  provenance: {} as Series["provenance"],
  roles: {
    A: {
      lap_id: "a",
      coverage: { position: [[0, 900]] },
      points: [point(0, 0, {}), point(15, 300, {}), point(30, 600, {}), point(45, 900, {})],
    },
    B: {
      lap_id: "b",
      coverage: { position: [[0, 500], [600, 1000]] },
      points: [point(0, 0, {}), point(20, 500, {}), point(30, 600, {}, ["position"]), point(45, 1000, {})],
    },
  },
};

describe("lap delta", () => {
  it("computes A minus B at shared registered positions and leaves a break through unsupported positions", () => {
    const trace = lapDeltaTrace(deltaSeries, deltaComparison, "circuit");
    expect(trace).toEqual([[0, 0], [15, -0.075], [20, -0.1], [25, null], [30, 0], [45, -0.1]]);
    expect(deltaSupported(trace, 40)).toBe(true);
    expect(deltaSupported(trace, 23)).toBe(false);
    expect(deltaSupported(trace, 0)).toBe(true);
    expect(deltaSupported(trace, 50)).toBe(false);
  });

  it("withholds the estimate when pair, reference or registration method differs", () => {
    expect(lapDeltaTrace(deltaSeries, deltaComparison, "other")).toEqual([]);
    expect(lapDeltaTrace(deltaSeries, { ...deltaComparison, comparison_id: "other" }, "circuit")).toEqual([]);
    expect(lapDeltaTrace(deltaSeries, { ...deltaComparison, alignment: { A: "research", B: "speed_scaled" } }, "circuit")).toEqual([]);
    expect(lapDeltaTrace(deltaSeries, { ...deltaComparison, alignment: { A: "speed_scaled", B: "speed_scaled" } }, "circuit")).toEqual([]);
  });
});

describe("follow window", () => {
  const cursor = (x: number) => ({ x, role: null, colour: "white", dash: "solid" as const, halo: false });

  it("clamps to the lap and expands to include a widely separated pair", () => {
    expect(followWindow([cursor(0), cursor(40)], 1000, "distance")).toEqual([0, 240]);
    expect(followWindow([cursor(980), cursor(1000)], 1000, "distance")).toEqual([760, 1000]);
    const expanded = followWindow([cursor(150), cursor(800)], 1000, "distance");
    expect(expanded?.[0]).toBeLessThan(150);
    expect(expanded?.[1]).toBeGreaterThan(800);
    expect(followWindow([], 1000, "distance")).toBeNull();
  });
});

it("fits the default four desktop channels and preserves space for the terminal ruler", () => {
  const layout = plotLayout([2, 1, 0.8, 1], "desktop");
  const bottom = layout.tops[3] + layout.heights[3];
  expect(layout.total).toBeGreaterThanOrEqual(140);
  expect(layout.total).toBeLessThanOrEqual(155);
  expect(layout.total - bottom).toBeGreaterThanOrEqual(25);
  expect(plotLayout([2, 1, 0.8, 1], "compact").total).toBeGreaterThan(layout.total);
});

// Distance series with a break before the sample at 150 m and a null speed at 200 m.
const distance: LapSeries = {
  lap_id: "l",
  coverage: {
    speed_kmh: [[0, 100], [150, 300]],
    brake: [[0, 300]],
    gear: [[0, 300]],
    position: [[0, 300]],
  },
  points: [
    point(0, null, { speed_kmh: 200, brake: true, gear: 4 }),
    point(50, null, { speed_kmh: 210, brake: true, gear: 4 }),
    point(100, null, { speed_kmh: 220, brake: false, gear: 5 }),
    point(150, null, { speed_kmh: 240, brake: false, gear: 5 }, ["speed_kmh"]),
    point(200, null, { speed_kmh: null, brake: false, gear: 5 }),
    point(250, null, { speed_kmh: 260, brake: false, gear: 6 }),
    point(300, null, { speed_kmh: 270, brake: false, gear: 6 }),
  ],
};

describe("traceData", () => {
  it("breaks the line where break_before names the channel, with a null between the samples", () => {
    const data = traceData(distance, "speed_kmh", "distance");
    expect(data.slice(0, 4)).toEqual([
      [0, 200],
      [50, 210],
      [100, 220],
      [125, null],
    ]);
    expect(data[4]).toEqual([150, 240]);
  });

  it("keeps a null sample as a null item, never as zero", () => {
    const data = traceData(distance, "speed_kmh", "distance");
    expect(data).toContainEqual([200, null]);
    expect(data.filter(([, y]) => y === 0)).toHaveLength(0);
    // The line also does not continue across the null: 150 and 250 are not neighbours.
    const i = data.findIndex(([x]) => x === 200);
    expect(data[i - 1]).toEqual([150, 240]);
    expect(data[i + 1]).toEqual([250, 260]);
  });

  it("plots brake as 0 and 1 and leaves gear as integers", () => {
    expect(traceData(distance, "brake", "distance").map(([, y]) => y)).toEqual([1, 1, 0, 0, 0, 0, 0]);
    expect(traceData(distance, "gear", "distance").map(([, y]) => y)).toEqual([4, 4, 5, 5, 5, 6, 6]);
  });

  it("drops a sample outside the channel's coverage and breaks between two coverage intervals", () => {
    const covered: LapSeries = {
      ...distance,
      coverage: { speed_kmh: [[0, 50], [200, 300]] },
    };
    const data = traceData(covered, "speed_kmh", "distance");
    expect(data.map(([x]) => x)).toEqual([0, 50, 100, 150, 200, 250, 300]);
    expect(data.map(([, y]) => y)).toEqual([200, 210, null, null, null, 260, 270]);
  });

  it("breaks the elapsed axis where two samples are more than 600 ms apart", () => {
    const elapsed: LapSeries = {
      lap_id: "l",
      coverage: { speed_kmh: [[0, 2000]] },
      points: [
        point(0, 0, { speed_kmh: 100 }),
        point(10, 400, { speed_kmh: 110 }),
        point(40, 1400, { speed_kmh: 140 }),
      ],
    };
    const data = traceData(elapsed, "speed_kmh", "elapsed");
    expect(data).toEqual([
      [0, 100],
      [400, 110],
      [900, null],
      [1400, 140],
    ]);
  });

  it("returns nothing for a missing role", () => {
    expect(traceData(null, "speed_kmh", "distance")).toEqual([]);
  });
});

describe("readings", () => {
  it("formats brake as On and Off and a missing value as Unavailable", () => {
    expect(formatReading("brake", true)).toBe("On");
    expect(formatReading("brake", 0)).toBe("Off");
    expect(formatReading("brake", null)).toBe("Unavailable");
    expect(formatReading("speed_kmh", 217.6)).toBe("218 km/h");
    expect(formatReading("speed_kmh", null)).toBe("Unavailable");
    expect(formatReading("gear", 5)).toBe("5");
    expect(formatReading("throttle_pct", 65)).toBe("65 %");
  });

  it("reads inside coverage and says Unavailable inside a gap", () => {
    expect(readingAt(distance, 25, "speed_kmh", "distance")).toBe("205 km/h");
    expect(readingAt(distance, 120, "speed_kmh", "distance")).toBe("Unavailable");
    expect(readingAt(distance, 200, "speed_kmh", "distance")).toBe("Unavailable");
    expect(readingAt(null, 25, "speed_kmh", "distance")).toBe("Unavailable");
  });

  it("holds a discrete channel at the latest sample", () => {
    expect(readingAt(distance, 90, "brake", "distance")).toBe("On");
    expect(readingAt(distance, 110, "brake", "distance")).toBe("Off");
    expect(readingAt(distance, 140, "gear", "distance")).toBe("5");
  });
});

describe("channelState", () => {
  const info = (a: ChannelInfo["availability_by_role"]["A"], b: ChannelInfo["availability_by_role"]["B"]): ChannelInfo => ({
    key: "drs_code",
    label: "DRS",
    unit: "code",
    kind: "discrete",
    source_ref: null,
    availability_by_role: { A: a, B: b },
    reasons: [],
  });

  it("disables a channel unavailable on both laps, with a reason in words", () => {
    const s = channelState(info("unavailable", "unavailable"));
    expect(s.enabled).toBe(false);
    expect(s.reason).toMatch(/no data/i);
  });

  it("uses the backend's reason when it gives one", () => {
    const withReason: ChannelInfo = { ...info("unavailable", "unavailable"), reasons: [{ code: "x", message: "Not recorded in this session." }] };
    expect(channelState(withReason).reason).toBe("Not recorded in this session.");
  });

  it("keeps a partial channel enabled and names the role that has nothing", () => {
    const s = channelState(info("available", "unavailable"));
    expect(s.enabled).toBe(true);
    expect(s.missing).toEqual(["B"]);
    expect(channelState(info("partial", "partial")).missing).toEqual([]);
  });

  it("disables a channel the comparison does not list", () => {
    expect(channelState(undefined).enabled).toBe(false);
  });
});

describe("yScale", () => {
  it("gives brake an On and Off pair and throttle a fixed 0 to 100 range", () => {
    expect(yScale("brake", [0, 1]).ticks).toEqual([0, 1]);
    const t = yScale("throttle_pct", [20, 80]);
    expect(t.ticks).toEqual([0, 50, 100]);
    expect(t.min).toBe(0);
    expect(t.max).toBe(100);
  });

  it("scales speed to a readable range around the data", () => {
    const s = yScale("speed_kmh", [198, 263]);
    expect(s.min).toBe(180);
    expect(s.max).toBe(280);
    expect(s.ticks).toEqual([180, 200, 220, 240, 260, 280]);
  });

  it("puts gear ticks on whole gears", () => {
    const g = yScale("gear", [2, 8]);
    for (const t of g.ticks) expect(Number.isInteger(t)).toBe(true);
    expect(g.min).toBeLessThan(2);
    expect(g.max).toBeGreaterThan(8);
  });
});

describe("elapsedAtStation", () => {
  const elapsed: LapSeries = {
    lap_id: "l",
    coverage: { position: [[0, 1000], [2000, 3000]] },
    points: [
      point(0, 0, {}),
      point(50, 500, {}),
      point(100, 1000, {}),
      point(200, 2000, {}, ["position"]),
      point(250, 2500, {}),
      point(300, 3000, {}),
    ],
  };

  it("interpolates between adjacent samples inside one coverage interval", () => {
    expect(elapsedAtStation(elapsed, 25)).toBeCloseTo(250);
    expect(elapsedAtStation(elapsed, 100)).toBe(1000);
    expect(elapsedAtStation(elapsed, 225)).toBeCloseTo(2250);
  });

  it("is null across a position gap and for a null series", () => {
    expect(elapsedAtStation(elapsed, 150)).toBeNull();
    expect(elapsedAtStation(null, 10)).toBeNull();
    expect(elapsedAtStation(elapsed, 999)).toBeNull();
  });
});

const solid = (colour: string): RoleStyle => ({ colour, dash: "solid", marker: "circle", outline: false });
const dashed = (colour: string): RoleStyle => ({ colour, dash: "dashed", marker: "square", outline: true });

describe("replayCursors", () => {
  const elapsed: LapSeries = {
    lap_id: "l",
    coverage: { position: [[0, 1000]] },
    points: [point(0, 0, {}), point(50, 500, {}), point(100, 1000, {})],
  };
  const base = {
    mode: "elapsed" as const,
    elapsedMs: 500,
    stationM: null,
    lengthM: 400,
    elapsed: { A: elapsed, B: null },
    styles: { A: solid("#112233"), B: dashed("#445566") },
  };

  it("gives each role its own supported station on the distance axis", () => {
    const lines = replayCursors({ ...base, axis: "distance" });
    expect(lines).toHaveLength(1);
    expect(lines[0]).toMatchObject({ role: "A", colour: "#112233", dash: "solid", halo: false });
    expect(lines[0].x).toBeCloseTo(50);
  });

  it("shares one cursor at the elapsed time on the time axis", () => {
    const lines = replayCursors({ ...base, axis: "elapsed" });
    expect(lines).toEqual([expect.objectContaining({ x: 500, role: null })]);
  });

  it("shows no cursor for a role without a supported position", () => {
    expect(replayCursors({ ...base, axis: "distance", elapsedMs: 5000 })).toEqual([]);
  });

  it("inspects a station as one shared line on the distance axis and per-role times on the time axis", () => {
    const inspect = { ...base, mode: "distance" as const, stationM: 50 };
    expect(replayCursors({ ...inspect, axis: "distance" })).toEqual([expect.objectContaining({ x: 50, role: null })]);
    const onTime = replayCursors({ ...inspect, axis: "elapsed" });
    expect(onTime).toHaveLength(1);
    expect(onTime[0]).toMatchObject({ role: "A" });
    expect(onTime[0].x).toBeCloseTo(500);
  });

  it("carries the halo and dash of an outlined role", () => {
    const lines = replayCursors({ ...base, axis: "distance", elapsed: { A: null, B: elapsed } });
    expect(lines[0]).toMatchObject({ role: "B", dash: "dashed", halo: true });
  });

  it("echoes a pointer station as one line, or per-role times on the time axis", () => {
    expect(hoverLines("distance", 80, { A: null, B: null })).toEqual([80]);
    expect(hoverLines("distance", null, { A: null, B: null })).toEqual([]);
    expect(hoverLines("elapsed", 50, { A: elapsed, B: null })[0]).toBeCloseTo(500);
  });
});

describe("zones", () => {
  const zone = (start_m: number, end_m: number): Zone => ({
    zone_id: 1,
    label: "Zone 1",
    corner_labels: [],
    start_m,
    end_m,
    entry_m: null,
    min_speed_ref_m: 0,
    exit_m: null,
  });

  it("is one band and a window of its own span", () => {
    expect(zoneBands(zone(100, 180), 400)).toEqual([[100, 180]]);
    expect(zoneWindow(zone(100, 180), 400)).toEqual([100, 180]);
  });

  it("is two bands for a zone through the start line, with the whole lap as the window", () => {
    expect(zoneBands(zone(380, 20), 400)).toEqual([
      [380, 400],
      [0, 20],
    ]);
    expect(zoneWindow(zone(380, 20), 400)).toEqual([0, 400]);
    expect(zoneBands(null, 400)).toEqual([]);
  });
});

describe("chart option", () => {
  const traces = (key: "brake" | "speed_kmh"): PlotChannel => ({
    key,
    title: key,
    discrete: key === "brake",
    scale: yScale(key, [0, 1]),
    traces: {
      A: traceData(distance, key, "distance"),
      B: traceData(distance, key, "distance"),
    },
    weight: 1,
  });
  const styles = { A: solid("#0a4fbf"), B: dashed("#ee8800") };
  const option = buildOption({
    axis: "distance",
    channels: [traces("speed_kmh"), traces("brake")],
    styles,
    xMax: 300,
    fontFamily: "sans-serif",
  }) as { series: Array<Record<string, unknown>>; grid: unknown[]; animation: boolean };

  it("stacks one grid per channel and never animates", () => {
    expect(option.grid).toHaveLength(2);
    expect(option.animation).toBe(false);
  });

  it("does not connect nulls and steps the discrete channel only", () => {
    const lines = option.series.filter((s) => /^(speed_kmh|brake):[AB]$/.test(String(s.id)));
    expect(lines).toHaveLength(4);
    for (const s of lines) expect(s.connectNulls).toBe(false);
    expect(option.series.find((s) => s.id === "brake:A")?.step).toBe("end");
    expect(option.series.find((s) => s.id === "speed_kmh:A")?.step).toBe(false);
  });

  it("uses the official colour unaltered, the role's dash and marker, and a halo only where asked", () => {
    const a = option.series.find((s) => s.id === "speed_kmh:A") as { lineStyle: { color: string; type: string }; symbol: string };
    const b = option.series.find((s) => s.id === "speed_kmh:B") as { lineStyle: { color: string; type: string }; symbol: string };
    expect(a.lineStyle).toMatchObject({ color: "#0a4fbf", type: "solid" });
    expect(a.symbol).toBe("circle");
    expect(b.lineStyle).toMatchObject({ color: "#ee8800", type: "dashed" });
    expect(b.symbol).toBe("rect");
    expect(option.series.some((s) => s.id === "speed_kmh:A:halo")).toBe(false);
    expect(option.series.some((s) => s.id === "speed_kmh:B:halo")).toBe(true);
  });

  it("puts a cursor series on every grid and sizes the plot from the channel weights", () => {
    expect(option.series.filter((s) => String(s.id).startsWith("cursor:"))).toHaveLength(2);
    const layout = plotLayout([2, 1]);
    expect(layout.heights[0]).toBeGreaterThan(layout.heights[1]);
    expect(layout.tops[1]).toBeGreaterThan(layout.tops[0] + layout.heights[0]);
  });

  it("draws cursor halos beneath the coloured lines", () => {
    const data = cursorLineData(
      [{ x: 10, role: "B", colour: "#ee8800", dash: "dashed", halo: true }],
      [],
    ) as Array<{ xAxis: number; lineStyle: { color: string; width: number } }>;
    expect(data).toHaveLength(2);
    expect(data[0].lineStyle.width).toBeGreaterThan(data[1].lineStyle.width);
    expect(data[1].lineStyle.color).toBe("#ee8800");
  });
});
