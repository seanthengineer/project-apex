"use client";

import { useCallback, useRef } from "react";

import type { ClockSnapshot } from "@/lib/trackside/clock";
import type { Role } from "@/lib/trackside/contract";
import { roleReplay, statusText } from "@/lib/trackside/replay";
import { useTrackside } from "@/lib/trackside/store";

import { usePair } from "./pair";
import { RoleKey } from "./RoleKey";
import styles from "./ReplayStatus.module.css";
import { useClockSubscription, useTracksideStore } from "./TracksideContext";

const ROLES: Role[] = ["A", "B"];

/**
 * Per-driver replay status: colour key, driver code and a word (never colour alone). It sits as
 * a legend inside the map well. Words are written through refs on each clock notification.
 */
export function ReplayStatus({ lengthM }: { lengthM: number }) {
  const store = useTracksideStore();
  const pair = usePair(store);
  const elapsed = useTrackside(store, (s) => s.elapsed.data);
  const distance = useTrackside(store, (s) => s.distance.data);
  const finishA = pair.A?.lap.timing.lap.value_ms ?? null;
  const finishB = pair.B?.lap.timing.lap.value_ms ?? null;

  const wordRefs = useRef<Record<Role, HTMLSpanElement | null>>({ A: null, B: null });
  const itemRefs = useRef<Record<Role, HTMLLIElement | null>>({ A: null, B: null });

  const draw = useCallback(
    (snap: ClockSnapshot) => {
      for (const role of ROLES) {
        const state = roleReplay(elapsed?.roles[role] ?? null, distance?.roles[role] ?? null, snap, lengthM, role === "A" ? finishA : finishB);
        const word = wordRefs.current[role];
        const text = statusText(state, snap);
        if (word && word.textContent !== text) word.textContent = text;
        const item = itemRefs.current[role];
        if (item && item.dataset.status !== state.status) item.dataset.status = state.status;
      }
    },
    [elapsed, distance, lengthM, finishA, finishB],
  );
  useClockSubscription(draw);

  return (
    <ul className={styles.list} aria-label="Driver replay status">
      {ROLES.map((role) => {
        const view = pair[role];
        return (
          <li
            key={role}
            ref={(node) => {
              itemRefs.current[role] = node;
            }}
            className={styles.item}
            data-role={role}
            data-status="no-position"
            data-testid={`replay-status-${role}`}
          >
            <RoleKey style={view?.style ?? null} />
            <span className={styles.code}>{view?.driver.code ?? `Role ${role}`}</span>
            <span
              className={styles.word}
              ref={(node) => {
                wordRefs.current[role] = node;
              }}
            >
              No position data
            </span>
          </li>
        );
      })}
    </ul>
  );
}
