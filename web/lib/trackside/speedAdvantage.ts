import type { LapSeries, Role, Series } from "./contract";
import { valueAt } from "./geometry";
import type { ScreenPoint } from "./mapgeom";
import { traceData } from "./telemetry";

function covers(lap: LapSeries, from: number, to: number) {
  return lap.coverage.speed_kmh?.some(([start, end]) => from >= start && to <= end);
}

/** Descriptive speed, on a shared supported section. No time or line comparison. */
export function speedAdvantage(series: Series, points: ScreenPoint[]): Record<Role, string> {
  const paths: Record<Role, string> = { A: "", B: "" };
  const { A, B } = series.roles;
  if (!A || !B) return paths;
  // Linear interpolation can turn only at either series' native knots. Synthetic null knots
  // from traceData also veto colouring a segment that crosses a telemetry break.
  const knots = new Map<number, boolean>();
  for (const lap of [A, B]) {
    for (const [station, speed] of traceData(lap, "speed_kmh", "distance")) {
      knots.set(station, speed === null || knots.get(station) === true);
    }
  }
  const sorted = [...knots].sort(([a], [b]) => a - b);
  const winnerAt = (station: number): Role | null => {
    const a = valueAt(A, station, "speed_kmh", "continuous", "distance");
    const b = valueAt(B, station, "speed_kmh", "continuous", "distance");
    if (typeof a !== "number" || typeof b !== "number") return null;
    return a - b >= 2 ? "A" : b - a >= 2 ? "B" : null;
  };
  let knot = 0;
  let previous: Role | null = null;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1];
    const b = points[i];
    let winner = covers(A, a.station, b.station) && covers(B, a.station, b.station) ? winnerAt(a.station) : null;
    if (winner && winnerAt(b.station) !== winner) winner = null;
    while (knot < sorted.length && sorted[knot][0] < a.station) knot++;
    for (let j = knot; winner && j < sorted.length && sorted[j][0] <= b.station; j++) {
      const [station, broken] = sorted[j];
      if (broken || winnerAt(station) !== winner) winner = null;
    }
    if (winner) {
      if (winner !== previous) paths[winner] += `M${a.x.toFixed(1)} ${a.y.toFixed(1)}`;
      paths[winner] += `L${b.x.toFixed(1)} ${b.y.toFixed(1)}`;
    }
    previous = winner;
  }
  return paths;
}
