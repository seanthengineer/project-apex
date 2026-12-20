"use client";

import { useEffect, useId, useMemo, useRef, useState, useSyncExternalStore } from "react";
import type { ReactNode } from "react";

import { createClient, defaultTransport, httpTransport } from "@/lib/trackside/client";
import { latestGeneration, releaseTab, watchPageExit } from "@/lib/trackside/intent";
import {
  createTracksideStore,
  readUrlSelection,
  useTrackside,
  writeUrlSelection,
} from "@/lib/trackside/store";
import type { TracksideStore } from "@/lib/trackside/store";
import { statusReport } from "@/lib/trackside/status";
import { highestSampledSpeed } from "@/lib/trackside/workstation";

import { Announcer } from "./Announcer";
import { CornerInspector } from "./CornerInspector";
import { DriverIdentity } from "./DriverIdentity";
import { Entrance } from "./Entrance";
import { KeyTakeaway } from "./KeyTakeaway";
import { LapOverview } from "./LapOverview";
import type { SampledSpeeds } from "./LapOverview";
import { usePair } from "./pair";
import { Selectors } from "./Selectors";
import { SyntheticLabel } from "./SyntheticLabel";
import { Telemetry } from "./Telemetry";
import { TechnicalDetail } from "./TechnicalDetail";
import { TimingBoard } from "./TimingBoard";
import { CircuitPane } from "./CircuitPane";
import { ScrollBody } from "./ScrollBody";
import { TracksideProvider, useClockLifecycle } from "./TracksideContext";
import { useDetailNavigation } from "./useDetailNavigation";
import styles from "./Workstation.module.css";

/**
 * Before the client store exists (server render, first paint) the workstation reads this inert
 * store: it stays "connecting", makes no request and is never initialised.
 */
const INERT_STORE = createTracksideStore(createClient(httpTransport));

/** Holds the live store of one mount. It is itself a tiny external store the component reads. */
function createHolder() {
  let value: TracksideStore = INERT_STORE;
  const listeners = new Set<() => void>();
  return {
    get: () => value,
    subscribe(listener: () => void) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    set(next: TracksideStore) {
      value = next;
      for (const listener of [...listeners]) listener();
    },
  };
}

/** One store per mount: created in an effect so a development remount never reuses a disposed one. */
function useTracksideStore(): TracksideStore {
  const [holder] = useState(createHolder);
  const store = useSyncExternalStore(holder.subscribe, holder.get, () => INERT_STORE);

  useEffect(() => {
    const created = createTracksideStore(createClient(defaultTransport()), {
      initial: readUrlSelection(window.location.search),
    });
    // The URL describes the selection; replaceState keeps Back and Forward untouched.
    let lastQuery = window.location.search.replace(/^\?/, "");
    const unsubscribe = created.subscribe(() => {
      const query = writeUrlSelection(created.getState());
      if (query === "" || query === lastQuery) return;
      lastQuery = query;
      window.history.replaceState(window.history.state, "", `${window.location.pathname}?${query}`);
    });
    holder.set(created);
    const stopWatching = watchPageExit();
    void created.init();
    return () => {
      stopWatching();
      unsubscribe();
      created.dispose();
      // Leaving the workstation: the backend may stop what only this tab was waiting for.
      releaseTab(latestGeneration());
      holder.set(INERT_STORE);
    };
  }, [holder]);

  return store;
}

/**
 * The workstation status area: one state word from the status vocabulary, the one sentence that
 * explains it (written nowhere else), and the action that helps: Retry, or Free Comparison for a
 * battle that could not be identified.
 */
function StatusLine({ store }: { store: TracksideStore }) {
  const connection = useTrackside(store, (s) => s.connection);
  // The state object is replaced on every change, so it is a stable input for the derived report.
  const state = useTrackside(store, (s) => s);
  const report = useMemo(() => statusReport(state), [state]);

  if (connection === "disabled") {
    return (
      <p className={styles.status} data-kind="notice">
        Trackside data is unavailable here.
      </p>
    );
  }
  if (!report) return null;
  const { action } = report;
  return (
    <p className={styles.status} data-kind={report.tone} data-testid="status-area">
      <span className={styles.statusWord}>{report.label}</span>
      {report.message && <span>{report.message}</span>}
      {action?.kind === "retry" && (
        <button type="button" className={styles.retry} onClick={() => void store.retry(action.pane)}>
          Retry
        </button>
      )}
      {action?.kind === "free" && (
        <button type="button" className={styles.retry} onClick={() => store.showFree()}>
          Open Free Comparison
        </button>
      )}
    </p>
  );
}

type SlotProps = {
  slot: "overview" | "circuit" | "inspector" | "telemetry" | "takeaway" | "detail";
  title: string;
  context?: string;
  children: ReactNode;
};

function Slot({ slot, title, context, children }: SlotProps) {
  const headingId = useId();
  return (
    <section className={styles.slot} data-slot={slot} aria-labelledby={headingId}>
      <h2 id={headingId} className={styles.slotTitle}>
        {title}{context && <span className={styles.slotContext}>{context}</span>}
      </h2>
      {slot === "overview" ? (
        <ScrollBody className={styles.slotBody} label={`${title}, scrollable`}>
          {children}
        </ScrollBody>
      ) : (
        <div className={styles.slotBody}>{children}</div>
      )}
    </section>
  );
}

export function Workstation() {
  const store = useTracksideStore();
  const clock = useClockLifecycle(store);
  const pair = usePair(store);
  const scope = useRef<HTMLDivElement>(null);
  const detailOverlay = useRef<SVGSVGElement>(null);
  const detailPath = useRef<SVGPathElement>(null);
  const detail = useDetailNavigation(scope, detailOverlay, detailPath);
  const resumeReplay = useRef(false);
  const showDetail = () => {
    if (!detail.open) resumeReplay.current = clock.getSnapshot().playing;
    clock.pause();
    detail.show();
  };
  const returnToCircuit = () => {
    detail.returnToCircuit();
    if (resumeReplay.current) clock.play();
    resumeReplay.current = false;
  };

  const comparison = useTrackside(store, (s) => s.comparison);
  const reference = useTrackside(store, (s) => s.reference);
  const distance = useTrackside(store, (s) => s.distance);
  const circuit = useTrackside(store, (s) => s.session.data?.session.circuit_label);
  const length = reference.data?.length_m;

  const speeds = useMemo<SampledSpeeds>(() => {
    const ref = reference.data;
    const series = distance.data;
    // Only a series registered on the loaded reference counts.
    const matched = ref && series && series.reference_id === ref.reference_id ? series : null;
    const length = ref?.length_m ?? null;
    return {
      A: highestSampledSpeed(matched, "A", length),
      B: highestSampledSpeed(matched, "B", length),
      pending: reference.status === "loading" || distance.status === "loading",
    };
  }, [reference, distance]);

  // Each pane says only its own short state; the reason is written once in the status area.
  const emptyText =
    comparison.status === "rejected" || comparison.status === "unavailable" || comparison.status === "error"
      ? "Unavailable"
      : comparison.status === "loading"
        ? "Loading"
        : "No laps chosen.";

  return (
    <TracksideProvider store={store} clock={clock}>
    <div className={styles.workstation} ref={scope}>
      <Announcer store={store} />

      <Entrance />
      <header className={styles.bar} data-trackside-enter>
        <div className={styles.titleBlock}>
          <h1 className={styles.title}>Trackside</h1>
          <p className={styles.descriptors}>Circuit analysis <span>/</span> Driver comparison <span>/</span> Lap telemetry</p>
          <SyntheticLabel store={store} />
        </div>
        <Selectors store={store} />
      </header>

      <StatusLine store={store} />

      <div className={styles.band} data-trackside-enter>
        <div className={styles.identityA}>
          <DriverIdentity role="A" view={pair.A} emptyText={emptyText} />
        </div>
        <div className={styles.timing}>
          <TimingBoard store={store} pair={pair} />
        </div>
        <div className={styles.identityB}>
          <DriverIdentity role="B" view={pair.B} emptyText={emptyText} />
        </div>
      </div>

      <div className={styles.central} data-trackside-enter>
        <div className={styles.overview}>
          <Slot slot="overview" title="Lap overview">
            <LapOverview store={store} pair={pair} speeds={speeds} />
          </Slot>
        </div>
        <div className={styles.circuit}>
          <Slot slot="circuit" title="Circuit" context={circuit && length ? `${circuit} · ${(length / 1000).toFixed(2)} km` : undefined}>
            <CircuitPane />
          </Slot>
        </div>
        <div className={styles.inspector}>
          <Slot slot="inspector" title="Corner inspector">
            <CornerInspector pair={pair} onDetail={showDetail} />
          </Slot>
        </div>
      </div>

      <div className={styles.lower} data-trackside-enter>
        <div className={styles.telemetry}>
          <Slot slot="telemetry" title="Telemetry">
            <Telemetry />
          </Slot>
        </div>
        <div className={styles.takeaway}>
          <Slot slot="takeaway" title="Key takeaway">
            <KeyTakeaway pair={pair} detailOpen={detail.open} onDetail={showDetail} />
          </Slot>
        </div>
      </div>

      {detail.open && <TechnicalDetail pair={pair} onReturn={returnToCircuit} />}
      {!detail.open && !comparison.data && (
        <Slot slot="detail" title="Corner analysis">
          <p className={styles.detailWaiting}>Choose a comparison to explore its corners.</p>
        </Slot>
      )}
      <svg className={styles.detailTransition} ref={detailOverlay} aria-hidden="true" focusable="false">
        <path ref={detailPath} />
      </svg>
    </div>
    </TracksideProvider>
  );
}
