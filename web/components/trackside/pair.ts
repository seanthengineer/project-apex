"use client";

import { useMemo } from "react";

import type { Driver, Duration, Lap, Role } from "@/lib/trackside/contract";
import { pairStyles, resolveIdentity } from "@/lib/trackside/identity/resolve";
import type { DriverIdentity, RoleStyle } from "@/lib/trackside/identity/resolve";
import { useTrackside } from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { roleDuration } from "@/lib/trackside/workstation";

export type RoleView = {
  role: Role;
  lap: Lap;
  driver: Driver;
  identity: DriverIdentity;
  /** Replay length of this lap: its lap time, or the span its telemetry covers. Null when unknown. */
  duration: Duration | null;
  /** Null when the other role is missing, so the pair cannot be styled. */
  style: RoleStyle | null;
};

export type PairView = { A: RoleView | null; B: RoleView | null };

/**
 * The two roles of the current comparison with their driver, resolved identity and role style.
 * Identity is always resolved with the session id, so in-season colour overrides apply.
 */
export function usePair(store: TracksideStore): PairView {
  const session = useTrackside(store, (s) => s.session.data);
  const comparison = useTrackside(store, (s) => s.comparison.data);
  return useMemo(() => {
    const roles = comparison?.roles;
    if (!session || !roles) return { A: null, B: null };
    const build = (role: Role) => {
      const lap = roles[role];
      const driver = lap ? session.drivers.find((d) => d.driver_id === lap.driver_id) : undefined;
      if (!lap || !driver) return null;
      const identity = resolveIdentity(
        session.session.season,
        { ...driver, name: driver.name ?? driver.code, team: driver.team ?? "" },
        { sessionId: session.session.session_id },
      );
      return { lap, driver, identity, duration: roleDuration(comparison, role) };
    };
    const a = build("A");
    const b = build("B");
    const styles = a && b ? pairStyles(a.identity, b.identity) : null;
    return {
      A: a ? { role: "A", ...a, style: styles?.A ?? null } : null,
      B: b ? { role: "B", ...b, style: styles?.B ?? null } : null,
    };
  }, [session, comparison]);
}
