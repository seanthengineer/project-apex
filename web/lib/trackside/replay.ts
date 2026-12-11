// What each role is doing at the current clock state, for the map markers and status chips.
//
// A role is "running" only where a registered position is supported (geometry.roleStationAt in
// elapsed mode, coverage of the distance series in distance mode). Anywhere else it is
// "finished" (after the lap's last supported position) or has no position data. Nothing is
// bridged across a gap and nothing is stretched to the other lap's duration.

import type { ClockSnapshot } from "./clock";
import type { LapSeries } from "./contract";
import { covered, roleStationAt } from "./geometry";

export type RoleReplayStatus = "running" | "finished" | "no-position";

export type RoleReplay = {
  status: RoleReplayStatus;
  /** The reference station to draw the marker at; null hides it. */
  stationM: number | null;
};

export const STATUS_TEXT: Record<RoleReplayStatus, string> = {
  running: "Running",
  finished: "Finished",
  "no-position": "No position data",
};

/**
 * The words for a status chip. "Running" is said only while the replay is actually playing: a
 * paused replay reads "Paused" (or "Not started" at zero), and a station inspection reads
 * "At station", so no chip claims motion that is not happening.
 */
export function statusText(
  state: RoleReplay,
  clock: Pick<ClockSnapshot, "mode" | "playing" | "elapsedMs">,
): string {
  if (state.status === "finished") return STATUS_TEXT.finished;
  if (state.status === "no-position") return STATUS_TEXT["no-position"];
  if (clock.mode === "distance") return "At station";
  if (clock.playing) return STATUS_TEXT.running;
  return clock.elapsedMs <= 0 ? "Not started" : "Paused";
}

export function roleReplay(
  elapsedSeries: LapSeries | null,
  distanceSeries: LapSeries | null,
  clock: Pick<ClockSnapshot, "mode" | "elapsedMs" | "stationM">,
  lengthM: number,
): RoleReplay {
  if (clock.mode === "distance") {
    const station = clock.stationM;
    if (station === null || !distanceSeries || !covered(distanceSeries, "position", station)) {
      return { status: "no-position", stationM: null };
    }
    return { status: "running", stationM: station };
  }
  if (!elapsedSeries) return { status: "no-position", stationM: null };
  const at = roleStationAt(elapsedSeries, clock.elapsedMs, lengthM);
  if (at.finished) return { status: "finished", stationM: null };
  if (at.stationM === null) return { status: "no-position", stationM: null };
  return { status: "running", stationM: at.stationM };
}
