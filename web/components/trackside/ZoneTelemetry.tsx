import { useEffect, useMemo, useRef } from "react";
import type { Role, Series, Zone } from "@/lib/trackside/contract";
import { CHANNELS, finiteValues, traceData, yScale, zoneBands, zoneWindow } from "@/lib/trackside/telemetry";
import { buildOption, cursorSeries, plotLayout } from "@/lib/trackside/telemetryChart";
import type { ECharts } from "./echarts";
import type { PairView } from "./pair";
import styles from "./Observations.module.css";

export function ZoneTelemetry({ pair, series, zone, length }: { pair: PairView; series: Series; zone: Zone; length: number }) {
  const host = useRef<HTMLDivElement>(null);
  const [start, end] = zoneWindow(zone, length);
  const styleA = pair.A?.style ?? null;
  const styleB = pair.B?.style ?? null;
  const channels = useMemo(() => CHANNELS.filter((c) => c.defaultOn).flatMap((c) => {
    const traces = Object.fromEntries((["A", "B"] as const).map((role) =>
      [role, traceData(series.roles[role], c.key, "distance").filter(([station]) => station >= start && station <= end)]
    )) as Record<Role, ReturnType<typeof traceData>>;
    const values = [...finiteValues(traces.A), ...finiteValues(traces.B)];
    if (values.length === 0) return [];
    return [{ key: c.key, title: c.unit ? `${c.label} ${c.unit}` : c.label, discrete: c.discrete,
      scale: yScale(c.key, values), traces, weight: c.weight }];
  }), [series, start, end]);

  useEffect(() => {
    const node = host.current;
    if (!node) return;
    let chart: ECharts | null = null;
    let observer: ResizeObserver | null = null;
    let alive = true;
    void import("./echarts").then(({ echarts }) => {
      if (!alive) return;
      chart = echarts.init(node);
      const fontFamily = getComputedStyle(node).fontFamily;
      chart.setOption(buildOption({
        axis: "distance", channels, styles: { A: styleA, B: styleB }, xMin: start, xMax: end, fontFamily, zoomable: false,
      }));
      chart.setOption({ series: channels.map((_, i) => cursorSeries(i, [], [], zoneBands(zone, length), zone.label)) });
      observer = new ResizeObserver(() => chart?.resize());
      observer.observe(node);
    }).catch(() => {
      if (alive) node.textContent = "The selected-region plot could not be drawn.";
    });
    return () => {
      alive = false;
      observer?.disconnect();
      chart?.dispose();
    };
  }, [channels, start, end, styleA, styleB, zone, length]);

  if (!channels.length) return <p>Distance telemetry is unavailable in this zone.</p>;
  return <div
    ref={host}
    className={styles.sectionPlot}
    style={{ height: plotLayout(channels.map((c) => c.weight)).total }}
    role="img"
    aria-label={`Selected-region telemetry for ${zone.label} by registered distance. See the main telemetry instrument for accessible cursor values.`}
  />;
}
