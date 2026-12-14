"use client";

import { useCallback, useEffect, useId, useMemo, useRef, useState } from "react";
import { createPortal } from "react-dom";
import type { KeyboardEvent as ReactKeyboardEvent } from "react";

import { useTrackside } from "@/lib/trackside/store";
import { zoneMid } from "@/lib/trackside/mapgeom";

import { CircuitMap } from "./CircuitMap";
import type { MapHandle, MapLayers, ViewState } from "./CircuitMap";
import styles from "./CircuitPane.module.css";
import { PaneState } from "./PaneState";
import { ReplayBar } from "./ReplayBar";
import { SyntheticLabel } from "./SyntheticLabel";
import { useTracksideStore } from "./TracksideContext";

/**
 * The circuit slot: the interactive map with its replay bar, or the pane's loading and error
 * frame. "Expand" moves the same instrument (map and replay bar) into a full-viewport modal
 * dialog; closing it returns focus to the Expand button.
 */
export function CircuitPane() {
  const store = useTracksideStore();
  const reference = useTrackside(store, (s) => s.reference);
  const hasElapsed = useTrackside(store, (s) => s.elapsed.data !== null);
  const zoneId = useTrackside(store, (s) => s.zoneId);

  const [expanded, setExpanded] = useState(false);
  const [layers, setLayers] = useState<MapLayers>({ corners: true, sectors: true, advantage: false });
  const [drawnId, setDrawnId] = useState<string | null>(null);
  const [body, setBody] = useState<HTMLDivElement | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const expandRef = useRef<HTMLButtonElement>(null);
  const mapRef = useRef<MapHandle>(null);
  // The map's zoom and pan, kept here so expanding and closing do not lose the view.
  const viewRef = useRef<ViewState>(null);
  const wasExpanded = useRef(false);
  const titleId = useId();

  const data = reference.data;
  const zones = useMemo(() => (data ? [...data.zones].sort((a, b) => a.start_m - b.start_m) : []), [data]);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (expanded && !dialog.open) dialog.showModal();
    if (!expanded && dialog.open) dialog.close();
    if (expanded) {
      wasExpanded.current = true;
    } else if (wasExpanded.current) {
      wasExpanded.current = false;
      // The Expand button was re-created when the map moved back inline.
      expandRef.current?.focus();
    }
  }, [expanded]);

  const toggleExpand = useCallback(() => setExpanded((v) => !v), []);

  const stepZone = (direction: 1 | -1) => {
    if (!data || zones.length === 0) return;
    const at = zones.findIndex((z) => z.zone_id === zoneId);
    const next = zones[at < 0 ? (direction > 0 ? 0 : zones.length - 1) : (at + direction + zones.length) % zones.length];
    void store.selectZone(next.zone_id);
    mapRef.current?.centreOnStation(zoneMid(next, data.length_m));
  };

  /** Keep Tab inside the modal: from its last control to its first, and back. */
  const trapTab = (event: ReactKeyboardEvent<HTMLDialogElement>) => {
    if (event.key !== "Tab") return;
    const controls = Array.from(
      event.currentTarget.querySelectorAll<HTMLElement>(
        'button:not(:disabled), select:not(:disabled), input:not(:disabled), [tabindex]:not([tabindex="-1"])',
      ),
    );
    if (controls.length === 0) return;
    const first = controls[0];
    const last = controls[controls.length - 1];
    const active = document.activeElement;
    if (event.shiftKey && active === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && active === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const drawIn = data !== null && drawnId !== data.reference_id;

  const circuit = (
    <PaneState
      pane={reference}
      title="Circuit"
      idleText="The circuit appears when a battle or two laps are chosen."
      readyText="The circuit reference is loaded."
      variant="well"
      onRetry={() => void store.retry("reference")}
    >
      {data && <CircuitMap
        key={data.reference_id}
        reference={data}
        expanded={expanded}
        onToggleExpand={toggleExpand}
        expandRef={expandRef}
        viewRef={viewRef}
        layers={layers}
        onLayerToggle={(layer) => setLayers((previous) => ({ ...previous, [layer]: !previous[layer] }))}
        drawIn={drawIn}
        onDrawn={() => setDrawnId(data.reference_id)}
        handleRef={mapRef}
      />}
    </PaneState>
  );
  const stage = (
    <div className={styles.stack} data-expanded={expanded ? "true" : undefined}>
      {circuit}
      <ReplayBar hasZones={zones.length > 0} onStepZone={stepZone} />
    </div>
  );

  return (
    <>
      {expanded
        ? <p className={styles.placeholder}>The circuit is open in the expanded view.</p>
        : data || hasElapsed ? stage : circuit}

      <dialog
        ref={dialogRef}
        className={styles.dialog}
        aria-labelledby={titleId}
        onClose={() => setExpanded(false)}
        onKeyDown={trapTab}
        data-testid="circuit-dialog"
      >
        <div className={styles.dialogHead}>
          <h2 id={titleId} className={styles.dialogTitle}>
            Circuit
          </h2>
          {expanded && <SyntheticLabel store={store} />}
        </div>
        <div className={styles.dialogBody} ref={setBody}>
          {expanded && body ? createPortal(stage, body) : null}
        </div>
      </dialog>
    </>
  );
}
