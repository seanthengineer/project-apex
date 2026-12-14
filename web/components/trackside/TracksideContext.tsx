"use client";

// The workstation's shared instruments: its store and its one playback clock.
//
// The Workstation creates both once per mount (the clock through `useClockLifecycle`), wraps its
// body in `TracksideProvider`, and the map, replay bar and later the charts read them through
// the hooks below. Per-frame work never goes through React state: components that draw on every
// frame use `useClockSubscription`, which calls a handler on each clock notification.

import { createContext, useContext, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import type { ReactNode } from "react";

import { createClock } from "@/lib/trackside/clock";
import type { ClockSnapshot, PlaybackClock } from "@/lib/trackside/clock";
import type { TracksideStore } from "@/lib/trackside/store";

type Value = { store: TracksideStore; clock: PlaybackClock };

const Context = createContext<Value | null>(null);

export function TracksideProvider({
  store,
  clock,
  children,
}: {
  store: TracksideStore;
  clock: PlaybackClock;
  children: ReactNode;
}) {
  const value = useMemo<Value>(() => ({ store, clock }), [store, clock]);
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

function useValue(): Value {
  const value = useContext(Context);
  if (!value) throw new Error("Trackside hooks must be used inside TracksideProvider.");
  return value;
}

export function useTracksideStore(): TracksideStore {
  return useValue().store;
}

export function useClock(): PlaybackClock {
  return useValue().clock;
}

/** A slice of the clock. `select` must return a primitive or a stable reference. */
export function useClockSnapshot<T>(select: (s: ClockSnapshot) => T): T {
  const { clock } = useValue();
  return useSyncExternalStore(
    clock.subscribe,
    () => select(clock.getSnapshot()),
    () => select(clock.getSnapshot()),
  );
}

/**
 * Call `handler` with the clock snapshot now and on every clock notification, outside React
 * rendering (write SVG or DOM attributes from it through refs). `handler` should be memoised: a
 * new handler re-subscribes and runs once.
 */
export function useClockSubscription(handler: (snapshot: ClockSnapshot) => void): void {
  const { clock } = useValue();
  useEffect(() => {
    handler(clock.getSnapshot());
    return clock.subscribe(() => handler(clock.getSnapshot()));
  }, [clock, handler]);
}

// ------------------------------------------------------------------ lifecycle (Workstation)

/** Before the client clock exists (server render, first paint) components read this inert one. */
const INERT_CLOCK = createClock();

function createHolder() {
  let value: PlaybackClock = INERT_CLOCK;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    set(next: PlaybackClock) {
      value = next;
      for (const listener of [...listeners]) listener();
    },
  };
}

/**
 * One clock per mount, created in an effect so a development remount never reuses a disposed
 * one. It is configured whenever the active comparison's elapsed_end_ms or the reference length
 * changes, and reset (to the start, elapsed mode, paused) whenever the comparison changes. The
 * store already clears the selected zone on a selection change.
 */
export function useClockLifecycle(store: TracksideStore): PlaybackClock {
  const [holder] = useState(createHolder);
  const clock = useSyncExternalStore(holder.subscribe, holder.get, () => INERT_CLOCK);

  useEffect(() => {
    const created = createClock();
    let comparisonId: string | null = null;
    let durationMs = Number.NaN;
    let lengthM: number | null | undefined;
    const sync = () => {
      const s = store.getState();
      const id = s.comparison.data?.comparison_id ?? null;
      if (id !== comparisonId) {
        comparisonId = id;
        created.reset();
        durationMs = Number.NaN;
      }
      const nextDuration = s.comparison.data?.elapsed_end_ms ?? 0;
      const nextLength = s.reference.data?.length_m ?? null;
      if (nextDuration !== durationMs || nextLength !== lengthM) {
        durationMs = nextDuration;
        lengthM = nextLength;
        created.configure({ durationMs: nextDuration, lengthM: nextLength });
      }
    };
    sync();
    const unsubscribe = store.subscribe(sync);
    holder.set(created);
    return () => {
      unsubscribe();
      created.dispose();
      holder.set(INERT_CLOCK);
    };
  }, [store, holder]);

  return clock;
}
