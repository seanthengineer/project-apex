"use client";

import { useGSAP } from "@gsap/react";
import gsap from "gsap";
import { zoom as d3zoom, zoomIdentity, zoomTransform } from "d3-zoom";
import type { D3ZoomEvent, ZoomBehavior } from "d3-zoom";
import { select } from "d3-selection";
import type { Selection } from "d3-selection";
import { useCallback, useEffect, useId, useImperativeHandle, useMemo, useRef, useState } from "react";
import type { KeyboardEvent as ReactKeyboardEvent, PointerEvent as ReactPointerEvent, Ref, RefObject } from "react";

import type { ClockSnapshot } from "@/lib/trackside/clock";
import type { Reference, Role, Zone } from "@/lib/trackside/contract";
import { INSTRUMENT_WELL } from "@/lib/trackside/identity/resolve";
import type { RoleStyle } from "@/lib/trackside/identity/resolve";
import { VIEW, buildMapGeometry, frameAt, nearestStation, outwardNormal, wideMapRotation, zoneAt, zoneMid, zonePath } from "@/lib/trackside/mapgeom";
import type { MapGeometry } from "@/lib/trackside/mapgeom";
import { placeCircuitLabels } from "@/lib/trackside/mapLabels";
import { roleReplay } from "@/lib/trackside/replay";
import { useTrackside } from "@/lib/trackside/store";
import { speedAdvantage } from "@/lib/trackside/speedAdvantage";

import styles from "./CircuitMap.module.css";
import { usePair } from "./pair";
import { ReplayStatus } from "./ReplayStatus";
import { SatelliteLayer, type SatelliteAttribution } from "./SatelliteLayer";
import { useClock, useClockSubscription, useTracksideStore } from "./TracksideContext";

gsap.registerPlugin(useGSAP);

export type MapHandle = {
  /** Zoom in on a station and centre it (instant; the view never animates across the map). */
  centreOnStation(stationM: number): void;
};

/** The zoom and pan of the map, kept by the pane so expanding and closing preserve the view. */
export type ViewState = { referenceId: string; k: number; x: number; y: number } | null;
export type MapLayers = { corners: boolean; sectors: boolean; advantage: boolean };

type Props = {
  reference: Reference;
  expanded: boolean;
  onToggleExpand: () => void;
  expandRef: RefObject<HTMLButtonElement | null>;
  viewRef: RefObject<ViewState>;
  layers: MapLayers;
  onLayerToggle: (layer: keyof MapLayers) => void;
  /** Stroke-reveal the track once, now. Latched at mount. */
  drawIn: boolean;
  onDrawn: () => void;
  handleRef: Ref<MapHandle>;
};

const ROLES: Role[] = ["A", "B"];
const MIN_ZOOM = 1;
const MAX_ZOOM = 8;
const ZOOM_STEP = 1.6;
const HOVER_RADIUS_PX = 22;
const HALO = "rgb(245 241 235 / 0.85)";
const INITIAL_SIZE = { width: VIEW.w, height: VIEW.h };

/** Position a group at a map point while keeping its contents at a constant screen size. */
const place = (x: number, y: number) =>
  `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px) scale(calc(1 / (var(--k, 1) * var(--s, 1))))`;

function reducedMotion() {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function IconPlus() {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="M8 3v10M3 8h10" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}
function IconMinus() {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="M3 8h10" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}
function IconReset() {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      <path d="M2.5 6V2.5H6M13.5 6V2.5H10M2.5 10v3.5H6M13.5 10v3.5H10" fill="none" stroke="currentColor" strokeWidth="1.5" />
    </svg>
  );
}
function IconExpand({ open }: { open: boolean }) {
  return (
    <svg viewBox="0 0 16 16" width="16" height="16" aria-hidden="true" focusable="false">
      {open ? (
        <path d="M3 3l10 10M13 3L3 13" fill="none" stroke="currentColor" strokeWidth="1.5" />
      ) : (
        <path d="M9.5 2.5h4v4M6.5 13.5h-4v-4M13.5 2.5L9 7M2.5 13.5L7 9" fill="none" stroke="currentColor" strokeWidth="1.5" />
      )}
    </svg>
  );
}

type ZoneView = { zone: Zone; d: string; labelX: number; labelY: number; inX: number; inY: number };

export function CircuitMap({ reference, expanded, onToggleExpand, expandRef, viewRef, layers, onLayerToggle, drawIn, onDrawn, handleRef }: Props) {
  const store = useTracksideStore();
  const clock = useClock();
  const pair = usePair(store);
  const zoneId = useTrackside(store, (s) => s.zoneId);
  const elapsed = useTrackside(store, (s) => s.elapsed.data);
  const distance = useTrackside(store, (s) => s.distance.data);
  const alignmentSource = useTrackside(store, (s) => s.comparison.data?.alignment);
  const { corners: cornerLabels, sectors: sectorLines, advantage: showAdvantage } = layers;
  const [satelliteAttribution, setSatelliteAttribution] = useState<SatelliteAttribution | null>(null);

  const [measuredSize, setSize] = useState<{ width: number; height: number } | null>(null);
  const size = measuredSize ?? INITIAL_SIZE;
  const scale = size.width / VIEW.w;
  const viewHeight = Math.round(size.height / scale);
  const rotation = useMemo(() => wideMapRotation(reference), [reference]);
  const geometry = useMemo<MapGeometry | null>(
    () => buildMapGeometry(reference, { w: VIEW.w, h: viewHeight, pad: Math.min(viewHeight * 0.19, Math.max(38, 23 / scale)) }, rotation),
    [reference, viewHeight, scale, rotation],
  );
  const comparable = alignmentSource?.A === alignmentSource?.B
    && (alignmentSource?.A === "research" || alignmentSource?.A === "approximate");
  const advantage = useMemo(() => showAdvantage && geometry && comparable && distance?.reference_id === reference.reference_id
    ? speedAdvantage(distance, geometry.points) : null, [showAdvantage, comparable, distance, geometry, reference.reference_id]);
  const maskId = useId();
  const descId = useId();
  const referenceId = reference.reference_id;

  const wellRef = useRef<HTMLDivElement>(null);
  const svgRef = useRef<SVGSVGElement>(null);
  const worldRef = useRef<SVGGElement>(null);
  const trackRef = useRef<SVGGElement>(null);
  const labelsRef = useRef<SVGGElement>(null);
  const maskPathRef = useRef<SVGPathElement>(null);
  const cursorRef = useRef<SVGGElement>(null);
  const markerRefs = useRef<Record<Role, SVGGElement | null>>({ A: null, B: null });
  const zoneRefs = useRef(new Map<number, SVGGElement>());
  const [zoomed, setZoomed] = useState(false);
  const [maxed, setMaxed] = useState(false);
  const controller = useRef<{ sel: Selection<SVGSVGElement, unknown, null, undefined>; zoom: ZoomBehavior<SVGSVGElement, unknown> } | null>(null);
  const hoveredZone = useRef<number | null>(null);
  const observer = useRef<ResizeObserver | null>(null);

  const [revealing, setRevealing] = useState(() => drawIn && !reducedMotion());
  const [focusedZone, setFocusedZone] = useState<number | null>(null);

  const zones = useMemo<ZoneView[]>(() => {
    if (!geometry) return [];
    const out: ZoneView[] = [];
    for (const zone of reference.zones) {
      const mid = frameAt(geometry, reference, zoneMid(zone, geometry.lengthM));
      if (!mid) continue;
      const outward = outwardNormal(geometry, mid);
      out.push({ zone, d: zonePath(geometry, reference, zone), labelX: mid.x, labelY: mid.y, inX: -outward.x, inY: -outward.y });
    }
    return out;
  }, [geometry, reference]);

  const markers = useMemo(() => {
    if (!geometry) return [];
    return reference.markers.flatMap((m) => {
      const f = frameAt(geometry, reference, m.station_m);
      if (!f) return [];
      const [x, y] = geometry.projector.toScreen(m.x_m, m.y_m);
      const out = outwardNormal(geometry, f);
      return [{ marker: m, x, y, ox: out.x, oy: out.y }];
    });
  }, [geometry, reference]);

  const timing = useMemo(() => {
    if (!geometry) return [];
    return reference.timing_lines.flatMap((t) => {
      if (t.station_m === null) return [];
      const f = frameAt(geometry, reference, t.station_m);
      if (!f) return [];
      // Labelled on the inside of the loop, where the well's edge never clips them.
      const out = outwardNormal(geometry, f);
      return [{ line: t, f, ox: -out.x, oy: -out.y }];
    });
  }, [geometry, reference]);

  const labelPositions = useMemo(() => placeCircuitLabels([
    ...markers.map(({ marker, x, y, ox, oy }) => ({
      x, y, dx: ox, dy: oy, width: Math.max(22, marker.label.length * 7 + 6), height: 22, offset: 18,
    })),
    ...timing.map(({ line, f, ox, oy }) => ({
      x: f.x, y: f.y, dx: ox, dy: oy, width: line.label.length * 6 + 7, height: 14, offset: 17 + line.label.length * 2,
    })),
    ...zones.map(({ zone, labelX, labelY, inX, inY }) => ({
      x: labelX, y: labelY, dx: inX, dy: inY, width: zone.label.length * 8 + 8, height: 17, offset: 25,
    })),
  ], scale, size.width, size.height), [markers, timing, zones, scale, size]);

  // ---------------------------------------------------------------- per-frame drawing

  const roleStyles: Record<Role, RoleStyle | null> = { A: pair.A?.style ?? null, B: pair.B?.style ?? null };
  const styleA = roleStyles.A;
  const styleB = roleStyles.B;
  const finishA = pair.A?.duration?.value_ms ?? null;
  const finishB = pair.B?.duration?.value_ms ?? null;

  const draw = useCallback(
    (snap: ClockSnapshot) => {
      if (!geometry) return;
      const L = geometry.lengthM;

      // Pointer cursor: a thin tick across the track at the shared hover station.
      const cursor = cursorRef.current;
      if (cursor) {
        const f = snap.hoverM !== null ? frameAt(geometry, reference, snap.hoverM) : null;
        if (f) {
          cursor.style.transform = `${place(f.x, f.y)} rotate(${Math.atan2(f.ty, f.tx).toFixed(4)}rad)`;
          cursor.style.visibility = "visible";
        } else {
          cursor.style.visibility = "hidden";
        }
      }

      // The zone under the shared hover station is emphasised, wherever the hover came from.
      const hz = snap.hoverM !== null ? (zoneAt(reference.zones, snap.hoverM, L)?.zone_id ?? null) : null;
      if (hz !== hoveredZone.current) {
        if (hoveredZone.current !== null) zoneRefs.current.get(hoveredZone.current)?.removeAttribute("data-hover");
        if (hz !== null) zoneRefs.current.get(hz)?.setAttribute("data-hover", "true");
        hoveredZone.current = hz;
      }

      // Driver markers.
      const styleOf: Record<Role, RoleStyle | null> = { A: styleA, B: styleB };
      for (const role of ROLES) {
        const g = markerRefs.current[role];
        if (!g) continue;
        const state = roleReplay(elapsed?.roles[role] ?? null, distance?.roles[role] ?? null, snap, L, role === "A" ? finishA : finishB);
        const style = styleOf[role];
        const f = state.stationM !== null && style ? frameAt(geometry, reference, state.stationM) : null;
        g.dataset.state = state.status;
        if (!f || state.stationM === null) {
          g.style.visibility = "hidden";
          g.removeAttribute("data-station");
          continue;
        }
        // In distance mode the two markers share a station: separate them across the track.
        const side = snap.mode === "distance" ? (role === "A" ? 1 : -1) : 0;
        const ox = f.nx * side * 7;
        const oy = f.ny * side * 7;
        g.style.transform = `${place(f.x, f.y)} translate(${ox.toFixed(1)}px, ${oy.toFixed(1)}px)`;
        g.style.visibility = "visible";
        g.dataset.station = state.stationM.toFixed(1);
      }
    },
    [geometry, reference, elapsed, distance, styleA, styleB, finishA, finishB],
  );
  useClockSubscription(draw);

  // ---------------------------------------------------------------- draw-in

  useGSAP(
    () => {
      if (!drawIn) return;
      onDrawn();
      const mask = maskPathRef.current;
      if (!revealing || !mask) return;
      const tl = gsap.timeline({ onComplete: () => setRevealing(false) });
      tl.fromTo(mask, { strokeDashoffset: 1 }, { strokeDashoffset: 0, duration: 0.7, ease: "power2.inOut" }, 0);
      if (labelsRef.current) {
        tl.fromTo(labelsRef.current, { opacity: 0 }, { opacity: 1, duration: 0.25, ease: "power1.out", clearProps: "opacity" }, 0.55);
      }
    },
    { scope: wellRef, dependencies: [geometry] },
  );

  // ---------------------------------------------------------------- zoom and pan

  const applyZoom = useCallback((k: number, x: number, y: number) => {
    const svg = svgRef.current;
    const world = worldRef.current;
    if (!svg || !world) return;
    world.setAttribute("transform", `translate(${x} ${y}) scale(${k})`);
    world.style.setProperty("--k", String(k));
    svg.dataset.zoom = k.toFixed(2);
    // One finger scrolls the page until the map is zoomed in; then it pans the map.
    svg.style.touchAction = k > MIN_ZOOM + 1e-6 ? "none" : "pan-y";
    // Booleans only: a wheel gesture re-renders just when a limit is crossed.
    setZoomed(k > MIN_ZOOM + 1e-6);
    setMaxed(k >= MAX_ZOOM - 1e-6);
    viewRef.current = { referenceId, k, x, y };
  }, [viewRef, referenceId]);

  const setSvg = useCallback(
    (node: SVGSVGElement | null) => {
      svgRef.current = node;
      if (!node) {
        controller.current?.sel.on(".zoom", null);
        controller.current = null;
        observer.current?.disconnect();
        observer.current = null;
        return;
      }
      // Screen pixels per map unit (the viewBox fit): overlays divide it out to keep their pixel size.
      const measure = () => {
        const { clientWidth: width, clientHeight: height } = node;
        if (width && height) setSize((old) => old?.width === width && old.height === height ? old : { width, height });
      };
      measure();
      if (typeof ResizeObserver !== "undefined") {
        observer.current = new ResizeObserver(measure);
        observer.current.observe(node);
      }
      const sel = select<SVGSVGElement, unknown>(node);
      const behaviour = d3zoom<SVGSVGElement, unknown>()
        .scaleExtent([MIN_ZOOM, MAX_ZOOM])
        .extent(() => [[0, 0], [VIEW.w, node.viewBox.baseVal.height]])
        .translateExtent([
          [0, 0],
          [VIEW.w, node.viewBox.baseVal.height],
        ])
        .filter((event: Event) => {
          if (event.type === "wheel") {
            const e = event as WheelEvent;
            // Ctrl, command and trackpad pinch always zoom. A plain wheel zooms only with focus
            // inside the map and the pointer over it; otherwise the page keeps its scroll.
            if (e.ctrlKey || e.metaKey) return true;
            const over = node.contains(e.target as Node);
            return over && (wellRef.current?.contains(document.activeElement) ?? false);
          }
          if (event.type.startsWith("touch")) {
            const zoomed = zoomTransform(node).k > MIN_ZOOM + 1e-6;
            return zoomed || ((event as TouchEvent).touches?.length ?? 0) > 1;
          }
          const e = event as MouseEvent;
          return !e.button && !e.ctrlKey;
        })
        .on("zoom", (event: D3ZoomEvent<SVGSVGElement, unknown>) => applyZoom(event.transform.k, event.transform.x, event.transform.y));
      sel.call(behaviour).on("dblclick.zoom", null);
      controller.current = { sel, zoom: behaviour };
      // Expanding and closing keep the view: restore the last one for this reference.
      const saved = viewRef.current;
      if (saved && saved.referenceId === referenceId && saved.k > MIN_ZOOM + 1e-6) {
        sel.call(behaviour.transform, zoomIdentity.translate(saved.x, saved.y).scale(saved.k));
      }
      const t = zoomTransform(node);
      applyZoom(t.k, t.x, t.y);
    },
    [applyZoom, viewRef, referenceId],
  );

  useEffect(() => {
    const current = controller.current;
    if (!current) return;
    current.zoom.translateExtent([[0, 0], [VIEW.w, viewHeight]]);
    const node = svgRef.current;
    if (node && zoomTransform(node).k > MIN_ZOOM) current.sel.call(current.zoom.translateBy, 0, 0);
  }, [viewHeight]);

  const zoomBy = useCallback((factor: number) => {
    const c = controller.current;
    if (c) c.sel.call(c.zoom.scaleBy, factor);
  }, []);
  const resetView = useCallback(() => {
    const c = controller.current;
    if (c) c.sel.call(c.zoom.transform, zoomIdentity);
  }, []);

  useImperativeHandle(
    handleRef,
    () => ({
      centreOnStation(stationM: number) {
        const c = controller.current;
        const svg = svgRef.current;
        if (!c || !svg || !geometry) return;
        const f = frameAt(geometry, reference, stationM);
        if (!f) return;
        const k = Math.max(zoomTransform(svg).k, 2.5);
        c.sel.call(c.zoom.scaleTo, k);
        c.sel.call(c.zoom.translateTo, f.x, f.y);
      },
    }),
    [geometry, reference],
  );

  // ---------------------------------------------------------------- pointer and keyboard

  const toMapPoint = (clientX: number, clientY: number) => {
    const svg = svgRef.current;
    const ctm = svg?.getScreenCTM();
    if (!svg || !ctm) return null;
    const p = new DOMPoint(clientX, clientY).matrixTransform(ctm.inverse());
    const t = zoomTransform(svg);
    const [x, y] = t.invert([p.x, p.y]);
    return { x, y, userPerPx: 1 / (ctm.a * t.k) };
  };

  const onPointerMove = (event: ReactPointerEvent<SVGSVGElement>) => {
    if (!geometry || event.pointerType === "touch") return;
    const p = toMapPoint(event.clientX, event.clientY);
    const hit = p ? nearestStation(geometry, p.x, p.y) : null;
    clock.hover(p && hit && hit.distance <= HOVER_RADIUS_PX * p.userPerPx ? hit.stationM : null);
  };

  /** Keep a keyboard-focused zone on screen when zoomed in: pan it in, never change the zoom. */
  const panIntoView = (zone: Zone) => {
    const c = controller.current;
    const svg = svgRef.current;
    if (!c || !svg || !geometry) return;
    const t = zoomTransform(svg);
    if (t.k <= MIN_ZOOM + 1e-6) return;
    const f = frameAt(geometry, reference, zoneMid(zone, geometry.lengthM));
    if (!f) return;
    const [sx, sy] = t.apply([f.x, f.y]);
    const margin = 48;
    if (sx >= margin && sx <= VIEW.w - margin && sy >= margin && sy <= viewHeight - margin) return;
    c.sel.call(c.zoom.translateTo, f.x, f.y);
  };

  const panBy = (dxPx: number, dyPx: number) => {
    const c = controller.current;
    const svg = svgRef.current;
    if (!c || !svg) return;
    const k = zoomTransform(svg).k;
    // The view moves one way, so the drawing moves the other.
    c.sel.call(c.zoom.translateBy, -dxPx / k, -dyPx / k);
  };

  const focusZone = (id: number) => {
    setFocusedZone(id);
    zoneRefs.current.get(id)?.focus({ preventScroll: true });
  };

  const onZoneKey = (event: ReactKeyboardEvent<SVGGElement>, index: number) => {
    const n = zones.length;
    let next = -1;
    // Shift with an arrow pans the map (handled by the map); plain arrows rove between zones.
    if (event.shiftKey && event.key.startsWith("Arrow")) return;
    switch (event.key) {
      case "ArrowRight":
      case "ArrowDown":
        next = (index + 1) % n;
        break;
      case "ArrowLeft":
      case "ArrowUp":
        next = (index - 1 + n) % n;
        break;
      case "Home":
        next = 0;
        break;
      case "End":
        next = n - 1;
        break;
      case "Enter":
      case " ":
        event.preventDefault();
        setFocusedZone(zones[index].zone.zone_id);
        void store.selectZone(zones[index].zone.zone_id);
        return;
      default:
        return;
    }
    event.preventDefault();
    focusZone(zones[next].zone.zone_id);
  };

  const onMapKey = (event: ReactKeyboardEvent<HTMLDivElement>) => {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    if (event.shiftKey && event.key.startsWith("Arrow")) {
      const step = 80;
      panBy(event.key === "ArrowRight" ? step : event.key === "ArrowLeft" ? -step : 0, event.key === "ArrowDown" ? step : event.key === "ArrowUp" ? -step : 0);
    } else if (event.key === "+" || event.key === "=") zoomBy(ZOOM_STEP);
    else if (event.key === "-" || event.key === "_") zoomBy(1 / ZOOM_STEP);
    else if (event.key === "0") resetView();
    else return;
    event.preventDefault();
  };

  // The roving tab stop: the last zone focused, else the selected zone, else the first.
  const known = (id: number | null) => (id !== null && zones.some((z) => z.zone.zone_id === id) ? id : null);
  const tabStop = known(focusedZone) ?? known(zoneId) ?? zones[0]?.zone.zone_id ?? null;

  // The integration seam used by tests and by the charts: inspect a station on the line.
  const wellCallback = useCallback(
    (node: HTMLDivElement | null) => {
      wellRef.current = node;
      if (!node) return;
      const onScrub = (event: Event) => {
        const stationM = (event as CustomEvent<{ stationM: number }>).detail?.stationM;
        if (typeof stationM === "number") clock.scrubDistance(stationM);
      };
      node.addEventListener("trackside:scrub-distance", onScrub);
      return () => node.removeEventListener("trackside:scrub-distance", onScrub);
    },
    [clock],
  );

  if (!geometry) {
    return (
      <div className={styles.stage} data-variant={expanded ? "expanded" : "inline"}>
        <p className={styles.empty}>The reference line has too few points to draw.</p>
      </div>
    );
  }

  const noMarkers = reference.markers.length === 0;
  const summary = `Circuit map, ${zones.length} ${zones.length === 1 ? "zone" : "zones"}`;

  return (
    <div className={styles.stage} data-variant={expanded ? "expanded" : "inline"}>
      <div
        className={styles.well}
        ref={wellCallback}
        onKeyDown={onMapKey}
        onScroll={(e) => {
          // A focused element off screen must never scroll the well's clipped box.
          e.currentTarget.scrollTop = 0;
          e.currentTarget.scrollLeft = 0;
        }}
        data-testid="circuit-well"
      >
        <svg
          ref={setSvg}
          className={styles.svg}
          viewBox={`0 0 ${VIEW.w} ${viewHeight}`}
          style={{ "--s": scale } as React.CSSProperties}
          preserveAspectRatio="xMidYMid meet"
          role="group"
          aria-label={summary}
          aria-describedby={descId}
          data-testid="circuit-svg"
          onPointerMove={onPointerMove}
          onPointerLeave={() => clock.hover(null)}
        >
          <defs>
            <mask id={maskId} maskUnits="userSpaceOnUse" x="0" y="0" width={VIEW.w} height={viewHeight}>
              <path
                ref={maskPathRef}
                d={geometry.d}
                pathLength={1}
                fill="none"
                stroke="#fff"
                strokeWidth={48}
                strokeDasharray="1 1"
                strokeDashoffset={revealing ? 1 : 0}
              />
            </mask>
          </defs>
          <g ref={worldRef} className={styles.world}>
            {measuredSize && <SatelliteLayer reference={reference} projector={geometry.projector} onAttribution={setSatelliteAttribution} />}
            <g ref={trackRef} mask={revealing ? `url(#${maskId})` : undefined}>
              <path className={styles.track} d={geometry.d} data-testid="circuit-track" />
              {zones.map((z, i) => {
                const selected = zoneId === z.zone.zone_id;
                const corners = z.zone.corner_labels.length > 0 ? `, corners ${z.zone.corner_labels.join(", ")}` : "";
                return (
                  <g
                    key={z.zone.zone_id}
                    ref={(node) => {
                      if (node) zoneRefs.current.set(z.zone.zone_id, node);
                      else zoneRefs.current.delete(z.zone.zone_id);
                    }}
                    className={styles.zone}
                    role="button"
                    tabIndex={tabStop === z.zone.zone_id ? 0 : -1}
                    aria-pressed={selected}
                    aria-label={`${z.zone.label}${corners}`}
                    data-zone={z.zone.zone_id}
                    data-selected={selected ? "true" : undefined}
                    onClick={() => {
                      setFocusedZone(z.zone.zone_id);
                      void store.selectZone(z.zone.zone_id);
                    }}
                    onFocus={(e) => {
                      setFocusedZone(z.zone.zone_id);
                      if (e.currentTarget.matches(":focus-visible")) panIntoView(z.zone);
                    }}
                    onKeyDown={(e) => onZoneKey(e, i)}
                  >
                    <path className={styles.casingOuter} d={z.d} />
                    <path className={styles.casingInner} d={z.d} />
                    <path className={styles.seg} d={z.d} data-trackside-zone-path={selected ? "selected" : undefined} />
                    <path className={styles.hit} d={z.d} />
                  </g>
                );
              })}
            </g>

            {advantage && <g className={styles.advantage} aria-hidden="true">
              {ROLES.map((role) => advantage[role] && <path key={role} d={advantage[role]}
                stroke={roleStyles[role]?.colour ?? "currentColor"}
                strokeDasharray={roleStyles[role]?.dash === "dashed" ? "4 3" : undefined} />)}
            </g>}

            <g ref={labelsRef} className={styles.labels} aria-hidden="true">
              {sectorLines && timing.map(({ line, f }, i) => {
                const b = labelPositions[markers.length + i];
                return (
                  <g key={line.label} className={styles.timing} style={{ transform: place(f.x, f.y) }} data-testid="circuit-timing-line">
                    <line x1={-f.nx * 10} y1={-f.ny * 10} x2={f.nx * 10} y2={f.ny * 10} />
                    <text x={b.x} y={b.y} textAnchor="middle" dominantBaseline="central">
                      {line.label}
                    </text>
                  </g>
                );
              })}
              {cornerLabels && markers.map(({ marker, x, y }, i) => (
                <g key={`${marker.label}-${marker.station_m}`} className={styles.marker} style={{ transform: place(x, y) }} data-testid="circuit-marker">
                  <line x1={0} y1={0} x2={labelPositions[i].x} y2={labelPositions[i].y} />
                  <circle cx={labelPositions[i].x} cy={labelPositions[i].y} r={Math.max(8.5, marker.label.length * 2.7)} />
                  <text x={labelPositions[i].x} y={labelPositions[i].y} textAnchor="middle" dominantBaseline="central">
                    {marker.label}
                  </text>
                </g>
              ))}
              {cornerLabels && zones.map((z, i) => {
                const b = labelPositions[markers.length + timing.length + i];
                return (
                  <g
                    key={z.zone.zone_id}
                    className={styles.zoneLabel}
                    style={{ transform: place(z.labelX, z.labelY) }}
                    data-selected={zoneId === z.zone.zone_id ? "true" : undefined}
                    data-testid="circuit-zone-label"
                  >
                    <text x={b.x} y={b.y} textAnchor="middle" dominantBaseline="central">
                      {z.zone.label}
                    </text>
                  </g>
                );
              })}
            </g>

            <g ref={cursorRef} className={styles.cursor} aria-hidden="true" data-testid="circuit-cursor" style={{ visibility: "hidden" }}>
              <line x1={0} y1={-12} x2={0} y2={12} />
            </g>

            {ROLES.map((role) => {
              const style = roleStyles[role];
              if (!style) return null;
              const body =
                style.marker === "circle" ? (
                  <>
                    {style.outline && <circle r={8.75} fill={HALO} />}
                    <circle r={7} fill={style.colour} stroke={style.outline ? "none" : INSTRUMENT_WELL} strokeWidth={2} />
                  </>
                ) : (
                  <>
                    {style.outline && <rect x={-8} y={-8} width={16} height={16} fill={HALO} />}
                    <rect x={-6} y={-6} width={12} height={12} fill={style.colour} stroke={style.outline ? "none" : INSTRUMENT_WELL} strokeWidth={2} />
                  </>
                );
              return (
                <g
                  key={role}
                  ref={(node) => {
                    markerRefs.current[role] = node;
                  }}
                  className={styles.driver}
                  style={{ visibility: "hidden" }}
                  aria-hidden="true"
                  data-role={role}
                  data-testid={`circuit-driver-${role}`}
                >
                  {body}
                </g>
              );
            })}
          </g>
        </svg>
        <div className={styles.layers} role="group" aria-label="Circuit display layers">
          <button type="button" aria-pressed={cornerLabels} onClick={() => onLayerToggle("corners")}>Corners</button>
          <button type="button" aria-pressed={sectorLines} onClick={() => onLayerToggle("sectors")}>Sectors</button>
          <button type="button" aria-pressed={showAdvantage} onClick={() => onLayerToggle("advantage")}>Speed advantage</button>
        </div>
        <div className={styles.mapNotes}>
          {showAdvantage && <p className={styles.note}>{advantage?.A || advantage?.B
            ? <>Higher speed on coloured sections.{alignmentSource?.A === "approximate" && <span role="img" aria-label="Approximate"> ≈</span>}</>
            : "Speed comparison unavailable."}</p>}
        </div>
        {satelliteAttribution && (
          <p className={styles.attribution}>
            <a href={satelliteAttribution.href} target="_blank" rel="noreferrer">
              {satelliteAttribution.text}
            </a>
          </p>
        )}

        <div className={styles.toolbar} role="group" aria-label="Map view controls">
          {/* aria-disabled, not disabled: a disabled button drops keyboard focus to the page. */}
          <button
            type="button"
            className={styles.tool}
            aria-label="Zoom in"
            aria-disabled={maxed}
            title="Zoom in (+)"
            onClick={() => {
              if (!maxed) zoomBy(ZOOM_STEP);
            }}
          >
            <IconPlus />
          </button>
          <button
            type="button"
            className={styles.tool}
            aria-label="Zoom out"
            aria-disabled={!zoomed}
            title="Zoom out (−)"
            onClick={() => {
              if (zoomed) zoomBy(1 / ZOOM_STEP);
            }}
          >
            <IconMinus />
          </button>
          <button
            type="button"
            className={styles.tool}
            aria-label="Reset view"
            aria-disabled={!zoomed}
            title="Reset view (0)"
            onClick={() => {
              if (zoomed) resetView();
            }}
          >
            <IconReset />
          </button>
          <button
            type="button"
            ref={expandRef}
            className={styles.tool}
            aria-label={expanded ? "Close expanded map" : "Expand map"}
            title={expanded ? "Close expanded map" : "Expand map"}
            onClick={onToggleExpand}
          >
            <IconExpand open={expanded} />
          </button>
        </div>
        <div className={styles.legend}>
          <ReplayStatus lengthM={geometry.lengthM} />
          {noMarkers && <p className={styles.note}>Corner numbers unavailable for this session</p>}
        </div>
        <div id={descId} className="visually-hidden">
          <p>Both drivers are shown on the same circuit outline.
            Plus and minus zoom the map and zero resets the view. Shift with the arrow keys pans it. Zones are buttons: the arrow
            keys move between them and Enter selects one.
          </p>
          {timing.length > 0 && (
            <ul>
              {timing.map(({ line }) => (
                <li key={line.label}>
                  {line.label}, {Math.round(line.station_m ?? 0)} m along the reference line
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
