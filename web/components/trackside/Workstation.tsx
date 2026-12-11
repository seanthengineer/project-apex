"use client";

import { useEffect, useId, useMemo, useState, useSyncExternalStore } from "react";
import type { ReactNode } from "react";

import { createClient, defaultTransport, httpTransport } from "@/lib/trackside/client";
import {
  createTracksideStore,
  readUrlSelection,
  useTrackside,
  writeUrlSelection,
} from "@/lib/trackside/store";
import type { Pane, PaneName, TracksideStore } from "@/lib/trackside/store";
import { highestSampledSpeed } from "@/lib/trackside/workstation";

import { Announcer } from "./Announcer";
import { DriverIdentity } from "./DriverIdentity";
import { LapOverview } from "./LapOverview";
import type { SampledSpeeds } from "./LapOverview";
import { usePair } from "./pair";
import { PaneState } from "./PaneState";
import { Selectors } from "./Selectors";
import { SyntheticLabel } from "./SyntheticLabel";
import { TimingBoard } from "./TimingBoard";
import { CircuitPane } from "./CircuitPane";
import { ScrollBody } from "./ScrollBody";
import { TracksideProvider, useClockLifecycle } from "./TracksideContext";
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
    void created.init();
    return () => {
      unsubscribe();
      created.dispose();
      holder.set(INERT_STORE);
    };
  }, [holder]);

  return store;
}

const PRIVATE_SERVICE_TEXT =
  "Trackside reads qualifying data from a private service that runs on the project owner's own computer. It is not connected here, so no session, lap or telemetry value is shown.";

/** What is wrong with the catalogue or the session, in plain words, with a retry where one helps. */
function StatusLine({ store }: { store: TracksideStore }) {
  const connection = useTrackside(store, (s) => s.connection);
  const catalogue = useTrackside(store, (s) => s.catalogue);
  const session = useTrackside(store, (s) => s.session);

  if (connection === "disabled") {
    return (
      <p className={styles.status} data-kind="notice">
        {PRIVATE_SERVICE_TEXT} <span className={styles.statusStrong}>Nothing on this page is sample data.</span>
      </p>
    );
  }
  if (connection === "error") {
    return (
      <p className={styles.status} data-kind="problem">
        <span>{catalogue.message ?? "Trackside could not load its list of sessions."}</span>
        {catalogue.error?.retryable && (
          <button type="button" className={styles.retry} onClick={() => void store.retry("catalogue")}>
            Retry
          </button>
        )}
      </p>
    );
  }
  if (connection !== "connected") return null;
  if (session.status === "loading" || session.status === "unavailable" || session.status === "error" || session.status === "limited") {
    const word = { loading: "Loading", unavailable: "Unavailable", error: "Could not load", limited: "Limited" }[session.status];
    return (
      <p className={styles.status} data-kind={session.status === "error" ? "problem" : "notice"}>
        <span className={styles.statusWord}>{word}</span>
        <span>{session.message ?? session.error?.message ?? "This session is not ready."}</span>
        {session.status === "error" && session.error?.retryable && (
          <button type="button" className={styles.retry} onClick={() => void store.retry("session")}>
            Retry
          </button>
        )}
      </p>
    );
  }
  return null;
}

type SlotProps = {
  slot: "overview" | "circuit" | "inspector" | "telemetry" | "takeaway" | "detail";
  title: string;
  children: ReactNode;
};

function Slot({ slot, title, children }: SlotProps) {
  const headingId = useId();
  return (
    <section className={styles.slot} data-slot={slot} aria-labelledby={headingId}>
      <h2 id={headingId} className={styles.slotTitle}>
        {title}
      </h2>
      {slot === "overview" || slot === "inspector" ? (
        <ScrollBody className={styles.slotBody} label={`${title}, scrollable`}>
          {children}
        </ScrollBody>
      ) : (
        <div className={styles.slotBody}>{children}</div>
      )}
    </section>
  );
}

/** A named slot holding a PaneState that reflects its pane; later tasks replace the contents. */
function PaneSlot({
  store,
  slot,
  title,
  pane,
  retry,
  idleText,
  readyText,
  variant = "plain",
}: {
  store: TracksideStore;
  slot: SlotProps["slot"];
  title: string;
  pane: Pane<unknown>;
  retry: PaneName;
  idleText: string;
  readyText: string;
  variant?: "well" | "plain";
}) {
  return (
    <Slot slot={slot} title={title}>
      <PaneState
        pane={pane}
        title={title}
        idleText={idleText}
        readyText={readyText}
        variant={variant}
        onRetry={() => void store.retry(retry)}
      />
    </Slot>
  );
}

export function Workstation() {
  const store = useTracksideStore();
  const clock = useClockLifecycle(store);
  const pair = usePair(store);

  const comparison = useTrackside(store, (s) => s.comparison);
  const reference = useTrackside(store, (s) => s.reference);
  const distance = useTrackside(store, (s) => s.distance);
  const zone = useTrackside(store, (s) => s.zone);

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

  const emptyText =
    comparison.status === "rejected"
      ? "No lap pair for this battle."
      : comparison.status === "loading"
        ? "Loading the lap pair."
        : "No laps chosen.";

  return (
    <TracksideProvider store={store} clock={clock}>
    <div className={styles.workstation}>
      <Announcer store={store} />

      <header className={styles.bar}>
        <div className={styles.titleBlock}>
          <h1 className={styles.title}>Trackside</h1>
          <SyntheticLabel store={store} />
        </div>
        <Selectors store={store} />
      </header>

      <StatusLine store={store} />

      <div className={styles.band}>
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

      <div className={styles.central}>
        <div className={styles.overview}>
          <Slot slot="overview" title="Lap overview">
            <LapOverview store={store} pair={pair} speeds={speeds} />
          </Slot>
        </div>
        <div className={styles.circuit}>
          <Slot slot="circuit" title="Circuit">
            <CircuitPane />
          </Slot>
        </div>
        <div className={styles.inspector}>
          <PaneSlot
            store={store}
            slot="inspector"
            title="Corner inspector"
            pane={zone}
            retry="zone"
            idleText="Select a corner on the circuit to inspect it."
            readyText="Corner observations are loaded."
          />
        </div>
      </div>

      <div className={styles.lower}>
        <div className={styles.telemetry}>
          <PaneSlot
            store={store}
            slot="telemetry"
            title="Telemetry"
            pane={distance}
            retry="distance"
            variant="well"
            idleText="Speed, throttle, brake status and gear appear when a battle or two laps are chosen."
            readyText="The telemetry traces are loaded."
          />
        </div>
        <div className={styles.takeaway}>
          <PaneSlot
            store={store}
            slot="takeaway"
            title="Key takeaway"
            pane={comparison}
            retry="comparison"
            idleText="A short, factual summary appears once a comparison is loaded."
            readyText="The comparison is loaded."
          />
        </div>
      </div>

      <div className={styles.detail}>
        <PaneSlot
          store={store}
          slot="detail"
          title="Technical detail"
          pane={comparison}
          retry="comparison"
          idleText="Method, data sources and limitations appear once a comparison is loaded."
          readyText="The comparison is loaded."
        />
      </div>
    </div>
    </TracksideProvider>
  );
}
